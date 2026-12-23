import glob
import itertools
import logging
import os
import pickle
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import dask.dataframe as dd
import hist
import numpy as np
import pandas as pd
import yaml
from collections.abc import MutableMapping

import boost_histogram as bh
from coffea.processor import accumulate
from coffea.processor.accumulator import iadd as coffea_iadd
from coffea.util import load, save

from analysis.filesets.utils import get_dataset_config
# server-side EOS listings: the FUSE mount can serve stale empty listings (eos_io.py)
from analysis.utils.eos_io import glob as eos_glob, isdir as eos_isdir, read_parquet as eos_read_parquet


def setup_logger(output_dir):
    """Set up the logger to log to a file in the specified output directory."""
    output_file_path = os.path.join(output_dir, "output.txt")
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        handlers=[logging.FileHandler(output_file_path), logging.StreamHandler()],
    )


def open_output(fname: str) -> dict:
    with open(fname, "rb") as f:
        output = pickle.load(f)
    return output


def print_header(text):
    logging.info("-" * 90)
    logging.info(text)
    logging.info("-" * 90)


def divide_by_binwidth(histogram):
    bin_width = histogram.axes.edges[0][1:] - histogram.axes.edges[0][:-1]
    return histogram / bin_width


def clear_output_directory(output_dir, ext):
    """Delete all result files in the output directory with extension 'ext'"""
    files = glob.glob(os.path.join(output_dir, f"*.{ext}"))
    for file in files:
        os.remove(file)


def combine_event_tables(df1, df2, blind):
    assert all(df1.index == df2.index), "DataFrame index don't match!"
    combined = pd.DataFrame(index=df1.index)
    combined["events"] = df1["events"] + df2["events"]
    combined["stat err"] = np.sqrt(df1["stat err"] ** 2 + df2["stat err"] ** 2)
    combined["syst err up"] = np.sqrt(df1["syst err up"] ** 2 + df2["syst err up"] ** 2)
    combined["syst err down"] = np.sqrt(
        df1["syst err up"] ** 2 + df2["syst err down"] ** 2
    )
    if not blind:
        data = combined.loc["Data", "events"]
        total_bkg = combined.loc["Total background", "events"]
        combined.loc[
            "Data/Total background",
            ["events", "stat err", "syst err up", "syst err down"],
        ] = [
            data / total_bkg,
            np.nan,
            np.nan,
            np.nan,
        ]
    return combined


def combine_cutflows(df1, df2):
    if not df1.index.equals(df2.index):
        raise ValueError("Los índices (etiquetas de cortes) no coinciden.")
    combined = df1.add(df2, fill_value=0)
    return combined


def format_cutflow_with_efficiency(events_df, eff_df):
    combined = pd.DataFrame(index=events_df.index, columns=events_df.columns)
    for col in events_df.columns:
        for idx in events_df.index:
            val = events_df.loc[idx, col]
            eff = eff_df.loc[idx, col]
            combined.loc[idx, col] = f"{val} ({eff:.2f}%)"
    return combined


def get_variations_keys(processed_histograms):
    """Union of the systematic variations over ALL MC processes and histograms
    (samples can differ, e.g. lhe_alphaS only exists for samples with LHE weights)."""
    variations = set()
    for process, histogram_dict in processed_histograms.items():
        if process == "Data":
            continue
        for feature in histogram_dict:
            variations.update(
                var
                for var in histogram_dict[feature].axes["variation"]
                if var != "nominal"
            )
    return sorted(
        set(
            var[: -len("Up")] if var.endswith("Up")
            else var[: -len("Down")] if var.endswith("Down")
            else var
            for var in variations
        )
    )


def find_kin_and_axis(processed_histograms, name="multiplicity"):
    for process, histogram_dict in processed_histograms.items():
        if process == "Data":
            continue
        for kin, hist in histogram_dict.items():
            for axis_name in hist.axes.name:
                if axis_name != "variation" and name in axis_name:
                    return kin, axis_name
    raise ValueError(f"No histogram with a '{name}' axis found.")


def merge_parquet_files(input_files, output_file):
    """Concatenate parquet shards and aggregate self-normalising metadata.

    Per-shard parquets carry sumw/xsec/era in their pyarrow schema metadata
    (stamped by dump_parquet). pyarrow is used directly (not dask) so the
    schema metadata survives the round-trip; sumw is summed across shards,
    xsec/era pass through.
    """
    import pyarrow as pa
    import pyarrow.parquet as pq

    input_files = sorted(input_files)
    if not input_files:
        return False

    tables = [pq.read_table(f) for f in input_files]
    total_sumw, have_sumw, xsec_b, era_b = 0.0, False, None, None
    for t in tables:
        md = t.schema.metadata or {}
        if b"sumw" in md:
            try:
                total_sumw += float(md[b"sumw"])
                have_sumw = True
            except ValueError:
                pass
        if xsec_b is None and md.get(b"xsec"):
            xsec_b = md[b"xsec"]
        if era_b is None and md.get(b"era"):
            era_b = md[b"era"]

    try:
        merged = pa.concat_tables(tables, promote_options="default")
    except TypeError:  # pyarrow < 14 (e.g. SWAN LCG_105a: 11.0): same behaviour
        merged = pa.concat_tables(tables, promote=True)
    new_md = dict(merged.schema.metadata or {})
    if have_sumw:
        new_md[b"sumw"] = str(total_sumw).encode()
    if xsec_b is not None:
        new_md[b"xsec"] = xsec_b
    if era_b is not None:
        new_md[b"era"] = era_b
    merged = merged.replace_schema_metadata(new_md)

    output_file = Path(output_file)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(merged, output_file)
    return True


def merge_parquets(inpath, outpath, sample_name):
    outpath = Path(outpath)
    files = sorted(Path(p) for p in eos_glob(f"{inpath}/*.parquet"))
    merge_parquet_files(files, outpath / f"{sample_name}.parquet")


def accumulate_metadata(grouped_outputs, sample):
    grouped_metadata = {}
    for fname in grouped_outputs[sample]:
        output = load(fname)
        if not output:
            continue
        for meta_key, meta_val in output["metadata"].items():
            grouped_metadata.setdefault(meta_key, []).append(meta_val)
    return {k: accumulate(v) for k, v in grouped_metadata.items()}


# --- fast histogram summing -------------------------------------------------
# boost-histogram's "a += b" is fast only when both histograms have identical
# axes. Job outputs fill category axes (e.g. "variation") in a different order
# per job, which sends every addition down a slow bin-by-bin path (~1 s per job
# file here). When b's categories are all already in a (only the order
# differs), we add the raw bin arrays with numpy index mapping instead.
_CATEGORY_AXES = (bh.axis.StrCategory, bh.axis.IntCategory)
_ADDITIVE_STORAGES = (bh.storage.Weight, bh.storage.Double, bh.storage.Int64)


class _SlowPath(Exception):
    pass


def _category_index(a_axis, b_axis):
    """Index in a_axis (flow included) of every bin of b_axis (flow included)."""
    a_map = {a_axis.value(i): i for i in range(len(a_axis))}
    index = []
    for i in range(len(b_axis)):
        j = a_map.get(b_axis.value(i))
        if j is None:
            raise _SlowPath  # new category: let boost-histogram grow the axis
        index.append(j)
    if b_axis.traits.overflow:
        if not a_axis.traits.overflow:
            raise _SlowPath
        index.append(len(a_axis))
    return np.asarray(index, dtype=np.intp)


def hist_iadd(a, b):
    """a += b for two histograms, fast when only the category order differs."""
    if (a.ndim != b.ndim or a.storage_type is not b.storage_type
            or a.storage_type not in _ADDITIVE_STORAGES):
        a += b
        return a
    try:
        index, identical = [], True
        for a_axis, b_axis in zip(a.axes, b.axes):
            if isinstance(a_axis, _CATEGORY_AXES) and type(a_axis) is type(b_axis):
                ix = _category_index(a_axis, b_axis)
                if len(ix) != a_axis.extent or np.any(ix != np.arange(len(ix))):
                    identical = False
            elif a_axis == b_axis:
                ix = np.arange(b_axis.extent, dtype=np.intp)
            else:
                raise _SlowPath
            index.append(ix)
    except _SlowPath:
        a += b
        return a
    if identical:
        a += b  # identical layout: boost-histogram's fast path
        return a
    a_view = np.asarray(a.view(flow=True))
    b_view = np.asarray(b.view(flow=True))
    # axes whose bins sit elsewhere in a than in b (category order / subset)
    moved = [
        (axis, ix) for axis, ix in enumerate(index)
        if not (len(ix) == a_view.shape[axis] and np.array_equal(ix, np.arange(len(ix))))
    ]
    fields = a_view.dtype.names or (None,)  # Weight storage: value / variance
    for field in fields:
        a_field = a_view if field is None else a_view[field]
        b_field = b_view if field is None else b_view[field]
        # add b block by block (one category bin of each moved axis at a time):
        # plain slices, no copies of the whole array
        for pairs in itertools.product(*[list(enumerate(ix)) for _, ix in moved]):
            a_sel = [slice(None)] * a_view.ndim
            b_sel = [slice(None)] * a_view.ndim
            for (axis, _), (i_b, i_a) in zip(moved, pairs):
                a_sel[axis] = i_a
                b_sel[axis] = i_b
            a_block = a_field[tuple(a_sel)]
            a_block += b_field[tuple(b_sel)]
    return a


def _iadd(a, b):
    if isinstance(a, bh.Histogram) and isinstance(b, bh.Histogram):
        return hist_iadd(a, b)
    if isinstance(a, MutableMapping) and isinstance(b, MutableMapping):
        for key, value in b.items():
            a[key] = _iadd(a[key], value) if key in a else value
        return a
    return coffea_iadd(a, b)


def fast_accumulate(items, accum=None):
    """Like coffea's accumulate, but sums histograms with hist_iadd.

    Unlike coffea's version it reuses (mutates) the first item as the running
    total, so only pass objects that are not used afterwards (e.g. just loaded).
    """
    for item in items:
        if item is None:
            continue
        accum = item if accum is None else _iadd(accum, item)
    return accum


# Memory available for job outputs held in RAM at the same time while summing
# a sample (running total + one batch of loaded files). With fast_accumulate the
# summing is cheap and loading is GIL-bound, so bigger batches barely help
# (TTto2L2Nu, 43 files: 23 s at 2 GB vs 27 s at 8 GB); keep it small.
DEFAULT_MEM_BUDGET_GB = 2.0


def available_cpus() -> int:
    """CPUs this process may really use. os.cpu_count() gives the whole machine
    (28 on a SWAN node) even when the container is limited (4 CPUs on SWAN)."""
    try:
        n = len(os.sched_getaffinity(0))
    except AttributeError:
        n = os.cpu_count() or 1
    try:  # cgroup v2 CPU quota, e.g. "400000 100000" -> 4
        quota, period = open("/sys/fs/cgroup/cpu.max").read().split()
        if quota != "max":
            n = min(n, max(1, int(quota) // int(period)))
    except (OSError, ValueError):
        pass
    return n


def histograms_nbytes(histograms) -> int:
    """In-memory size of a {name: hist} dict (dense storage, flow bins included)."""
    if not histograms:
        return 0
    total = 0
    for h in histograms.values():
        try:
            total += h.view(flow=True).nbytes
        except Exception:
            pass
    return total


def _load_output(fname):
    try:
        return load(fname)
    except Exception:
        logging.exception(f"Failed to load {fname}")
        raise


def iter_loaded_batches(files, size_of, mem_budget_gb=DEFAULT_MEM_BUDGET_GB, nthreads=0,
                        label=""):
    """Load coffea files in parallel, in batches that fit in mem_budget_gb.

    Histograms are dense, so every (non-empty) file of a sample has about the
    same in-memory size whatever the number of events. That size is measured on
    the first non-empty file(s) and fixes the batch size:
      - small samples (n_files * size < budget): everything in one parallel
        batch, i.e. the old load-all-then-sum way, only multi-threaded;
      - large samples: several batches, each summed into a running total by
        the caller, so RAM stays ~ budget.

    The caller must drop its reference to a batch (e.g. batch.clear()) before
    asking for the next one, otherwise two batches are alive at once.
    """
    files = list(files)
    if not files:
        return
    nthreads = nthreads or min(8, available_cpus())
    budget = mem_budget_gb * 1024**3
    per_file = 0
    batch_size = 1  # first probe: a single file
    i = 0
    with ThreadPoolExecutor(max_workers=nthreads) as pool:
        while i < len(files):
            chunk = files[i:i + batch_size]
            i += len(chunk)
            outputs = list(pool.map(_load_output, chunk)) if len(chunk) > 1 \
                else [_load_output(chunk[0])]
            if per_file == 0:
                per_file = max((size_of(o) for o in outputs), default=0)
                if per_file:
                    # 25% margin (category axes can grow per job); one slot for the
                    # running total and one for the copy accumulate() makes at start
                    batch_size = max(1, int(budget // (1.25 * per_file)) - 2)
                    nbatches = 1 + -(-(len(files) - i) // batch_size)
                    logging.info(
                        f"{label}: {len(files)} files, ~{per_file / 1024**2:.0f} MB each "
                        f"in memory -> {nbatches} batch(es), up to {batch_size} files each"
                    )
                else:
                    # empty outputs so far (tiny): probe the next ones in parallel
                    batch_size = nthreads
            yield outputs
            del outputs


def _empty_sample_histograms(sample, workflow_config):
    from analysis.histograms import HistBuilder
    logging.info(f"{sample}: no selected events in any output, using empty histograms")
    histograms = HistBuilder(workflow_config).build_histogram()
    for h in histograms.values():
        # register the "nominal" variation (zero weight) so the plotter finds it
        # even when every sample of a process is empty
        if "variation" not in h.axes.name:
            continue
        fill = {}
        for ax in h.axes:
            if ax.name == "variation":
                fill[ax.name] = "nominal"
            elif isinstance(ax, (hist.axis.StrCategory, hist.axis.IntCategory)):
                fill[ax.name] = ax.value(0)
            else:
                fill[ax.name] = ax.centers[0]
        h.fill(**fill, weight=0.0)
    return histograms


def accumulate_sample_outputs(grouped_outputs, sample, workflow_config=None,
                              mem_budget_gb=DEFAULT_MEM_BUDGET_GB, nthreads=0):
    """Sum the per-job histograms AND metadata of a sample, reading each file once.

    Plot-mode jobs only write "histograms" once an event passes a category, so a
    job (or a whole sample, e.g. low-mass DY in a top CR) with zero selected
    events has none. Those jobs contribute nothing to the histograms (their sumw
    still counts via the metadata); a sample with no histograms at all gets the
    workflow's empty histograms so it stacks as zero.

    Returns (histograms, metadata).
    """
    files = grouped_outputs[sample]
    accumulated_histograms = None
    grouped_metadata = {}
    empty_jobs = 0
    batches = iter_loaded_batches(
        files,
        size_of=lambda o: histograms_nbytes(o.get("histograms")) if o else 0,
        mem_budget_gb=mem_budget_gb,
        nthreads=nthreads,
        label=sample,
    )
    for outputs in batches:
        batch_histograms = []
        for output in outputs:
            if not output:
                continue
            for meta_key, meta_val in output["metadata"].items():
                grouped_metadata.setdefault(meta_key, []).append(meta_val)
            if "histograms" in output:
                batch_histograms.append(output["histograms"])
            else:
                empty_jobs += 1
        if batch_histograms:
            # sums in place into accumulated_histograms (reuses the first job's dict)
            accumulated_histograms = fast_accumulate(batch_histograms, accumulated_histograms)
        del batch_histograms
        outputs.clear()  # release this batch before the next one is loaded
    metadata = {k: accumulate(v) for k, v in grouped_metadata.items()}
    if empty_jobs:
        logging.info(f"{sample}: {empty_jobs}/{len(files)} outputs "
                     "have no histograms (no selected events)")
    if accumulated_histograms is None:
        if workflow_config is None:
            raise KeyError(f"{sample}: no output has histograms")
        accumulated_histograms = _empty_sample_histograms(sample, workflow_config)
    return accumulated_histograms, metadata


def accumulate_histograms(grouped_outputs, sample, workflow_config=None):
    """Sum the per-job histograms of a sample (see accumulate_sample_outputs)."""
    return accumulate_sample_outputs(grouped_outputs, sample, workflow_config)[0]


def read_parquet_sumw(output_dir, sample, category):
    """Total generator sumw for a sample, read from the self-normalising parquet
    metadata.

    Each merged shard stores its read-chunk's pre-selection sumw in the parquet
    schema metadata (the additive self-normalising scheme), so the dataset total
    is just their sum over one category. This replaces the per-job .coffea
    metadata['sumw']: resubmitted jobs can land their shards without a cutflow
    .coffea, and keying normalisation off the parquet metadata makes it robust to
    that (and matches the .coffea sumw to ~1% on samples that have both).
    """
    import re
    import pyarrow.parquet as pq

    # Primary: sum the per-chunk sumw_records written by dump_chunk_sumw. These are
    # emitted on the PRE-selection events for EVERY read-chunk (including chunks that
    # select zero events and therefore write no data shard), so their sum is the true
    # generator sumw. Records live per partition: <output_dir>/<sample>_<n>/sumw_records/
    # (split) or <output_dir>/<sample>/sumw_records/ (unsplit). Filenames are
    # deterministic per chunk, so resubmits overwrite rather than double-count.
    rec_dirs = eos_glob(f"{output_dir}/{sample}_*/sumw_records") + eos_glob(
        f"{output_dir}/{sample}/sumw_records"
    )
    # guard against prefix collisions (e.g. DYto2L_2Jets_50 vs DYto2L_2Jets_50_ext):
    # only accept "<sample>" or "<sample>_<digits>" partition dirs.
    rec_dirs = [
        d
        for d in rec_dirs
        if re.fullmatch(rf"{re.escape(sample)}(_\d+)?", Path(d).parent.name)
    ]
    total = 0.0
    rec_files = [f for d in rec_dirs for f in eos_glob(f"{d}/*.parquet")]
    if rec_files:
        for f in rec_files:
            total += float(sum(eos_read_parquet(f, columns=["sumw"])["sumw"].to_pylist()))
        return total

    # Fallback (legacy / pre-fix parquets without sumw_records): the old additive
    # per-shard metadata scheme. WARNING: undercounts low-efficiency samples because
    # zero-selection chunks wrote no shard and thus no metadata sumw.
    shards = eos_glob(f"{output_dir}/parquets_{sample}/{category}/*.parquet")
    for f in shards:
        meta = pq.ParquetFile(f).schema_arrow.metadata
        if meta and meta.get(b"sumw") is not None:
            total += float(meta[b"sumw"])
    return total


def get_lumi_weight(year, sample, output_dir, categories, ignore_missing=False,
                    metadata_sumw=None):
    lumi_file = Path.cwd() / "analysis" / "postprocess" / "luminosity.yaml"
    with open(lumi_file, "r") as f:
        luminosities = yaml.safe_load(f)

    dataset_config = get_dataset_config(year)
    xsec = dataset_config[sample]["xsec"]
    weight = 1
    sumw = None
    if dataset_config[sample]["era"] in ["mc", "signal"]:
        # sumw from the parquet metadata (primary category), not the .coffea
        sumw = read_parquet_sumw(output_dir, sample, list(categories)[0])
        if not sumw and metadata_sumw:
            # TRAIN slim shards carry no sumw (no sumw_records, no schema sumw):
            # fall back to the sumw accumulated from the per-job .coffea outputs
            logging.info(f"{sample}: no parquet sumw, using .coffea metadata sumw")
            sumw = float(metadata_sumw)
        if sumw:
            weight = (luminosities[year] * xsec) / sumw
        else:
            # No shards at all => the selection legitimately kept zero events for
            # this sample (jobs finished, .coffea markers present, nothing written).
            # It contributes nothing, so a zero weight is correct - do not crash.
            # Only raise if shards DO exist but carry no/zero sumw metadata, which
            # would be a genuine normalisation problem.
            shards = eos_glob(
                f"{output_dir}/parquets_{sample}/{list(categories)[0]}/*.parquet"
            )
            if not shards:
                logging.warning(
                    f"{sample}: no parquet shards (zero events selected); "
                    f"using weight 0"
                )
                sumw = 0.0
                weight = 0.0
            elif ignore_missing:
                # shards but no sumw yet: typically jobs still running
                logging.warning(
                    f"{sample}: zero/missing parquet sumw (--ignore_missing); "
                    f"using weight 0"
                )
                sumw = 0.0
                weight = 0.0
            else:
                raise ValueError(
                    f"zero/missing parquet sumw for MC sample {sample!r} in "
                    f"{output_dir}; cannot normalise"
                )

    logging.info(f"luminosity [1/pb]: {luminosities[year]}")
    logging.info(f"xsec [pb]: {xsec}")
    logging.info(f"sumw: {sumw}")
    logging.info(f"weight: {weight}")

    return weight


def save_cutflows(metadata, categories, sample, weight, output_dir):
    for category in categories:
        if category not in metadata:
            logging.info(f"zero events for category {category}")
            continue

        logging.info(f"saving {sample} cutflow for category {category}")

        category_dir = Path(output_dir) / category
        if not category_dir.exists():
            category_dir.mkdir(parents=True, exist_ok=True)

        scaled_cutflow = {
            cut: nevents * weight
            for cut, nevents in metadata[category]["cutflow"].items()
        }
        processed_cutflow = {sample: scaled_cutflow}
        cutflow_file = category_dir / f"cutflow_{category}_{sample}.coffea"
        save(processed_cutflow, cutflow_file)


def get_process_dict(output_dir, year, categories):
    folders = eos_glob(str(output_dir / "*"))
    process_dict = defaultdict(list)

    dataset_config = get_dataset_config(year)

    for folder in folders:
        folder_path = Path(folder)
        name = folder_path.name
        # one (server-side) listing per folder, not per category
        folder_content = eos_glob(f"{folder_path}/*")
        for category in categories:
            if name == category:
                continue
            if category not in process_dict:
                process_dict[category] = {}

            # case where there are multiple partitions and the folder includes only .coffea files
            if any(".coffea" in f for f in folder_content) and not any(
                category in f for f in folder_content
            ):
                if name not in process_dict[category]:
                    process_dict[category][name] = []
            # case where there is only one partition and the main folder includes both the .coffea file and the category folder
            elif any(".coffea" in f for f in folder_content) and any(
                category in f for f in folder_content
            ):
                for f in folder_content:
                    if category in f:
                        if name not in process_dict[category]:
                            process_dict[category][name] = [str(folder_path)]
            # case where there's only the category folder (no per-job .coffea).
            # Discover the sample from the parquet shards + dataset_config rather
            # than relying on a sibling .coffea key already existing: resubmitted
            # jobs can land their shards without the cutflow .coffea, which would
            # otherwise silently drop the whole sample from the merge.
            else:
                if not eos_glob(f"{folder_path}/{category}/*.parquet"):
                    continue
                actual_name = (
                    name if name in dataset_config else name.rsplit("_", 1)[0]
                )
                if actual_name not in dataset_config:
                    continue
                process_dict[category].setdefault(actual_name, [])
                process_dict[category][actual_name].append(str(folder_path))

    return dict(process_dict)


def _default_merge_workers(max_workers=None):
    """Resolve the merge thread-pool size. The work is pyarrow read/concat/write
    (GIL-releasing, EOS-I/O-bound), so oversubscribing cores is fine."""
    if max_workers and max_workers > 0:
        return max_workers
    return min(16, (os.cpu_count() or 4))


def merge_parquets_by_sample(output_dir, year, categories, max_workers=None, ignore_missing=False):
    """Merge parquet files from subfolders into a single output path per sample and category.

    Each (sample, category, partition) merge writes an independent output file, so
    they are dispatched across a thread pool. merge_parquet_files is pure pyarrow
    (read_table/concat_tables/write_table) which releases the GIL, so threads give a
    real speedup on the 100k+ shard merge without pickling tables across processes.
    """
    print_header("Merging parquet outputs by sample")
    process_dict = get_process_dict(output_dir, year, categories)

    # flatten to independent per-partition jobs
    jobs = []
    for category in categories:
        for name, subfolders in process_dict[category].items():
            if len(subfolders) == 0:
                continue
            logging.info(
                f"Merging {name} outputs into {len(subfolders)} "
                f"{'partition' if len(subfolders) == 1 else 'partitions'}"
            )
            outpath = f"{output_dir}/parquets_{name}/{category}"
            for i, subfolder in enumerate(subfolders, start=1):
                jobs.append((f"{subfolder}/{category}", outpath, f"{name}_{i}"))

    workers = _default_merge_workers(max_workers)
    logging.info(f"Merging {len(jobs)} partitions with {workers} threads")
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {
            ex.submit(merge_parquets, inpath, outpath, sample_name): sample_name
            for inpath, outpath, sample_name in jobs
        }
        for fut in as_completed(futures):
            try:
                fut.result()  # surface any exception
            except Exception as e:
                if not ignore_missing:
                    raise
                # e.g. a shard still being written by a running job
                logging.warning(
                    f"Skipping partition {futures[fut]} (--ignore_missing): {e!r}"
                )


def merge_shifted_parquets_by_sample(
    output_dir, year, categories, max_workers=None, ignore_missing=False
):
    """Merge object-shift parquets into <output_dir>/<shift>/<sample>.parquet.

    The runner (object_shifts: true) writes shifted kinematics to
        <output_dir>/<dataset>/<category>/<shift>/<partition>.parquet
    one level deeper than nominal. The nominal merge globs *.parquet
    non-recursively, so it ignores these; this produces the per-sample,
    per-shift merge the inference/combine path expects.

    Only the primary (first) category is merged — mirroring the nominal
    per-sample parquet, which is built from the first category
    (see fill_histograms_from_parquets). Combine reads that inclusive
    selection and channelises by argmax, so the signal-region category
    is not merged here.
    """
    output_dir = Path(output_dir)
    categories = list(categories)
    if not categories:
        return
    primary = categories[0]
    dataset_config = get_dataset_config(year)

    # group partition folders (named <dataset>_<i>) back to their sample
    shift_sample_files = defaultdict(list)
    for dataset_dir in sorted(output_dir.iterdir()):
        if not dataset_dir.is_dir():
            continue
        sample = dataset_dir.name
        if sample not in dataset_config:
            stripped = sample.rsplit("_", 1)[0]  # drop the _<i> partition suffix
            if stripped in dataset_config:
                sample = stripped
            else:
                continue
        # object-shift systematics are MC-only; data is the observation and
        # carries no scale/resolution variation. The processor still emits
        # lepton-shifted data parquets, so skip them here to keep the shift
        # templates MC-only (otherwise the datacard builder would create bogus
        # data variations).
        if dataset_config[sample].get("era") not in ("mc", "signal"):
            continue
        shift_root = dataset_dir / primary
        if not eos_isdir(shift_root):
            continue
        for shift_dir in sorted(Path(p) for p in eos_glob(f"{shift_root}/*")):
            if not eos_isdir(shift_dir):
                continue
            files = sorted(eos_glob(f"{shift_dir}/*.parquet"))
            if files:
                shift_sample_files[(shift_dir.name, sample)].extend(files)

    if not shift_sample_files:
        return
    print_header("Merging object-shift parquet outputs by sample")

    def _merge_shift(item):
        (shift, sample), files = item
        out = output_dir / shift / f"{sample}.parquet"
        logging.info(f"Merging {sample} [{shift}] ({len(files)} partitions) -> {out}")
        merge_parquet_files(files, out)

    workers = _default_merge_workers(max_workers)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {
            ex.submit(_merge_shift, item): item[0]
            for item in sorted(shift_sample_files.items())
        }
        for fut in as_completed(futures):
            try:
                fut.result()
            except Exception as e:
                if not ignore_missing:
                    raise
                shift, sample = futures[fut]
                logging.warning(
                    f"Skipping {sample} [{shift}] shift merge (--ignore_missing): {e!r}"
                )


def accumulate_and_save_cutflows(process, process_samples_map, output_dir, categories):
    """Accumulate cutflows from all samples in a process and save them per category."""
    for category in categories:
        category_dir = Path(f"{output_dir}/{category}")
        df_total = pd.DataFrame()

        for sample in process_samples_map[process]:
            cutflow_file = category_dir / f"cutflow_{category}_{sample}.coffea"
            if cutflow_file.exists():
                df_sample = pd.DataFrame(load(cutflow_file).values())
                df_total = pd.concat([df_total, df_sample])

        if not df_total.empty:
            cutflow_df = pd.DataFrame(df_total.sum())
            cutflow_df.columns = [process]
            cutflow_csv = category_dir / f"cutflow_{category}_{process}.csv"
            logging.info(
                f"Saving cutflow for process {process} and category {category}"
            )
            cutflow_df.to_csv(cutflow_csv)


def project_histograms(histograms):
    """Split every multi-variable histogram into one histogram per variable.

    The other variables are summed over (flow bins included), which is what the
    plotter does anyway when it draws a variable. "category" and "variation" are
    kept. E.g. candidate_cjet (flavour x CvsL x CvsB x pt) becomes 4 small ones.
    """
    projected = {}
    for key, h in (histograms or {}).items():
        kept = [name for name in h.axes.name if name in ("category", "variation")]
        variables = [name for name in h.axes.name if name not in kept]
        if len(variables) <= 1:
            projected[key] = h
            continue
        for variable in variables:
            if variable not in histograms:  # a histogram of its own has priority
                projected.setdefault(variable, h.project(variable, *kept))
    return projected


def load_processed_histograms(
    year: str,
    output_dir: str,
    process_samples_map: dict,
    project: bool = True,
):
    """Collect the histograms of all processes and save them in a single file.

    With project=True each process is reduced to one histogram per variable right
    after loading, so only one full process (~1 GB) is in memory at a time. The
    full histograms stay available in <process>.coffea.
    """
    processed_histograms = {}
    for process in process_samples_map:
        histograms = load(f"{output_dir}/{process}.coffea")[process]
        processed_histograms[process] = (
            project_histograms(histograms) if project else histograms
        )
        del histograms
    save(processed_histograms, f"{output_dir}/{year}_processed_histograms.coffea")
    return processed_histograms


def get_results_report(
    processed_histograms, workflow_config, category, columns_to_drop, blind
):
    kin, aux_var = find_kin_and_axis(processed_histograms)
    nominal = {}
    variations = {}
    mcstat_err = {}
    bin_error_up = {}
    bin_error_down = {}
    for process in processed_histograms:
        aux_hist = processed_histograms[process][kin]
        nominal_selector = {"variation": "nominal"}
        if "category" in aux_hist.axes.name:
            nominal_selector["category"] = category
        nominal_hist = aux_hist[nominal_selector].project(aux_var)
        nominal[process] = nominal_hist

        mcstat_err[process] = {}
        bin_error_up[process] = {}
        bin_error_down[process] = {}
        mcstat_err2 = nominal_hist.variances()
        mcstat_err[process] = np.sum(np.sqrt(mcstat_err2))
        err2_up = mcstat_err2
        err2_down = mcstat_err2

        if process == "Data":
            continue

        for variation in get_variations_keys(processed_histograms):
            if f"{variation}Up" not in aux_hist.axes["variation"]:
                continue
            selectorup = {"variation": f"{variation}Up"}
            selectordown = {"variation": f"{variation}Down"}
            if "category" in aux_hist.axes.name:
                selectorup["category"] = category
                selectordown["category"] = category
            var_up = aux_hist[selectorup].project(aux_var).values()
            var_down = aux_hist[selectordown].project(aux_var).values()
            # Compute the uncertainties corresponding to the up/down variations
            err_up = var_up - nominal_hist.values()
            err_down = var_down - nominal_hist.values()
            # Compute the flags to check which of the two variations (up and down) are pushing the nominal value up and down
            up_is_up = err_up > 0
            down_is_down = err_down < 0
            # Compute the flag to check if the uncertainty is one-sided, i.e. when both variations are up or down
            is_onesided = up_is_up ^ down_is_down
            # Sum in quadrature of the systematic uncertainties taking into account if the uncertainty is one- or double-sided
            err2_up_twosided = np.where(up_is_up, err_up**2, err_down**2)
            err2_down_twosided = np.where(up_is_up, err_down**2, err_up**2)
            err2_max = np.maximum(err2_up_twosided, err2_down_twosided)
            err2_up_onesided = np.where(is_onesided & up_is_up, err2_max, 0)
            err2_down_onesided = np.where(is_onesided & down_is_down, err2_max, 0)
            err2_up_combined = np.where(is_onesided, err2_up_onesided, err2_up_twosided)
            err2_down_combined = np.where(
                is_onesided, err2_down_onesided, err2_down_twosided
            )
            # Sum in quadrature of the systematic uncertainty corresponding to a MC sample
            err2_up += err2_up_combined
            err2_down += err2_down_combined

        bin_error_up[process] = np.sum(np.sqrt(err2_up))
        bin_error_down[process] = np.sum(np.sqrt(err2_down))

    mcs = []
    results = {}
    for process in nominal:
        results[process] = {}
        results[process]["events"] = np.sum(nominal[process].values())
        if process == "Data":
            results[process]["stat err"] = np.sqrt(np.sum(nominal[process].values()))
        else:
            if process not in columns_to_drop:
                mcs.append(process)
            results[process]["stat err"] = mcstat_err[process]
            results[process]["syst err up"] = bin_error_up[process]
            results[process]["syst err down"] = bin_error_down[process]
    df = pd.DataFrame(results)
    df["Total background"] = df.loc[["events"], mcs].sum(axis=1)
    df.loc["stat err", "Total background"] = np.sqrt(
        np.sum(df.loc["stat err", mcs] ** 2)
    )
    df.loc["syst err up", "Total background"] = np.sqrt(
        np.sum(df.loc["syst err up", mcs] ** 2)
    )
    df.loc["syst err down", "Total background"] = np.sqrt(
        np.sum(df.loc["syst err down", mcs] ** 2)
    )
    df = df.T
    if not blind:
        df.loc["Data/Total background"] = (
            df.loc["Data", ["events"]] / df.loc["Total background", ["events"]]
        )
    return df


def df_to_latex(df, blind, table_title="Events"):
    output = rf"""\begin{{table}}[h!]
\centering
\begin{{tabular}}{{@{{}} l c @{{}}}}
\hline
 & \textbf{{{table_title}}} \\
\hline
"""

    total_background_value = None
    data_value = None

    for label, row in df.iterrows():
        events = row["events"]
        stat_err = row["stat err"] if pd.notna(row["stat err"]) else None
        syst_err_up = row["syst err up"] if pd.notna(row["syst err up"]) else None
        syst_err_down = row["syst err down"] if pd.notna(row["syst err down"]) else None

        events_f = f"{float(events):.2f}"
        stat_err_f = f"{float(stat_err):.2f}" if stat_err is not None else "nan"
        syst_err_up_f = (
            f"{float(syst_err_up):.2f}" if syst_err_up is not None else "nan"
        )
        syst_err_down_f = (
            f"{float(syst_err_down):.2f}" if syst_err_down is not None else "nan"
        )

        if label not in ["Data", "Total background", "Data/Total background"]:
            output += f"{label} & ${events_f} \\pm {stat_err_f} \\, (\\text{{stat}}) \\pm {syst_err_up_f} \\, (\\text{{syst up}})$ \\pm {syst_err_down_f} \\, (\\text{{syst down}})$\\\\\n"

    output += r"\hline" + "\n"

    # Total background
    bg = df.loc["Total background"]
    total_background_value = bg["events"]
    stat_err_bg = bg["stat err"]
    syst_err_up_bg = bg["syst err up"]
    syst_err_down_bg = bg["syst err down"]

    output += f"Total Background & ${float(total_background_value):.2f} \\pm {float(stat_err_bg):.2f} \\, (\\text{{stat}}) \\pm {float(syst_err_up_bg):.2f} \\, (\\text{{syst up}})$ \\pm {float(syst_err_down_bg):.2f} \\, (\\text{{syst down}})$ \\\\ \n"

    # Data
    if not blind:
        data_value = df.loc["Data"]["events"]
        output += f"Data & ${float(data_value):.0f}$ \\\\ \n"

        output += r"\hline" + "\n"

        # Data/Total Background
        if total_background_value and data_value:
            ratio = data_value / total_background_value
            output += f"Data/Total Background & ${ratio:.2f}$ \\\\ \n"

    output += r"""\hline
\end{tabular}
\end{table}"""
    return output

import copy
import gc
import yaml
import glob
import logging
import numpy as np
import pandas as pd
import dask.dataframe as dd
from pathlib import Path
from coffea.util import load, save
from coffea.processor import accumulate
from analysis.filesets.utils import get_dataset_config
from analysis.histograms import HistBuilder, fill_histogram
from analysis.postprocess.utils import (
    print_header,
    get_variations_keys,
    find_kin_and_axis,
    get_lumi_weight,
    accumulate_histograms,
    accumulate_metadata,
    save_cutflows,
    accumulate_and_save_cutflows,
)


def fill_histograms_from_parquets(
    year, sample, categories, workflow_config, output_dir
):
    """Build and fill histograms from parquet files for a given sample"""
    dataset_config = get_dataset_config(year)
    histogram_config = workflow_config.histogram_config
    variables = list(histogram_config.axes.keys())
    histograms = HistBuilder(workflow_config).build_histogram()

    for category in categories:
        logging.info(f"Filling {sample} histograms")

        # merge sample parquets
        sample_df_file = output_dir / f"{sample}.parquet"
        if sample_df_file.exists():
            sample_df = pd.read_parquet(sample_df_file)
        else:
            sample_parquets = glob.glob(
                f"{output_dir}/parquets_{sample}/{category}/*.parquet"
            )
            # skip empty partition parquets (can happen for low-stat selections);
            # fall back to the first partition only if every one is empty
            valid_parquets = [
                f for f in sample_parquets if len(pd.read_parquet(f)) > 0
            ]
            if not sample_parquets:
                # No shards at all: the selection kept zero events for this sample
                # (all jobs finished - .coffea markers present - they just wrote
                # nothing). Return correctly-shaped EMPTY histograms rather than
                # crashing on sample_parquets[0].
                logging.warning(
                    f"No partition parquets for {sample} [{category}]; "
                    f"selection kept zero events - returning empty histograms"
                )
                return copy.deepcopy(histograms), set()
            if not valid_parquets:
                logging.warning(
                    f"All partition parquets empty for {sample} [{category}]; "
                    f"using the first as a header-only fallback"
                )
                sample_df = pd.read_parquet(sample_parquets[0])
            else:
                sample_df = dd.read_parquet(
                    valid_parquets, engine="pyarrow", calculate_divisions=False
                ).compute()
            sample_df = sample_df.replace({None: np.nan})
            sample_df.to_parquet(
                f"{output_dir}/{sample}.parquet", engine="pyarrow", index=False
            )

        # build variables map
        variables_map = {}
        variables_mask_map = {}
        missing_variables = set()
        for variable in variables:
            if variable not in sample_df.columns:
                # e.g. TRAIN slim trees only keep the MVA features. Leave the
                # histogram empty (previously the PREVIOUS variable's array was
                # silently reused here and filled into this histogram).
                logging.info(f"Could not find variable {variable} for sample {sample}")
                missing_variables.add(variable)
                continue
            variable_array = sample_df[variable].values
            if variable_array.dtype.type is np.object_:
                variable_array = np.array(
                    [x if x is not None else np.nan for x in variable_array], dtype=bool
                )
            variables_map[variable] = variable_array

        # compute nominal weights
        # NOTE: weight_negrw / weight_negrw_std are DIAGNOSTIC OUTPUT COLUMNS written
        # by base.py::_score_negrw, not multiplicative weights - they are deliberately
        # never added to the weights container. weight_negrw = 2*P+(x)-1 spans -1..+1
        # and weight_negrw_std is an ensemble std-dev, so folding either into the
        # nominal product silently destroys the affected samples (DY, V+Jets were
        # suppressed ~156x). Exclude them here.
        partial_weights = list(
            set(
                [
                    w.replace("Up", "").replace("Down", "")
                    for w in sample_df.columns
                    if w.startswith("weight")
                    and "nominal" not in w
                    and "negrw" not in w
                ]
            )
        )
        # Two parquet layouts exist:
        #  - legacy/plotting: per-factor weight_<syst> columns (+ full weight_<syst>Up/Down)
        #  - TRAIN slim trees: only the full weight_nominal and full weight_<syst>Up/Down
        factor_weights = [w for w in partial_weights if w in sample_df.columns]
        weight_scale = 1.0
        if factor_weights:
            nominal_weights = sample_df[factor_weights].prod(axis=1).values
            logging.info(
                f"weights: {[w.replace('weight_','') for w in factor_weights]}"
            )
        elif "weight_nominal" in sample_df.columns:
            nominal_weights = sample_df["weight_nominal"].values
            logging.info("weights: weight_nominal (slim layout)")
            if "signed_weight_nominal" in sample_df.columns:
                # negrw-corrected slim weights: restore the signed selected yield,
                # same convention as scripts/mva/split_slim.py
                corrected = sample_df["weight_nominal"].sum()
                if corrected != 0:
                    weight_scale = sample_df["signed_weight_nominal"].sum() / corrected
                logging.info(f"negrw yield renormalisation: {weight_scale:.4f}")
        else:
            # data (or no weight columns at all): unit weights
            nominal_weights = np.ones(len(sample_df))
        nominal_weights = nominal_weights * weight_scale

        # Variables absent from the parquet (e.g. TRAIN slim trees keep only the
        # MVA features) are filled with a constant in-range placeholder (the axis'
        # first bin), so multi-variable histograms still carry the present axes
        # correctly (e.g. met_pt in the met_pt x met_phi histogram). The missing
        # variables themselves are meaningless and are reported back so the
        # plotter skips them.
        sample_histograms = copy.deepcopy(histograms)
        for variable in sorted(missing_variables):
            if histogram_config.layout == "individual":
                hist_key = variable
            else:
                hist_key = next(
                    (k for k, v in histogram_config.layout.items() if variable in v),
                    None,
                )
            if hist_key is None or hist_key not in sample_histograms:
                # axis defined but not used by any histogram (e.g. lhe_* gen-level
                # variables, absent in data): nothing to fill, nothing to plot
                missing_variables.discard(variable)
                continue
            axis = sample_histograms[hist_key].axes[variable]
            try:
                placeholder = axis.value(0)
            except TypeError:  # Boolean axes
                placeholder = 0
            variables_map[variable] = np.full(len(sample_df), placeholder)

        # fill nominal histograms
        fill_args = {
            "histograms": sample_histograms,
            "histogram_config": histogram_config,
            "variables_map": variables_map,
            "category": category,
            "flow": True,
            "weights": nominal_weights,
            "variation": "nominal",
        }
        fill_histogram(**fill_args)

        # fill syst variation histograms
        if dataset_config[sample]["era"] in ["mc", "signal"]:
            for syst in partial_weights:
                for variation in ["Up", "Down"]:
                    syst_name = f"{syst}{variation}"
                    if syst_name in sample_df.columns:
                        fill_args["weights"] = sample_df[syst_name].values * weight_scale
                        fill_args["variation"] = syst_name.replace("weight_", "")
                        fill_histogram(**fill_args)

    return sample_histograms, missing_variables


def save_histograms_by_sample(
    grouped_outputs,
    sample,
    year,
    output_dir,
    categories,
    workflow_config,
    nocutflow,
    output_format,
    skipmerging,
    ignore_missing=False,
):
    """Accumulate, scale, and save histograms for a single sample"""
    print_header(f"Processing {sample} outputs")

    # get histograms
    missing_variables = set()
    if output_format == "coffea":
        histograms = accumulate_histograms(grouped_outputs, sample, workflow_config)
    elif output_format == "parquet":
        histograms, missing_variables = fill_histograms_from_parquets(
            year, sample, categories, workflow_config, output_dir
        )
    else:
        raise ValueError(f"Unsupported output_format: {output_format}")

    # accumulate metadata (still used for cutflows) and compute lumi weight.
    # The weight's sumw now comes from the parquet metadata (see get_lumi_weight),
    # not metadata["sumw"], so a missing per-job .coffea no longer breaks it.
    metadata = accumulate_metadata(grouped_outputs, sample)
    weight = get_lumi_weight(
        year, sample, output_dir, categories, ignore_missing,
        metadata_sumw=metadata.get("sumw"),
    )

    # scale histograms by lumi-xsec weight (in place, so no second copy in memory)
    for variable in histograms:
        histograms[variable] *= weight
    save(histograms, Path(output_dir) / f"{sample}.coffea")
    del histograms
    gc.collect()

    # save cutflows if requested
    if not nocutflow:
        save_cutflows(metadata, categories, sample, weight, output_dir)
    del metadata
    gc.collect()

    return missing_variables


def save_histograms_by_process(
    process: str,
    output_dir: str,
    process_samples_map: dict,
    categories: list,
    nocutflow: bool,
    output_format: str,
):
    """Accumulate and save all outputs for a given physics process."""
    print_header(f"Processing {process} outputs")

    # accumulate and save all histograms into a single dictionary
    # (one sample file in memory at a time, summed into a running total)
    logging.info(f"Accumulating histograms for process {process}")
    accumulated_histograms = None
    for sample in process_samples_map[process]:
        sample_file = Path(output_dir) / f"{sample}.coffea"
        if not sample_file.exists():
            logging.warning(f"Sample histogram file not found for {sample}: {sample_file}")
            continue
        sample_histograms = load(sample_file)
        if accumulated_histograms is None:
            accumulated_histograms = sample_histograms
        else:
            accumulated_histograms = accumulate([sample_histograms], accumulated_histograms)
        del sample_histograms
        gc.collect()
    if accumulated_histograms is None:
        logging.warning(f"No histogram files found for process {process}")
    output_histograms = {process: accumulated_histograms}
    save(output_histograms, Path(output_dir) / f"{process}.coffea")
    del output_histograms, accumulated_histograms
    gc.collect()

    # accumulate and save all parquets into a single parquet file
    if output_format == "parquet":
        logging.info(f"Accumulating parquets for process {process}")
        parquet_files = []
        for sample in process_samples_map[process]:
            parquet_files += glob.glob(
                f"{output_dir}/{sample}.parquet", recursive=True
            )
        # skip empty sample parquets; fall back to the first if all empty
        valid_parquets = [f for f in parquet_files if len(pd.read_parquet(f)) > 0]
        if not parquet_files:
            # No sample in this process wrote a parquet => every sample kept zero
            # events. Histograms/cutflows are already accumulated above; there is
            # simply nothing to concatenate, so skip <process>.parquet entirely
            # rather than crashing on parquet_files[0].
            logging.warning(
                f"No sample parquets for process {process}; all samples selected "
                f"zero events - skipping {process}.parquet"
            )
            process_df = None
        elif not valid_parquets:
            logging.warning(
                f"All sample parquets empty for process {process}; "
                f"using the first as a header-only fallback"
            )
            process_df = pd.read_parquet(parquet_files[0])
        else:
            process_df = dd.read_parquet(
                valid_parquets, engine="pyarrow", calculate_divisions=False
            ).compute()
        if process_df is not None:
            process_df.to_parquet(Path(output_dir) / f"{process}.parquet")

    # accumulate and save cutflows if requested
    if not nocutflow:
        accumulate_and_save_cutflows(
            process, process_samples_map, output_dir, categories
        )

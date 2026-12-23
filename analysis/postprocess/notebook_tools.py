"""Shared helpers of the notebooks in notebooks/utilities/ (see README.md, "Utility notebooks").

They only read the outputs of run_postprocess.py. Everything the notebooks write goes to
<outputs>/<workflow_dir>/<year>/utilities/<notebook>/, never on top of an existing output.
"""
import getpass
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import hist
import numpy as np
import pandas as pd
import yaml
from coffea.util import load

from analysis.filesets.utils import get_dataset_config
from analysis.postprocess.uncertainties import _event_level_key
from analysis.postprocess.utils import project_histograms

ERAS = {"2022": ["2022preEE", "2022postEE"], "2023": ["2023preBPix", "2023postBPix"]}
FLAVOURS = {"light": 0, "c": 4, "b": 5}  # hadronFlavour
FLAVOUR_COLOURS = {"light": "#3f90da", "c": "#ffa90e", "b": "#bd1f01"}
CATEGORY_AXES = (hist.axis.StrCategory, hist.axis.IntCategory)


# ------------------------------------------------------------------ locations
def outputs_root(override=None):
    """Same location as run_postprocess.py (OUTPUT_DIR)."""
    if override:
        return Path(override)
    if str(Path.cwd()).startswith("/eos"):
        user = getpass.getuser()
        return Path("/eos/user", user[0], user, "higgscharm", "outputs")
    return Path.cwd() / "outputs"


def find_files(folder, pattern):
    """Sorted matches, without the hidden .sys.v#.* version folders that EOS keeps."""
    folder = Path(folder)
    return sorted(f for f in folder.glob(pattern)
                  if not any(p.startswith(".") for p in f.relative_to(folder).parts))


class Outputs:
    """The postprocessed outputs of one workflow and year ("2022"/"2023" = both eras)."""

    def __init__(self, workflow, year, output_path=None, root=None):
        self.workflow, self.year = workflow, year
        workflow_dir = f"{workflow}__{output_path}" if output_path else workflow
        self.base = outputs_root(root) / workflow_dir
        self.dir = self.base / year
        self.eras = ERAS.get(year, [year])
        missing = [str(self.base / e) for e in self.eras if not (self.base / e).exists()]
        if missing:
            raise FileNotFoundError(f"no outputs in {missing}")

    def utility_dir(self, name):
        path = self.dir / "utilities" / name
        path.mkdir(parents=True, exist_ok=True)
        return path

    def lumi_text(self):
        with open("analysis/postprocess/luminosity.yaml") as f:
            lumi = yaml.safe_load(f)[self.year] * 1e-3
        energy = "13" if self.year.startswith("201") else "13.6"
        return rf"{lumi:.1f} fb$^{{-1}}$ ({self.year}, {energy} TeV)"

    def processed(self):
        """{process: {name: Hist}} from <year>_processed_histograms.coffea (for a full year
        without that file: the sum of the files of its eras)."""
        path = self.dir / f"{self.year}_processed_histograms.coffea"
        if path.exists():
            return load(path)
        contents = []
        for era in self.eras:
            path = self.base / era / f"{era}_processed_histograms.coffea"
            if not path.exists():
                raise FileNotFoundError(
                    f"{path} not found, run: python3 run_postprocess.py -w {self.workflow} "
                    f"-y {era} --postprocess (with the same --output_path)")
            # one histogram per variable: summing the full ones takes ~10 GB
            contents.append({p: project_histograms(h) for p, h in load(path).items()})
        summed = {}
        for process in dict.fromkeys(p for c in contents for p in c):
            parts = [c[process] for c in contents if process in c]
            summed[process] = {k: sum_eras([p[k] for p in parts if k in p]) for k in parts[0]}
        return summed

    def processes(self):
        """Processes with a full <process>.coffea in at least one era."""
        names = []
        for era in self.eras:
            known = {c["process"] for c in get_dataset_config(era).values()}
            names += [p for p in sorted(known) if p not in names
                      and (self.base / era / f"{p}.coffea").exists()]
        return names

    def process_histogram(self, process, axes):
        """Nominal + variations of one process, projected on `axes` (summed over eras).

        Read from <process>.coffea: only these files keep the correlations between
        variables (flavour x CvsL x CvsB ...); the processed file is projected to 1D.
        """
        found = []
        for era in self.eras:
            path = self.base / era / f"{process}.coffea"
            if not path.exists():
                continue
            content = load(path)[process]
            h = find_histogram(content, axes)
            found.append(h.project(*axes, *[n for n in ("category", "variation")
                                            if n in h.axes.name]))
            del content
        return sum_eras(found) if found else None


# ----------------------------------------------------------------- histograms
def find_histogram(histograms, axes):
    """The histogram that holds all these axes."""
    for h in histograms.values():
        if all(a in h.axes.name for a in axes):
            return h
    known = sorted({n for h in histograms.values() for n in h.axes.name})
    raise KeyError(f"no histogram holds {axes} together. If they do exist, they are in "
                   f"different histograms: put them in one entry of histogram_config.layout "
                   f"and rerun. Available axes: {known}")


def nominal(h, category=None, variation="nominal"):
    """Select one variation (zeros if a process was never filled) and category."""
    selection = {}
    if "variation" in h.axes.name:
        if variation not in list(h.axes["variation"]):
            return h[{"variation": sum}].project(
                *[n for n in h.axes.name if n not in ("variation", "category")]) * 0
        selection["variation"] = variation
    if "category" in h.axes.name:
        if category is None:
            raise ValueError(f"choose a category from {list(h.axes['category'])}")
        selection["category"] = category
    return h[selection] if selection else h


def total(h):
    """(sum of weights, sum of squared weights), under- and overflow included."""
    s = h.sum(flow=True)
    return (float(s.value), float(s.variance)) if hasattr(s, "variance") else (float(s), float(s))


def event_yield(histograms, category=None):
    """(sumw, sumw2) of a process or sample, from a histogram with one entry per event."""
    h = nominal(histograms[_event_level_key(histograms)], category)
    return total(h)


def _rebuild(h, labels):
    """h with the labels of its category axes replaced by labels[axis name] (a reordering
    or an extension). Bins are copied by label, new labels start at zero."""
    axes = []
    for ax in h.axes:
        if ax.name in labels:
            axes.append(type(ax)(labels[ax.name], name=ax.name, label=ax.label,
                                 growth=ax.traits.growth))
        else:
            axes.append(ax)
    out = hist.Hist(*axes, storage=h.storage_type())
    source, target = h.view(flow=True), out.view(flow=True)
    index = []
    for old, new in zip(h.axes, out.axes):
        if old.name in labels:
            position = {c: i for i, c in enumerate(new)}
            ix = [position[c] for c in old]
            if old.extent > len(old):  # overflow bin stays last
                ix.append(len(new))
        else:
            ix = range(old.extent)
        index.append(np.asarray(ix, dtype=int))
    target[np.ix_(*index)] = source
    return out


def sort_histogram_axes(h):
    """(histogram, changed): category axes in a fixed order, "nominal" first."""
    labels = {}
    for ax in h.axes:
        if isinstance(ax, CATEGORY_AXES):
            order = sorted(ax, key=lambda c: (c != "nominal", c))
            if order != list(ax):
                labels[ax.name] = order
    return (_rebuild(h, labels), True) if labels else (h, False)


def sum_eras(histograms):
    """Sum the same histogram of several eras. A variation that an era does not have
    (year-specific systematics) takes the nominal of that era, not zero."""
    filled = [h for h in histograms
              if "variation" not in h.axes.name or len(h.axes["variation"])]
    histograms = filled or histograms[:1]  # never filled in any era: keep the empty one
    if len(histograms) == 1:
        return histograms[0]
    names = [ax.name for ax in histograms[0].axes if isinstance(ax, CATEGORY_AXES)]
    union = {n: list(dict.fromkeys(c for h in histograms for c in h.axes[n])) for n in names}
    out = None
    for h in histograms:
        full = _rebuild(h, union)
        if "variation" in names:
            have = list(h.axes["variation"])
            axis = list(full.axes.name).index("variation")
            view = np.moveaxis(full.view(flow=True), axis, 0)
            order = list(full.axes["variation"])
            for i, variation in enumerate(order):
                if variation not in have and "nominal" in have:
                    view[i] = view[order.index("nominal")]
        out = full if out is None else out + full
    return out


# --------------------------------------------------------------------- tables
def describe(content, max_labels=6):
    """One row per axis of every histogram in a {name: Hist} dict."""
    rows = []
    for name, h in content.items():
        for ax in h.axes:
            if isinstance(ax, CATEGORY_AXES):
                labels = [str(c) for c in ax]
                binning = ", ".join(labels[:max_labels]) + (" ..." if len(labels) > max_labels else "")
            else:
                binning = f"{ax.edges[0]:g} to {ax.edges[-1]:g}"
            rows.append({"histogram": name, "axis": ax.name, "type": type(ax).__name__,
                         "bins": len(ax), "range / labels": binning})
    return pd.DataFrame(rows)


def yields_table(processed, category=None):
    """Nominal yield, MC statistical error, effective entries and #variations per process."""
    rows = {}
    for process, histograms in processed.items():
        value, variance = event_yield(histograms, category)
        key = _event_level_key(histograms)
        rows[process] = {
            "yield": value, "stat": np.sqrt(variance),
            "effective entries": value**2 / variance if variance else 0.0,
            "variations": len(histograms[key].axes["variation"]) - 1,
        }
    df = pd.DataFrame(rows).T
    mc = df.drop(index="Data", errors="ignore")
    order = mc.sort_values("yield", ascending=False)
    out = pd.concat([order, pd.DataFrame({"Total MC": {
        "yield": mc["yield"].sum(), "stat": np.sqrt((mc["stat"] ** 2).sum())}}).T])
    if "Data" in df.index:
        out.loc["Data"] = df.loc["Data"]
    out["variations"] = out["variations"].fillna(0).astype(int)
    return out


def bin_table(processed, variable, category=None):
    """Bin contents per process, Total MC, Data and Data/MC (flow bins shown when filled)."""
    columns, axis = {}, None
    for process, histograms in processed.items():
        h = nominal(find_histogram(histograms, [variable]), category).project(variable)
        columns[process], axis = h.view(flow=True)["value"], h.axes[0]
    if isinstance(axis, CATEGORY_AXES):
        bins = [str(c) for c in axis] + ["other"] * (axis.extent - len(axis))
    else:
        if isinstance(axis, hist.axis.Integer):
            bins = [f"{lo:g}" for lo in axis.edges[:-1]]
        else:
            bins = [f"{lo:g} - {hi:g}" for lo, hi in zip(axis.edges[:-1], axis.edges[1:])]
        bins = (["underflow"] if axis.traits.underflow else []) + bins
        bins += ["overflow"] if axis.traits.overflow else []
    df = pd.DataFrame(columns, index=pd.Index(bins, name=variable))
    data = df.pop("Data") if "Data" in df else None
    df["Total MC"] = df.sum(axis=1)
    if data is not None:
        df["Data"] = data
        df["Data/MC"] = df["Data"] / df["Total MC"].where(df["Total MC"] != 0)
    flow = df.index.isin(["underflow", "overflow", "other"])
    return df[~flow | (df.drop(columns="Data/MC", errors="ignore") != 0).any(axis=1)]


def job_table(outputs, sample, category, nthreads=8):
    """One row per job of a sample: sum of weights, cutflow before lumi x xsec, histogram sum."""
    files = [f for era in outputs.eras for f in find_files(outputs.base / era / sample, "*.coffea")]
    files = sorted(files, key=lambda f: (str(f.parent), len(f.stem), f.stem))
    if not files:
        raise FileNotFoundError(f"no job outputs for {sample} below {outputs.base}")

    def read(path):
        content = load(path)
        meta = content["metadata"]
        cutflow = {k: float(v) for k, v in meta.get(category, {}).get("cutflow", {}).items()}
        row = {"job": path.stem, "era": path.parent.parent.name, "sumw": float(meta["sumw"])}
        histograms = content.get("histograms")
        if histograms:
            row["histogram sum"], row["histogram sumw2"] = event_yield(histograms, category)
        row["filled"] = bool(histograms)
        return row, cutflow

    with ThreadPoolExecutor(nthreads) as pool:
        rows, cutflows = zip(*pool.map(read, files))
    jobs = pd.DataFrame(rows).set_index("job")
    return jobs, pd.DataFrame(cutflows, index=jobs.index).fillna(0.0)


def scaling_table(outputs, category, max_ratio=3.0, min_yield=1.0):
    """Histogram yield versus last cutflow step per sample (both lumi x xsec weighted).
    Samples below min_yield events in both are never called suspicious."""
    rows = []
    prefix = f"cutflow_{category}_"
    for era in outputs.eras:
        for path in find_files(outputs.base / era / category, f"{prefix}*.coffea"):
            sample = path.stem[len(prefix):]
            merged = outputs.base / era / f"{sample}.coffea"
            if not merged.exists():
                continue
            cuts = list(load(path)[sample].values())
            histograms = load(merged)
            # a process with the name of its only sample (ttHtoBB): {process: histograms}
            histograms = histograms.get(sample, histograms)
            try:
                value, variance = event_yield(histograms, category)
            except ValueError:  # never filled
                value, variance = 0.0, 0.0
            expected = float(cuts[-1]) if cuts else 0.0
            ratio = value / expected if expected else (np.nan if not value else np.inf)
            # no cut on the significance: absurd weights also give an absurd error.
            relevant = max(abs(value), abs(expected)) >= min_yield
            wrong = not np.isfinite(value) or (
                relevant and not 1 / max_ratio <= ratio <= max_ratio)
            rows.append({"era": era, "sample": sample, "histograms": value,
                         "stat": np.sqrt(variance), "cutflow": expected,
                         "ratio": ratio, "suspicious": wrong})
    return pd.DataFrame(rows).set_index("sample").sort_values(
        ["suspicious", "histograms"], ascending=False)


def top_norm_factor(processed, category=None, top=("tt", "Single Top")):
    """(factor, stat. error, numbers): (Data - other MC) / top MC in a top control region."""
    y = {p: event_yield(h, category) for p, h in processed.items()}
    data = y["Data"][0]
    top_mc, top_var = np.sum([y[p] for p in top if p in y], axis=0)
    other, other_var = np.sum([v for p, v in y.items() if p != "Data" and p not in top], axis=0)
    factor = (data - other) / top_mc
    error = np.sqrt(data + other_var + factor**2 * top_var) / top_mc
    return factor, error, {"Data": data, "top MC": top_mc, "other MC": other}


# ------------------------------------------------------------------- c tagging
def flavour_scores(outputs, flavour_axis, cvsl_axis, cvsb_axis, category=None, processes=None):
    """{flavour: array[CvsL, CvsB]} of the nominal MC (flow bins included) and the edges."""
    scores, edges = {}, None
    for process in processes or [p for p in outputs.processes() if p != "Data"]:
        h = outputs.process_histogram(process, [flavour_axis, cvsl_axis, cvsb_axis])
        if h is None:
            continue
        h = nominal(h, category).project(flavour_axis, cvsl_axis, cvsb_axis)
        edges = (h.axes[cvsl_axis].edges, h.axes[cvsb_axis].edges)
        view = h.view(flow=True)["value"]
        for name, flavour in FLAVOURS.items():
            block = view[list(h.axes[flavour_axis]).index(flavour)]
            scores[name] = scores.get(name, 0) + block
    return scores, edges


def tag_efficiency(scores, edges, cvsl_min, cvsb_min):
    """Fraction per flavour with CvsL > cvsl_min and CvsB > cvsb_min (moved to a bin edge)."""
    cuts, used = [], []
    for e, cut in zip(edges, (cvsl_min, cvsb_min)):
        i = int(np.argmin(np.abs(e - cut)))
        used.append(float(e[i]))
        cuts.append(i + 1 if i else 0)  # index 0 of the view is the underflow bin
    return ({f: s[cuts[0]:, cuts[1]:].sum() / s.sum() for f, s in scores.items()}, tuple(used))


# ----------------------------------------------------------------------- ROOT
def write_root(histograms, path, category=None, variables=None, variations=("nominal",)):
    """TH1D per <category>_<variable>_<variation>; variations=None writes all of them."""
    import uproot

    written = 0
    with uproot.recreate(path) as f:
        done = set()
        for h in histograms.values():
            names = [n for n in h.axes.name if n not in ("category", "variation")]
            categories = list(h.axes["category"]) if "category" in h.axes.name else [category]
            for variable in names:
                if variable in done or (variables and variable not in variables):
                    continue
                done.add(variable)
                kept = [n for n in ("category", "variation") if n in h.axes.name]
                small = h.project(variable, *kept)
                for cat in categories:
                    for variation in list(h.axes["variation"]):
                        if variations is not None and variation not in variations:
                            continue
                        one = nominal(small, cat, variation).project(variable)
                        if isinstance(one.axes[0], CATEGORY_AXES):  # no TH1 equivalent
                            n = len(one.axes[0])
                            plain = hist.Hist(hist.axis.Regular(n, 0, n, name=variable),
                                              storage=one.storage_type())
                            plain.view(flow=False)[...] = one.view(flow=False)
                            one = plain
                        f[f"{cat}_{variable}_{variation}"] = one
                        written += 1
    return written


# ------------------------------------------------------------------- outliers
def outlier_summary(values, thresholds):
    values = np.asarray(values, dtype=float)
    finite = values[np.isfinite(values)]
    row = {"entries": len(values), "NaN/inf": len(values) - len(finite),
           "max": finite.max() if len(finite) else np.nan}
    row.update({f"> {t:g}": int((finite > t).sum()) for t in thresholds})
    return row

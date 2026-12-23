"""Overview of the statistical and systematic uncertainties on the event yields.

For every category and process: the nominal yield, its MC statistical
uncertainty and the relative change of the yield under each systematic Up/Down
variation, plus the totals. Built from the postprocessed histograms
(run_postprocess.py --postprocess), so it needs no re-processing:

    python3 run_postprocess.py -w <workflow> -y <year> --uncertainties [VARIABLE]

The systematics and the processes each one applies to follow the uncertainty
band of the plots (CoffeaPlotter.band_variations / applies_to, i.e. the
workflow's combine settings), and Up/Down are combined into a total the same way
(one- vs two-sided, summed in quadrature over the systematics).
"""
import logging
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from coffea.util import load

from analysis.filesets.utils import get_workflow_key_process_map


def _event_level_key(histograms, variable=None):
    """Histogram used to count events.

    With a variable: the histogram holding that axis. Otherwise the most common
    nominal total over all histograms of the process: every per-event variable
    (met, dilepton mass, multiplicities, ...) gives the same total, while
    per-object histograms (one entry per jet, lepton, ...) do not.
    """
    if variable is not None:
        if variable in histograms:
            return variable
        for key, h in histograms.items():
            if variable in h.axes.name:
                return key
        raise KeyError(f"no histogram with axis {variable!r}; choose one of "
                       f"{sorted({a for h in histograms.values() for a in h.axes.name})}")
    totals = {}
    for key, h in histograms.items():
        if "variation" not in h.axes.name or "nominal" not in list(h.axes["variation"]):
            continue
        total = h[{"variation": "nominal"}].sum(flow=True)
        total = getattr(total, "value", total)
        totals[key] = float(f"{float(total):.6g}")
    if not totals:
        raise ValueError("no histogram with a nominal variation found")
    most_common = Counter(totals.values()).most_common(1)[0][0]
    candidates = [k for k, t in totals.items() if t == most_common]
    # smallest histogram of those: fastest to sum
    return min(candidates, key=lambda k: histograms[k].view(flow=True).size)


def _yields(histogram):
    """{variation: {category or None: (sum_w, sum_w2)}}, flow bins included."""
    names = list(histogram.axes.name)
    view = np.asarray(histogram.view(flow=True))
    if view.dtype.names:  # Weight storage
        w, w2 = view["value"], view["variance"]
    else:
        w, w2 = view, view
    keep = [names.index("variation")]
    if "category" in names:
        keep.append(names.index("category"))
    w = np.moveaxis(w, keep, list(range(len(keep))))
    w2 = np.moveaxis(w2, keep, list(range(len(keep))))
    summed = tuple(range(len(keep), w.ndim))
    w, w2 = w.sum(axis=summed), w2.sum(axis=summed)
    var_axis = histogram.axes["variation"]
    cat_axis = histogram.axes["category"] if "category" in names else None
    out = {}
    for i in range(len(var_axis)):
        variation = var_axis.value(i)
        if cat_axis is None:
            out[variation] = {None: (float(w[i]), float(w2[i]))}
        else:
            out[variation] = {
                cat_axis.value(j): (float(w[i, j]), float(w2[i, j]))
                for j in range(len(cat_axis))
            }
    return out


def _band_policy(workflow_config, year, variations):
    """The plotter's systematics selection and per-process policy."""
    from analysis.postprocess.plotter import CoffeaPlotter

    policy = object.__new__(CoffeaPlotter)  # only the policy methods are used
    policy.combine = getattr(workflow_config, "combine", None) or {}
    try:
        from analysis.sinks.slim_inputs import required_object_shifts
        policy.object_shifts = {
            s[: -len("Up")] if s.endswith("Up") else s[: -len("Down")]
            for s in required_object_shifts(workflow_config, year)
        }
    except Exception:
        policy.object_shifts = set()
    fit_systs = policy.combine.get("shape_systematics")
    if fit_systs:
        allowed = set(fit_systs) | policy.object_shifts
        variations = [v for v in variations if v in allowed]
    return variations, policy.applies_to


def _total_syst(nominal, ups, downs):
    """Up/down total like CoffeaPlotter.plot_uncert_band, for one number."""
    err2_up = err2_down = 0.0
    for up, down in zip(ups, downs):
        err_up, err_down = up - nominal, down - nominal
        up_is_up, down_is_down = err_up > 0, err_down < 0
        two_up = err_up**2 if up_is_up else err_down**2
        two_down = err_down**2 if up_is_up else err_up**2
        if up_is_up ^ down_is_down:  # one-sided: both move the same way
            err_max = max(two_up, two_down)
            err2_up += err_max if up_is_up else 0.0
            err2_down += err_max if down_is_down else 0.0
        else:
            err2_up += two_up
            err2_down += two_down
    return np.sqrt(err2_up), np.sqrt(err2_down)


def _percent(x, nominal):
    # relative to |yield|: a negative yield (negative MC weights) keeps the signs
    return 100.0 * x / abs(nominal) if nominal else np.nan


def _row(name, kind, nominal, sumw2, systs, ups, downs):
    stat = np.sqrt(sumw2)
    row = {"process": name, "type": kind, "yield": nominal, "stat": stat,
           "stat [%]": _percent(stat, nominal)}
    if kind == "data":
        return row
    syst_up, syst_down = _total_syst(nominal, ups, downs)
    row.update({
        "syst up [%]": _percent(syst_up, nominal),
        "syst down [%]": _percent(syst_down, nominal),
        "total up [%]": _percent(np.hypot(syst_up, stat), nominal),
        "total down [%]": _percent(np.hypot(syst_down, stat), nominal),
    })
    for syst, up, down in zip(systs, ups, downs):
        row[f"{syst} up [%]"] = _percent(up - nominal, nominal)
        row[f"{syst} down [%]"] = _percent(down - nominal, nominal)
    return row


def _load_histograms(year, output_dir, processes, variable):
    """{process: event-level histogram}, one process file in memory at a time
    (falls back to <year>_processed_histograms.coffea, e.g. for 2022/2023)."""
    output_dir = Path(output_dir)
    files = {p: output_dir / f"{p}.coffea" for p in processes}
    files = {p: f for p, f in files.items() if f.exists()}
    key = None
    histograms = {}
    if files:
        source = f"{len(files)} process files in {output_dir}"
        # an MC process first, to choose the histogram
        for process in sorted(files, key=lambda p: p == "Data"):
            content = load(files[process]).get(process)
            if not content:
                continue
            if key is None:
                key = _event_level_key(content, variable)
            if key in content:
                histograms[process] = content[key]
            del content
    else:
        processed = output_dir / f"{year}_processed_histograms.coffea"
        if not processed.exists():
            raise FileNotFoundError(
                f"No postprocessed histograms in {output_dir}. Please run:\n"
                f"  python3 run_postprocess.py -w <workflow> -y {year} --postprocess"
            )
        source = str(processed)
        content = load(processed)
        mc = [p for p in content if p != "Data" and content[p]]
        key = _event_level_key(content[mc[0]] if mc else content["Data"], variable)
        histograms = {p: h[key] for p, h in content.items() if h and key in h}
        del content
    logging.info(f"Uncertainties from {source}, using histogram {key!r} to count events")
    return histograms, key


def uncertainty_tables(workflow_config, year, output_dir, categories, blind=False,
                       variable=None):
    """{category: DataFrame}: one row per process (+ Total background, Total
    signal, Data), columns yield / stat / total syst / total / each syst (in %)."""
    key_process_map = get_workflow_key_process_map(workflow_config, year)
    processes = sorted(set(key_process_map.values()) | {"Data"})
    signals = {key_process_map[k] for k in workflow_config.datasets.get("signal", [])
               if k in key_process_map} | {"H+c"}
    histograms, _ = _load_histograms(year, output_dir, processes, variable)
    yields = {p: _yields(h) for p, h in histograms.items()}
    del histograms

    variations = sorted({
        v[: -len("Up")] for p, y in yields.items() if p != "Data"
        for v in y if v.endswith("Up") and f"{v[:-2]}Down" in y
    })
    systs, applies_to = _band_policy(workflow_config, year, variations)

    categories = list(categories)
    tables = {}
    for category in categories:
        rows = []
        totals = {"background": None, "signal": None}
        for process in sorted(yields, key=lambda p: (p == "Data", p in signals, p)):
            y = yields[process]
            if not y:  # never filled (empty variation axis): contributes nothing
                continue
            cat = category if category in next(iter(y.values())) else None
            nominal, sumw2 = y.get("nominal", {}).get(cat, (0.0, 0.0))
            if process == "Data":
                if not blind:
                    rows.append(_row("Data", "data", nominal, sumw2, [], [], []))
                continue
            ups, downs = [], []
            for syst in systs:
                has_up, has_down = f"{syst}Up" in y, f"{syst}Down" in y
                if has_up != has_down and category == categories[0]:
                    logging.warning(
                        f"{process}: only {syst}{'Up' if has_up else 'Down'} in the "
                        f"histograms; {syst} counted as 0 for this process (as in the plots)"
                    )
                if has_up and has_down and applies_to(syst, process):
                    ups.append(y[f"{syst}Up"][cat][0])
                    downs.append(y[f"{syst}Down"][cat][0])
                else:  # not affected: nominal enters the Up/Down sums
                    ups.append(nominal)
                    downs.append(nominal)
            kind = "signal" if process in signals else "background"
            rows.append(_row(process, kind, nominal, sumw2, systs, ups, downs))
            t = totals[kind]
            if t is None:
                totals[kind] = [nominal, sumw2, np.array(ups), np.array(downs)]
            else:
                t[0] += nominal
                t[1] += sumw2
                t[2] += np.array(ups)
                t[3] += np.array(downs)
        for kind in ("background", "signal"):
            if totals[kind] is not None:
                n, s2, ups, downs = totals[kind]
                rows.append(_row(f"Total {kind}", f"total {kind}", n, s2, systs,
                                 list(ups), list(downs)))
        tables[category] = pd.DataFrame(rows).set_index("process")
    return tables


def save_uncertainty_tables(tables, output_dir):
    """uncertainties.csv (all categories) + <category>/uncertainties_<category>.csv
    + uncertainties.xlsx (one sheet per category, if openpyxl is available)."""
    output_dir = Path(output_dir)
    for category, df in tables.items():
        category_dir = output_dir / str(category)
        category_dir.mkdir(parents=True, exist_ok=True)
        df.round(4).to_csv(category_dir / f"uncertainties_{category}.csv")
    combined = pd.concat({c: df for c, df in tables.items()}, names=["category"])
    combined.round(4).to_csv(output_dir / "uncertainties.csv")
    written = [output_dir / "uncertainties.csv"]
    try:
        with pd.ExcelWriter(output_dir / "uncertainties.xlsx") as writer:
            for category, df in tables.items():
                df.round(4).to_excel(writer, sheet_name=str(category)[:31])
        written.append(output_dir / "uncertainties.xlsx")
    except ImportError:
        logging.info("openpyxl not available: no uncertainties.xlsx")
    for category, df in tables.items():
        main = [c for c in ["type", "yield", "stat [%]", "syst up [%]", "syst down [%]",
                            "total up [%]", "total down [%]"] if c in df.columns]
        logging.info(f"Uncertainties for category {category}:\n"
                     f"{df[main].to_string(float_format=lambda x: f'{x:.3f}')}\n")
        syst_cols = [c for c in df.columns if c.endswith(" up [%]") and not c.startswith(("syst", "total"))]
        if "Total background" in df.index and syst_cols:
            bkg = df.loc["Total background"]
            largest = sorted(
                ((max(abs(bkg[c]), abs(bkg[c.replace(" up ", " down ")])), c[: -len(" up [%]")])
                 for c in syst_cols), reverse=True)[:8]
            logging.info("Largest systematics on the total background [%]: " +
                         ", ".join(f"{name} {size:.2f}" for size, name in largest))
    return written

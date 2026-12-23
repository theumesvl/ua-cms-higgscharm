"""
Overview of the corrections applied in a run, written next to the output file.

Corrections add entries to the weights container with add_summary_entries(weights, correction, entries).
For example, the trigger SFs add one entry per trigger with its status and the efficiency files used per leg.
The processor stores them in output["corrections_summary"] (a set of JSON strings, so they are merged over
chunks and files), and write_corrections_summary(output, path) writes
    <path>_corrections.txt   readable overview
    <path>_corrections.json  all entries
To add another correction to the overview, call add_summary_entries in that correction with its own entries
(dicts; "label" and "status" are shown on the first line, all other keys below it).
The overview has two sections, object corrections and event weights / corrections (key "type" of the entries).
summary_entries.py makes the entries of all corrections of the framework, the trigger SFs make their own (trigger.py).

One summary per year: every job calls write_year_corrections_summary(output, output_path), which merges the entries
(without the dataset) of all jobs of the year into <root>/outputs/<workflow>/<year>/<year>_corrections.txt and .json,
next to the outputs of the year (on EOS with --eos). runner.py --submit starts a new summary for each run of a year.
With a submission (runner.py / submit_condor.py --submit) the .txt and .json go into the folder
<root>/outputs/<workflow>/<year>/<date>_<time>_summary_essential_job_info/ of that run instead, together with the
fileset and workflow config (see analysis/utils/essential_job_info.py).
"""
import json
from collections import defaultdict
import hashlib
import os
from pathlib import Path


def add_summary_entries(weights, correction, entries):
    """Attach summary entries (dicts) for 'correction' to the weights container."""
    summary = getattr(weights, "corrections_summary", None)
    if summary is None:
        summary = []
        weights.corrections_summary = summary
    for entry in entries:
        summary.append({"correction": correction, **entry})


def corrections_summary_to_set(weights, **context):
    """Summary entries of the weights container as a set of JSON strings (a mergeable coffea accumulator)."""
    return {
        json.dumps({**context, **entry}, sort_keys=True, default=str)
        for entry in getattr(weights, "corrections_summary", [])
    }


def _format_value(value, indent):
    pad = " " * indent
    lines = []
    if isinstance(value, dict):
        for key, val in value.items():
            if isinstance(val, (dict, list)) and val:
                lines.append(f"{pad}{key}:")
                lines.extend(_format_value(val, indent + 4))
            else:
                lines.append(f"{pad}{key}: {val}")
    elif isinstance(value, list):
        for val in value:
            if isinstance(val, (dict, list)):
                lines.extend(_format_value(val, indent))
            else:
                lines.append(f"{pad}- {val}")
    else:
        lines.append(f"{pad}{value}")
    return lines


# sections of the overview, by the "type" of the entries (summary_entries.py); entries without a type (e.g. the trigger
# SFs) are event weights
SECTIONS = {
    "object": "OBJECT CORRECTIONS (jets, leptons, MET, event vetoes; applied before the event selection)",
    "event weight": "EVENT WEIGHTS / CORRECTIONS (applied to the selected events)",
}
# order of the corrections in a section (others follow alphabetically)
ORDER = [
    "tthMVA", "jerc", "met_xy", "muon_scale_smearing", "electron_scale_smearing", "met_lepton_propagation", "jetveto",
    "genWeight", "pileup", "partonshower", "lhepdf", "lhescale", "nnlops", "toppt", "higgs_hf", "hplusc_fs",
    "muon_sf", "electron_sf", "trigger", "ctagging", "ctagging_2d",
]


def write_corrections_summary(output, path):
    """Write <path>_corrections.txt and <path>_corrections.json from output["corrections_summary"]."""
    entries = [json.loads(entry) for entry in sorted(output.get("corrections_summary", set()))]
    _atomic_write(f"{path}_corrections.json", json.dumps(entries, indent=2, sort_keys=True))

    grouped = defaultdict(list)
    for entry in entries:
        entry = dict(entry)
        section = entry.pop("type", None) or "event weight"
        key = (section, entry.pop("correction", "?"), entry.pop("year", ""), entry.pop("dataset", ""))
        grouped[key].append(entry)

    def sort_key(key):
        section, correction, year, dataset = key
        return (list(SECTIONS).index(section) if section in SECTIONS else len(SECTIONS), section,
                ORDER.index(correction) if correction in ORDER else len(ORDER), correction, year, dataset)

    lines = ["CORRECTIONS SUMMARY", "=" * 100]
    if not entries:
        lines.append("No corrections added an entry to the summary.")
    current_section = None
    for key in sorted(grouped, key=sort_key):
        section, correction, year, dataset = key
        if section != current_section:
            current_section = section
            lines += ["", SECTIONS.get(section, section.upper()), "=" * 100]
        lines.append(f"[{correction} correction] year: {year}" + (f" dataset: {dataset}" if dataset else ""))
        for entry in sorted(grouped[key], key=lambda entry: entry.get("order", 0)):
            entry.pop("order", None)
            if "label" in entry:
                label = entry.pop("label")
            elif "trigger" in entry:
                label = f"[{entry.pop('flag', '')}] {entry.pop('trigger')}"
            else:
                label = ""
            status = entry.pop("status", "")
            lines.append(f"  {label}: {status}" if label else f"  {status}")
            lines.extend(_format_value(entry, 6))
        lines.append("-" * 100)
    _atomic_write(f"{path}_corrections.txt", "\n".join(lines) + "\n")
    print(f"Corrections summary written to {path}_corrections.txt and {path}_corrections.json")


def _atomic_write(path, text):
    """Write via a temporary file + rename, so that nobody (e.g. another job) ever reads a half-written file."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def year_summary_dir(output_path):
    """Output directory of the whole year: the job output_path is <root>/outputs/<workflow>/<year>/<dataset>."""
    return Path(output_path).parent


def reset_year_corrections_summary(year_dir):
    """Start a new corrections summary for a run of a year: forget the entries that earlier runs left in year_dir."""
    parts_dir = Path(year_dir) / ".corrections_summary"
    if parts_dir.is_dir():
        for part in parts_dir.glob("*.json"):
            part.unlink(missing_ok=True)


def write_year_corrections_summary(output, output_path):
    """
    Add the corrections of one job to the corrections summary of its year, next to the outputs of the year
    (<root>/outputs/<workflow>/<year>/, on EOS with --eos):
        <year>_corrections.txt    readable overview
        <year>_corrections.json   all entries
    The dataset is left out of the entries, so all jobs of a year give the same entries (or a few variants, e.g.
    data and MC), and the summary has the same size for 1 or 1000 jobs. Each distinct set of entries is stored once
    in .corrections_summary/<hash>.json, and every job rebuilds the overview from all of them: jobs running in
    parallel need no coordination, the overview of the last job contains everything.
    """
    year_dir = year_summary_dir(output_path)
    parts_dir = year_dir / ".corrections_summary"
    parts_dir.mkdir(parents=True, exist_ok=True)

    entries = set()
    for entry in output.get("corrections_summary", set()):
        entry = json.loads(entry)
        entry.pop("dataset", None)
        entries.add(json.dumps(entry, sort_keys=True, default=str))
    payload = json.dumps(sorted(entries), indent=1)
    part = parts_dir / f"{hashlib.sha1(payload.encode()).hexdigest()[:16]}.json"
    if not part.exists():
        _atomic_write(part, payload)

    merged = set()
    for part in parts_dir.glob("*.json"):
        try:
            merged.update(json.loads(part.read_text()))
        except (OSError, ValueError):
            continue  # removed or replaced meanwhile by another job
    # into the <date>_<time>_summary_essential_job_info/ folder of the submission, if there is one
    from analysis.utils.essential_job_info import current_info_dir

    target_dir = current_info_dir(year_dir) or year_dir
    write_corrections_summary({"corrections_summary": merged}, str(target_dir / year_dir.name))


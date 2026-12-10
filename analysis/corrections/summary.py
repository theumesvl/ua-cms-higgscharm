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
"""
import json
from collections import defaultdict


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


def write_corrections_summary(output, path):
    """Write <path>_corrections.txt and <path>_corrections.json from output["corrections_summary"]."""
    entries = [json.loads(entry) for entry in sorted(output.get("corrections_summary", set()))]
    with open(f"{path}_corrections.json", "w") as f:
        json.dump(entries, f, indent=2, sort_keys=True)

    grouped = defaultdict(list)
    for entry in entries:
        entry = dict(entry)
        key = (entry.pop("correction", "?"), entry.pop("year", ""), entry.pop("dataset", ""))
        grouped[key].append(entry)

    lines = ["CORRECTIONS SUMMARY", "=" * 100]
    if not entries:
        lines.append("No corrections added an entry to the summary.")
    for (correction, year, dataset), group in sorted(grouped.items()):
        lines.append(f"[{correction} correction]  year: {year}  dataset: {dataset}")
        for entry in group:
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
    with open(f"{path}_corrections.txt", "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Corrections summary written to {path}_corrections.txt and {path}_corrections.json")

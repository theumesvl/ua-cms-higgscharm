"""
Keep the files that define a submission together, next to the outputs of the year:
    <root>/outputs/<workflow>/<year>/<YYYY-MM-DD_HH-MM-SS>_summary_essential_job_info/   (date and time in Brussels)
        <year>_nanov<N>.yaml      fileset of the year        (copy of analysis/filesets/...)
        <workflow>.yaml           workflow configuration     (copy of analysis/workflows/...)
        <year>_corrections.txt    corrections summary        (written there by the jobs)
        <year>_corrections.json
runner.py --submit makes a new folder for each run of a workflow and year. submit_condor.py --submit on its own
makes one only the first time for that workflow and year, and reuses it afterwards.
The year directory holds a small file .essential_job_info with the name of the folder of the current run; the
jobs read it to know where to write the corrections summary (analysis/corrections/summary.py).
"""
import shutil
from datetime import datetime
from pathlib import Path

FOLDER_SUFFIX = "_summary_essential_job_info"
POINTER_FILE = ".essential_job_info"
ANALYSIS_DIR = Path(__file__).resolve().parents[1]


TIMEZONE = "Europe/Brussels"


def _now():
    """Current time in Brussels (the machine clock can be UTC, e.g. on coffea.casa); local time without tz data."""
    try:
        from zoneinfo import ZoneInfo

        return datetime.now(ZoneInfo(TIMEZONE))
    except Exception:  # noqa: BLE001
        return datetime.now()


def current_info_dir(year_dir):
    """Folder of the current run of year_dir, or None if there is none (yet)."""
    try:
        name = (Path(year_dir) / POINTER_FILE).read_text().strip()
    except OSError:
        return None
    folder = Path(year_dir) / name
    return folder if name and folder.is_dir() else None


def save_essential_job_info(year_dir, workflow, year, new=True):
    """
    Make <year_dir>/<date>_<time>_summary_essential_job_info/ and copy the fileset of the year and the workflow
    config into it. With new=False the folder of the current run is reused if there is one. Returns the folder.
    """
    year_dir = Path(year_dir)
    if not new:
        existing = current_info_dir(year_dir)
        if existing is not None:
            return existing

    from analysis.filesets.utils import get_nano_version

    folder = year_dir / f"{_now().strftime('%Y-%m-%d_%H-%M-%S')}{FOLDER_SUFFIX}"
    folder.mkdir(parents=True, exist_ok=True)
    sources = [
        ANALYSIS_DIR / "filesets" / f"{year}_nanov{get_nano_version(year)}.yaml",
        ANALYSIS_DIR / "workflows" / f"{workflow}.yaml",
    ]
    for source in sources:
        if source.is_file():
            shutil.copy2(source, folder / source.name)
        else:
            print(f"WARNING: {source} not found, not copied to {folder}")

    # point the jobs (and later submit_condor.py calls) to this folder
    pointer = year_dir / POINTER_FILE
    tmp = pointer.with_name(f"{POINTER_FILE}.tmp")
    tmp.write_text(folder.name + "\n")
    tmp.replace(pointer)
    print(f"Fileset, workflow config and corrections summary of this run go to {folder}")
    return folder

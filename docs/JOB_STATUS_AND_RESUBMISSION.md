# Checking job status and resubmitting failed jobs (TRAIN/RUN framework)

## TL;DR

| Script | Checks completeness | Resubmits |
|---|---|---|
| `jobs_status.py --mode train\|run` | yes, reports finished/missing per dataset | **yes** (interactive prompt) |
| `run_postprocess.py --mode train\|run` | yes, as a gate: refuses to merge if anything is missing | **no** |

Workflow:

```bash
# 1. Check status + resubmit missing jobs (answer y at the prompts);
#    repeat after the resubmitted jobs finish, until nothing is missing
python3 jobs_status.py -w hww -y 2022postEE --mode train --eos --output_format parquet

# 2. Merge (fails loudly if anything is still missing)
python3 run_postprocess.py -w hww -y 2022postEE --mode train
#    add --remerge to rebuild an already existing merged output
```

---

## 1. `jobs_status.py` — status + resubmission

`--mode` is **required**; it selects which prepared jobs to check. `--arm` is needed for
RUN jobs of an inclusive A/B workflow.

```bash
# TRAIN jobs  (condor/<workflow>__train/<year>)
python3 jobs_status.py -w hww -y 2022postEE --mode train --eos --output_format parquet

# RUN jobs    (condor/<workflow>__run/<year>)
python3 jobs_status.py -w hww -y 2022postEE --mode run --eos --output_format parquet

# RUN jobs for one signal arm  (condor/<workflow>__run_A/<year>)
python3 jobs_status.py -w hww -y 2022postEE --mode run --arm A --eos --output_format parquet
```

- Pass the **same** `-w`, `-y`, `--eos`, `--output_format` and `--output_root` used when the jobs
  were prepared with `runner.py`.
- **What it reports:** finished and missing jobs per dataset, by comparing `jobnum.txt` in each job
  folder with the output files found.
- **Safety check (`check_prepared_jobs`):** before counting anything, it reads each `arguments.json`
  and stops if the jobs were prepared for a different mode or output path. An
  `output_path ... != monitored ...` error means `--eos` / `--output_root` differ from preparation.
- **Use `--output_format parquet` for parquet jobs.** The default `coffea` also counts old
  `.coffea` stub files and gives wrong numbers.

### The two prompts (when jobs are missing)

1. **`Regenerate input filesets for these groups? (y/n)`**: reads the `.err` logs from the last
   `--hours_ago` hours (default 8), finds xrootd sites that failed, and rebuilds the filesets with
   those sites blacklisted. `--single_fetch` merges everything into a single `fetch.py` call.
2. **`Resubmit missing jobs now? (y/n)`**: for each affected dataset it writes `missing.txt`,
   keeps a one-time backup of the original submit file as `<job>_all.sub`, switches the `.sub`
   file from `jobnum.txt` to `missing.txt`, and runs `condor_submit`.

### Things to know

- **`--reset` no longer works.** It exits immediately; prepare TRAIN/RUN jobs again with `runner.py`.
- **The site blacklist can drop files.** It forgets earlier rounds, and each fileset lists only one
  copy of each file, so blacklisting a site removes its files from the fileset. Watch the file
  counts between rounds.
- **The `.sub` file stays edited.** After a resubmit it still points at `missing.txt`. To submit the
  full set again, copy `<job>_all.sub` back over it.
- **Separate TRAIN check:** `scripts/check_train_outputs.py --coffea ... --parquets ...` checks that
  the selected rows match between the coffea and parquet outputs. Run it after all jobs have
  finished; it doesn't resubmit anything.

---

## 2. `run_postprocess.py --mode train|run` — completeness gate, no resubmission

- **`--mode run`** (`analysis/postprocess/modes.py`, `merge_run`): goes through every prepared job
  folder under `condor/<workflow>__run[_<arm>]/<year>`. If any output is missing it stops with
  `N RUN job outputs missing, e.g. [...]` and merges nothing.
- **`--mode train`** (`modes.py`, `merge_train`): calls `freeze()`
  (`scripts/mva/build_slim_input_manifest.py`), which stops with `N expected markers are missing`
  if any job is incomplete, and also on stray or duplicate outputs. It then runs a dataset coverage
  check (`check_dataset_coverage`) before merging.

It never calls `condor_submit`. If the merged output already exists it won't overwrite it; pass
`--remerge` to rebuild it after a resubmission round.

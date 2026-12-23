# H+c

[![Codestyle](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

Python package for analyzing H+c events. The package uses a columnar framework to process input tree-based NanoAOD V12 files using [Coffea](https://coffeateam.github.io/coffea/) and [scikit-hep](https://scikit-hep.org) Python libraries.

- [Input filesets](#Input-filesets)
- [Workflows](#Workflows)
- [Local run](#Local-run)
- [Submit Condor jobs](#Submit-Condor-jobs)
- [Postprocessing](#Postprocessing)
- [Command-line options](#Command-line-options)
- [Event weights in cutflows and plots](#Event-weights-in-cutflows-and-plots)

### Development workflow
Please make a dedicated branch with your commits and make a PR to the main.

### Setup
- Lxplus
- Images
  - For filesets generation (used in make_filesets.py):
    - /cvmfs/unpacked.cern.ch/registry.hub.docker.com/coffeateam/coffea-dask-almalinux9:2025.10.1-py3.10
    - python version: 3.10
  - For running analysis:
    - /cvmfs/unpacked.cern.ch/registry.hub.docker.com/coffeateam/coffea-dask:latest-py3.9
    - python version: 3.9

### Input filesets
 

Each data-taking year or campaign has a corresponding config file in `analysis/filesets/<year>_<nano version>.yaml`, which defines the input datasets to process

```yaml
EGammaRun2022D:
  era: D
  query: EGamma/Run2022D-22Sep2023-v1/NANOAOD
  process: Data
  key: electron
  xsec: None
DYJetsToLL:
  era: mc
  query: DYJetsToLL_M-50_TuneCP5_13p6TeV-madgraphMLM-pythia8/Run3Summer22NanoAODv12-forPOG_130X_mcRun3_2022_realistic_v5-v2/NANOAODSIM
  process: DY+Jets
  key: dy_lo
  xsec: 5558.0
```

- **`era`**: Dataset era. For data, this is typically the run letter (e.g. `B`, `F`, etc.). For MC datasets use `"mc"`, and for signal datasets use `"signal"`.
- **`process`**: Process name used during postprocessing to group multiple datasets into the same physical process.
- **`key`**: Label that associates the dataset with a group defined in the workflow configuration under `datasets` (see next section).
- **`query`**: DAS path used to fetch the files for this dataset.
- **`xsec`**: Cross section in picobarns (pb). Should be `null` for data. Required for MC and signal samples in order to compute event weights.

The input filesets are generated automatically from these configuration files. This process ensures that the list of ROOT files used in each campaign reflects the datasets currently available in CMS Rucio/DAS. The central script is [`fetch.py`](https://github.com/ua-cms/higgscharm/blob/main/fetch.py), which orchestrates the creation of the filesets
```
usage: fetch.py [-h] [--year {2022preEE,2022postEE,2023preBPix,2023postBPix}] [--image IMAGE] [--samples [SAMPLES ...]]

options:
  -h, --help            show this help message and exit
  --year {2022preEE,2022postEE,2023preBPix,2023postBPix}
  --image IMAGE         Specifies the container image used to run the dataset discovery tools
  --samples [SAMPLES ...]
                        (Optional) List of samples to use. If omitted, all available samples will be used
```
These fileset definitions are the entry point for the analysis: they control which datasets are included, how they are grouped, and how they are weighted, ensuring a transparent and reproducible workflow across different campaigns.

### Workflows

A workflow defines the full configuration of an analysis: which datasets are used, how objects and events are selected, which corrections and weights are applied, and which histograms are produced. Workflows are stored as YAML files in the [`analysis/workflows`](https://github.com/ua-cms/higgscharm/tree/main/analysis/workflows) directory.

Each workflow YAML is organized into the following main sections:

- **`datasets`**: which samples to run over (referencing dataset *keys* defined in the filesets)
- **`object_selection`**: how to build and filter physics objects (muons, electrons, jets, etc.)
- **`event_selection`**: event-level cuts, triggers, and category definitions
- **`corrections`**: physics corrections and event weights  
- **`histogram_config`**: definition of output histograms

Together, these sections control the full behavior of the analysis pipeline. **You can find a detailed explanation of the structure of a workflow** [here](https://github.com/ua-cms/higgscharm/blob/dev/signal/analysis/workflows/README.md) 

The available workflows are:

* $Z\rightarrow \ell\ell$
    * `ztomumu`: Select events in a $Z\rightarrow \mu \mu$ region
    * `ztoee`: Select events in a $Z\rightarrow ee$ region
* $H\rightarrow ZZ \rightarrow 4\ell$
    * Signal region 
        * `zzto4l`: Select $H \rightarrow ZZ \rightarrow 4\ell$ events
    * Z+X background estimation
        * `zplusl_os`: Select $Z+\ell$ events (lepton fake rate estimation with the OS Method)
        * `zplusll_os`: Select $Z+\ell\ell$ events (Z+X estimation with the OS Method)
        * `zplusl_ss`: Select $Z+\ell$ events (lepton fake rate estimation with the SS Method)
        * `zplusll_ss`: Select $Z+\ell\ell$ events (Z+X estimation with the SS Method)
* $H(\rightarrow ZZ \rightarrow 4\ell)+c$
    *  `hplusc`: Select $H(\rightarrow ZZ \rightarrow 4\ell)+c$ events

The workflows (selections, variables, output histograms, triggers, etc) are defined through a configuration file located in `analysis/workflows/workflow/<workflow>.yaml`. [Here](https://github.com/deoache/higgscharm/blob/lxplus/analysis/workflows/README.md) you can find a detailed description on how to create the config file.


### Local run

To run locally, you can use the Coffea-Casa tool, which you can accessd [here](https://coffea.casa/hub/login?next=%2Fhub%2F) (**make sure to select the coffea 0.7.26 image**) (more info on coffea-casa [here](https://coffea-casa.readthedocs.io/en/latest/)). You can use the `tester.ipynb` notebook to test a workflow. There, you can select the year, dataset, output format (`coffea` for histograms or `parquet` for pandas DataFrames) and executor (`iterative` or `futures`). Feel free to add more datasets in case you need to run a particular workflow (and don't forget to use `root://xcache//` in order to be able to access the dataset).

This way, you can check that the workflow is running without issues before submitting batch jobs. It also allows you to interact with the output (whether histograms or DataFrames) to check that it makes sense and contains the expected information.



### Submit Condor jobs

**1. Log in to lxplus and clone the repository**

If you haven't done so already:
```bash
ssh <your_username>@lxplus.cern.ch

git clone https://github.com/ua-cms/higgscharm.git
cd higgscharm
```
**2. Initialize a valid CMS grid proxy**

To access remote datasets via xrootd, you need a valid grid proxy.

To generate the proxy:
```bash
voms-proxy-init --voms cms
```
If you're not registered in the CMS VO, follow these [instructions](https://twiki.cern.ch/twiki/bin/view/CMSPublic/SWGuideLcgAccess) to request access.


**3. Submit all datasets from a workflow**

Use [runner.py](https://github.com/deoache/higgscharm/blob/lxplus/runner.py) to submit jobs for a specific workflow and year. 
```bash
python3 runner.py --workflow <workflow> --year <year> --submit --eos
``` 

**Note**: It's recommended to add the `--eos` flag to save the outputs to your `/eos` area, so the postprocessing step can be done from [SWAN](https://swan-k8s.cern.ch/hub/spawn). In this case, **you need to clone the repo before submitting jobs** in [SWAN](https://swan-k8s.cern.ch/hub/spawn) (select the 105a release) in order to be able to run the postprocess.

You could use [submit_condor.py](https://github.com/deoache/bsm3g_coffea/blob/main/submit_condor.py) to submit jobs for a specific dataset:
```bash
python3 submit_condor.py --workflow <workflow> --dataset <dataset> --year <campaign> --submit --eos
```

**4. Monitor job status**

To continuously monitor your Condor jobs:
```bash
watch condor_q
```
To get a summary of missing, failed, or incomplete jobs, and resubmit them, use:
```bash
python3 jobs_status.py --workflow <workflow> --year <campaign> --mode <train|run> [--arm A|B] --eos --output_format parquet
```
`--mode` is required: it selects the prepared jobs in `condor/<workflow>__train/<year>` or
`condor/<workflow>__run[_<arm>]/<year>`. Pass the same `--eos`, `--output_root` and `--output_format`
used when preparing the jobs with `runner.py` (the script refuses to run otherwise). `--reset` is no longer supported.

This command will:
- Report total expected, completed, and missing jobs per dataset.
- Analyze recent xrootd-related errors on a per-dataset basis.
- Optionally regenerate input filesets for datasets with failing sites. By default, datasets are grouped by identical failing sites to minimize repeated fetches.
- Use the `--single_fetch` flag to merge all datasets with failing sites into a single group such that `fetch.py` is run only once.
- Optionally resubmit missing jobs (writes `missing.txt`, backs up the submit file as `*_all.sub`, then `condor_submit`).

Note: `run_postprocess.py --mode train|run` also verifies that every job finished, but only as a gate —
it refuses to merge if any output is missing and never resubmits. Loop `jobs_status.py` until nothing is
missing, then merge (add `--remerge` to rebuild an existing merged output).
See [docs/JOB_STATUS_AND_RESUBMISSION.md](docs/JOB_STATUS_AND_RESUBMISSION.md).


### Postprocessing

Once the Condor jobs are completed and all outputs are saved under the `outputs/` directory, you can run `run_postprocess.py` to aggregate results, compute cutflows, and generate plots
```bash
python3 run_postprocess.py --workflow <workflow> --year <year> --postprocess --plot --log
``` 

After running post-processing for the two campaigns of a particular year, you can use the same command (with `--year 2022` or `--year 2023`) to automatically combine both campaigns and compute joint results and plots.

Results will be saved to the same directory as the output files.

#### Automated Postprocessing
Instead of manually running `run_postprocess.py` for each workflow and year, you can use the helper script `run_full_postprocess.py` to automatically execute the postprocessing pipelines.

This script:

* Iterates over all years unless a specific year is provided.
* Runs all steps of `run_postprocess.py` depending on the workflow type.
* Adds special configurations (e.g. `--group_by` for the $Z\rightarrow \ell\ell$ workflows and `--pass_axis` for the `zplusl_X` workflows).
* Automatically produces plots and merged results for multi-campaign years (e.g. 2022, 2023).


### Command-line options

All job scripts share the processing-mode options of `analysis/processing_modes.py`.

#### `runner.py` (all datasets of a workflow) and `submit_condor.py` (one dataset)

| option | meaning |
|---|---|
| `-w`, `--workflow` | workflow to run (a file in `analysis/workflows/`, without `.yaml`). Required |
| `-y`, `--year` | campaign: `2016preVFP`, `2016postVFP`, `2017`, `2018`, `2022preEE`, `2022postEE`, `2023preBPix`, `2023postBPix`, `2024` |
| `-d`, `--dataset` | `submit_condor.py` only: the dataset (fileset key) to run over |
| `--nfiles` | number of ROOT files per job (default 15) |
| `--submit` | submit the jobs to Condor; without it the job files are only prepared in `condor/` |
| `--eos` | write the outputs to your `/eos` area |
| `--output_format` | `coffea` (default) or `parquet`. Plot mode: `coffea` gives histograms only, `parquet` gives the histograms plus per-event parquet files with all event weights (see [Event weights in cutflows and plots](#Event-weights-in-cutflows-and-plots)). Train mode always writes parquet, run mode always coffea. (`submit_condor.py` also accepts `root`, which is treated as `coffea`) |
| `-m`, `--memory` | memory requested per Condor job in MB (default 2000) |
| `--output_root` | absolute root replacing the default output area (`<root>/outputs/<workflow>__<mode>/<year>/<dataset>`) |
| `--output_root_url` | xrootd URL of `--output_root` for the parquet writes (needed for `/eos` roots outside `/eos/user`) |
| `--image` | `submit_condor.py` only: container image of the jobs |
| `--jobflavor` | `submit_condor.py` only: Condor job flavour (default `workday`) |
| `--mode` | `train` (slim trees for the MVA), `run` (templates scored with a registered model) or `plot` (control histograms of every `histogram_config` variable). Required |
| `--folds` | number of event folds for train/run (default 5) |
| `--arm` | run mode on an inclusive A/B workflow: `A` or `B` |
| `--model_manifest` | run mode: registered model `meta.yaml` (default: the one of the workflow) |
| `--allow_diagnostic_model` | allow diagnostic models for local tests (cannot be submitted) |
| `--store_event_weights` | plot mode, coffea output: also fill one histogram variation `no_<weight>` per event weight (all weights except that one), for `run_postprocess.py --exclude_weights`. Parquet outputs always store the weights, so the flag is not needed there. Not allowed in train/run mode |

With `--submit`, `runner.py` also starts a new corrections summary for the year and makes the folder
`<outputs of the year>/<YYYY-MM-DD_HH-MM-SS>_summary_essential_job_info/` (Brussels time) with copies of the fileset
and the workflow config; the jobs write the corrections summary (`<year>_corrections.txt` / `.json`) into it.
`submit_condor.py --submit` on its own makes this folder only the first time for a workflow and year.

#### `run_postprocess.py`

| option | meaning |
|---|---|
| `-w`, `--workflow` | workflow. Required |
| `-y`, `--year` | `2022preEE`, `2022postEE`, `2023preBPix`, `2023postBPix`, `2024`, or `2022` / `2023` to combine the two campaigns of a year. Required |
| `--postprocess` | merge the job outputs, normalise them, make the cutflows and the processed histograms |
| `--plot` | make the plots |
| `--log` | logarithmic y axis |
| `--yratio_limits LOW HIGH` | y range of the ratio panel (default `0.5 1.5`) |
| `--extension` | `pdf` (default) or `png` |
| `--group_by` | `process` (default) or a JSON dict with the axis to group by |
| `--pass_axis` | boolean axis to select (e.g. `is_passing_lepton`) |
| `--eos` | read the outputs from your `/eos` area |
| `--output_path` | `train` or `plot`: read `outputs/<workflow>__<output_path>/<year>` |
| `--output_format` | `coffea` (default): histograms of the jobs; `parquet`: refill the histograms from the per-event parquet files (needed for `--include_weights` and for more than one `--exclude_weights`) |
| `--nocutflow` | do not make the cutflow tables |
| `--skipmerging` | parquet: reuse the merged `<sample>.parquet` files of an earlier postprocessing (much faster when only the weight selection changes) |
| `--nworkers` | threads for the parquet merging (0 = min(16, ncpu)) |
| `--blind` | do not show data |
| `--include_weights W1 W2 ...` | apply ONLY these event weights (parquet outputs) |
| `--exclude_weights W1 W2 ...` | apply all event weights EXCEPT these. Parquet outputs: any number; coffea outputs: one weight, from the `no_<weight>` histograms of jobs run with `--store_event_weights` |
| `--mode` | `train` / `run`: check every job and merge the slim trees / RUN templates (instead of the plot postprocessing) |
| `--arm` | `--mode run` on an inclusive A/B workflow: the signal arm |
| `--jobs_dir` | prepared job directory (default `condor`) |
| `--output_root` | train/run: require all prepared jobs to write below this root |
| `--folds` | number of folds (default 5) |
| `--exclusions` | YAML `{sample: reason}` of MC samples knowingly left out of the coverage check |
| `--fileset_json` | frozen fileset JSON for the coverage check |
| `--remerge` | replace an existing merged output |
| `--ignore_missing` | continue with the job outputs that exist (partial results, not for final merges) |

### Event weights in cutflows and plots

**Weights block in the cutflow (plot mode).** After the last cut of each category the cutflow has one row
`× <weight>` per event weight: the selected yield after multiplying in the weights one by one, in the order in
which they are applied (`× genweight`, `× CMS_pileup_2022`, ..., the last row is the fully weighted yield). The step
from one row to the next is the effect of that weight. A process without a weight (e.g. `top_pt` outside tt) keeps
the yield of the row before; data has no weight rows. The object corrections are already applied in every row of
the cutflow; their effect is not shown separately (that would need extra selection passes).

**Storing the event weights (plot mode).**
- `--output_format parquet`: besides the histograms, every job writes for the selected events of every category
  a parquet file with the `histogram_config` variables (for multi-object variables only the first object), the
  event weights (one column `weight_<name>` per weight, `weight_nominal` and the variations
  `weight_<name>Up/Down`) and, per chunk, the `sumw_records` used for the normalisation. Only the nominal pass is
  stored, not the object-shifted ones.
  Files: `<output area>/outputs/<workflow>__plot/<year>/<dataset>/<category>/`.
- `--output_format coffea --store_event_weights`: the histograms get one extra variation `no_<weight>` per event
  weight (the nominal without that weight). Without the flag the coffea outputs are unchanged.

**Choosing the weights in the plots.** The names are the ones of the cutflow weight rows (also listed as `weight`
in the corrections summary), e.g. `genweight`, `CMS_pileup_2022`, `CMS_eff_m_id_2022`, `top_pt`:
```bash
# jobs
python3 runner.py -w hww -y 2022postEE --mode plot --output_format parquet --submit --eos
# all weights except top pT and the muon ID SF
python3 run_postprocess.py -w hww -y 2022postEE --output_path plot --output_format parquet --postprocess --plot --exclude_weights top_pt CMS_eff_m_id_2022
# only genWeight and pileup; --skipmerging reuses the merged parquets of the previous postprocessing
python3 run_postprocess.py -w hww -y 2022postEE --output_path plot --output_format parquet --postprocess --plot --skipmerging --include_weights genweight CMS_pileup_2022
# coffea outputs of jobs run with --store_event_weights: one weight left out
python3 run_postprocess.py -w hww -y 2022postEE --output_path plot --postprocess --plot --exclude_weights top_pt
```
With parquet outputs the up/down variations of the weights that are kept are rescaled to the selected nominal, and
the variations of left-out weights are dropped; with coffea outputs the variations stay those of the full weight.
The cutflow always shows the full weights block. A postprocessing with a weight selection writes to the same output
directory as a normal one: run it again without the options to go back to the full weights.

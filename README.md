# H+c

[![Codestyle](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

Python package for analyzing H+c events. The package uses a columnar framework to process input tree-based NanoAOD V12 files using [Coffea](https://coffeateam.github.io/coffea/) and [scikit-hep](https://scikit-hep.org) Python libraries.

- [Input filesets](#Input-filesets)
- [Workflows](#Workflows)
- [Local run](#Local-run)
- [Submit Condor jobs](#Submit-Condor-jobs)
- [Postprocessing](#Postprocessing)
- [Utility notebooks](#utility-notebooks)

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

#### Speed and memory (postprocessing)
`run_postprocess.py --postprocess` is built to stay under the 16 GB RAM of a SWAN session or an lxplus node:

* **Parallel samples**: samples (and then processes) are postprocessed in parallel, each in its own worker process that exits after one sample, so its memory is freed before the next one starts. Set the number of workers with `--njobs` (default: 4 for coffea outputs, 1 for parquet, never more than the CPUs of the session: a SWAN session has 4). Peak RAM is roughly `njobs x (mem_budget_gb + 1 GB)`, so keep `--njobs 4` or lower with the default budget.
* **Memory budget per worker**: `--mem_budget_gb` (default 2) caps how much memory the loaded job outputs of one sample may use at once. A sample that fits is loaded in one parallel batch; a larger one (e.g. `TTto2L2Nu`, ~200 MB of histograms per job) is loaded in several batches, each summed into a running total. Bigger budgets barely speed things up.
* **Loading threads**: `--nworkers` sets the threads used to load `.coffea` files (and to merge parquets). Default: about 8 threads in total, shared over the workers.
* **Fast histogram summing**: jobs fill category axes (e.g. `variation`) in a different order, which makes boost-histogram's `+=` very slow (~1 s per job file). Histograms are now summed with numpy after matching the category order (`fast_accumulate` in `analysis/postprocess/utils.py`, ~20x faster, identical results), and each job file is read only once.
* **Parallel plots**: `--plot` makes the plots of one category in parallel worker processes (`--njobs`, default 4). The workers share the histograms already loaded in memory instead of copying them. For `hww_top_CR` 2022postEE (53 plots), plotting went from 1m55s to 46s. More workers than CPUs only slows it down.
* **Timing**: the log ends with the time spent on postprocessing, plotting, the uncertainty table and in total, e.g. `Timing: postprocessing 1m04.4s, plotting 1m55.4s, total 2m59.8s`. The sample and process steps are also timed separately.

Example (`hww_top_CR`, 2022postEE, 1303 job files): about 1 min of postprocessing with a peak of ~9 GB (the previous code needed ~2 s per job file, i.e. ~45 min).

```bash
python3 run_postprocess.py -w hww_top_CR -y 2022postEE --output_path plot --postprocess --plot --njobs 4 --mem_budget_gb 2
```

**Parquet outputs** (`--output_format parquet`) use the same options. There, each worker holds a whole sample in a pandas DataFrame, so memory depends on the number of selected events rather than on `--mem_budget_gb`; that is why `--njobs` defaults to 1. For small selections, `--njobs 4` is safe: `hww_legacy_slim_ab_top_CR`, 2022preEE (1820 parquet shards) took 2m00s with `--njobs 4` (peak 6.7 GB) instead of 5m19s (peak 4.3 GB). For large selections, check the memory with `--njobs 2` first. On SWAN (pyarrow 11), merging parquets now falls back to `pa.concat_tables(..., promote=True)` instead of crashing on `promote_options`.

#### Uncertainty overview
To get a table of the statistical and systematic uncertainties on the yields, add `--uncertainties`. It runs alone, without `--postprocess` or `--plot`, as long as the postprocessed histograms already exist (about 6 s):
```bash
python3 run_postprocess.py -w hww_top_CR -y 2022postEE --output_path plot --uncertainties
```
It writes `uncertainties.csv` (all categories) and `uncertainties.xlsx` (one sheet per category) to the output directory, and `<category>/uncertainties_<category>.csv`. The log shows a short version, with the largest systematics on the total background. For every process, plus `Total background`, `Total signal` and `Data` (unless blinded), the columns are:

* `yield`: nominal yield (luminosity and cross-section weighted), `stat` and `stat [%]`: MC statistical uncertainty, sqrt(sum w^2); Poisson for data.
* `syst up/down [%]`: all systematics combined. `total up/down [%]`: systematics and statistics combined.
* `<systematic> up/down [%]`: signed change of the yield under that variation.

The systematics, which processes they apply to (e.g. no scale variations for tt when `combine` says `no_theory`) and the way Up/Down are combined (one- or two-sided, in quadrature) are the same as for the uncertainty band in the plots. Events are counted with a per-event histogram (one entry per event), chosen automatically; to choose one, give its variable: `--uncertainties met`. The yields are the ones the plots show, so they can differ from the cutflow tables, which are filled with different weights (in `hww_top_CR` 2022postEE, tt is 2188 here and 2344 in the cutflow; data agrees).

**EOS access and the PEM passphrase**: `analysis/utils/eos_io.py` lists `/eos` folders on the EOS server through XRootD, because the FUSE mount gave stale listings on lxplus. XRootD now uses Kerberos only (`XrdSecPROTOCOL=krb5`), so it never falls back to your grid certificate and never asks for its PEM passphrase. On SWAN, where you have no Kerberos ticket for `eosuser`, the listings use the FUSE mount. If authentication fails anywhere else, the listings switch to FUSE with a warning (run `kinit` to restore the server listings). To choose explicitly, set `EOS_IO_LISTING=server` or `EOS_IO_LISTING=fuse`.

#### Plot options
* `--signal_scale <factor>`: factor for the H+c signal line in the plots (default 10000; 0 = no signal line).
* `--denomUnit <GeV>`: variables with variable-width bins are shown as events per `<GeV>` (default 1, i.e. events / GeV).

#### Automated Postprocessing
Instead of manually running `run_postprocess.py` for each workflow and year, you can use the helper script `run_full_postprocess.py` to automatically execute the postprocessing pipelines.

This script:

* Iterates over all years unless a specific year is provided.
* Runs all steps of `run_postprocess.py` depending on the workflow type.
* Adds special configurations (e.g. `--group_by` for the $Z\rightarrow \ell\ell$ workflows and `--pass_axis` for the `zplusl_X` workflows).
* Automatically produces plots and merged results for multi-campaign years (e.g. 2022, 2023).

### Utility notebooks

Notebooks in [`notebooks/utilities/`](notebooks/utilities) to inspect, check and plot the outputs of `run_postprocess.py`. They replace the loose notebooks and scripts of the older versions of the framework.

| Notebook | In short |
| --- | --- |
| **Plots** | |
| [`jet_flavour_plots`](#jet_flavour_plots) | Data/MC plots with the MC split into light, c and b jets |
| [`cvsl_cvsb_2d`](#cvsl_cvsb_2d) | CvsL versus CvsB per jet flavour: heatmaps and scatter plot |
| [`ctag_efficiency_scan`](#ctag_efficiency_scan) | c-tagging efficiency and mistag rates versus the score cut |
| **Numbers** | |
| [`yields_and_bins`](#yields_and_bins) | Yield per process and bin-by-bin tables, saved as CSV |
| [`top_norm_factor`](#top_norm_factor) | Top normalisation factor from a top control region |
| [`job_event_counts`](#job_event_counts) | Cutflow before lumi x cross section, empty jobs, effective MC entries |
| **Checks** | |
| [`inspect_coffea`](#inspect_coffea) | What is inside a `.coffea` file |
| [`check_scaling`](#check_scaling) | Finds samples with a wrong normalisation |
| [`find_outliers`](#find_outliers) | Finds extreme, NaN or infinite values (e.g. MET) |
| **Conversion** | |
| [`coffea_to_root`](#coffea_to_root) | Histograms to ROOT files |
| [`sort_histogram_axes`](#sort_histogram_axes) | Copies of job files with the variations in a fixed order |

To sum several years and plot them together, use [`notebooks/combine_run3_years.ipynb`](notebooks/combine_run3_years.ipynb).

**How to use them**

1. Run `run_postprocess.py --postprocess` for the workflow and year.
2. Open the notebook in SWAN, change the settings in the first code cell (`WORKFLOW`, `YEAR`, `OUTPUT_PATH`, `CATEGORY`, ...) and run all cells.

`YEAR` is an era (`2022postEE`) or a full year (`2022`, `2023`), for which the two eras are summed. A systematic variation that exists in only one era takes the nominal of the other era.

Results are written to `<outputs>/<workflow>__<output_path>/<year>/utilities/<notebook>/`; existing outputs are never changed. The shared code is in `analysis/postprocess/notebook_tools.py`, with tests in `tests/test_notebook_tools.py`.

#### jet_flavour_plots
The usual data/MC plot with ratio and uncertainty band, with the MC split by hadron flavour instead of by process. It uses the plotter of the framework, so the style and the systematics are the same as with `--plot`. It ends with a table of the flavour composition of the MC.
* **Settings:** `PLOTS` lists the variables for each flavour axis; `LOG`, `YRATIO_LIMITS`, `EXTENSION`, `BLIND`.
* **Requirement:** the variable and the flavour axis are in the same entry of `histogram_config.layout` of the workflow.
* **Output:** one plot per variable.

#### cvsl_cvsb_2d
Shows where light, c and b jets lie in the CvsL-CvsB plane in the simulation: one heatmap per flavour with a common logarithmic scale, and one scatter plot with all three.
* **Settings:** the flavour, CvsL and CvsB axes; `PROCESSES` (all MC or a list); `N_POINTS` in the scatter plot.
* **Output:** two PNG files.

#### ctag_efficiency_scan
Efficiency for c jets and mistag rates for light and b jets, as a function of the cut on CvsL and on CvsB, and for one working point with both cuts. Cuts are moved to the nearest bin edge.
* **Settings:** the same axes as `cvsl_cvsb_2d`; `CVSL_MIN`, `CVSB_MIN` (the defaults are examples, not an official working point).
* **Output:** plot and CSV of the scan.
* **Careful:** the numbers hold for the jets in the selected events. If the selection already requires c-tagged jets (as `hww_top_CR` does), they are too high. The efficiency maps for the scale factors come from `notebooks/ctagging_efficiencies.ipynb`.

#### yields_and_bins
A table with the yield, MC statistical error, effective number of MC entries and number of variations of every process, and a bin-by-bin table (every process, total MC, data, data/MC) for each variable you choose.
* **Settings:** `VARIABLES`.
* **Output:** CSV files. For the systematic uncertainties on the yields, use `run_postprocess.py --uncertainties`.

#### top_norm_factor
Computes (data - other MC) / (tt + single top) with its statistical error, from the histograms and, as a cross-check, from the cutflow.
* **Settings:** `TOP_PROCESSES`; use a top control region as `CATEGORY`.
* **Output:** printed only. The factor is not applied anywhere, and should not be applied on top of a fit in which tt floats (`rate_params`).

#### job_event_counts
Reads the individual job files of a few samples: cutflow before the lumi x cross-section weight, jobs without selected events, and the effective number of MC entries behind the final yield.
* **Settings:** `SAMPLES`.
* **Careful:** for MC this cutflow is a sum of generator weights, not a raw number of events. Use the effective number of entries, (sum w)^2 / (sum w^2), to judge the MC statistics.

#### inspect_coffea
Lists the histograms, axes, binning, variations, metadata and cutflow of any `.coffea` output: a job, a sample, a process or a whole year.
* **Settings:** `FILE`, `PROCESS`, `HISTOGRAM`.

#### check_scaling
Compares the yield in the histograms of every sample with the last step of its cutflow, and marks samples that differ by more than a factor `MAX_RATIO`. It then shows the first suspicious sample job by job.
* **Settings:** `MAX_RATIO`; `MIN_YIELD`, below which a sample is ignored; `SAMPLE` to look at a specific sample.
* **Note:** histograms and cutflow use slightly different weights, so differences of tens of percent are normal.

#### find_outliers
Counts values above the given thresholds, and NaN or infinite values, of one variable in NanoAOD input files, in the parquet outputs (per object shift) and in the last histogram bin.
* **Settings:** `THRESHOLDS`; `NANO_FILES`, `NANO_BRANCH`; `PARQUET_SAMPLES`, `PARQUET_COLUMN`; `VARIABLE`.
* **Note:** the framework adds everything above the last bin edge to the last bin, so only the NanoAOD and parquet parts give exact values. Reading NanoAOD over XRootD needs a grid proxy.

#### coffea_to_root
Writes `<process>.root` with one TH1D per `<category>_<variable>_<variation>`, reads the files back to check that they are identical, and draws one variable from them.
* **Settings:** `VARIABLES`; `VARIATIONS` (nominal only by default); `PLOT_VARIABLE`.
* **Note:** the inputs for combine are made by `scripts/combine/`, not by this notebook.

#### sort_histogram_axes
Writes copies of job files in which `variation` starts with `nominal` and is otherwise alphabetical, and checks that every variation keeps its contents. `run_postprocess.py` does not need this; it is for code that selects variations by index.
* **Settings:** `SAMPLES`, `WRITE`.

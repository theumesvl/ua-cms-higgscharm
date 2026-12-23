import argparse
import gc
import glob
import json
import logging
import os
import subprocess
import sys
import time
from collections import defaultdict
from functools import partial
from pathlib import Path

import pandas as pd
import yaml

import matplotlib

matplotlib.use("Agg")  # plots only go to files, also from the parallel plot workers
from coffea.processor import accumulate
from coffea.util import load, save

from analysis.filesets.utils import (get_process_sample_map,
                                     get_workflow_key_process_map)
from analysis.postprocess.plotter import CoffeaPlotter
from analysis.postprocess.postprocessor import (run_parallel,
                                                save_histograms_by_process,
                                                save_histograms_by_sample)
from analysis.postprocess.utils import (available_cpus, clear_output_directory,
                                        combine_cutflows, combine_event_tables,
                                        df_to_latex,
                                        format_cutflow_with_efficiency,
                                        get_results_report,
                                        load_processed_histograms,
                                        merge_parquets_by_sample,
                                        merge_shifted_parquets_by_sample,
                                        print_header, setup_logger)
from analysis.workflows.config import WorkflowConfigBuilder

# (args does not exist yet at import time: look at sys.argv)
if str(Path.cwd()).startswith("/eos") or "--eos" in sys.argv:
    import getpass
    user = getpass.getuser()
    OUTPUT_DIR = Path("/eos/user", user[0], user, "higgscharm", "outputs")
else:
    OUTPUT_DIR = Path.cwd() / "outputs"

def parse_arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-w",
        "--workflow",
        dest="workflow",
        required=True,
        type=str,
        choices=[
            f.stem for f in (Path.cwd() / "analysis" / "workflows").glob("*.yaml")
        ],
        help="workflow to run",
    )
    parser.add_argument(
        "-y",
        "--year",
        required=True,
        choices=[
            "2022",
            "2023",
            "2022preEE",
            "2022postEE",
            "2023preBPix",
            "2023postBPix",
            "2024"
        ],
        help="Data year",
    )
    parser.add_argument(
        "--log", action="store_true", help="Enable log scale for y-axis"
    )
    parser.add_argument(
        "--postprocess", action="store_true", help="Enable postprocessing"
    )
    parser.add_argument("--plot", action="store_true", help="Enable plotting")
    parser.add_argument(
        "--yratio_limits",
        type=float,
        nargs=2,
        default=(0.5, 1.5),
        help="Set y-axis ratio limits",
    )
    parser.add_argument(
        "--extension",
        type=str,
        default="pdf",
        choices=["pdf", "png"],
        help="Output file extension for plots",
    )
    parser.add_argument(
        "--group_by",
        type=str,
        default="process",
        help="Axis to group by (e.g., 'process', or a JSON dict)",
    )
    parser.add_argument(
        "--pass_axis",
        type=str,
        default=None,
        help="Binary axis (e.g., 'is_passing_lepton')",
    )
    parser.add_argument(
        "--eos",
        action="store_true",
        help="Use outputs stored on eos. Useful when running the postprocessing from lxplus",
    )
    parser.add_argument(
        "--output_path",
        type=str,
        choices=["train", "plot"],
        default=None,
        help="read the outputs of jobs processed with --mode train|plot "
             "(outputs/<workflow>__<output_path>/<year>). Use --output_format parquet "
             "for train and coffea (default) for plot",
    )
    parser.add_argument(
        "--nocutflow", action="store_true", help="Enable postprocessing"
    )
    parser.add_argument(
        "--output_format",
        type=str,
        default="coffea",
        choices=["coffea", "parquet"],
        help="Format of output files",
    )
    parser.add_argument(
        "--skipmerging", action="store_true", help="Skip parquet outputs merging"
    )
    parser.add_argument(
        "--nworkers",
        type=int,
        default=0,
        help="Threads for parallel parquet merging (0 = min(16, ncpu)) and for "
             "loading .coffea outputs during --postprocess (0 = min(8, ncpu))",
    )
    parser.add_argument(
        "--uncertainties",
        nargs="?",
        const="auto",
        default=None,
        metavar="VARIABLE",
        help="Write an overview of the statistical and systematic uncertainties on the "
             "yields (uncertainties.csv/.xlsx) from the postprocessed histograms; works "
             "without --postprocess/--plot. Events are counted with a per-event histogram, "
             "chosen automatically unless VARIABLE is given",
    )
    parser.add_argument(
        "--njobs",
        type=int,
        default=0,
        help="Samples (and then processes) postprocessed in parallel, each in its own "
             "process (0 = 4 for coffea outputs, 1 for parquet), and plots made in parallel "
             "(0 = 4). Capped by the CPUs of the session (4 on SWAN). RAM ~ njobs x "
             "(mem_budget_gb + 1 GB): keep njobs <= 4 with the default budget on a 16 GB machine",
    )
    parser.add_argument(
        "--mem_budget_gb",
        type=float,
        default=2.0,
        help="RAM (GB) that loaded .coffea outputs may use at once during --postprocess "
             "(default 2). Samples that fit are loaded and summed in one parallel batch; "
             "larger ones in several batches. Keep well below the 16 GB limit",
    )
    parser.add_argument("--blind", action="store_true", help="Blind data")
    parser.add_argument(
        "--signal_scale",
        type=float,
        default=10000,
        help="--plot: factor for the H+c signal line (default 10000, 0 = no signal line)",
    )
    parser.add_argument(
        "--denomUnit",
        type=float,
        default=1,
        help="--plot: show variables with variable-width bins as events per <denomUnit> GeV "
             "(default 1)",
    )
    parser.add_argument(
        "--mode",
        choices=["train", "run"],
        default=None,
        help="train: check every job and merge the slim trees per sample/shift; "
             "run: check every job and merge the RUN template outputs",
    )
    parser.add_argument("--arm", choices=["A", "B"], default=None,
                        help="--mode run on an inclusive A/B workflow: the signal arm of the jobs")
    parser.add_argument("--jobs_dir", default="condor", help="prepared job directory (default: ./condor)")
    parser.add_argument("--output_root", default=None,
                        help="TRAIN/RUN: require all prepared jobs to write below this campaign root")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--exclusions", default=None,
                        help="YAML {sample: reason} of MC samples knowingly left out of coverage")
    parser.add_argument("--fileset_json", default=None, help="frozen fileset JSON for the coverage check")
    parser.add_argument("--remerge", action="store_true",
                        help="replace an existing merged output (rebuilt from the job outputs)")
    parser.add_argument("--ignore_missing", action="store_true",
                        help="proceed with whatever job outputs exist (unfinished/failed jobs are "
                             "skipped with a warning). Partial results: NOT for final merges")

    return parser.parse_args()


def check_output_dir(workflow: str, year: str, output_path) -> Path:
    """
    Verify that the output directory exists for the given workflow and year.
    - For years 2022 and 2023, both pre/post sub-year directories must exist
      before creating the parent directory.
    - Returns the valid Path if successful.
    - Raises FileNotFoundError if required directories are missing.
    """
    if args.output_path:
        workflow_dir = f"{workflow}__{args.output_path}"
    else:
        workflow_dir = workflow
    output_dir = OUTPUT_DIR / workflow_dir / year

    if output_dir.exists():
        return output_dir

    # Years that require both pre and post subdirectories
    aux_map = {
        "2022": ["2022preEE", "2022postEE"],
        "2023": ["2023preBPix", "2023postBPix"],
    }

    if year in aux_map:
        pre_year, post_year = [OUTPUT_DIR / workflow_dir / y for y in aux_map[year]]

        # Collect missing subdirectories
        missing = [str(p) for p in (pre_year, post_year) if not p.exists()]
        if missing:
            raise FileNotFoundError(
                f"Missing required directories for year {year}: {', '.join(missing)}"
            )

        # Create the parent directory if both pre and post exist
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir

    # Case for sub-years or any other invalid year
    raise FileNotFoundError(f"Could not find outputs at {output_dir}")


def format_duration(seconds: float) -> str:
    minutes, seconds = divmod(seconds, 60)
    return f"{int(minutes)}m{seconds:04.1f}s"


def get_sample_name(filename: str, year: str) -> str:
    """return sample name from filename"""
    sample_name = Path(filename).stem
    if sample_name.rsplit("_")[-1].isdigit():
        sample_name = "_".join(sample_name.rsplit("_")[:-1])
    return sample_name.replace(f"{year}_", "")


def load_year_histograms(workflow: str, year: str):
    """load and merge histograms from pre/post years"""
    aux_map = {
        "2022": ["2022preEE", "2022postEE"],
        "2023": ["2023preBPix", "2023postBPix"],
    }
    pre_year, post_year = aux_map[year]
    base_path = OUTPUT_DIR / workflow
    pre_file = base_path / pre_year / f"{pre_year}_processed_histograms.coffea"
    post_file = base_path / post_year / f"{post_year}_processed_histograms.coffea"
    return accumulate([load(pre_file), load(post_file)])


def load_histogram_file(path: Path):
    return load(path) if path.exists() else None


def plot_variable(variable: str, group_by, histogram_config) -> bool:
    """decide whether to plot a given variable under group_by mode"""
    if isinstance(group_by, str) and group_by == "process":
        return True
    for hist_key, variables in histogram_config.layout.items():
        if variable in variables and group_by["name"] in variables:
            return group_by["name"] != variable
    return False


if __name__ == "__main__":
    args = parse_arguments()
    t_start = time.perf_counter()

    if args.eos:
        parts = OUTPUT_DIR.parts
        i = parts.index("user")
        OUTPUT_DIR = Path("/eos", *parts[i:i + 3], "higgscharm", "outputs")

    if args.mode is not None:
        logging.basicConfig(level=logging.INFO, format="%(message)s")
        from analysis.postprocess.modes import merge_train, merge_run
        if args.mode == "train":
            if args.ignore_missing:
                raise SystemExit("--ignore_missing is not supported with --mode train "
                                 "(SlimInputs proves coverage against every job marker)")
            dest, summary = merge_train(args.workflow, args.year, args.jobs_dir, args.folds,
                                        args.exclusions, args.fileset_json, args.remerge, args.output_root)
            print(f"{dest}: {summary['markers']} jobs, {len(summary['rows'])} merged trees")
        else:
            print(merge_run(args.workflow, args.year, args.arm, args.jobs_dir, args.remerge,
                            args.exclusions, args.fileset_json, args.output_root,
                            ignore_missing=args.ignore_missing))
        raise SystemExit(0)

    try:
        group_by = json.loads(args.group_by)
    except json.JSONDecodeError:
        group_by = args.group_by

    output_dir = check_output_dir(args.workflow, args.year, args.output_path)
    clear_output_directory(output_dir, "txt")
    setup_logger(output_dir)

    config_builder = WorkflowConfigBuilder(workflow=args.workflow)
    workflow_config = config_builder.build_workflow_config()
    histogram_config = workflow_config.histogram_config
    event_selection = workflow_config.event_selection
    categories = event_selection["categories"]
    processed_histograms = None

    if "data" not in workflow_config.datasets:
        args.blind = True

    if args.postprocess and (args.year not in ["2022", "2023"]):
        print_header(f"Running postprocess for {args.year}")
        logging.info(f"Reading outputs from: {output_dir}")

        output_files = [
            f
            for f in glob.glob(f"{output_dir}/*/*.coffea", recursive=True)
            if not Path(f).stem.startswith("cutflow")
            and not Path(f).stem.startswith("processed")
        ]

        grouped_outputs = defaultdict(list)
        for output_file in output_files:
            sample_name = get_sample_name(output_file, args.year)
            grouped_outputs[sample_name].append(output_file)

        # alternative samples (e.g. tt hDamp Up/Down, combine.alternative_samples) are
        # replacements for a nominal sample, not extra backgrounds: stacking them
        # would double-count tt. Keep them out of the cutflow/plots.
        combine_cfg = getattr(workflow_config, "combine", None) or {}
        if combine_cfg.get("alternative_samples"):
            from scripts.combine.alternative_templates import alternative_sample_names
            alternatives = alternative_sample_names(combine_cfg) & set(grouped_outputs)
            for sample in sorted(alternatives):
                logging.info(f"Skipping alternative sample {sample} (combine.alternative_samples)")
                del grouped_outputs[sample]

        process_samples_map = get_process_sample_map(grouped_outputs.keys(), args.year)

        if args.output_format == "parquet":
            if not args.skipmerging:
                merge_parquets_by_sample(
                    output_dir, args.year, categories, max_workers=args.nworkers,
                    ignore_missing=args.ignore_missing,
                )
                # object-shift parquets (object_shifts: true) -> <shift>/<sample>.parquet
                merge_shifted_parquets_by_sample(
                    output_dir, args.year, categories, max_workers=args.nworkers,
                    ignore_missing=args.ignore_missing,
                )

        # samples (then processes) in parallel worker processes; loading threads
        # per worker so that all workers together use ~min(8, ncpu) threads
        njobs = args.njobs or (min(4, available_cpus()) if args.output_format == "coffea" else 1)
        nthreads = args.nworkers or max(2, min(8, available_cpus()) // njobs)
        # largest samples first, so the long ones do not end up running alone
        samples = sorted(grouped_outputs, key=lambda s: len(grouped_outputs[s]), reverse=True)
        logging.info(
            f"Postprocessing {len(samples)} samples with {njobs} parallel job(s), "
            f"{nthreads} loading thread(s) each, {args.mem_budget_gb} GB budget each"
        )
        t_samples = time.perf_counter()
        missing_variables = set()
        for sample_missing in run_parallel(
            partial(save_histograms_by_sample, grouped_outputs),
            samples,
            njobs,
            year=args.year,
            output_dir=output_dir,
            categories=categories,
            workflow_config=workflow_config,
            nocutflow=args.nocutflow,
            output_format=args.output_format,
            skipmerging=args.skipmerging,
            ignore_missing=args.ignore_missing,
            mem_budget_gb=args.mem_budget_gb,
            nthreads=nthreads,
        ):
            missing_variables |= sample_missing
        logging.info(f"Samples done in {format_duration(time.perf_counter() - t_samples)}")

        # variables absent from (some) sample outputs are not plotted (see --plot)
        with open(output_dir / "missing_variables.json", "w") as f:
            json.dump(sorted(missing_variables), f, indent=1)
        if missing_variables:
            logging.info(
                f"Variables missing from the outputs (will not be plotted): "
                f"{sorted(missing_variables)}"
            )

        t_processes = time.perf_counter()
        run_parallel(
            save_histograms_by_process,
            list(process_samples_map),
            njobs,
            output_dir=output_dir,
            process_samples_map=process_samples_map,
            categories=categories,
            nocutflow=args.nocutflow,
            output_format=args.output_format,
            mem_budget_gb=args.mem_budget_gb,
            nthreads=nthreads,
        )
        logging.info(f"Processes done in {format_duration(time.perf_counter() - t_processes)}")

        processed_histograms = load_processed_histograms(
            args.year,
            output_dir,
            process_samples_map,
            # one histogram per variable is enough for the standard plots; these
            # options and workflows need the correlations between variables
            project=(
                group_by == "process"
                and not args.pass_axis
                and not args.workflow.startswith(("zplus", "zto", "ctag_eff"))
            ),
        )

        for category in categories:
            logging.info(f"category: {category}")
            category_dir = output_dir / str(category)

            if not args.nocutflow:
                print_header(f"Cutflow")
                cutflow_df = pd.DataFrame()
                for process in process_samples_map:
                    cutflow_file = category_dir / f"cutflow_{category}_{process}.csv"
                    cutflow_df = pd.concat(
                        [cutflow_df, pd.read_csv(cutflow_file, index_col=[0])], axis=1
                    )

                columns_to_drop = []
                key_process_map = get_workflow_key_process_map(
                    workflow_config, args.year
                )
                if "signal" in workflow_config.datasets:
                    signal_keys = [k for k in workflow_config.datasets["signal"]]
                    signals = [key_process_map[key] for key in signal_keys]
                    columns_to_drop += signals

                if not args.blind:
                    columns_to_drop += ["Data"]

                total_background = cutflow_df.drop(columns=columns_to_drop).sum(axis=1)
                cutflow_df["Total Background"] = total_background

                cutflow_index = event_selection["categories"][category]
                cutflow_df = cutflow_df.loc[cutflow_index]

                if not args.blind:
                    to_process = ["Data", "Total Background"]
                else:
                    to_process = ["Total Background"]
                cutflow_df = cutflow_df[
                    to_process
                    + [
                        process
                        for process in cutflow_df.columns
                        if process not in to_process
                    ]
                ]
                logging.info(
                    f'{cutflow_df.applymap(lambda x: f"{x:.3f}" if pd.notnull(x) else "")}\n'
                )
                cutflow_df.to_csv(f"{category_dir}/cutflow_{category}.csv")
                logging.info("\n")

            if args.workflow in ["ztoee", "ztomumu"]:
                print_header(f"Results")
                results_df = get_results_report(
                    processed_histograms,
                    workflow_config,
                    category,
                    columns_to_drop,
                    args.blind,
                )
                logging.info(
                    results_df.applymap(lambda x: f"{x:.5f}" if pd.notnull(x) else "")
                )
                logging.info("\n")
                results_df.to_csv(f"{category_dir}/results_{category}.csv")

                # save latex table
                latex_table = df_to_latex(results_df, args.blind)
                with open(category_dir / f"results_{category}.txt", "w") as f:
                    f.write(latex_table)

    if args.year in ["2022", "2023"]:
        if args.postprocess:
            print_header(f"Running postprocess for {args.year}")
            # load and accumulate processed histograms
            processed_histograms = load_year_histograms(args.workflow, args.year)
            save(
                processed_histograms,
                f"{output_dir}/{args.year}_processed_histograms.coffea",
            )
            identifier = "EE" if args.year == "2022" else "BPix"
            for category in categories:
                logging.info(f"category: {category}")
                category_dir = OUTPUT_DIR / args.workflow / args.year / category
                if not category_dir.exists():
                    category_dir.mkdir(parents=True, exist_ok=True)
                if args.workflow in ["ztoee", "ztomumu"]:
                    # load and combine results tables
                    results_pre = pd.read_csv(
                        OUTPUT_DIR
                        / args.workflow
                        / f"{args.year}pre{identifier}"
                        / category
                        / f"results_{category}.csv",
                        index_col=0,
                    )
                    results_post = pd.read_csv(
                        OUTPUT_DIR
                        / args.workflow
                        / f"{args.year}post{identifier}"
                        / category
                        / f"results_{category}.csv",
                        index_col=0,
                    )
                    combined_results = combine_event_tables(
                        results_pre, results_post, args.blind
                    )

                    print_header(f"Results")
                    logging.info(
                        combined_results.applymap(
                            lambda x: f"{x:.5f}" if pd.notnull(x) else ""
                        )
                    )
                    logging.info("\n")

                    combined_results.to_csv(category_dir / f"results_{category}.csv")

                    # save latex table
                    latex_table = df_to_latex(combined_results, args.blind)
                    with open(category_dir / f"results_{category}.txt", "w") as f:
                        f.write(latex_table)

                # load and combine cutflow tables
                if not args.nocutflow:
                    print_header(f"Cutflow")
                    cutflow_pre = pd.read_csv(
                        OUTPUT_DIR
                        / args.workflow
                        / f"{args.year}pre{identifier}"
                        / category
                        / f"cutflow_{category}.csv",
                        index_col=0,
                    )
                    cutflow_post = pd.read_csv(
                        OUTPUT_DIR
                        / args.workflow
                        / f"{args.year}post{identifier}"
                        / category
                        / f"cutflow_{category}.csv",
                        index_col=0,
                    )
                    combined_cutflow = combine_cutflows(cutflow_pre, cutflow_post)
                    combined_cutflow.to_csv(category_dir / f"cutflow_{category}.csv")
                    logging.info(
                        combined_cutflow.applymap(
                            lambda x: f"{x:.2f}" if pd.notnull(x) else ""
                        )
                    )
                    logging.info("\n")

                    # compute efficiencies
                    print_header(f"Efficiency")
                    eff_df = pd.DataFrame(index=combined_cutflow.index)
                    for col in combined_cutflow.columns:
                        eff_df[col] = (
                            combined_cutflow[col] / combined_cutflow[col].iloc[0] * 100
                        )
                    eff_df.to_csv(category_dir / f"eff_{category}.csv")
                    logging.info(eff_df)
                    logging.info("\n")

                    cutflow_eff = format_cutflow_with_efficiency(
                        combined_cutflow, eff_df
                    )
                    cutflow_eff.to_csv(category_dir / f"cutflow_eff_{category}.csv")

    t_plot = time.perf_counter()
    if args.plot:
        subprocess.run("python3 analysis/postprocess/build_color_map.py", shell=True)
        if not args.postprocess:
            postprocess_file = output_dir / f"{args.year}_processed_histograms.coffea"
            processed_histograms = load_histogram_file(postprocess_file)
            if processed_histograms is None:
                raise ValueError(
                    f"Postprocess file not found. Please run:\n"
                    f"  'python3 run_postprocess.py -w {args.workflow} -y {args.year} --postprocess'"
                )

        missing_variables_file = output_dir / "missing_variables.json"
        skip_variables = (
            set(json.loads(missing_variables_file.read_text()))
            if missing_variables_file.exists()
            else set()
        )
        print_header(f"Running plotter for {args.year}")
        plotter = CoffeaPlotter(
            workflow=args.workflow,
            processed_histograms=processed_histograms,
            year=args.year,
            output_dir=output_dir,
            group_by=group_by,
            pass_axis=args.pass_axis,
        )
        plotter.bin_unit = args.denomUnit
        for category in categories:
            logging.info(
                f"Plotting histograms by '{group_by if group_by == 'process' else group_by['name']}' for category '{category}'"
            )
            variables_to_plot = []
            for variable in workflow_config.histogram_config.variables:
                if variable in skip_variables:
                    logging.info(f"{variable}: not in the outputs, skipping")
                    continue
                if args.pass_axis:
                    if variable == args.pass_axis:
                        continue
                    if histogram_config.layout == "individual":
                        print("There's only individual axes!")
                        break
                    proceed = False
                    for key, variables in histogram_config.layout.items():
                        if (variable in variables) and (args.pass_axis in variables):
                            proceed = True
                            break
                    if not proceed:
                        continue
                if plot_variable(variable, group_by, workflow_config.histogram_config):
                    variables_to_plot.append(variable)

            def plot_one(variable, category=category):
                logging.info(variable)
                plotter.plot_histograms(
                    variable=variable,
                    category=category,
                    yratio_limits=args.yratio_limits,
                    log=args.log,
                    extension=args.extension,
                    blind=args.blind,
                    signal_scale=args.signal_scale,
                )

            # one plot per variable, in parallel forked workers that share the
            # histograms loaded above (copy-on-write, no extra memory per worker)
            run_parallel(plot_one, variables_to_plot, args.njobs or min(4, available_cpus()),
                         fresh_workers=False)
            if args.workflow.startswith("zplusl_"):
                plotter.plot_fake_rate(category)
            subprocess.run(
                f"tar -zcvf {output_dir}/{category}/{args.workflow}_{args.year}_plots.tar.gz {output_dir}/{category}/*.{args.extension}",
                shell=True,
            )

    t_uncertainties = time.perf_counter()
    if args.uncertainties:
        from analysis.postprocess.uncertainties import (save_uncertainty_tables,
                                                        uncertainty_tables)
        print_header(f"Uncertainties for {args.year}")
        tables = uncertainty_tables(
            workflow_config,
            args.year,
            output_dir,
            categories,
            blind=args.blind,
            variable=None if args.uncertainties == "auto" else args.uncertainties,
        )
        for path in save_uncertainty_tables(tables, output_dir):
            logging.info(f"Saved {path}")

    t_end = time.perf_counter()
    timing = []
    if args.postprocess:
        timing.append(f"postprocessing {format_duration(t_plot - t_start)}")
    if args.plot:
        timing.append(f"plotting {format_duration(t_uncertainties - t_plot)}")
    if args.uncertainties:
        timing.append(f"uncertainties {format_duration(t_end - t_uncertainties)}")
    timing = "Timing: " + ", ".join(timing + [f"total {format_duration(t_end - t_start)}"])
    print_header("Timing")
    logging.info(timing)

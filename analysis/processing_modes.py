"""CLI and preflight shared by local execution and Condor preparation.

Three processing modes:
  train  model-independent slim trees: nominal with every weight variation, plus
         one slim tree per object shift (training, offline inference, cards)
  run    NanoAOD scored inline by a registered k-fold model into templates
  plot   control plots only: every histogram_config variable, filled per category
         with every weight variation and object shift into the job .coffea
         (run_postprocess.py --postprocess --plot). No MVA, no model, no folds.
"""
from analysis.features.hww import signature, selection_signature
from analysis.models.registry import FoldModels, resolve_model

MODES = ('train', 'run', 'plot')


def add_arguments(parser):
    parser.add_argument('--mode', choices=MODES, required=True,
                        help='train: slim trees, no model; run: inline scored templates (needs a model); '
                             'plot: full control histograms of every configured variable')
    parser.add_argument('--folds', type=int, default=5, help='event modulo k folds, at least 2')
    parser.add_argument('--arm', choices=['A', 'B'], default=None,
                        help='RUN: H+c signal arm for inclusive A/B workflows (A: all 4FS; B: 4FS GEN0 + 3FS GEN>=1)')
    parser.add_argument('--model_manifest', default=None,
                        help='RUN: registered meta.yaml; default: workflow YAML inference.models.<arm>, '
                             'then <output_root>/registered_<arm>/meta.yaml')
    parser.add_argument('--allow_diagnostic_model', action='store_true',
                        help='allow explicitly diagnostic ONNX models for local smoke tests')
    parser.add_argument('--store_event_weights', action='store_true',
                        help='plot mode, coffea output: also fill one histogram variation no_<weight> per event '
                             'weight (all weights except that one), for run_postprocess.py --exclude_weights. '
                             'Plot-mode parquet outputs always store the event weights. Not for train/run')


def forwarded(args):
    out = ['--mode', args.mode, '--folds', str(args.folds)]
    if args.arm:
        out += ['--arm', args.arm]
    if args.model_manifest:
        out += ['--model_manifest', args.model_manifest]
    if args.allow_diagnostic_model:
        out.append('--allow_diagnostic_model')
    if getattr(args, 'store_event_weights', False):
        out.append('--store_event_weights')
    return out


def check_options(args, parser):
    """Options that only apply to some modes."""
    if getattr(args, 'store_event_weights', False) and args.mode != 'plot':
        parser.error('--store_event_weights only applies to --mode plot')


def validate(config, mode, folds, manifest=None, diagnostic=False, year=None, arm=None, workflow=None, root=None):
    if folds < 2 or folds > 32767:
        raise ValueError('folds must be in [2, 32767]')
    if mode not in MODES:
        raise ValueError(f'Unknown processing mode: {mode}')
    if mode == 'plot':
        if manifest or arm:
            raise ValueError('plot does not score a model; do not pass --model_manifest/--arm')
        if workflow:
            from analysis.stitching.hplusc_routeb import RouteBConfig
            routeb = RouteBConfig.from_workflow(workflow)
            # Inclusive A/B workflows: plot keeps the arm-A signal (all 4FS, no 3FS),
            # normalised to the full generated sumw. A non-deferred Route B stitch
            # would need the stitching weights of the card builder: not supported.
            if routeb is not None and not routeb.defer_selection:
                raise ValueError('plot supports Route B only on inclusive A/B workflows (defer_selection)')
        return None
    if config.combine is None or config.mva is None:
        raise ValueError('TRAIN/RUN require an HWW workflow with mva and combine configuration')
    signature(config)
    if len(config.event_selection['categories']) != 1:
        raise ValueError('TRAIN/RUN currently require one exclusive preselection category')
    if mode == 'train':
        if (config.combine or {}).get('channel_splits'):
            # Single-SR decision (Chirayu, 2026-11-27): slim trees carry no split
            # variables, so a split could never be built from them.
            raise ValueError('train builds one merged SR; remove combine.channel_splits')
        if manifest or arm:
            raise ValueError('train does not score a model; do not pass --model_manifest/--arm')
        return None
    from analysis.stitching.hplusc_routeb import RouteBConfig
    routeb = RouteBConfig.from_workflow(workflow) if workflow else None
    if routeb is not None and routeb.defer_selection and arm is None:
        raise ValueError('RUN on an inclusive A/B workflow needs --arm A or --arm B')
    if arm is not None and (routeb is None or not routeb.defer_selection):
        raise ValueError('--arm applies only to inclusive A/B workflows (stitching.defer_selection)')
    if not manifest and not workflow:
        raise ValueError('RUN requires --model_manifest')
    manifest, stale = resolve_model(workflow, arm, manifest, root) if workflow else (manifest, None)
    if year is None:
        raise ValueError('RUN validation needs the processing year (model era coverage)')
    if list(config.mva['labels']['process_groups']) != list(config.combine['classes']):
        raise ValueError('mva.labels.process_groups order differs from combine.classes')
    return FoldModels(manifest, signature(config), selection_signature(config),
                      config.combine['classes'], folds, diagnostic, year=year, slim_arm=arm, stale=stale)

"""
Entries of the corrections summary (analysis/corrections/summary.py) for all corrections of the framework, in two
sections:
    object corrections           change jets, leptons and MET or remove events, before the event selection
                                 (object_corrector_manager)
    event weights / corrections  weights of the selected events (weight_manager)
Every correction gets an entry, also when it is not applied (status "not applied ..."). An applied correction lists
how it is determined: the files used (full paths), the correction names inside them, the inputs, the validity
ranges, the systematic variations and the names of the resulting weights / object shifts. The trigger SFs make their
own entries in trigger.py (with the efficiency files per leg).

File paths and correction names come from the same constants as the corrections themselves (correction_files and
the name maps of each module). The descriptions of the methods are text: update them here when a correction changes.
An entry only describes what is the same for all datasets of a year, so the year summary stays small;
dataset-specific behaviour is given as a condition (e.g. "datasets starting with TT").
"""
import inspect
import json
from pathlib import Path

from analysis.corrections.summary import add_summary_entries
from analysis.corrections.correctionlib_files import correction_files
from analysis.filesets.utils import get_nano_version

ANALYSIS_DIR = Path(__file__).resolve().parents[1]
OBJECT, EVENT = "object", "event weight"
NOT_LISTED = "not applied (not listed under corrections: object in the workflow config)"
NOT_ENABLED = "not applied (not enabled under corrections: event_weights in the workflow config)"


def _as_dict(value):
    """Workflow configs give options as a dict, a list of names or a list of one-key dicts."""
    if not value:
        return {}
    if isinstance(value, dict):
        return dict(value)
    if not isinstance(value, (list, tuple)):
        return {"enabled": value}
    options = {}
    for item in value:
        if isinstance(item, dict):
            options.update(item)
        else:
            options[item] = True
    return options


def _entry(kind, status, label=None, **fields):
    entry = {"type": kind, "status": status}
    if label:
        entry["label"] = label
    entry.update({key: value for key, value in fields.items() if value is not None})
    return entry


def _updown(name):
    return f"{name}Up / {name}Down"


def _floats(values):
    try:
        return [float(value) for value in values]
    except (TypeError, ValueError):
        return str(values)


NO_SHIFTS = "none (object_shifts: false in the workflow config)"


# ----------------------------------------------------------------------------------------------------------------------
# object corrections, in the order of object_corrector_manager
# ----------------------------------------------------------------------------------------------------------------------
def _tthmva(year, shifts, config):
    from analysis.leptonmva.tth import TTHMVA_YEARS, MODEL_FILES, FEATURE_NAMES

    if year not in TTHMVA_YEARS:
        return [_entry(OBJECT, "not applied - tthMVA only retrained for 2022-2023. For Run 2 years just mvaTTH used, "
                               "and promptMVA for 2024 and beyond. So, no need to apply this correction for these years.")]
    return [_entry(
        OBJECT, "applied: Muon.tthMVA and Electron.tthMVA from the retrained ttH lepton MVA (TMVA BDTG, ONNX Runtime)",
        model_files={coll: str(path) for coll, path in MODEL_FILES.items()},
        inputs=", ".join(FEATURE_NAMES),
        evaluated=("once per chunk on NanoAOD-level leptons (uncorrected pt), before the other object corrections; "
                   f"the same 2022EE-trained model for {', '.join(TTHMVA_YEARS)}"),
    )]


def _jerc(year, shifts, config):
    from analysis.corrections import jerc

    yr = year[:4]
    met = "PuppiMET" if int(get_nano_version(year)) >= 12 else "MET"
    shift_entry = _entry(
        OBJECT, "made for MC" if shifts else NO_SHIFTS, label="object shifts",
        shifts={"JES": _updown(f"CMS_scale_j_{yr}"), "JER": _updown(f"CMS_res_j_{yr}"),
                "MET unclustered energy": _updown(f"CMS_met_unclustered_{yr}")} if shifts else None,
    )
    if year in correction_files["jerc"]:
        params = jerc.jec_params_correctionlib[year]
        jec_tag, jr_tag = params["MC"].split(" ")[:2]
        jerc_file = correction_files["jerc"][year]
        return [
            _entry(OBJECT, "applied (data and MC)", label="JES (jet energy scale)",
                   method=("correctionlib: jet pt and mass = raw pt and mass ((1 - rawFactor) * NanoAOD value) "
                           "times the compound L1L2L3Res correction"),
                   file=jerc_file,
                   corrections={"MC": f"{jec_tag}_MC_L1L2L3Res_AK4PFPuppi",
                                "data": {era: f"{tag}_DATA_L1L2L3Res_AK4PFPuppi"
                                         for era, tag in params.items() if era != "MC"}},
                   uncertainty=f"MC: {jec_tag}_MC_Total_AK4PFPuppi (total JES uncertainty only, no split sources)"),
            _entry(OBJECT, "applied (MC only)", label="JER (jet energy resolution)",
                   method=("smearing of the JES-corrected jets with the JME JERSmear correction "
                           "(hybrid method, gen jet from Jet_genJetIdx)"),
                   file=jerc_file,
                   corrections=[f"{jr_tag}_MC_ScaleFactor_AK4PFPuppi", f"{jr_tag}_MC_PtResolution_AK4PFPuppi",
                                f"{jr_tag}_MC_SFUncertainty_AK4PFPuppi (JER variations, when the ScaleFactor "
                                "has no systematic input)"],
                   smearing_file=next((f for f in jerc.JER_SMEAR_FILES if Path(f).exists()), "none found: JER smearing NOT applied"), smearing_correction="JERSmear"),
            _entry(OBJECT, "applied (data and MC)", label=f"Type-1 {met}",
                   method=(f"the NanoAOD {met} (already Type-1 corrected with the NanoAOD JECs) is shifted by minus the "
                           "difference between the new and the NanoAOD jet pT, summed over jets with muon-subtracted "
                           f"pT > {jerc.TYPE1_MIN_PT} GeV and chEmEF + neEmEF < {jerc.TYPE1_MAX_EMF}"),
                   unclustered_energy=(f"{met}_ptUnclusteredUp/Down and phiUnclusteredUp/Down, as a vector shift on "
                                       "top of the re-corrected MET")),
            shift_entry,
        ]
    # Run 2: coffea JECStack with the JEC/JER text files in analysis/data/jec
    names = jerc.jec_names_and_sources(year)
    extensions = {"jec_names": "jec", "jer_names": "jr", "jersf_names": "jersf",
                  "junc_names": "junc", "junc_sources": "junc"}

    def txt(name, ext):
        return str(ANALYSIS_DIR / "data" / "jec" / f"{name}.{ext}.txt")

    data_files = {}
    for opt in ("jec_names", "junc_names", "junc_sources"):
        for run, run_names in names[f"{opt}_data"].items():
            data_files.setdefault(run, []).extend(txt(name, extensions[opt]) for name in run_names)
    return [
        _entry(OBJECT, "applied (JES: data and MC, JER: MC only)", label="JES and JER (coffea JECStack, text files)",
               algorithm=jerc.jec_params_coffea["algorithm"][year],
               levels={"MC": jerc.jec_params_coffea["jec_levels_mc"][year],
                       "data": jerc.jec_params_coffea["jec_levels_data"][year]},
               files={"MC": [txt(name, ext) for opt, ext in extensions.items() for name in names[opt]],
                      "data": data_files}),
        _entry(OBJECT, "applied (data and MC)", label=f"Type-1 {met}",
               method=f"coffea CorrectedMETFactory on {met} with the corrected jets"),
        shift_entry,
    ]


def _met_xy(year, shifts, config):
    from analysis.corrections.met_xy import EPOCHS

    if year not in EPOCHS:
        return [_entry(OBJECT, f"ERROR: requested, but there are no MET XY corrections for {year} (only for "
                               f"{', '.join(EPOCHS)}): apply_run3_met_xy raises an error")]
    return [_entry(
        OBJECT, "applied (data and MC), after JEC, to the MET of every jet/MET shift",
        file=correction_files["met_phi"][year], correction_name="met_xy_corrections",
        inputs=(f"('pt' or 'phi', 'PuppiMET', '{EPOCHS[year]}', 'MC' or 'DATA', 'nom', MET pt clipped to [0, 6499], "
                "MET phi clipped to [-3.15, 3.15], PV_npvsGood)"),
        uncertainty=(f"MC: pt_stat_x/y and phi_stat_x/y (up / dn) added in quadrature -> shift "
                     f"{_updown('met_xy_' + year[:4])}" if shifts else NO_SHIFTS),
    )]


def _muon_ss(year, shifts, config):
    yr = year[:4]
    file = correction_files["muon_ss"][year]
    if year.startswith("201"):
        return [_entry(
            OBJECT, "applied (data and MC): Rochester corrections", file=file,
            data="kScaleDT (charge, pt, eta, phi)",
            MC=("kSpreadMC for muons matched to a gen muon (with the gen pt), kSmearMC otherwise (with nTrackerLayers "
                "and a random number from np.random.rand, not seeded)"),
            validity="only muons with pt <= 200 GeV are corrected",
            shifts=f"{_updown('CMS_rochester_' + yr)} (MC, from the k*error functions)" if shifts else NO_SHIFTS,
        )]
    return [_entry(
        OBJECT, "applied (data and MC): MUO scale and resolution corrections (MuonScaRe)", file=file,
        data="scale: pt = 1 / (m / pt + charge * a) with a_data, m_data (eta, phi, 'nom')",
        MC=("scale with a_mc, m_mc, then resolution smearing pt * (1 + k * std * CB random number), with cb_params, "
            "poly_params, k_data, k_mc (|eta|, nTrackerLayers); per-muon reproducible random numbers "
            "(event_rng.object_uniforms, stream 'muon_resolution')"),
        validity=("muons with pt outside [26, 200] GeV or a NaN result keep their pt; smeared/unsmeared pt ratios "
                  "outside [0.1, 2] are undone"),
        shifts={"scale": f"{_updown('CMS_scale_m_' + yr)} (a_mc, m_mc 'stat', m_mc 'rho_stat')",
                "resolution": f"{_updown('CMS_res_m_' + yr)} (k_mc 'stat')"} if shifts else NO_SHIFTS,
    )]


def _electron_ss(year, shifts, config):
    if not year.startswith("202"):
        return [_entry(OBJECT, "not applied: already applied in NanoAODv9 (Run 2)")]
    yr = year[:4]
    sc_eta = "Electron_superclusterEta" if year == "2024" else "Electron_eta + Electron_deltaEtaSC"
    return [_entry(
        OBJECT, "applied (data and MC): EGM scale and smearing (Et dependent)",
        file=correction_files["electron_ss"][year],
        data="scale: pt * compound correction 'Scale' ('scale', run, supercluster eta, r9, pt, seedGain)",
        MC=("smearing: pt * (1 + 'SmearAndSyst'('smear', pt, r9, supercluster eta) * Gaussian random number), "
            "per-electron reproducible random numbers (event_rng.object_normals, stream 'electron_smearing')"),
        supercluster_eta=sc_eta,
        shifts={"scale": f"{_updown('CMS_scale_e_' + yr)} ('SmearAndSyst' scale_up / scale_down, times the smeared pt)",
                "resolution": f"{_updown('CMS_res_e_' + yr)} ('SmearAndSyst' smear_up / max(smear_down, 0))"}
        if shifts else NO_SHIFTS,
    )]


def _met_propagation(year, shifts, config):
    leptons = [coll for coll, option in (("Muon", "muon"), ("Electron", "electron")) if option in config]
    if not leptons:
        return [_entry(OBJECT, "applied, but no lepton correction is listed: MET unchanged")]
    return [_entry(
        OBJECT, "applied: the MET of every shift follows the lepton corrections",
        method=(f"MET -= sum over {' and '.join(leptons)} of (corrected - NanoAOD) pT vectors; the NanoAOD leptons "
                "(before any correction) are the reference for every shift"),
    )]


def _jetveto(year, shifts, config):
    from analysis.corrections.jetvetomaps import JETVETO_MAP_NAMES

    jet_id = "tight" if get_nano_version(year) == "9" else "tightlepveto"
    return [_entry(
        OBJECT, "applied (data and MC): events with a jet in a vetoed region are removed, before the event selection",
        file=correction_files["jetvetomaps"][year], correction_name=JETVETO_MAP_NAMES[year], map="jetvetomap",
        jets=(f"pt > 15 GeV, jet ID {jet_id}, tight pileup jet ID (working_points.jet_pileup_id), "
              "chEmEF + neEmEF < 0.9, |eta| < 5.19, |phi| < 3.14"),
    )]


OBJECT_CORRECTIONS = [
    # (option under corrections: object, name in the summary, builder)
    ("tthMVA", "tthMVA", _tthmva),
    ("jet", "jerc", _jerc),
    ("met_phi", "met_xy", _met_xy),
    ("muon", "muon_scale_smearing", _muon_ss),
    ("electron", "electron_scale_smearing", _electron_ss),
    ("propagate_leptons_to_met", "met_lepton_propagation", _met_propagation),
    ("jetveto", "jetveto", _jetveto),
]
# options that object_corrector_manager reads with .get() (the others with 'in')
_GET_OPTIONS = ("met_phi", "propagate_leptons_to_met")


# ----------------------------------------------------------------------------------------------------------------------
# event weights, in the order of weight_manager (the trigger SFs: see trigger.py)
# ----------------------------------------------------------------------------------------------------------------------
def _genweight(year, weights_config, categories):
    return [_entry(EVENT, "applied (MC: events with genWeight)", weight="genweight = Events genWeight branch")]


def _pileup(year, weights_config, categories):
    from analysis.corrections.pileup import PILEUP_CORRECTIONS

    return [_entry(EVENT, "applied", file=correction_files["pileup"][year], correction_name=PILEUP_CORRECTIONS[year],
                   inputs="Pileup_nTrueInt; systematic 'nominal' / 'up' / 'down'", weight=f"CMS_pileup_{year[:4]}")]


def _partonshower(year, weights_config, categories):
    return [_entry(EVENT, "applied (datasets with PSWeight; nominal pass only)",
                   weights={"ps_isr": "nominal 1, Up PSWeight[0], Down PSWeight[2]",
                            "ps_fsr": "nominal 1, Up PSWeight[1], Down PSWeight[3]"},
                   reference="PSWeight order of the NanoAOD GenWeightsTableProducer")]


def _lhepdf(year, weights_config, categories):
    from analysis.corrections.lhepdf import PDF_DELTA_CAP

    renorm = list(weights_config.get("lhe_renorm_datasets") or [])
    return [_entry(
        EVENT, "applied (datasets with LHEPdfWeight; nominal pass only)",
        weights={"lhe_pdf": "delta_pdf = sqrt(sum_k=1..100 (w_k - w_0)^2) (Hessian)",
                 "lhe_alphaS": "delta_alphaS = (w_102 - w_101) / 2, signed (1 for sets with 101 members)",
                 "lhe_pdf_alphaS": "sqrt(delta_pdf^2 + delta_alphaS^2)"},
        variations=f"nominal 1, Up 1 + delta, Down 1 - delta, |delta| capped at {PDF_DELTA_CAP} per event",
        renormalised_datasets={"datasets": renorm,
                               "method": ("each member divided by its generator-level mean (Runs tree LHEPdfSumw, "
                                          "lhe_norm.py), member 0 replaced by the mean of members 1-100")}
        if renorm else "none (no lhe_renorm_datasets)",
        route_b_3FS=("workflows with a stitching: hplusc_routeb block: 3FS samples get the replica prescription "
                     "std(w_1..100) instead (processors/base.py)"),
    )]


def _lhescale(year, weights_config, categories):
    from analysis.corrections.lhe_yukawa_fix import DATASET_TABLE, _DATA, _TABLES

    renorm = list(weights_config.get("lhe_renorm_datasets") or [])
    tables = {dataset: str(Path(_DATA).resolve() / _TABLES[table])
              for dataset, table in DATASET_TABLE.items() if dataset in renorm}
    return [_entry(
        EVENT, "applied (datasets with 9 LHEScaleWeight entries; nominal pass only)",
        weights={"scalevar_muR": "Up w[7] (muR x2), Down w[1] (muR x0.5)",
                 "scalevar_muF": "Up w[5] (muF x2), Down w[3] (muF x0.5)",
                 "scalevar_muR_muF": "Up w[8] (both x2), Down w[0] (both x0.5)"},
        variations="ratios to w[4] (muR = muF = 1), nominal 1",
        running_yukawa_fix={"tables": tables,
                            "method": ("per-event correction of the stored scale weights (lhe_yukawa_fix.py), "
                                       "instead of the ratio to w[4]")} if tables else "none",
    )]


def _nnlops(year, weights_config, categories):
    return [_entry(
        EVENT, "applied to datasets starting with GluGluH",
        file=str(ANALYSIS_DIR / "data" / "nnlo_ps" / "NNLOPS_reweight.json"), generator="powheg",
        method=("linear splines in HTXS_Higgs_pt per HTXS_njets30 bin (0, 1, 2, >= 3), Higgs pt capped at "
                "125 / 625 / 800 / 925 GeV"),
        weight="ggH_nnlops (no variations)",
    )]


def _toppt(year, weights_config, categories):
    return [_entry(
        EVENT, "applied to datasets starting with TT",
        method=("theory (NNLO/NLO) parameterisation per last-copy gen top: sf = (0.991 + 0.000075 pT) * "
                "(0.103 exp(-0.0118 pT) - 0.000134 pT + 0.973); event weight sqrt(sf(t) sf(tbar)), "
                "1 for events without exactly two gen tops"),
        weight="top_pt: Up 2 (w - 1) + 1, Down 1 (no correction)",
        reference="uhh-cms/hh2bbww top_pt_theory.py; TOP PAG TopPtReweighting twiki",
    )]


def _higgs_hf(year, weights_config, categories):
    from analysis.corrections.higgs_hf import _HIGGS_PREFIXES, add_higgs_hf_weight

    defaults = {name: par.default for name, par in inspect.signature(add_higgs_hf_weight).parameters.items()
                if par.default is not inspect.Parameter.empty}
    flav = "c"  # as passed by weight_manager
    return [_entry(
        EVENT, f"applied to datasets starting with {' or '.join(_HIGGS_PREFIXES)} (nominal pass only)",
        method=(f"events with >= 1 GenJet with pt > {defaults['pt_min']} GeV, |eta| < {defaults['eta_max']} and "
                f"hadronFlavour {4 if flav == 'c' else 5}: Up 1 + {defaults['rel_unc']}, Down 1 - {defaults['rel_unc']}; "
                "other events 1"),
        weight=f"higgs_plus_{flav}",
    )]


def _hplusc_fs(year, weights_config, categories):
    from analysis.corrections.hplusc_fs import SYST_NAME, CORRECTION_NAME, CORRECTION_FILE, CHAD_ETA_MAX

    datasets = weights_config.get("hpluscFSShape")
    datasets = list(datasets) if isinstance(datasets, (list, tuple)) else datasets
    return [_entry(
        EVENT, "applied (nominal pass only) to the listed datasets", datasets=datasets,
        file=str(CORRECTION_FILE), correction_name=f"{CORRECTION_NAME}(syst, gen_chad1_pt)",
        inputs=(f"leading weakly decaying open-charm GEN hadron pT (status 2, not from a b hadron, |eta| < "
                f"{CHAD_ETA_MAX}), -1 if none"),
        weight=f"{SYST_NAME}: nominal 1, Up / Down from the correction ('up' / 'down')",
    )]


def _muon_sf(year, weights_config, categories):
    from analysis.corrections import muon as mu

    cfg = _as_dict(weights_config.get("muon"))
    id_wp, iso_wp, mva_wp = cfg.get("id"), cfg.get("iso"), cfg.get("promptMVA")
    nano, yr = get_nano_version(year), year[:4]
    pog_file = correction_files["muon"][year]
    hww_file = correction_files["muon_HWW"].get(year, f"none for {year}")
    hww_range = "pt > 10 GeV, |eta| < 2.399; inputs eta (signed) and pt"
    pog_range = f"{10 if nano == '15' else 15} < pt < 500 GeV, |eta| < 2.399"
    method = "product of the SFs of the selected muons (outside the range: SF 1); systematics 'systup' / 'systdown'"
    entries = []
    if not id_wp:
        entries.append(_entry(EVENT, "not applied (no id working point under event_weights: muon)", label="ID"))
    elif id_wp == "tight_HWW":
        entries.append(_entry(EVENT, "applied", label=f"ID ({id_wp})", file=hww_file,
                              correction_name=mu.MUON_HWW_CORRECTIONS["id"], range=hww_range, method=method,
                              weight=f"CMS_eff_m_id_{yr}"))
    else:
        entries.append(_entry(EVENT, "applied", label=f"ID ({id_wp})", file=pog_file,
                              correction_name=mu.MUON_ID_CORRECTIONS.get(id_wp), range=f"{pog_range}; inputs |eta| and pt",
                              method=method, weight=f"CMS_eff_m_id_{yr}"))
    if not iso_wp:
        entries.append(_entry(EVENT, "not applied (no iso working point under event_weights: muon)", label="isolation"))
    elif "tight_HWW" in (id_wp, iso_wp):
        ok = (id_wp, iso_wp) == ("tight_HWW", "tight_HWW")
        entries.append(_entry(EVENT, "applied" if ok else f"ERROR: HWW iso SF needs id = iso = tight_HWW ({id_wp}/{iso_wp})",
                              label=f"isolation ({iso_wp})", file=hww_file, correction_name=mu.MUON_HWW_CORRECTIONS["iso"],
                              range=hww_range, method=method, weight=f"CMS_eff_m_iso_{yr}"))
    else:
        name = mu.MUON_ISO_CORRECTIONS.get(nano, {}).get(iso_wp, {}).get(id_wp)
        entries.append(_entry(EVENT, "applied" if name else f"ERROR: no iso SF for id {id_wp} / iso {iso_wp}",
                              label=f"isolation ({iso_wp})", file=pog_file, correction_name=name,
                              range=pog_range + ("; inputs |eta| and pt" if nano == "9" else "; inputs eta and pt"),
                              method=method, weight=f"CMS_eff_m_iso_{yr}"))
    if mva_wp:
        ok = (id_wp, iso_wp, mva_wp) == ("tight_HWW", "tight_HWW", "tight_HWW")
        entries.append(_entry(EVENT, "applied" if ok else "ERROR: promptMVA SF only for id = iso = promptMVA = tight_HWW",
                              label=f"promptMVA ({mva_wp})", file=hww_file,
                              correction_name=mu.MUON_HWW_CORRECTIONS["promptMVA"], range=hww_range, method=method,
                              weight=f"CMS_eff_m_promptMVA_{yr}"))
    else:
        entries.append(_entry(EVENT, "not applied (no promptMVA working point under event_weights: muon)",
                              label="promptMVA"))
    return entries


def _electron_sf(year, weights_config, categories):
    from analysis.corrections import electron as el

    cfg = _as_dict(weights_config.get("electron"))
    id_wp, mva_wp, reco = cfg.get("id"), cfg.get("promptMVA"), cfg.get("reco")
    nano, yr = get_nano_version(year), year[:4]
    run3 = nano in ("12", "15")
    phi = ", phi" if year.startswith("2023") else ""
    method = ("product of the SFs of the selected electrons (outside the range: SF 1); "
              "systematics 'sf' / 'sfup' / 'sfdown'")
    entries = []
    if not id_wp:
        entries.append(_entry(EVENT, "not applied (no id working point under event_weights: electron)", label="ID"))
    elif run3:
        entries.append(_entry(
            EVENT, "applied", label=f"ID ({id_wp})", file=correction_files["electron_id"][year],
            correction_name=f"Electron-ID-SF (era '{el.ELECTRON_ID_ERAS.get(year, year)}', working point '{id_wp}')",
            inputs=f"eta, pt{phi}",
            range="20 < pt < 1000 GeV, |eta + deltaEtaSC| < 2.5" if nano == "15" else "pt > 10 GeV",
            method=method, weight=f"CMS_eff_e_id_{yr}"))
    else:
        entries.append(_entry(
            EVENT, "applied", label=f"ID ({id_wp})", file=correction_files["electron_id"][year],
            correction_name=f"UL-Electron-ID-SF (era '{year}', working point '{id_wp}')",
            inputs="eta + deltaEtaSC, pt", range="10 < pt < 499.999 GeV", method=method, weight=f"CMS_eff_e_id_{yr}"))
    if mva_wp:
        sf_name = el.ElectronWeights.PROMPTMVA_SF_NAMES.get((mva_wp, id_wp))
        ok = bool(sf_name) and year in correction_files["electron_HWW"] and nano in ("12", "15")
        entries.append(_entry(
            EVENT, "applied" if ok else f"ERROR: no promptMVA SF for {mva_wp} / {id_wp} in {year}",
            label=f"promptMVA ({mva_wp})", file=correction_files["electron_HWW"].get(year),
            correction_name=f"Electron-ID-SF (era '{el.ELECTRON_PROMPTMVA_ERAS.get(year)}', working point '{sf_name}')",
            inputs="supercluster eta (eta + deltaEtaSC), pt", range="10 < pt < 200 GeV, |supercluster eta| < 2.5",
            method=method, weight=f"CMS_eff_e_promptMVA_{yr}"))
    else:
        entries.append(_entry(EVENT, "not applied (no promptMVA working point under event_weights: electron)",
                              label="promptMVA"))
    if reco:
        windows = {"RecoBelow20": "10 < pt < 20 GeV", "Reco20to75": "20 < pt < 75 GeV", "RecoAbove75": "pt > 75 GeV",
                   "RecoAbove20": "20 < pt < 499.999 GeV"}
        if run3:
            correction, inputs = f"Electron-ID-SF (era '{el.ELECTRON_RECO_ERAS.get(year, year)}')", f"eta, pt{phi}"
        else:
            correction, inputs = f"UL-Electron-ID-SF (era '{year}')", "eta + deltaEtaSC, pt"
        entries.append(_entry(
            EVENT, "applied", label="reconstruction", file=correction_files["electron_reco"][year],
            correction_name=correction, inputs=inputs, method=method,
            pt_ranges={reco_range: f"{windows.get(reco_range, '?')} -> weight {el.ELECTRON_RECO_NUISANCES[reco_range]}_{yr}"
                       for reco_range in el.ELECTRON_RECO_RANGES.get(nano, [])}))
    else:
        entries.append(_entry(EVENT, "not applied (reco not enabled under event_weights: electron)",
                              label="reconstruction"))
    return entries


def _ctagging(year, weights_config, categories):
    from analysis.corrections.ctag import CTAG_CSET_KEYS

    wp = _as_dict(weights_config.get("ctagging")).get("wp")
    nano = get_nano_version(year)
    keys = CTAG_CSET_KEYS.get(nano)
    systematics = {
        "9": "central / up / down; method 'wcharm' (b, c jets) or 'incl' (light jets), 'TnP' for the b-jet variations",
        "12": "central / up / down; c jets: up_stat / down_stat",
    }.get(nano)
    return [_entry(
        EVENT, "applied" if keys else f"ERROR: no c-tag correction names for nanoAOD v{nano} in ctag.py",
        file=correction_files["ctagging"].get(year), tagger={"9": "deepjet", "12": "pnet", "15": "upart"}.get(nano),
        working_point=wp, corrections=keys, systematics=systematics,
        method=("fixed working point: weight = product over the selected jets of SF (tagged) or (1 - SF eff) / (1 - eff) "
                "(not tagged), per hadron flavour; jets with |eta| >= 2.4 get SF 1"),
        efficiency_files={category: str(ANALYSIS_DIR / "data" / "ctag_efficiencies" / f"ctag_eff_{wp}_{category}_{year}.coffea")
                          for category in categories},
        weights=["CMS_ctag_b", "CMS_ctag_c", "CMS_ctag_light"],
    )]


def _ctagging_2d(year, weights_config, categories):
    from analysis.corrections import ctag2d

    file = correction_files["ctagging_2d"].get(year)
    nuisance_year = ctag2d.NUIS_YEAR.get(year)
    if file and nuisance_year:
        status = "applied"
    else:
        status = f"ERROR: not available for {year} (ctag2d.py: {'no SF file' if not file else 'no entry in NUIS_YEAR'})"
    return [_entry(
        EVENT, status, file=file, correction_name="ParticleNetAK4_pseudocontinuous",
        applied_to=("the event candidate c-jet (selected_candidate_cjet, highest CvsL); SF 1 without one or outside "
                    "the 2D categories"),
        categories=(f"2D category from btagPNetCvL (edges {_floats(ctag2d.X_HFVLF_EDGES)}) and btagPNetCvB (edges "
                    f"{_floats(ctag2d.Y_BVC_EDGES)}), mapped to working point ids {ctag2d.WP_ID}"),
        inputs=f"(systematic, hadronFlavour, working point id, abseta = 0 (inclusive), pt clipped to {_floats(ctag2d.PT_BINS)})",
        systematics=f"'{ctag2d.SYST_UP}' / '{ctag2d.SYST_DN}' as one nuisance",
        weight=f"CMS_ctag2d_{nuisance_year}",
    )]


EVENT_WEIGHTS = [
    # (option under corrections: event_weights, name in the summary, builder)
    ("genWeight", "genWeight", _genweight),
    ("pileupWeight", "pileup", _pileup),
    ("partonshowerWeight", "partonshower", _partonshower),
    ("lhepdfWeight", "lhepdf", _lhepdf),
    ("lhescaleWeight", "lhescale", _lhescale),
    ("nnlopsWeight", "nnlops", _nnlops),
    ("toppTWeight", "toppt", _toppt),
    ("higgsHFWeight", "higgs_hf", _higgs_hf),
    ("hpluscFSShape", "hplusc_fs", _hplusc_fs),
    ("muon", "muon_sf", _muon_sf),
    ("electron", "electron_sf", _electron_sf),
    ("ctagging", "ctagging", _ctagging),
    ("ctagging_2d", "ctagging_2d", _ctagging_2d),
]


# ----------------------------------------------------------------------------------------------------------------------
def _built(kind, builder, *args):
    """Entries of one builder, numbered in their order; an error gives an entry instead of stopping the job."""
    try:
        entries = builder(*args)
    except Exception as err:  # noqa: BLE001
        entries = [_entry(kind, f"summary entry could not be made ({type(err).__name__}: {err})")]
    return [{**entry, "order": i} for i, entry in enumerate(entries)]


def object_entries(year, corrections_config):
    config = corrections_config.get("object") or []
    options = _as_dict(config)
    shifts = bool(corrections_config.get("object_shifts"))
    entries = []
    for option, name, builder in OBJECT_CORRECTIONS:
        enabled = bool(options.get(option)) if option in _GET_OPTIONS else option in config
        if enabled:
            entries.extend((name, entry) for entry in _built(OBJECT, builder, year, shifts, config))
        elif option == "jet":
            entries.append((name, _entry(OBJECT, f"{NOT_LISTED}: NanoAOD jets and MET used as they are")))
        else:
            entries.append((name, _entry(OBJECT, NOT_LISTED)))
    return entries


def event_weight_entries(year, corrections_config, categories):
    weights_config = corrections_config.get("event_weights") or {}
    entries = []
    for option, name, builder in EVENT_WEIGHTS:
        if weights_config.get(option):
            entries.extend((name, entry) for entry in _built(EVENT, builder, year, weights_config, categories))
        else:
            entries.append((name, _entry(EVENT, NOT_ENABLED)))
    return entries


_CACHE = {}


def corrections_summary_entries(year, workflow_config):
    """[(correction, entry)] for all object corrections and event weights; cached per year and configuration."""
    corrections_config = workflow_config.corrections_config or {}
    try:
        categories = list(workflow_config.event_selection["categories"])
    except (AttributeError, KeyError, TypeError):
        categories = []
    key = (year, json.dumps(corrections_config, sort_keys=True, default=str), tuple(categories))
    if key not in _CACHE:
        _CACHE[key] = object_entries(year, corrections_config) + event_weight_entries(year, corrections_config, categories)
    return _CACHE[key]


def add_corrections_summary(weights, year, workflow_config):
    """Add the summary entries of all corrections to the weights container (called by weight_manager)."""
    try:
        entries = corrections_summary_entries(year, workflow_config)
    except Exception as err:  # noqa: BLE001 -- the summary must never stop a job
        entries = [("summary", _entry(EVENT, f"corrections summary entries could not be made ({type(err).__name__}: {err})"))]
    for correction, entry in entries:
        add_summary_entries(weights, correction, [entry])

"""
Trigger scale factors (SF = trigger efficiency in data / trigger efficiency in MC) for events with muons and electrons.

Overview of the method
======================
The SF is built from PER-LEG efficiencies, not from per-trigger scale factors:

1. Trigger flags (SingleMu, SingleEle, DiMu, DiEle, MuEle, MuEle_HWW, TriMu, ...) are read from
   analysis/selections/trigger_flags.yaml. Only flags that are both in the trigger selection (event_selection: hlt_paths)
   and listed under event_weights: trigger: flags in the workflow config get an SF.

2. Every HLT path name is split into its lepton legs, e.g. HLT_Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL -> [Mu23, Ele12].
   The pT threshold of a leg is the number in its name (Mu23 -> 23 GeV).

3. For every leg, a data and an MC efficiency (as a function of pT and eta) is looked up. The lepton working points only
   decide WHERE these efficiencies come from:
     - HWW working points (muon tight_HWW, electron ttHMVA_Run3/ttHMVA_HWW): one json per leg, measured by the HWW group;
     - other working points: the central POG files (Muon-HLT-*Eff / Electron-HLT-*Eff), with the leg as "Path".
   From this point on, the calculation is identical for all working points.

4. All triggers of all requested flags are combined into ONE logical OR per event. The probability that at least one
   trigger fires is computed from the leg efficiencies of the leading leptons, under two physics assumptions:
     (a) legs of the same flavour are NESTED in pT threshold for a given lepton: a lepton that passes a leg at
         threshold t also passes all legs of that flavour with lower thresholds. This is equivalent to drawing ONE
         uniform random number u per lepton and saying the lepton passes leg j if u < eff_j.
     (b) different leptons fire their legs INDEPENDENTLY (no correlation between leptons is modelled; extra
         the DZ filter is treated in (c)).
     (c) triggers with a DZ filter (a "DZ" piece in the name, e.g. Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8) fire with
         probability eff(legs) x eff_DZ, with eff_DZ measured per channel (ee, mumu, emu) in data and MC, as in the
         Latinos framework (Run 2: binned in PV_npvsGood, see DZ_EFF). For Run 3, eff_DZ = 1 (100%) is assumed.
         The DZ decision is taken as fully correlated between triggers: in a joint state in which several triggers
         fire, the event passes with probability 1 if one of them has no DZ filter, otherwise with the highest eff_DZ.
         With event_weights: trigger: apply_DZ_filter_eff: false in the workflow config, eff_DZ = 1 for all triggers.
   Each lepton is then in exactly one "state" = the highest-threshold leg it passes, and
       eff_OR = sum over the joint states of all leptons, for which at least one trigger fires,
                of the product of the state probabilities (times the DZ factor of (c)).

5. SF = eff_OR(data) / eff_OR(MC), stored in the coffea Weights container.

Choices made in the code (and why) are documented where they are made; the main ones are:
   - leptons outside the efficiency binning: efficiency 0 below the lowest pT edge or outside the eta range,
     efficiency of the last pT bin above the highest pT edge (trigger plateau);
   - where the files violate the nesting (eff of a higher threshold > eff of a lower one, typically fluctuations on the
     plateau), the higher-threshold efficiency is lowered to the lower one;
   - SF = 1 for events with too few leptons for any trigger, and for events that can only fire triggers without SF;
   - SF = 0 if eff_OR(MC) = 0 (the event cannot fire any trigger in MC: it would not pass the trigger selection).

Only Run 3 (NanoAOD v12 / v15, and v9 for the HWW files) is implemented. Systematic variations are not propagated yet.

Links: muons https://cms-analysis-corrections.docs.cern.ch/corrections/MUO/
       electrons https://twiki.cern.ch/twiki/bin/view/CMS/EgammSFandSSRun3#Scale_factors_and_correction_AN1
"""

import gzip
import itertools
import json
import re
from pathlib import Path
from typing import Type

import awkward as ak
import correctionlib
import numpy as np
import yaml
from coffea.analysis_tools import Weights

from analysis.corrections.correctionlib_files import correction_files
from analysis.corrections.summary import add_summary_entries
from analysis.filesets.utils import get_nano_version


# --------------------------------------------------------------------------------------------------------------------
# Configuration tables
# --------------------------------------------------------------------------------------------------------------------

# Correction name inside every HWW per-leg efficiency json (the leg itself is given by the file name).
HWW_EFF_CORRECTION = "TriggerEff"

# Marker for working point combinations that are only available through the HWW per-leg files: the denominator name
# is then never used to look anything up, but the combination is valid.
HWW_FILES_ONLY = "HWW files only"

# Denominator (= the offline lepton selection the trigger efficiency is measured for) in the central POG files,
# per NanoAOD version and working point: DEN_NAMES[particle][nano version][id][iso][promptMVA].
# None = no trigger efficiencies exist for this combination (an error is raised).
# Electrons have no separate iso working point: iso is always "".
DEN_NAMES = {
    "muon": {
        "9": {
            "tight_HWW": {"tight_HWW": {"tight_HWW": None, "": "CutBasedIdTight_and_PFIsoTight"}},
        },
        "12": {
            "tight_HWW": {"tight_HWW": {"tight_HWW": HWW_FILES_ONLY, "": "CutBasedIdTight_and_PFIsoTight"}},
            "tight": {
                "tight_HWW": {"tight_HWW": HWW_FILES_ONLY, "": "CutBasedIdTight_and_PFIsoTight"},
                "tight": {"tight_HWW": HWW_FILES_ONLY, "": "CutBasedIdTight_and_PFIsoTight"},
            },
        },
        "15": {
            "tight_HWW": {"tight_HWW": {"tight_HWW": None, "": "CutBasedIdTight_and_PFIsoTight"}},
            "tight": {
                "tight_HWW": {"tight_HWW": None, "": "CutBasedIdTight_and_PFIsoTight"},
                "tight": {"tight_HWW": None, "": "CutBasedIdTight_and_PFIsoTight"},
            },
        },
    },
    "electron": {
        "9": {
            "wp80iso": {"": {"ttHMVA_Run3": None, "": "MVAiso80ID"}},
            "wp90iso": {"": {"ttHMVA_Run3": None, "": "MVAiso90ID"}},
        },
        "12": {
            "wp80iso": {"": {"ttHMVA_Run3": None, "": "MVAiso80ID"}},
            "wp90iso": {"": {"ttHMVA_Run3": None, "": "MVAiso90ID"}},
            "Medium": {"": {"ttHMVA_Run3": HWW_FILES_ONLY, "": "MediumID"}},
            "Loose": {"": {"": "LooseID"}},
            "Tight": {"": {"": "TightID"}},
        },
        "15": {
            "wp80iso": {"": {"ttHMVA_Run3": None, "": "MVAiso80ID"}},
            "wp90iso": {"": {"ttHMVA_Run3": None, "": "MVAiso90ID"}},
            "Medium": {"": {"ttHMVA_Run3": HWW_FILES_ONLY, "": "MediumID"}},
            "Loose": {"": {"": "LooseID"}},
            "Tight": {"": {"": "TightID"}},
        },
    },
}

# The central electron HLT file holds all Run 3 eras in one correction, selected by this "year" input.
ELECTRON_YEAR_KEYS = {
    "2022preEE": "2022Re-recoBCD",
    "2022postEE": "2022Re-recoE+PromptFG",
    "2023preBPix": "2023PromptC",
    "2023postBPix": "2023PromptD",
    "2024": "2024Prompt",
}

RUN2_YEARS = ["2016preVFP", "2016postVFP", "2017", "2018"]

# pdgId codes used to tag the flavour of a lepton slot (0 = no lepton in this slot).
FLAV_CODE = {"muon": 13, "electron": 11}

# --------------------------------------------------------------------------------------------------------------------
# DZ filter efficiencies
# --------------------------------------------------------------------------------------------------------------------
# Some multi lepton triggers have a DZ filter (the leptons must come from the same vertex in z) on top of their legs,
# e.g. Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8. Its efficiency is not part of the per-leg efficiencies, so it is applied
# as an extra per-event factor on the trigger: eff(trigger) = eff(legs) x eff_DZ, as in the Latinos framework
# (mkShapesRDF/processor/modules/TrigMaker.py).
#
# DZ_EFF[year][key] = {"data": source, "mc": source}, with source either
#   - a number: a constant efficiency, or
#   - the path of a correctionlib json in the Latinos format (copied from mkShapesRDF/processor/data/trigger/Full*v9/,
#     original file names kept): correction "TriggerEff", one real input "key" binned in the number of good primary
#     vertices (PV_npvsGood) and a string input "systematic" ("nominal", "error", ...).
# key, in order of precedence:
#   - a trigger name (without HLT_): an efficiency for that trigger only,
#   - the channel: the leg flavours ordered by leg threshold, highest first, in the Latinos naming:
#     "uu" (DoubleMu), "ee" (DoubleEle), "ue" (MuEle: the muon leg has the higher threshold, e.g. Mu23_Ele12),
#     "eu" (EleMu: the electron leg has the higher threshold, e.g. Mu12_Ele23), "uuu" (triple muon), ...
#   - "default": all triggers with a DZ filter.
# A trigger with a DZ filter but no entry raises an error. With event_weights: trigger: apply_DZ_filter_eff: false in
# the workflow config, every DZ filter efficiency is 100%, whatever is configured here.
#
# Run 3: the DZ filter efficiency is assumed to be 100%.
# Run 2: the Latinos files, assigned as in mkShapesRDF/processor/data/TrigMaker_cfg.py. Latinos assigns them per run
# period (1.0 in the periods where the trigger has no DZ filter); here the trigger name decides whether there is a DZ
# filter, so one set per year is enough.
#   - 2016preVFP = Latinos Full2016v9HIPM (files *_HIP_*), 2016postVFP = Full2016v9noHIPM (files *_noHIP_*).
#     There is no 2016preVFP "uu" file: the double muon triggers only have a DZ filter in run H (postVFP).
#     Mu17_TrkIsoVVL_TkMu8_TrkIsoVVL_DZ has its own file (uu_TkMu8; it is in the Latinos folder, not in their config).
#   - 2017 "ue": the Latinos files DZeff_2017_(MC_)ue.json are binned in the two lepton pTs and are not used by Latinos
#     (MuEle has DZ efficiency 1 in their config), so 1.0 is used here as well.
#   - 2018: no "ee" / "ue" files (Latinos uses 1.0 for DoubleEle and MuEle).
DZ_EFF_DIR = Path(__file__).resolve().parent.parent / "data" / "trigger_DZ_filter"
DZ_EFF_CORRECTION = "TriggerEff"
RUN3_YEARS = ["2022preEE", "2022postEE", "2023preBPix", "2023postBPix", "2024"]
NO_DZ_EFF = {"data": 1.0, "mc": 1.0}


def _latinos_DZ_files(year, channels, period=""):
    """
    Latinos DZ efficiency files of one year folder of DZ_EFF_DIR: DZeff_<yyyy>_<period><channel>.json (data) and
    DZeff_<yyyy>_MC_<period><channel>.json (MC), e.g. DZeff_2016_HIP_ee.json / DZeff_2016_MC_HIP_ee.json.
    """
    yyyy = year[:4]
    return {
        channel: {
            "data": str(DZ_EFF_DIR / year / f"DZeff_{yyyy}_{period}{channel}.json"),
            "mc": str(DZ_EFF_DIR / year / f"DZeff_{yyyy}_MC_{period}{channel}.json"),
        }
        for channel in channels
    }


DZ_EFF = {
    **{year: {"default": NO_DZ_EFF} for year in RUN3_YEARS},
    "2016preVFP": _latinos_DZ_files("2016preVFP", ["ee", "ue", "eu"], period="HIP_"),
    "2016postVFP": {
        **_latinos_DZ_files("2016postVFP", ["ee", "ue", "eu", "uu"], period="noHIP_"),
        "Mu17_TrkIsoVVL_TkMu8_TrkIsoVVL_DZ": _latinos_DZ_files("2016postVFP", ["uu_TkMu8"], period="noHIP_")["uu_TkMu8"],
    },
    "2017": {**_latinos_DZ_files("2017", ["uu", "eu"]), "ue": NO_DZ_EFF},
    "2018": _latinos_DZ_files("2018", ["uu", "eu"]),
}


class TriggerWeights:
    """
    Per-event trigger scale factors for the selected muons and electrons, added to a coffea Weights container.

    Parameters
    ----------
    events:
        pruned events, with the collections selected_muons and selected_electrons
    weights:
        coffea Weights container the SF is added to
    year:
        {2022preEE, 2022postEE, 2023preBPix, 2023postBPix, 2024} (Run 2 years are recognised but not implemented)
    shift:
        systematic shift of the processor; the trigger SF variations are not propagated yet, only the nominal SF is added

    Lepton working points (passed to add_trigger_weights, they decide which efficiency files are used):
        muon:     id {tight, tight_HWW}, iso {tight, tight_HWW}, promptMVA {"", tight_HWW}
        electron: id {wp80iso, wp90iso, Medium, Loose, Tight}, promptMVA {"", ttHMVA_Run3, ttHMVA_HWW}
    """

    # trigger type by number of legs: 1 leg -> single lepton trigger, >= 2 legs -> multi (double, triple) lepton trigger.
    # Both types go into the same OR; the type is only kept for the file naming and the report.
    SINGLE = "Single Lepton Trigger"
    MULTI = "Multi Lepton Trigger"

    def __init__(
        self,
        events: ak.Array,
        weights: Type[Weights],
        year: str,
        shift: str = "nominal",
    ) -> None:
        self.events = events
        self.weights = weights
        self.year = year
        self.shift = shift
        self.nano_version = get_nano_version(year)
        self.muons = events.selected_muons
        self.electrons = events.selected_electrons
        self.trigger_report = []  # what happened with every trigger (printout + corrections summary file)
        self._json_cache = {}
        self._cset_cache = {}

    # ================================================================================================================
    # Entry points: 'add_trigger_weights' is called from the correction_manager.py
    # ================================================================================================================

    def add_trigger_weights(self, triggerSF_particles, triggerSFs_leptonWP_inputs, hlt_paths, dataset, trigger_sf_config=None):
        """
        Compute the nominal trigger SF and add it to the weights container.
        'dataset' is not used; it is kept so the call in correction_manager.py does not need to change.
        """
        nominal_weights = self.get_hlt_weights(
            triggerSF_particles,
            triggerSFs_leptonWP_inputs,
            hlt_paths=hlt_paths,
            syst="nominal",
            trigger_sf_config=trigger_sf_config,
        )
        # overview of the trigger SFs for the corrections summary file next to the output
        add_summary_entries(self.weights, "trigger", self.trigger_report)

        # Only the nominal SF is added, for every shift: up/down variations are not implemented yet.
        # The name keeps the existing convention (it covers electron legs too, despite the "_m_").
        self.weights.add(
            name=f"CMS_eff_m_trigger_{self.year[:4]}",
            weight=nominal_weights,
        )

    def get_hlt_weights(self, triggerSF_particles, triggerSFs_leptonWP_inputs, hlt_paths, syst, trigger_sf_config=None):
        """
        Per-event trigger scale factor (data/MC) for the configured trigger flags.

        Steps
        -----
        1. Flags: the flags defined for this year in trigger_flags.yaml are checked against the trigger selection
           (hlt_paths) and against the flags for which an SF is requested (event_weights: trigger: flags).
        2. Triggers of a flag in hlt_paths that is NOT requested are 'uncovered': they have no SF.
        3. Triggers of a requested flag are split into legs and, per leg, the data and MC efficiency source is looked
           up (_register_trigger). Missing efficiencies raise an error, or make the trigger 'uncovered' with
           event_weights: trigger: on_missing_file: skip.
        4. All registered triggers (single and multi lepton) are combined into ONE OR per event
           (load_OR_triggers + calculate_OR_SF), SF = eff_OR(data) / eff_OR(MC).

        Parameters
        ----------
        triggerSF_particles:
            particles with a working point under event_weights ("muon", "electron"); every leg of a requested trigger
            must be one of them
        triggerSFs_leptonWP_inputs:
            {"muon": {"id", "iso", "promptMVA"}, "electron": {"id", "promptMVA"}}
        hlt_paths:
            event_selection: hlt_paths of the workflow config ({sample: [flags]})
        syst:
            "nominal" (variations are not propagated yet)
        trigger_sf_config:
            event_weights: trigger of the workflow config: {"flags": [...], "on_missing_file": "error" | "skip", "apply_DZ_filter_eff": true (default) | false}

        Returns
        -------
        np.ndarray with the trigger SF per event. self.trigger_report lists what happened to every trigger.
        """
        self.trigger_report = []
        wps = triggerSFs_leptonWP_inputs
        print(f"Trigger SFs for {triggerSF_particles} with working points: muon {wps['muon']}, electron {wps['electron']}")

        # The working points decide, once and for all legs of a flavour, whether the HWW per-leg files are used.
        self.use_HWW_files = {particle: self.uses_HWW_files(particle, wps) for particle in ["muon", "electron"]}

        # 1. flags
        trigger_flags_year = self.load_trigger_flags().get(int(self.year[:4])) or {}
        use_flags, selection_flags = self.get_config_trigger_flags(hlt_paths, trigger_sf_config, trigger_flags_year)
        on_missing_file = (trigger_sf_config or {}).get("on_missing_file", "error")
        if on_missing_file not in ["error", "skip"]:
            raise ValueError(f"event_weights: trigger: on_missing_file must be 'error' or 'skip', got '{on_missing_file}'.")
        # DZ filter efficiencies (DZ_EFF): applied unless event_weights: trigger: apply_DZ_filter_eff: false
        self.apply_DZ_eff = (trigger_sf_config or {}).get("apply_DZ_filter_eff", True)
        if not isinstance(self.apply_DZ_eff, bool):
            raise ValueError(f"event_weights: trigger: apply_DZ_filter_eff must be true or false, got '{self.apply_DZ_eff}'.")
        print("DZ filter efficiencies: " + ("applied (DZ_EFF in trigger.py)" if self.apply_DZ_eff
                                             else "not applied (apply_DZ_filter_eff: false): 100% for all triggers with a DZ filter"))

        registered = []          # triggers with efficiencies for all their legs
        uncovered_triggers = []  # leg particles of the triggers in the selection that have no SF

        # 2. triggers in the selection without requested SF
        for trigger_flag in selection_flags:
            if trigger_flag in use_flags:
                continue
            for trigger_name in trigger_flags_year.get(trigger_flag) or []:
                legs, leg_particles = self.get_trigger_legs(trigger_name)
                uncovered_triggers.append(leg_particles)
                self.add_trigger_report(trigger_flag, trigger_name, "no SF (flag not listed under event_weights: trigger: flags)", legs=legs)

        # 3. triggers with SF
        for trigger_flag in use_flags:
            for trigger_name in trigger_flags_year[trigger_flag]:
                trigger = self._register_trigger(trigger_flag, trigger_name, triggerSF_particles, wps, on_missing_file)
                if trigger is None:
                    uncovered_triggers.append(self.get_trigger_legs(trigger_name)[1])
                else:
                    registered.append(trigger)

        # 4. one OR of all registered triggers
        if registered:
            if all(trig["type"] == self.MULTI for trig in registered):
                print("WARNING: only multi lepton triggers are used for the trigger SF. At least one single lepton trigger is probably expected.")
            print("All triggers with SF are combined into one OR for the trigger SF.")
            triggers = self.load_OR_triggers(registered)
            nominal_sf = self.calculate_OR_SF(triggers, syst, n_leptons=2, uncovered_triggers=uncovered_triggers)
        else:
            print("WARNING: no trigger with available efficiencies: no trigger SF applied (SF = 1 for all events).")
            nominal_sf = np.ones(len(self.events))

        self.finalize_trigger_report()
        return nominal_sf

    # ================================================================================================================
    # Step 1: trigger flags
    # ================================================================================================================

    def load_trigger_flags(self):
        """Trigger flag definitions {year: {flag: [HLT path names]}} from analysis/selections/trigger_flags.yaml."""
        path = Path(__file__).resolve().parent.parent / "selections" / "trigger_flags.yaml"
        with path.open("r") as f:
            return yaml.safe_load(f)

    def get_config_trigger_flags(self, hlt_paths, trigger_sf_config, trigger_flags_year):
        """
        Flags for which trigger SFs are computed: those listed under event_weights: trigger: flags that are defined for
        this year in trigger_flags.yaml AND used in the trigger selection (hlt_paths). An SF for a flag outside the
        selection would correct for a trigger that was never required, so such flags are ignored with a warning.
        Returns (flags to use, flags in the trigger selection).
        """
        known_flags = [flag for flag, names in trigger_flags_year.items() if names]
        selection_flags = list(dict.fromkeys(flag for flags in (hlt_paths or {}).values() for flag in flags or []))
        requested = list(dict.fromkeys((trigger_sf_config or {}).get("flags") or []))
        print(f"Trigger flags defined for {self.year} in trigger_flags.yaml: {known_flags}")
        print(f"Trigger flags in the trigger selection (hlt_paths): {selection_flags}")
        print(f"Trigger flags listed for trigger SFs (event_weights: trigger: flags): {requested}")

        for flag in selection_flags:
            if flag not in known_flags:
                print(f"WARNING: trigger flag '{flag}' in hlt_paths is not defined for {self.year} in trigger_flags.yaml.")
        use_flags = []
        for flag in requested:
            if flag not in known_flags:
                print(f"WARNING: trigger SF requested for flag '{flag}', which is not defined for {self.year} in trigger_flags.yaml: ignored.")
            elif flag not in selection_flags:
                print(f"WARNING: trigger SF requested for flag '{flag}', which is not in the trigger selection (hlt_paths): ignored.")
            else:
                use_flags.append(flag)
        for flag in selection_flags:
            if flag in known_flags and flag not in requested:
                print(f"WARNING: trigger flag '{flag}' is in the trigger selection (hlt_paths), but not listed under event_weights: trigger: flags: "
                      f"no trigger SF for its triggers (events that can only fire those get SF = 1).")
        return use_flags, selection_flags

    # ================================================================================================================
    # Step 2: trigger legs
    # ================================================================================================================

    def get_trigger_legs(self, trigger_name):
        """
        Split an HLT path name into its lepton legs: every '_'-separated piece starting with Mu, TkMu, IsoMu, IsoTkMu
        or Ele. A Di/Double/Triple prefix gives that many legs: with the threshold in the same piece they are identical
        (DiMu9 -> Mu9, Mu9; DoubleEle25 -> Ele25, Ele25), otherwise the thresholds are the numbers that follow
        (TripleMu_12_10_5 -> Mu12, Mu10, Mu5; TripleMu_10_5_5_DZ -> Mu10, Mu5, Mu5).
        Returns (legs, leg particles), e.g. (["Mu23", "Ele12"], ["muon", "electron"]).
        """
        multiplicity = {None: 1, "Di": 2, "Double": 2, "Triple": 3}
        parts = trigger_name.split("_")
        legs, leg_particles = [], []
        k = 0
        while k < len(parts):
            part = parts[k]
            k += 1
            match = re.match(r"^(Di|Double|Triple)?(IsoTkMu|IsoMu|TkMu|Mu|Ele)(\d*)", part)
            if match is None:
                continue
            prefix, lepton, threshold = match.groups()
            particle = "electron" if lepton == "Ele" else "muon"
            n = multiplicity[prefix]
            if prefix is None:
                names = [part]
            elif threshold:
                names = [f"{lepton}{threshold}"] * n
            else:
                thresholds = []
                while k < len(parts) and parts[k].isdigit() and len(thresholds) < n:
                    thresholds.append(parts[k])
                    k += 1
                if not thresholds:
                    continue  # no thresholds found: not a leg that can be evaluated
                thresholds += [thresholds[-1]] * (n - len(thresholds))
                names = [f"{lepton}{t}" for t in thresholds]
            legs += names
            leg_particles += [particle] * n
        return legs, leg_particles

    def get_leg_threshold(self, leg):
        """pT threshold of a leg in GeV: 'Mu23' -> 23, 'Ele12' -> 12, 'IsoMu24' -> 24."""
        match = re.search(r"\d+", leg)
        if match is None:
            raise ValueError(f"Could not extract a pT threshold from trigger leg '{leg}'.")
        return int(match.group())

    # ================================================================================================================
    # DZ filter (see DZ_EFF)
    # ================================================================================================================

    def has_DZ_filter(self, trigger_name):
        """True if the HLT path has a DZ filter: a '_'-separated piece 'DZ' in its name (..._DZ, ..._DZ_Mass3p8)."""
        return "DZ" in trigger_name.split("_")

    def get_DZ_channel(self, legs, leg_particles):
        """
        Channel of a trigger in the Latinos naming of the DZ files: the leg flavours (muon -> 'u', electron -> 'e')
        ordered by leg threshold, highest first: Mu17_Mu8 -> 'uu', Mu23_Ele12 -> 'ue' (MuEle), Mu12_Ele23 -> 'eu' (EleMu).
        """
        order = sorted(range(len(legs)), key=lambda k: -self.get_leg_threshold(legs[k]))
        return "".join("u" if leg_particles[k] == "muon" else "e" for k in order)

    def get_DZ_eff_source(self, trigger_name, legs, leg_particles):
        """
        Where the DZ filter efficiency of a trigger comes from (DZ_EFF): {"key", "channel", "data", "mc"}, with "data"
        and "mc" a constant or a file path. None if the trigger has no DZ filter.
        """
        if not self.has_DZ_filter(trigger_name):
            return None
        channel = self.get_DZ_channel(legs, leg_particles)
        if not getattr(self, "apply_DZ_eff", True):
            return {"key": "apply_DZ_filter_eff: false", "channel": channel, **NO_DZ_EFF}
        table = DZ_EFF.get(self.year)
        if table is None:
            raise ValueError(f"{trigger_name}: no DZ filter efficiencies configured for year '{self.year}' (DZ_EFF in trigger.py).")
        name = trigger_name[4:] if trigger_name.startswith("HLT_") else trigger_name
        for key in (name, channel, "default"):
            if key in table:
                return {"key": key, "channel": channel, "data": table[key]["data"], "mc": table[key]["mc"]}
        raise ValueError(f"{trigger_name}: no DZ filter efficiency for channel '{channel}' in year {self.year} (DZ_EFF in trigger.py).")

    def get_DZ_correction_name(self, filepath):
        """Name of the DZ efficiency correction in a file: DZ_EFF_CORRECTION, or the only correction in the file."""
        names = [c["name"] for c in self.load_json(filepath)["corrections"]]
        if DZ_EFF_CORRECTION in names:
            return DZ_EFF_CORRECTION
        return names[0] if len(names) == 1 else None

    def check_DZ_eff_source(self, dz_source):
        """Reasons why the DZ efficiencies of 'dz_source' cannot be used (empty list if they can)."""
        missing = []
        for eff_type in ["mc", "data"]:
            src = dz_source[eff_type]
            if isinstance(src, (int, float)):
                continue
            if not Path(src).is_file():
                missing.append(f"{src}: file not found (DZ filter efficiency)")
            elif self.get_DZ_correction_name(src) is None:
                missing.append(f"{src}: no correction {DZ_EFF_CORRECTION} (DZ filter efficiency)")
        return missing

    def describe_DZ_source(self, dz_source):
        """Printable description of the DZ efficiency sources, for the printout and the corrections summary."""
        return {
            eff_type: (f"constant efficiency {dz_source[eff_type]}" if isinstance(dz_source[eff_type], (int, float)) else dz_source[eff_type])
            for eff_type in ["mc", "data"]
        }

    def get_input_range(self, node, input_name):
        """(low, high) covered by the binning of one input of a correction (-inf, inf if it is not binned)."""
        lows, highs = [], []

        def add(edges):
            low, high = (edges["low"], edges["high"]) if isinstance(edges, dict) else (edges[0], edges[-1])
            lows.append(float(low))
            highs.append(float(high))

        def walk(n):
            if not isinstance(n, dict):
                return
            nodetype = n.get("nodetype")
            if nodetype == "binning":
                if n["input"] == input_name:
                    add(n["edges"])
                for child in n["content"]:
                    walk(child)
            elif nodetype == "multibinning":
                for name, edges in zip(n["inputs"], n["edges"]):
                    if name == input_name:
                        add(edges)
                for child in n["content"]:
                    walk(child)
            elif nodetype == "category":
                for item in n["content"]:
                    walk(item["value"])
                if n.get("default") is not None:
                    walk(n["default"])

        walk(node)
        return (min(lows), max(highs)) if lows else (-np.inf, np.inf)

    def evaluate_DZ_eff(self, dz_source, eff_type, syst):
        """
        Per-event DZ filter efficiency in data or MC. A constant is used for all events. A Latinos-format json is
        evaluated in the number of good primary vertices (PV_npvsGood); values outside its binning are moved into the
        first / last bin (Latinos also caps nvtx). The string input gets the systematic ("nominal").
        """
        n_events = len(self.events)
        src = dz_source[eff_type]
        if isinstance(src, (int, float)):
            return np.full(n_events, float(src))
        correction_name = self.get_DZ_correction_name(src)
        corr = self.get_correction_json(src, correction_name)
        real_inputs = [inp["name"] for inp in corr["inputs"] if inp["type"] != "string"]
        if len(real_inputs) != 1:
            raise NotImplementedError(
                f"{src}: DZ filter efficiencies are only implemented binned in one variable (PV_npvsGood), got inputs {real_inputs}."
            )
        low, high = self.get_input_range(corr["data"], real_inputs[0])
        nvtx = ak.to_numpy(self.events.PV.npvsGood).astype(float)
        nvtx = np.clip(nvtx, low, np.nextafter(high, low))
        inputs = [nvtx if inp["type"] != "string" else syst for inp in corr["inputs"]]
        return np.asarray(self.load_correctionset(src)[correction_name].evaluate(*inputs), dtype=float)

    # ================================================================================================================
    # Step 3: where the efficiency of each leg comes from (the only part that depends on the working points)
    # ================================================================================================================

    def uses_HWW_files(self, particle, wps):
        """
        True if the leg efficiencies of this flavour come from the HWW per-leg files.
        Muons: an HWW ID or promptMVA working point. The HWW iso is identical to the tight PF iso, so tight_HWW iso alone
        does not need dedicated files. Electrons: a ttH-MVA promptMVA working point.
        """
        if particle == "muon":
            return wps["muon"]["promptMVA"] == "tight_HWW" or wps["muon"]["id"] == "tight_HWW"
        return wps["electron"]["promptMVA"] in ("ttHMVA_Run3", "ttHMVA_HWW")

    def get_available_SF_names_DEN(self, particle, leptonWPdict):
        """
        Denominator name of the central POG trigger efficiencies for this working point (see DEN_NAMES).
        Also validates the working point combination: raises if no trigger efficiencies exist for it, or for Run 2.
        """
        if self.year in RUN2_YEARS:
            raise ValueError(f"HLT weights/trigger scale factors are available for year '{self.year}', but not implemented in the framework yet")
        if particle not in DEN_NAMES:
            raise ValueError(f"Unknown particle '{particle}': only muon and electron legs are supported.")
        id_wp = leptonWPdict["id"]
        iso_wp = leptonWPdict["iso"] if particle == "muon" else ""
        promptMVA_wp = leptonWPdict["promptMVA"]
        table = DEN_NAMES[particle].get(self.nano_version, {})
        den = table.get(id_wp, {}).get(iso_wp, {}).get(promptMVA_wp)
        if den is None:
            available = [f"{i}/{s}/{p}" for i, d1 in table.items() for s, d2 in d1.items() for p, v in d2.items() if v]
            raise ValueError(
                f"There are no {particle} trigger efficiencies for id wp '{id_wp}', iso wp '{iso_wp}', promptMVA wp '{promptMVA_wp}' "
                f"in year {self.year}. Available (id/iso/promptMVA): {available}"
            )
        return den

    def get_HWW_leg_filename(self, leg, legnumber, legs, leg_particles):
        """
        File name of the HWW efficiency json of one leg. The HWW group stores:
          - single lepton triggers: per leg, e.g. IsoMu24_pt_eta_efficiency.json
          - same-flavour multi lepton triggers: per trigger and leg number, e.g. Mu17_Mu8_leg1_pt_eta_efficiency.json
            (only the first two legs are in the name: triple lepton triggers have no files and are reported as missing)
          - mixed-flavour triggers (MuEle): the muon legs per leg (Mu23_pt_eta_efficiency.json); the electron legs
            Ele23 / Ele12 are taken from the legs of the double electron trigger Ele23_Ele12. This assumes the electron
            legs of the e-mu triggers have the same efficiency as the Ele23 / Ele12 legs of the di-electron trigger.
        """
        if len(legs) == 1:
            stem = leg
        elif len(set(leg_particles)) == 1:
            stem = f"{legs[0]}_{legs[1]}_leg{legnumber}"
        elif leg_particles[legnumber - 1] == "electron" and leg in ("Ele23", "Ele12"):
            stem = "Ele23_Ele12_leg1" if leg == "Ele23" else "Ele23_Ele12_leg2"
        else:
            stem = leg  # no dedicated naming known: per-leg naming (reported if the file is missing)
        return f"{stem}_pt_eta_efficiency.json"

    def get_leg_eff_source(self, particle, leg, legnumber, legs, leg_particles, wps):
        """
        Where the data and MC efficiency of one trigger leg come from:
          HWW working points: the leg's own json (get_HWW_leg_filename), correction TriggerEff.
          Other working points: the central POG file of the flavour, with the leg as trigger Path:
            muon:     Muon-HLT-DataEff / Muon-HLT-McEff,         Path NUM_<leg>_DEN_<id and iso working point>
            electron: Electron-HLT-DataEff / Electron-HLT-McEff, Path HLT_SF_<leg>_<id working point>, and the era
        Returns {"mc": {...}, "data": {...}}, each with the file "path", the "correction", and the "path_key" and
        "year_key" to fill in (None where the correction has no such input).
        """
        den = self.get_available_SF_names_DEN(particle, wps[particle])  # also validates the working points
        source = {}
        for eff_type in ["mc", "data"]:
            if self.use_HWW_files[particle]:
                folder = correction_files[f"{particle}_hlt_HWW_{eff_type}_eff"][self.year]
                filename = self.get_HWW_leg_filename(leg, legnumber, legs, leg_particles)
                source[eff_type] = {"path": f"{folder}{filename}", "correction": HWW_EFF_CORRECTION, "path_key": None, "year_key": None}
            elif particle == "muon":
                source[eff_type] = {
                    "path": correction_files["muon_hlt"][self.year],
                    "correction": "Muon-HLT-DataEff" if eff_type == "data" else "Muon-HLT-McEff",
                    "path_key": f"NUM_{leg}_DEN_{den}",
                    "year_key": None,
                }
            else:
                source[eff_type] = {
                    "path": correction_files["electron_hlt"][self.year],
                    "correction": "Electron-HLT-DataEff" if eff_type == "data" else "Electron-HLT-McEff",
                    "path_key": f"HLT_SF_{leg}_{den}",
                    "year_key": ELECTRON_YEAR_KEYS.get(self.year),
                }
        return source

    def check_leg_eff_source(self, source):
        """None if the efficiency that 'source' points to exists, otherwise the reason why not."""
        path = source["path"]
        if not path or not Path(path).is_file():
            return f"{path}: file not found"
        corr = self.get_correction_json(path, source["correction"])
        if corr is None:
            return f"{path}: no correction {source['correction']}"
        if source["path_key"] is None:
            return None

        # central files: collect the trigger Paths for which the correction has an efficiency
        keys = set()

        def walk(node):
            if not isinstance(node, dict):
                return
            nodetype = node.get("nodetype")
            if nodetype == "category":
                if node["input"].lower() == "path":
                    keys.update(item["key"] for item in node["content"])
                    return
                for item in node["content"]:
                    walk(item["value"])
            elif nodetype in ("binning", "multibinning"):
                for child in node["content"]:
                    walk(child)

        walk(corr["data"])
        if source["path_key"] not in keys:
            return f"{path}: {source['correction']} has no efficiency for {source['path_key']}"
        return None

    def _register_trigger(self, trigger_flag, trigger_name, triggerSF_particles, wps, on_missing_file):
        """
        Look up the data and MC efficiency source of every leg of one trigger.
        Returns {"flag", "name", "type", "legs": [{"leg", "particle", "source"}]}, or None if the trigger gets no SF
        (no legs recognised, or efficiencies missing with on_missing_file: skip). Missing efficiencies with
        on_missing_file: error raise FileNotFoundError: silently dropping a trigger from the OR would bias the SF.
        """
        legs, leg_particles = self.get_trigger_legs(trigger_name)
        if not legs:
            print(f"WARNING: [{trigger_flag}] {trigger_name}: no lepton legs recognised in the name (legs named (Iso)(Tk)Mu<pt>, Ele<pt>, "
                  f"Di/Double/Triple<lepton><pt> or Triple<lepton>_<pt>_<pt>_<pt> are recognised): no trigger SF for this trigger.")
            self.add_trigger_report(trigger_flag, trigger_name, "skipped (no lepton legs recognised)", legs=legs)
            return None
        trigger_type = self.SINGLE if len(legs) == 1 else self.MULTI

        not_enabled = [particle for particle in leg_particles if particle not in triggerSF_particles]
        if not_enabled:
            raise ValueError(
                f"[{trigger_flag}] {trigger_name}: trigger SF requested, but no working point (id) is configured under "
                f"event_weights: {not_enabled[0]} in the workflow config, so its trigger efficiencies cannot be chosen."
            )

        sources = [
            self.get_leg_eff_source(particle, leg, legnumber, legs, leg_particles, wps)
            for legnumber, (leg, particle) in enumerate(zip(legs, leg_particles), start=1)
        ]
        missing = sorted({
            reason for source in sources for eff_type in ["mc", "data"]
            for reason in [self.check_leg_eff_source(source[eff_type])] if reason
        })
        # DZ filter: its efficiency is needed as well (a missing file is treated like a missing leg efficiency)
        dz_source = self.get_DZ_eff_source(trigger_name, legs, leg_particles)
        if dz_source is not None:
            missing = sorted(set(missing) | set(self.check_DZ_eff_source(dz_source)))
        if missing:
            message = f"[{trigger_flag}] {trigger_name}: efficiency not found: {'; '.join(missing)}"
            if on_missing_file != "skip":
                raise FileNotFoundError(
                    f"{message}. Provide the efficiencies, remove '{trigger_flag}' from event_weights: trigger: flags, "
                    f"or set event_weights: trigger: on_missing_file: skip in the workflow config."
                )
            print(f"WARNING: {message} -> no trigger SF for this trigger (on_missing_file: skip).")
            self.add_trigger_report(trigger_flag, trigger_name, "skipped (efficiency not found)", legs=legs, missing_files=missing)
            return None

        files = {
            f"leg{legnumber} {leg}": {
                eff_type: source[eff_type]["path"]
                + (f" ({source[eff_type]['correction']}, {source[eff_type]['path_key']})" if source[eff_type]["path_key"] else "")
                for eff_type in ["mc", "data"]
            }
            for legnumber, (leg, source) in enumerate(zip(legs, sources), start=1)
        }
        dz_info = {} if dz_source is None else {
            "dz_filter": {"channel": dz_source["channel"], "key": dz_source["key"], **self.describe_DZ_source(dz_source)}
        }
        self.add_trigger_report(trigger_flag, trigger_name, "loaded", trigger_type=trigger_type, legs=legs, files=files, **dz_info)
        return {
            "flag": trigger_flag,
            "name": trigger_name,
            "type": trigger_type,
            "dz": dz_source,
            "legs": [{"leg": leg, "particle": particle, "source": source} for leg, particle, source in zip(legs, leg_particles, sources)],
        }

    # ================================================================================================================
    # Reading the correctionlib json files
    # ================================================================================================================

    def load_json(self, filepath):
        """Content of a (possibly gzipped) correctionlib json file, read once."""
        if filepath not in self._json_cache:
            with (gzip.open(filepath, "rt") if str(filepath).endswith(".gz") else open(filepath)) as f:
                self._json_cache[filepath] = json.load(f)
        return self._json_cache[filepath]

    def load_correctionset(self, filepath):
        """correctionlib CorrectionSet of a file, loaded once."""
        if filepath not in self._cset_cache:
            self._cset_cache[filepath] = correctionlib.CorrectionSet.from_file(filepath)
        return self._cset_cache[filepath]

    def get_correction_json(self, filepath, correction_name):
        """The json of one correction in a correctionlib file, or None if the file has no such correction."""
        return {c["name"]: c for c in self.load_json(filepath)["corrections"]}.get(correction_name)

    def get_binning_limits(self, filepath, jsonkey, fixed_keys=None):
        """
        {"eta": (low, high), "pt": (low, high)}: range covered by the binning of correction 'jsonkey', read from the json
        (so it follows the files instead of hard-coded limits). The eta and pt inputs are found by name.
        fixed_keys {input name: key}: at a category on one of these inputs only that key's branch is followed
        (e.g. the trigger Path in a central file, whose legs can have different binnings).
        """
        corr = self.get_correction_json(filepath, jsonkey)
        if corr is None:
            raise KeyError(f"Correction '{jsonkey}' not found in {filepath}.")
        fixed_keys = fixed_keys or {}
        limits = {}

        def edges_to_range(edges):
            if isinstance(edges, dict):  # uniform binning {"n", "low", "high"}
                return float(edges["low"]), float(edges["high"])
            return float(edges[0]), float(edges[-1])

        def update(name, low, high):
            if name in limits:
                low, high = min(low, limits[name][0]), max(high, limits[name][1])
            limits[name] = (low, high)

        def walk(node):
            if not isinstance(node, dict):
                return  # leaf value
            nodetype = node.get("nodetype")
            if nodetype == "binning":
                update(node["input"], *edges_to_range(node["edges"]))
                for child in node["content"]:
                    walk(child)
            elif nodetype == "multibinning":
                for name, edges in zip(node["inputs"], node["edges"]):
                    update(name, *edges_to_range(edges))
                for child in node["content"]:
                    walk(child)
            elif nodetype == "category":
                key = fixed_keys.get(node["input"])
                keys = [item["key"] for item in node["content"]]
                for item in node["content"]:
                    if key is None or item["key"] == key:
                        walk(item["value"])
                if node.get("default") is not None and (key is None or key not in keys):
                    walk(node["default"])

        walk(corr["data"])
        real_inputs = [i["name"] for i in corr["inputs"] if i["type"] == "real"]
        eta_name = next(n for n in real_inputs if "eta" in n.lower())
        pt_name = next(n for n in real_inputs if "pt" in n.lower())
        return {"eta": limits[eta_name], "pt": limits[pt_name]}

    # ================================================================================================================
    # Step 4: OR of all triggers
    # ================================================================================================================

    def load_OR_triggers(self, registered):
        """
        Load, for every leg of every registered trigger, the correction sets, the input names and the binning limits
        of its data and MC efficiency. Returns the triggers in the format used by calculate_OR_SF:
        [{"name", "flag", "legs": [{"leg", "particle", "threshold", "source", "filepaths", "cset", "input_names", "limits"}]}]
        """
        triggers = []
        for trig in registered:
            leg_infos = []
            for legnumber, leg in enumerate(trig["legs"], start=1):
                source = leg["source"]
                fixed_keys = {
                    eff_type: {name: key for name, key in [("Path", source[eff_type]["path_key"]), ("year", source[eff_type]["year_key"])] if key is not None}
                    for eff_type in ["mc", "data"]
                }
                info = {
                    "leg": leg["leg"],
                    "particle": leg["particle"],
                    "threshold": self.get_leg_threshold(leg["leg"]),
                    "source": source,
                    "filepaths": {eff_type: source[eff_type]["path"] for eff_type in ["mc", "data"]},
                    "cset": {eff_type: self.load_correctionset(source[eff_type]["path"]) for eff_type in ["mc", "data"]},
                    "input_names": {
                        eff_type: [i["name"] for i in self.get_correction_json(source[eff_type]["path"], source[eff_type]["correction"])["inputs"]]
                        for eff_type in ["mc", "data"]
                    },
                    "limits": {
                        eff_type: self.get_binning_limits(source[eff_type]["path"], source[eff_type]["correction"], fixed_keys[eff_type])
                        for eff_type in ["mc", "data"]
                    },
                }
                leg_infos.append(info)
                mc = source["mc"]
                print(f"[{trig['flag']}] {trig['name']} leg{legnumber} ({info['leg']}, {info['particle']}): "
                      f"{mc['path'].split('/')[-1]} {mc['correction']}" + (f" {mc['path_key']}" if mc["path_key"] else "") +
                      f", limits mc {info['limits']['mc']}")
            if trig.get("dz") is not None:
                desc = self.describe_DZ_source(trig["dz"])
                print(f"[{trig['flag']}] {trig['name']} DZ filter ({trig['dz']['channel']}): data {desc['data']}, mc {desc['mc']}")
            triggers.append({"name": trig["name"], "flag": trig["flag"], "legs": leg_infos, "dz": trig.get("dz")})
        return triggers

    def calculate_OR_SF(self, triggers, syst, n_leptons=2, n_debug_events=3, uncovered_triggers=None):
        """
        Trigger SF from the OR of all triggers (single and multi lepton) of all configured flags.
        No channel (ee, mumu, emu, ...) is chosen per event: each lepton contributes according to its flavour and
        kinematics, and triggers that cannot be fired by the leptons present automatically get probability 0.

            SF = eff_OR(data) / eff_OR(MC)
              = 0 if eff_OR(MC) = 0
              = 1 for events with fewer leptons than the trigger with the fewest legs needs
              = 1 for events that can only fire triggers without SF ('uncovered')
        """
        # Enough lepton slots for the trigger with the most legs (e.g. 3 for a triple muon trigger).
        # Only the leading leptons are used: as for the ll_pair of the HWW selection, the leading two (by pT) are taken,
        # and lower-pT extra leptons are assumed not to change the trigger decision.
        n_leptons = max([n_leptons] + [len(trig["legs"]) for trig in triggers])
        slots = self.get_leading_leptons(n_leptons)
        n_events = len(slots[0]["pt"])
        if not triggers:
            print("WARNING: no usable triggers: no trigger SF applied.")
            return np.ones(n_events)

        ladders = {particle: self.get_leg_ladder(triggers, particle) for particle in ["muon", "electron"]}
        for particle, ladder in ladders.items():
            print(f"{particle} leg ladder: {[leg['leg'] for leg in ladder]}")

        full_eff, per_trigger_eff, leg_effs, n_adjusted, dz_effs = {}, {}, {}, {}, {}
        for eff_type in ["data", "mc"]:
            slot_states, leg_effs[eff_type] = [], []
            adjusted_any = np.zeros(n_events, dtype=bool)
            for slot in slots:
                states, probs, slot_leg_effs, adjusted, available = self.get_slot_states(slot, ladders, eff_type, syst)
                slot_states.append((states, probs, available))
                leg_effs[eff_type].append(slot_leg_effs)
                adjusted_any |= adjusted
            n_adjusted[eff_type] = int(adjusted_any.sum())
            # DZ filter efficiency per event of the triggers with a DZ filter (no DZ factor for the others)
            dz_effs[eff_type] = {trig["name"]: self.evaluate_DZ_eff(trig["dz"], eff_type, syst) for trig in triggers if trig.get("dz") is not None}
            full_eff[eff_type] = self.get_OR_efficiency(triggers, slot_states, dz_effs[eff_type])
            # efficiency of each trigger on its own: only for the printout and the sanity checks
            per_trigger_eff[eff_type] = {trig["name"]: self.get_OR_efficiency([trig], slot_states, dz_effs[eff_type]) for trig in triggers}

        # >>> the scale factor <<<
        data_eff, mc_eff = full_eff["data"], full_eff["mc"]
        sf = np.divide(data_eff, mc_eff, out=np.zeros_like(data_eff), where=mc_eff > 0)

        # Events with too few leptons for any trigger: SF = 1 (they are not corrected, rather than set to 0).
        n_leptons_per_event = sum((slot["flav"] != 0).astype(int) for slot in slots)
        min_leptons = min(len(trig["legs"]) for trig in triggers)
        has_enough_leptons = n_leptons_per_event >= min_leptons
        sf = np.where(has_enough_leptons, sf, 1.0)

        # Events that can only fire triggers without SF (efficiencies missing with on_missing_file: skip, legs not
        # recognised, or flag in hlt_paths but not under event_weights: trigger: flags) get SF = 1: no correction is
        # better than SF = 0, which would remove events that did pass the trigger selection. Events that can also fire a
        # trigger with efficiencies keep the SF of those triggers. Only flavours are compared, not pT thresholds.
        if uncovered_triggers:
            uncovered = has_enough_leptons & (mc_eff == 0) & self.get_events_matching_trigger_flavours(slots, uncovered_triggers)
            sf = np.where(uncovered, 1.0, sf)
            print(f"OR SF: {int(uncovered.sum())} events with >= {min_leptons} lepton(s) can only fire triggers without trigger SF: SF = 1 for those.")

        print(f"OR SF: {int(has_enough_leptons.sum())} / {n_events} events with >= {min_leptons} lepton(s), "
              f"{int(np.sum(has_enough_leptons & (sf == 0)))} of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).")
        self.print_OR_debug(triggers, slots, leg_effs, per_trigger_eff, full_eff, sf, has_enough_leptons, n_debug_events, dz_effs)
        self.check_OR_combination(has_enough_leptons, per_trigger_eff, full_eff, n_adjusted)
        return sf

    def get_leading_leptons(self, n_leptons=2):
        """
        The n_leptons highest-pT leptons per event, selected muons and electrons together (as for the ll_pair).
        Returns a list of n_leptons 'slots', each a dict of numpy arrays pt, eta, flav (13 = muon, 11 = electron,
        0 = no lepton in this slot). Empty slots get dummy pt/eta values; with flav = 0 they never fire a leg.
        """
        def as_leptons(collection, pdgid):
            return ak.zip({
                "pt": collection.pt,
                "eta": collection.eta,
                "flav": ak.values_astype(ak.ones_like(collection.pt) * pdgid, np.int64),
            })

        leptons = ak.concatenate([as_leptons(self.muons, FLAV_CODE["muon"]), as_leptons(self.electrons, FLAV_CODE["electron"])], axis=1)
        leptons = leptons[ak.argsort(leptons.pt, axis=1, ascending=False)]
        leptons = ak.pad_none(leptons, n_leptons, axis=1, clip=True)

        slots = []
        for i in range(n_leptons):
            lep = leptons[:, i]
            slots.append({
                "pt": ak.to_numpy(ak.fill_none(lep.pt, 30.0)).astype(float),
                "eta": ak.to_numpy(ak.fill_none(lep.eta, 0.0)).astype(float),
                "flav": ak.to_numpy(ak.fill_none(lep.flav, 0)).astype(int),
            })
        return slots

    def get_leg_ladder(self, triggers, particle):
        """
        All distinct legs of one flavour among 'triggers', sorted by threshold: the 'ladder' of nested legs
        (e.g. muons: Mu8, Mu12, Mu17, Mu23, IsoMu24). Legs are identified by flavour + threshold; if two different
        files exist for the same one (e.g. the same leg in two flags), the first is kept and a warning is printed.
        """
        ladder = {}
        for trig in triggers:
            for leg in trig["legs"]:
                if leg["particle"] != particle:
                    continue
                thr = leg["threshold"]
                if thr in ladder:
                    if ladder[thr]["filepaths"] != leg["filepaths"]:
                        print(f"WARNING: two files for a {particle} leg at {thr} GeV: keeping "
                              f"{ladder[thr]['filepaths']['mc'].split('/')[-1]}, ignoring "
                              f"{leg['filepaths']['mc'].split('/')[-1]} (from {trig['name']}).")
                    continue
                ladder[thr] = leg
        return [ladder[thr] for thr in sorted(ladder)]

    def evaluate_leg_eff_with_limits(self, leg, eff_type, syst, pt, eta):
        """
        Efficiency of one trigger leg for an array of leptons, from its json (HWW or central file):
          - pT below the lowest edge:  0                         (below the trigger turn-on that was measured)
          - pT above the highest edge: value of the highest pT bin (the efficiency is on its plateau there)
          - (abs)eta outside the range: 0                        (outside the trigger / measurement acceptance)
        The binning limits are read from the json. The correction inputs are filled by name: eta / abseta, pt, the
        trigger Path, the year, and the systematic (any other input).
        """
        source = leg["source"][eff_type]
        names = leg["input_names"][eff_type]
        pt = np.asarray(pt, dtype=float)
        eta = np.asarray(eta, dtype=float)
        eta_var = np.abs(eta) if any(name.lower() == "abseta" for name in names) else eta
        pt_low, pt_high = leg["limits"][eff_type]["pt"]
        eta_low, eta_high = leg["limits"][eff_type]["eta"]

        below_pt = pt < pt_low
        outside_eta = (eta_var < eta_low) | (eta_var >= eta_high)  # bins are [low, high)
        zero_eff = below_pt | outside_eta

        # correctionlib errors on out-of-range values: feed it in-range values only; results for zero_eff are discarded
        eps = 1e-3
        pt_eval = np.where(below_pt, pt_low + eps, np.minimum(pt, pt_high - eps))  # cap at the highest bin
        eta_fill = 0.5 * (eta_low + eta_high) if np.isfinite(eta_low) and np.isfinite(eta_high) else 0.0
        eta_eval = np.where(outside_eta, eta_fill, eta_var)

        # systematic key: the central electron file uses nom / up / down, the other files the syst name as given
        if leg["particle"] == "electron" and source["path_key"] is not None:
            syst_key = "nom" if syst == "nominal" else syst
        else:
            syst_key = syst

        inputs = []
        for name in names:
            lname = name.lower()
            if "eta" in lname:
                inputs.append(eta_eval)
            elif "pt" in lname:
                inputs.append(pt_eval)
            elif lname == "path":
                inputs.append(source["path_key"])
            elif lname == "year":
                inputs.append(source["year_key"])
            else:
                inputs.append(syst_key)
        eff = leg["cset"][eff_type][source["correction"]].evaluate(*inputs)
        return np.where(zero_eff, 0.0, eff)

    def get_state_probabilities(self, ladder, eff_type, syst, pt, eta):
        """
        For one lepton and its ladder of legs (thresholds t_1 < ... < t_k): the probability of each 'state', i.e. the
        highest leg the lepton passes. With nested efficiencies e_1 >= e_2 >= ... >= e_k:
            P(passes no leg)          = 1 - e_1
            P(passes up to t_j only)  = e_j - e_(j+1)
            P(passes all legs)        = e_k

        Choices:
          - A leg with efficiency 0 for this lepton (outside its json binning, or 0 in it) is 'not available': the
            lepton never passes it, and it is skipped in the nesting so that it does not force the higher legs to 0
            (the files of different legs can cover different eta/pT ranges).
          - Nesting requires e_j <= e(lower available leg). Where the files violate this (typically statistical
            fluctuations on the plateau), the higher-threshold efficiency is lowered to the lower one; these leptons
            are flagged in 'adjusted' and counted in the printout.
        Returns states, probs, (nested) effs per leg, adjusted, available (per leg: efficiency > 0).
        """
        effs = [np.asarray(self.evaluate_leg_eff_with_limits(leg, eff_type, syst, pt, eta), dtype=float) for leg in ladder]
        n_events = len(pt)
        available = [eff > 0 for eff in effs]

        # enforce the nesting, from the lowest threshold up
        adjusted = np.zeros(n_events, dtype=bool)
        running = np.full(n_events, np.inf)  # efficiency of the highest available leg below
        for j in range(len(effs)):
            adjusted |= available[j] & (effs[j] > running)
            effs[j] = np.where(available[j], np.minimum(effs[j], running), 0.0)
            running = np.where(available[j], effs[j], running)

        # state probabilities, from the highest threshold down
        states = [0] + [leg["threshold"] for leg in ladder]
        probs = [None] * (len(effs) + 1)
        next_eff = np.zeros(n_events)  # efficiency of the next available leg above
        for j in reversed(range(len(effs))):
            probs[j + 1] = np.where(available[j], effs[j] - next_eff, 0.0)
            next_eff = np.where(available[j], effs[j], next_eff)
        probs[0] = 1.0 - next_eff
        return states, probs, effs, adjusted, available

    def get_slot_states(self, slot, ladders, eff_type, syst):
        """
        Possible trigger states of one lepton slot with their per-event probabilities (summing to 1 per event).
        A state is (flavour, threshold): the lepton has that flavour and passes its available legs up to that threshold.
        ("none", 0): it passes no leg, or there is no lepton in this slot. The flavour of each lepton is known, so the
        states of the other flavour get probability 0.
        Returns states, probs, leg_effs {particle: [(leg, threshold, eff)]}, adjusted, available {(flavour, threshold): mask}.
        """
        is_flav = {particle: slot["flav"] == code for particle, code in FLAV_CODE.items()}
        n_events = len(slot["pt"])
        states = [("none", 0)]
        probs = [(slot["flav"] == 0).astype(float)]  # empty slot
        leg_effs, available = {}, {}
        adjusted = np.zeros(n_events, dtype=bool)

        for particle, ladder in ladders.items():
            weight = is_flav[particle].astype(float)
            if not ladder:
                probs[0] = probs[0] + weight  # no leg of this flavour in any trigger: this lepton cannot fire
                continue
            st, pr, effs, adj, avail = self.get_state_probabilities(ladder, eff_type, syst, slot["pt"], slot["eta"])
            probs[0] = probs[0] + weight * pr[0]  # lepton of this flavour passing no leg
            for thr, p in zip(st[1:], pr[1:]):
                states.append((particle, thr))
                probs.append(weight * p)
            leg_effs[particle] = [(leg["leg"], leg["threshold"], eff) for leg, eff in zip(ladder, effs)]
            for leg, a in zip(ladder, avail):
                available[(particle, leg["threshold"])] = is_flav[particle] & a
            adjusted |= is_flav[particle] & adj
        return states, probs, leg_effs, adjusted, available

    def trigger_fires(self, trigger, joint_state, slot_available, n_events):
        """
        Per event: True if 'trigger' fires for the given states of all lepton slots.
          single lepton trigger (1 leg): at least one lepton passes the leg;
          multi lepton trigger (n legs): n DIFFERENT leptons pass the n legs, in any order.
        A lepton passes a leg if its flavour matches, its state threshold >= the leg threshold (nesting), and the leg
        is available for that lepton (efficiency > 0).
        """
        legs = [(leg["particle"], leg["threshold"]) for leg in trigger["legs"]]
        fired = np.zeros(n_events, dtype=bool)
        for slot_indices in itertools.permutations(range(len(joint_state)), len(legs)):
            ok = np.ones(n_events, dtype=bool)
            for i, (p_leg, t_leg) in zip(slot_indices, legs):
                flav, thr = joint_state[i]
                if flav != p_leg or thr < t_leg:
                    ok = np.zeros(n_events, dtype=bool)
                    break
                ok &= slot_available[i].get((p_leg, t_leg), np.zeros(n_events, dtype=bool))
            fired |= ok
        return fired

    def get_OR_efficiency(self, triggers, slot_states, dz_effs=None):
        """
        >>> The trigger efficiency of the event <<<
        P(at least one of 'triggers' fires) = sum over all joint states of the lepton slots, in which some trigger
        fires, of the product of the slot state probabilities (leptons are independent: assumption (b)).
        slot_states: list over slots of (states, probs, available).
        dz_effs: {trigger name: per-event DZ filter efficiency} of the triggers with a DZ filter (others: no DZ factor).
        In a joint state, the event passes with probability 1 if a trigger without DZ filter fires, otherwise with the
        highest DZ efficiency among the firing triggers (DZ decision fully correlated between triggers: assumption (c)).
        """
        eff = np.zeros_like(slot_states[0][1][0])
        dz_effs = dz_effs or {}
        n_events = len(eff)
        slot_available = [available for _, _, available in slot_states]
        # only states that occur in some event (e.g. no electron states for slots that hold only muons): speeds up the loop
        active = [[c for c in range(len(states)) if np.any(np.asarray(probs[c]) > 0)] for states, probs, _ in slot_states]
        for combo in itertools.product(*active):
            joint_state = [slot_states[k][0][c] for k, c in enumerate(combo)]
            pass_prob = np.zeros(n_events)  # probability that the event passes, given these lepton states
            for trig in triggers:
                fired = self.trigger_fires(trig, joint_state, slot_available, n_events)
                if fired.any():
                    pass_prob = np.where(fired, np.maximum(pass_prob, dz_effs.get(trig["name"], 1.0)), pass_prob)
            if not np.any(pass_prob > 0):
                continue
            p = np.ones_like(eff)
            for k, c in enumerate(combo):
                p = p * slot_states[k][1][c]
            eff = eff + p * pass_prob
        return eff

    def get_events_matching_trigger_flavours(self, slots, triggers_leg_particles):
        """
        True for events whose leading leptons (slots) have the flavours needed by at least one of the triggers, given
        as lists of leg particles (e.g. ["muon", "muon"]). Only flavours are compared, not pT thresholds.
        """
        n_events = len(slots[0]["flav"])
        matches = np.zeros(n_events, dtype=bool)
        for leg_particles in triggers_leg_particles:
            needed = [FLAV_CODE[particle] for particle in leg_particles]
            if not needed or len(needed) > len(slots):
                continue
            for slot_indices in itertools.permutations(range(len(slots)), len(needed)):
                ok = np.ones(n_events, dtype=bool)
                for slot_index, flav in zip(slot_indices, needed):
                    ok &= slots[slot_index]["flav"] == flav
                matches |= ok
        return matches

    # ================================================================================================================
    # Reporting and sanity checks (no effect on the SF)
    # ================================================================================================================

    def add_trigger_report(self, trigger_flag, trigger_name, status, **info):
        """Keep track of what happens with each trigger, for the printout and the corrections summary file."""
        self.trigger_report.append({"flag": trigger_flag, "trigger": trigger_name, "status": status, **info})

    def finalize_trigger_report(self):
        """All loaded triggers end up in the OR, so they are 'applied'. Print the overview (also ends up in the .out file)."""
        for entry in self.trigger_report:
            if entry["status"] == "loaded":
                entry["status"] = "applied"
        print("=" * 90)
        print(f"TRIGGER SF SUMMARY ({self.year})")
        if not self.trigger_report:
            print("  no triggers")
        for entry in self.trigger_report:
            print(f"  [{entry['flag']}] {entry['trigger']}: {entry['status']}")
            for leg, files in entry.get("files", {}).items():
                for eff_type, path in files.items():
                    if path:
                        print(f"      {leg:12s} {eff_type:4s}: {path}")
            if entry.get("dz_filter"):
                dz = entry["dz_filter"]
                print(f"    DZ filter ({dz['channel']}): data {dz['data']}, mc {dz['mc']}")
            for path in entry.get("missing_files", []):
                print(f"      missing: {path}")
        print("=" * 90, flush=True)

    def print_OR_debug(self, triggers, slots, leg_effs, per_trigger_eff, full_eff, sf, has_enough_leptons, n_events=3, dz_effs=None):
        """Per-event printout of all ingredients of the trigger SF, for the first n_events events with an SF."""
        flav_name = {FLAV_CODE["muon"]: "muon", FLAV_CODE["electron"]: "electron", 0: "none"}
        idx = np.flatnonzero(has_enough_leptons)[:n_events]
        print("=" * 90)
        print("OR debug. Triggers combined in one OR:")
        for trig in triggers:
            legs = ", ".join(f"{leg['leg']} ({leg['particle']})" for leg in trig["legs"])
            print(f"  [{trig['flag']}] {trig['name']}: {legs}")
        for i in idx:
            print("-" * 90)
            print(f"event index {i}")
            for k, slot in enumerate(slots):
                particle = flav_name[int(slot["flav"][i])]
                print(f"  lepton {k+1} ({particle}): pt = {slot['pt'][i]:8.2f}  eta = {slot['eta'][i]:6.3f}")
                if particle in leg_effs["data"][k]:
                    for (leg_name, thr, eff_d), (_, _, eff_m) in zip(leg_effs["data"][k][particle], leg_effs["mc"][k][particle]):
                        print(f"      leg {leg_name:6s} ({thr:3d} GeV): data = {eff_d[i]:.4f}  mc = {eff_m[i]:.4f}")
            for name, eff_dz in (dz_effs or {}).get("data", {}).items():
                print(f"  DZ filter efficiency of {name}: data {eff_dz[i]:.4f} mc {dz_effs['mc'][name][i]:.4f}")
            print("  single-trigger efficiencies:")
            for name in per_trigger_eff["data"]:
                print(f"      {name:48s} data = {per_trigger_eff['data'][name][i]:.4f}  mc = {per_trigger_eff['mc'][name][i]:.4f}")
            print(f"  OR of all triggers: data = {full_eff['data'][i]:.4f}  mc = {full_eff['mc'][i]:.4f}  -> SF = {sf[i]:.4f}")
        print("=" * 90)

    def check_OR_combination(self, mask, per_trigger_eff, full_eff, n_adjusted):
        """
        Sanity checks on the OR efficiency for the events with an SF (mask). Probability theory requires
            max_i eff_i <= eff_OR <= min(1, sum_i eff_i)
        for the efficiencies eff_i of the individual triggers.
        """
        tol = 1e-9
        print(f"OR checks ({int(mask.sum())} events for which the SF is computed):")
        for eff_type in ["data", "mc"]:
            names = list(per_trigger_eff[eff_type])
            per_trig = np.stack([per_trigger_eff[eff_type][name] for name in names])
            comb = full_eff[eff_type]
            for k, name in enumerate(names):
                print(f"  [{eff_type}] {name}: nonzero efficiency in {int(np.sum(mask & (per_trig[k] > 0)))} events")
            lower = per_trig.max(axis=0)
            upper = np.minimum(per_trig.sum(axis=0), 1.0)
            bad = mask & ((comb < lower - tol) | (comb > upper + tol))
            print(f"  [{eff_type}] max_i eff_i <= OR <= min(1, sum_i eff_i): "
                  f"{'OK' if not bad.any() else f'VIOLATED in {int(bad.sum())} events'}")
            if mask.any():
                gain = (comb - lower)[mask]
                print(f"  [{eff_type}] gain of OR over best single trigger: mean = {gain.mean():.4f}, max = {gain.max():.4f}")
            print(f"  [{eff_type}] leptons where a higher-threshold leg was lowered to the lower one (nesting): {n_adjusted[eff_type]}")

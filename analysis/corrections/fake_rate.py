"""
Fake-lepton background with the Latinos (CMS HWW group) fake-rate method.

Ported 2026-12-09 from the Latinos HWW configuration:
  PlotsConfigurationsRun3 (commit f5f4d47d8a992265d5c4ffea81cea613563fff22)
    HWW/ggH_DF/<era>/macros/fake_rate_reader_class.cc   (GetRate, GetFR_2l, the variations)
    HWW/ggH_DF/<era>/aliases.py                          (fakeW, fakeW{Stat}{Ele,Mu}{Up,Down})
    utils/data/FakeRate/<era>_pt/<WP>/                   (rate files, copied to analysis/data/fake_rates/latinos)

What it does (see docs/fake_rates.md for a longer explanation):
  * Data events with two LOOSE leptons (each may or may not be TIGHT) get an event weight w built
    from the prompt rate p and the fake rate f of both leptons (matrix method). Summed over events,
    w predicts the non-prompt ("fake") background in the tight-tight signal region.
  * Variations (stored as ratios to the nominal weight, as in Latinos):
      CMS_fake_e_<yr>, CMS_fake_m_<yr>            electron / muon fake rate measured with an away jet
                                                  above 40 GeV (Up) or 20 GeV (Down) instead of 30 GeV
      CMS_fake_stat_e_<yr>, CMS_fake_stat_m_<yr>  electron / muon fake rate +- its statistical error

Differences to the Latinos code (all intended, see the doc):
  * PHYSICS CHANGE (confirmed by user): the electron statistical variation is applied. In Latinos
    (2-lepton case) StatEleUp/Down pass "EleUp"/"EleDown" to GetFR_2l, which only knows "ElUp"/"ElDown",
    so the electron stat variation is exactly 1 there. Set reproduce_latinos_stat_ele_bug: true in the
    fake_rates block to reproduce Latinos exactly.
  * The pT cap of the fake rate (35 GeV) and the away-jet thresholds are config entries.
"""
import logging
from pathlib import Path

import numpy as np
import awkward as ak
import uproot

logger = logging.getLogger(__name__)

# higgscharm year -> Latinos FakeRate folder prefix
LATINOS_ERA = {
    "2022preEE": "2022_v12",
    "2022postEE": "2022EE_v12",
    "2023preBPix": "2023_v12",
    "2023postBPix": "2023BPix_v12",
    "2024": "2024_v15",
}
DEFAULT_DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "fake_rates" / "latinos"
FAKE_RATE_HISTOGRAM = "FR_pT_eta_EWKcorr"  # fake rate after subtracting prompt (EWK) leptons
PROMPT_RATE_HISTOGRAM = {"Ele": "h_Ele_signal_pt_eta_bin", "Muon": "h_Muon_signal_pt_eta_bin"}
ELECTRON_PDGID, MUON_PDGID = 11, 13


class RateMap:
    """A (pT, |eta|) rate histogram from a Latinos ROOT file, read like ROOT's TH2::FindBin.

    ROOT returns the under/overflow bin content (0 in these files) for values outside the axis,
    so this does the same instead of clamping (correctionlib's 'clamp' would differ here).
    """

    def __init__(self, path: Path, histogram_name: str):
        histogram = uproot.open(path)[histogram_name]
        self.path = Path(path)
        self.pt_edges = np.asarray(histogram.axis(0).edges(), dtype=np.float64)
        self.abs_eta_edges = np.asarray(histogram.axis(1).edges(), dtype=np.float64)
        # include under/overflow: index 0 = underflow, index n+1 = overflow (ROOT convention)
        self.values = np.asarray(histogram.values(flow=True), dtype=np.float64)
        self.errors = np.asarray(histogram.errors(flow=True), dtype=np.float64)

    @property
    def last_bin_centre(self) -> float:
        return 0.5 * (self.pt_edges[-2] + self.pt_edges[-1])

    def lookup(self, pt_gev, abs_eta, pt_cap_gev=None):
        """Rate and its statistical error at (min(pt, cap), |eta|).

        pt_cap_gev=None means the centre of the last pT bin (Latinos GetRate with lepton_pt_max <= 0).
        """
        cap = self.last_bin_centre if pt_cap_gev is None else pt_cap_gev
        pt_used = np.minimum(np.asarray(pt_gev, dtype=np.float64), cap)
        # number of edges <= x  ==  ROOT bin number (0 underflow, 1..n, n+1 overflow)
        pt_bin = np.searchsorted(self.pt_edges, pt_used, side="right")
        eta_bin = np.searchsorted(self.abs_eta_edges, np.abs(np.asarray(abs_eta, dtype=np.float64)), side="right")
        return self.values[pt_bin, eta_bin], self.errors[pt_bin, eta_bin]


def lepton_probabilities(prompt_rate, fake_rate, is_tight):
    """Per-lepton prompt-like (P) and fake-like (F) probabilities of the matrix method.

    tight lepton:            P = p (1 - f) / (p - f),   F = f (1 - p) / (p - f)
    loose-not-tight lepton:  P = p f / (p - f),         F = f p / (p - f)
    (fake_rate_reader_class.cc, GetFR_2l)
    """
    p = np.asarray(prompt_rate, dtype=np.float64)
    f = np.asarray(fake_rate, dtype=np.float64)
    tight = np.asarray(is_tight, dtype=bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        denominator = p - f
        prompt_like = np.where(tight, p * (1.0 - f), p * f) / denominator
        fake_like = np.where(tight, f * (1.0 - p), f * p) / denominator
    return prompt_like, fake_like


def fake_event_weight_2l(p1, f1, tight1, p2, f2, tight2):
    """Event weight for two leptons (lepton 1 = leading).

    exactly one tight:   w = P1 F2 + F1 P2 - F1 F2
    zero or two tight:   w = -P1 F2 - F1 P2 + F1 F2
    """
    prompt1, fake1 = lepton_probabilities(p1, f1, tight1)
    prompt2, fake2 = lepton_probabilities(p2, f2, tight2)
    n_tight = np.asarray(tight1, dtype=int) + np.asarray(tight2, dtype=int)
    prompt_fake = prompt1 * fake2
    fake_prompt = fake1 * prompt2
    fake_fake = fake1 * fake2
    return np.where(
        n_tight == 1,
        prompt_fake + fake_prompt - fake_fake,
        -prompt_fake - fake_prompt + fake_fake,
    )


class FakeRateWeights:
    """Loads the Latinos fake and prompt rates for one year and computes the event weights."""

    def __init__(self, year: str, fake_config: dict):
        if year not in LATINOS_ERA:
            raise ValueError(f"No Latinos fake rates for {year}; known years: {list(LATINOS_ERA)}")
        self.year = year
        self.config = fake_config
        directory = Path(fake_config.get("directory") or DEFAULT_DIRECTORY)
        if not directory.is_absolute():
            # relative paths are relative to the repository root (the folder that holds analysis/)
            directory = Path(__file__).resolve().parents[2] / directory
        binning = fake_config.get("binning", "pt")  # Latinos HWW uses the _pt set, not _conept
        era_dir = directory / f"{LATINOS_ERA[year]}_{binning}"
        self.jet_thresholds = {
            key: int(fake_config.get("jet_threshold", {}).get(key, default))
            for key, default in (("nominal", 30), ("down", 20), ("up", 40))
        }
        self.fake_rate_pt_cap_gev = float(fake_config.get("fake_rate_pt_cap", 35.0))
        self.reproduce_stat_ele_bug = bool(fake_config.get("reproduce_latinos_stat_ele_bug", False))
        self.fake_maps, self.prompt_maps = {}, {}
        for flavour, wp_key, prefix in (
            (ELECTRON_PDGID, "electron_wp", "Ele"),
            (MUON_PDGID, "muon_wp", "Muon"),
        ):
            wp_dir = era_dir / fake_config[wp_key]
            self.fake_maps[flavour] = {
                threshold: RateMap(wp_dir / f"{prefix}FR_jet{threshold}.root", FAKE_RATE_HISTOGRAM)
                for threshold in set(self.jet_thresholds.values())
            }
            self.prompt_maps[flavour] = RateMap(wp_dir / f"{prefix}PR.root", PROMPT_RATE_HISTOGRAM[prefix])
        logger.info("fake rates for %s from %s (e: %s, mu: %s)", year, era_dir,
                    fake_config["electron_wp"], fake_config["muon_wp"])

    def rates(self, pt, eta, pdg_id, ele_jet, mu_jet, stat_shift=None):
        """Prompt rate p and fake rate f for each lepton.

        stat_shift: None, or (flavour, +1/-1) to move f of that flavour by its statistical error.
        """
        abs_pdg = np.abs(np.asarray(pdg_id))
        prompt_rate = np.ones(len(abs_pdg))  # Latinos defaults for a lepton that is neither e nor mu
        fake_rate = np.zeros(len(abs_pdg))
        for flavour, jet in ((ELECTRON_PDGID, ele_jet), (MUON_PDGID, mu_jet)):
            is_flavour = abs_pdg == flavour
            if not np.any(is_flavour):
                continue
            p, _ = self.prompt_maps[flavour].lookup(pt[is_flavour], eta[is_flavour], pt_cap_gev=None)
            f, f_error = self.fake_maps[flavour][jet].lookup(
                pt[is_flavour], eta[is_flavour], pt_cap_gev=self.fake_rate_pt_cap_gev
            )
            if stat_shift is not None and stat_shift[0] == flavour:
                f = f + stat_shift[1] * f_error
            prompt_rate[is_flavour] = p
            fake_rate[is_flavour] = f
        return prompt_rate, fake_rate

    def event_weights(self, l1, l2, ele_jet=None, mu_jet=None, stat_shift=None):
        """Weight for each event from its two leptons (dicts or records with pt, eta, pdgId, is_tight)."""
        ele_jet = ele_jet or self.jet_thresholds["nominal"]
        mu_jet = mu_jet or self.jet_thresholds["nominal"]
        p1, f1 = self.rates(l1["pt"], l1["eta"], l1["pdgId"], ele_jet, mu_jet, stat_shift)
        p2, f2 = self.rates(l2["pt"], l2["eta"], l2["pdgId"], ele_jet, mu_jet, stat_shift)
        bad = (p1 <= f1) | (p2 <= f2)
        if np.any(bad):
            logger.warning("fake rate >= prompt rate for %d events: weight set to 0", int(np.sum(bad)))
        weight = fake_event_weight_2l(p1, f1, l1["is_tight"], p2, f2, l2["is_tight"])
        return np.where(bad | ~np.isfinite(weight), 0.0, weight)

    def variations(self, l1, l2):
        """Nominal weight and {name: (up_ratio, down_ratio)}, ratios to the nominal (0 where it is 0)."""
        nominal = self.event_weights(l1, l2)
        thr = self.jet_thresholds
        shifted = {
            "e": (self.event_weights(l1, l2, ele_jet=thr["up"]), self.event_weights(l1, l2, ele_jet=thr["down"])),
            "m": (self.event_weights(l1, l2, mu_jet=thr["up"]), self.event_weights(l1, l2, mu_jet=thr["down"])),
            "stat_m": (
                self.event_weights(l1, l2, stat_shift=(MUON_PDGID, +1)),
                self.event_weights(l1, l2, stat_shift=(MUON_PDGID, -1)),
            ),
        }
        if self.reproduce_stat_ele_bug:
            # ORIGINAL BEHAVIOUR KEPT (Latinos bug, on request): electron stat variation == nominal
            shifted["stat_e"] = (nominal, nominal)
        else:
            shifted["stat_e"] = (
                self.event_weights(l1, l2, stat_shift=(ELECTRON_PDGID, +1)),
                self.event_weights(l1, l2, stat_shift=(ELECTRON_PDGID, -1)),
            )
        safe = np.where(nominal != 0, nominal, 1.0)
        ratios = {
            name: (np.where(nominal != 0, up / safe, 0.0), np.where(nominal != 0, down / safe, 0.0))
            for name, (up, down) in shifted.items()
        }
        return nominal, ratios


_CACHE = {}


def _leading_pair(pruned_ev):
    """Leading / sub-leading lepton of the (single) selected ll_pair, as flat numpy arrays."""
    pair = ak.firsts(pruned_ev["selected_ll_pair"])
    leptons = []
    for leg in ("l1", "l2"):
        lep = pair[leg]
        if "is_tight" not in lep.fields:
            raise KeyError(
                "ll_pair leptons have no 'is_tight' field: define it with add_cut: is_tight: [...] on "
                "muons and electrons in the workflow (see hww_fakerate.yaml)"
            )
        leptons.append({
            "pt": ak.to_numpy(ak.fill_none(lep.pt, 0.0)).astype(np.float64),
            "eta": ak.to_numpy(ak.fill_none(lep.eta, 0.0)).astype(np.float64),
            "pdgId": ak.to_numpy(ak.fill_none(lep.pdgId, 0)).astype(np.int64),
            "is_tight": ak.to_numpy(ak.fill_none(lep.is_tight, False)).astype(bool),
        })
    return leptons


def add_fake_rate_weights(pruned_ev, year, fake_config, weights_container):
    """Add the fake weight and its variations to a coffea Weights container (data, fake categories)."""
    key = (year, repr(sorted(fake_config.items(), key=lambda kv: kv[0])))
    if key not in _CACHE:
        _CACHE[key] = FakeRateWeights(year, fake_config)
    fake_weights = _CACHE[key]
    l1, l2 = _leading_pair(pruned_ev)
    nominal, ratios = fake_weights.variations(l1, l2)
    era = year[:4]
    weights_container.add("fake_rate", nominal)
    ones = np.ones(len(nominal))
    for name, label in (("e", "e"), ("m", "m"), ("stat_e", "stat_e"), ("stat_m", "stat_m")):
        up, down = ratios[name]
        weights_container.add(f"CMS_fake_{label}_{era}", ones, weightUp=up, weightDown=down)
    n_tight = l1["is_tight"].astype(int) + l2["is_tight"].astype(int)
    print(
        f"fake rates ({year}): {len(nominal)} events, tight leptons 0/1/2 = "
        f"{np.sum(n_tight == 0)}/{np.sum(n_tight == 1)}/{np.sum(n_tight == 2)}, "
        f"sum of weights = {nominal.sum():.3f}, negative weights = {np.sum(nominal < 0)}"
    )

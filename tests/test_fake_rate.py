"""Tests for analysis/corrections/fake_rate.py (Latinos fake-rate method).

Run from the repository root:  python tests/test_fake_rate.py   (or python -m pytest tests/test_fake_rate.py)
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analysis.corrections.fake_rate import (  # noqa: E402
    FakeRateWeights, RateMap, fake_event_weight_2l, lepton_probabilities, LATINOS_ERA, DEFAULT_DIRECTORY,
)

CONFIG = {
    "directory": "analysis/data/fake_rates/latinos",
    "binning": "pt",
    "electron_wp": "cutBased_MediumID_tthMVA_Run3",
    "muon_wp": "cut_TightID_pfIsoTight_HWW_tthmva_67",
    "jet_threshold": {"nominal": 30, "down": 20, "up": 40},
    "fake_rate_pt_cap": 35,
}


def close(a, b, tol=1e-9):
    return bool(np.all(np.isclose(a, b, rtol=tol, atol=tol)))


def latinos_get_fr_2l(p1, f1, t1, p2, f2, t2):
    """Line-by-line copy of GetFR_2l (fake_rate_reader_class.cc) for one event, as reference."""
    if t1 == 1:
        pp1 = p1 * (1. - f1) / (p1 - f1); fp1 = f1 * (1. - p1) / (p1 - f1)
    else:
        pp1 = p1 * f1 / (p1 - f1); fp1 = f1 * p1 / (p1 - f1)
    if t2 == 1:
        pp2 = p2 * (1. - f2) / (p2 - f2); fp2 = f2 * (1. - p2) / (p2 - f2)
    else:
        pp2 = p2 * f2 / (p2 - f2); fp2 = f2 * p2 / (p2 - f2)
    PF, FP, FF = pp1 * fp2, fp1 * pp2, fp1 * fp2
    if t1 + t2 == 1:
        FF *= -1.
    else:
        PF *= -1.; FP *= -1.
    return PF + FP + FF


def test_weight_matches_latinos_formula():
    rng = np.random.default_rng(1)
    p1, p2 = rng.uniform(0.3, 0.99, 50), rng.uniform(0.3, 0.99, 50)
    f1, f2 = rng.uniform(0.0, 0.3, 50), rng.uniform(0.0, 0.3, 50)
    for t1 in (0, 1):
        for t2 in (0, 1):
            ours = fake_event_weight_2l(p1, f1, np.full(50, t1), p2, f2, np.full(50, t2))
            ref = [latinos_get_fr_2l(a, b, t1, c, d, t2) for a, b, c, d in zip(p1, f1, p2, f2)]
            assert close(ours, ref, 1e-12), (t1, t2)


def test_limits():
    for t1 in (0, 1):
        for t2 in (0, 1):  # no fakes (f = 0): no Fake background
            assert close(fake_event_weight_2l(0.9, 0.0, t1, 0.9, 0.0, t2), 0.0)
    f = 0.2  # p = 1: one loose-not-tight lepton gets the classic fake factor f/(1-f)
    assert close(fake_event_weight_2l(1.0, f, 1, 1.0, f, 0), f / (1 - f))
    assert close(fake_event_weight_2l(1.0, f, 1, 1.0, f, 1), 0.0)
    assert close(fake_event_weight_2l(1.0, f, 0, 1.0, f, 0), -(f / (1 - f)) ** 2)


def test_probabilities():
    p, f = 0.9, 0.2
    P, F = lepton_probabilities(p, f, False)
    assert close(P + F, 2 * p * f / (p - f))
    P, F = lepton_probabilities(p, f, True)
    assert close(P + F, (p + f - 2 * p * f) / (p - f))


def test_rate_lookup_like_root():
    import uproot
    path = DEFAULT_DIRECTORY / "2022_v12_pt" / CONFIG["muon_wp"] / "MuonFR_jet30.root"
    rate = RateMap(path, "FR_pT_eta_EWKcorr")
    v = uproot.open(path)["FR_pT_eta_EWKcorr"].values()
    assert close(rate.lookup([12.0], [0.5], 1000)[0], v[0, 0])
    assert close(rate.lookup([12.0], [-2.0], 1000)[0], v[0, 1])     # |eta| is used
    assert close(rate.lookup([200.0], [0.5], 35)[0], v[5, 0])       # 35 GeV cap -> 35-40 GeV bin
    assert close(rate.lookup([5.0], [0.5], 35)[0], 0.0)             # underflow -> 0 (ROOT)
    assert close(rate.lookup([20.0], [2.6], 35)[0], 0.0)            # |eta| overflow -> 0 (ROOT)
    assert close(rate.lookup([15.0], [0.5], 35)[0], v[1, 0])        # an edge belongs to the upper bin
    pr = RateMap(DEFAULT_DIRECTORY / "2022_v12_pt" / CONFIG["muon_wp"] / "MuonPR.root", "h_Muon_signal_pt_eta_bin")
    vp = uproot.open(pr.path)["h_Muon_signal_pt_eta_bin"].values()
    assert close(pr.lookup([500.0], [0.5], None)[0], vp[-1, 0])     # prompt rate: capped at last bin centre


def test_all_years_load_and_rates_are_sane():
    pt = np.array([13.0, 20.0, 30.0, 34.0, 60.0] * 2)
    eta = np.array([0.3, -1.0, 1.2, 2.0, -2.3] * 2)
    pdg = np.array([11] * 5 + [13] * 5)
    for year in LATINOS_ERA:
        w = FakeRateWeights(year, CONFIG)
        for jet in (20, 30, 40):
            p, f = w.rates(pt, eta, pdg, jet, jet)
            assert np.all((p > 0) & (p <= 1)), (year, jet, p)
            assert np.all((f >= 0) & (f < p)), (year, jet, f, p)


def test_variations_and_stat_fix():
    w = FakeRateWeights("2022postEE", CONFIG)
    l1 = {"pt": np.array([40.0, 25.0]), "eta": np.array([0.5, 1.8]), "pdgId": np.array([13, 11]),
          "is_tight": np.array([True, True])}
    l2 = {"pt": np.array([15.0, 18.0]), "eta": np.array([1.0, 0.2]), "pdgId": np.array([-11, -13]),
          "is_tight": np.array([False, False])}
    nominal, ratios = w.variations(l1, l2)
    assert np.all(nominal > 0)
    assert set(ratios) == {"e", "m", "stat_e", "stat_m"}
    assert not close(ratios["stat_e"][0][0], 1.0)   # event 0: loose electron -> electron variations act
    assert not close(ratios["e"][0][0], 1.0)
    assert not close(ratios["stat_m"][0][1], 1.0)   # event 1: loose muon -> muon variations act
    w_bug = FakeRateWeights("2022postEE", dict(CONFIG, reproduce_latinos_stat_ele_bug=True))
    _, ratios_bug = w_bug.variations(l1, l2)
    assert close(ratios_bug["stat_e"][0], 1.0) and close(ratios_bug["stat_e"][1], 1.0)


def test_workflow_config_has_fake_block():
    from analysis.workflows.config import WorkflowConfigBuilder
    cfg = WorkflowConfigBuilder("hww_fakerate").build_workflow_config()
    assert cfg.fake_rates["electron_wp"] == CONFIG["electron_wp"]
    cats = cfg.event_selection["categories"]
    base = [c for c in cats["base"] if c not in ("both_tight", "both_prompt")]
    for fake_cat in cfg.fake_rates["categories"]:
        assert fake_cat in cats and "is_data" in cats[fake_cat]
        # the fake categories must have exactly the base selection, apart from the tight/prompt/flavour cuts
        common = [c for c in cats[fake_cat] if c not in ("is_data", "subleading_electron", "subleading_muon")]
        assert common == base, (fake_cat, common, base)


if __name__ == "__main__":
    failed = 0
    for name, func in list(globals().items()):
        if name.startswith("test_") and callable(func):
            try:
                func()
                print("PASS", name)
            except Exception as error:  # noqa: BLE001
                failed += 1
                print("FAIL", name, repr(error))
    print("all passed" if not failed else f"{failed} failed")
    sys.exit(1 if failed else 0)

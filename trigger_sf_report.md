# Trigger SF test report

Generated 2026-12-07 07:04 by trigger_sf_report.ipynb, running analysis/corrections/trigger.py (sha256 6d23c5a6e464).

Events: first 20000 entries of ZHto2Zto4L (2022preEE), 2213 with >= 1 selected lepton (hww object selection, no lepton corrections). Lepton working points: muon tight_HWW (id, iso, promptMVA), electron Medium + ttHMVA_Run3. For each case hlt_paths and event_weights: trigger: flags contain exactly the listed flags.

## Summary

| case | flags | code path | max d eff_data | max d eff_MC | max d SF | events \|d SF\| > 1e-6 |
|---|---|---|---|---|---|---|
| A | SingleMu, SingleEle | single lepton code (calculate_SingleMuSingleEle_SF) | 9.0e-01 | 9.2e-01 | 9.3e-01 | 302 |
| B | MuEle_HWW | OR of all triggers (calculate_DoubleL_SF) | 1.1e-16 | 1.1e-16 | 1.1e-16 | 0 |
| C | DiMu | OR of all triggers (calculate_DoubleL_SF) | 1.1e-16 | 0.0e+00 | 4.4e-16 | 0 |
| D | SingleMu, SingleEle, MuEle_HWW, DiMu | OR of all triggers (calculate_DoubleL_SF) | 3.3e-16 | 3.3e-16 | 6.7e-16 | 0 |

Leg efficiency files (json pT / eta range, MC):

- IsoMu24: IsoMu24_pt_eta_efficiency.json, pT [5, 150], eta [-2.4, 2.4]
- Mu23: Mu23_pt_eta_efficiency.json, pT [9.5, 150], eta [-2.4, 2.4]
- Mu12: Mu12_pt_eta_efficiency.json, pT [3, 150], eta [-2.4, 2.4]
- Mu17: Mu17_Mu8_leg1_pt_eta_efficiency.json, pT [0, 200], eta [-2.4, 2.4]
- Mu8: Mu17_Mu8_leg2_pt_eta_efficiency.json, pT [0, 200], eta [-2.4, 2.4]
- Ele30: Ele30_pt_eta_efficiency.json, pT [5, 80], eta [-2.5, 2.5]
- Ele23: Ele23_Ele12_leg1_pt_eta_efficiency.json, pT [0, 200], eta [-2.5, 2.5]
- Ele12: Ele23_Ele12_leg2_pt_eta_efficiency.json, pT [0, 200], eta [-2.5, 2.5]

## Case A: only single lepton triggers: SingleMu + SingleEle

Flags: SingleMu, SingleEle. Code path: **single lepton code (calculate_SingleMuSingleEle_SF)**.

The code uses the existing single lepton code (calculate_SingleMuSingleEle_SF). Per event it takes the leading selected muon and the leading selected electron: eff = 1 - (1 - eff_IsoMu24(mu1)) (1 - eff_Ele30(e1)), separately for data and MC; SF = eff_data / eff_MC. Events where the efficiency is 0 get eff = 1 (SF = 1). The independent check implements this formula with the json binning limits.

Trigger statuses reported by the code:

- [SingleMu] IsoMu24: applied
- [SingleEle] Ele30_WPTight_Gsf: applied

Code log:

    WARNING: Double Lepton Trigger does not have any triggers listed in the workflow config file.
    Only SingleMu and SingleEle, but no double lepton trigger provided. Applying the SingleMu and SingleEle trigger SF to all events with 1 or more muons.

**Agreement code vs independent calculation** (all events): max |d eff_data| = 9.0e-01, max |d eff_MC| = 9.2e-01, max |d SF| = 9.3e-01, events with |d SF| > 1e-6: 302

Events with the largest |d SF| (of 302):

| event | channel | leptons (pT/eta) | eff data code | eff data indep. | eff MC code | eff MC indep. | SF code | SF indep. |
|---|---|---|---|---|---|---|---|---|
| 220 | mu mu | mu 252.5/1.92, mu 61.2/1.34 | 0.0010 | 0.8711 | 1.0000 | 0.9380 | 0.0010 | 0.9287 |
| 1935 | e mu | e 192.2/1.14, mu 22.5/0.81 | 0.0300 | 0.8904 | 0.0160 | 0.9134 | 1.8750 | 0.9748 |
| 1587 | e mu | e 94.4/2.29, mu 23.2/0.07 | 0.0080 | 0.8572 | 0.0050 | 0.8876 | 1.6000 | 0.9657 |
| 39 | e mu | mu 162.6/-1.75, e 24.7/-1.21 | 0.0030 | 0.8485 | 0.0020 | 0.9252 | 1.5000 | 0.9171 |
| 2001 | e e | e 99.8/-1.79, e 38.4/-1.05 | 0.0100 | 0.9109 | 0.0230 | 0.8955 | 0.4348 | 1.0172 |
| 1924 | e e | e 84.3/-1.07, e 28.3/-0.57 | 0.0100 | 0.8891 | 0.0230 | 0.9111 | 0.4348 | 0.9759 |

- e mu: 67 events differ; leading lepton pT of those: min 80.0, max 381.4 GeV
- mu mu: 32 events differ; leading lepton pT of those: min 150.1, max 367.6 GeV
- e e: 143 events differ; leading lepton pT of those: min 80.1, max 506.1 GeV
- 1 mu: 5 events differ; leading lepton pT of those: min 151.4, max 195.7 GeV
- 1 e: 55 events differ; leading lepton pT of those: min 80.1, max 206.6 GeV

Events with the largest SF from the code:

| event | channel | leptons (pT/eta) | eff data code | eff data indep. | eff MC code | eff MC indep. | SF code | SF indep. |
|---|---|---|---|---|---|---|---|---|
| 651 | 1 e | e 27.2/-2.37 | 1.0000 | 1.0000 | 0.0010 | 0.0010 | 1000.0000 | 1000.0000 |
| 365 | mu mu | mu 20.0/0.20, mu 19.6/0.73 | 1.0000 | 1.0000 | 0.0010 | 0.0010 | 1000.0000 | 1000.0000 |
| 1213 | 1 e | e 26.9/-2.36 | 1.0000 | 1.0000 | 0.0010 | 0.0010 | 1000.0000 | 1000.0000 |
| 2100 | 1 e | e 26.0/2.49 | 1.0000 | 1.0000 | 0.0020 | 0.0020 | 500.0000 | 500.0000 |
| 684 | 1 e | e 13.8/-1.48 | 1.0000 | 1.0000 | 0.0020 | 0.0020 | 500.0000 | 500.0000 |

Per channel (two leading leptons), values from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.8526 | 0.8838 | 1.0480 | 0 | 20 |
| mu mu | 619 | 619 | 0.8948 | 0.9267 | 2.5883 | 0 | 52 |
| e e | 509 | 509 | 0.8249 | 0.8763 | 0.9608 | 0 | 142 |
| 1 mu | 365 | 365 | 0.8161 | 0.8572 | 0.9851 | 0 | 83 |
| 1 e | 405 | 405 | 0.6434 | 0.7657 | 10.8051 | 0 | 112 |

### Example events

**Event 2 (e mu)**: mu pT 113.5 eta -2.04, e pT 40.7 eta -1.27

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | IsoMu24 | - | 0.8480 | - | 0.9250 |
| 2 (e) | Ele30 | - | 0.8330 | - | 0.8530 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.9746 | 0.9746 | - | - |
| eff MC | 0.9890 | 0.9890 | - | - |
| SF | 0.9855 | 0.9855 | | |

**Event 5 (mu mu)**: mu pT 197.0 eta 1.50, mu pT 188.2 eta 1.08

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | IsoMu24 | - | 0.9490 | - | 0.9570 |
| 2 (mu) | IsoMu24 | - | 0.9430 | - | 0.9540 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 1.0000 | 0.9490 | - | - |
| eff MC | 1.0000 | 0.9570 | - | - |
| SF | 1.0000 | 0.9916 | | |

**Event 0 (e e)**: e pT 51.4 eta -1.16, e pT 18.2 eta -1.90

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (e) | Ele30 | - | 0.8590 | - | 0.8850 |
| 2 (e) | Ele30 | - | 0.0030 | - | 0.0040 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.8590 | 0.8590 | - | - |
| eff MC | 0.8850 | 0.8850 | - | - |
| SF | 0.9706 | 0.9706 | | |

**Event 9 (1 mu)**: mu pT 57.7 eta -1.88

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | IsoMu24 | - | 0.8830 | - | 0.9300 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.8830 | 0.8830 | - | - |
| eff MC | 0.9300 | 0.9300 | - | - |
| SF | 0.9495 | 0.9495 | | |

**Event 4 (1 e)**: e pT 47.3 eta -1.89

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (e) | Ele30 | - | 0.8840 | - | 0.8670 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.8840 | 0.8840 | - | - |
| eff MC | 0.8670 | 0.8670 | - | - |
| SF | 1.0196 | 1.0196 | | |

Note: the single lepton code uses only the leading muon and the leading electron, so in mu mu (e e) events the second muon (electron) does not enter. In the OR code (cases B-D) both leading leptons enter.

## Case B: only MuEle_HWW

Flags: MuEle_HWW. Code path: **OR of all triggers (calculate_DoubleL_SF)**.

The code combines all listed triggers into one OR (calculate_DoubleL_SF). It takes the two leading leptons (muons and electrons together, by pT). Each lepton gets the efficiency of every leg of its flavour in the listed triggers (HWW efficiency jsons; 0 below the lowest pT edge or outside the eta range, last pT bin above the highest edge). Legs of one flavour are treated as nested in pT threshold (a lepton passing a higher-threshold leg also passes the lower ones; eff(higher) is lowered to eff(lower) where the files violate this). eff(OR) = sum over the combinations of 'highest leg passed' of both leptons for which at least one trigger fires (single lepton trigger: one lepton passes its leg; double lepton trigger: two different leptons pass its two legs). SF = eff_data / eff_MC (0 if eff_MC = 0). Events with fewer leptons than the smallest trigger needs get SF = 1. The independent check enumerates the pass/fail patterns of the legs directly (lepton passes leg L if u < eff_L, one uniform u per lepton); the toy MC samples this u.

Trigger statuses reported by the code:

- [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL: applied
- [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: applied

Code log:

    WARNING: Single Lepton Trigger does not have any triggers listed in the workflow config file.
    Only double lepton triggers are used for the trigger SF. Are you sure this is correct? At least one single lepton trigger is probably expected.
    DoubleL SF: 1443 / 2213 events with >= 2 lepton(s), 1131 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent calculation** (all events): max |d eff_data| = 1.1e-16, max |d eff_MC| = 1.1e-16, max |d SF| = 1.1e-16, events with |d SF| > 1e-6: 0

Events with the largest SF from the code:

| event | channel | leptons (pT/eta) | eff data code | eff data indep. | eff MC code | eff MC indep. | SF code | SF indep. |
|---|---|---|---|---|---|---|---|---|
| 1874 | e mu | e 15.0/0.85, mu 13.7/2.10 | 0.0018 | 0.0018 | 0.0010 | 0.0010 | 1.8952 | 1.8952 |
| 1451 | e mu | mu 16.7/-2.19, e 15.3/-1.31 | 0.0046 | 0.0046 | 0.0028 | 0.0028 | 1.6119 | 1.6119 |
| 362 | e mu | e 20.6/-0.62, mu 20.1/-0.88 | 0.1118 | 0.1118 | 0.0854 | 0.0854 | 1.3082 | 1.3082 |
| 191 | e mu | mu 22.5/0.07, e 13.8/1.90 | 0.0058 | 0.0058 | 0.0049 | 0.0049 | 1.1671 | 1.1671 |
| 1398 | e mu | e 37.9/2.02, mu 11.4/1.22 | 0.5805 | 0.5805 | 0.5695 | 0.5695 | 1.0193 | 1.0193 |

Per channel (two leading leptons), values from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.8333 | 0.8740 | 0.9405 | 3 | 0 |
| mu mu | 619 | 619 | 0.0000 | 0.0000 | 0.0000 | 619 | 0 |
| e e | 509 | 509 | 0.0000 | 0.0000 | 0.0000 | 509 | 0 |
| 1 mu | 365 | 0 | - | - | 1.0000 | 0 | 365 |
| 1 e | 405 | 0 | - | - | 1.0000 | 0 | 405 |

### Example events

**Event 2 (e mu)**: mu pT 113.5 eta -2.04, e pT 40.7 eta -1.27

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | Mu12 | 0.8940 | 0.8940 | 0.9700 | 0.9700 |
| 1 (mu) | Mu23 | 0.8940 | 0.8940 | 0.9700 | 0.9700 |
| 2 (e) | Ele12 | 0.9480 | 0.9480 | 0.9580 | 0.9580 |
| 2 (e) | Ele23 | 0.9480 | 0.9480 | 0.9580 | 0.9580 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.8475 | 0.9293 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.8475 | 0.9293 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.8475 | 0.8475 | 0.8475 | 0.8473 +- 0.0006 |
| eff MC | 0.9293 | 0.9293 | 0.9293 | 0.9292 +- 0.0004 |
| SF | 0.9120 | 0.9120 | | |

Closed form used: eff(mu>=23) eff(e>=12) + [eff(mu>=12) - eff(mu>=23)] eff(e>=23)

**Event 5 (mu mu)**: mu pT 197.0 eta 1.50, mu pT 188.2 eta 1.08

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | Mu12 | 0.9630 | 0.9630 | 0.9910 | 0.9910 |
| 1 (mu) | Mu23 | 0.9630 | 0.9630 | 0.9910 | 0.9910 |
| 2 (mu) | Mu12 | 0.9660 | 0.9660 | 0.9700 | 0.9700 |
| 2 (mu) | Mu23 | 0.9660 | 0.9660 | 0.9700 | 0.9700 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.0000 | 0.0000 | - | 0.0000 +- 0.0000 |
| eff MC | 0.0000 | 0.0000 | - | 0.0000 +- 0.0000 |
| SF | 0.0000 | 0.0000 | | |

**Event 0 (e e)**: e pT 51.4 eta -1.16, e pT 18.2 eta -1.90

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (e) | Ele12 | 0.9530 | 0.9530 | 0.9630 | 0.9630 |
| 1 (e) | Ele23 | 0.9530 | 0.9530 | 0.9630 | 0.9630 |
| 2 (e) | Ele12 | 0.7700 | 0.7700 | 0.8670 | 0.8670 |
| 2 (e) | Ele23 | 0.0060 | 0.0060 | 0.0080 | 0.0080 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.0000 | 0.0000 | - | 0.0000 +- 0.0000 |
| eff MC | 0.0000 | 0.0000 | - | 0.0000 +- 0.0000 |
| SF | 0.0000 | 0.0000 | | |

## Case C: only DiMu

Flags: DiMu. Code path: **OR of all triggers (calculate_DoubleL_SF)**.

The code combines all listed triggers into one OR (calculate_DoubleL_SF). It takes the two leading leptons (muons and electrons together, by pT). Each lepton gets the efficiency of every leg of its flavour in the listed triggers (HWW efficiency jsons; 0 below the lowest pT edge or outside the eta range, last pT bin above the highest edge). Legs of one flavour are treated as nested in pT threshold (a lepton passing a higher-threshold leg also passes the lower ones; eff(higher) is lowered to eff(lower) where the files violate this). eff(OR) = sum over the combinations of 'highest leg passed' of both leptons for which at least one trigger fires (single lepton trigger: one lepton passes its leg; double lepton trigger: two different leptons pass its two legs). SF = eff_data / eff_MC (0 if eff_MC = 0). Events with fewer leptons than the smallest trigger needs get SF = 1. The independent check enumerates the pass/fail patterns of the legs directly (lepton passes leg L if u < eff_L, one uniform u per lepton); the toy MC samples this u.

Trigger statuses reported by the code:

- [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8: applied

Code log:

    WARNING: Single Lepton Trigger does not have any triggers listed in the workflow config file.
    Only double lepton triggers are used for the trigger SF. Are you sure this is correct? At least one single lepton trigger is probably expected.
    DoubleL SF: 1443 / 2213 events with >= 2 lepton(s), 836 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent calculation** (all events): max |d eff_data| = 1.1e-16, max |d eff_MC| = 0.0e+00, max |d SF| = 4.4e-16, events with |d SF| > 1e-6: 0

Events with the largest SF from the code:

| event | channel | leptons (pT/eta) | eff data code | eff data indep. | eff MC code | eff MC indep. | SF code | SF indep. |
|---|---|---|---|---|---|---|---|---|
| 1561 | mu mu | mu 16.5/1.60, mu 16.0/1.50 | 0.1733 | 0.1733 | 0.0506 | 0.0506 | 3.4259 | 3.4259 |
| 1708 | mu mu | mu 16.9/-1.95, mu 15.7/-0.40 | 0.0604 | 0.0604 | 0.0267 | 0.0267 | 2.2592 | 2.2592 |
| 1530 | mu mu | mu 15.6/-1.39, mu 15.1/-2.10 | 0.0166 | 0.0166 | 0.0076 | 0.0076 | 2.1999 | 2.1999 |
| 780 | mu mu | mu 36.3/-1.17, mu 11.6/-1.04 | 0.9590 | 0.9590 | 0.9428 | 0.9428 | 1.0171 | 1.0171 |
| 111 | mu mu | mu 74.1/-2.21, mu 11.2/0.16 | 0.9400 | 0.9400 | 0.9355 | 0.9355 | 1.0048 | 1.0048 |

Per channel (two leading leptons), values from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.0000 | 0.0000 | 0.0000 | 315 | 0 |
| mu mu | 619 | 619 | 0.8821 | 0.9314 | 0.9363 | 12 | 0 |
| e e | 509 | 509 | 0.0000 | 0.0000 | 0.0000 | 509 | 0 |
| 1 mu | 365 | 0 | - | - | 1.0000 | 0 | 365 |
| 1 e | 405 | 0 | - | - | 1.0000 | 0 | 405 |

### Example events

**Event 2 (e mu)**: mu pT 113.5 eta -2.04, e pT 40.7 eta -1.27

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | Mu8 | 0.9210 | 0.9210 | 0.9680 | 0.9680 |
| 1 (mu) | Mu17 | 0.9210 | 0.9210 | 0.9680 | 0.9680 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.0000 | 0.0000 | - | 0.0000 +- 0.0000 |
| eff MC | 0.0000 | 0.0000 | - | 0.0000 +- 0.0000 |
| SF | 0.0000 | 0.0000 | | |

**Event 5 (mu mu)**: mu pT 197.0 eta 1.50, mu pT 188.2 eta 1.08

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | Mu8 | 0.9630 | 0.9630 | 0.9880 | 0.9880 |
| 1 (mu) | Mu17 | 0.9630 | 0.9630 | 0.9880 | 0.9880 |
| 2 (mu) | Mu8 | 0.9840 | 0.9840 | 0.9730 | 0.9730 |
| 2 (mu) | Mu17 | 0.9840 | 0.9840 | 0.9730 | 0.9730 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.9476 | 0.9613 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.9476 | 0.9476 | 0.9476 | 0.9472 +- 0.0004 |
| eff MC | 0.9613 | 0.9613 | 0.9613 | 0.9610 +- 0.0003 |
| SF | 0.9857 | 0.9857 | | |

Closed form used: b1 a2 + a1 b2 - b1 b2  (a = eff(Mu8), b = eff(Mu17))

**Event 0 (e e)**: e pT 51.4 eta -1.16, e pT 18.2 eta -1.90

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.0000 | 0.0000 | - | 0.0000 +- 0.0000 |
| eff MC | 0.0000 | 0.0000 | - | 0.0000 +- 0.0000 |
| SF | 0.0000 | 0.0000 | | |

## Case D: single + double lepton triggers: SingleMu + SingleEle + MuEle_HWW + DiMu

Flags: SingleMu, SingleEle, MuEle_HWW, DiMu. Code path: **OR of all triggers (calculate_DoubleL_SF)**.

The code combines all listed triggers into one OR (calculate_DoubleL_SF). It takes the two leading leptons (muons and electrons together, by pT). Each lepton gets the efficiency of every leg of its flavour in the listed triggers (HWW efficiency jsons; 0 below the lowest pT edge or outside the eta range, last pT bin above the highest edge). Legs of one flavour are treated as nested in pT threshold (a lepton passing a higher-threshold leg also passes the lower ones; eff(higher) is lowered to eff(lower) where the files violate this). eff(OR) = sum over the combinations of 'highest leg passed' of both leptons for which at least one trigger fires (single lepton trigger: one lepton passes its leg; double lepton trigger: two different leptons pass its two legs). SF = eff_data / eff_MC (0 if eff_MC = 0). Events with fewer leptons than the smallest trigger needs get SF = 1. The independent check enumerates the pass/fail patterns of the legs directly (lepton passes leg L if u < eff_L, one uniform u per lepton); the toy MC samples this u.

Trigger statuses reported by the code:

- [SingleMu] IsoMu24: applied
- [SingleEle] Ele30_WPTight_Gsf: applied
- [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL: applied
- [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: applied
- [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8: applied

Code log:

    Single and double lepton triggers are combined into one OR for the trigger SF.
    DoubleL SF: 2213 / 2213 events with >= 1 lepton(s), 232 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent calculation** (all events): max |d eff_data| = 3.3e-16, max |d eff_MC| = 3.3e-16, max |d SF| = 6.7e-16, events with |d SF| > 1e-6: 0

Events with the largest SF from the code:

| event | channel | leptons (pT/eta) | eff data code | eff data indep. | eff MC code | eff MC indep. | SF code | SF indep. |
|---|---|---|---|---|---|---|---|---|
| 1821 | e e | e 25.1/2.24, e 20.4/1.25 | 0.0100 | 0.0100 | 0.0010 | 0.0010 | 9.9910 | 9.9910 |
| 1819 | 1 e | e 24.3/1.50 | 0.0040 | 0.0040 | 0.0010 | 0.0010 | 4.0000 | 4.0000 |
| 1379 | 1 e | e 20.5/1.47 | 0.0040 | 0.0040 | 0.0010 | 0.0010 | 4.0000 | 4.0000 |
| 470 | 1 e | e 16.2/1.51 | 0.0040 | 0.0040 | 0.0010 | 0.0010 | 4.0000 | 4.0000 |
| 1786 | e e | e 18.3/-0.37, e 15.1/1.56 | 0.0040 | 0.0040 | 0.0010 | 0.0010 | 4.0000 | 4.0000 |

Per channel (two leading leptons), values from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.9307 | 0.9451 | 0.9848 | 1 | 0 |
| mu mu | 619 | 619 | 0.9553 | 0.9673 | 0.9760 | 12 | 0 |
| e e | 509 | 509 | 0.8423 | 0.8624 | 0.9761 | 19 | 0 |
| 1 mu | 365 | 365 | 0.6140 | 0.6467 | 0.7033 | 98 | 2 |
| 1 e | 405 | 405 | 0.4910 | 0.5165 | 0.7504 | 102 | 9 |

### Example events

**Event 2 (e mu)**: mu pT 113.5 eta -2.04, e pT 40.7 eta -1.27

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | Mu8 | 0.9210 | 0.9210 | 0.9680 | 0.9680 |
| 1 (mu) | Mu12 | 0.8940 | 0.8940 | 0.9680 | 0.9680 |
| 1 (mu) | Mu17 | 0.8940 | 0.8940 | 0.9680 | 0.9680 |
| 1 (mu) | Mu23 | 0.8940 | 0.8940 | 0.9680 | 0.9680 |
| 1 (mu) | IsoMu24 | 0.8480 | 0.8480 | 0.9250 | 0.9250 |
| 2 (e) | Ele12 | 0.9480 | 0.9480 | 0.9580 | 0.9580 |
| 2 (e) | Ele23 | 0.9480 | 0.9480 | 0.9580 | 0.9580 |
| 2 (e) | Ele30 | 0.8330 | 0.8330 | 0.8530 | 0.8530 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.8480 | 0.9250 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.8330 | 0.8530 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.8475 | 0.9273 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.8475 | 0.9273 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.9799 | 0.9799 | - | 0.9799 +- 0.0002 |
| eff MC | 0.9935 | 0.9935 | - | 0.9935 +- 0.0001 |
| SF | 0.9863 | 0.9863 | | |

**Event 5 (mu mu)**: mu pT 197.0 eta 1.50, mu pT 188.2 eta 1.08

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | Mu8 | 0.9630 | 0.9630 | 0.9880 | 0.9880 |
| 1 (mu) | Mu12 | 0.9630 | 0.9630 | 0.9880 | 0.9880 |
| 1 (mu) | Mu17 | 0.9630 | 0.9630 | 0.9880 | 0.9880 |
| 1 (mu) | Mu23 | 0.9630 | 0.9630 | 0.9880 | 0.9880 |
| 1 (mu) | IsoMu24 | 0.9490 | 0.9490 | 0.9570 | 0.9570 |
| 2 (mu) | Mu8 | 0.9840 | 0.9840 | 0.9730 | 0.9730 |
| 2 (mu) | Mu12 | 0.9660 | 0.9660 | 0.9700 | 0.9700 |
| 2 (mu) | Mu17 | 0.9660 | 0.9660 | 0.9700 | 0.9700 |
| 2 (mu) | Mu23 | 0.9660 | 0.9660 | 0.9700 | 0.9700 |
| 2 (mu) | IsoMu24 | 0.9430 | 0.9430 | 0.9540 | 0.9540 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.9971 | 0.9980 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.9476 | 0.9613 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.9977 | 0.9977 | - | 0.9975 +- 0.0001 |
| eff MC | 0.9986 | 0.9986 | - | 0.9986 +- 0.0001 |
| SF | 0.9991 | 0.9991 | | |

**Event 0 (e e)**: e pT 51.4 eta -1.16, e pT 18.2 eta -1.90

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (e) | Ele12 | 0.9530 | 0.9530 | 0.9630 | 0.9630 |
| 1 (e) | Ele23 | 0.9530 | 0.9530 | 0.9630 | 0.9630 |
| 1 (e) | Ele30 | 0.8590 | 0.8590 | 0.8850 | 0.8850 |
| 2 (e) | Ele12 | 0.7700 | 0.7700 | 0.8670 | 0.8670 |
| 2 (e) | Ele23 | 0.0060 | 0.0060 | 0.0080 | 0.0080 |
| 2 (e) | Ele30 | 0.0030 | 0.0030 | 0.0040 | 0.0040 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.8594 | 0.8855 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.8594 | 0.8594 | - | 0.8591 +- 0.0006 |
| eff MC | 0.8855 | 0.8855 | - | 0.8856 +- 0.0005 |
| SF | 0.9706 | 0.9706 | | |

**Event 9 (1 mu)**: mu pT 57.7 eta -1.88

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (mu) | Mu8 | 0.9250 | 0.9250 | 0.9730 | 0.9730 |
| 1 (mu) | Mu12 | 0.9180 | 0.9180 | 0.9720 | 0.9720 |
| 1 (mu) | Mu17 | 0.9180 | 0.9180 | 0.9720 | 0.9720 |
| 1 (mu) | Mu23 | 0.9180 | 0.9180 | 0.9720 | 0.9720 |
| 1 (mu) | IsoMu24 | 0.8830 | 0.8830 | 0.9300 | 0.9300 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.8830 | 0.9300 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.8830 | 0.8830 | - | 0.8833 +- 0.0005 |
| eff MC | 0.9300 | 0.9300 | - | 0.9299 +- 0.0004 |
| SF | 0.9495 | 0.9495 | | |

**Event 4 (1 e)**: e pT 47.3 eta -1.89

| lepton | leg | eff data (code) | eff data (indep.) | eff MC (code) | eff MC (indep.) |
|---|---|---|---|---|---|
| 1 (e) | Ele12 | 0.9710 | 0.9710 | 0.9750 | 0.9750 |
| 1 (e) | Ele23 | 0.9710 | 0.9710 | 0.9750 | 0.9750 |
| 1 (e) | Ele30 | 0.8840 | 0.8840 | 0.8670 | 0.8670 |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.8840 | 0.8670 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |

| | code | independent (exact) | closed form | toy MC (400k) |
|---|---|---|---|---|
| eff data | 0.8840 | 0.8840 | - | 0.8835 +- 0.0005 |
| eff MC | 0.8670 | 0.8670 | - | 0.8664 +- 0.0005 |
| SF | 1.0196 | 1.0196 | | |


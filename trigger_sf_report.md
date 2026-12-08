# Trigger SF test report

Generated 2026-12-08 10:49 by trigger_sf_report.ipynb, running analysis/corrections/trigger.py (sha256 5754329432c3).

Events: first 20000 entries of ZHto2Zto4L (2022preEE), 2213 with >= 1 selected lepton (hww object selection, no lepton corrections). Lepton working points: muon tight_HWW (id, iso, promptMVA), electron Medium + ttHMVA_Run3. In each case hlt_paths and event_weights: trigger: flags hold exactly the listed flags, and the events are those of the selection named.

Everything below 'independent' is computed in the notebook without the code of trigger.py: leg efficiencies by evaluating the json files (and by walking the json by hand for the example events), the OR by enumerating the pass/fail patterns of the legs, plus a closed formula where there is one and a toy Monte Carlo for the example events.

## Summary

| case | WPs | flags | selection | events | code path | max d eff_data | max d eff_MC | max d SF | events with d SF > 1e-6 | mean SF |
|---|---|---|---|---|---|---|---|---|---|---|
| A | HWW | SingleMu, SingleEle | >= 1 lepton | 2213 | ? | 2.2e-16 | 2.2e-16 | 4.4e-16 | 0 | 0.9088 |
| B | HWW | MuEle_HWW | one_muon and one_electron | 159 | ? | 1.1e-16 | 1.1e-16 | 1.1e-16 | 0 | 0.9212 |
| C | HWW | DiMu | two_muons, no electron | 375 | ? | 1.1e-16 | 0.0e+00 | 4.4e-16 | 0 | 0.9284 |
| D | HWW | DiEle | two_electrons, no muon | 308 | ? | 1.1e-16 | 1.1e-16 | 4.4e-16 | 0 | 0.9704 |
| E | HWW | SingleMu, SingleEle, MuEle_HWW, DiMu | >= 1 lepton | 2213 | ? | 3.3e-16 | 3.3e-16 | 6.7e-16 | 0 | 0.9067 |
| F | non-HWW | SingleMu, SingleEle | >= 1 lepton | 2213 | ? | 1.1e-16 | 0.0e+00 | 1.1e-16 | 0 | 0.8133 |
| G | non-HWW | SingleMu, SingleEle, MuEle_HWW, DiMu | >= 1 lepton | 2213 | ? | 1.1e-16 | 0.0e+00 | 1.1e-16 | 0 | 0.8422 |
| H | HWW | SingleMu, SingleEle, MuEle, MuEle_HWW, DiMu, DiEle, TriMu | >= 1 lepton | 2213 | ? | 3.3e-16 | 3.3e-16 | 8.9e-16 | 0 | 0.9138 |
| I | non-HWW, electron Tight | SingleMu, SingleEle | >= 1 lepton | 2213 | ? | 1.1e-16 | 0.0e+00 | 1.1e-16 | 0 | 0.8109 |

## Leg efficiency files

The working points only decide where the leg efficiencies come from; the calculation is the same for all.

| working points | leg | file (MC) | pT range (data) | eta range (data) | pT range (MC) | eta range (MC) |
|---|---|---|---|---|---|---|
| HWW | Ele12 | Ele23_Ele12_leg2_pt_eta_efficiency.json | [0, 200) | [-2.5, 2.5) | [0, 200) | [-2.5, 2.5) |
| HWW | Ele23 | Ele23_Ele12_leg1_pt_eta_efficiency.json | [0, 200) | [-2.5, 2.5) | [0, 200) | [-2.5, 2.5) |
| HWW | Ele30 | Ele30_pt_eta_efficiency.json | [5, 80) | [-2.5, 2.5) | [5, 80) | [-2.5, 2.5) |
| HWW | Mu8 | Mu17_Mu8_leg2_pt_eta_efficiency.json | [0, 200) | [-2.4, 2.4) | [0, 200) | [-2.4, 2.4) |
| HWW | Mu12 | Mu12_pt_eta_efficiency.json | [3, 150) | [-2.4, 2.4) | [3, 150) | [-2.4, 2.4) |
| HWW | Mu17 | Mu17_Mu8_leg1_pt_eta_efficiency.json | [0, 200) | [-2.4, 2.4) | [0, 200) | [-2.4, 2.4) |
| HWW | Mu23 | Mu23_pt_eta_efficiency.json | [9.5, 150) | [-2.4, 2.4) | [9.5, 150) | [-2.4, 2.4) |
| HWW | IsoMu24 | IsoMu24_pt_eta_efficiency.json | [5, 150) | [-2.4, 2.4) | [5, 150) | [-2.4, 2.4) |
| non-HWW | Ele30 | electronHlt.json.gz (Electron-HLT-McEff, HLT_SF_Ele30_MVAiso80ID) | [25, inf) | [-inf, inf) | [25, inf) | [-inf, inf) |
| non-HWW | IsoMu24 | 2022preEE_Muon_HLT_Eff.json (Muon-HLT-McEff, NUM_IsoMu24_DEN_CutBasedIdTight_and_PFIsoTight) | [26, 200) | [-2.4, 2.4) | [26, 200) | [-2.4, 2.4) |
| non-HWW, electron Tight | Ele30 | electronHlt.json.gz (Electron-HLT-McEff, HLT_SF_Ele30_TightID) | [25, inf) | [-inf, inf) | [25, inf) | [-inf, inf) |
| non-HWW, electron Tight | IsoMu24 | 2022preEE_Muon_HLT_Eff.json (Muon-HLT-McEff, NUM_IsoMu24_DEN_CutBasedIdTight_and_PFIsoTight) | [26, 200) | [-2.4, 2.4) | [26, 200) | [-2.4, 2.4) |

## Method of the code

The code combines all listed triggers into one OR (calculate_OR_SF). It takes the two leading leptons (muons and electrons together, by pT). Each lepton gets the efficiency of every leg of its flavour in the listed triggers, read from the HWW efficiency jsons: 0 below the lowest pT edge or outside the eta range of the json, the last pT bin above the highest pT edge (limits read from the json binning). A leg with efficiency 0 for a lepton (no value in the json, or 0 in it) is never passed by it and does not affect its other legs. The other legs of one flavour are nested in pT threshold: a lepton that passes a higher-threshold leg also passes the lower ones, and eff(higher) is lowered to eff(lower) where the files have it larger. Each lepton is then in one state, the highest leg it passes, with P = eff(this leg) - eff(next leg with eff > 0). eff(OR) = sum over the combinations of the states of both leptons for which at least one trigger fires (single lepton trigger: one lepton passes its leg; double lepton trigger: two different leptons pass its two legs). SF = eff_data / eff_MC (0 if eff_MC = 0). Events with fewer leptons than the smallest trigger needs get SF = 1.

## Case A: only single lepton triggers

Working points: HWW (muon: id tight_HWW, iso tight_HWW, promptMVA tight_HWW; electron: id Medium, promptMVA ttHMVA_Run3). Flags: SingleMu, SingleEle. Selection: >= 1 lepton, 2213 events. Code path: **?**

Trigger statuses reported by the code:

- [SingleMu] IsoMu24: applied
- [SingleEle] Ele30_WPTight_Gsf: applied

Code log:

    OR SF: 2213 / 2213 events with >= 1 lepton(s), 222 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.8721 | 0.8906 | 1.0380 | 5 | 3 |
| mu mu | 619 | 619 | 0.9116 | 0.9245 | 0.9647 | 20 | 4 |
| e e | 509 | 509 | 0.8423 | 0.8624 | 0.9761 | 19 | 0 |
| 1 mu | 365 | 365 | 0.6150 | 0.6483 | 0.7846 | 76 | 5 |
| 1 e | 405 | 405 | 0.4910 | 0.5165 | 0.7504 | 102 | 9 |

### Example events

#### Event 0 (e e; first event): e pT 51.38 eta -1.161, e pT 18.20 eta -1.898

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele30 | [-1.44, -0.8) | [47.5, 55) | 0.8590 | 0.8850 | 0.8590 | 0.8850 | yes |  |
| 2 (e) | Ele30 | [-2.1, -1.57) | [15, 25) | 0.0030 | 0.0040 | 0.0030 | 0.0040 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.8594 | 0.8855 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1410, P(all legs (>= Ele30)) = 0.8590
    lepton 2: P(no leg) = 0.9970, P(all legs (>= Ele30)) = 0.0030
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1410 x 0.0030 = 0.0004   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8590 x 0.9970 = 0.8564   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8590 x 0.0030 = 0.0026   [Ele30]
      total = 0.8594

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1150, P(all legs (>= Ele30)) = 0.8850
    lepton 2: P(no leg) = 0.9960, P(all legs (>= Ele30)) = 0.0040
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1150 x 0.0040 = 0.0005   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8850 x 0.9960 = 0.8815   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8850 x 0.0040 = 0.0035   [Ele30]
      total = 0.8855

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.8594 | 0.8594 | 0.8594 | 0.8594 | 0.8591 +- 0.0006 |
| eff MC | 0.8855 | 0.8855 | 0.8855 | 0.8855 | 0.8856 +- 0.0005 |
| SF | 0.9706 | 0.9706 | 0.9706 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))

#### Event 5 (mu mu; a lepton above the json pT range): mu pT 197.02 eta 1.501, mu pT 188.19 eta 1.077

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | IsoMu24 | [1.2, 1.6) | [80, 150) | 0.9490 | 0.9570 | 0.9490 | 0.9570 | yes | pT above json range (150): last bin |
| 2 (mu) | IsoMu24 | [0.8, 1.2) | [80, 150) | 0.9430 | 0.9540 | 0.9430 | 0.9540 | yes | pT above json range (150): last bin |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.9971 | 0.9980 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.0000 | 0.0000 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0510, P(all legs (>= IsoMu24)) = 0.9490
    lepton 2: P(no leg) = 0.0570, P(all legs (>= IsoMu24)) = 0.9430
      fires (l1 no leg, l2 all legs (>= IsoMu24)): 0.0510 x 0.9430 = 0.0481   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9490 x 0.0570 = 0.0541   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= IsoMu24)): 0.9490 x 0.9430 = 0.8949   [IsoMu24]
      total = 0.9971

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0430, P(all legs (>= IsoMu24)) = 0.9570
    lepton 2: P(no leg) = 0.0460, P(all legs (>= IsoMu24)) = 0.9540
      fires (l1 no leg, l2 all legs (>= IsoMu24)): 0.0430 x 0.9540 = 0.0410   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9570 x 0.0460 = 0.0440   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= IsoMu24)): 0.9570 x 0.9540 = 0.9130   [IsoMu24]
      total = 0.9980

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9971 | 0.9971 | 0.9971 | 0.9971 | 0.9969 +- 0.0001 |
| eff MC | 0.9980 | 0.9980 | 0.9980 | 0.9980 | 0.9979 +- 0.0001 |
| SF | 0.9991 | 0.9991 | 0.9991 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))

#### Event 3 (e e; a lepton near the highest leg threshold): e pT 54.72 eta 1.214, e pT 34.93 eta -0.173

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele30 | [0.8, 1.44) | [47.5, 55) | 0.8630 | 0.8900 | 0.8630 | 0.8900 | yes |  |
| 2 (e) | Ele30 | [-0.4, 0) | [34.5, 36) | 0.8030 | 0.8360 | 0.8030 | 0.8360 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9730 | 0.9820 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1370, P(all legs (>= Ele30)) = 0.8630
    lepton 2: P(no leg) = 0.1970, P(all legs (>= Ele30)) = 0.8030
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1370 x 0.8030 = 0.1100   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8630 x 0.1970 = 0.1700   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8630 x 0.8030 = 0.6930   [Ele30]
      total = 0.9730

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1100, P(all legs (>= Ele30)) = 0.8900
    lepton 2: P(no leg) = 0.1640, P(all legs (>= Ele30)) = 0.8360
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1100 x 0.8360 = 0.0920   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8900 x 0.1640 = 0.1460   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8900 x 0.8360 = 0.7440   [Ele30]
      total = 0.9820

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9730 | 0.9730 | 0.9730 | 0.9730 | 0.9729 +- 0.0003 |
| eff MC | 0.9820 | 0.9820 | 0.9820 | 0.9820 | 0.9819 +- 0.0002 |
| SF | 0.9909 | 0.9909 | 0.9909 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))

## Case B: only MuEle_HWW

Working points: HWW (muon: id tight_HWW, iso tight_HWW, promptMVA tight_HWW; electron: id Medium, promptMVA ttHMVA_Run3). Flags: MuEle_HWW. Selection: one_muon and one_electron, 159 events. Code path: **?**

Trigger statuses reported by the code:

- [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL: applied
- [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: applied

Code log:

    WARNING: only multi lepton triggers are used for the trigger SF. At least one single lepton trigger is probably expected.
    OR SF: 159 / 159 events with >= 2 lepton(s), 3 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 159 | 159 | 0.7741 | 0.8177 | 0.9212 | 3 | 0 |

### Example events

#### Event 0 (e mu; first event): e pT 81.96 eta -2.080, mu pT 11.27 eta -0.412

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [-2.1, -1.57) | [60, 100) | 0.9740 | 0.9830 | 0.9740 | 0.9830 | yes |  |
| 1 (e) | Ele23 | [-2.1, -1.57) | [60, 100) | 0.9740 | 0.9830 | 0.9740 | 0.9830 | yes |  |
| 2 (mu) | Mu12 | [-0.8, -0.3) | [11, 13.5) | 0.6920 | 0.6810 | 0.6920 | 0.6810 | yes |  |
| 2 (mu) | Mu23 | [-0.8, -0.3) | [11, 13.5) | 0.0000 | 0.0000 | 0.0000 | 0.0000 | yes | eff 0: never passed, other legs not affected |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.6740 | 0.6694 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0260, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9740
    lepton 2: P(no leg) = 0.3080, P(all legs (>= Mu12)) = 0.6920
      fires (l1 all legs (>= Ele23), l2 all legs (>= Mu12)): 0.9740 x 0.6920 = 0.6740   [Mu12 + Ele23]
      total = 0.6740

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0170, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9830
    lepton 2: P(no leg) = 0.3190, P(all legs (>= Mu12)) = 0.6810
      fires (l1 all legs (>= Ele23), l2 all legs (>= Mu12)): 0.9830 x 0.6810 = 0.6694   [Mu12 + Ele23]
      total = 0.6694

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.6740 | 0.6740 | 0.6740 | - | 0.6740 +- 0.0007 |
| eff MC | 0.6694 | 0.6694 | 0.6694 | - | 0.6695 +- 0.0007 |
| SF | 1.0068 | 1.0068 | 1.0068 | | |

#### Event 48 (e mu; a lepton above the json pT range): mu pT 381.39 eta 1.974, e pT 302.68 eta 1.626

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | Mu12 | [1.6, 2.1) | [80, 150) | 0.9160 | 0.9770 | 0.9160 | 0.9770 | yes | pT above json range (150): last bin |
| 1 (mu) | Mu23 | [1.6, 2.1) | [80, 150) | 0.9160 | 0.9770 | 0.9160 | 0.9770 | yes | pT above json range (150): last bin |
| 2 (e) | Ele12 | [1.57, 2.1) | [100, 200) | 0.9880 | 0.9930 | 0.9880 | 0.9930 | yes | pT above json range (200): last bin |
| 2 (e) | Ele23 | [1.57, 2.1) | [100, 200) | 0.9880 | 0.9930 | 0.9880 | 0.9930 | yes | pT above json range (200): last bin |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.9050 | 0.9702 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.9050 | 0.9702 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0840, P(>= Mu12) = 0.0000, P(all legs (>= Mu23)) = 0.9160
    lepton 2: P(no leg) = 0.0120, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9880
      fires (l1 all legs (>= Mu23), l2 all legs (>= Ele23)): 0.9160 x 0.9880 = 0.9050   [Mu23 + Ele12; Mu12 + Ele23]
      total = 0.9050

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0230, P(>= Mu12) = 0.0000, P(all legs (>= Mu23)) = 0.9770
    lepton 2: P(no leg) = 0.0070, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9930
      fires (l1 all legs (>= Mu23), l2 all legs (>= Ele23)): 0.9770 x 0.9930 = 0.9702   [Mu23 + Ele12; Mu12 + Ele23]
      total = 0.9702

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9050 | 0.9050 | 0.9050 | 0.9050 | 0.9051 +- 0.0005 |
| eff MC | 0.9702 | 0.9702 | 0.9702 | 0.9702 | 0.9703 +- 0.0003 |
| SF | 0.9328 | 0.9328 | 0.9328 | | |

Closed form: eff(mu>=23) eff(e>=12) + [eff(mu>=12) - eff(mu>=23)] eff(e>=23)

#### Event 1 (e mu; a lepton near the highest leg threshold): e pT 29.80 eta -0.916, mu pT 21.42 eta -0.212

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [-1.44, -0.8) | [25, 30) | 0.9090 | 0.9240 | 0.9090 | 0.9240 | yes |  |
| 1 (e) | Ele23 | [-1.44, -0.8) | [26, 30) | 0.9000 | 0.9160 | 0.9000 | 0.9160 | yes |  |
| 2 (mu) | Mu12 | [-0.3, -0.2) | [17.5, 22.5) | 0.9060 | 0.9490 | 0.9060 | 0.9490 | yes |  |
| 2 (mu) | Mu23 | [-0.3, -0.2) | [17.5, 22.5) | 0.0000 | 0.0000 | 0.0000 | 0.0000 | yes | eff 0: never passed, other legs not affected |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.8154 | 0.8693 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0910, P(>= Ele12) = 0.0090, P(all legs (>= Ele23)) = 0.9000
    lepton 2: P(no leg) = 0.0940, P(all legs (>= Mu12)) = 0.9060
      fires (l1 all legs (>= Ele23), l2 all legs (>= Mu12)): 0.9000 x 0.9060 = 0.8154   [Mu12 + Ele23]
      total = 0.8154

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0760, P(>= Ele12) = 0.0080, P(all legs (>= Ele23)) = 0.9160
    lepton 2: P(no leg) = 0.0510, P(all legs (>= Mu12)) = 0.9490
      fires (l1 all legs (>= Ele23), l2 all legs (>= Mu12)): 0.9160 x 0.9490 = 0.8693   [Mu12 + Ele23]
      total = 0.8693

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.8154 | 0.8154 | 0.8154 | - | 0.8152 +- 0.0006 |
| eff MC | 0.8693 | 0.8693 | 0.8693 | - | 0.8689 +- 0.0005 |
| SF | 0.9380 | 0.9380 | 0.9380 | | |

## Case C: only DiMu

Working points: HWW (muon: id tight_HWW, iso tight_HWW, promptMVA tight_HWW; electron: id Medium, promptMVA ttHMVA_Run3). Flags: DiMu. Selection: two_muons, no electron, 375 events. Code path: **?**

Trigger statuses reported by the code:

- [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8: applied

Code log:

    WARNING: only multi lepton triggers are used for the trigger SF. At least one single lepton trigger is probably expected.
    OR SF: 375 / 375 events with >= 2 lepton(s), 11 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| mu mu | 375 | 375 | 0.8724 | 0.9215 | 0.9284 | 11 | 0 |

### Example events

#### Event 0 (mu mu; first event): mu pT 197.02 eta 1.501, mu pT 188.19 eta 1.077

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | Mu8 | [1.2, 1.6) | [100, 200) | 0.9630 | 0.9880 | 0.9630 | 0.9880 | yes |  |
| 1 (mu) | Mu17 | [1.2, 1.6) | [100, 200) | 0.9630 | 0.9880 | 0.9630 | 0.9880 | yes |  |
| 2 (mu) | Mu8 | [0.8, 1.2) | [100, 200) | 0.9840 | 0.9730 | 0.9840 | 0.9730 | yes |  |
| 2 (mu) | Mu17 | [0.8, 1.2) | [100, 200) | 0.9840 | 0.9730 | 0.9840 | 0.9730 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.9476 | 0.9613 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0370, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9630
    lepton 2: P(no leg) = 0.0160, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9840
      fires (l1 all legs (>= Mu17), l2 all legs (>= Mu17)): 0.9630 x 0.9840 = 0.9476   [Mu17 + Mu8]
      total = 0.9476

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0120, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9880
    lepton 2: P(no leg) = 0.0270, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9730
      fires (l1 all legs (>= Mu17), l2 all legs (>= Mu17)): 0.9880 x 0.9730 = 0.9613   [Mu17 + Mu8]
      total = 0.9613

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9476 | 0.9476 | 0.9476 | 0.9476 | 0.9479 +- 0.0004 |
| eff MC | 0.9613 | 0.9613 | 0.9613 | 0.9613 | 0.9612 +- 0.0003 |
| SF | 0.9857 | 0.9857 | 0.9857 | | |

Closed form: b1 a2 + a1 b2 - b1 b2  (a = eff(Mu8), b = eff(Mu17))

#### Event 45 (mu mu; a lepton above the json pT range): mu pT 200.38 eta -1.442, mu pT 100.21 eta -1.861

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | Mu8 | [-1.6, -1.2) | [100, 200) | 0.9810 | 0.9860 | 0.9810 | 0.9860 | yes | pT above json range (200): last bin |
| 1 (mu) | Mu17 | [-1.6, -1.2) | [100, 200) | 0.9810 | 0.9860 | 0.9810 | 0.9860 | yes | pT above json range (200): last bin |
| 2 (mu) | Mu8 | [-2.1, -1.6) | [100, 200) | 0.9210 | 0.9680 | 0.9210 | 0.9680 | yes |  |
| 2 (mu) | Mu17 | [-2.1, -1.6) | [100, 200) | 0.9210 | 0.9680 | 0.9210 | 0.9680 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.9035 | 0.9544 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0190, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9810
    lepton 2: P(no leg) = 0.0790, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9210
      fires (l1 all legs (>= Mu17), l2 all legs (>= Mu17)): 0.9810 x 0.9210 = 0.9035   [Mu17 + Mu8]
      total = 0.9035

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0140, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9860
    lepton 2: P(no leg) = 0.0320, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9680
      fires (l1 all legs (>= Mu17), l2 all legs (>= Mu17)): 0.9860 x 0.9680 = 0.9544   [Mu17 + Mu8]
      total = 0.9544

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9035 | 0.9035 | 0.9035 | 0.9035 | 0.9038 +- 0.0005 |
| eff MC | 0.9544 | 0.9544 | 0.9544 | 0.9544 | 0.9545 +- 0.0003 |
| SF | 0.9466 | 0.9466 | 0.9466 | | |

Closed form: b1 a2 + a1 b2 - b1 b2  (a = eff(Mu8), b = eff(Mu17))

#### Event 1 (mu mu; a lepton near the highest leg threshold): mu pT 77.96 eta 0.062, mu pT 18.32 eta -0.699

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | Mu8 | [-0.2, 0.2) | [60, 100) | 0.9540 | 0.9840 | 0.9540 | 0.9840 | yes |  |
| 1 (mu) | Mu17 | [-0.2, 0.2) | [60, 100) | 0.9540 | 0.9840 | 0.9540 | 0.9840 | yes |  |
| 2 (mu) | Mu8 | [-0.8, -0.3) | [15, 20) | 0.9740 | 0.9900 | 0.9740 | 0.9900 | yes |  |
| 2 (mu) | Mu17 | [-0.8, -0.3) | [18, 19) | 0.9690 | 0.9900 | 0.9690 | 0.9900 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.9292 | 0.9742 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0460, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9540
    lepton 2: P(no leg) = 0.0260, P(>= Mu8) = 0.0050, P(all legs (>= Mu17)) = 0.9690
      fires (l1 all legs (>= Mu17), l2 >= Mu8): 0.9540 x 0.0050 = 0.0048   [Mu17 + Mu8]
      fires (l1 all legs (>= Mu17), l2 all legs (>= Mu17)): 0.9540 x 0.9690 = 0.9244   [Mu17 + Mu8]
      total = 0.9292

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0160, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9840
    lepton 2: P(no leg) = 0.0100, P(>= Mu8) = 0.0000, P(all legs (>= Mu17)) = 0.9900
      fires (l1 all legs (>= Mu17), l2 all legs (>= Mu17)): 0.9840 x 0.9900 = 0.9742   [Mu17 + Mu8]
      total = 0.9742

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9292 | 0.9292 | 0.9292 | 0.9292 | 0.9295 +- 0.0004 |
| eff MC | 0.9742 | 0.9742 | 0.9742 | 0.9742 | 0.9742 +- 0.0003 |
| SF | 0.9538 | 0.9538 | 0.9538 | | |

Closed form: b1 a2 + a1 b2 - b1 b2  (a = eff(Mu8), b = eff(Mu17))

## Case D: only DiEle

Working points: HWW (muon: id tight_HWW, iso tight_HWW, promptMVA tight_HWW; electron: id Medium, promptMVA ttHMVA_Run3). Flags: DiEle (on_missing_file: skip). Selection: two_electrons, no muon, 308 events. Code path: **?**

Trigger statuses reported by the code:

- [DiEle] Ele23_Ele12_CaloIdL_TrackIdL_IsoVL: applied
- [DiEle] DoubleEle25_CaloIdL_MW: skipped (efficiency not found)

Code log:

    WARNING: [DiEle] DoubleEle25_CaloIdL_MW: efficiency not found: /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/Data_eff/Ele25_Ele25_leg1_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/Data_eff/Ele25_Ele25_leg2_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/MC_eff/Ele25_Ele25_leg1_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/MC_eff/Ele25_Ele25_leg2_pt_eta_efficiency.json: file not found -> no trigger SF for this trigger (on_missing_file: skip).
    WARNING: only multi lepton triggers are used for the trigger SF. At least one single lepton trigger is probably expected.
    OR SF: 0 events with >= 2 lepton(s) can only fire triggers without trigger SF: SF = 1 for those.
    OR SF: 308 / 308 events with >= 2 lepton(s), 0 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e e | 308 | 308 | 0.7734 | 0.8010 | 0.9704 | 0 | 0 |

### Example events

#### Event 0 (e e; first event): e pT 51.38 eta -1.161, e pT 18.20 eta -1.898

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [-1.44, -0.8) | [50, 60) | 0.9530 | 0.9630 | 0.9530 | 0.9630 | yes |  |
| 1 (e) | Ele23 | [-1.44, -0.8) | [50, 60) | 0.9530 | 0.9630 | 0.9530 | 0.9630 | yes |  |
| 2 (e) | Ele12 | [-2.1, -1.57) | [15, 20) | 0.7700 | 0.8670 | 0.7700 | 0.8670 | yes |  |
| 2 (e) | Ele23 | [-2.1, -1.57) | [0, 20) | 0.0060 | 0.0080 | 0.0060 | 0.0080 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiEle] Ele23_Ele12_CaloIdL_TrackIdL_IsoVL (Ele23 + Ele12) | 0.7338 | 0.8349 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0470, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9530
    lepton 2: P(no leg) = 0.2300, P(>= Ele12) = 0.7640, P(all legs (>= Ele23)) = 0.0060
      fires (l1 all legs (>= Ele23), l2 >= Ele12): 0.9530 x 0.7640 = 0.7281   [Ele23 + Ele12]
      fires (l1 all legs (>= Ele23), l2 all legs (>= Ele23)): 0.9530 x 0.0060 = 0.0057   [Ele23 + Ele12]
      total = 0.7338

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0370, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9630
    lepton 2: P(no leg) = 0.1330, P(>= Ele12) = 0.8590, P(all legs (>= Ele23)) = 0.0080
      fires (l1 all legs (>= Ele23), l2 >= Ele12): 0.9630 x 0.8590 = 0.8272   [Ele23 + Ele12]
      fires (l1 all legs (>= Ele23), l2 all legs (>= Ele23)): 0.9630 x 0.0080 = 0.0077   [Ele23 + Ele12]
      total = 0.8349

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.7338 | 0.7338 | 0.7338 | 0.7338 | 0.7342 +- 0.0007 |
| eff MC | 0.8349 | 0.8349 | 0.8349 | 0.8349 | 0.8349 +- 0.0006 |
| SF | 0.8789 | 0.8789 | 0.8789 | | |

Closed form: b1 a2 + a1 b2 - b1 b2  (a = eff(Ele12), b = eff(Ele23))

#### Event 17 (e e; a lepton above the json pT range): e pT 308.10 eta 0.667, e pT 50.79 eta 0.652

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [0.4, 0.8) | [100, 200) | 0.9780 | 0.9910 | 0.9780 | 0.9910 | yes | pT above json range (200): last bin |
| 1 (e) | Ele23 | [0.4, 0.8) | [100, 200) | 0.9780 | 0.9910 | 0.9780 | 0.9910 | yes | pT above json range (200): last bin |
| 2 (e) | Ele12 | [0.4, 0.8) | [50, 60) | 0.9630 | 0.9720 | 0.9630 | 0.9720 | yes |  |
| 2 (e) | Ele23 | [0.4, 0.8) | [50, 60) | 0.9630 | 0.9720 | 0.9630 | 0.9720 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiEle] Ele23_Ele12_CaloIdL_TrackIdL_IsoVL (Ele23 + Ele12) | 0.9418 | 0.9633 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0220, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9780
    lepton 2: P(no leg) = 0.0370, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9630
      fires (l1 all legs (>= Ele23), l2 all legs (>= Ele23)): 0.9780 x 0.9630 = 0.9418   [Ele23 + Ele12]
      total = 0.9418

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0090, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9910
    lepton 2: P(no leg) = 0.0280, P(>= Ele12) = 0.0000, P(all legs (>= Ele23)) = 0.9720
      fires (l1 all legs (>= Ele23), l2 all legs (>= Ele23)): 0.9910 x 0.9720 = 0.9633   [Ele23 + Ele12]
      total = 0.9633

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9418 | 0.9418 | 0.9418 | 0.9418 | 0.9420 +- 0.0004 |
| eff MC | 0.9633 | 0.9633 | 0.9633 | 0.9633 | 0.9635 +- 0.0003 |
| SF | 0.9777 | 0.9777 | 0.9777 | | |

Closed form: b1 a2 + a1 b2 - b1 b2  (a = eff(Ele12), b = eff(Ele23))

#### Event 1 (e e; a lepton near the highest leg threshold): e pT 20.53 eta -0.738, e pT 11.29 eta 1.750

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [-0.8, -0.4) | [20, 25) | 0.9090 | 0.9210 | 0.9090 | 0.9210 | yes |  |
| 1 (e) | Ele23 | [-0.8, -0.4) | [20, 23) | 0.1150 | 0.0880 | 0.1150 | 0.0880 | yes |  |
| 2 (e) | Ele12 | [1.57, 2.1) | [10, 12) | 0.0160 | 0.0820 | 0.0160 | 0.0820 | yes |  |
| 2 (e) | Ele23 | [1.57, 2.1) | [0, 20) | 0.0060 | 0.0050 | 0.0060 | 0.0050 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [DiEle] Ele23_Ele12_CaloIdL_TrackIdL_IsoVL (Ele23 + Ele12) | 0.0066 | 0.0114 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0910, P(>= Ele12) = 0.7940, P(all legs (>= Ele23)) = 0.1150
    lepton 2: P(no leg) = 0.9840, P(>= Ele12) = 0.0100, P(all legs (>= Ele23)) = 0.0060
      fires (l1 >= Ele12, l2 all legs (>= Ele23)): 0.7940 x 0.0060 = 0.0048   [Ele23 + Ele12]
      fires (l1 all legs (>= Ele23), l2 >= Ele12): 0.1150 x 0.0100 = 0.0011   [Ele23 + Ele12]
      fires (l1 all legs (>= Ele23), l2 all legs (>= Ele23)): 0.1150 x 0.0060 = 0.0007   [Ele23 + Ele12]
      total = 0.0066

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0790, P(>= Ele12) = 0.8330, P(all legs (>= Ele23)) = 0.0880
    lepton 2: P(no leg) = 0.9180, P(>= Ele12) = 0.0770, P(all legs (>= Ele23)) = 0.0050
      fires (l1 >= Ele12, l2 all legs (>= Ele23)): 0.8330 x 0.0050 = 0.0042   [Ele23 + Ele12]
      fires (l1 all legs (>= Ele23), l2 >= Ele12): 0.0880 x 0.0770 = 0.0068   [Ele23 + Ele12]
      fires (l1 all legs (>= Ele23), l2 all legs (>= Ele23)): 0.0880 x 0.0050 = 0.0004   [Ele23 + Ele12]
      total = 0.0114

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.0066 | 0.0066 | 0.0066 | 0.0066 | 0.0064 +- 0.0001 |
| eff MC | 0.0114 | 0.0114 | 0.0114 | 0.0114 | 0.0111 +- 0.0002 |
| SF | 0.5803 | 0.5803 | 0.5803 | | |

Closed form: b1 a2 + a1 b2 - b1 b2  (a = eff(Ele12), b = eff(Ele23))

## Case E: single + double lepton triggers

Working points: HWW (muon: id tight_HWW, iso tight_HWW, promptMVA tight_HWW; electron: id Medium, promptMVA ttHMVA_Run3). Flags: SingleMu, SingleEle, MuEle_HWW, DiMu. Selection: >= 1 lepton, 2213 events. Code path: **?**

Trigger statuses reported by the code:

- [SingleMu] IsoMu24: applied
- [SingleEle] Ele30_WPTight_Gsf: applied
- [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL: applied
- [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: applied
- [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8: applied

Code log:

    OR SF: 2213 / 2213 events with >= 1 lepton(s), 209 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.9308 | 0.9452 | 0.9965 | 1 | 0 |
| mu mu | 619 | 619 | 0.9554 | 0.9673 | 0.9777 | 11 | 1 |
| e e | 509 | 509 | 0.8423 | 0.8624 | 0.9761 | 19 | 0 |
| 1 mu | 365 | 365 | 0.6146 | 0.6473 | 0.7852 | 76 | 7 |
| 1 e | 405 | 405 | 0.4910 | 0.5165 | 0.7504 | 102 | 9 |

### Example events

#### Event 0 (e e; first event): e pT 51.38 eta -1.161, e pT 18.20 eta -1.898

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [-1.44, -0.8) | [50, 60) | 0.9530 | 0.9630 | 0.9530 | 0.9630 | yes |  |
| 1 (e) | Ele23 | [-1.44, -0.8) | [50, 60) | 0.9530 | 0.9630 | 0.9530 | 0.9630 | yes |  |
| 1 (e) | Ele30 | [-1.44, -0.8) | [47.5, 55) | 0.8590 | 0.8850 | 0.8590 | 0.8850 | yes |  |
| 2 (e) | Ele12 | [-2.1, -1.57) | [15, 20) | 0.7700 | 0.8670 | 0.7700 | 0.8670 | yes |  |
| 2 (e) | Ele23 | [-2.1, -1.57) | [0, 20) | 0.0060 | 0.0080 | 0.0060 | 0.0080 | yes |  |
| 2 (e) | Ele30 | [-2.1, -1.57) | [15, 25) | 0.0030 | 0.0040 | 0.0030 | 0.0040 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.8594 | 0.8855 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0470, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.0940, P(all legs (>= Ele30)) = 0.8590
    lepton 2: P(no leg) = 0.2300, P(>= Ele12) = 0.7640, P(>= Ele23) = 0.0030, P(all legs (>= Ele30)) = 0.0030
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0470 x 0.0030 = 0.0001   [Ele30]
      fires (l1 >= Ele23, l2 all legs (>= Ele30)): 0.0940 x 0.0030 = 0.0003   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8590 x 0.2300 = 0.1976   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele12): 0.8590 x 0.7640 = 0.6563   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele23): 0.8590 x 0.0030 = 0.0026   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8590 x 0.0030 = 0.0026   [Ele30]
      total = 0.8594

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0370, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.0780, P(all legs (>= Ele30)) = 0.8850
    lepton 2: P(no leg) = 0.1330, P(>= Ele12) = 0.8590, P(>= Ele23) = 0.0040, P(all legs (>= Ele30)) = 0.0040
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0370 x 0.0040 = 0.0001   [Ele30]
      fires (l1 >= Ele23, l2 all legs (>= Ele30)): 0.0780 x 0.0040 = 0.0003   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8850 x 0.1330 = 0.1177   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele12): 0.8850 x 0.8590 = 0.7602   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele23): 0.8850 x 0.0040 = 0.0035   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8850 x 0.0040 = 0.0035   [Ele30]
      total = 0.8855

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.8594 | 0.8594 | 0.8594 | - | 0.8591 +- 0.0006 |
| eff MC | 0.8855 | 0.8855 | 0.8855 | - | 0.8856 +- 0.0005 |
| SF | 0.9706 | 0.9706 | 0.9706 | | |

#### Event 5 (mu mu; a lepton above the json pT range): mu pT 197.02 eta 1.501, mu pT 188.19 eta 1.077

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | Mu8 | [1.2, 1.6) | [100, 200) | 0.9630 | 0.9880 | 0.9630 | 0.9880 | yes |  |
| 1 (mu) | Mu12 | [1.2, 1.6) | [80, 150) | 0.9630 | 0.9910 | 0.9630 | 0.9880 | yes | pT above json range (150): last bin; mc: lowered to the lower-threshold leg (nesting) |
| 1 (mu) | Mu17 | [1.2, 1.6) | [100, 200) | 0.9630 | 0.9880 | 0.9630 | 0.9880 | yes |  |
| 1 (mu) | Mu23 | [1.2, 1.6) | [80, 150) | 0.9630 | 0.9910 | 0.9630 | 0.9880 | yes | pT above json range (150): last bin; mc: lowered to the lower-threshold leg (nesting) |
| 1 (mu) | IsoMu24 | [1.2, 1.6) | [80, 150) | 0.9490 | 0.9570 | 0.9490 | 0.9570 | yes | pT above json range (150): last bin |
| 2 (mu) | Mu8 | [0.8, 1.2) | [100, 200) | 0.9840 | 0.9730 | 0.9840 | 0.9730 | yes |  |
| 2 (mu) | Mu12 | [0.8, 1.2) | [80, 150) | 0.9660 | 0.9700 | 0.9660 | 0.9700 | yes | pT above json range (150): last bin |
| 2 (mu) | Mu17 | [0.8, 1.2) | [100, 200) | 0.9840 | 0.9730 | 0.9660 | 0.9700 | yes | data: lowered to the lower-threshold leg (nesting); mc: lowered to the lower-threshold leg (nesting) |
| 2 (mu) | Mu23 | [0.8, 1.2) | [80, 150) | 0.9660 | 0.9700 | 0.9660 | 0.9700 | yes | pT above json range (150): last bin |
| 2 (mu) | IsoMu24 | [0.8, 1.2) | [80, 150) | 0.9430 | 0.9540 | 0.9430 | 0.9540 | yes | pT above json range (150): last bin |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.9971 | 0.9980 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.9476 | 0.9613 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0370, P(>= Mu8) = 0.0000, P(>= Mu12) = 0.0000, P(>= Mu17) = 0.0000, P(>= Mu23) = 0.0140, P(all legs (>= IsoMu24)) = 0.9490
    lepton 2: P(no leg) = 0.0160, P(>= Mu8) = 0.0180, P(>= Mu12) = 0.0000, P(>= Mu17) = 0.0000, P(>= Mu23) = 0.0230, P(all legs (>= IsoMu24)) = 0.9430
      fires (l1 no leg, l2 all legs (>= IsoMu24)): 0.0370 x 0.9430 = 0.0349   [IsoMu24]
      fires (l1 >= Mu23, l2 >= Mu8): 0.0140 x 0.0180 = 0.0003   [Mu17 + Mu8]
      fires (l1 >= Mu23, l2 >= Mu23): 0.0140 x 0.0230 = 0.0003   [Mu17 + Mu8]
      fires (l1 >= Mu23, l2 all legs (>= IsoMu24)): 0.0140 x 0.9430 = 0.0132   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9490 x 0.0160 = 0.0152   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 >= Mu8): 0.9490 x 0.0180 = 0.0171   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 >= Mu23): 0.9490 x 0.0230 = 0.0218   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= IsoMu24)): 0.9490 x 0.9430 = 0.8949   [IsoMu24; Mu17 + Mu8]
      total = 0.9977

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0120, P(>= Mu8) = 0.0000, P(>= Mu12) = 0.0000, P(>= Mu17) = 0.0000, P(>= Mu23) = 0.0310, P(all legs (>= IsoMu24)) = 0.9570
    lepton 2: P(no leg) = 0.0270, P(>= Mu8) = 0.0030, P(>= Mu12) = 0.0000, P(>= Mu17) = 0.0000, P(>= Mu23) = 0.0160, P(all legs (>= IsoMu24)) = 0.9540
      fires (l1 no leg, l2 all legs (>= IsoMu24)): 0.0120 x 0.9540 = 0.0114   [IsoMu24]
      fires (l1 >= Mu23, l2 >= Mu8): 0.0310 x 0.0030 = 0.0001   [Mu17 + Mu8]
      fires (l1 >= Mu23, l2 >= Mu23): 0.0310 x 0.0160 = 0.0005   [Mu17 + Mu8]
      fires (l1 >= Mu23, l2 all legs (>= IsoMu24)): 0.0310 x 0.9540 = 0.0296   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9570 x 0.0270 = 0.0258   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 >= Mu8): 0.9570 x 0.0030 = 0.0029   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 >= Mu23): 0.9570 x 0.0160 = 0.0153   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= IsoMu24)): 0.9570 x 0.9540 = 0.9130   [IsoMu24; Mu17 + Mu8]
      total = 0.9986

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9977 | 0.9977 | 0.9977 | - | 0.9975 +- 0.0001 |
| eff MC | 0.9986 | 0.9986 | 0.9986 | - | 0.9986 +- 0.0001 |
| SF | 0.9991 | 0.9991 | 0.9991 | | |

#### Event 3 (e e; a lepton near the highest leg threshold): e pT 54.72 eta 1.214, e pT 34.93 eta -0.173

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [0.8, 1.44) | [50, 60) | 0.9590 | 0.9680 | 0.9590 | 0.9680 | yes |  |
| 1 (e) | Ele23 | [0.8, 1.44) | [50, 60) | 0.9590 | 0.9680 | 0.9590 | 0.9680 | yes |  |
| 1 (e) | Ele30 | [0.8, 1.44) | [47.5, 55) | 0.8630 | 0.8900 | 0.8630 | 0.8900 | yes |  |
| 2 (e) | Ele12 | [-0.4, 0) | [30, 35) | 0.9230 | 0.9440 | 0.9230 | 0.9440 | yes |  |
| 2 (e) | Ele23 | [-0.4, 0) | [30, 35) | 0.9230 | 0.9430 | 0.9230 | 0.9430 | yes |  |
| 2 (e) | Ele30 | [-0.4, 0) | [34.5, 36) | 0.8030 | 0.8360 | 0.8030 | 0.8360 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9730 | 0.9820 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0410, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.0960, P(all legs (>= Ele30)) = 0.8630
    lepton 2: P(no leg) = 0.0770, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.1200, P(all legs (>= Ele30)) = 0.8030
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0410 x 0.8030 = 0.0329   [Ele30]
      fires (l1 >= Ele23, l2 all legs (>= Ele30)): 0.0960 x 0.8030 = 0.0771   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8630 x 0.0770 = 0.0665   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele23): 0.8630 x 0.1200 = 0.1036   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8630 x 0.8030 = 0.6930   [Ele30]
      total = 0.9730

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0320, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.0780, P(all legs (>= Ele30)) = 0.8900
    lepton 2: P(no leg) = 0.0560, P(>= Ele12) = 0.0010, P(>= Ele23) = 0.1070, P(all legs (>= Ele30)) = 0.8360
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0320 x 0.8360 = 0.0268   [Ele30]
      fires (l1 >= Ele23, l2 all legs (>= Ele30)): 0.0780 x 0.8360 = 0.0652   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8900 x 0.0560 = 0.0498   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele12): 0.8900 x 0.0010 = 0.0009   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele23): 0.8900 x 0.1070 = 0.0952   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8900 x 0.8360 = 0.7440   [Ele30]
      total = 0.9820

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9730 | 0.9730 | 0.9730 | - | 0.9729 +- 0.0003 |
| eff MC | 0.9820 | 0.9820 | 0.9820 | - | 0.9819 +- 0.0002 |
| SF | 0.9909 | 0.9909 | 0.9909 | | |

## Case F: non-HWW working points: only single lepton triggers

Working points: non-HWW (muon: id tight, iso tight; electron: id wp80iso). Flags: SingleMu, SingleEle. Selection: >= 1 lepton, 2213 events. Code path: **?**

Trigger statuses reported by the code:

- [SingleMu] IsoMu24: applied
- [SingleEle] Ele30_WPTight_Gsf: applied

Code log:

    OR SF: 2213 / 2213 events with >= 1 lepton(s), 344 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.8364 | 0.8529 | 0.9096 | 20 | 0 |
| mu mu | 619 | 619 | 0.8860 | 0.9004 | 0.9132 | 44 | 0 |
| e e | 509 | 509 | 0.8521 | 0.8690 | 0.9200 | 28 | 0 |
| 1 mu | 365 | 365 | 0.5651 | 0.5904 | 0.6228 | 127 | 0 |
| 1 e | 405 | 405 | 0.5008 | 0.5262 | 0.6233 | 125 | 0 |

### Example events

#### Event 0 (e e; first event): e pT 51.38 eta -1.161, e pT 18.20 eta -1.898

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele30 | [-1.444, -0.8) | [50, 75) | 0.8894 | 0.9054 | 0.8894 | 0.9054 | yes |  |
| 2 (e) | Ele30 | [0, 0.8) | [25, 30) | - | - | 0.0000 | 0.0000 | yes | pT below json range (25): 0; eff 0: never passed, other legs not affected |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.8894 | 0.9054 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1106, P(all legs (>= Ele30)) = 0.8894
    lepton 2: P(no leg) = 1.0000
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8894 x 1.0000 = 0.8894   [Ele30]
      total = 0.8894

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0946, P(all legs (>= Ele30)) = 0.9054
    lepton 2: P(no leg) = 1.0000
      fires (l1 all legs (>= Ele30), l2 no leg): 0.9054 x 1.0000 = 0.9054   [Ele30]
      total = 0.9054

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.8894 | 0.8894 | 0.8894 | 0.8894 | 0.8896 +- 0.0005 |
| eff MC | 0.9054 | 0.9054 | 0.9054 | 0.9054 | 0.9057 +- 0.0005 |
| SF | 0.9823 | 0.9823 | 0.9823 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))

#### Event 103 (e mu; a lepton above the json pT range): mu pT 230.00 eta 1.499, e pT 170.60 eta 0.315

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | IsoMu24 | [1.2, 2.1) | [120, 200) | 0.8976 | 0.9269 | 0.8976 | 0.9269 | yes | pT above json range (200): last bin |
| 2 (e) | Ele30 | [0, 0.8) | [100, 200) | 0.9484 | 0.9727 | 0.9484 | 0.9727 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.8976 | 0.9269 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9484 | 0.9727 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1024, P(all legs (>= IsoMu24)) = 0.8976
    lepton 2: P(no leg) = 0.0516, P(all legs (>= Ele30)) = 0.9484
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1024 x 0.9484 = 0.0971   [Ele30]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.8976 x 0.0516 = 0.0463   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= Ele30)): 0.8976 x 0.9484 = 0.8513   [IsoMu24; Ele30]
      total = 0.9947

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0731, P(all legs (>= IsoMu24)) = 0.9269
    lepton 2: P(no leg) = 0.0273, P(all legs (>= Ele30)) = 0.9727
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0731 x 0.9727 = 0.0711   [Ele30]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9269 x 0.0273 = 0.0253   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= Ele30)): 0.9269 x 0.9727 = 0.9015   [IsoMu24; Ele30]
      total = 0.9980

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9947 | 0.9947 | 0.9947 | 0.9947 | 0.9947 +- 0.0001 |
| eff MC | 0.9980 | 0.9980 | 0.9980 | 0.9980 | 0.9980 +- 0.0001 |
| SF | 0.9967 | 0.9967 | 0.9967 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))

#### Event 3 (e e; a lepton near the highest leg threshold): e pT 54.72 eta 1.214, e pT 34.93 eta -0.173

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele30 | [0.8, 1.444) | [50, 75) | 0.8873 | 0.9090 | 0.8873 | 0.9090 | yes |  |
| 2 (e) | Ele30 | [-0.8, 0) | [32, 35) | 0.7807 | 0.8391 | 0.7807 | 0.8391 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9753 | 0.9854 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1127, P(all legs (>= Ele30)) = 0.8873
    lepton 2: P(no leg) = 0.2193, P(all legs (>= Ele30)) = 0.7807
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1127 x 0.7807 = 0.0880   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8873 x 0.2193 = 0.1946   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8873 x 0.7807 = 0.6927   [Ele30]
      total = 0.9753

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0910, P(all legs (>= Ele30)) = 0.9090
    lepton 2: P(no leg) = 0.1609, P(all legs (>= Ele30)) = 0.8391
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0910 x 0.8391 = 0.0763   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.9090 x 0.1609 = 0.1463   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.9090 x 0.8391 = 0.7628   [Ele30]
      total = 0.9854

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9753 | 0.9753 | 0.9753 | 0.9753 | 0.9753 +- 0.0002 |
| eff MC | 0.9854 | 0.9854 | 0.9854 | 0.9854 | 0.9853 +- 0.0002 |
| SF | 0.9898 | 0.9898 | 0.9898 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))

## Case G: non-HWW working points: single + double lepton triggers

Working points: non-HWW (muon: id tight, iso tight; electron: id wp80iso). Flags: SingleMu, SingleEle, MuEle_HWW, DiMu (on_missing_file: skip). Selection: >= 1 lepton, 2213 events. Code path: **?**

Trigger statuses reported by the code:

- [SingleMu] IsoMu24: applied
- [SingleEle] Ele30_WPTight_Gsf: applied
- [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL: skipped (efficiency not found)
- [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: skipped (efficiency not found)
- [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8: skipped (efficiency not found)

Code log:

    WARNING: [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL: efficiency not found: /cvmfs/cms.cern.ch/rsync/cms-nanoAOD/jsonpog-integration/POG/EGM/2022_Summer22/electronHlt.json.gz: Electron-HLT-DataEff has no efficiency for HLT_SF_Ele12_MVAiso80ID; /cvmfs/cms.cern.ch/rsync/cms-nanoAOD/jsonpog-integration/POG/EGM/2022_Summer22/electronHlt.json.gz: Electron-HLT-McEff has no efficiency for HLT_SF_Ele12_MVAiso80ID; /home/cms-jovyan/higgscharm/analysis/data/muon_hlt/2022preEE_Muon_HLT_Eff.json: Muon-HLT-DataEff has no efficiency for NUM_Mu23_DEN_CutBasedIdTight_and_PFIsoTight; /home/cms-jovyan/higgscharm/analysis/data/muon_hlt/2022preEE_Muon_HLT_Eff.json: Muon-HLT-McEff has no efficiency for NUM_Mu23_DEN_CutBasedIdTight_and_PFIsoTight -> no trigger SF for this trigger (on_missing_file: skip).
    WARNING: [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: efficiency not found: /cvmfs/cms.cern.ch/rsync/cms-nanoAOD/jsonpog-integration/POG/EGM/2022_Summer22/electronHlt.json.gz: Electron-HLT-DataEff has no efficiency for HLT_SF_Ele23_MVAiso80ID; /cvmfs/cms.cern.ch/rsync/cms-nanoAOD/jsonpog-integration/POG/EGM/2022_Summer22/electronHlt.json.gz: Electron-HLT-McEff has no efficiency for HLT_SF_Ele23_MVAiso80ID; /home/cms-jovyan/higgscharm/analysis/data/muon_hlt/2022preEE_Muon_HLT_Eff.json: Muon-HLT-DataEff has no efficiency for NUM_Mu12_DEN_CutBasedIdTight_and_PFIsoTight; /home/cms-jovyan/higgscharm/analysis/data/muon_hlt/2022preEE_Muon_HLT_Eff.json: Muon-HLT-McEff has no efficiency for NUM_Mu12_DEN_CutBasedIdTight_and_PFIsoTight -> no trigger SF for this trigger (on_missing_file: skip).
    WARNING: [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8: efficiency not found: /home/cms-jovyan/higgscharm/analysis/data/muon_hlt/2022preEE_Muon_HLT_Eff.json: Muon-HLT-DataEff has no efficiency for NUM_Mu17_DEN_CutBasedIdTight_and_PFIsoTight; /home/cms-jovyan/higgscharm/analysis/data/muon_hlt/2022preEE_Muon_HLT_Eff.json: Muon-HLT-DataEff has no efficiency for NUM_Mu8_DEN_CutBasedIdTight_and_PFIsoTight; /home/cms-jovyan/higgscharm/analysis/data/muon_hlt/2022preEE_Muon_HLT_Eff.json: Muon-HLT-McEff has no efficiency for NUM_Mu17_DEN_CutBasedIdTight_and_PFIsoTight; /home/cms-jovyan/higgscharm/analysis/data/muon_hlt/2022preEE_Muon_HLT_Eff.json: Muon-HLT-McEff has no efficiency for NUM_Mu8_DEN_CutBasedIdTight_and_PFIsoTight -> no trigger SF for this trigger (on_missing_file: skip).
    OR SF: 64 events with >= 1 lepton(s) can only fire triggers without trigger SF: SF = 1 for those.
    OR SF: 2213 / 2213 events with >= 1 lepton(s), 280 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.8364 | 0.8529 | 0.9731 | 0 | 20 |
| mu mu | 619 | 619 | 0.8860 | 0.9004 | 0.9843 | 0 | 44 |
| e e | 509 | 509 | 0.8521 | 0.8690 | 0.9200 | 28 | 0 |
| 1 mu | 365 | 365 | 0.5651 | 0.5904 | 0.6228 | 127 | 0 |
| 1 e | 405 | 405 | 0.5008 | 0.5262 | 0.6233 | 125 | 0 |

### Example events

#### Event 0 (e e; first event): e pT 51.38 eta -1.161, e pT 18.20 eta -1.898

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele30 | [-1.444, -0.8) | [50, 75) | 0.8894 | 0.9054 | 0.8894 | 0.9054 | yes |  |
| 2 (e) | Ele30 | [0, 0.8) | [25, 30) | - | - | 0.0000 | 0.0000 | yes | pT below json range (25): 0; eff 0: never passed, other legs not affected |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.8894 | 0.9054 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1106, P(all legs (>= Ele30)) = 0.8894
    lepton 2: P(no leg) = 1.0000
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8894 x 1.0000 = 0.8894   [Ele30]
      total = 0.8894

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0946, P(all legs (>= Ele30)) = 0.9054
    lepton 2: P(no leg) = 1.0000
      fires (l1 all legs (>= Ele30), l2 no leg): 0.9054 x 1.0000 = 0.9054   [Ele30]
      total = 0.9054

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.8894 | 0.8894 | 0.8894 | - | 0.8896 +- 0.0005 |
| eff MC | 0.9054 | 0.9054 | 0.9054 | - | 0.9057 +- 0.0005 |
| SF | 0.9823 | 0.9823 | 0.9823 | | |

#### Event 103 (e mu; a lepton above the json pT range): mu pT 230.00 eta 1.499, e pT 170.60 eta 0.315

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | IsoMu24 | [1.2, 2.1) | [120, 200) | 0.8976 | 0.9269 | 0.8976 | 0.9269 | yes | pT above json range (200): last bin |
| 2 (e) | Ele30 | [0, 0.8) | [100, 200) | 0.9484 | 0.9727 | 0.9484 | 0.9727 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.8976 | 0.9269 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9484 | 0.9727 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1024, P(all legs (>= IsoMu24)) = 0.8976
    lepton 2: P(no leg) = 0.0516, P(all legs (>= Ele30)) = 0.9484
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1024 x 0.9484 = 0.0971   [Ele30]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.8976 x 0.0516 = 0.0463   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= Ele30)): 0.8976 x 0.9484 = 0.8513   [IsoMu24; Ele30]
      total = 0.9947

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0731, P(all legs (>= IsoMu24)) = 0.9269
    lepton 2: P(no leg) = 0.0273, P(all legs (>= Ele30)) = 0.9727
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0731 x 0.9727 = 0.0711   [Ele30]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9269 x 0.0273 = 0.0253   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= Ele30)): 0.9269 x 0.9727 = 0.9015   [IsoMu24; Ele30]
      total = 0.9980

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9947 | 0.9947 | 0.9947 | - | 0.9947 +- 0.0001 |
| eff MC | 0.9980 | 0.9980 | 0.9980 | - | 0.9980 +- 0.0001 |
| SF | 0.9967 | 0.9967 | 0.9967 | | |

#### Event 3 (e e; a lepton near the highest leg threshold): e pT 54.72 eta 1.214, e pT 34.93 eta -0.173

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele30 | [0.8, 1.444) | [50, 75) | 0.8873 | 0.9090 | 0.8873 | 0.9090 | yes |  |
| 2 (e) | Ele30 | [-0.8, 0) | [32, 35) | 0.7807 | 0.8391 | 0.7807 | 0.8391 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9753 | 0.9854 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1127, P(all legs (>= Ele30)) = 0.8873
    lepton 2: P(no leg) = 0.2193, P(all legs (>= Ele30)) = 0.7807
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1127 x 0.7807 = 0.0880   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8873 x 0.2193 = 0.1946   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8873 x 0.7807 = 0.6927   [Ele30]
      total = 0.9753

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0910, P(all legs (>= Ele30)) = 0.9090
    lepton 2: P(no leg) = 0.1609, P(all legs (>= Ele30)) = 0.8391
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0910 x 0.8391 = 0.0763   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.9090 x 0.1609 = 0.1463   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.9090 x 0.8391 = 0.7628   [Ele30]
      total = 0.9854

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9753 | 0.9753 | 0.9753 | - | 0.9753 +- 0.0002 |
| eff MC | 0.9854 | 0.9854 | 0.9854 | - | 0.9853 +- 0.0002 |
| SF | 0.9898 | 0.9898 | 0.9898 | | |

## Case H: all 2022 flags, incl. TriMu and the full MuEle list

Working points: HWW (muon: id tight_HWW, iso tight_HWW, promptMVA tight_HWW; electron: id Medium, promptMVA ttHMVA_Run3). Flags: SingleMu, SingleEle, MuEle, MuEle_HWW, DiMu, DiEle, TriMu (on_missing_file: skip). Selection: >= 1 lepton, 2213 events. Code path: **?**

Trigger statuses reported by the code:

- [SingleMu] IsoMu24: applied
- [SingleEle] Ele30_WPTight_Gsf: applied
- [MuEle] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL: applied
- [MuEle] Mu8_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: skipped (efficiency not found)
- [MuEle] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: applied
- [MuEle] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL_DZ: applied
- [MuEle] DiMu9_Ele9_CaloIdL_TrackIdL_DZ: skipped (efficiency not found)
- [MuEle] Mu8_DiEle12_CaloIdL_TrackIdL_DZ: skipped (efficiency not found)
- [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL: applied
- [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: applied
- [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8: applied
- [DiEle] Ele23_Ele12_CaloIdL_TrackIdL_IsoVL: applied
- [DiEle] DoubleEle25_CaloIdL_MW: skipped (efficiency not found)
- [TriMu] TripleMu_10_5_5_DZ: skipped (efficiency not found)
- [TriMu] TripleMu_12_10_5: skipped (efficiency not found)

Code log:

    WARNING: [MuEle] Mu8_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ: efficiency not found: /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu8_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu8_pt_eta_efficiency.json: file not found -> no trigger SF for this trigger (on_missing_file: skip).
    WARNING: [MuEle] DiMu9_Ele9_CaloIdL_TrackIdL_DZ: efficiency not found: /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/Data_eff/Ele9_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/MC_eff/Ele9_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu9_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu9_pt_eta_efficiency.json: file not found -> no trigger SF for this trigger (on_missing_file: skip).
    WARNING: [MuEle] Mu8_DiEle12_CaloIdL_TrackIdL_DZ: efficiency not found: /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu8_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu8_pt_eta_efficiency.json: file not found -> no trigger SF for this trigger (on_missing_file: skip).
    WARNING: [DiEle] DoubleEle25_CaloIdL_MW: efficiency not found: /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/Data_eff/Ele25_Ele25_leg1_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/Data_eff/Ele25_Ele25_leg2_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/MC_eff/Ele25_Ele25_leg1_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/electron_HWW_hlt/2022preEE/MC_eff/Ele25_Ele25_leg2_pt_eta_efficiency.json: file not found -> no trigger SF for this trigger (on_missing_file: skip).
    WARNING: [TriMu] TripleMu_10_5_5_DZ: efficiency not found: /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu10_Mu5_leg1_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu10_Mu5_leg2_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu10_Mu5_leg3_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu10_Mu5_leg1_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu10_Mu5_leg2_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu10_Mu5_leg3_pt_eta_efficiency.json: file not found -> no trigger SF for this trigger (on_missing_file: skip).
    WARNING: [TriMu] TripleMu_12_10_5: efficiency not found: /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu12_Mu10_leg1_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu12_Mu10_leg2_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/Data_eff/Mu12_Mu10_leg3_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu12_Mu10_leg1_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu12_Mu10_leg2_pt_eta_efficiency.json: file not found; /home/cms-jovyan/higgscharm/analysis/data/muon_HWW_hlt/2022preEE/MC_eff/Mu12_Mu10_leg3_pt_eta_efficiency.json: file not found -> no trigger SF for this trigger (on_missing_file: skip).
    OR SF: 0 events with >= 1 lepton(s) can only fire triggers without trigger SF: SF = 1 for those.
    OR SF: 2213 / 2213 events with >= 1 lepton(s), 190 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.9308 | 0.9452 | 0.9965 | 1 | 0 |
| mu mu | 619 | 619 | 0.9554 | 0.9673 | 0.9777 | 11 | 1 |
| e e | 509 | 509 | 0.9092 | 0.9207 | 1.0073 | 0 | 0 |
| 1 mu | 365 | 365 | 0.6146 | 0.6473 | 0.7852 | 76 | 7 |
| 1 e | 405 | 405 | 0.4910 | 0.5165 | 0.7504 | 102 | 9 |

### Example events

#### Event 0 (e e; first event): e pT 51.38 eta -1.161, e pT 18.20 eta -1.898

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [-1.44, -0.8) | [50, 60) | 0.9530 | 0.9630 | 0.9530 | 0.9630 | yes |  |
| 1 (e) | Ele23 | [-1.44, -0.8) | [50, 60) | 0.9530 | 0.9630 | 0.9530 | 0.9630 | yes |  |
| 1 (e) | Ele30 | [-1.44, -0.8) | [47.5, 55) | 0.8590 | 0.8850 | 0.8590 | 0.8850 | yes |  |
| 2 (e) | Ele12 | [-2.1, -1.57) | [15, 20) | 0.7700 | 0.8670 | 0.7700 | 0.8670 | yes |  |
| 2 (e) | Ele23 | [-2.1, -1.57) | [0, 20) | 0.0060 | 0.0080 | 0.0060 | 0.0080 | yes |  |
| 2 (e) | Ele30 | [-2.1, -1.57) | [15, 25) | 0.0030 | 0.0040 | 0.0030 | 0.0040 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.8594 | 0.8855 |
| [MuEle] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [MuEle] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL_DZ (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |
| [DiEle] Ele23_Ele12_CaloIdL_TrackIdL_IsoVL (Ele23 + Ele12) | 0.7338 | 0.8349 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0470, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.0940, P(all legs (>= Ele30)) = 0.8590
    lepton 2: P(no leg) = 0.2300, P(>= Ele12) = 0.7640, P(>= Ele23) = 0.0030, P(all legs (>= Ele30)) = 0.0030
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0470 x 0.0030 = 0.0001   [Ele30]
      fires (l1 >= Ele23, l2 >= Ele12): 0.0940 x 0.7640 = 0.0718   [Ele23 + Ele12]
      fires (l1 >= Ele23, l2 >= Ele23): 0.0940 x 0.0030 = 0.0003   [Ele23 + Ele12]
      fires (l1 >= Ele23, l2 all legs (>= Ele30)): 0.0940 x 0.0030 = 0.0003   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8590 x 0.2300 = 0.1976   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele12): 0.8590 x 0.7640 = 0.6563   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 >= Ele23): 0.8590 x 0.0030 = 0.0026   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8590 x 0.0030 = 0.0026   [Ele30; Ele23 + Ele12]
      total = 0.9315

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0370, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.0780, P(all legs (>= Ele30)) = 0.8850
    lepton 2: P(no leg) = 0.1330, P(>= Ele12) = 0.8590, P(>= Ele23) = 0.0040, P(all legs (>= Ele30)) = 0.0040
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0370 x 0.0040 = 0.0001   [Ele30]
      fires (l1 >= Ele23, l2 >= Ele12): 0.0780 x 0.8590 = 0.0670   [Ele23 + Ele12]
      fires (l1 >= Ele23, l2 >= Ele23): 0.0780 x 0.0040 = 0.0003   [Ele23 + Ele12]
      fires (l1 >= Ele23, l2 all legs (>= Ele30)): 0.0780 x 0.0040 = 0.0003   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8850 x 0.1330 = 0.1177   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele12): 0.8850 x 0.8590 = 0.7602   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 >= Ele23): 0.8850 x 0.0040 = 0.0035   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8850 x 0.0040 = 0.0035   [Ele30; Ele23 + Ele12]
      total = 0.9528

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9315 | 0.9315 | 0.9315 | - | 0.9321 +- 0.0004 |
| eff MC | 0.9528 | 0.9528 | 0.9528 | - | 0.9532 +- 0.0003 |
| SF | 0.9777 | 0.9777 | 0.9777 | | |

#### Event 5 (mu mu; a lepton above the json pT range): mu pT 197.02 eta 1.501, mu pT 188.19 eta 1.077

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | Mu8 | [1.2, 1.6) | [100, 200) | 0.9630 | 0.9880 | 0.9630 | 0.9880 | yes |  |
| 1 (mu) | Mu12 | [1.2, 1.6) | [80, 150) | 0.9630 | 0.9910 | 0.9630 | 0.9880 | yes | pT above json range (150): last bin; mc: lowered to the lower-threshold leg (nesting) |
| 1 (mu) | Mu17 | [1.2, 1.6) | [100, 200) | 0.9630 | 0.9880 | 0.9630 | 0.9880 | yes |  |
| 1 (mu) | Mu23 | [1.2, 1.6) | [80, 150) | 0.9630 | 0.9910 | 0.9630 | 0.9880 | yes | pT above json range (150): last bin; mc: lowered to the lower-threshold leg (nesting) |
| 1 (mu) | IsoMu24 | [1.2, 1.6) | [80, 150) | 0.9490 | 0.9570 | 0.9490 | 0.9570 | yes | pT above json range (150): last bin |
| 2 (mu) | Mu8 | [0.8, 1.2) | [100, 200) | 0.9840 | 0.9730 | 0.9840 | 0.9730 | yes |  |
| 2 (mu) | Mu12 | [0.8, 1.2) | [80, 150) | 0.9660 | 0.9700 | 0.9660 | 0.9700 | yes | pT above json range (150): last bin |
| 2 (mu) | Mu17 | [0.8, 1.2) | [100, 200) | 0.9840 | 0.9730 | 0.9660 | 0.9700 | yes | data: lowered to the lower-threshold leg (nesting); mc: lowered to the lower-threshold leg (nesting) |
| 2 (mu) | Mu23 | [0.8, 1.2) | [80, 150) | 0.9660 | 0.9700 | 0.9660 | 0.9700 | yes | pT above json range (150): last bin |
| 2 (mu) | IsoMu24 | [0.8, 1.2) | [80, 150) | 0.9430 | 0.9540 | 0.9430 | 0.9540 | yes | pT above json range (150): last bin |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.9971 | 0.9980 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.0000 | 0.0000 |
| [MuEle] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [MuEle] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL_DZ (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.9476 | 0.9613 |
| [DiEle] Ele23_Ele12_CaloIdL_TrackIdL_IsoVL (Ele23 + Ele12) | 0.0000 | 0.0000 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0370, P(>= Mu8) = 0.0000, P(>= Mu12) = 0.0000, P(>= Mu17) = 0.0000, P(>= Mu23) = 0.0140, P(all legs (>= IsoMu24)) = 0.9490
    lepton 2: P(no leg) = 0.0160, P(>= Mu8) = 0.0180, P(>= Mu12) = 0.0000, P(>= Mu17) = 0.0000, P(>= Mu23) = 0.0230, P(all legs (>= IsoMu24)) = 0.9430
      fires (l1 no leg, l2 all legs (>= IsoMu24)): 0.0370 x 0.9430 = 0.0349   [IsoMu24]
      fires (l1 >= Mu23, l2 >= Mu8): 0.0140 x 0.0180 = 0.0003   [Mu17 + Mu8]
      fires (l1 >= Mu23, l2 >= Mu23): 0.0140 x 0.0230 = 0.0003   [Mu17 + Mu8]
      fires (l1 >= Mu23, l2 all legs (>= IsoMu24)): 0.0140 x 0.9430 = 0.0132   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9490 x 0.0160 = 0.0152   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 >= Mu8): 0.9490 x 0.0180 = 0.0171   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 >= Mu23): 0.9490 x 0.0230 = 0.0218   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= IsoMu24)): 0.9490 x 0.9430 = 0.8949   [IsoMu24; Mu17 + Mu8]
      total = 0.9977

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0120, P(>= Mu8) = 0.0000, P(>= Mu12) = 0.0000, P(>= Mu17) = 0.0000, P(>= Mu23) = 0.0310, P(all legs (>= IsoMu24)) = 0.9570
    lepton 2: P(no leg) = 0.0270, P(>= Mu8) = 0.0030, P(>= Mu12) = 0.0000, P(>= Mu17) = 0.0000, P(>= Mu23) = 0.0160, P(all legs (>= IsoMu24)) = 0.9540
      fires (l1 no leg, l2 all legs (>= IsoMu24)): 0.0120 x 0.9540 = 0.0114   [IsoMu24]
      fires (l1 >= Mu23, l2 >= Mu8): 0.0310 x 0.0030 = 0.0001   [Mu17 + Mu8]
      fires (l1 >= Mu23, l2 >= Mu23): 0.0310 x 0.0160 = 0.0005   [Mu17 + Mu8]
      fires (l1 >= Mu23, l2 all legs (>= IsoMu24)): 0.0310 x 0.9540 = 0.0296   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9570 x 0.0270 = 0.0258   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 >= Mu8): 0.9570 x 0.0030 = 0.0029   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 >= Mu23): 0.9570 x 0.0160 = 0.0153   [IsoMu24; Mu17 + Mu8]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= IsoMu24)): 0.9570 x 0.9540 = 0.9130   [IsoMu24; Mu17 + Mu8]
      total = 0.9986

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9977 | 0.9977 | 0.9977 | - | 0.9975 +- 0.0001 |
| eff MC | 0.9986 | 0.9986 | 0.9986 | - | 0.9986 +- 0.0001 |
| SF | 0.9991 | 0.9991 | 0.9991 | | |

#### Event 3 (e e; a lepton near the highest leg threshold): e pT 54.72 eta 1.214, e pT 34.93 eta -0.173

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele12 | [0.8, 1.44) | [50, 60) | 0.9590 | 0.9680 | 0.9590 | 0.9680 | yes |  |
| 1 (e) | Ele23 | [0.8, 1.44) | [50, 60) | 0.9590 | 0.9680 | 0.9590 | 0.9680 | yes |  |
| 1 (e) | Ele30 | [0.8, 1.44) | [47.5, 55) | 0.8630 | 0.8900 | 0.8630 | 0.8900 | yes |  |
| 2 (e) | Ele12 | [-0.4, 0) | [30, 35) | 0.9230 | 0.9440 | 0.9230 | 0.9440 | yes |  |
| 2 (e) | Ele23 | [-0.4, 0) | [30, 35) | 0.9230 | 0.9430 | 0.9230 | 0.9430 | yes |  |
| 2 (e) | Ele30 | [-0.4, 0) | [34.5, 36) | 0.8030 | 0.8360 | 0.8030 | 0.8360 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9730 | 0.9820 |
| [MuEle] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [MuEle] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL_DZ (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu23_TrkIsoVVL_Ele12_CaloIdL_TrackIdL_IsoVL (Mu23 + Ele12) | 0.0000 | 0.0000 |
| [MuEle_HWW] Mu12_TrkIsoVVL_Ele23_CaloIdL_TrackIdL_IsoVL_DZ (Mu12 + Ele23) | 0.0000 | 0.0000 |
| [DiMu] Mu17_TrkIsoVVL_Mu8_TrkIsoVVL_DZ_Mass3p8 (Mu17 + Mu8) | 0.0000 | 0.0000 |
| [DiEle] Ele23_Ele12_CaloIdL_TrackIdL_IsoVL (Ele23 + Ele12) | 0.8852 | 0.9138 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0410, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.0960, P(all legs (>= Ele30)) = 0.8630
    lepton 2: P(no leg) = 0.0770, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.1200, P(all legs (>= Ele30)) = 0.8030
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0410 x 0.8030 = 0.0329   [Ele30]
      fires (l1 >= Ele23, l2 >= Ele23): 0.0960 x 0.1200 = 0.0115   [Ele23 + Ele12]
      fires (l1 >= Ele23, l2 all legs (>= Ele30)): 0.0960 x 0.8030 = 0.0771   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8630 x 0.0770 = 0.0665   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele23): 0.8630 x 0.1200 = 0.1036   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8630 x 0.8030 = 0.6930   [Ele30; Ele23 + Ele12]
      total = 0.9845

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0320, P(>= Ele12) = 0.0000, P(>= Ele23) = 0.0780, P(all legs (>= Ele30)) = 0.8900
    lepton 2: P(no leg) = 0.0560, P(>= Ele12) = 0.0010, P(>= Ele23) = 0.1070, P(all legs (>= Ele30)) = 0.8360
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0320 x 0.8360 = 0.0268   [Ele30]
      fires (l1 >= Ele23, l2 >= Ele12): 0.0780 x 0.0010 = 0.0001   [Ele23 + Ele12]
      fires (l1 >= Ele23, l2 >= Ele23): 0.0780 x 0.1070 = 0.0083   [Ele23 + Ele12]
      fires (l1 >= Ele23, l2 all legs (>= Ele30)): 0.0780 x 0.8360 = 0.0652   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8900 x 0.0560 = 0.0498   [Ele30]
      fires (l1 all legs (>= Ele30), l2 >= Ele12): 0.8900 x 0.0010 = 0.0009   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 >= Ele23): 0.8900 x 0.1070 = 0.0952   [Ele30; Ele23 + Ele12]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8900 x 0.8360 = 0.7440   [Ele30; Ele23 + Ele12]
      total = 0.9904

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9845 | 0.9845 | 0.9845 | - | 0.9844 +- 0.0002 |
| eff MC | 0.9904 | 0.9904 | 0.9904 | - | 0.9903 +- 0.0002 |
| SF | 0.9941 | 0.9941 | 0.9941 | | |

## Case I: non-HWW working points, electron Tight ID: single lepton triggers

Working points: non-HWW, electron Tight (muon: id tight, iso tight; electron: id Tight). Flags: SingleMu, SingleEle. Selection: >= 1 lepton, 2213 events. Code path: **?**

Trigger statuses reported by the code:

- [SingleMu] IsoMu24: applied
- [SingleEle] Ele30_WPTight_Gsf: applied

Code log:

    OR SF: 2213 / 2213 events with >= 1 lepton(s), 344 of them with SF = 0 (eff_mc = 0 and no trigger without SF can fire).

**Agreement code vs independent** (all events): events with |d SF| > 1e-6: 0

Per channel (two leading leptons), from the code:

| channel | events | SF computed | mean eff_data | mean eff_MC | mean SF | SF = 0 | SF = 1 |
|---|---|---|---|---|---|---|---|
| e mu | 315 | 315 | 0.8391 | 0.8578 | 0.9074 | 20 | 0 |
| mu mu | 619 | 619 | 0.8860 | 0.9004 | 0.9132 | 44 | 0 |
| e e | 509 | 509 | 0.8567 | 0.8777 | 0.9160 | 28 | 0 |
| 1 mu | 365 | 365 | 0.5651 | 0.5904 | 0.6228 | 127 | 0 |
| 1 e | 405 | 405 | 0.5067 | 0.5387 | 0.6171 | 125 | 0 |

### Example events

#### Event 0 (e e; first event): e pT 51.38 eta -1.161, e pT 18.20 eta -1.898

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele30 | [-1.444, -0.8) | [50, 75) | 0.9033 | 0.9238 | 0.9033 | 0.9238 | yes |  |
| 2 (e) | Ele30 | [0, 0.8) | [25, 30) | - | - | 0.0000 | 0.0000 | yes | pT below json range (25): 0; eff 0: never passed, other legs not affected |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9033 | 0.9238 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0967, P(all legs (>= Ele30)) = 0.9033
    lepton 2: P(no leg) = 1.0000
      fires (l1 all legs (>= Ele30), l2 no leg): 0.9033 x 1.0000 = 0.9033   [Ele30]
      total = 0.9033

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0762, P(all legs (>= Ele30)) = 0.9238
    lepton 2: P(no leg) = 1.0000
      fires (l1 all legs (>= Ele30), l2 no leg): 0.9238 x 1.0000 = 0.9238   [Ele30]
      total = 0.9238

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9033 | 0.9033 | 0.9033 | 0.9033 | 0.9035 +- 0.0005 |
| eff MC | 0.9238 | 0.9238 | 0.9238 | 0.9238 | 0.9239 +- 0.0004 |
| SF | 0.9778 | 0.9778 | 0.9778 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))

#### Event 103 (e mu; a lepton above the json pT range): mu pT 230.00 eta 1.499, e pT 170.60 eta 0.315

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (mu) | IsoMu24 | [1.2, 2.1) | [120, 200) | 0.8976 | 0.9269 | 0.8976 | 0.9269 | yes | pT above json range (200): last bin |
| 2 (e) | Ele30 | [0, 0.8) | [100, 200) | 0.9469 | 0.9744 | 0.9469 | 0.9744 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.8976 | 0.9269 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9469 | 0.9744 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1024, P(all legs (>= IsoMu24)) = 0.8976
    lepton 2: P(no leg) = 0.0531, P(all legs (>= Ele30)) = 0.9469
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1024 x 0.9469 = 0.0969   [Ele30]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.8976 x 0.0531 = 0.0476   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= Ele30)): 0.8976 x 0.9469 = 0.8500   [IsoMu24; Ele30]
      total = 0.9946

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0731, P(all legs (>= IsoMu24)) = 0.9269
    lepton 2: P(no leg) = 0.0256, P(all legs (>= Ele30)) = 0.9744
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0731 x 0.9744 = 0.0712   [Ele30]
      fires (l1 all legs (>= IsoMu24), l2 no leg): 0.9269 x 0.0256 = 0.0238   [IsoMu24]
      fires (l1 all legs (>= IsoMu24), l2 all legs (>= Ele30)): 0.9269 x 0.9744 = 0.9031   [IsoMu24; Ele30]
      total = 0.9981

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9946 | 0.9946 | 0.9946 | 0.9946 | 0.9945 +- 0.0001 |
| eff MC | 0.9981 | 0.9981 | 0.9981 | 0.9981 | 0.9981 +- 0.0001 |
| SF | 0.9964 | 0.9964 | 0.9964 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))

#### Event 3 (e e; a lepton near the highest leg threshold): e pT 54.72 eta 1.214, e pT 34.93 eta -0.173

Leg efficiencies: the json bin the lepton falls in, the value in that bin (read from the json file), and the value the code used (after the json limits and the nesting).

| lepton | leg | eta bin | pT bin | json data | json MC | used data (code) | used MC (code) | = indep. | note |
|---|---|---|---|---|---|---|---|---|---|
| 1 (e) | Ele30 | [0.8, 1.444) | [50, 75) | 0.8967 | 0.9278 | 0.8967 | 0.9278 | yes |  |
| 2 (e) | Ele30 | [-0.8, 0) | [32, 35) | 0.7981 | 0.8581 | 0.7981 | 0.8581 | yes |  |

| trigger | eff data (code) | eff MC (code) |
|---|---|---|
| [SingleMu] IsoMu24 (IsoMu24) | 0.0000 | 0.0000 |
| [SingleEle] Ele30_WPTight_Gsf (Ele30) | 0.9792 | 0.9898 |

Data efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.1033, P(all legs (>= Ele30)) = 0.8967
    lepton 2: P(no leg) = 0.2019, P(all legs (>= Ele30)) = 0.7981
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.1033 x 0.7981 = 0.0824   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.8967 x 0.2019 = 0.1811   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.8967 x 0.7981 = 0.7157   [Ele30]
      total = 0.9792

MC efficiency written out (states of each lepton, and the combinations for which a trigger fires):

    lepton 1: P(no leg) = 0.0722, P(all legs (>= Ele30)) = 0.9278
    lepton 2: P(no leg) = 0.1419, P(all legs (>= Ele30)) = 0.8581
      fires (l1 no leg, l2 all legs (>= Ele30)): 0.0722 x 0.8581 = 0.0620   [Ele30]
      fires (l1 all legs (>= Ele30), l2 no leg): 0.9278 x 0.1419 = 0.1316   [Ele30]
      fires (l1 all legs (>= Ele30), l2 all legs (>= Ele30)): 0.9278 x 0.8581 = 0.7961   [Ele30]
      total = 0.9898

| | code | independent (exact) | written out | closed form | toy MC (400k) |
|---|---|---|---|---|---|
| eff data | 0.9792 | 0.9792 | 0.9792 | 0.9792 | 0.9791 +- 0.0002 |
| eff MC | 0.9898 | 0.9898 | 0.9898 | 0.9898 | 0.9896 +- 0.0002 |
| SF | 0.9893 | 0.9893 | 0.9893 | | |

Closed form: 1 - prod over leptons (1 - eff(single lepton leg))


# Fake rates in higgscharm

Short version of the document "Fake rates in higgscharm: what was added and how it works" (Claude doc, 2026-12-09).

* Method: Latinos (CMS HWW) matrix method. Data events with two LOOSE leptons get a weight from the prompt rate p
  and fake rate f of both leptons; the weighted data events are the Fake background in the tight-tight region.
* Code: analysis/corrections/fake_rate.py (weights), analysis/corrections/correction_manager.py (hook at the end
  of weight_manager), analysis/working_points/working_points.py (loose WPs, lepton_is_prompt),
  analysis/selections/object_selections.py (select_hww_leptons keeps is_tight / is_prompt).
* Config: analysis/workflows/hww_fakerate.yaml (fake_rates: block, categories base_fake_e / base_fake_m).
* Rates: analysis/data/fake_rates/latinos/ (see README there).
* Tests: python tests/test_fake_rate.py
* Variations: CMS_fake_e_<yr>, CMS_fake_m_<yr> (away jet 40/20 GeV), CMS_fake_stat_e_<yr>, CMS_fake_stat_m_<yr>.
* Before using the numbers: re-enable the promptMVA (tthMVA) lines marked "DIFF (no ONNX files yet)" in
  hww_fakerate.yaml. Without them the tight leptons are not the Latinos tight leptons the rates belong to.

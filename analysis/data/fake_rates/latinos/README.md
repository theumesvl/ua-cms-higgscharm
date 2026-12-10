# Latinos HWW fake and prompt rates

Copied unchanged on 2026-12-09 from
https://github.com/latinos/PlotsConfigurationsRun3/tree/f5f4d47d8a992265d5c4ffea81cea613563fff22/utils/data/FakeRate
(commit f5f4d47d8a992265d5c4ffea81cea613563fff22, 2026-11-12). Folder structure kept: <era>_<nano>_{pt,conept}/<WP>/.

Used by analysis/corrections/fake_rate.py (workflow block fake_rates:, e.g. analysis/workflows/hww_fakerate.yaml):
  <era>_pt/cutBased_MediumID_tthMVA_Run3/       EleFR_jet{20,30,40}.root (FR_pT_eta_EWKcorr), ElePR.root (h_Ele_signal_pt_eta_bin)
  <era>_pt/cut_TightID_pfIsoTight_HWW_tthmva_67/ MuonFR_jet{20,30,40}.root (FR_pT_eta_EWKcorr), MuonPR.root (h_Muon_signal_pt_eta_bin)
The Latinos HWW analysis uses the _pt files, not the _conept ones.
Responsible for the rates in Latinos: Sergio Blanco Fernandez.

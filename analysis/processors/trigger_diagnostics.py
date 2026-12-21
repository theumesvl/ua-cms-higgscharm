"""Trigger SF and the data / MC efficiencies behind it, as per-event histogram variables.

Used in workflow configs (hww_top_CR_triggerSF_check.yaml) as

    expression: trigger_sf_variable('sf', weights_container, pruned_ev, category_mask, self.workflow_config, year)

with 'sf', 'eff_data' or 'eff_mc':
  sf        the weight CMS_eff_m_trigger_<year> stored in the event weights container, i.e. the SF that is applied
  eff_data  efficiency in data of the OR of all configured triggers
  eff_mc    same in MC; sf = eff_data / eff_mc (except the special cases SF = 1 / SF = 0 of trigger.py)

TriggerWeights does not keep the efficiencies, so they are recomputed here with the same class and inputs, and the
recomputed SF is required to be identical to the applied one. This file is deliberately outside analysis/corrections:
files there are hashed into the selection signature of the train trees and models.
"""
import awkward as ak
import numpy as np
from coffea.analysis_tools import Weights

from analysis.corrections.trigger import TriggerWeights


class _RecordingTriggerWeights(TriggerWeights):
    """TriggerWeights that keeps the OR efficiencies, which it hands to its own sanity check."""

    or_eff = None

    def check_OR_combination(self, mask, per_trigger_eff, full_eff, n_adjusted):
        self.or_eff = full_eff
        super().check_OR_combination(mask, per_trigger_eff, full_eff, n_adjusted)


def _compute(weights_container, pruned_ev, workflow_config, year):
    applied = np.asarray(weights_container.partial_weight(include=[f"CMS_eff_m_trigger_{year[:4]}"]))

    # same inputs as weight_manager (analysis/corrections/correction_manager.py)
    weights_config = workflow_config.corrections_config["event_weights"]
    wps = {"muon": {"id": "", "iso": "", "promptMVA": ""}, "electron": {"id": "", "promptMVA": ""}}
    for particle in wps:
        particle_config = weights_config.get(particle) or {}
        wps[particle] = {wp: particle_config.get(wp) or "" for wp in wps[particle]}
    trigger_config = weights_config["trigger"]
    if isinstance(trigger_config, list):
        trigger_config = {"flags": trigger_config}

    recorder = _RecordingTriggerWeights(events=pruned_ev, weights=Weights(len(pruned_ev)), year=year)
    recomputed = recorder.get_hlt_weights(
        [particle for particle in wps if wps[particle]["id"]],
        wps,
        hlt_paths=workflow_config.event_selection["hlt_paths"],
        syst="nominal",
        trigger_sf_config=trigger_config,
    )
    if recorder.or_eff is None:
        raise ValueError("trigger SF check: no trigger with efficiencies, nothing to plot")
    if not np.allclose(recomputed, applied, rtol=1e-12, atol=0):
        raise ValueError("trigger SF check: recomputed SF differs from the applied event weight")

    # Histograms are filled with the full event weight, which contains the SF: events with SF = 0 are invisible
    # in them. Report raw (unweighted) numbers in the job log as well.
    print(
        f"trigger SF check: {len(applied)} events, SF == 0: {int((applied == 0).sum())}, "
        f"SF == 1: {int((applied == 1).sum())}, SF min/mean/max: "
        f"{applied.min():.5f}/{applied.mean():.5f}/{applied.max():.5f}"
    )
    return {"sf": applied, "eff_data": recorder.or_eff["data"], "eff_mc": recorder.or_eff["mc"]}


def trigger_sf_variable(name, weights_container, pruned_ev, category_mask, workflow_config, year):
    """Values for the selected events in an array of the full chunk length (the processor applies category_mask)."""
    if not hasattr(pruned_ev, "genWeight"):
        raise ValueError("trigger SF check: trigger SFs are only applied to MC; remove data from the workflow datasets")
    cache = getattr(weights_container, "_trigger_sf_check", None)
    if cache is None:
        cache = _compute(weights_container, pruned_ev, workflow_config, year)
        weights_container._trigger_sf_check = cache
    mask = np.asarray(category_mask)
    values = np.full(len(mask), np.nan)
    values[mask] = cache[name]
    return ak.Array(values)

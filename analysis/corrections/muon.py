import json
import correctionlib
import numpy as np
import awkward as ak
from typing import Type
from coffea.analysis_tools import Weights
from analysis.filesets.utils import get_nano_version
from analysis.corrections.utils import unflat_sf
from analysis.corrections.correctionlib_files import correction_files


# muon ID SF correction names in correction_files["muon"][year], per ID working point
MUON_ID_CORRECTIONS = {
    "loose": "NUM_LooseID_DEN_TrackerMuons",
    "medium": "NUM_MediumID_DEN_TrackerMuons",
    "tight": "NUM_TightID_DEN_TrackerMuons",
}
# muon iso SF correction names, per nanoAOD version, iso working point and ID working point (None: no SF)
MUON_ISO_CORRECTIONS = {
    "9": {
        "loose": {
            "loose": "NUM_LooseRelIso_DEN_LooseID",
            "medium": None,
            "tight": None,
        },
        "medium": {
            "loose": "NUM_LooseRelIso_DEN_MediumID",
            "medium": None,
            "tight": "NUM_TightRelIso_DEN_MediumID",
        },
        "tight": {
            "loose": "NUM_LooseRelIso_DEN_TightIDandIPCut",
            "medium": None,
            "tight": "NUM_TightRelIso_DEN_TightIDandIPCut",
        },
    },
    "12": {
        "loose": {
            "loose": "NUM_LoosePFIso_DEN_LooseID",
            "medium": "NUM_LoosePFIso_DEN_MediumID",
            "tight": "NUM_LoosePFIso_DEN_TightID",
        },
        "medium": {
            "loose": None,
            "medium": None,
            "tight": None,
        },
        "tight": {
            "loose": None,
            "medium": "NUM_TightPFIso_DEN_MediumID",
            "tight": "NUM_TightPFIso_DEN_TightID",
        },
    },
    "15": {
        "loose": {
            "loose": "NUM_LoosePFIso_DEN_LooseID",
            "medium": "NUM_LoosePFIso_DEN_MediumID",
            "tight": "NUM_LoosePFIso_DEN_TightID",
        },
        "medium": {
            "loose": None,
            "medium": None,
            "tight": None,
        },
        "tight": {
            "loose": None,
            "medium": "NUM_TightPFIso_DEN_MediumID",
            "tight": "NUM_TightPFIso_DEN_TightID",
        },
    },
}
# HWW (latinos) muon SFs for the tight_HWW working points, in correction_files["muon_HWW"][year]
MUON_HWW_CORRECTIONS = {
    "id": "NUM_TightID_HWW_DEN_TrackerMuons",
    "iso": "NUM_TightPFIso_DEN_TightID_HWW",
    "promptMVA": "NUM_TightID_HWW_TightIso_tthMVA_DEN_TightPFIso",
}


class MuonWeights:
    """
    Muon weights class

    Parameters:
    -----------
        events:
            pruned events
        weights:
            Weights container
        year:
            Year of the dataset {2016preVFP, 2016postVFP, 2017, 2018, 2022preEE, 2022postEE, 2023preBPix, 2023postBPix, 2024}
        shift:
            no, up or down shift
        id_wp:
            ID working point {loose, medium, tight}
        iso_wp:
            Iso working point {loose, medium, tight}

    more info at: https://cms-analysis-corrections.docs.cern.ch/corrections/MUO/
    """

    def __init__(
        self,
        events: ak.Array,
        weights: Type[Weights],
        year: str,
        shift: str,
    ) -> None:
        self.events = events
        self.muons = events.selected_muons
        self.weights = weights
        self.year = year
        self.shift = shift
        self.nano_version = get_nano_version(year)

        self.flat_muons = ak.flatten(self.muons)
        self.muons_counts = ak.num(self.muons)

        # get muon id/iso/HLT correction set
        self.cset = correctionlib.CorrectionSet.from_file(
            correction_files["muon"][year]
        )

    def add_id_weights(self, id_wp):
        """
        add muon ID weights to weights container
        """
        nominal_weights = self.get_id_weights(id_wp, syst="nominal")
        if self.shift is None:
            # get 'up' and 'down' weights
            up_weights = self.get_id_weights(id_wp, syst="systup")
            down_weights = self.get_id_weights(id_wp, syst="systdown")
            # add scale factors to weights container
            self.weights.add(
                name=f"CMS_eff_m_id_{self.year[:4]}",
                weight=nominal_weights,
                weightUp=up_weights,
                weightDown=down_weights,
            )
        else:
            self.weights.add(
                name=f"CMS_eff_m_id_{self.year[:4]}",
                weight=nominal_weights,
            )

    def add_iso_weights(self, id_wp, iso_wp):
        """
        add muon iso weights to weights container
        """
        # get nominal scale factors
        nominal_weights = self.get_iso_weights(id_wp, iso_wp, syst="nominal")
        if self.shift is None:
            # get 'up' and 'down' weights
            up_weights = self.get_iso_weights(id_wp, iso_wp, syst="systup")
            down_weights = self.get_iso_weights(id_wp, iso_wp, syst="systdown")
            # add nominal, up and down weights to weights container
            self.weights.add(
                name=f"CMS_eff_m_iso_{self.year[:4]}",
                weight=nominal_weights,
                weightUp=up_weights,
                weightDown=down_weights,
            )
        else:
            # add nominal weights to weights container
            self.weights.add(
                name=f"CMS_eff_m_iso_{self.year[:4]}",
                weight=nominal_weights,
            )

    def add_promptMVA_weights(self, id_wp, iso_wp, promptMVA_wp):
        """
        2026-11-05 (tvl/MVA port): SF for the retrained ttH lepton-MVA cut, measured on top of TightID_HWW + TightPFIso
        (HWW/latinos JSON, NUM_TightID_HWW_TightIso_tthMVA_DEN_TightPFIso). Nuisance CMS_eff_m_promptMVA_<year>.
        """
        if (id_wp, iso_wp, promptMVA_wp) != ("tight_HWW", "tight_HWW", "tight_HWW"):
            raise ValueError(
                f"muon promptMVA SF only defined for id/iso/promptMVA = tight_HWW, got {id_wp}/{iso_wp}/{promptMVA_wp}"
            )
        name = MUON_HWW_CORRECTIONS["promptMVA"]
        nominal_weights = self._get_hww_weights(name, syst="nominal")
        if self.shift is None:
            self.weights.add(
                name=f"CMS_eff_m_promptMVA_{self.year[:4]}",
                weight=nominal_weights,
                weightUp=self._get_hww_weights(name, syst="systup"),
                weightDown=self._get_hww_weights(name, syst="systdown"),
            )
        else:
            self.weights.add(
                name=f"CMS_eff_m_promptMVA_{self.year[:4]}",
                weight=nominal_weights,
            )

    def _get_hww_weights(self, correction_name, syst):
        """
        HWW (latinos) muon SFs used with the tight_HWW working points (tvl/MVA port, 2026-11-05).
        Binned in SIGNED eta [-2.4, 2.4] and pt [10, inf) -- Thomas's ID SF passed |eta|, which only ever read the
        eta > 0 half of the table; signed eta is used here for ID, iso and promptMVA alike.
        """
        if not hasattr(self, "cset_hww"):
            self.cset_hww = correctionlib.CorrectionSet.from_file(correction_files["muon_HWW"][self.year])
        in_muon_mask = (self.flat_muons.pt > 10.0) & (np.abs(self.flat_muons.eta) < 2.399)
        in_muons = self.flat_muons.mask[in_muon_mask]
        muon_pt = ak.fill_none(in_muons.pt, 10.0)
        muon_eta = ak.fill_none(in_muons.eta, 0.0)
        return unflat_sf(
            self.cset_hww[correction_name].evaluate(muon_eta, muon_pt, syst),
            in_muon_mask,
            self.muons_counts,
        )

    def get_id_weights(self, id_wp, syst):
        """Compute muon ID weights"""
        if id_wp == "tight_HWW":
            return self._get_hww_weights(MUON_HWW_CORRECTIONS["id"], syst)
        id_corrections = MUON_ID_CORRECTIONS
        # get muons that pass the id wp, and within SF binning
        pt_lower_limit = 10 if self.nano_version == "15" else 15
        muon_pt_mask = (self.flat_muons.pt > pt_lower_limit) & (
            self.flat_muons.pt < 500.0
        )
        muon_eta_mask = np.abs(self.flat_muons.eta) < 2.399
        in_muon_mask = muon_pt_mask & muon_eta_mask
        in_muons = self.flat_muons.mask[in_muon_mask]

        # get muons pT and abseta (replace None values with some 'in-limit' value)
        muon_pt = ak.fill_none(in_muons.pt, 15.0)
        muon_eta = np.abs(ak.fill_none(in_muons.eta, 0.0))

        sfs = self.cset[id_corrections[id_wp]].evaluate(muon_eta, muon_pt, syst)
        weights = unflat_sf(
            sfs,
            in_muon_mask,
            self.muons_counts,
        )
        return weights

    def get_iso_weights(self, id_wp, iso_wp, syst):
        """Compute muon iso weights"""
        if iso_wp == "tight_HWW" or id_wp == "tight_HWW":
            if (id_wp, iso_wp) != ("tight_HWW", "tight_HWW"):
                raise ValueError(f"HWW muon iso SF needs id=iso=tight_HWW, got {id_wp}/{iso_wp}")
            return self._get_hww_weights(MUON_HWW_CORRECTIONS["iso"], syst)
        iso_corrections = MUON_ISO_CORRECTIONS
        correction_name = iso_corrections[self.nano_version][iso_wp][id_wp]
        if correction_name is None:
            raise ValueError(
                f"There are no muon ISO weights for id wp '{id_wp}' and iso wp '{iso_wp}' combination"
            )
        # get 'in-limits' muons
        pt_lower_limit = 10 if self.nano_version == "15" else 15
        muon_pt_mask = (self.flat_muons.pt > pt_lower_limit) & (
            self.flat_muons.pt < 500.0
        )
        muon_eta_mask = np.abs(self.flat_muons.eta) < 2.399
        in_muon_mask = muon_pt_mask & muon_eta_mask
        in_muons = self.flat_muons.mask[in_muon_mask]

        # get muons pT and abseta (replace None values with some 'in-limit' value)
        muon_pt = ak.fill_none(in_muons.pt, 15)
        muon_eta = ak.fill_none(in_muons.eta, 0.0)
        if self.nano_version == "9":
            muon_eta = np.abs(muon_eta)

        weights = unflat_sf(
            self.cset[correction_name].evaluate(
                muon_eta,
                muon_pt,
                syst,
            ),
            in_muon_mask,
            self.muons_counts,
        )
        return weights
#!/usr/bin/env python3
"""
H+c (H -> WW) signal-sample composition from LHE partons, Run 3 3FS/4FS stitched ("Route B").

Extends "Figure 4: Composition of different processes in the signal sample" of CMS-AN-2023-102
to the Run 3 signal model used in ua-cms-higgscharm:

    stitched = 4FS-FxFx events with N_cjet == 0   (x c_4FS)
             + 3FS        events with N_cjet >= 1  (x c_3FS)

    N_cjet = # GenJet with hadronFlavour == 4, pt > 10 GeV, |eta| < 2.5
    c_s    = A_s / (A_4FS f_4FS + A_3FS f_3FS),  f_s = (sum w, kept) / (sum w, all)
    event weight ~ lumi_era * c_s * genWeight / F_s     (F_s = sum genWeight of the scheme in that era)

This is the prescription of analysis/stitching/hplusc_routeb.py (LHCHWG-2026-007 Sec. 4.4). When the script
is run from inside the repo it imports count_gen_cjets / keep_mask / A_SCHEME from that module, so the split
stays identical to the analysis; otherwise it uses a built-in copy of the same definitions.

Each event is classified from its LHE incoming (status -1) and outgoing (status +1) partons:
    4FS-type :  cc->h, cc->hg, cc->hgg, gc->hc, q(g)c->q(g)hc
    3FS-type :  gg->hcc, gg->hccg, qq->hcc(g), qg->hccq
    other    :  anything else (most common configurations are printed)

Outputs (in --outdir):
    pie_stitched_<era>.png/pdf, pie_stitched_Run_3.png/pdf   the Fig.-4-like charts for the analysis signal
    pie_<scheme>_Run_3, pie_<scheme>_Run_2                    inclusive (unstitched) composition per scheme
    pie_<scheme>_kept_Run_3                                   the part of each scheme kept by Route B
    comparison_<run>.png/pdf                                  all of the above, per run (Run 2 / Run 3)
    fractions.json / fractions.csv                            all numbers, incl. f_s, c_s, N_cjet split
    cache/<era>_<scheme>.json                                 per-sample sums, reused by reruns (--no-cache)

Run on lxplus (or a SWAN terminal), from the repo root so the Route B module is picked up:
    voms-proxy-init --voms cms --valid 24:00
    source /cvmfs/sft.cern.ch/lcg/views/LCG_106/x86_64-el9-gcc13-opt/setup.sh   # not needed in SWAN
    python3 scripts/hc_signal_composition.py                       # all Run 3 eras, 5 files per dataset
    python3 scripts/hc_signal_composition.py --eras 2022postEE --max-files 20
    python3 scripts/hc_signal_composition.py --run 2               # Run 2 UL eras: 4FS FxFx, 4FS NLO, 3FS
    python3 scripts/hc_signal_composition.py --run 2 3 --max-files 0   # all events of all samples, both runs
    python3 scripts/hc_signal_composition.py --schemes 4FS         # only 4FS (inclusive + part kept by Route B)
    python3 scripts/hc_signal_composition.py --schemes 3FS         # only 3FS
    python3 scripts/hc_signal_composition.py --weighting genweight # signed-genWeight topology fractions
dasgoclient is taken from $DASGOCLIENT, $PATH or /cvmfs/cms.cern.ch/common (SWAN has it only on CVMFS).
    python3 scripts/hc_signal_composition.py --era-files 2024 --files-4fs a.root --files-3fs b.root --lumi 109.08
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from collections import Counter

import awkward as ak
import numpy as np
import uproot

# ---------------------------------------------------------------------------
# Samples (from analysis/filesets/*_nanov12.yaml). 3FS samples are private USER datasets -> prod/phys03.
# Lumi in fb^-1, only used to combine eras.
# ---------------------------------------------------------------------------
ERAS = {
    "2022preEE": dict(
        lumi=7.98, run=3,
        fs4="/HPlusCharm-4FS-MuRFScaleDynX0p50-HToWWTo2L2Nu_M125_TuneCP5_13p6TeV_amcatnloFXFX-pythia8/Run3Summer22NanoAODv12-130X_mcRun3_2022_realistic_v5-v2/NANOAODSIM",
        fs3="/HPlusCharm_3FS_HToWW_M-125_TuneCP5_13p6TeV_amcatnlo-pythia8/cgupta-Run3Summer22NanoAODv13-HToWW-133X_mcRun3_2022_realistic_ForNanov13_v1-3FS-PDF321900-922a8164a643b0ec433aa6cd7c9cb300/USER"),
    "2022postEE": dict(
        lumi=26.67, run=3,
        fs4="/HPlusCharm-4FS-MuRFScaleDynX0p50-HToWWTo2L2Nu_M125_TuneCP5_13p6TeV_amcatnloFXFX-pythia8/Run3Summer22EENanoAODv12-130X_mcRun3_2022_realistic_postEE_v6-v2/NANOAODSIM",
        fs3="/HPlusCharm_3FS_HToWW_M-125_TuneCP5_13p6TeV_amcatnlo-pythia8/cgupta-Run3Summer22EENanoAODv13-HToWW-133X_mcRun3_2022_realistic_postEE_ForNanov13_v1-3FS-PDF321900-0407852425075af9188b7b2664ca6979/USER"),
    "2023preBPix": dict(
        lumi=17.79, run=3,
        fs4="/HPlusCharm-4FS-MuRFScaleDynX0p50-HToWWTo2L2Nu_M125_TuneCP5_13p6TeV_amcatnloFXFX-pythia8/Run3Summer23NanoAODv12-130X_mcRun3_2023_realistic_v15-v2/NANOAODSIM",
        fs3="/HPlusCharm_3FS_HToWW_M-125_TuneCP5_13p6TeV_amcatnlo-pythia8/cgupta-Run3Summer23NanoAODv13-HToWW-133X_mcRun3_2023_realistic_ForNanov13_v1-3FS-PDF321900-51066f08cda59e736fd1ed397cc23c9f/USER"),
    "2023postBPix": dict(
        lumi=9.45, run=3,
        fs4="/HPlusCharm-4FS-MuRFScaleDynX0p50-HToWWTo2L2Nu_M125_TuneCP5_13p6TeV_amcatnloFXFX-pythia8/Run3Summer23BPixNanoAODv12-130X_mcRun3_2023_realistic_postBPix_v6-v2/NANOAODSIM",
        fs3="/HPlusCharm_3FS_HToWW_M-125_TuneCP5_13p6TeV_amcatnlo-pythia8/cgupta-Run3Summer23BPixNanoAODv13-HToWW-133X_mcRun3_2023_realistic_postBPix_ForNanov13_v2-3FS-PDF321900-10875e25e7d5fc2ef528aeadd382c599/USER"),
    # "2024": no H+c samples yet -> use --era-files 2024 --files-4fs ... --files-3fs ... --lumi ...
}
# Run 2 (UL, 13 TeV): the three signal samples of AN-2023-102 Table 1 (4FS FxFx = AN signal, 4FS NLO and 3FS for
# the scheme systematics). The processed-dataset names are resolved in DAS from these patterns; all matching
# datasets (e.g. ext) are used.
_R2 = "/HPlusCharm_{fs}_MuRFScaleDynX0p50_HToWWTo2L2Nu_M125_TuneCP5_13TeV-{gen}-pythia8/RunIISummer20{camp}*/NANOAODSIM"
for _era, (_camp, _lumi) in {"2016preVFP": ("UL16NanoAODAPVv9", 19.52), "2016postVFP": ("UL16NanoAODv9", 16.81),
                             "2017": ("UL17NanoAODv9", 41.48), "2018": ("UL18NanoAODv9", 59.83)}.items():
    ERAS[_era] = dict(lumi=_lumi, run=2,
                      fs4=_R2.format(fs="4FS", gen="amcatnloFXFX", camp=_camp),
                      fs4nlo=_R2.format(fs="4FS", gen="amcatnlo", camp=_camp),
                      fs3=_R2.format(fs="3FS", gen="amcatnlo", camp=_camp))
SCHEME_KEY = {"4FS": "fs4", "3FS": "fs3", "4FS-NLO": "fs4nlo"}  # 4FS = FxFx; 4FS-NLO = non-merged (Run 2 only)
REDIRECTOR = "root://cms-xrd-global.cern.ch/"

# ---------------------------------------------------------------------------
# Route B definitions: from the repo if available, else an identical local copy
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.getcwd(), os.path.dirname(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
try:
    from analysis.stitching.hplusc_routeb import (count_gen_cjets, keep_mask, A_SCHEME,
                                                  DEFAULT_PT_MIN, DEFAULT_ETA_MAX)
    ROUTEB_SOURCE = "analysis.stitching.hplusc_routeb"
except Exception:  # standalone fallback, same numbers as hplusc_routeb.py
    DEFAULT_PT_MIN, DEFAULT_ETA_MAX = 10.0, 2.5
    A_SCHEME = {"4FS": 0.1690, "3FS": 0.1630}  # fb, LHCHWG-2026-007 Table 3, NLO+bbHfact, no cuts

    def count_gen_cjets(genjets, pt_min=DEFAULT_PT_MIN, eta_max=DEFAULT_ETA_MAX):
        is_c = (genjets.hadronFlavour == 4) & (genjets.pt > pt_min) & (abs(genjets.eta) < eta_max)
        return ak.to_numpy(ak.sum(is_c, axis=1))

    def keep_mask(n_cjets, scheme):
        n_cjets = np.asarray(n_cjets)
        return n_cjets == 0 if scheme == "4FS" else n_cjets >= 1

    ROUTEB_SOURCE = "built-in copy"

# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
CATEGORIES = [
    ("cc_h",    r"$c\bar{c}\to h$",              "#b5382c"),
    ("cc_hg",   r"$c\bar{c}\to hg$",             "#e08a80"),
    ("cc_hgg",  r"$c\bar{c}\to hgg$",            "#5c1a12"),
    ("gc_hc",   r"$gc\to hc$",                   "#4a72b8"),
    ("qc_qhc",  r"$\ell(g)c\to \ell(g)hc$",      "#6aab3c"),
    ("gg_hcc",  r"$gg\to hc\bar{c}$",            "#e8902a"),
    ("gg_hccg", r"$gg\to hc\bar{c}g$",           "#a8600f"),
    ("qq_hcc",  r"$q\bar{q}\to hc\bar{c}(g)$",   "#8a5cb8"),
    ("qg_hccq", r"$qg\to hc\bar{c}q$",           "#2f9c9c"),
    ("other",   "other",                         "#9a9a9a"),
]
KEYS = [c[0] for c in CATEGORIES]
NCAT = len(CATEGORIES)
NCJ_BINS = 4  # N_cjet = 0, 1, 2, >=3
PDG_NAME = {1: "d", 2: "u", 3: "s", 4: "c", 5: "b", 6: "t", 21: "g"}
BRANCHES = ["LHEPart_pdgId", "LHEPart_status", "genWeight",
            "GenJet_pt", "GenJet_eta", "GenJet_hadronFlavour"]


def classify(pdg, status):
    """Integer category index (into CATEGORIES) per event, from LHE partons."""
    apdg = abs(pdg)
    is_parton = (apdg <= 6) | (apdg == 21)
    inc = apdg[status == -1]
    out = apdg[(status == 1) & is_parton]
    light = lambda a: (a == 1) | (a == 2) | (a == 3) | (a == 5)  # u,d,s (+b)
    s = lambda m: ak.sum(m, axis=1)
    ni_c, ni_g, ni_q = s(inc == 4), s(inc == 21), s(light(inc))
    no_c, no_g, no_q = s(out == 4), s(out == 21), s(light(out))
    no = ak.num(out)

    cats = {
        "cc_h":    (ni_c == 2) & (no == 0),
        "cc_hg":   (ni_c == 2) & (no == 1) & (no_g == 1),
        "cc_hgg":  (ni_c == 2) & (no == 2) & (no_g == 2),
        "gc_hc":   (ni_c == 1) & (ni_g == 1) & (no == 1) & (no_c == 1),
        "qc_qhc":  (ni_c == 1) & ((ni_q + ni_g) == 1) & (no == 2) & (no_c == 1) & ((no_q + no_g) == 1),
        "gg_hcc":  (ni_g == 2) & (no == 2) & (no_c == 2),
        "gg_hccg": (ni_g == 2) & (no == 3) & (no_c == 2) & (no_g == 1),
        "qq_hcc":  (ni_q == 2) & (no_c == 2) & (((no == 2)) | ((no == 3) & (no_g == 1))),
        "qg_hccq": (ni_q == 1) & (ni_g == 1) & (no == 3) & (no_c == 2) & (no_q == 1),
    }
    idx = np.full(len(pdg), NCAT - 1, dtype=np.int64)
    for i, key in enumerate(KEYS[:-1]):
        m = ak.to_numpy(cats[key])
        if np.any(m & (idx != NCAT - 1)):
            raise RuntimeError(f"overlapping categories at {key}")
        idx[m] = i
    return idx


def signature(pdg_row, status_row):
    def nm(p):
        a = abs(p)
        return None if a not in PDG_NAME else PDG_NAME[a] + ("~" if p < 0 and a != 21 else "")
    inc = sorted(filter(None, (nm(p) for p, s in zip(pdg_row, status_row) if s == -1)))
    out = sorted(filter(None, (nm(p) for p, s in zip(pdg_row, status_row) if s == 1)))
    return " ".join(inc) + " > h " + " ".join(out)


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------
DAS_CANDIDATES = ["/cvmfs/cms.cern.ch/common/dasgoclient",
                  "/cvmfs/cms.cern.ch/el9_amd64_gcc12/cms/dasgoclient/latest/bin/dasgoclient"]


def find_dasgoclient():
    """dasgoclient from $DASGOCLIENT, $PATH, or CVMFS (SWAN does not put it in $PATH)."""
    for c in [os.environ.get("DASGOCLIENT"), shutil.which("dasgoclient"), *DAS_CANDIDATES]:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    sys.exit("dasgoclient not found in $PATH or /cvmfs/cms.cern.ch/common: set DASGOCLIENT=/path/to/dasgoclient "
             "or pass files explicitly (--era-files ... --files-4fs/--files-3fs).")


_PROXY_CHECKED = []


def das(query, fatal=True):
    if not _PROXY_CHECKED:
        _PROXY_CHECKED.append(True)
        if not (os.environ.get("X509_USER_PROXY") or os.path.exists(f"/tmp/x509up_u{os.getuid()}")):
            print("warning: no grid proxy found (X509_USER_PROXY unset, no /tmp/x509up_u<uid>)")
    try:
        out = subprocess.run([find_dasgoclient(), "-query", query], capture_output=True, text=True,
                             check=True).stdout
    except subprocess.CalledProcessError as e:
        if not fatal:
            return []
        sys.exit(f"DAS query failed ({query}):\n{e.stderr}\nDo you have a valid grid proxy?")
    return [l.strip() for l in out.splitlines() if l.strip()]


def files_for_dataset(dataset, max_files, redirector):
    """Files of a dataset (or of all datasets matching a wildcard pattern). Returns [] if nothing is found."""
    inst = " instance=prod/phys03" if dataset.endswith("/USER") else ""
    if "*" in dataset:
        names = das(f"dataset={dataset}{inst}", fatal=False) or das(f"dataset={dataset}{inst} status=*", fatal=False)
        if not names:
            print(f"warning: no dataset in DAS matches {dataset} - skipped")
            return []
        print("  datasets: " + "\n            ".join(names))
        files = [f for n in names for f in files_for_dataset(n, 0, "")]
        files = files[:max_files] if max_files > 0 else files
        return [redirector + f if f.startswith("/store") else f for f in files]
    files = das(f"file dataset={dataset}{inst}")
    if not files:  # datasets that are not VALID (e.g. PRODUCTION) are hidden by default
        files = das(f"file dataset={dataset}{inst} status=*", fatal=False)
        if files:
            print(f"note: {dataset} is not VALID in DAS, using its files anyway")
    if not files:
        prim, tier = dataset.split("/")[1], dataset.split("/")[-1]
        alts = das(f"dataset=/{prim}/*/{tier}{inst} status=*", fatal=False)
        print(f"warning: DAS returned no files for {dataset}{inst} - skipped\n"
              + ("  datasets with the same primary name:\n    " + "\n    ".join(alts) if alts
                 else "  no dataset with this primary name in DAS either: check the name")
              + "\n  you can also pass files directly: --era-files <era> --files-4fs ... --files-3fs ...")
        return []
    if max_files > 0:
        files = files[:max_files]
    return [redirector + f if f.startswith("/store") else f for f in files]


# ---------------------------------------------------------------------------
# Event loop: per (era, scheme) accumulate weight sums per category and per N_cjet bin
# ---------------------------------------------------------------------------
def _empty_sums():
    return dict(counts=np.zeros((NCAT, NCJ_BINS)), sumsgn=np.zeros((NCAT, NCJ_BINS)), sumw=np.zeros((NCAT, NCJ_BINS)),
                kept_w=np.zeros(NCAT), kept_n=np.zeros(NCAT), kept_sgn=np.zeros(NCAT), nneg=0, nevt=0,
                other=Counter())


def _analyse_file(path, scheme, t, max_events, step_size, timeout):
    """Adds one file to the running sums `t` (only if the whole file is read without error)."""
    s = _empty_sums()
    base = scheme.split("-")[0]  # 4FS-NLO is split like 4FS
    with uproot.open(path, timeout=timeout) as fh:
        for a in fh["Events"].iterate(BRANCHES, step_size=step_size, library="ak"):
            if 0 < max_events <= t["nevt"] + s["nevt"]:
                break
            idx = classify(a.LHEPart_pdgId, a.LHEPart_status)
            w = ak.to_numpy(a.genWeight).astype(float)
            genjets = ak.zip({"pt": a.GenJet_pt, "eta": a.GenJet_eta, "hadronFlavour": a.GenJet_hadronFlavour})
            ncj = np.asarray(count_gen_cjets(genjets, DEFAULT_PT_MIN, DEFAULT_ETA_MAX))
            keep = np.asarray(keep_mask(ncj, base)) if base in ("4FS", "3FS") else np.ones(len(w), bool)
            flat = idx * NCJ_BINS + np.minimum(ncj, NCJ_BINS - 1)
            n2 = NCAT * NCJ_BINS
            s["counts"] += np.bincount(flat, minlength=n2).reshape(NCAT, NCJ_BINS)
            s["sumw"] += np.bincount(flat, weights=w, minlength=n2).reshape(NCAT, NCJ_BINS)
            s["sumsgn"] += np.bincount(flat, weights=np.sign(w), minlength=n2).reshape(NCAT, NCJ_BINS)
            s["kept_w"] += np.bincount(idx[keep], weights=w[keep], minlength=NCAT)
            s["kept_n"] += np.bincount(idx[keep], minlength=NCAT)
            s["kept_sgn"] += np.bincount(idx[keep], weights=np.sign(w[keep]), minlength=NCAT)
            s["nneg"] += int(np.sum(w < 0))
            oth = np.nonzero(idx == NCAT - 1)[0][:2000]
            for p, st in zip(ak.to_list(a.LHEPart_pdgId[oth]), ak.to_list(a.LHEPart_status[oth])):
                s["other"][signature(p, st)] += 1
            s["nevt"] += len(w)
            print(f"  processed {t['nevt'] + s['nevt']} events", end="\r", flush=True)
    for k in s:
        t[k] = t[k] + s[k]


def analyse(files, scheme, max_events=-1, step_size="200 MB", retries=3, timeout=180):
    """Reads the files one by one; a file that still fails after `retries` attempts is skipped and listed in
    'skipped_files'. Returns per-category sums ([NCAT, NCJ_BINS] for counts / sign / genWeight, [NCAT] for the
    part kept by Route B)."""
    import time
    t = _empty_sums()
    skipped = []
    for n, f in enumerate(files):
        if 0 < max_events <= t["nevt"]:
            break
        for attempt in range(1, retries + 1):
            try:
                _analyse_file(f, scheme, t, max_events, step_size, timeout)
                break
            except Exception as e:  # xrootd timeouts, unreachable sites, corrupt files
                print(f"\n  file {n + 1}/{len(files)} attempt {attempt}/{retries} failed: {type(e).__name__}: "
                      f"{str(e)[:160]}")
                if attempt == retries:
                    skipped.append(f)
                    print(f"  -> skipped {f}")
                else:
                    time.sleep(10 * attempt)
    print()
    if skipped:
        print(f"  WARNING: {len(skipped)}/{len(files)} file(s) skipped (listed in fractions.json)")
    return dict(n_events=t["nevt"], n_negative=t["nneg"], counts=t["counts"].tolist(), sumw=t["sumw"].tolist(),
                kept_sumw=t["kept_w"].tolist(), F=float(t["sumw"].sum()), K=float(t["kept_w"].sum()),
                sumsgn=t["sumsgn"].tolist(), kept_counts=t["kept_n"].tolist(), kept_sumsgn=t["kept_sgn"].tolist(),
                other_signatures=t["other"].most_common(15), skipped_files=skipped)


def merge_results(r1, r2):
    """Sum of two analyse() results (used to add files that were skipped before)."""
    out = {}
    for k in ("counts", "sumw", "sumsgn", "kept_sumw", "kept_counts", "kept_sumsgn"):
        out[k] = (np.asarray(r1[k]) + np.asarray(r2[k])).tolist()
    for k in ("n_events", "n_negative", "F", "K"):
        out[k] = r1[k] + r2[k]
    out["other_signatures"] = (Counter(dict(map(tuple, r1["other_signatures"])))
                               + Counter(dict(map(tuple, r2["other_signatures"])))).most_common(15)
    out["skipped_files"] = r2["skipped_files"]
    return out


def analyse_cached(files, scheme, max_events, cache_dir, label, use_cache=True, **kw):
    """analyse() with a per-sample cache: reruns reuse samples already done with the same files and settings."""
    path = os.path.join(cache_dir, f"{tag(label)}.json")
    key = dict(files=sorted(files), scheme=scheme, max_events=max_events, version=1)
    if use_cache and os.path.exists(path):
        try:
            with open(path) as fc:
                c = json.load(fc)
            if c.get("key") == key:
                r = c["result"]
                print(f"  reusing cached result {path} ({r['n_events']} events, "
                      f"{len(r.get('skipped_files', []))} skipped file(s))")
                if not r.get("skipped_files"):
                    return r
                print(f"  retrying the {len(r['skipped_files'])} file(s) skipped last time")
                r = merge_results(r, analyse(r["skipped_files"], scheme, -1, **kw))
                with open(path, "w") as fc:
                    json.dump(dict(key=key, result=r), fc)
                return r
        except Exception:
            pass
    r = analyse(files, scheme, max_events, **kw)
    os.makedirs(cache_dir, exist_ok=True)
    with open(path, "w") as fc:
        json.dump(dict(key=key, result=r), fc)
    return r


# weighting of the LHE-topology fractions -> (inclusive key, kept key) in the analyse() output
WEIGHTING = {"none": ("counts", "kept_counts"), "sign": ("sumsgn", "kept_sumsgn"),
             "genweight": ("sumw", "kept_sumw")}


def inclusive_frac(res, wt="genweight"):
    v = np.asarray(res[WEIGHTING[wt][0]]).sum(axis=1)
    return v / v.sum()


def kept_frac(res, wt="genweight"):
    v = np.asarray(res[WEIGHTING[wt][1]], dtype=float)
    return v / (v.sum() or 1.0)


def stitch(r4, r3, wt="genweight"):
    """Route B per era: per-category fractions, split by origin, f_s, c_s. The 4FS/3FS shares always use the
    genWeight normalisation of the analysis (c_s f_s); the topology split inside each share uses `wt`."""
    f4, f3 = r4["K"] / r4["F"], r3["K"] / r3["F"]
    D = A_SCHEME["4FS"] * f4 + A_SCHEME["3FS"] * f3
    c4, c3 = A_SCHEME["4FS"] / D, A_SCHEME["3FS"] / D
    from4 = c4 * f4 * kept_frac(r4, wt)
    from3 = c3 * f3 * kept_frac(r3, wt)
    tot = from4 + from3
    return dict(f_4FS=f4, f_3FS=f3, c_4FS=c4, c_3FS=c3, closure=float(tot.sum()),
                frac=(tot / tot.sum()).tolist(),
                frac_from_4FS=(from4 / tot.sum()).tolist(), frac_from_3FS=(from3 / tot.sum()).tolist())


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------
def plot_pie(frac, title, path, note=None):
    import matplotlib.pyplot as plt
    frac = np.asarray(frac)
    if np.any(frac < -1e-4):
        print(f"  no pie for '{title}': negative fractions with this weighting (see comparison bar chart)")
        return
    keep = [i for i, f in enumerate(frac) if f > 5e-4]
    fig, ax = plt.subplots(figsize=(7.0, 4.4))
    wedges, _, _ = ax.pie([frac[i] for i in keep], colors=[CATEGORIES[i][2] for i in keep],
                          autopct=lambda p: f"{p:.1f}%" if p >= 3 else "", pctdistance=0.72,
                          startangle=90, counterclock=False,
                          wedgeprops=dict(edgecolor="white", linewidth=1.5),
                          textprops=dict(color="white", fontsize=9))
    ax.legend(wedges, [f"{CATEGORIES[i][1]}  ({100 * frac[i]:.1f}%)" for i in keep], loc="center left",
              bbox_to_anchor=(1.0, 0.5), frameon=False, fontsize=10)
    ax.set_title(title, fontsize=11)
    if note:
        fig.text(0.01, 0.01, note, fontsize=7.5, color="#555555")
    ax.axis("equal")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(f"{path}.{ext}", dpi=150)
    plt.close(fig)


def plot_comparison(series, path, weighting="genweight"):
    """series: {label: fractions}"""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    labels = list(series)
    hatches = ["", "///", "...", "xx", "\\\\\\", "++", "oo", "--"]
    y = np.arange(NCAT)
    h = 0.84 / len(labels)
    fig, ax = plt.subplots(figsize=(7.5, 0.55 * NCAT + 0.4 * len(labels) + 1.2))
    for j, lab in enumerate(labels):
        f = 100 * np.asarray(series[lab])
        bars = ax.barh(y + (j - (len(labels) - 1) / 2) * h, f, height=h * 0.92,
                       color=[c for _, _, c in CATEGORIES], hatch=hatches[j % len(hatches)],
                       edgecolor="white", linewidth=0.8)
        for bb, v in zip(bars, f):
            if abs(v) >= 0.1:
                ax.text(max(bb.get_width(), 0) + 0.4, bb.get_y() + bb.get_height() / 2, f"{v:.1f}",
                        va="center", fontsize=7, color="#333333")
    ax.set_yticks(y, [c[1] for c in CATEGORIES])
    ax.invert_yaxis()
    ax.set_xlabel(f"fraction of events [%]  (weighting: {weighting}; LHE level, before selection)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e5e5", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.axvline(0, color="#555555", linewidth=0.8)
    ax.legend(handles=[Patch(facecolor="#9a9a9a", edgecolor="white", hatch=hatches[j % len(hatches)],
                             label=lab) for j, lab in enumerate(labels)],
              frameon=False, fontsize=8.5, loc="lower right")
    ax.set_title("H+c signal composition", fontsize=11)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(f"{path}.{ext}", dpi=150)
    plt.close(fig)


def print_table(title, cols):
    print(f"\n{title}")
    print(f"{'category':<10}" + "".join(f"{c:>20}" for c in cols))
    for i, k in enumerate(KEYS):
        print(f"{k:<10}" + "".join(f"{100 * cols[c][i]:>19.2f}%" for c in cols))


def save_json(out, outdir):
    tmp = os.path.join(outdir, "fractions.json.tmp")
    with open(tmp, "w") as f:
        json.dump(out, f, indent=1)
    os.replace(tmp, os.path.join(outdir, "fractions.json"))


def tag(s):
    return "".join(ch if ch.isalnum() else "_" for ch in s).strip("_")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", nargs="+", type=int, choices=[2, 3], default=[3], help="run(s) to process (default 3)")
    ap.add_argument("--eras", nargs="+", choices=list(ERAS), help="explicit eras (overrides --run)")
    ap.add_argument("--era-files", metavar="ERA", help="custom era from explicit files (e.g. 2024)")
    ap.add_argument("--files-4fs", nargs="+", default=[])
    ap.add_argument("--files-3fs", nargs="+", default=[])
    ap.add_argument("--files-4fs-nlo", nargs="+", default=[])
    ap.add_argument("--lumi", type=float, default=1.0, help="lumi of the --era-files era [fb^-1]")
    ap.add_argument("--schemes", nargs="+", choices=list(SCHEME_KEY), default=list(SCHEME_KEY), type=str.upper,
                    help="samples to run (default: all that exist). 4FS (FxFx) + 3FS gives the stitched "
                         "composition; every sample also gets its inclusive composition and the part Route B "
                         "keeps from it. 4FS-NLO (non-FxFx) exists for Run 2 only")
    ap.add_argument("--weighting", choices=["none", "sign", "genweight"], default="none",
                    help="weighting of the LHE-topology fractions: none = fraction of generated events (as in AN "
                         "Fig. 4, default), sign = sign(genWeight), genweight = signed genWeight. For NLO (MC@NLO) "
                         "samples the weighted per-topology numbers are not positive-definite (Born-like S-events "
                         "> 100%%, real-emission H-events < 0). The 4FS/3FS shares of the stitched sample always "
                         "use genWeight.")
    ap.add_argument("--max-files", type=int, default=5, help="files per dataset (0 = all)")
    ap.add_argument("--max-events", type=int, default=-1, help="events per dataset (-1 = all)")
    ap.add_argument("--redirector", default=REDIRECTOR)
    ap.add_argument("--retries", type=int, default=3, help="attempts per file before it is skipped")
    ap.add_argument("--timeout", type=float, default=180, help="xrootd timeout per request [s]")
    ap.add_argument("--no-cache", action="store_true",
                    help="re-read every sample (default: reuse <outdir>/cache/<era>_<scheme>.json if the file list "
                         "and settings are unchanged)")
    ap.add_argument("--outdir", default="hc_composition")
    args = ap.parse_args()
    wt = args.weighting
    print(f"Route B split from {ROUTEB_SOURCE}: N_cjet(pt>{DEFAULT_PT_MIN}, |eta|<{DEFAULT_ETA_MAX}), "
          f"A_4FS={A_SCHEME['4FS']}, A_3FS={A_SCHEME['3FS']}")
    print(f"LHE-topology fractions weighted with: {wt}")

    eras = {}
    if args.era_files:
        eras[args.era_files] = dict(lumi=args.lumi, run=args.era_files, files={
            s: f for s, f in (("4FS", args.files_4fs), ("3FS", args.files_3fs), ("4FS-NLO", args.files_4fs_nlo))
            if f and s in args.schemes})
    else:
        for e in args.eras or [e for e, c in ERAS.items() if c["run"] in args.run]:
            cfg = ERAS[e]
            files = {}
            for s in args.schemes:
                if cfg.get(SCHEME_KEY[s]):
                    print(f"[{e}] {s}: looking up {cfg[SCHEME_KEY[s]]}")
                    f = files_for_dataset(cfg[SCHEME_KEY[s]], args.max_files, args.redirector)
                    if f:
                        files[s] = f
            eras[e] = dict(lumi=cfg["lumi"], run=f"Run {cfg['run']}", files=files)

    os.makedirs(args.outdir, exist_ok=True)
    out = {"routeb_source": ROUTEB_SOURCE, "weighting": wt, "categories": KEYS,
           "ncjet_bins": ["0", "1", "2", ">=3"], "eras": {}, "combined": {}}
    acc, acc_lumi = {}, {}  # (run, key) -> lumi-weighted fractions

    def add(run, key, lumi, frac):
        acc[(run, key)] = acc.get((run, key), 0) + lumi * np.asarray(frac, dtype=float)
        acc_lumi[(run, key)] = acc_lumi.get((run, key), 0) + lumi

    for era, cfg in eras.items():
        res, L, run = {}, cfg["lumi"], cfg["run"]
        for scheme, files in cfg["files"].items():
            print(f"\n=== {era} {scheme}: {len(files)} file(s)")
            r = res[scheme] = analyse_cached(files, scheme, args.max_events, os.path.join(args.outdir, "cache"),
                                             f"{era}_{scheme}", not args.no_cache,
                                             retries=args.retries, timeout=args.timeout)
            r["files"] = files
            print(f"  {r['n_events']} events, negative weights {100 * r['n_negative'] / max(1, r['n_events']):.1f}%,"
                  f" Route B kept fraction (genWeight) f = {r['K'] / r['F']:.4f}")
            if r["other_signatures"]:
                print("  most common 'other':", "; ".join(f"{s} ({c})" for s, c in r["other_signatures"][:6]))
            sw = np.asarray(r[WEIGHTING[wt][0]])
            print(f"  N_cjet split per category ({wt}) [0 / 1 / 2 / >=3]:")
            for i, k in enumerate(KEYS):
                if sw[i].sum() != 0 and abs(sw[i].sum()) / abs(sw.sum()) > 1e-3:
                    print(f"    {k:<9}" + " ".join(f"{100 * x / sw[i].sum():6.1f}%" for x in sw[i]))
        if not res:
            print(f"[{era}] no samples found - skipped")
            continue
        out["eras"][era] = dict(lumi=L, run=run, **res)
        cols = {}
        for s_, r in res.items():
            cols[f"{s_} incl."] = inclusive_frac(r, wt)
            cols[f"{s_} kept"] = kept_frac(r, wt)
            add(run, f"{s_} incl.", L, cols[f"{s_} incl."])
            add(run, f"{s_} kept", L, cols[f"{s_} kept"])
        if {"4FS", "3FS"} <= set(res):
            st = stitch(res["4FS"], res["3FS"], wt)
            print(f"\n[{era}] f_4FS={st['f_4FS']:.4f}  f_3FS={st['f_3FS']:.4f}  c_4FS={st['c_4FS']:.4f}  "
                  f"c_3FS={st['c_3FS']:.4f}  closure={st['closure']:.6f} (should be 1)")
            if "Run 2" in run:
                print("  note: Route B A_s values are the 13.6 TeV ones (LHCHWG-2026-007); approximate for 13 TeV")
            cols.update({"stitched": st["frac"], "  from 4FS": st["frac_from_4FS"], "  from 3FS": st["frac_from_3FS"]})
            plot_pie(st["frac"], f"H+c signal (3FS/4FS stitched), {era}",
                     os.path.join(args.outdir, f"pie_stitched_{tag(era)}"),
                     note=f"4FS N_cjet=0 + 3FS N_cjet>=1; {sum(st['frac_from_3FS']) * 100:.1f}% from 3FS; {wt}")
            out["eras"][era]["stitched"] = st
            for k in ("stitched", "  from 4FS", "  from 3FS"):
                add(run, k, L, cols[k])
        print_table(f"[{era}] composition ({wt})", cols)
        save_json(out, args.outdir)  # partial results after every era

    # lumi-weighted combination per run over the eras that have each entry
    for run in dict.fromkeys(r for r, _ in acc):
        comb = {k: acc[(r, k)] / acc_lumi[(r, k)] for r, k in acc if r == run}
        used = [e for e, c in eras.items() if c["run"] == run and e in out["eras"]]
        print_table(f"[{run}, lumi-weighted over {', '.join(used)}] ({wt})", comb)
        if "stitched" in comb:
            plot_pie(comb["stitched"], f"H+c signal (3FS/4FS stitched), {run}",
                     os.path.join(args.outdir, f"pie_stitched_{tag(run)}"),
                     note=f"4FS N_cjet=0 + 3FS N_cjet>=1; {comb['  from 3FS'].sum() * 100:.1f}% from 3FS; {wt}")
        for s_ in SCHEME_KEY:
            if f"{s_} incl." in comb:
                plot_pie(comb[f"{s_} incl."], f"H+c {s_} inclusive, {run}",
                         os.path.join(args.outdir, f"pie_{s_}_{tag(run)}"), note=f"weighting: {wt}")
                plot_pie(comb[f"{s_} kept"], f"H+c {s_}, part kept by Route B, {run}",
                         os.path.join(args.outdir, f"pie_{s_}_kept_{tag(run)}"),
                         note=f"{s_} with N_cjet {'>= 1' if s_ == '3FS' else '= 0'}; {wt}")
        out["combined"][run] = {k: v.tolist() for k, v in comb.items()}
        series = {k: comb[k] for k in [f"{s} incl." for s in SCHEME_KEY] + ["stitched"] if k in comb}
        if "stitched" not in comb:
            series.update({k: v for k, v in comb.items() if k.endswith(" kept")})
        plot_comparison({f"{run} {k}": v for k, v in series.items()},
                        os.path.join(args.outdir, f"comparison_{tag(run)}"), wt)
    runs = list(out["combined"])
    if len(runs) > 1:  # same sample type across runs
        cross = {f"{r} {k}": np.asarray(out["combined"][r][k]) for k in ("4FS incl.", "3FS incl.", "stitched")
                 for r in runs if k in out["combined"][r]}
        plot_comparison(cross, os.path.join(args.outdir, "comparison_runs"), wt)

    save_json(out, args.outdir)
    with open(os.path.join(args.outdir, "fractions.csv"), "w") as f:
        f.write("run,sample,category,fraction\n")
        for run, comb in out["combined"].items():
            for lab, fr in comb.items():
                for i, k in enumerate(KEYS):
                    f.write(f"\"{run}\",\"{lab.strip()}\",{k},{fr[i]:.5f}\n")
    print(f"\nplots and tables written to {args.outdir}/")


if __name__ == "__main__":
    main()

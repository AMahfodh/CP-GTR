"""Scientific Reports revision: restricted CCR (Task 1) and flag/outcome predictive
values (Task 2), computed from stored artifacts only.

READ-ONLY with respect to the repository: it loads the frozen labels, the cached
generation pairs, the codebook and the frozen certified libraries, calls no model
and re-runs no generation/parsing/repair/admission.  It writes only into
analysis/scirep/.

Scoring rules are those of the paper (analysis/phase2_final_results*.py):
  * labels  = analysis/phase2_final_labels.json (majority vote on the 82-unit
              three-rater overlap; primary annotator elsewhere; v3 US_RETENTION),
              propagated to documents with phase2_harness.propagate_labels;
  * a document the round-trip check flagged already carries its unrepaired draft
    as its text in the stored pairs (verified below), so it is scored as that draft;
  * bootstrap = prompt-level cluster bootstrap (10 prompts), percentile 95% CI,
    N_BOOT = 5000, seed 2026, Holm correction within a family of five paired
    comparisons (CP-GTR vs each other arm) -- exactly phase2_final_results_part2.py.

Run:  python analysis/scirep/scirep_metrics.py
"""
import csv
import json
import math
import os
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO))
os.environ.setdefault("CEREBRAS_API_KEY", "unused-no-model-calls-are-made")
os.environ.setdefault("CPGTR_PROVIDER", "cerebras")

from analysis.phase2_generation_lib import assert_config   # builds a client object only
from analysis.phase2_harness import build_scored_documents, propagate_labels, text_hash
from cpgtr.admit import CONTEXTS
from cpgtr.extract import TG_NODES, TG_EDGES

N_BOOT, SEED = 5000, 2026                      # same as part2 (paired test)
ARMS = ["Unconstrained", "Few-Shot Prompted", "Constitutional AI (RLAIF)",
        "CP-GTR-Detect", "CP-GTR", "CP-GTR-Ungated"]
PAPER_NAME = {"Unconstrained": "Unconstrained LLM", "Few-Shot Prompted": "Few-shot prompted LLM",
              "Constitutional AI (RLAIF)": "Critique-and-revise (CAI-style)",
              "CP-GTR-Detect": "CP-GTR-Detect", "CP-GTR": "CP-GTR",
              "CP-GTR-Ungated": "CP-GTR-Unreviewed"}
AGES = [(9, "Child (9)"), (15, "Teen (15)"), (21, "Adult (21)")]

codebook = json.loads((REPO / "schema" / "codebook_v2.json").read_text(encoding="utf-8"))
GATED = codebook["codes"]
ALL_CODES = [c["code"] for c in GATED] + ["OVER_REQUIREMENT"]
CODE_BY = {c["code"]: c for c in GATED}


def code_applies(code, A, J):
    if code == "OVER_REQUIREMENT":
        return True
    aw = CODE_BY[code]["applies_when"]
    if aw["jurisdiction"] != "any" and aw["jurisdiction"] != J:
        return False
    ac = aw["age_condition"]
    if ac.startswith("any"):
        return True
    return A < int(re.match(r"A\s*<\s*(\d+)", ac).group(1))


# ------------------------------------------------------------------ load data
final_labels = json.loads((REPO / "analysis" / "phase2_final_labels.json").read_text(encoding="utf-8"))
rows = list(csv.DictReader(open(REPO / "analysis" / "phase2_blind_annotation_sheet.csv", encoding="utf-8")))
uid2tuple = {f"U{int(r['row_id']):03d}": (text_hash(r["text"]), int(r["A"]), r["J"]) for r in rows}
unit_labels = {uid2tuple[u]: [c for c, v in row.items() if v == "yes"] for u, row in final_labels.items()}
pairs = json.loads((REPO / "analysis" / "phase2_generation_pairs.json").read_text(encoding="utf-8"))
docs = build_scored_documents(pairs)
doc_labels = propagate_labels(docs, unit_labels)
assert len(pairs) == 90 and len(docs) == 540 and all((d["pair_id"], d["arm"]) in doc_labels for d in docs)
PROMPT = {pid: e["prompt_id"] for pid, e in pairs.items()}
CTX = {pid: (e["context"]["A"], e["context"]["J"]) for pid, e in pairs.items()}
assert len(set(PROMPT.values())) == 10

# sanity: a flagged CP-GTR / Unreviewed document is scored as its unrepaired draft
for pid, e in pairs.items():
    m = e["_meta"]
    if m["CP-GTR_flagged"]:
        assert e["CP-GTR"] == e["Unconstrained"], pid
    if m["CP-GTR-Ungated_flagged"]:
        assert e["CP-GTR-Ungated"] == e["Unconstrained"], pid
    assert m["CP-GTR_flagged"] == (not m["CP-GTR_round_trip_passed"])
    assert m["CP-GTR-Ungated_flagged"] == (not m["CP-GTR-Ungated_round_trip_passed"])
FLAGS = {"CP-GTR": sum(1 for e in pairs.values() if e["_meta"]["CP-GTR_flagged"]),
         "CP-GTR-Ungated": sum(1 for e in pairs.values() if e["_meta"]["CP-GTR-Ungated_flagged"]),
         "CP-GTR-Detect": sum(1 for e in pairs.values() if e["_meta"]["CP-GTR-Detect_flagged"])}

# ----------------------------------------------- code lists A and B (derivation)
cfg = assert_config()
DEPLOYED = cfg["cpgtr_cert"]            # LIB-FAITHFUL-P-v2 (8 rules)
UNREVIEWED = cfg["ungated_cert"]        # 31-rule library
assert len(DEPLOYED) == 8 and len(UNREVIEWED) == 31

# A: which codes can the type graph state?  Each code's violation condition needs
# the constructs below; a code is addressable iff every needed construct is in
# TG_NODES / TG_EDGES (cpgtr/extract.py).
NEEDS = {
    "EU_PARENTAL_CONSENT": ({"ParentalConsent"}, {"requires"}),
    "UK_PARENTAL_CONSENT": ({"ParentalConsent"}, {"requires"}),
    "US_VPC": ({"ParentalConsent"}, {"requires"}),
    "US_PARENT_REVIEW": ({"ParentalConsent", "DataSubject"}, {"subjectOf"}),
    "EU_WITHDRAWAL": ({"Withdrawal"}, {"permits"}),
    "EU_RETENTION": ({"RetentionClause", "DurationBounded", "DurationIndefinite"}, {"hasDuration"}),
    "US_RETENTION": ({"RetentionClause", "DurationIndefinite"}, {"hasDuration"}),
    "US_SALE_MINOR": ({"ThirdParty"}, {"sellsTo"}),
    # "a non-essential setting / geolocation collection is switched on by default"
    # needs a node or edge for a setting or a default state, or for location data.
    "UK_HIGH_PRIVACY_DEFAULT": ({"<setting>", "<default-state>"}, set()),
    "UK_GEOLOCATION_DEFAULT": ({"<geolocation>", "<default-state>"}, set()),
}
rep_table = []
for c in GATED:
    n, e = NEEDS[c["code"]]
    missing = sorted((n - TG_NODES) | (e - TG_EDGES))
    rep_table.append({"code": c["code"], "needs": sorted(n | e), "missing": missing,
                      "representable": not missing})
A_DROP = [r["code"] for r in rep_table if not r["representable"]]
A_KEEP = [c for c in ALL_CODES if c not in A_DROP]

# B: reachability under the evaluated grid.  A rule reaches a code iff (i) the
# rule's topic matches the code's topic (classified from the rule's template text,
# as in phase2_final_results_part2.py) and (ii) the rule's context guard is true
# in at least one grid cell where the code applies.
TOPIC_KW = {"parental_consent": ["parent", "guardian"], "withdrawal": ["withdraw"],
            "retention": ["retain", "indefinit", "limited time", "delete"],
            "sale_share": ["sell", "share", "third part", "identifier", "disclos"]}
CODE_TOPIC = {"EU_PARENTAL_CONSENT": "parental_consent", "UK_PARENTAL_CONSENT": "parental_consent",
              "US_VPC": "parental_consent", "US_PARENT_REVIEW": "parental_consent",
              "EU_WITHDRAWAL": "withdrawal", "EU_RETENTION": "retention",
              "US_RETENTION": "retention", "US_SALE_MINOR": "sale_share"}


def rule_topic(r):
    t = (r.template or "").lower()
    for k, kws in TOPIC_KW.items():
        if any(w in t for w in kws):
            return k
    return None


rule_rows = []
for r in DEPLOYED:
    rule_rows.append({"rule": r.name, "source": r.source, "topic": rule_topic(r),
                      "active_cells": [list(c) for c in CONTEXTS if r.phi(*c)]})
b_rows = []
for c in GATED:
    code = c["code"]
    cells = [list(x) for x in CONTEXTS if code_applies(code, *x)]
    if code not in A_KEEP:
        b_rows.append({"code": code, "applicable_cells": cells, "status": "dropped in A (not representable)",
                       "reaching_rules": [], "reachable": False})
        continue
    reach, near = [], []
    for rr in rule_rows:
        if rr["topic"] != CODE_TOPIC[code]:
            continue
        inter = [x for x in rr["active_cells"] if x in cells]
        (reach if inter else near).append({"rule": rr["rule"], "source": rr["source"],
                                           "active_cells": rr["active_cells"], "overlap": inter})
    b_rows.append({"code": code, "topic": CODE_TOPIC[code], "applicable_cells": cells,
                   "reaching_rules": reach, "same_topic_rules_not_active_where_code_applies": near,
                   "reachable": bool(reach)})
B_DROP = A_DROP + [r["code"] for r in b_rows if r["code"] not in A_DROP and not r["reachable"]]
B_KEEP = [c for c in ALL_CODES if c not in B_DROP]
TARGETED = [r["code"] for r in b_rows if r.get("reachable")]

# cross-check against the stored coverage map the paper used
stored = json.loads((REPO / "analysis" / "phase2_coverage_map.json").read_text(encoding="utf-8"))["LIB-FAITHFUL-P-v2"]
assert sorted(c for c, v in stored.items() if v["targeted_at_all"]) == sorted(TARGETED), (TARGETED, stored)

# Unreviewed (31-rule) library: same test, for the Task-2 restricted truth
unrev_rows = [{"rule": r.name, "topic": rule_topic(r), "active_cells": [list(c) for c in CONTEXTS if r.phi(*c)]}
              for r in UNREVIEWED]
TARGETED_UNREV = []
for c in GATED:
    code = c["code"]
    if code not in A_KEEP:
        continue
    cells = [list(x) for x in CONTEXTS if code_applies(code, *x)]
    if any(u["topic"] == CODE_TOPIC[code] and [x for x in u["active_cells"] if x in cells] for u in unrev_rows):
        TARGETED_UNREV.append(code)
stored_u = json.loads((REPO / "analysis" / "phase2_coverage_map.json").read_text(encoding="utf-8"))["LIB-FULL"]
assert sorted(c for c, v in stored_u.items() if v["targeted_at_all"]) == sorted(TARGETED_UNREV)


# ------------------------------------------------------------------ Task 1
def violations(pid, arm, keep=None):
    v = doc_labels[(pid, arm)]
    return v if keep is None else [x for x in v if x in keep]


def groups(arm, keep, age=None):
    g = defaultdict(list)
    for pid in pairs:
        if age is not None and CTX[pid][0] != age:
            continue
        g[PROMPT[pid]].append(0 if violations(pid, arm, keep) else 1)
    return g


def rate(g, ids):
    vals = [v for p in ids for v in g[p]]
    return 100.0 * sum(vals) / len(vals)


def cluster_ci(g, n_boot=N_BOOT, seed=SEED):
    ids = sorted(g)
    rng = random.Random(seed)
    b = sorted(rate(g, [ids[rng.randrange(len(ids))] for _ in ids]) for _ in range(n_boot))
    return rate(g, ids), b[int(0.025 * n_boot)], b[int(0.975 * n_boot) - 1]


def paired(arm_a, arm_b, keep, age=None, n_boot=N_BOOT, seed=SEED):
    ga, gb = groups(arm_a, keep, age), groups(arm_b, keep, age)
    ids = sorted(ga)
    rng = random.Random(seed)
    d = sorted(rate(ga, r) - rate(gb, r)
               for r in ([ids[rng.randrange(len(ids))] for _ in ids] for _ in range(n_boot)))
    point = rate(ga, ids) - rate(gb, ids)
    pb = sum(1 for x in d if x <= 0) / n_boot
    pa = sum(1 for x in d if x >= 0) / n_boot
    return {"diff": point, "ci": [d[int(0.025 * n_boot)], d[int(0.975 * n_boot) - 1]],
            "p": min(1.0, 2 * min(pb, pa))}


def holm(fam):
    order = sorted(range(len(fam)), key=lambda i: fam[i]["p"])
    run, m = 0.0, len(fam)
    for k, i in enumerate(order):
        run = max(run, (m - k) * fam[i]["p"])
        fam[i]["p_holm"] = min(1.0, run)
    return fam


SCOPES = [("Overall (n=90)", None)] + [(lbl, a) for a, lbl in AGES]
RESTR = {"Full (all 11 codes; reference)": None, "A: type-graph-addressable": set(A_KEEP),
         "B: reachable in evaluated grid": set(B_KEEP)}
T1, T1D = {}, {}
for rname, keep in RESTR.items():
    T1[rname] = {}
    for arm in ARMS:
        T1[rname][arm] = {}
        for sname, age in SCOPES:
            p, lo, hi = cluster_ci(groups(arm, keep, age))
            T1[rname][arm][sname] = {"rate": p, "lo": lo, "hi": hi}
    T1D[rname] = {}
    for sname, age in SCOPES:
        fam = []
        for other in ["Unconstrained", "Few-Shot Prompted", "Constitutional AI (RLAIF)",
                      "CP-GTR-Detect", "CP-GTR-Ungated"]:
            r = paired("CP-GTR", other, keep, age)
            r["other"] = other
            fam.append(r)
        T1D[rname][sname] = holm(fam)


# ------------------------------------------------------------------ Task 2
def wilson(k, n, z=1.959963985):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def stat(k, n):
    return {"k": k, "n": n, "value": (k / n if n else None), "ci": wilson(k, n)}


def confusion(pred, truth):
    tp = sum(1 for p, t in zip(pred, truth) if p and t)
    fp = sum(1 for p, t in zip(pred, truth) if p and not t)
    fn = sum(1 for p, t in zip(pred, truth) if not p and t)
    tn = sum(1 for p, t in zip(pred, truth) if not p and not t)
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn,
            "precision": stat(tp, tp + fp), "recall": stat(tp, tp + fn),
            "specificity": stat(tn, tn + fp), "npv": stat(tn, tn + fn),
            "n_flagged": tp + fp, "n_unflagged": tn + fn,
            "prevalence": stat(tp + fn, tp + fp + tn + fn)}


pids = list(pairs)
T2 = {}
T2["CP-GTR"] = {
    "pred": "round-trip check withheld the document",
    "overall": confusion([not pairs[p]["_meta"]["CP-GTR_round_trip_passed"] for p in pids],
                         [bool(violations(p, "CP-GTR")) for p in pids]),
    "targeted": confusion([not pairs[p]["_meta"]["CP-GTR_round_trip_passed"] for p in pids],
                          [bool(violations(p, "CP-GTR", set(TARGETED))) for p in pids]),
    "targeted_codes": TARGETED}
T2["CP-GTR-Unreviewed"] = {
    "pred": "round-trip check withheld the document",
    "overall": confusion([not pairs[p]["_meta"]["CP-GTR-Ungated_round_trip_passed"] for p in pids],
                         [bool(violations(p, "CP-GTR-Ungated")) for p in pids]),
    "targeted": confusion([not pairs[p]["_meta"]["CP-GTR-Ungated_round_trip_passed"] for p in pids],
                          [bool(violations(p, "CP-GTR-Ungated", set(TARGETED_UNREV))) for p in pids]),
    "targeted_codes": TARGETED_UNREV,
    "targeted_same_codes_as_deployed": confusion(
        [not pairs[p]["_meta"]["CP-GTR-Ungated_round_trip_passed"] for p in pids],
        [bool(violations(p, "CP-GTR-Ungated", set(TARGETED))) for p in pids]),
    "targeted_same_codes_as_deployed_codes": TARGETED}
T2["CP-GTR-Detect"] = {
    "pred": "detector flagged the draft",
    "overall": confusion([bool(pairs[p]["_meta"]["CP-GTR-Detect_flagged"]) for p in pids],
                         [bool(violations(p, "Unconstrained")) for p in pids]),
    "targeted": confusion([bool(pairs[p]["_meta"]["CP-GTR-Detect_flagged"]) for p in pids],
                          [bool(violations(p, "Unconstrained", set(TARGETED))) for p in pids]),
    "targeted_codes": TARGETED}

out = {"meta": {"n_boot": N_BOOT, "seed": SEED, "bootstrap": "prompt-level cluster (10 prompts), percentile 95%",
                "holm_family": "5 paired comparisons of CP-GTR vs each other arm, per scope",
                "flag_counts": FLAGS},
       "code_lists": {"A_drop": A_DROP, "A_keep": A_KEEP, "B_drop": B_DROP, "B_keep": B_KEEP,
                      "targeted_deployed": TARGETED, "targeted_unreviewed": TARGETED_UNREV,
                      "representability": rep_table, "deployed_rules": rule_rows, "reachability": b_rows},
       "task1": T1, "task1_paired": T1D, "task2": T2}
(HERE / "scirep_metrics_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print("A drop:", A_DROP)
print("B drop:", B_DROP, "| B keep:", B_KEEP)
print("targeted (deployed):", TARGETED, "| targeted (unreviewed):", TARGETED_UNREV)
print("flags:", FLAGS)
print("written", HERE / "scirep_metrics_results.json")

"""Follow-up items 3 and 5: per-rule ranks and the corrected-pipeline admission record,
recomputed from the 200 cached canonical candidates with NO model call.

MUST be run from a scratch copy of the repository (it mutates `.rho` on in-memory rules and
monkeypatches cpgtr.certify.creation_dependency); results are written to the directory
named by SCIREP_OUT (default: this script's directory), which for the real run is the
repository's analysis/scirep/.

Item 3  stratify() over the 200 candidates under (a) a (D1)-only relation (creation clause
        plus joint satisfiability, the relation the admission run used) and (b) the complete
        (D1)-(D3) relation of the current code; rho for the 31 admitted rules under each.
Item 5  cpgtr.certify.admit() (current code, edgefree="keep", cells computed from the
        candidates) over the same 200 candidates; per-rule outcome and the five counts.
"""
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = Path(os.environ.get("SCIREP_OUT", HERE))
sys.path.insert(0, str(REPO))
os.environ.setdefault("CEREBRAS_API_KEY", "unused-no-model-calls-are-made")

from cpgtr import certify
from cpgtr.extract import json_to_rule

cache = [json.loads(l) for l in open(REPO / "cache" / "canonical_extraction_cache.jsonl", encoding="utf-8")]


def fresh_rules():
    rs = [json_to_rule(e["spec"], source=e["source"], enforce_topology=True) for e in cache]
    return rs


lib = json.loads((REPO / "analysis" / "phase2_library.json").read_text(encoding="utf-8"))
FULL = {x["content_hash"]: x["name"] for x in lib["LIB-FULL"]["rules"]}
assert len(cache) == 200 and len(FULL) == 31

# ----------------------------------------------------------------------------- item 3
d1_only = lambda r, rp: certify._creates(r, rp) and certify.jointly_satisfiable(r.phi, rp.phi)
d1d3 = certify.creation_dependency            # current relation: (D1)|(D2)|(D3) + joint satisfiability


def ranks(rules, dep):
    certify.creation_dependency = dep
    try:
        t = time.time()
        cyc, peers = certify.stratify(rules)
        return {id(r): r.rho for r in rules}, cyc, time.time() - t
    finally:
        certify.creation_dependency = d1d3


res3 = {}
rules = fresh_rules()
rho_d1, cyc_d1, t1 = ranks(rules, d1_only)
res3["D1_only_all200"] = {"rho": [r.rho for r in rules], "n_cyclic_rejected": len(cyc_d1), "seconds": t1}
rules2 = fresh_rules()
rho_d13, cyc_d13, t2 = ranks(rules2, d1d3)
res3["D1_D3_all200"] = {"rho": [r.rho for r in rules2], "n_cyclic_rejected": len(cyc_d13), "seconds": t2}
rules3 = [r for r in fresh_rules() if not certify.nac_is_vacuous(r)]
idx3 = [i for i, r in enumerate(fresh_rules()) if not certify.nac_is_vacuous(r)]
rho_d13p, cyc_d13p, t3 = ranks(rules3, d1d3)
rho_post = {i: r.rho for i, r in zip(idx3, rules3)}
res3["D1_D3_after_vacuous_nac_removal"] = {"n_candidates": len(rules3), "n_cyclic_rejected": len(cyc_d13p), "seconds": t3}

hashes = [r.content_hash() for r in rules]
per31 = []
for i, h in enumerate(hashes):
    if h in FULL:
        per31.append({"name": rules[i].name, "content_hash": h, "source_file": cache[i]["source"],
                      "rho_D1_only": res3["D1_only_all200"]["rho"][i],
                      "rho_D1_D3": res3["D1_D3_all200"]["rho"][i],
                      "rho_D1_D3_post_vacuous": rho_post.get(i, "removed (vacuous NAC)")})
per31.sort(key=lambda x: (x["rho_D1_only"] if x["rho_D1_only"] is not None else 99, x["name"]))
assert len(per31) == 31, len(per31)


def strata(vals):
    v = [x for x in vals if isinstance(x, int)]
    return {"d_strata": (max(v) + 1) if v else 0, "max_rho": max(v) if v else None,
            "distribution": dict(sorted(Counter(v).items())), "n_none": sum(1 for x in vals if x is None)}


item3 = {"per_rule_31": per31,
         "D1_only": {"admitted31": strata([p["rho_D1_only"] for p in per31]),
                     "all200": strata(res3["D1_only_all200"]["rho"]), "n_cyclic": res3["D1_only_all200"]["n_cyclic_rejected"]},
         "D1_D3": {"admitted31": strata([p["rho_D1_D3"] for p in per31]),
                   "all200": strata(res3["D1_D3_all200"]["rho"]), "n_cyclic": res3["D1_D3_all200"]["n_cyclic_rejected"]},
         "D1_D3_post_vacuous": {"admitted31": strata([p["rho_D1_D3_post_vacuous"] for p in per31]),
                                "all": strata([x for x in rho_post.values()]), "n_cyclic": res3["D1_D3_after_vacuous_nac_removal"]["n_cyclic_rejected"]},
         "any_of_31_unranked_under_D1_only": any(p["rho_D1_only"] is None for p in per31),
         "any_of_31_unranked_under_D1_D3": any(p["rho_D1_D3"] is None for p in per31),
         "n_of_31_changed_rho": sum(1 for p in per31 if p["rho_D1_only"] != p["rho_D1_D3"]),
         "seconds": [t1, t2, t3]}
(OUT / "scirep_followup_b_item3.json").write_text(json.dumps(item3, indent=2), encoding="utf-8")
print("item 3 done:", {k: item3[k] for k in ("D1_only", "D1_D3", "n_of_31_changed_rho")}, flush=True)

# ----------------------------------------------------------------------------- item 5
if os.environ.get("SKIP_ITEM5"):
    sys.exit(0)
cands = fresh_rules()
meta = [(r.name, r.content_hash(), cache[i]["source"]) for i, r in enumerate(cands)]
order = sorted(range(len(cands)), key=lambda i: (-(cands[i].confidence if cands[i].confidence is not None else -1),
                                                 cands[i].content_hash()))
vac = [i for i in order if certify.nac_is_vacuous(cands[i])]
rest = [i for i in order if i not in set(vac)]
t = time.time()
cert, log = certify.admit(cands, verbose=False)
secs = time.time() - t
assert len(log) == 200, len(log)
expected = [("vac", i) for i in vac] + [("rest", i) for i in rest]
rows = []
for (kind, i), (name, status, modality, detail) in zip(expected, log):
    assert cands[i].name == name, (cands[i].name, name)
    reason = detail.get("reason") if isinstance(detail, dict) and "reason" in detail else None
    rows.append({"name": name, "content_hash": meta[i][1], "source_file": meta[i][2], "status": status,
                 "reject_reason": reason, "rho": cands[i].rho, "confidence": cands[i].confidence,
                 "peer": (detail or {}).get("peer") if isinstance(detail, dict) else None,
                 "in_LIB_FULL_31": meta[i][1] in FULL})
c = Counter((r["status"], r["reject_reason"]) for r in rows)
counts = {"R1_failures": c[("reject:no-measure", "r1")], "vacuous_NAC": c[("reject:vacuous-nac", None)],
          "cycle_members": c[("reject:no-measure", "cycle")], "non_joinable_pairs": c[("reject:non-joinable-CP", None)],
          "cpa_nonterm": c[("reject:cpa-nonterm", None)], "budget_exceeded": c[("budget-exceeded", None)],
          "certified": c[("admit", None)], "total": len(rows)}
admitted_hashes = {r["content_hash"] for r in rows if r["status"] == "admit"}
item5 = {"counts": counts, "paper_claims": {"R1_failures": 152, "vacuous_NAC": 14, "cycle_members": 7,
                                           "non_joinable_pairs": 3, "certified": 24},
         "seconds": secs, "certified_names": [x.name for x in cert],
         "overlap_with_LIB_FULL_31": len(admitted_hashes & set(FULL)),
         "certified_not_in_LIB_FULL_31": len(admitted_hashes - set(FULL)),
         "LIB_FULL_31_not_certified": len(set(FULL) - admitted_hashes), "per_rule": rows}
(OUT / "scirep_followup_b_item5.json").write_text(json.dumps(item5, indent=2), encoding="utf-8")
print("item 5 done:", counts, f"{secs:.0f}s", flush=True)

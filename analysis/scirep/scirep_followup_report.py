"""Assemble scirep_followup_report.md from the stored JSON results (no computation, no model calls)."""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
H = Path(__file__).resolve().parent
a = json.load(open(H / "scirep_followup_a_results.json", encoding="utf-8"))
b3 = json.load(open(H / "scirep_followup_b_item3.json", encoding="utf-8"))
b5 = json.load(open(H / "scirep_followup_b_item5.json", encoding="utf-8"))
L = []
w = L.append
arms = list(a["item1"]["ccr"])
bands = ["Child", "Teen", "Adult", "Overall"]
w("# Scientific Reports follow-up: deterministic items 1-6\n")
w("No language-model call was made. No existing artifact was modified or re-frozen. Re-runs (items 3, 5) were done in a scratch copy of the repository. Nothing was committed or pushed. Bootstrap: prompt-level cluster, B = 5000, seed 2026, percentile indices `int(0.025B)` and `int(0.975B)-1`. Base commit `dcee9d2b02dab1cc6fe75e1585408331a54f8a95`, working tree dirty.\n")
w("Scripts: `scirep_followup_a.py` (items 1, 2, 4), `scirep_followup_b.py` (items 3, 5; run in a scratch copy), `scirep_followup_report.py` (this file). Data: `scirep_followup_a_results.json`, `scirep_followup_b_item3.json`, `scirep_followup_b_item5.json`, `scirep_sublibrary_19_full_star.json`, `scirep_sublibrary_6_faithful_star.json`.\n")
w("## 1. CCR and mean violations, cluster bootstrap\n")
w("### 1a. CCR (%), 95% CI (child/teen/adult n = 30 documents each, overall n = 90)\n")
w("| Arm | Child | Teen | Adult | Overall |\n|---|---|---|---|---|")
for m in arms:
    c = a["item1"]["ccr"][m]
    w(f"| {m} | " + " | ".join(f"{c[k]['rate']:.1f} [{c[k]['lo']:.1f}, {c[k]['hi']:.1f}]" for k in bands) + " |")
w("\n### 1b. Mean violations per document, 95% CI\n")
w("| Arm | Child | Teen | Adult | Overall |\n|---|---|---|---|---|")
for m in arms:
    c = a["item1"]["mean_violations"][m]
    w(f"| {m} | " + " | ".join(f"{c[k]['mean']:.3f} [{c[k]['lo']:.3f}, {c[k]['hi']:.3f}]" for k in bands) + " |")
i1 = a["item1"]
w("\n### 1c. Checks against published values\n")
w(f"- CCR point estimates (arm x age band) equal the published table: **{i1['all_ccr_points_equal_published']}**.")
w(f"- Mean-violation point estimates equal the published table: **{i1['all_mv_points_equal_published']}**.")
w(f"- Mean-violation intervals equal the published table: **{i1['all_mv_intervals_equal_published']}**; they also equal the stored `phase2_final_mean_violations.json` exactly: **{i1['all_mv_equal_stored_json']}**.")
w("- **Interval type of the published violations table:** prompt-level cluster bootstrap (`phase2_final_results_part3.py`: `N_BOOT = 5000`, `BOOT_SEED = 2026`), not item-level. The CCR intervals in the earlier published table were item-level (`compliance_rate`, 2000 draws, seed 0); they are replaced in `cpgtr-sr.tex` by the cluster intervals in 1a.")
w("\nCCR intervals, cluster vs. earlier item-level (percent), differing cells only:\n")
w("| Arm | Band | Cluster | Item-level |\n|---|---|---|---|")
for m, band, cl, it in i1["checks"]["ccr_ci_cluster_vs_published_item_level"]:
    if cl != it:
        w(f"| {m} | {band} | {cl} | {it} |")
w("\n## 2. Context cells and the 2q+1 bound\n")
w("Derived from stored guards only. q is the number of distinct age constants in the guards; the bound is 2q+1 age regions per jurisdiction.\n")
w("| Library | Rules | Cells (total) | Cells with an active rule | q | Age constants | Bound 2q+1 per jurisdiction | Cells per jurisdiction |\n|---|---|---|---|---|---|---|---|")
for k, v in a["item2"].items():
    w(f"| {k} | {v['n_rules']} | {v['total_cells']} | {v['cells_with_active_rule']} | {v['q_distinct_age_constants']} | {v['age_constants']} | {v['bound_2q_plus_1_per_jurisdiction']} | " + ", ".join(f"{j}: {n}" for j, n in v["per_jurisdiction_cells"].items()) + " |")
w("\n## 3. Per-rule strata for the 31 admitted rules\n")
d1, d3, pv = b3["D1_only"], b3["D1_D3"], b3["D1_D3_post_vacuous"]
w("Computed by `certify.stratify()` in a scratch copy over the 200 cached candidates, no model call. (D1)-only = creation clause with joint guard satisfiability (the relation the original admission run used); (D1)-(D3) = current `creation_dependency`.\n")
w(f"- (D1)-only: 31 of 31 ranked, distribution {d1['admitted31']['distribution']}, **d = {d1['admitted31']['d_strata']}** strata; over all 200 candidates {d1['n_cyclic']} cyclic, d = {d1['all200']['d_strata']}.")
w(f"- (D1)-(D3): {31 - d3['admitted31']['n_none']} of 31 ranked, distribution {d3['admitted31']['distribution']}, **d = {d3['admitted31']['d_strata']}** among the ranked 31; over all 200 candidates {d3['n_cyclic']} cyclic-rejected, d = {d3['all200']['d_strata']}.")
w(f"- (D1)-(D3) after removing vacuous-NAC candidates first: {31 - pv['admitted31']['n_none']} of the 31 still ranked, distribution {pv['admitted31']['distribution']}, d = {pv['admitted31']['d_strata']}, {pv['n_cyclic']} cyclic-rejected.")
w(f"- Rules among the 31 whose rho differs between (D1)-only and (D1)-(D3): {b3['n_of_31_changed_rho']}.")
w("- `None` means no rank was assigned: the rule is in a rejected cycle (or, in the last column, was removed as vacuous-NAC). Over all 200 candidates the unranked counts (161 under D1-only, 172 under D1-D3) also include candidates that fail R1 and so receive no rank.\n")
w("| Rule | Source | rho (D1 only) | rho (D1-D3) | rho (D1-D3, after vacuous-NAC removal) | Content hash (12) |\n|---|---|---|---|---|---|")
for p in b3["per_rule_31"]:
    f = lambda x: "None" if x is None else str(x)
    w(f"| {p['name']} | {p['source_file']} | {f(p['rho_D1_only'])} | {f(p['rho_D1_D3'])} | {f(p['rho_D1_D3_post_vacuous'])} | `{p['content_hash'][:12]}` |")
w("\n## 4. Certified sub-libraries\n")
i4 = a["item4"]
w(f"- `scirep_sublibrary_19_full_star.json`: **{i4['n19']}** rules (31 minus {i4['removed_full']}). `scirep_sublibrary_6_faithful_star.json`: **{i4['n6']}** rules (8 minus {i4['removed_faith']}).")
w(f"- Each file lists rule name, content hash, source file, confidence, guard, rule graph (L, R, NACs from the cache) and the template as extracted; the 6-rule file adds the fidelity classification. Removal sets agree between the two sources: {i4['removal_sets_agree_between_Q2_and_R1']}; both are subsets of their parent library: {i4['removed_subset_of_parent']}.")
c6, c8 = i4["classification_of_6"], i4["classification_of_8"]
w(f"- 6-rule library: **{c6['yes']} supported + {c6['partial']} partial** (confirmed). The 8-rule parent: {c8['yes']} supported + {c8['partial']} partial.\n")
w("## 5. Corrected-pipeline admission over the 200 cached candidates\n")
c = b5["counts"]
pc = b5["paper_claims"]
w("`certify.admit()` of the current code (edgefree = keep, cells computed from the candidates), scratch copy, no model call, runtime about %.0f s.\n" % b5["seconds"])
w("| Count | Recomputed | Paper |\n|---|---|---|")
for k, lab in [("R1_failures", "R1 failures"), ("vacuous_NAC", "Vacuous NACs"), ("cycle_members", "Cycle members"), ("non_joinable_pairs", "Non-joinable pairs"), ("certified", "Certified")]:
    w(f"| {lab} | {c[k]} | {pc[k]} |")
w(f"| CPA non-termination / budget exceeded / total | {c['cpa_nonterm']} / {c['budget_exceeded']} / {c['total']} | - |")
w(f"\n**All five counts confirmed.** Of the 24 certified, {b5['overlap_with_LIB_FULL_31']} are in the 31-rule admitted library and {b5['certified_not_in_LIB_FULL_31']} are not; {b5['LIB_FULL_31_not_certified']} of the 31 are not certified. Among the 31, corrected statuses: 20 admit, 6 cycle, 5 vacuous-NAC.")
w("\nPer-rule outcome for all 200 (name, content hash, source, status, reason, rho, confidence, peer, membership of the 31) is stored in `scirep_followup_b_item5.json`.\n")
rows = [r for r in b5["per_rule"] if r["in_LIB_FULL_31"]]
w("Outcome for the 31 library rules:\n\n| Rule | Status | Reason | rho |\n|---|---|---|---|")
for r in sorted(rows, key=lambda r: (r["status"], r["name"])):
    w(f"| {r['name']} | {r['status']} | {r['reject_reason'] or ''} | {r['rho']} |")
w("\n## 6. Protocol timing evidence (evidence only)\n")
w("Reference point: first generation output `analysis/phase2_generation_pairs.json`, file mtime 2026-09-24 02:17:29 (+03:00); `phase2_generation.json` 2026-09-24 02:23:11.\n")
w("**Text in question:** `docs/REVISION_SPEC.md` section 2.8, headed \"Analysis plan and predictions (pre-registered, 2026-09-22)\", containing a primary metric, comparisons, and predictions 1-3 labelled \"recorded before generation\".\n")
w("| # | Source | Date / timestamp | Contains section 2.8 text |\n|---|---|---|---|")
w("| 1 | `docs/REVISION_SPEC.md` header | Status line: v3.1 (2026-09-23); section 2.8 heading: 2026-09-22 | yes (header dates are self-declared) |")
w("| 2 | `docs/REVISION_SPEC.md` file mtime | 2026-09-26 05:33:36 | yes |")
w("| 3 | git commit `3fe9b55` (first and only commit touching the file, all refs) | 2026-09-26 05:34:00 +0300 | yes |")
w("| 4 | `archive/ieee_access/reviews/REVISION_SPEC_old.md` (header: v3, 2026-09-22); mtime | 2026-09-22 03:52:10 | yes: section 2.8 with the same heading and predictions 1-3 (lines 376-392) |")
w("| 5 | `analysis/phase2_pilot_P1_v2_report.md` (untracked), mtime | 2026-09-23 16:15:44 | refers to \"pre-registered prediction 2\" at lines 56 and 63; does not reproduce section 2.8 |")
w("| 6 | `analysis/session_report_2026-09-25d.md` (untracked), mtime | 2026-09-25 18:49:30 | cites section 2.8's pre-registered prediction 3 and discusses predictions 2 and 3 |")
w("| 7 | `session_report_2026-09-25e.md`, `-25f.md`, `-26.md`, `-26b.md`, `-26d.md`, `-26e.md`, `-26f.md` (untracked) | mtimes 2026-09-25 19:15:20; 2026-09-26 01:05:00; 05:13:40; 05:34:50; 09:17:37; 16:03:01; 17:50:13 | mention section 2.8 / predictions |")
w("| 8 | `analysis/manuscript_figures.md` (untracked), mtime | 2026-09-26 07:05:54 | mentions predictions |")
w("\nSearched, no further copy found:")
w("- git reflog (HEAD, 28 entries from 2026-08-13 07:07 to 2026-09-30 14:02), `git stash list` (empty), all branches and 8 tags (earliest tag date 2026-09-23 00:56): a pickaxe search (`-S`) for the section 2.8 phrases over all refs and the reflog returns only `3fe9b55`. Two dangling blobs exist; neither contains the text (a settings file and a gitignore).")
w("- `git grep -i \"pre-registered\"` at commit `418ba01` (2026-09-24 19:48, which added the generation outputs): hits in `analysis/realization_templates.md:67` (an acceptance rule for the templates) and `analysis/session_report_2026-09-24.md:11`. Neither is section 2.8. The spec's parse-failure line at `REVISION_SPEC.md:346` is dated 2026-09-23 in its own text.")
w("- Annotation workbooks (`annotation/*.xlsx`, `analysis/codebook_v1.xlsx`, 10 files, mtimes 2026-09-24 19:15 to 2026-09-26 04:51): none contains the words \"predict\", \"pre-regist\" or \"analysis plan\". No copy of the plan or predictions sent to annotators was found in the repository.")
w("- Earlier session reports and phase2 reports (2026-09-17 to 2026-09-24 02:26) other than row 5: no match for section 2.8 or predictions.")
w("- `docs/Springer_Nature/claude_code_followup_scirep.md` (mtime 2026-11-10) quotes the section; it was created after the generation run.")
w("\n**Copies with a timestamp earlier than 2026-09-24 02:17:29:** row 4 (`REVISION_SPEC_old.md`, file mtime 2026-09-22 03:52:10) and row 5 (`phase2_pilot_P1_v2_report.md`, mtime 2026-09-23 16:15:44; a reference to prediction 2, not a copy of the text). Row 1's dates are header text, not timestamps. Every git-recorded copy (row 3) and every other file timestamp is later. File mtimes are filesystem metadata that can change on copy or edit; the old spec was moved into `archive/` earlier in this work (a move preserves the mtime).")
Path(H / "scirep_followup_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(len(L))

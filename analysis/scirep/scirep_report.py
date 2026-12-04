"""Assemble analysis/scirep/scirep_metrics_report.md from scirep_metrics_results.json and
scirep_inventory.json (plus the fixed reproduction-check values).  Pure formatting: no new
computation, no repository access except `git rev-parse` for the commit hash.

Run:  python analysis/scirep/scirep_report.py
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
R = json.loads((HERE / "scirep_metrics_results.json").read_text(encoding="utf-8"))
I = json.loads((HERE / "scirep_inventory.json").read_text(encoding="utf-8"))
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
dirty = len(subprocess.run(["git", "status", "--short"], cwd=REPO, capture_output=True, text=True).stdout.splitlines())

ARMS = ["Unconstrained", "Few-Shot Prompted", "Constitutional AI (RLAIF)", "CP-GTR-Detect", "CP-GTR", "CP-GTR-Ungated"]
NAME = {"Unconstrained": "Unconstrained LLM", "Few-Shot Prompted": "Few-shot prompted LLM",
        "Constitutional AI (RLAIF)": "Critique-and-revise (CAI-style)", "CP-GTR-Detect": "CP-GTR-Detect",
        "CP-GTR": "CP-GTR", "CP-GTR-Ungated": "CP-GTR-Unreviewed"}
SC = ["Child (9)", "Teen (15)", "Adult (21)", "Overall (n=90)"]
CL = R["code_lists"]


def cell(x):
    return f"{x['rate']:.1f} [{x['lo']:.1f}, {x['hi']:.1f}]"


def pct(s):
    if s["value"] is None:
        return "n/a (0/0)"
    lo, hi = s["ci"]
    return f"{100*s['value']:.1f}% ({s['k']}/{s['n']}) [{100*lo:.1f}, {100*hi:.1f}]"


L = []
w = L.append
w("# Scientific Reports revision: restricted CCR and flag predictive values, plus repository inventory\n")
w(f"*Working tree:* `{REPO}` at git commit **`{commit}`** (branch `fix/complete-certification`; "
  f"the tree is dirty, with {dirty} modified or untracked paths, so the commit hash alone does not pin the inputs. "
  "The inputs used are the stored artifacts named below, none of which was modified or regenerated).\n")
w("*Nothing in this report called a language model or re-ran generation, parsing, repair or admission. "
  "Nothing was committed or pushed.*\n")

# ------------------------------------------------------------------ reproduction
w("## 0. Reproduction check (gate)\n")
w("I ran `analysis/phase2_final_results.py` and `analysis/phase2_final_results_part2.py` in a scratch copy of the repository "
  "(they overwrite their own output files, which the ground rules forbid doing in place). "
  "Part 2 builds a model-client object via `assert_config()` but makes no model call; a dummy key was supplied. "
  "Every regenerated output (`phase2_final_labels`, `phase2_final_ccr`, `phase2_final_ccr_6arm`, "
  "`phase2_final_per_code_breakdown_6arm`, `phase2_final_false_negative_rate`, `phase2_final_bootstrap_comparisons`, "
  "`phase2_final_ccr_per_aj`, `phase2_coverage_map`, `phase2_taskA_kappa`) is **byte-identical** to the stored file.\n")
c6 = json.loads((REPO / "analysis" / "phase2_final_ccr_6arm.json").read_text(encoding="utf-8"))
fn = json.loads((REPO / "analysis" / "phase2_final_false_negative_rate.json").read_text(encoding="utf-8"))
chk = [
    ("CP-GTR child / teen / adult", "3.3 / 53.3 / 73.3",
     f"{c6['CP-GTR']['Child']['rate_pct']:.1f} / {c6['CP-GTR']['Teen']['rate_pct']:.1f} / {c6['CP-GTR']['Adult']['rate_pct']:.1f}"),
    ("Unconstrained child / teen / adult", "6.7 / 53.3 / 73.3",
     f"{c6['Unconstrained']['Child']['rate_pct']:.1f} / {c6['Unconstrained']['Teen']['rate_pct']:.1f} / {c6['Unconstrained']['Adult']['rate_pct']:.1f}"),
    ("CP-GTR flagged", "18.9%", f"{R['meta']['flag_counts']['CP-GTR']}/90 = {100*R['meta']['flag_counts']['CP-GTR']/90:.1f}%"),
    ("Emitted CP-GTR documents with an annotated violation", "44 of 73", f"{fn['n_false_negative']} of {fn['n_system_passed']}"),
    ("...of which on a code the deployed library targets", "7", f"{fn['split_a_targeted']['n']}"),
]
w("| Quantity | Published | Reproduced |\n|---|---|---|")
for a, b, c in chk:
    w(f"| {a} | {b} | {c} |")
w("\nAll values reproduce; the gate is passed. Also confirmed from the stored pairs: every CP-GTR and CP-GTR-Unreviewed "
  "document the round-trip check withheld (17 and 40 of 90) carries exactly the unconstrained draft as its text, so "
  "scoring the stored document scores it as its unrepaired draft. CP-GTR-Detect flags 30 of 90.\n")

# ------------------------------------------------------------------ method notes
w("## 1. Method, and points where the stored scripts differ from the paper's wording\n")
w(f"* **Bootstrap used here:** prompt-level cluster bootstrap over the 10 prompts, percentile 95% interval "
  f"(index `int(0.025·B)` and `int(0.975·B)−1` of the sorted draws), **B = {R['meta']['n_boot']} resamples, seed = 2026**. "
  "This is the bootstrap of `phase2_final_results_part2.py`, the script that produces the paper's paired comparisons; "
  "the same resampled prompt set is used for both arms of a paired comparison. "
  "Holm correction is applied within the family of five comparisons of CP-GTR against each other arm, separately for each "
  "scope (overall and each age band), as the paper does; the two requested comparisons are extracted from those families.")
w("* **Discrepancy to resolve before submission.** The per-cell intervals in the paper's CCR table "
  "(`compliance_rate()` in `cpgtr/eval_compliance.py`) resample the *30 pooled documents of a cell* (item-level, "
  "2,000 resamples, seed 0), although the table caption says \"resampling prompts\". The intervals below "
  "resample prompts, so they differ from the published ones even for the unrestricted table (compare the "
  "\"Full\" reference block in section 3: e.g. unconstrained, adult, published 56.7–86.7, cluster 66.7–83.3). "
  "Point estimates are unaffected. Either the caption or the table needs changing.")
w("* **Arm names.** The paper's *critique-and-revise* arm is `Constitutional AI (RLAIF)` and *CP-GTR-Unreviewed* is "
  "`CP-GTR-Ungated` (the 31-rule library) in the code and stored files.")
w("* **Scoring** is the paper's: adjudicated labels (`analysis/phase2_final_labels.json`: majority vote on the 82-unit "
  "three-rater overlap, primary annotator on the other 271 units, v3 wording for `US_RETENTION`), propagated to documents "
  "by `phase2_harness.propagate_labels`.\n")

# ------------------------------------------------------------------ code lists
w("## 2. Code lists and their derivation\n")
w("### 2.1 Restriction A: type-graph-addressable\n")
w("The type graph (`cpgtr/extract.py`) has node types `" + "`, `".join(sorted(
    ["DataSubject", "ConsentProcess", "DataProcessing", "ParentalConsent", "Withdrawal", "Operator", "ThirdParty",
     "RetentionClause", "DurationIndefinite", "DurationBounded"])) + "` and edge types `" + "`, `".join(
    ["subjectOf", "grants", "requires", "permits", "sellsTo", "hasDuration"]) + "`. "
  "A code is addressable iff every construct its violation condition needs is in that vocabulary.\n")
w("| Code | Construct needed | Missing from the type graph | Addressable |\n|---|---|---|---|")
for r in CL["representability"]:
    w(f"| `{r['code']}` | {', '.join(r['needs'])} | {', '.join(r['missing']) or 'none'} | {'yes' if r['representable'] else '**no**'} |")
w(f"\n**A drops:** `{'`, `'.join(CL['A_drop'])}`. **This matches your expectation.** "
  "The codebook states these two as \"a non-essential setting / geolocation collection is switched on by default\", "
  "which needs a node or edge for a setting or default state (and, for the second, location data); the type graph has "
  "neither. The determination is a reading of the codebook's marking criteria against the vocabulary, not something the "
  "files record mechanically; it agrees with the `CODE_TOPIC = None` entries in `phase2_final_results_part2.py` and with "
  "`analysis/manuscript_figures.md`. A keeps nine codes: " + ", ".join(f"`{c}`" for c in CL["A_keep"]) + ".\n")
w("### 2.2 Restriction B: reachable in the evaluated grid\n")
w("Evaluated grid: ages {9, 15, 21} × jurisdictions {US, EU, UK} (the nine cells of `cpgtr.admit.CONTEXTS`). "
  "A deployed rule *reaches* a code iff (i) its topic matches the code's topic, classified from the rule's template text as in "
  "`phase2_final_results_part2.py`, and (ii) its context guard φ is true in at least one grid cell in which the code applies. "
  "The result was cross-checked against the stored `analysis/phase2_coverage_map.json` and agrees exactly.\n")
w("Deployed library `LIB-FAITHFUL-P-v2` (8 rules), guards evaluated on the grid:\n")
w("| Rule | Source | Topic | Guard true in cells |\n|---|---|---|---|")
for r in CL["deployed_rules"]:
    cells = ", ".join(f"({a},{j})" for a, j in r["active_cells"]) or "none (CCPA/California-specific guard; the grid does not sample it)"
    w(f"| `{r['rule']}` | {r['source']} | {r['topic'] or '-'} | {cells} |")
w("\nPer code:\n")
w("| Code | Cells where the code applies | Same-topic deployed rules and where their guard is true | Reachable |\n|---|---|---|---|")
for b in CL["reachability"]:
    ap = ", ".join(f"({a},{j})" for a, j in b["applicable_cells"])
    if b["status"] if "status" in b else False:
        w(f"| `{b['code']}` | {ap} | - | dropped in A |")
        continue
    reach = "; ".join(f"`{x['rule']}` ∩ = {', '.join(f'({a},{j})' for a, j in x['overlap'])}" for x in b["reaching_rules"])
    near = "; ".join(f"`{x['rule']}` active only in {', '.join(f'({a},{j})' for a, j in x['active_cells']) or 'no cell'}"
                     for x in b["same_topic_rules_not_active_where_code_applies"])
    desc = "; ".join(x for x in (reach, ("not overlapping: " + near) if near else "") if x)
    w(f"| `{b['code']}` | {ap} | {desc or 'no same-topic rule'} | {'yes' if b['reachable'] else '**no**'} |")
w(f"\n**B drops:** `{'`, `'.join(CL['B_drop'])}` (the two A codes plus five more). "
  f"**B keeps:** `{'`, `'.join(CL['B_keep'])}`.\n")
w("**This differs from your expectation.** `US_SALE_MINOR` is dropped as you expected: the CCPA-sourced rules are guarded by "
  "the California value (guard true in no grid cell), and the one same-topic rule that is active (`Provision1`, UK AADC) "
  "is active only in UK cells while the code applies only in US cells. But B also drops `EU_PARENTAL_CONSENT`, "
  "`EU_WITHDRAWAL`, `EU_RETENTION` and `UK_PARENTAL_CONSENT`, not only the two EU codes you suspected: **no rule of the "
  "deployed library is active in any EU cell, and the only parental-consent rules are active only in US cells**, so "
  "under the evaluated grid the library can reach only the three US codes. B is therefore a US-only restriction plus "
  "`OVER_REQUIREMENT`. Caveats: (a) topic matching is keyword-based on the rule's template, so `US_PARENT_REVIEW` counts as reached by "
  "the parental-consent rules (a rule requiring consent does not obviously implement the parent's right to review or "
  "delete); this is the same classification the paper's coverage map and its 7-of-73 count use, so I kept it, but it "
  "is the generous reading; (b) the sampled corpus has no EU-sourced rule among the eight, as you anticipated.\n")

# ------------------------------------------------------------------ Task 1
w("## 3. Task 1: Contextual Compliance Rate under the restrictions\n")
w("A document is compliant under a restriction when it has zero adjudicated violations among the codes that remain "
  "(and apply to its context). `OVER_REQUIREMENT` is kept in both. Cells: CCR % [95% cluster-bootstrap interval]; "
  "n = 30 per age cell, n = 90 overall; jurisdictions pooled.\n")
for rn in ["A: type-graph-addressable", "B: reachable in evaluated grid", "Full (all 11 codes; reference)"]:
    w(f"### {rn}\n")
    w("| Arm | " + " | ".join(SC) + " |\n|---|" + "---|" * len(SC))
    for a in ARMS:
        w(f"| {NAME[a]} | " + " | ".join(cell(R["task1"][rn][a][s]) for s in SC) + " |")
    w("")
w("The \"Full\" block reproduces the paper's point estimates with cluster intervals (see the discrepancy note in section 1).\n")
w("### Paired differences, CP-GTR minus comparator (percentage points)\n")
w("Cluster bootstrap over prompts (B = 5,000, seed 2026), two-sided bootstrap p-value, Holm-adjusted within the family "
  "of five comparisons per scope. Positive favours CP-GTR.\n")
for rn in ["A: type-graph-addressable", "B: reachable in evaluated grid", "Full (all 11 codes; reference)"]:
    w(f"**{rn}**\n")
    w("| Scope | Comparator | Diff [95% CI] | p | p (Holm) |\n|---|---|---|---|---|")
    for s in ["Overall (n=90)", "Child (9)", "Teen (15)", "Adult (21)"]:
        for f in R["task1_paired"][rn][s]:
            if f["other"] in ("Unconstrained", "Constitutional AI (RLAIF)"):
                w(f"| {s} | {NAME[f['other']]} | {f['diff']:+.1f} [{f['ci'][0]:+.1f}, {f['ci'][1]:+.1f}] | {f['p']:.4f} | {f['p_holm']:.4f} |")
    w("")
w("Reading: restricting to what the library can reach does not rescue the comparison with the unconstrained draft "
  "(difference 0 or slightly negative everywhere), and under A the critique-and-revise baseline is still significantly better "
  "overall. Under B the difference to critique-and-revise vanishes overall (+1.1) because on a US-only code set "
  "both arms are near ceiling (≈88–89%), but it is mixed by band (child −13.3, teen +16.7), none significant after Holm. "
  "B is a very narrow estimand (four codes, and only the 10 documents at age 9 / US have any applicable code besides "
  "`OVER_REQUIREMENT`), and with 10 prompts the intervals are wide and degenerate (zero-width) "
  "where every prompt behaves alike.\n")

# ------------------------------------------------------------------ Task 2
w("## 4. Task 2: how well the flag and the round-trip outcome predict annotated violations\n")
w("Prediction \"violation\" = flag raised (document withheld by the round-trip check; for Detect, draft flagged). "
  "Truth = scored document (for Detect: the unconstrained draft) has ≥1 adjudicated violation (all 11 codes, including "
  "`OVER_REQUIREMENT`), or, in the restricted version, ≥1 adjudicated violation of a code the deployed library targets: "
  "`" + "`, `".join(CL["targeted_deployed"]) + "` (the set whose false-negative split gives the paper's 7 of 73). "
  "Intervals are Wilson 95%; each statistic shows percentage (k/n) [interval].\n")


def block(title, c, note=""):
    w(f"**{title}**{(' ' + note) if note else ''}\n")
    w("| | Truth: violation | Truth: none |\n|---|---|---|")
    w(f"| **Flagged** | TP = {c['TP']} | FP = {c['FP']} |")
    w(f"| **Not flagged** | FN = {c['FN']} | TN = {c['TN']} |\n")
    w("| Precision (TP/(TP+FP)) | Recall (TP/(TP+FN)) | Specificity (TN/(TN+FP)) | NPV (TN/(TN+FN)) |\n|---|---|---|---|")
    w(f"| {pct(c['precision'])} | {pct(c['recall'])} | {pct(c['specificity'])} | {pct(c['npv'])} |\n")


T2 = R["task2"]
block("CP-GTR (90 documents), flag = withheld by the round-trip check, truth = any violation", T2["CP-GTR"]["overall"])
block("CP-GTR, truth restricted to deployed-library codes", T2["CP-GTR"]["targeted"])
block("CP-GTR-Unreviewed (90 documents), flag = withheld, truth = any violation", T2["CP-GTR-Unreviewed"]["overall"])
block("CP-GTR-Unreviewed, truth restricted to the codes its own (31-rule) library targets",
      T2["CP-GTR-Unreviewed"]["targeted"],
      f"(codes: `{'`, `'.join(T2['CP-GTR-Unreviewed']['targeted_codes'])}`)")
block("CP-GTR-Unreviewed, truth restricted to the deployed (8-rule) library's codes, for comparability with CP-GTR",
      T2["CP-GTR-Unreviewed"]["targeted_same_codes_as_deployed"])
block("CP-GTR-Detect (90 documents), flag = detector flagged the draft, truth = unconstrained draft has any violation",
      T2["CP-GTR-Detect"]["overall"])
block("CP-GTR-Detect, truth restricted to deployed-library codes", T2["CP-GTR-Detect"]["targeted"])
w("For CP-GTR-Unreviewed the task text does not say which library's codes the restriction uses. I report its own library's "
  "targeted codes as the primary restricted truth (that is the library it deploys) and the eight-rule library's codes as a "
  "comparability row.\n")

w("### What a deployer may conclude from an unflagged CP-GTR document\n")
o, t = T2["CP-GTR"]["overall"], T2["CP-GTR"]["targeted"]
w(f"* **Overall:** a CP-GTR document that is not withheld is not evidence of compliance: {o['FN']} of the {o['n_unflagged']} "
  f"unflagged documents ({100*o['FN']/o['n_unflagged']:.1f}%) still contain at least one annotated violation, i.e. NPV = "
  f"{pct(o['npv'])}, fewer than half of them are free of annotated violations.")
w(f"* **Targeted codes:** for the codes the deployed library targets, {t['TN']} of {t['n_unflagged']} unflagged documents "
  f"({100*t['TN']/t['n_unflagged']:.1f}%) are free of such violations (NPV = {pct(t['npv'])}), so an unflagged document is "
  f"probably but not reliably clean on those codes: about 1 in {round(t['n_unflagged']/t['FN'])} still violates one "
  f"({t['FN']} of {t['n_unflagged']}), and the interval's lower end reaches {100*t['npv']['ci'][0]:.0f}%.\n")
w("Context for the sentences: the flag has low recall for violations of any kind "
  f"({pct(o['recall'])}) and precision of {pct(o['precision'])}. These are statements about this 90-document evaluation "
  "(10 prompts, so documents are clustered); the Wilson intervals treat the 90 documents as independent and are therefore "
  "narrower than a cluster-aware interval would be.\n")

# ------------------------------------------------------------------ Task 3
w("## 5. Task 3: inventory of `github.com/AMahfodh/CP-GTR` for the Data availability statement\n")
pubhead = I["public_head"]
w(f"Remote default branch `main`, HEAD **`{pubhead[:7]}`** (`git ls-remote`: `{pubhead}`), inspected from a fresh bare clone with "
  f"`git ls-tree -r`: {I['n_public_files']} tracked files. Public history, newest first: "
  + "; ".join(f"`{l.split('|')[0]}` {l.split('|')[1]}" for l in I["public_log"][:6])
  + f"; … `{I['public_log'][-1].split('|')[0]}` {I['public_log'][-1].split('|')[1]} (first upload). "
  "The public README states that statutory texts, benchmark data, cached model outputs and human annotations are not distributed.\n")
P = I["public_items"]


def pc(path):
    a = P[path]["added"]
    return f"`{path}` (`{a[0]}`, {a[1]})" if a else f"`{path}` absent"


w("| # | Item | Public status | Public path(s) and adding commit | Local copy (path, size) | Anything not to publish? |\n|---|---|---|---|---|---|")
w("| 1 | 31-rule library; 8-rule `LIB-FAITHFUL-P-v2`; 19- and 6-rule certified sub-libraries | **absent** | none. Code that builds the 8-rule and 18-rule libraries is public (`analysis/phase2_build_faithful_p_v2.py`, `analysis/phase2_build_lib_full_v2.py`, `78478b8`, 2026-10-03). The sub-library scripts `analysis/verify/verify_Q2.py`, `verify_R1.py` are public (`78478b8`) but need the cache, which is not. | `analysis/phase2_library.json` (47,851 B, locally tracked): holds `LIB-FULL` (31), `LIB-FAITHFUL-P-v2` (8), also `LIB-GUARDED` (18), `LIB-FAITHFUL` (6), `LIB-FAITHFUL-P` (13), `LIB-FULL-v2` (18), each as name + content hash + cache hash + source file, **not** full rule graphs. `analysis/_libs.json` (1,344 B) lists hashes. The 19- and 6-rule sub-libraries are stored nowhere as a file: they are defined procedurally in `verify_Q2.py`/`verify_R1.py` (each library minus never-fired rules); I did not run them. | The file names a reviewing expert in its `membership_source` text (7 lines). Redact before release. Full rule graphs would need `cache/canonical_extraction_cache.jsonl` (127 KB, statutory spans, see item 3). |")
w("| 2 | Admission rejection log, per-rule ranks, certification records | **absent** (public `results.json`, `b60c985` 2026-08-13, 9,626 B, is the older pre-revision run; its `table7a` rows have no per-step admit/reject trace) | code only: `cpgtr/certify.py`, `cpgtr/admit.py`, `cpgtr/cpa.py`, `cpgtr/context.py` (`b60c985`, 2026-08-13) | **partial locally.** Aggregate rejection counts per configuration: `analysis/phase1_results.json` (335,796 B). Per-configuration traces: `results.json` (21,116 B, `table7a` `progress_trace`), `analysis/phase2_table8_recomputed.json` (54,989 B), `cache/refinement_run_log.json` (30,876 B). **No file stores per-rule ranks (ρ) or a per-rule certification record**, and none was produced by the 31-rule admission run in that form; the corrected-pipeline re-run (24 certified of 200) is not stored as an artifact I could find. | No personal data. Regenerating ranks would mean re-running admission (not done). |")
w("| 3 | The 540 scored documents and the cached model outputs behind them | **absent** | none | `analysis/phase2_generation_pairs.json` (1,416,311 B: 90 pairs × 6 arms, flags, rules fired; locally tracked); `analysis/phase2_generation.json` (1,637,697 B); `cache/canonical_extraction_cache.jsonl` (126,755 B) and `cache/real_extraction_cache.jsonl` (150,962 B) hold extraction outputs; `logs/llm_calls.jsonl` (14.7 MB, every prompt and response) | Generated policy text: no names or keys found by scan. The extraction caches quote statutory spans (third-party text; same concern as `provisions.json` below). `logs/llm_calls.jsonl` is the raw call log: do not publish without review. |")
w("| 4 | Human annotation labels; anonymised? | **absent**; and **the annotators' names are in the public code** | none. Name hits in public files (path:line only): "
  + "; ".join(f"`{p}`: {', '.join(map(str, l))}" for p, l in I["public_name_hits_path_to_lines"].items())
  + ". They are workbook file names hard-coded in `analysis/phase2_final_results.py` and titled references in comments and strings (e.g. \"Prof. …\"). No public path contains a name. | `analysis/phase2_final_labels.json` (128,027 B): adjudicated labels per unit (U000–U352) × code, no names, so it is anonymous in content. Per-annotator labels are in `annotation/annotator_*_filled_*.xlsx` (four workbooks, 45–207 KB) and `analysis/phase2_taskA_kappa.json` (8,975 B; annotator names as keys, 36 lines). | **Yes.** The workbooks carry annotator names in the file names and in the workbook author fields (`creator`, `lastModifiedBy`) and in cell content. Publish only the adjudicated labels, after confirming consent, and scrub the 10 public scripts (93 lines; the per-file lists above come from a case-sensitive search and miss upper- and lower-case identifiers such as variable names, which a case-insensitive count of the same files puts at 93) if anonymity is intended. |")
w("| 5 | Final codebook; corrected-codebook record | **absent** (`schema/` public has only `attach.yaml` and `equivalences.yaml`, `5f15340` 2026-10-02) | the pilot codebook `docs/pilot/codebook.md` (`d8e61de` 2026-10-02) is a different, earlier codebook. The builder `analysis/phase2_build_codebook_v3.py` is public (`78478b8`). | `schema/codebook_v2.json` (10,276 B, used for the labels), `schema/codebook_v3.json` (13,489 B, the corrected `US_RETENTION` wording and its record), `schema/codebook_v1.json` (8,301 B) | Names a reviewing expert in 3 / 5 / 1 lines respectively (v2 / v3 / v1). Redact. |")
w("| 6 | Fidelity review verdicts for the 31 rules | **absent** | builder scripts only (`analysis/phase2_build_guard_verification_workbook.py`, `phase2_taskN_build_recheck.py`, `78478b8`) | `analysis/fidelity_audit.csv` (22,017 B) and `analysis/fidelity_recheck.csv` (8,896 B) (first pass and re-check); expert-filled versions `docs/fidelity_audit_<expert>_filled2.csv` (25,170 B), `docs/fidelity_recheck_filled__<expert>.xlsx` (15,100 B), `annotation/guard_verification_workbook_filled_by<expert>.xlsx` (18,168 B), notes `analysis/_<expert>_guard_notes_full.txt` (6,615 B) (file names masked here; the real names contain the reviewer's name), summary `analysis/fidelity_analysis.md` (8,135 B) | The filled files are named after the reviewing expert and carry author metadata. Publish verdicts as an anonymised table (rule hash, supported_by_span, guard_correct). |")
rs = I["protocol_local_added"]["docs/REVISION_SPEC.md"]
mt = I["local_mtimes"]
w(f"| 7 | Written analysis protocol stated before evaluation, earliest commit | **absent as a protocol**. Closest public: `docs/phase2_prompts_v1.md` (`302fcbc`, 2026-10-03, 5,980 B: the frozen generation prompts only) | `docs/phase2_prompts_v1.md` | `docs/REVISION_SPEC.md` (33,904 B, header \"v3.1 (2026-09-23)\"; locally tracked; earliest commit **`{rs[0]}`, {rs[1]}**, whose message says \"pre-register then withdraw CP-GTR-Guarded/CP-GTR-over-RLAIF\"). Also `analysis/phase2_gate.md`, `phase2_config.md`, `phase2_harness.md` (untracked; no commit). | **Timing caveat:** the generation outputs' file times are {mt.get('analysis/phase2_generation_pairs.json','?')} and the adjudicated labels' {mt.get('analysis/phase2_final_labels.json','?')}, while the earliest commit containing the spec is {rs[1]}, so git history alone does not show the protocol preceded the evaluation; the spec's own date (2026-09-23) and the file times do. `REVISION_SPEC.md` names the annotators (16 lines): redact. I assumed `REVISION_SPEC.md` is the protocol you mean; please confirm. |")
w("| 8 | Seeded fixtures and per-fixture log of the mechanism-validation experiment | **partial** | fixtures: `cpgtr/library.py` (`b60c985`, 2026-08-13: `r_BAD`, `r_RET_BAD`, `r_FLIP1`, `r_FLIP2`), `corpus/holdout_hosts_mechanism_probe.json` (`b60c985`, 3,307 B). The public `results.json` predates the revision and has no per-fixture trace (`progress_trace` absent). | `results.json` (21,116 B) `table7a`: per-configuration `progress_trace` (admit / reject:non-joinable-CP / reject:no-measure per fixture) and `repair_per_host`. `cpgtr/library.py` (7,907 B) and the probe file are locally tracked. | None found. Publishing the current `results.json` would close the gap, after checking its `meta` (provider/model) fields. |")
w("| 9 | Code for synthesis, certification, evaluation, and the Task 1 and 2 analyses | **partial** | synthesis `cpgtr/extract.py`, `cpgtr/refine.py`; certification `cpgtr/certify.py`, `admit.py`, `cpa.py`, `context.py`, `rules.py`; evaluation `cpgtr/eval_*.py`, `analysis/phase2_final_results.py` + `_part2` + `_part3`, `analysis/phase2_harness.py` (mostly `b60c985` 2026-08-13 and `78478b8` 2026-10-03). **Task 1 and 2 analyses: absent.** I compared five files (`cpgtr/certify.py`, `cpa.py`, `rules.py`, `admit.py`, `analysis/phase2_final_results.py`) byte-for-byte (line endings ignored) with the local working tree and they are identical, so the public code matches the working tree (which includes the uncommitted (D2)/(D3) changes); the other files were not compared. | the Task 1–3 scripts of this report: `analysis/scirep/scirep_metrics.py`, `scirep_inventory.py`, `scirep_report.py` (new, untracked) | The new scripts hard-code the public URL only. `analysis/phase2_final_results.py` reads annotator-named workbook paths (see item 4). |")
lic = P["LICENSE"]["added"]
w(f"| 10 | Licence file | **present** | `LICENSE` (1,076 B; `{lic[0]}`, {lic[1]}) | `LICENSE` (1,076 B, **untracked locally**) | None. |")
w("")
w("Other findings from the scan of the public tree:\n")
w(f"* **`corpus/provisions.json` (663,307 B, `b60c985`, 2026-08-13) is public**, although the local `.gitignore` excludes it as third-party "
  "statutory text and the manuscript's Code and Data Availability section says raw statutory texts are redistributed only by "
  "reference. The README also says statutory texts are not distributed. Resolve the contradiction (remove it from the "
  "history or change the statement; US federal and California texts are generally reusable, but GDPR, UK AADC and UN CRC terms differ "
  "and should be checked).")
w("* No API key or secret-like string appears in any public file; `.env` exists locally (397 B, contains API-key lines; contents not read into this report) and is correctly git-ignored.")
w("* The public tree has no `schema/codebook_*`, `analysis/*.json`, `annotation/`, `cache/` or `logs/`, consistent with the README.")
w("* Public `results.json` is the 2026-08-12 real run (Cerebras `gpt-oss-120b`), not the revision's results.\n")

# ------------------------------------------------------------------ reproducibility
w("## 6. Reproducibility\n")
w(f"* **Seed / resamples:** seed **2026**, **5,000** cluster-bootstrap resamples of the 10 prompts, percentile 95% intervals, "
  "Holm over 5 comparisons per scope. Wilson intervals use z = 1.959963985. (The paper's per-cell CIs use `compliance_rate()`: "
  "2,000 item-level resamples, seed 0; not used here, see section 1.)")
w(f"* **Git commit of the working tree:** `{commit}` (dirty, {dirty} paths). Public remote HEAD inspected: `{pubhead}`.")
w("* **Scripts (all new, under `analysis/scirep/`):** `scirep_metrics.py` (Tasks 1–2, writes `scirep_metrics_results.json`), "
  "`scirep_inventory.py` (Task 3, writes `scirep_inventory.json`; clones the public repo into a temporary directory), "
  "`scirep_report.py` (this report). Existing scripts run for the reproduction gate, in a scratch copy only: "
  "`analysis/phase2_final_results.py`, `analysis/phase2_final_results_part2.py`.")
w("* **Stored inputs, read only:** `analysis/phase2_final_labels.json`, `analysis/phase2_generation_pairs.json`, "
  "`analysis/phase2_blind_annotation_sheet.csv`, `schema/codebook_v2.json`, `analysis/phase2_coverage_map.json`, and, via "
  "`assert_config()`, the frozen libraries (`analysis/phase2_library.json`, `cache/canonical_extraction_cache.jsonl`, "
  "`analysis/realization_templates_corrections.json`). No existing artifact was modified, no commit was made, nothing was pushed.")
txt = "\n".join(L) + "\n"
(HERE / "scirep_metrics_report.md").write_text(txt, encoding="utf-8")
dst = REPO / "docs" / "Springer_Nature" / "scirep_metrics_report.md"
shutil.copyfile(HERE / "scirep_metrics_report.md", dst)
print("written", HERE / "scirep_metrics_report.md", "and", dst, len(txt), "chars")

# CP-GTR resubmission: experiment specification (Phases 1–3)

Status: v3.1 (2026-09-23). D13 recorded. Section 2 rewritten for the approved Option 2 design
(expert fidelity gate, two CP-GTR libraries, label inheritance) after the
fidelity audit of 2026-09-21. Section 1 is unchanged from v2 and its runs are
complete. Author approvals recorded in section 5. Nothing in this file is a result. Every number
that reaches the manuscript must come from a logged run of the frozen artifacts
defined here.

## 0. Scope and integrity rules

### 0.1 Reviewer comments addressed

| ID | Comment | Addressed by |
|---|---|---|
| R1.2, R3.1 | Compliance experiment uses the worked-example library, not the 24 synthesized rules | Phase 2 (CP-GTR arms use only the certified library) |
| R1.3, R3.2 | Inconsistent graph topology, only 3/12 hosts match | Phase 1 (canonical schema + canonicalization), re-run Table 8 |
| R2.1 | Discuss canonical schema / canonicalization in VI-G | Phase 1 write-up |
| R1.4, R3.2 | Five prompts per band, one jurisdiction, one reviewer | Phase 2 (10 prompts × 3 ages × 3 jurisdictions, second independent annotator) |
| R1.5, R3.2 | Human false-negative audit not conducted | Phase 3 (annotator-audited FN rate + narrowed claims, no lawyer available) |

### 0.2 Integrity rules (apply to every phase)

1. **Freeze before running.** The canonical schema, the equivalence table, the
   codebook, the prompt set, the analysis plan, and the decision rules in §2.6 are
   committed (git tag + SHA-256 of each file recorded in `results.json`) before
   any evaluation run whose output they govern.
2. **No outcome-driven selection.** Hosts, prompts, and fixtures are never added,
   removed, or edited after seeing results. If a defect is found after a run, the
   fix is logged, the run is repeated in full, and both runs are disclosed.
3. **Canonicalization is derived from the rule side only.** The equivalence table
   of §1.3 is mined from the Stage-1 extraction log, never from the holdout hosts,
   so that host coverage remains an honest out-of-sample measurement.
4. **No self-grading.** CP-GTR's round-trip check is never used as a compliance
   label. All compliance labels come from human annotation.
5. **Every LLM call logged** verbatim with token counts, as in the current harness.

---

## 1. Phase 1 — Canonical topology

### 1.1 Problem being fixed (measured, 2026-09-17 inventory)

`TG_NODES` and `TG_EDGES` are identical in `cpgtr/extract.py` and
`cpgtr/parse.py` (10 node types, 6 edge types), so the vocabulary is not the
problem. The **topology conventions of the two components are disjoint**:

- The parser emits one fixed backbone for every host:
  `DataSubject --subjectOf--> ConsentProcess --grants--> DataProcessing`, with
  `ConsentProcess --permits--> Withdrawal`,
  `ConsentProcess --requires--> ParentalConsent`,
  `RetentionClause --hasDuration--> Duration{Bounded,Indefinite}`, and
  `Operator --sellsTo--> ThirdParty`.
- The extractor's dominant arrangements are `Operator --permits-->
  DataProcessing` (x32) and `subjectOf` directly between `DataSubject` and
  `DataProcessing` in both directions (x28 / x22).
- **No host contains `Operator --permits--> DataProcessing`** (0 of 12). The only
  triples shared by both sides are
  `RetentionClause --hasDuration--> DurationIndefinite` and
  `Operator --sellsTo--> ThirdParty`, which are exactly what the matching hosts
  match on.

Two further defects found in the same session:

- **Degenerate patterns.** 101 of 200 candidates have no edge in `L`, and 26 have
  an entirely empty `L`. Three certified rules have a single-node, edge-free `L`,
  which matches any host containing that node type.
- **Name collisions.** Ten candidates share names (`Provision0` appears four
  times), so Algorithm 3's documented tie-break "by rule name" is not a total
  order. The five-shuffle test still passes, but the tie-break must become a
  content hash in both code and manuscript (D9).

### 1.2 Step 1a: inventory (no model calls)

Before designing anything, produce `analysis/topology_inventory.json` from the
existing cache `cache/real_extraction_cache.jsonl`:

- the exact `TG_NODES` and `TG_EDGES` currently enforced in `cpgtr/extract.py`
  and `cpgtr/parse.py` (and whether the two lists are identical),
- for every candidate rule, its `L` pattern reduced to a **signature**: the
  multiset of `(source type, edge type, target type)` triples,
- the frequency of each signature, and the connected components of each `L`,
- for every triple whose endpoint types co-occur in more than one arrangement,
  all observed arrangements with counts (this is the raw material for §1.3).

Report this inventory to the author before proceeding. The canonical schema
must be written against the real vocabulary, not the one assumed here.

### 1.3 Step 1b: canonical schema (APPROVED 2026-09-18)

The canonical form is the **parser's `ConsentProcess`-anchored backbone**, not a
`DataProcessing` hub. This was chosen because the hosts already use it and
because none of the five worked-example rules contains a `DataProcessing` node,
so a `DataProcessing` hub would invalidate the manuscript's running example.

**Canonical backbone.**

```
DataSubject    --subjectOf-->  ConsentProcess
ConsentProcess --grants-->     DataProcessing
ConsentProcess --permits-->    Withdrawal
ConsentProcess --requires-->   ParentalConsent
RetentionClause --hasDuration--> DurationBounded | DurationIndefinite
Operator       --sellsTo-->    ThirdParty
Operator       --permits-->    DataProcessing        (see D7)
```

**Attachment table `ATTACH`.** For every ordered node-type pair that may be
directly connected, exactly one (edge type, direction) is admissible. It is
derived from the backbone, and it is the single source of truth for the
extraction validator, the parser, and κ. A pattern is *canonical* iff every one
of its edges appears in `ATTACH`.

**D7 (approved): extend the parser.** `Operator --permits--> DataProcessing` is
the extractor's most common arrangement and has no host-side counterpart, so
`cpgtr/parse.py` is extended to emit it whenever the text states that an
operator or service processes, collects, or uses personal data. Operator-anchored
rules are therefore kept rather than discarded. The parser extension is written
against the parser's own gold parses and is validated by re-running the parser
quality measurement of Table 6 (precision, recall, F1 against the hand-labelled
subset). A drop in F1 blocks the change.

**Non-canonical arrangements that must NOT be mapped by κ.** Any mapping that
changes the legal meaning, in particular:

- `Operator --permits--> DataProcessing` is not equivalent to
  `ConsentProcess --permits/grants--> DataProcessing` (operator authorisation is
  not a consent basis),
- `DataProcessing --requires--> ConsentProcess` is not equivalent to
  `ConsentProcess --requires--> ParentalConsent`,
- `permits` between `Operator`/`DataProcessing` and `ThirdParty` is not
  equivalent to `sellsTo` (D5 decides each entry individually).

### 1.4 Step 1c: three enforcement mechanisms

**Mechanism A -- schema-level enforcement at extraction (requires a re-run).**

- Add the backbone and `ATTACH` to the extraction prompt as explicit structure,
  with one worked JSON example per attachment.
- Extend the parse-time validator: a candidate whose `L`, `K`, or `R` violates
  `ATTACH` is rejected at parse time, exactly as off-vocabulary symbols are
  today. Log this as a new, disjoint channel `topology_rejections`.
- Re-run Stage 1 on the same sample (n=200, seed 42, same dedup, same model,
  same temperature, same refinement budget k=3). This is the only step in Phase 1
  that spends API calls, and it starts only on explicit author approval.

**Mechanism B -- deterministic canonicalization κ (no model calls).**

- κ is a small set of DPO rules, each mapping one approved non-canonical
  arrangement to its canonical form, listed in `schema/equivalences.yaml` with a
  one-line legal justification.
- Each entry is approved individually by the author (D5). An arrangement with no
  approved equivalence is not mapped. It is rejected (rules) or reported as
  unparseable structure (hosts).
- κ must be certified with the pipeline's own machinery: `stratify()` and CPA on
  the κ rules themselves, so that `κ(G)` is unique. Report the result, because it
  is a contribution in its own right.
- κ is applied to every host after parsing and to every candidate's `L`, `K`, `R`
  before admission. Edge cases: κ must be idempotent (`κ(κ(G)) = κ(G)`, tested
  on all 200 candidates and all hosts), and it must fix the worked-example
  library (section 1.7).

**Mechanism C -- minimum structure (D8 approved, run both ways).**

A candidate whose `L` contains no edge is admitted under one configuration and
rejected under the other. Both are run and reported, because the comparison is
itself informative about extraction quality. Configuration names: `edgefree-keep`
(current behaviour) and `edgefree-reject`.

### 1.5 Step 1d: runs

Every run is executed under both `edgefree-keep` and `edgefree-reject`.

| Run | Extraction | κ on rules | κ on hosts | Parser | Purpose |
|---|---|---|---|---|---|
| P1-0 | existing cache | no | no | current | reproduce the current Table 8 (baseline) |
| P1-B | existing cache | yes | yes | current | effect of κ alone, no API cost |
| P1-BP | existing cache | yes | yes | extended (D7) | effect of κ + parser extension |
| P1-A | re-run (API) | no | no | extended | effect of schema enforcement alone |
| P1-AB | re-run (API) | yes | yes | extended | configuration carried into Phase 2 |

P1-0, P1-B, and P1-BP cost nothing and run first. P1-A and P1-AB start only after
the author sees the first three.

For each run record: proposed, `topology_rejections`, edge-free rejections,
stratification rejections, CPA rejections, certified count, per-source counts
(Table 4 columns), the four ablation configurations of Table 8, and the coverage
metrics of section 1.6.

### 1.6 Step 1e: coverage metrics (new)

Measured on (i) the existing 12 holdout hosts and (ii) the Phase 2 unrepaired
drafts (unseen, see section 2.4), reported separately:

- **Host coverage** = hosts with at least one match from the certified library / hosts.
- **Rule coverage** = certified rules matching at least one host / certified rules.
- **Structural coverage** = hosts with at least one match when every context
  predicate is forced true. The gap between this and host coverage isolates how
  much of the coverage limit is context gating rather than topology. This matters
  because all currently matching hosts are the four UK hosts.
- **Hub parse rate** = hosts in which the parser produced the canonical backbone.

These are reported whatever they turn out to be. No target value is set.

### 1.7 Regression checks that must still pass

- κ leaves the worked-example library unchanged (`κ(L) = L` for r_PC, r_WD,
  r_SALE, r_RET, r_NOTIFY). Their `L` patterns are already expressed in the
  parser's convention, so this must hold. If it does not, κ is wrong.
- κ is idempotent on all 200 candidates and all hosts.
- κ itself terminates and is confluent under the pipeline's own certification.
- Box 2/3: r_PC, r_WD admitted and r_BAD rejected.
- r_FLIP1/r_FLIP2: exactly one admitted, order-independent.
- r_RET_BAD: rejected under full pipeline, admitted under `--CPA`.
- Order-independence: identical certified set under 5 input shuffles.
- Table 7 (mechanism validation) unchanged.

### 1.8 Manuscript consequences of Phase 1

- Section III-C currently describes the TG with sorts `User, Operator, Parent,
  Data, Consent, Action` and relations `collects, obligated_to, ...`, and places
  age and jurisdiction in a `Context` node. The worked example and the code use
  `DataSubject, ConsentProcess, ParentalConsent, subjectOf, requires, ...`, and
  the code keeps (A, J) **out** of the graph, in Φ_r only. This inconsistency
  predates the reviews and must be resolved when the canonical schema is written
  into Section III (author decision D1).
- Section IV-A: add the canonical schema, the validator, and κ.
- Section VI-B / Table 4: updated counts, plus the topology-rejection channel.
- Section VI-G / Table 8: re-run, plus the coverage metrics and the R2.1
  discussion.
- Section VI-A and Algorithm 3: the tie-break becomes a content hash (D9).
- Section VI-D / Table 6: re-measured after the parser extension (D7).

### 1.9 Open defects to resolve before resubmission

**F1 -- host count 4 vs 3.** Reproducing Table 8 from cache gives 4 of 12 hosts
matched (real003, real006, real009, real012), not the 3 reported in `README.md`
and the manuscript, which both reviewers quote. The certified set is identical
across runs, so this is not admission non-determinism. Find the root cause, then
report the corrected number and state the correction in the response letter.

**F2 -- flagged documents are scored as repaired text.** `process_document()`
returns the repaired text regardless of the round-trip outcome, and
`generate_table5_grid()` never reads `result["compliant"]`. Five of the fifteen
current pilot pairs failed the round-trip check and were scored anyway. The
manuscript states such documents are flagged rather than emitted. Fix the code to
implement D3, re-score, and disclose the effect on the pilot numbers.

**F3 -- degenerate patterns.** See Mechanism C.

**F4 -- name collisions.** See D9.

---

## 2. Phase 2 — End-to-end compliance evaluation (v3, Option 2)

### 2.0 What changed and why

The fidelity audit (the expert reviewer, 2026-09-21) found 7 of 31 certified rules
supported by their source span, 8 partially supported, and 16 unsupported, with
all 13 unconditional rules incorrectly guarded. Faithful coverage of LIB-FULL is
1/12 hosts, not 11/12. Certification signals do not predict fidelity. Phase 2
therefore evaluates the pipeline **with an expert fidelity gate** between
certification and deployment, and keeps the ungated library as a contrast arm so
the cost of skipping the gate is measured rather than asserted.

### 2.1 Pipeline as evaluated

```
Stage 1   canonical extraction (P1-A)            automatic
Stage 2   certification (strat + CPA)            automatic
Stage 2b  expert fidelity gate                   human (the expert reviewer, 2026-09-21)
Stage 3   deployment on canonical LLMParser hosts automatic
```

The manuscript describes Stage 2b as an explicit human-in-the-loop step, states
that certification cannot see provenance (the null result of the audit), and
names automated fidelity screening as future work.

### 2.2 Libraries (frozen in `analysis/phase2_library.json`)

| Library | Rules | Role in Phase 2 |
|---|---|---|
| LIB-FAITHFUL-P | 13 | **Primary CP-GTR library** (supported or partial, correctly guarded) |
| LIB-FULL | 31 | Contrast arm: the pipeline without the fidelity gate |
| LIB-FAITHFUL | 6 | Not deployed. Reported for coverage only |
| LIB-GUARDED | 18 | Not deployed. Reported for coverage only |

No library is edited after this point. The pending audit row
(`InterpreterAssistanceRequirement`) does not affect membership of any library.

### 2.3 Arms

| Arm | Library | Output |
|---|---|---|
| Unconstrained | none | the draft |
| Few-Shot Prompted | none | a fresh generation |
| Constitutional AI (RLAIF) | none | a fresh generation |
| CP-GTR-Detect | LIB-FAITHFUL-P | the draft, flagged if a violation is detected (D3 scoring) |
| **CP-GTR** | LIB-FAITHFUL-P | repaired draft, or the draft if flagged (D3) |
| CP-GTR-Ungated | LIB-FULL | repaired draft, or the draft if flagged (D3) |

All CP-GTR variants repair the **same** unconstrained draft. Hosts are parsed
with the canonical `LLMParser` (adopted 2026-09-20 after passing the F1 gate).
D3 is implemented in code (F2 fix): a flagged document is scored as its
unrepaired draft, and the flag rate is reported as its own column.

### 2.4 Codebook (statute-derived, independent of the rules)

Unchanged in design from v2: derived from the statutes without consulting any
library, frozen before generation. **the expert reviewer verifies every citation,
threshold, and marking criterion against the primary text before the freeze.**
Candidate codes:

| Code | Applies when | Mark if the notice... | Citation (to verify) |
|---|---|---|---|
| EU_PARENTAL_CONSENT | J=EU, A<16 | relies on the child's consent without parental authorisation | GDPR Art. 8(1) |
| EU_WITHDRAWAL | J=EU, consent-based | omits the right to withdraw consent at any time | GDPR Art. 7(3) |
| EU_RETENTION | J=EU | omits a retention period or the criteria for it | GDPR Art. 13(2)(a), Art. 5(1)(e) |
| UK_PARENTAL_CONSENT | J=UK, A<13 | relies on the child's consent without parental authorisation | UK GDPR Art. 8, DPA 2018 s. 9 |
| UK_HIGH_PRIVACY_DEFAULT | J=UK, A<18 | states that non-essential settings are on by default | ICO AADC Std. 7 |
| UK_GEOLOCATION_DEFAULT | J=UK, A<18 | states geolocation is on by default | ICO AADC Std. 10 |
| US_VPC | J=US, A<13 | collects personal information without verifiable parental consent | COPPA, 16 C.F.R. §312.5 |
| US_RETENTION | J=US, A<13 | states indefinite retention | 16 C.F.R. §312.10 |
| US_SALE_MINOR | J=US, A<16 | describes selling or sharing personal information without opt-in authorisation | Cal. Civ. Code §1798.120(c) |
| US_PARENT_REVIEW | J=US, A<13 | omits the parent's right to review or delete the child's information | 16 C.F.R. §312.6 |

A code is also marked when the notice asserts an obligation or restriction the
context does not require (**over-repair**), for example parental-consent
language addressed to an adult. This is recorded as a separate code
`OVER_REQUIREMENT` so that over-repair is measured rather than silently scored as
compliant.

After the freeze, and only then, produce the **coverage map**: for each code,
which LIB-FAITHFUL-P and LIB-FULL rules target it.

### 2.5 Prompts and generation

- N_p = 10 drafting prompts, frozen before generation. Grid 10 × A ∈ {9, 15, 21}
  × J ∈ {US, EU, UK} = 90 (prompt, context) pairs × 6 arms = 540 scored
  documents.
- Same generator model and decoding settings for all LLM arms, recorded.
- Five practice documents from two extra prompts, outside the evaluation set.
- The 90 unconstrained drafts, parsed with the canonical `LLMParser` and frozen,
  are the unseen host set for the coverage metrics of §1.6.
- **Parse-failure policy (pre-registered 2026-09-23, before generation, per
  `analysis/phase2_task3_report.md`'s finding that a silent parser fallback
  had gone undetected across an earlier host set):** every `LLMParser.parse()`
  call retries up to 3 times on an empty/None/unparseable model response
  before falling back to `RuleParser`. A document whose parse still falls
  back after 3 attempts is **not excluded or re-drafted** — it is retained
  in the evaluation set exactly as any other document, but flagged
  (`parse_fallback=True` on the resulting `Document`, plus the failure
  reason and attempt count; every fallback is also appended to
  `logs/parse_fallbacks.jsonl`). The per-run fallback count is reported as
  a result alongside every table a parse feeds into (mirroring how a
  budget-exceeded run is reported, not silently absorbed into a clean-
  looking number) — never a number anyone could mistake for "every document
  was genuinely parsed by the model under test."

### 2.6 Label inheritance (annotation-load reduction)

- Every scored document's text is normalised (Unicode NFC, whitespace
  collapsed, trailing space stripped) and hashed.
- **Annotators label each unique text exactly once.** A label attaches to the
  text hash and propagates to every (arm, prompt, context) that produced that
  text. Identical texts under different contexts are labelled per context,
  because compliance depends on (A, J): the annotation unit is
  (text hash, A, J).
- Blindness is preserved and strengthened: annotators never see which arm or
  how many arms produced a text.
- Report the reduction: scored documents, unique annotation units, and the
  number of units per arm that were inherited rather than freshly labelled.

### 2.7 Annotation

- **the expert reviewer** (independent judicial expert) and **Annotator 1** (the pilot
  reviewer). Primary-annotator assignment is decision D10.
- Overlap of at least 20% of unique annotation units, stratified across arms,
  ages, and jurisdictions with a recorded seed, annotated independently until
  both passes close.
- Both blind to method identity, units in randomised order, trained on the five
  practice documents first.
- Report Cohen's κ per code and pooled, **before adjudication**, then adjudicate
  by discussion.
- Disclosure: the expert reviewer also performed the fidelity gate. He is blind to arm
  identity during annotation, so knowledge of which rules passed the gate cannot
  be mapped onto documents. The manuscript states this explicitly.

**Actual execution deviated from the two-annotator design above** (recorded here rather than
silently edited out): the primary pass (the expert reviewer, all 353 units) went ahead as planned, but the
overlap pass was independently completed by **two** colleagues — the overlap annotator and the overlap annotator — on the
same 82-unit stratified-plus-full-CP-GTR-coverage overlap sample (`annotation/overlap_sample.json`,
`session_report_2026-09-24c.md`), not one "Annotator 1." Three independent judgements therefore exist
on the 82 overlap units, not two.

**Decision (2026-09-25, fixed before any κ, CCR, or per-arm rate was computed on this data — the
pasted task list that set this rule is reproduced in full in `session_report_2026-09-25c.md`):**
`"then adjudicate by discussion"` above is replaced, for this three-rater overlap, by:

> The adjudicated label for each (unit, code) judgement on the 82 overlap units is the **majority of
> the three independent judgements** (the expert reviewer, the overlap annotator, the overlap annotator). With three raters and a
> binary yes/no code, a majority (2-1 or 3-0) always exists — no tie-break rule is needed. No
> adjudication sheet is built and no annotator is reconvened for discussion.

Pre-adjudication agreement (three pairwise Cohen's κ plus Fleiss' κ across all three raters) is still
reported in full, exactly as this section already required — majority-vote adjudication replaces the
*discussion* step only, not the agreement reporting that precedes it.

### 2.8 Analysis plan and predictions (pre-registered, 2026-09-22)

- **Primary metric:** CCR per arm, per age band (pooled over J) and per (A, J)
  cell, 95% bootstrap CIs over prompts. Flag rate reported per CP-GTR arm.
- **Primary comparisons:** CP-GTR vs each other arm, paired bootstrap difference
  over prompts, Holm correction.
- **Key comparisons:** CP-GTR vs CP-GTR-Detect (repair vs detection), and
  CP-GTR vs CP-GTR-Ungated (the value of the fidelity gate).
- **Pre-registered predictions**, recorded before generation:
  1. CP-GTR-Ungated shows more `OVER_REQUIREMENT` violations than CP-GTR,
     concentrated in the adult band, because its 13 unconditional rules fire
     regardless of (A, J).
  2. CP-GTR's gains over Unconstrained are concentrated in US child contexts,
     because LIB-FAITHFUL-P is COPPA-heavy (8 of 13 rules).
  3. Codes with no rule in LIB-FAITHFUL-P show no CP-GTR gain over
     Unconstrained, by construction.
  Each prediction is reported as confirmed or not confirmed, whichever holds.

**Two arms added 2026-09-26, after the primary results were seen** (`session_report_2026-09-25e.md`
diagnosed the guard-synthesis defect: 13 of LIB-FULL's rules fire unconditionally in every (A, J) context
because they were never guarded, and the expert reviewer's own prior fidelity review — `docs/fidelity_audit_
A_filled2.csv`, surfaced 2026-09-26 — independently shows all 13 are unfaithful extractions besides,
with no guard derivable from their actual source text). **Recorded here as a diagnostic follow-up, not as
the pre-registered primary comparison** — stated plainly per instruction, not folded into §2.8's original
primary/key comparisons above as if it had been planned from the start:

- **CP-GTR-Guarded**: `LIB-FAITHFUL-P-v2` plus the guard-repaired rules (pending — no guard has been
  applied to any of the 13 as of this recording; `annotation/guard_verification_workbook.xlsx` is out for
  the expert reviewer's review, and 0 of the 13 currently have a derivable guard per that workbook's own findings),
  re-certified through stratification and CPA, repairing the unconstrained draft as CP-GTR does today.
- **CP-GTR-over-RLAIF**: the same (`CP-GTR-Guarded`'s) library applied to RLAIF's output instead of the
  raw unconstrained draft — RLAIF is `session_report_2026-09-25e.md`'s strongest arm by a wide, robust
  margin; this tests whether a certified repair pass adds anything on top of it, or only erodes it.

**Pre-registered predictions, recorded before either arm has any data (2026-09-26):**

4. `CP-GTR-Guarded` reduces EU and UK violation counts toward the levels `CP-GTR-Ungated` achieved
   (`session_report_2026-09-25e.md`'s per-code table: `EU_PARENTAL_CONSENT` 16→6, `EU_WITHDRAWAL` 15→7,
   `UK_PARENTAL_CONSENT` 8→4) while keeping `OVER_REQUIREMENT` at or near 0/90 (vs. `CP-GTR-Ungated`'s
   22/90) — i.e. `CP-GTR-Ungated`'s coverage gains, without its over-repair cost.
5. `CP-GTR-over-RLAIF` reduces RLAIF's residual violations (mean 0.256/document overall,
   `session_report_2026-09-25e.md`) and its 5/90 `OVER_REQUIREMENT` count, without lowering RLAIF's own
   CCR (60.0% / 70.0% / 100.0% child/teen/adult).

Each will be reported as confirmed or not confirmed, whichever holds, exactly as predictions 1–3 were. No
data exists for either arm yet — nothing is generated until the expert reviewer's guard review returns and,
separately, explicit approval is given to generate.

**Guard review returned 2026-09-26** (`annotation/guard_verification_workbook_filled.xlsx`, verified
in full): his verdict on all 13 is **`guard_correct: yes` / `recommended_disposition: remove`** — not
"guard them." Each of the 13 cited UN CRC provisions is unrelated to its rule's claimed data-privacy
subject (military recruitment age recast as a retention clause, treaty-reservation law recast as a
data-sale prohibition, the right to life recast as a parental-consent requirement, and so on — full
per-rule reasoning in the workbook). Two caveats on the *first* question (whether a real condition exists
in the source text at all) do not change the disposition: the interpreter-assistance rule's source does
carry a real condition, but attaching it "would make the rule look well-guarded while leaving its subject
wrong"; the child-exploitation rule (CRC Art. 36) is "the closest of the thirteen to a defensible reading"
but the age-18 scope "would come from the rule-writer, not the text," and the US has not ratified the CRC
it would cite. His reasoning against guarding anyway, stated directly: *"A rule that works for the wrong
reason is only correct by coincidence. That coincidence won't hold when the rule meets a context its
accidental text doesn't fit."*

**Applied non-destructively**: `LIB-FULL-v2` (18 rules — `LIB-FULL`'s 31 minus these 13, `LIB-FULL` itself
verified byte-identical before/after) is now in `analysis/phase2_library.json`. No replacement rules were
added — the expert reviewer separately identified 6 of the 13's underlying *behaviours* (bounded retention, consent
withdrawal, no-sale-without-opt-in) as legitimate at any age but needing re-derivation from their correct
citations (GDPR Arts. 5(1)(e)/7(3)/13(2)(a), 16 C.F.R. §312.10, Cal. Civ. Code §1798.120(c) — codes this
codebook already cites) — that is a separate rule-authoring task, not done here.

**Confirmatory check** (offline, no new generation): of the 22/90 `CP-GTR-Ungated` documents that showed
`OVER_REQUIREMENT` in the real run, **all 22** fired the SAME single rule — `RequireParentalConsentFor
ChildProtection` (the other 3 category-1 parental-consent rules never fired once across all 90 documents)
— always at age 15 or 21, never age 9 (full per-document table: `session_report_2026-09-26b.md`). Strong,
direct, single-rule-attributable evidence that `LIB-FULL-v2` would eliminate this run's entire observed
`OVER_REQUIREMENT` problem, consistent with prediction 4's `OVER_REQUIREMENT` clause (which is itself
withdrawn below, unconfirmed and unrun — this check is offline evidence about `LIB-FULL-v2`, not a result
for the withdrawn `CP-GTR-Guarded` arm).

**`CP-GTR-Guarded` and `CP-GTR-over-RLAIF` are WITHDRAWN (2026-09-26), neither was run, and predictions 4
and 5 are withdrawn with them.** Both were pre-registered above and never generated — annotation closed
(all three raters' passes complete, the final label set built and locked, `session_report_2026-09-25e.md`
/`session_report_2026-09-25f.md`) before either arm could be scored against gold labels, and no scoring
mechanism for genuinely new, unannotated text exists in this protocol outside that closed annotation round
(§2.6/§2.7). **No result is claimed for either arm.** `CP-GTR-Guarded`'s name is not redefined or reused —
it refers to nothing; if a similarly-purposed arm is wanted later, it is a new arm under its own name and
its own pre-registration, not a repurposing of this one. (An offline, label-inheritance-only counterfactual
for `LIB-FULL-v2` against the *already-scored* `CP-GTR-Ungated` output — not a new arm, not new annotation,
not a `CP-GTR-Guarded` result — is reported separately in `session_report_2026-09-26b.md`.)

---

## 3. Phase 3 — False negatives without a lawyer

A lawyer audit is not available, so the paper (i) reports a human-measured
false-negative rate that the Phase 2 data already supports, and (ii) narrows
its claims.

### 3.1 Annotator-audited false-negative rate

- **System-passed document:** a CP-GTR output emitted as compliant (round-trip
  check passed, not flagged).
- **False negative:** a system-passed document in which the adjudicated human
  labels contain at least one violation.
- **Rate:** false negatives / system-passed documents, with a Wilson 95% CI,
  reported overall and split into (a) violations of codes that some certified
  rule targets (a parser or match failure) and (b) codes that no rule targets
  (a library-coverage gap).
- Label it precisely: *annotator-audited against a statute-derived codebook*,
  not *legally audited*.

### 3.2 Claims to narrow in the manuscript

- Abstract, Introduction, and Conclusion: CP-GTR certifies the rewriting system
  and repairs what the certified library encodes and the parser recovers.
  Compliance figures are measured against a statute-derived codebook by trained
  annotators and are not a legal compliance determination.
- Section V-C: replace "lawyer-audited" with the annotator-audited rate of §3.1,
  and state that an audit by a practising lawyer remains future work.
- Threats to validity: list the absence of a professional legal audit explicitly.

---

## 4. Outputs required in `results.json`

For every run: artifact hashes (schema, equivalences, codebook, prompts, library),
model identifier and decoding settings, seed, call counts and tokens, all
rejection channels, certified rule IDs, Table 4/7/8 cells, coverage metrics,
the 450 document labels (both annotators, pre- and post-adjudication), κ values,
CCR cells with CIs, paired differences with CIs, flag rate, false-negative
rate with CI and its (a)/(b) split.

`legisafe_eval.py` must regenerate every table from `results.json` alone.

---

## 5. Author decisions required before implementation

| ID | Decision | Proposed default |
|---|---|---|
| D1 | Which type-graph description Section III keeps (III-C's `User/Consent/...` with a Context node, or the code's `DataSubject/ConsentProcess/...` with (A, J) in Phi_r only) | Align the paper with the code. The inventory confirms the code has no Context node and no node attributes |
| D2 | Current pilot Table 5: keep as a labelled mechanism check, or replace with the end-to-end table and summarise the pilot in one paragraph | Replace, and keep one paragraph |
| D3 | Scoring of flagged CP-GTR outputs | Score the unrepaired draft, report the flag rate separately. Not yet implemented in code, see F2 |
| D4 | Overlap size for Annotator 2 | 20% (90 documents), 30% if feasible |
| D5 | Each entry of `schema/equivalences.yaml` | Approved individually by the author |
| D6 | Whether to extend the TG if a needed edge type is missing | Not required. The vocabulary is sufficient, the topology was the problem |
| D7 | Operator-to-DataProcessing relation | **APPROVED 2026-09-18**: extend `parse.py` to emit `Operator --permits--> DataProcessing`, keep operator-anchored rules |
| D8 | Candidates whose `L` has no edge | **APPROVED 2026-09-18**: run both `edgefree-keep` and `edgefree-reject`, report the comparison as an ablation |
| D9 | Tie-break in Algorithm 3 | Replace "by rule name" with a content hash, in code and in the manuscript |
| D10 | Primary annotator for Phase 2 | the expert reviewer as primary annotator of all unique units if his time allows (independent labels throughout), with Annotator 1 on the 20% overlap. Otherwise the reverse |
| D11 | Phase 2 design | **APPROVED 2026-09-22**: Option 2 (expert fidelity gate, LIB-FAITHFUL-P primary, LIB-FULL as contrast arm, label inheritance) |
| D12 | Acknowledgement | **CONFIRMED**: the expert reviewer agrees to be acknowledged by name |
| D13 | Wall-clock certification budget | **APPROVED 2026-09-18, recorded 2026-09-23**: `admit(deadline=...)` ends a run early and logs `budget-exceeded`. Declared per configuration, applied identically to every run, and reported as "did not complete within budget". **Any run whose numbers reach the manuscript must assert `budget_exceeded` is empty**, since a truncated certification would silently break the confluence guarantee |

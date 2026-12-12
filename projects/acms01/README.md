<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 - Automated Construction and Maintenance System (system reference project)

> **CONCEPT ONLY - AI-ASSISTED RESEARCH REFERENCE.** Nothing here is validated, released, habitable, or physically constructed. ACMS-01 is a system-level intent and research index, no engineering baseline, linking a fixed brief through a concept architecture to OCE machines and BUNKER-01. No construction, occupancy, or physical autonomy authorization exists.

**Goal:** extremely inexpensive mansion-like housing that approaches the cost of bulk materials plus energy, with complete buildings built and maintained by machines. Milestone **M1** is 50 percent of conventional cost. The construction KPI **K01** target is 4.0x the materials-plus-energy floor and falling each phase. Neither is met.

**Status:** AI-authored concept corpus on `agy/acms01-wave1`; unreleased; see Git history for exact commit; no physical build/test or gate passed; publication does not authorize construction, sign gates, or update the default branch. The R5 documentation follow-up is AI self-assessed. No human has reviewed current architecture v1. BUNKER-01 stays non-habitable. The 60-year all-in is 101.88% on the owner path and 90.89% on the utility path; the M1 miss is 51.88 points at 60 years, 40.89 on utility at 60 and 27.26 on utility at 30; utility finance is 77.26% at 30 years and 90.89% at 60.

| Current metric | Target or comparison | Current result | State |
|---|---:|---:|---|
| Owner 30-year all-in | M1 50% of conventional | 88.01% | Missed by 38.01 points |
| Whole-life multiple over floor | Falling | 19.21x | Unmeasured |
| Construction multiple, K01 | 4.0x and falling | 4.02x | Missed, unmeasured |
| Hard multiple over floor | Below K01 | 3.16x | Unmeasured |
| Compliance matrix | Serve the brief | 2 MET / 18 PARTLY / 8 NOT MET | **DOES NOT SERVE** |

All ACMS gates are `unsigned`; no gate is passed. ACMS-G3 closes at the P0-S0 exit (week 17) before release-zone entry; the ACMS-G5A audits complete after the P0-S8 shakedown. V3-V4 acceptance is TBD research scope, not released scope.

## Fixed reference and pin

No paraphrase: the brief is fixed in [BRIEF.md](BRIEF.md), transcribed verbatim on 2026-12-10 and not editable to fit conclusions. The pin is [BRIEF.sha256](BRIEF.sha256) in standard `<digest>  BRIEF.md` form. Verify from `projects/acms01` with:

```sh
sha256sum -c BRIEF.sha256
```

Regeneration on owner approval: change BRIEF.md only by owner decision, then run `sha256sum BRIEF.md > BRIEF.sha256` and update anything that depends on the changed line ranges. The ACMS-G0 signature externally anchors the pin; the register cites it as evidence still to be anchored, not as an already signed record.

[architecture-v1.md](system/architecture-v1.md) is the current integrated reference. [architecture-v0.md](system/architecture-v0.md) is superseded history. All nine deep dives are historical originals with paired goal checks whose verdict is `INTEGRATED WITH UNRESOLVED DRIFT`; the eight unresolved rows are registered `open-unaccepted`. Every review finding is dispositioned only in [review-resolution.md](system/review-resolution.md). The final return-to-goal test is [FINAL.md](goal-checks/FINAL.md).

## Reading order

1. [BRIEF.md](BRIEF.md) and [BRIEF.sha256](BRIEF.sha256), then this README.
2. [goal-checks/FINAL.md](goal-checks/FINAL.md) and [goal-checks/drift-register.csv](goal-checks/drift-register.csv).
3. [system/architecture-v1.md](system/architecture-v1.md), then [system/safety-case-v0.md](system/safety-case-v0.md).
4. [system/gate-decision-register.csv](system/gate-decision-register.csv) and the ACMS crosswalk in `docs/validation-and-release.md` (repository-relative path; that owner document sits outside the packaged ACMS tree).
5. Cost owners: [system/cost-ledger.csv](system/cost-ledger.csv), [system/cost-ledger-inputs.csv](system/cost-ledger-inputs.csv), [system/cost-baseline-register.csv](system/cost-baseline-register.csv), then [system/kpi-protocol.md](system/kpi-protocol.md).
6. Evidence, data, incident and cyber designs: [system/evidence-schema.md](system/evidence-schema.md), [system/data-policy.md](system/data-policy.md), [system/incident-response-plan.md](system/incident-response-plan.md), [system/cyber-acceptance-matrix.md](system/cyber-acceptance-matrix.md).
7. Interface register and dictionary: [system/interface-register.csv](system/interface-register.csv), [system/interface-register.md](system/interface-register.md).
8. Demonstration: [system/p0-demonstration-plan.md](system/p0-demonstration-plan.md) and [system/p0-budget.csv](system/p0-budget.csv).
9. [system/reference-compliance-matrix.md](system/reference-compliance-matrix.md), [system/review-resolution.md](system/review-resolution.md), [system/synthesis-log.md](system/synthesis-log.md), [system/gap-audit-v0.md](system/gap-audit-v0.md).
10. Historical evidence: [reviews/](reviews/README.md), [deep-dives/](deep-dives/README.md), [goal-checks/](goal-checks/README.md).
11. Structures: [templates/](templates/deep-dive.md).

## Structured reading guide to the fixed brief

The brief is verbatim and its formatting is fixed, so these line ranges are the navigation aid. They are stable for the pinned digest.

| BRIEF lines | Content |
|---|---|
| 1-4 | SPDX header, title, no-paraphrase statement |
| 6-16 | Core goal: complete buildings; closed loop; integrated systems; non-destructive autonomous maintenance; quality not traded |
| 17-29 | Five-stage high-level architecture, including maintenance as the fifth stage |
| 30-35 | Key requirements, including variability, scale and cost as a success metric |
| 36-38 | Working method and the living-settlement-sim boundary |
| 39-42 | What changed relative to a build-only reading |

**R5-28 is an `ACCEPTED TRADEOFF`:** the owner text cannot be reformatted, so an external line-range guide is used rather than headings inside BRIEF.md. A future owner edit invalidates these ranges until regenerated.

## Boundary

ACMS-01 is separate from living-settlement-sim. DD07's rural Florida settlement-003 setting is an explicit fiction import for code exercises, not a site.

ACMS-01 is the umbrella intent. OCE-CTL-01 is one possible carrier/machine inside it; BUNKER-01 is one possible non-habitable enclosure baseline. Do not claim BUNKER-01 is habitable or that ACMS-01 is buildable. Inherited OCE values are pinned to [`hardware/ctl01/design-inputs.json`](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/hardware/ctl01/design-inputs.json), [`hardware/ctl01/interface-control.md`](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/hardware/ctl01/interface-control.md) and [ADR-0001](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/docs/decisions/ADR-0001-electric-compact-track-loader.md) by source ID as unvalidated targets pending OCE design review, never restated as released values. These `blob/c23d1b6/...` URLs are immutable pins to content that exists at that commit; they become publicly resolvable only when a ref containing `c23d1b6` is pushed; publication does not authorize construction, sign gates, or update the default branch. Current in-repository owner documents are cited as code paths instead, so a later edit cannot leave a stale pre-fix pin.

## Index

| Artifact | Purpose / status |
|---|---|
| [BRIEF.md](BRIEF.md) | No-paraphrase verbatim fixed reference |
| [BRIEF.sha256](BRIEF.sha256) | Standard digest pin for BRIEF.md |
| [system/glossary.md](system/glossary.md) | Abbreviations, claim IDs versus cleaning standard, evidence labels and grades |
| [goal-checks/FINAL.md](goal-checks/FINAL.md) | Final return-to-goal test, evidence grades, DOES NOT SERVE verdict |
| [WAVE-1-SUMMARY.md](WAVE-1-SUMMARY.md) | Wave 1 handoff, weaknesses, costs, next decision |
| [system/architecture-v1.md](system/architecture-v1.md) | Current integrated architecture, current values, ACMS-G2 boundary |
| [system/architecture-v0.md](system/architecture-v0.md) | Superseded first integration with historical banner and errata |
| [system/gap-audit-v0.md](system/gap-audit-v0.md) | Historical adversarial gap audit and S1/S2 register |
| [system/review-resolution.md](system/review-resolution.md) | Sole disposition owner for every R1-R4 raw ID and the R5 subset |
| [system/safety-case-v0.md](system/safety-case-v0.md) | Unsigned safety-case v0: hazards, barriers, PLr targets, ODD, signers |
| [system/evidence-schema.md](system/evidence-schema.md) | Normative record schema, event classes, K12 registry, time and chains |
| [system/data-policy.md](system/data-policy.md) | Data classes, retention, tenant isolation, deletion, export, notice |
| [system/cyber-acceptance-matrix.md](system/cyber-acceptance-matrix.md) | 26 gated threat controls, CRL, anti-downgrade, 30-year support |
| [system/incident-response-plan.md](system/incident-response-plan.md) | S1-S3 incident response, preservation, notification, drills |
| [system/gate-decision-register.csv](system/gate-decision-register.csv) | All 12 ACMS gates `unsigned`, with evidence, signers and the BRIEF pin to anchor |
| [goal-checks/drift-register.csv](goal-checks/drift-register.csv) | Eight open-unaccepted drifts with owner and next gate |
| [system/interface-register.csv](system/interface-register.csv) | 61 stable rows, 13 fields, every row gated with evidence artifact |
| [system/interface-register.md](system/interface-register.md) | 13-field dictionary, vocabularies, semantics and change rules |
| [system/cost-ledger.csv](system/cost-ledger.csv) | Sole owner and utility 30/60-year line-amount ledger |
| [system/cost-ledger-inputs.csv](system/cost-ledger-inputs.csv) | Sole recomputable cost inputs with units and basis |
| [system/cost-baseline-register.csv](system/cost-baseline-register.csv) | Baseline versions, restatements, audit status and effective dates |
| [system/p0-budget.csv](system/p0-budget.csv) | Sole detailed P-1/P0 budget; contains sums, not checksums |
| [system/p0-demonstration-plan.md](system/p0-demonstration-plan.md) | P-1 ten lines and P0 two-house sequence, costs, stops |
| [system/reference-compliance-matrix.md](system/reference-compliance-matrix.md) | 28-row brief test: 2 MET / 18 PARTLY / 8 NOT MET, DOES NOT SERVE |
| [system/kpi-protocol.md](system/kpi-protocol.md) | KPI report identity, sampling, completeness and insufficient-data rule |
| [system/synthesis-log.md](system/synthesis-log.md) | Conflict and provenance record |
| [reviews/](reviews/README.md) | Historical AI reviews R1-R4, all REVISE, raw IDs dispositioned in resolution |
| [deep-dives/](deep-dives/README.md) | Historical deep dives 01-09, each linked to its paired goal check |
| [goal-checks/](goal-checks/README.md) | Single full five-question record per dive plus FINAL |
| [templates/deep-dive.md](templates/deep-dive.md) | Deep-dive structure; section 9 links the goal check |
| [templates/goal-check.md](templates/goal-check.md) | Full five-question goal-check structure with verdict |
| [templates/gate-acceptance.md](templates/gate-acceptance.md) | Unsigned gate acceptance record with storage and hash procedure |
| [system/gate-acceptances/](system/gate-acceptances/README.md) | Signed acceptance store; empty until a gate is signed |
| [templates/finance-term-sheet.md](templates/finance-term-sheet.md) | Unsigned finance/offtake term sheet |
| [templates/human-independent-review.md](templates/human-independent-review.md) | Pre-P-1 human review record |

### Deep dives and paired goal checks

| Dive | Goal check | Verdict |
|---|---|---|
| [DD01 state of the art](deep-dives/01-state-of-the-art-and-precedent.md) | [DD01 check](goal-checks/DD01.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD02 product architecture](deep-dives/02-building-product-architecture.md) | [DD02 check](goal-checks/DD02.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD03 materials and logistics](deep-dives/03-materials-processing-and-logistics.md) | [DD03 check](goal-checks/DD03.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD04 machine suite](deep-dives/04-construction-machine-suite-and-site-process.md) | [DD04 check](goal-checks/DD04.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD05 systems integration](deep-dives/05-systems-integration-and-commissioning.md) | [DD05 check](goal-checks/DD05.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD06 maintenance](deep-dives/06-autonomous-maintenance-and-repair.md) | [DD06 check](goal-checks/DD06.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD07 regulation](deep-dives/07-regulation-inspection-and-liability.md) | [DD07 check](goal-checks/DD07.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD08 economics](deep-dives/08-economics-and-the-cost-floor.md) | [DD08 check](goal-checks/DD08.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD09 fleet autonomy](deep-dives/09-fleet-autonomy-digital-twin-and-coordination.md) | [DD09 check](goal-checks/DD09.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |

## Evidence labels and grades

Canonical labels used corpus-wide: `target`, `assumption`, `TBD`, `arithmetic pin`, `simulated`, `measured`, `reviewed`, `released`. Canonical evidence grades: **A** measured, **B** tested, **C** cited, **D** asserted. No A or B row exists anywhere in ACMS-01; internal arithmetic is D even when called an arithmetic pin.

- `target`: desired value with no verification implied.
- `assumption`: provisional input whose consequence of error is examined.
- `TBD`: unresolved; do not infer a value.
- `arithmetic pin`: reproducible internal calculation, still not physical evidence.
- `simulated`: model result with recorded model/version and limits.
- `measured`: physical result with calibrated instruments, conditions and raw evidence.
- `reviewed`: named qualified reviewer signed a version and scope.
- `released`: responsible owner authorized a defined configuration for limited activity.
- Labels do not form an automatic ladder. AI text is not owner approval, and a merged pull request is not a signature.

## Changing this corpus

- **BRIEF.md** is fixed owner text. Change it only on owner instruction; update the pin and the reading-guide line ranges, and never blend conclusions into the quotation.
- **Historical files** (v0, dives, goal checks, reviews R1-R4) keep their original content. Correct them with a dated errata line that names the superseding current section; do not silently rewrite history.
- **Current truth** is owned by architecture v1, the gate register, the cost owners, the interface register and the policy files. A change there must update the paired tests and the disposition record.
- **Resolution**: add or amend the affected R5 row in [system/review-resolution.md](system/review-resolution.md) with the exact artifact and status. Use `ACCEPTED TRADEOFF` only for the fixed BRIEF formatting; otherwise use `PARTIAL` while anything remains open. Do not invent human acceptance.
- **Gate acceptance**: store only completed sheets at `projects/acms01/system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md`, with every required signer, an ISO date, the canonical path token and a separate 64-hex SHA-256 in the register. `superseded` and `withdrawn` are not current passes; reacceptance precedes a return to current.
- **Focused check:** `python3 -m unittest tests.test_acms_documents -v` from the repository root after a content change.
- **Full check:** `python3 tools/check_all.py` before handoff.
- **Packaging and explorer:** `python3 tools/check_all.py` covers packaged-resource checks; after editing source that feeds it, regenerate with `PYTHONPATH=src python3 -B -m open_construction_equipment build-explorer` and `PYTHONPATH=src python3 -B -m open_construction_equipment portfolio-summary`. Then rerun `--check` and confirm byte-identical output.
- **Human review:** use [templates/human-independent-review.md](templates/human-independent-review.md) before P-1. R4 is an AI review and does not satisfy it.

## Working method

1. Independent deep dives, one agent per file.
2. A return-to-goal check per deep dive before integration.
3. Integration into the system reference.
4. Gap audit, then independent adversarial review.
5. Disposition every finding, revise the architecture, rerun consistency.
6. A final reference-compliance matrix against the brief.

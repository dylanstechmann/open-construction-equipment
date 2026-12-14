<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 system reference

Concept-only and unvalidated; nothing is built or released. AI-authored concept corpus; unreleased; see Git history for exact commit; no physical build/test or gate passed; publication does not authorize construction, sign gates, or update the default branch. All 12 ACMS gates are `unsigned`; no gate is passed. ACMS-G3 closes at the P0-S0 exit (week 17) before release-zone entry; the ACMS-G5A audits complete after the P0-S8 shakedown. No human has reviewed current v1 and R5 fixes are AI self-assessed.

Current owner arithmetic: 30-year all-in 1,150,920 (88.01% of conventional, 19.21x floor); 60-year 1,798,010 (101.88%, 30.01x); construction 4.02x and hard 3.16x; M1 at 50% missed by 38.01 points at 30 years and 51.88 at 60 (utility 27.26 and 40.89); utility finance is 77.26% at 30 years and 90.89% at 60. All cost baselines are synthetic-unaudited and prior values stay restated. Labels are `target`, `assumption`, `TBD`, `arithmetic pin`, `simulated`, `measured`, `reviewed` and `released`; grades are A measured, B tested, C cited, D asserted, and no A or B exists.

Read the [project reading order](../README.md#reading-order) first, then [architecture-v1.md](architecture-v1.md), the [safety case](safety-case-v0.md), the [gate register](gate-decision-register.csv), the cost owners and the policy files.

| File | Status and purpose |
|---|---|
| [glossary.md](glossary.md) | Abbreviations, collision rules, evidence labels and grades |
| [architecture-v1.md](architecture-v1.md) | Current integrated reference, AI-authored, R4 read-only reviewed; no human review |
| [architecture-v0.md](architecture-v0.md) | Superseded historical original with banner and errata |
| [gap-audit-v0.md](gap-audit-v0.md) | Historical adversarial audit, verdict FAIL, 15 drift findings |
| [review-resolution.md](review-resolution.md) | Sole disposition owner: 67 raw R1-R4 IDs / 62 distinct (named-pair count language) and the separate R5 51-finding subset, two PARTIAL |
| [reference-compliance-matrix.md](reference-compliance-matrix.md) | Current brief test: 2 MET / 18 PARTLY / 8 NOT MET, DOES NOT SERVE |
| [p0-demonstration-plan.md](p0-demonstration-plan.md) | P-1 ten lines and P0 two-house plan; detailed costs live in the CSV |
| [safety-case-v0.md](safety-case-v0.md) | Unsigned concept safety case, no PLr achieved |
| [gate-decision-register.csv](gate-decision-register.csv) | All 12 gates `unsigned`, evidence, required signers and the BRIEF pin to anchor |
| [interface-register.csv](interface-register.csv) | 61 rows, 13 fields, every row gated with evidence artifact; 051/058 ingest, 052 validator manifest |
| [interface-register.md](interface-register.md) | 13-field dictionary, vocabularies, gate semantics and change rules |
| [synthesis-log.md](synthesis-log.md) | Conflict and provenance history, including the v1 section |
| [cost-ledger.csv](cost-ledger.csv) | Sole detailed owner and utility 30/60-year line-amount ledger, corrected 2026-12-11 |
| [cost-ledger-inputs.csv](cost-ledger-inputs.csv) | Sole recomputable cost inputs, units and basis; calculated versus assumption rows |
| [cost-baseline-register.csv](cost-baseline-register.csv) | Baseline register: synthetic-unaudited, prior values restated |
| [p0-budget.csv](p0-budget.csv) | Sole detailed P-1/P0 budget; contains sums, not checksums |
| [kpi-protocol.md](kpi-protocol.md) | KPI report identity, sampling, completeness and insufficient-data hold |
| [templates/gate-acceptance.md](../templates/gate-acceptance.md) | Unsigned gate acceptance template with the storage and hashing procedure |
| [gate-acceptances/](gate-acceptances/README.md) | Completed signed acceptance store; empty until a gate is signed |
| [templates/finance-term-sheet.md](../templates/finance-term-sheet.md) | Unsigned finance/offtake term sheet, all values TBD |
| [templates/human-independent-review.md](../templates/human-independent-review.md) | Pre-P-1 human review eligibility, inputs, severity and sign-off |
| [evidence-schema.md](evidence-schema.md) | Normative record, event and K12 schema; trusted time and signed chains |
| [data-policy.md](data-policy.md) | Data classes, retention, isolation, deletion, export and privacy notice |
| [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) | Gated threat tests, CRL, downgrade and 30-year support |
| [incident-response-plan.md](incident-response-plan.md) | S1-S3, preservation, notification and tabletop |

The ACMS gate crosswalk is owned only by [docs/validation-and-release.md](../../../docs/validation-and-release.md) and is not restated here.

**Signing workflow.** A gate is signed only on a stored sheet at `projects/acms01/system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md` with every required signer, an ISO date, the canonical corpus-relative path token (`system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md`) and the separate 64-hex SHA-256 in the register. Then run `PYTHONPATH=src python3 -m unittest tests.test_acms_documents -v`, `PYTHONPATH=src python3 -m open_construction_equipment acms-check`, regenerate all four studios (`PYTHONPATH=src python3 -m open_construction_equipment acms-workcell`, `PYTHONPATH=src python3 -m open_construction_equipment acms-engineering`, `PYTHONPATH=src python3 -m open_construction_equipment acms-supply`, `PYTHONPATH=src python3 -m open_construction_equipment build-explorer`), run `--check` on each ACMS studio plus `python3 tools/check_all.py`, and run `git diff --check`. A missing piece leaves the gate unsigned; `superseded` and `withdrawn` are not current passes and a superseded gate needs reacceptance.

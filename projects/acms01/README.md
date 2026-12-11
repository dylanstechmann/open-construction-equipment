<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 - Automated Construction and Maintenance System (system reference project)

> **CONCEPT ONLY - AI-ASSISTED RESEARCH REFERENCE.** Nothing here is validated, released, habitable, or physically constructed. ACMS-01 is a system-level intent and research index, no engineering baseline, linking an owner-supplied brief to OCE machines and BUNKER-01.

## Fixed reference

No paraphrase: the owner-supplied brief is fixed in [BRIEF.md](BRIEF.md) and transcribed verbatim. Every deep dive must return to it; conclusions may not be rewritten into it.

## Status

**Wave 1 reviewed 2026-12-11; R4 critical/high fixes applied; next is ACMS-G0 and ACMS-G0F signatures then P-1.** Nothing is built, committed, pushed, tagged or validated. Overall compliance DOES NOT SERVE (2 MET / 18 PARTLY / 8 NOT MET); the owner 30-year all-in is 88.4% of conventional and 19.3x the floor, construction is 4.02x the floor and hard 3.16x, the 60-year all-in is 102.2% on the owner path and 91.9% on the utility path, and the register has 49 rows. [architecture-v1.md](system/architecture-v1.md) is the current integrated reference. [architecture-v0.md](system/architecture-v0.md) is **superseded** and kept for history. All nine deep dives are complete and goal-checked. Every review finding is dispositioned in [review-resolution.md](system/review-resolution.md). The final return-to-goal test is [FINAL.md](goal-checks/FINAL.md); the handoff is [WAVE-1-SUMMARY.md](WAVE-1-SUMMARY.md).

## Boundary

ACMS-01 is separate from living-settlement-sim. DD07's rural Florida settlement-003 setting is an explicit fiction import for code exercises, not a site.

ACMS-01 is the umbrella intent. OCE-CTL-01 is one possible machine inside it; BUNKER-01 is one possible non-habitable enclosure baseline. Do not claim BUNKER-01 is habitable or that ACMS-01 is buildable.

## Index

| Artifact | Purpose |
|---|---|
| [BRIEF.md](BRIEF.md) | No-paraphrase verbatim owner-supplied reference |
| [goal-checks/FINAL.md](goal-checks/FINAL.md) | Final return-to-goal test, evidence grades, verdict |
| [WAVE-1-SUMMARY.md](WAVE-1-SUMMARY.md) | Wave 1 handoff, weaknesses, P-1 and P0 cost, next decision |
| [system/architecture-v1.md](system/architecture-v1.md) | Current integrated architecture, 60-year cost case, ACMS-G2 gate |
| [system/p0-demonstration-plan.md](system/p0-demonstration-plan.md) | P-1 nine lines and P0 two-house sequence, costs, stop conditions |
| [system/reference-compliance-matrix.md](system/reference-compliance-matrix.md) | 28-row brief test, 2/18/8, DOES NOT SERVE |
| [system/architecture-v0.md](system/architecture-v0.md) | Superseded first integration, kept as history |
| [system/gap-audit-v0.md](system/gap-audit-v0.md) | Adversarial gap audit and S1/S2 register |
| [system/review-resolution.md](system/review-resolution.md) | Every R1-R4 finding with disposition, gate, signer, evidence |
| [system/interface-register.csv](system/interface-register.csv) | 49 stable interface rows with authority, owner, verification, safety and gate fields |
| [system/cost-ledger.csv](system/cost-ledger.csv) | Owner 30- and 60-year ledger, source of truth |
| [system/p0-budget.csv](system/p0-budget.csv) | P-1 and P0 budget lines, checksums |
| [system/synthesis-log.md](system/synthesis-log.md) | Conflict and provenance record |
| [reviews/](reviews/README.md) | Independent adversarial reviews R1-R4, all REVISE, 62 distinct findings |
| [deep-dives/](deep-dives/README.md) | Independent deep-dive register |
| [goal-checks/](goal-checks/README.md) | Return-to-goal checks, one per deep dive |
| [templates/](templates/deep-dive.md) | Required deep-dive and goal-check structures |

## Evidence rules

- Label every claim `target`, `assumption`, `TBD`, `simulated`, or `measured`; promote only with provenance.
- AI-authored numbers are labeled as such and never attributed to the owner.
- The owner prompt is not engineering approval, it is owner-supplied intent only.
- Do not fabricate sources, prices, dimensions, code compliance, or vendor specifications; cite primary sources with access dates.

## Working method

1. Independent deep dives, one agent per file.
2. A return-to-goal check per deep dive before any integration.
3. Integration into the system reference.
4. Gap audit, then independent adversarial review.
5. Disposition every finding, revise the architecture, and rerun the consistency check.
6. A final reference-compliance matrix against the brief.

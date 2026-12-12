<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 reviews

Purpose: independent adversarial review of deep dives and integrated system artifacts before any status promotion. Reviews are advisory; the integrator decides and records dispositions.

## Independence wrapper

Every reviewer prompt carries the same rules:

- The reviewer cannot see other reviewers' findings.
- The reviewer stays strictly in the assigned role.
- Findings cite concrete file and line, with a failure mode and impact.
- The reviewer says plainly if the work is clean.
- No general commentary, no duplicate findings, no scope expansion.

## Dimensions

| Dimension | Question |
|---|---|
| Intent | Does it still serve the fixed brief? |
| Technical feasibility | Is the physics, sequence, and tolerance chain credible? |
| Autonomy realism | Is "autonomous" honest, with human fallbacks named? |
| Cost realism | Is the cost floor argued rather than asserted? |
| Maintainability | Can machines reach, diagnose, replace, and verify? |
| Regulation | What evidence and code pathway would be needed? |

## Human independent review

An AI review is not a human review. Before P-1 spend, one eligible human who did not write v1, the cost model or the P-1 plan completes [templates/human-independent-review.md](../templates/human-independent-review.md) with hashed current inputs and a signed disposition for every finding. Its output is a written findings list and a TBD budget line, not gate acceptance.

## Output

Each review is `reviews/NN-<dimension>.md` and states context, findings by severity, and a clean/not-clean verdict.

## Index

| File | Dimension | Findings | Blockers | Verdict | Status |
|---|---|---:|---:|---|---|
| [R1-intent-and-autonomy.md](R1-intent-and-autonomy.md) | Intent fidelity and autonomy realism | 12 | 4 | REVISE | historical original |
| [R2-technical-feasibility.md](R2-technical-feasibility.md) | Technical and regulatory feasibility | 17 | 6 | REVISE | historical original |
| [R3-integration-and-operability.md](R3-integration-and-operability.md) | Integration, economics, operability | 16 | 5 | REVISE | historical original |
| [R4-post-v1-readiness-review.md](R4-post-v1-readiness-review.md) | Post-v1 readiness, read-only | 22 | 6 critical | REVISE | dispositions applied (AI) - superseded by R5 follow-up |

R1-R4 are historical originals. All 67 raw finding IDs (62 distinct after five named duplicate pairs) are dispositioned only in [review-resolution.md](../system/review-resolution.md). R4 has seen v1; no human has reviewed current v1, and every disposition, including the R5 follow-up, is AI self-assessed. Pre-P-1 human independence is defined in [human-independent-review.md](../templates/human-independent-review.md).

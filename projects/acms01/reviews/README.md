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

## Output

Each review is `reviews/NN-<dimension>.md` and states context, findings by severity, and a clean/not-clean verdict.

## Index

| File | Dimension | Findings | Blockers | Verdict | Status |
|---|---|---:|---:|---|---|
| [R1-intent-and-autonomy.md](R1-intent-and-autonomy.md) | Intent fidelity and autonomy realism | 12 | 4 | REVISE | complete |
| [R2-technical-feasibility.md](R2-technical-feasibility.md) | Technical and regulatory feasibility | 17 | 6 | REVISE | complete |
| [R3-integration-and-operability.md](R3-integration-and-operability.md) | Integration, economics, operability | 16 | 5 | REVISE | complete |
| [R4-post-v1-readiness-review.md](R4-post-v1-readiness-review.md) | Post-v1 readiness, read-only | 22 | 6 critical | REVISE | fixed |

All 62 distinct findings are dispositioned in [review-resolution.md](../system/review-resolution.md). R4 has seen v1; no human has.

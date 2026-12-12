<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# R4 - Post-v1 readiness review

> **HISTORICAL ORIGINAL - an AI review of the then-current corpus.** Findings stay as written; current dispositions are owned only by [review-resolution.md](../system/review-resolution.md).

## Status

AI-authored review, concept-only, unvalidated, read-only, 2026-12-11. Role: post-v1 readiness. Branch `agy/acms01-wave1`, pre-fix v1 snapshot. Read: `BRIEF.md`, `system/*` including architecture v1, cost ledger, register, P-1/P0 plan, matrix, resolution, `goal-checks/FINAL.md`, `WAVE-1-SUMMARY.md`, `README.md`. Independence: no edits during the review; no sight of a later reviewer. Question: after the v1 revision, do the remaining records agree with the architecture, the cost arithmetic, the register and the gate ladder, and can the next decision be taken? No other edits. **Pre-correction snapshot:** the cost values quoted here are the pre-Wave-2 values (88.4%, 19.3x, 1,155,843); current values are 88.01%, 19.21x and 1,150,920 in architecture v1 section 12 and cost-baseline-register.csv.

**Limits:** read-only; no rig, house, instrument or quote exists; no human has reviewed v1; every disposition below is self-assessed by the fixing agent.

## Findings

All severities are `critical` or `high`. This historical review keeps ID, severity, finding and evidence; disposition, current v1 section and artifact are maintained only in [review-resolution.md](../system/review-resolution.md). All dispositions are AI self-assessed.

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| R4-01 | critical | The whole-life ledger omits fleet replacement, refits and major repairs across the term, and the utility correction; the owner total is therefore understated | s12 ledger rows; cost-ledger.csv lacks the lines |
| R4-02 | high | K01 is called "measured 4.02" although no measurement exists; the protocol says arithmetic | s12 KPI line, s18 K01 |
| R4-03 | critical | P-1 has seven lines and C1-C10 but ACMS-G2 requires plank/hatch and pump trials that P-1 does not contain; the red-line list omits them | s14 ACMS-G2, p0 plan s2-s3 |
| R4-04 | critical | The architecture builds two V0 houses but the P0 budget prices one; V0-U has no line or supervision cost | s17, p0 plan s6 |
| R4-05 | critical | The register has seven fields and no authority, owner, verification or safety/security column; eight IDs are prose only | s15, interface-register.csv header |
| R4-06 | critical | Cyber and privacy are one undifferentiated paragraph; no trust boundary, threat, control or acceptance row exists | s10 cyber paragraph |
| R4-07 | critical | Gate and ID namespaces collide: repository G0-G7 versus ACMS-G0-G7, and ACMS-I0xx versus ACMS-IF-0xx, without a namespace rule | s16, register IDs |
| R4-08 | high | FINAL, matrix and WAVE summary keep 891,177, 68.1%, 14.9x, 24.3x and 150 m2 after v1 corrected the ledger to 1,155,843, 88.4%, 19.3x, 30.1x and 132 m2 net | matrix s41/s45, FINAL s2e/s5, WAVE s3/s6 |
| R4-09 | high | The architecture says 312 mm but the P0 coupon still says 300 mm | s6, p0 plan T5 |
| R4-10 | high | V0 is stated as 107 net / 120 gross, but 107 net plus an 18 m2 MSL at the 15% cap is 125 gross; 120 undercounts gross and pushes MSL over the cap | s2, s6, p0 plan s4 |
| R4-11 | high | The 1.20 m pinch leaves no margin over the M2 diagonal and contradicts the 1.35 m pinch now in s6; T2 and C3 still prove 1.20 m | s6, p0 plan C3, T2 |
| R4-12 | high | A 0.95 t plank on a 1 t hoist plus 8% rigging is 1.026 t, over rating; the 68% figure ignored rigging | s6, resolution R2-01 |
| R4-13 | high | Area is 132 net, 150 gross and 168 in different records; dives and FINAL call 150 a net mansion case | s6, s12, FINAL s2e/s5, R1-06 |
| R4-14 | high | V2 has a room table but no build programme, gate or stop in the deployment path | s6 table, s17 |
| R4-15 | high | Cure and loading rules are absent, and the outage table has no buffer, shed or test | s6, s11 |
| R4-16 | high | Fleet spares and depot have no home or register row; depot-only storage contradicts the cluster store | s9 |
| R4-17 | high | Ground, foundation, roof uplift and gantry load paths have no interface rows | s6, register |
| R4-18 | high | P-1 failure coverage is weak: no plank/hatch, pump or washout negative case and no red-line rule for them | p0 plan s3, s8 |
| R4-19 | high | Telemetry has no lifecycle: no data class, rate, retention, ownership, deletion or audit | s10 |
| R4-20 | high | The resolution calls 45 IDs 45 findings although five pairs duplicate, overstating unique coverage | resolution table |
| R4-21 | high | ACMS-01 is absent from the repository root README and docs index, so the project is unreachable from the entry point | root README project list |
| R4-22 | high | The next action starts P-1 without an ACMS-G0 signature, although s16 says ACMS-G0 precedes physical work | FINAL s9, WAVE s7 |

## Clean

- The wall, buoyancy, joint, fire, panel and energy sections are internally consistent after v1.
- The owner ledger arithmetic closes to the printed total and the utility column is separated.
- Gate exits carry named human signers and blocked decisions.
- The register uses stable IDs and dates every TBD.
- The two-house P0 and V0-U artifact are the right scope for ACMS-G5 evidence.

## Verdict

**REVISE.** Six critical findings: the ledger omissions, the P-1/ACMS-G2 contradiction, the two-house budget, the missing register fields, undesigned cyber/privacy, and the gate/ID namespace collision. Sixteen high findings sit under them. The fixes are applied in v1 and the named artifacts; nothing is built and no human has reviewed the result.

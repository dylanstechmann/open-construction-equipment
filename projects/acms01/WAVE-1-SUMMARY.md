<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 Wave 1 handoff summary

**Status:** AI-authored, concept-only, uncommitted fix wave, 2026-12-11, branch `agy/acms01-wave1`, uncommitted tree. **Nothing is committed, pushed, tagged, built or validated.** No gate is passed. R4 is the fourth AI review; no human has reviewed any output. No evidence grade A (measured) or B (tested) exists.

## 1. What was produced

The wave produced a complete paper corpus against the fixed [BRIEF.md](BRIEF.md):

- 1 verbatim brief, 1 project README, 2 templates.
- 9 deep dives, one per assigned question, from precedent through economics and fleet control.
- 9 goal checks, all `PASS WITH DRIFT`; several record `Not met` on core intent rows without blocking integration.
- 4 independent adversarial reviews: R1 intent/autonomy, R2 technical/regulatory feasibility, R3 integration/operability, R4 post-v1 readiness. All four return `REVISE`.
- Architecture v0 (now superseded) and v1 (current).
- Gap audit with 15 numbered drift findings, 11 missing-work items, 15 cross-dive contradictions and a `FAIL` verdict.
- Synthesis log with 21 conflict dispositions, 3 reconciliations and 10 ranked weak joints.
- 49-row interface register with 12 fields, stable IDs and review dates on every TBD.
- 62-distinct-finding review resolution: 56 `FIXED`, 6 `ACCEPTED WITH GATE`, 0 `PARTIAL`, no finding dropped.
- Reference compliance matrix: 28 rows, **2 MET / 18 PARTLY / 8 NOT MET**, verdict `DOES NOT SERVE`.
- P-1/P0 plan: nine P-1 test lines with acceptance targets and costs, and a 16-month P0 two-house sequence.

Every number is `target`, `assumption`, `TBD`, or an arithmetic pin. External facts are cited at C; internal arithmetic is asserted at D. The check suite validates file behaviour only.

## 2. Three strongest results

1. **The cost is honest and self-falsifying.** v1 restores the materials-plus-energy floor as the governing KPI, prints the hard numerator, publishes the worsened arithmetic and records its own miss. The corpus is harder on itself than the earlier v0.
2. **The interface-first platform is a real architecture.** MSL before rooms, SAC classes, coded couplers, cartridge bays, a 49-row register, and gates with named human signers. The access rule is enforced, not decorative.
3. **P-1 converts prose into falsifiable tests.** Nine lines cover couplers, gallery, metrology, seeded faults, wall coupon, fire, panel AIC, plank/hatch handling and batch/pump washout, each with an acceptance target, a gate and a cost. It is the right first spend.

## 3. Three decisive weaknesses

1. **No evidence exists.** Nothing is built, measured or tested. The 56 `FIXED` labels mean a sentence exists in v1, not that a failure mode is retired. R4 has seen v1; no human has; every fix is a self-assessed AI disposition.
2. **Cost misses the brief badly.** The house is 88.4% of conventional all-in at 30 years and 102.2% at 60, with construction at 4.02x the floor and hard 3.16x, 19.3x over 30 years and 30.1x over 60. Housing is not "extremely inexpensive" and does not approach bulk materials plus energy. M1 at 50% is missed by 38.4 points.
3. **Maintenance still ends in human trades, and autonomy is deferred.** Refrigerant, major electrical and structural repair remain human by design; the fleet, depot, dock and work order do not exist. The unsupervised house is a precondition for P2, not an achievement.

A fourth weakness sits under all three: the whole loop has never been exercised. The two closing interfaces, the joint and the coupler, are exactly what P-1 has not yet tested.

## 4. Entry point and cost

The documented entry is **P-1**, 13 weeks, nine bench and proxy lines on three sites. P-1 costs USD 868,000-1,389,000 including 12% contingency. P-1 exits at ACMS-G2 and must pass or carry a written waiver signed by the owner, engineer and independent reviewer that names the residual and compensating measure and expires at P1; any red C1-C12 holds ACMS-G2.

**P0** follows only after ACMS-G2: two 107 m2 net / 125 m2 gross V0 houses, the supervised sequence house and V0-U on the adjacent pad, months 4-16, F2 finish, all services installed, then a 12-week maintenance shakedown. P0 alone costs USD 1.8285M-2.875M; P-1 plus P0 totals **USD 2.6965M-4.264M** and 16 months. Dominant costs are the mock bay and structural coupon, fire furnace time, the second house and supervised labour.

Before P-1, **ACMS-G0 and ACMS-G0F are unsigned**. The owner must accept V0-V4 scope, the 60-year life and the floor KPI. ACMS-G0F (finance and offtake) precedes ACMS-G1. Sixteen OD items remain open, including the MSL premium, the mass caps and the residual cost provision.

## 5. Review record

Four reviews, all `REVISE`: **4 blockers in R1, 6 in R2, 5 in R3, 6 critical in R4**, 21 in total. They found a shell-only sequence, unquantified residual trades, machine-hours hiding human hours, a redefined cost goal, a split cassette that could not pass its hatch, a bunker structure with no uplift case, an open fire compartment, a 12 m2 legal basis for a 600 m2 bunker, an undersized feed, half the real machine hours, a fleet BOM orders of magnitude low, an unpriced 12% premium, and P0 placed before its prerequisites. R4 found the cost ledger incomplete, the register without authority and safety fields, cyber and privacy undesigned, P-1 contradicting ACMS-G2, and two houses built on one house's budget. The resolution claims all 62 distinct findings closed or gated; only a human review can test that claim.

## 6. Corrected cost headline

Owner path, 30 years: all-in **USD 1,155,843, 88.4% of conventional** (1,307,707), hard **70.2% of conventional hard**, construction **4.02x the USD 59,905 floor** and hard **3.16x**, 30-year **19.3x**; the 60-year all-in is **30.1x** at **102.2%** of conventional (1,764,847). M1 at 50% is missed by 38.4 points. The gap to the floor is USD 1,095,938 over 30 years. Utility finance gives 79.1% and 17.3x at 30 years, or 91.9% and 27.1x over 60 years; the tariff must pass it through. This replaces the v0 claim of 54% and 59%.

## 7. Exact next decision for the owner

**Sign ACMS-G0 and ACMS-G0F (V0-V4 scope, 60-year life, floor KPI; finance and offtake), authorize and fund P-1 T1-T9 at USD 868,000-1,389,000 for 13 weeks, and commission one human independent review of v1 and the cost model. Do not authorize P0 concrete until ACMS-G2. Accept 88.4% all-in at 30 years (102.2% at 60), 19.3x over life, 4.02x construction and hard 3.16x as the current headline, not as success.**

If P-1 is not funded, the corpus remains a research agenda. No further prose closes the cost or autonomy rows.

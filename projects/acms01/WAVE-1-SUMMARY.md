<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 Wave 1 handoff summary

**Status:** AI-authored concept corpus on `agy/acms01-wave1`; unreleased; see Git history for exact commit; no physical build/test or gate passed; publication does not authorize construction, sign gates, or update the default branch. ACMS-G3 closes at the P0-S0 exit (week 17); the ACMS-G5A audits complete after the P0-S8 shakedown. **Wave 2 cost/model corrections are applied on top of Wave 1; the cost figures below are the corrected arithmetic.** Only automated document tests exist; nothing is physically built, measured, installed or released. R4 is the fourth AI review; no human has reviewed current v1; R5 fixes are AI self-assessed. No evidence grade A (measured) or B (tested) exists.

## 1. What was produced

The wave produced a complete paper corpus against the fixed [BRIEF.md](BRIEF.md):

- 1 verbatim brief, 1 project README, 4 templates.
- 9 deep dives, one per assigned question, from precedent through economics and fleet control.
- 9 goal checks, all `INTEGRATED WITH UNRESOLVED DRIFT`; all eight `Not met`/`Not met here` rows are open-unaccepted in a drift register, and no `Not met` row is evidence or owner acceptance.
- 1 unsigned [safety-case v0](system/safety-case-v0.md), 1 [gate decision register](system/gate-decision-register.csv) with all 12 ACMS gates `unsigned`, and 1 [gate acceptance template](templates/gate-acceptance.md).
- 4 independent adversarial reviews: R1 intent/autonomy, R2 technical/regulatory feasibility, R3 integration/operability, R4 post-v1 readiness. All four return `REVISE`.
- Architecture v0 (now superseded) and v1 (current).
- Gap audit with 15 numbered drift findings, 11 missing-work items, 15 cross-dive contradictions and a `FAIL` verdict.
- Synthesis log with 21 conflict dispositions, 3 reconciliations and 10 ranked weak joints.
- 61-row interface register with 13 fields, stable IDs, a mandatory verification gate and evidence artifact on every row, and review dates on every TBD; four normative evidence, data, cyber and incident documents.
- 67-raw-ID review resolution (named-pair distinct count of 62 is an estimate): 60 raw `FIXED`, 7 raw `ACCEPTED WITH GATE`, 0 `PARTIAL`, no finding dropped.
- Reference compliance matrix: 28 rows, **2 MET / 18 PARTLY / 8 NOT MET**, verdict `DOES NOT SERVE`.
- P-1/P0 plan: ten P-1 test lines with acceptance targets and costs, and a 16-month P0 two-house sequence; T10 two-machine coordination and recovery precedes V0-U.

Every number is `target`, `assumption`, `TBD`, or an arithmetic pin. External facts are cited at C; internal arithmetic is asserted at D. The check suite validates file behaviour only.

## 2. Three strongest results

1. **The cost is honest and self-falsifying.** v1 restores the materials-plus-energy floor as the governing KPI, prints the hard numerator, publishes the worsened arithmetic and records its own miss. The corpus is harder on itself than the earlier v0.
2. **The interface-first platform is a real architecture.** MSL before rooms, SAC classes, coded couplers, cartridge bays, a 61-row register, and gates with named human signers. The access rule is enforced, not decorative.
3. **P-1 converts prose into falsifiable tests.** Ten lines cover couplers, gallery, metrology, seeded faults, wall coupon, fire, panel AIC, plank/hatch handling, batch/pump washout and two-machine coordination/recovery, each with an acceptance target, a gate and a cost. It is the right first spend.

## 3. Three decisive weaknesses

1. **No evidence exists.** Nothing is built, measured or tested. The 56 `FIXED` labels mean a sentence exists in v1, not that a failure mode is retired. R4 has seen v1; no human has; every fix is a self-assessed AI disposition.
2. **Cost misses the brief badly.** The house is 88.01% of conventional all-in at 30 years and 101.88% at 60, with construction at 4.02x the floor and hard 3.16x, 19.21x over 30 years and 30.01x over 60. Housing is not "extremely inexpensive" and does not approach bulk materials plus energy. M1 at 50% is missed by 38.01 points.
3. **Maintenance still ends in human trades, and autonomy is deferred.** Refrigerant, major electrical and structural repair remain human by design; the fleet, depot, dock and work order do not exist. The unsupervised house is a precondition for P2, not an achievement.

A fourth weakness sits under all three: the whole loop has never been exercised. The two closing interfaces, the joint and the coupler, are exactly what P-1 has not yet tested.

## 4. Entry point and cost

The documented entry is **P-1**, 13 weeks, ten bench and proxy lines on three sites. P-1 costs USD 1,002,000-1,613,000 including 12% rounded contingency. P-1 exits at ACMS-G2 and must pass or carry a written waiver signed by the owner, engineer and independent reviewer that names the residual and compensating measure and expires at P1; any red C1-C12 holds ACMS-G2.

**P0** follows only after ACMS-G2: two 107 m2 net / 125 m2 gross V0 houses, the supervised sequence house and V0-U on the adjacent pad, months 4-16, F2 finish, all services installed, then a 12-week maintenance shakedown. P0 alone costs USD 1.8285M-2.875M; P-1 plus P0 totals **USD 2.8305M-4.488M** and 16 months. Dominant costs are the mock bay and structural coupon, fire furnace time, the second house and supervised labour.

Before P-1, **all ACMS gates are unsigned** and tracked in the [gate decision register](system/gate-decision-register.csv); the [finance term sheet](templates/finance-term-sheet.md) is the ACMS-G0F input. The owner must accept V0-V4 scope, the 60-year life and the floor KPI, and must issue/complete the ACMS-G0F term sheet and offtake covenant before signing ACMS-G0F. ACMS-G0F precedes ACMS-G1. V3-V4 acceptance is TBD research scope, not released scope. Sixteen OD items remain open, including the MSL premium, the mass caps and the residual cost provision.

## 5. Review record

Four reviews, all `REVISE`: **4 blockers in R1, 6 in R2, 5 in R3, 6 critical in R4**, 21 in total, plus the R5 specialist follow-up subset. They found a shell-only sequence, unquantified residual trades, machine-hours hiding human hours, a redefined cost goal, a split cassette that could not pass its hatch, a bunker structure with no uplift case, an open fire compartment, a 12 m2 legal basis for a 600 m2 bunker, an undersized feed, half the real machine hours, a fleet BOM orders of magnitude low, an unpriced 12% premium, and P0 placed before its prerequisites. R4 found the cost ledger incomplete, the register without authority and safety fields, cyber and privacy undesigned, P-1 contradicting ACMS-G2, and two houses built on one house's budget. The resolution claims all 67 raw finding IDs closed or gated under five named duplicate pairs, giving 62 distinct IDs; the distinct count is a named-pair estimate, and the separate R5 51-finding follow-up is recorded separately. Only a human review can test the claim.

## 6. Corrected cost headline

Owner path, 30 years: all-in **USD 1,150,920, 88.01% of conventional** (1,307,707), hard **70.2% of conventional hard**, construction **4.02x the USD 59,905 floor** and hard **3.16x**, 30-year **19.21x**; the 60-year all-in is **30.01x** at **101.88%** of conventional (1,764,847). M1 at 50% is missed by 38.01 points at 30 years; the 60-year owner miss is 51.88 points and utility misses are 27.26 at 30 years and 40.89 at 60. The gap to the floor is USD 1,091,015 over 30 years. Utility finance gives 77.26% and 16.87x at 30 years, or 90.89% and 26.78x over 60 years; the tariff must pass it through. This replaces the v0 claim of 54% and 59%.

## 7. Exact next decision for the owner

**Sign ACMS-G0 (V0-V4 scope, 60-year life, floor KPI, [safety-case v0](system/safety-case-v0.md) issued), issue and complete the ACMS-G0F term sheet and offtake covenant, then sign ACMS-G0F; commission one human independent review of v1, the cost model and the P-1 plan using [the human review template](templates/human-independent-review.md), with written findings and a signed disposition, before P-1 spend; authorize and fund P-1 T1-T10 at USD 1,002,000-1,613,000 for 13 weeks. Do not authorize P0 concrete until ACMS-G2. Accept 88.01% all-in at 30 years (101.88% at 60), 19.21x over life, 4.02x construction and hard 3.16x as the current headline, not as success.**

If P-1 is not funded, the corpus remains a research agenda. No further prose closes the cost or autonomy rows.

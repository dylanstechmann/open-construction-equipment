<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 final goal check

## 1. Status and inputs

Concept-only, AI-authored, 2026-12-11, branch `agy/acms01-wave1`, uncommitted tree. R4 read-only review 2026-12-11; critical and high fixes applied; nothing is built, measured, tested, committed, pushed, tagged or released. This is the explicit return to `BRIEF.md` that the brief demands (lines 36-37): after nine dives and one integration, does the corpus still serve autonomous construction and maintenance of complete, high-quality buildings, cheap enough that mansion-like housing is no longer scarce?

Read in full: brief, README, nine dives and goal checks, templates, R1-R3, v0 and v1, gap audit, resolution, P-1/P0 plan, matrix, register, synthesis log and the OCE/BUNKER boundary docs. Grades: A measured, B tested, C cited, D asserted. The test is fidelity to the brief; a polished nearby project is failure (line 37).

## 2. The five original intent tests

### 2a. Complete, high-quality buildings, not shells or crude structures - NOT MET

No complete building exists. v1 defines S4B fit-out, finish classes F1-F3, cleaning standard C1, CAX commissioning, certificate of occupancy and handover, and says shell or systems alone never satisfy completion (v1 section 4). That closes the design defect R1-01 found in v0. It does not produce a building: V0 is a 107 m2 target, P0 is the first sequence, and there is no plan set. Quality benchmark Q12-Q21 is a target table with no test assembly, furnace report, acoustic test or sample card.

### 2b. Integrated MEP installed by machines - PARTLY

This is the corpus's best mechanism. The two-layer building, MSL before rooms, cartridges, keyed couplers, 40 kg insertion and 250 kg caps, test ports and LOTO form a genuine machine-installation architecture (v1 sections 6, 8; DD02, DD05). Every S4B step is machine-assigned. But the sequence ends in human acts: energization needs an electrician's permit, a metrology operator runs the tracker for three hours per house, the CAX and building official sign, and P0 hookup is human by design (v1 sections 6, 8, 14). The modules are placed by an unbuilt manipulator into an unbuilt bay.

### 2c. Autonomous, non-destructive lifelong maintenance - NOT MET

The design is real: 16 task families, SAC classes, 1.35 m pinch routes, cartridges, sealed waste, cluster stores, condition tiers, E1/E2 records and 0.9 seeded-fault recall as an ACMS-G7 target (DD06; v1 sections 6, 9). No routine family needs a wall opened. But the brief is explicit: a building maintainable only by human trades has missed the goal (line 29). v1 keeps refrigerant, major electrical and structural repair human, plus gas if enabled, bounded at one non-structural visit per five years and eight specialist hours, a `target` with an `assumption` exclusion (v1 section 5). Only structure is irreducible. No fleet, depot, dock or work order exists.

### 2d. Real-world variability, codes, inspections, wear - PARTLY

v1 names exclusions instead of absorbing them: slope above 15%, water table above 1.5 m, rock within 1 m, fill over 3 m, urban infill below 0.2 ha (v1 section 17). Excluded sites need a raft, geotech and site-specific ACMS-G3. Weather loss is a climate table and a required shelter. Codes are one Florida fiction plus short EU/UK/Japan notes; transplant is deferred to ACMS-G6 and the V3 rerun to before P4 (v1 section 14). Inspection stays human by law; DD07 concedes a robot replaces the walk and much measurement, never the seal. The first site is benign greenfield.

### 2e. Extremely inexpensive mansion-like housing - NOT MET

The corrected arithmetic is decisive and self-published: owner 30-year all-in USD 1,155,843, 88.4% of conventional, construction 4.02x the materials-plus-energy floor and hard 3.16x, 19.3x over 30 years, 30.1x over 60 years, and the 60-year all-in is 102.2% of conventional; M1 at 50% is missed by 38.4 points (v1 section 12; cost-ledger.csv). The floor is USD 59,905, USD 66,349 with the MSL premium and USD 94,254 at the fuller floor; the gap to the floor is USD 1,095,938 over 30 years. Utility finance is 79.1% at 30 years and 91.9% over 60. Finance and land dominate the all-in (DD08 section 4.9), so a cheaper build cannot converge on the floor over life. The "mansion" is a 132 m2 net house for the cost case; the only 25% case is a 600 m2 V2 built after P2, with no detail model.

## 3. Whole-loop test

The six stages are named and joined by a 49-row register, more than most nearby work. The loop breaks in four places.

1. The joint and coupler, the interfaces that make the loop closed rather than adjacent, are unproven. P-1 tests them, but T1-T9 are unfunded.
2. S4B depends on P-1 and P0, so the only path from shell to occupied building is unexercised.
3. S5 has no fleet, depot, dock or work order; the stage is a diagram plus a task table.
4. The material loop is linear and the cost loop never closes: the return leg is TBD and life beyond 60 years is unmodelled.

The loop also breaks organizationally. No supplier exists for the suite, couplers or fleet; v1 plans integrators but names none. No robot signs, and nothing has been handed S3 to S4 or S4B to S5.

## 4. Evidence-grade test

There is no A and no B anywhere. Every number is `target`, `assumption`, `TBD`, or an arithmetic pin; `measured` appears only as a negative. External facts are C at best; vendor figures are labelled claims (DD04 section 10). Internal arithmetic (206 hours, 4.02x, 88.4%, the 0.75M fleet BOM, 5 mm closure, 60-year life) is D. The 56 FIXED dispositions mean a sentence exists, not that the problem is solved; six findings are `ACCEPTED WITH GATE` (review-resolution). The check suite proves file behaviour, not building behaviour. A reader who wants a fact about the system has none.

## 5. Drift test

| Drift | Source | Status |
|---|---|---|
| Build one supervised, no autonomy exit | DRIFT-01 | Narrowed by caps; open. |
| Near-site factory becomes the site | DRIFT-02 | Open; site is assembly. |
| Maintenance left to trades | DRIFT-05 | Narrowed; open, row NOT MET. |
| Benign site | DRIFT-07 | Half closed; urban and poor-soil cases absent. |
| US-only regulation | DRIFT-08 | ACMS-G6 transplant gate, open. |
| Vendor claims unearned | DRIFT-09 | Narrowed; homepages cited. |
| Every autonomy level a ceiling | DRIFT-13 | Still all ceilings. |

Closed on paper: DRIFT-03 (S4B), 04 (floor KPI), 06 (geometry), 10 (V3 rerun), 11 (Q12-Q21), 12 (load schedule), 14 (boundary), 15 (split columns).

Live review residuals stay open or gated: R1-11/R2-05 (V3 legal basis), R2-02 (buoyancy), R2-08 (rail foundation), R2-17 (sealant route), R3-06 (term sheet), R3-09 (supplier base).

Two live drifts are unregistered. A 132 m2 net house is called mansion-grade while the only cheap case is an unbuilt 600 m2 mansion. R4 has seen v1; no human has, so every FIXED is still an AI disposition.

## 6. What the work does well

- Access-first is real: MSL before rooms, SAC classes, no asset without an access class.
- The accounting is honest: human hours are the denominator, the floor multiple is restored, the worsened 88.4% is published.
- The review response is exhaustive: 62 distinct findings, 56 fixed, six gated, none dropped.
- Physical detail exists: wall section, buoyancy, joint schedule, shutter, panel AIC.
- P-1 is the right shape: nine falsifiable lines, targets, costs and a stop rule before concrete.
- Boundaries are clean: settlement import marked, BUNKER non-habitable, OCE a carrier only.

## 7. What must be true before this can be called a served brief

- One V0 house built pad to certificate of occupancy, with finish, clean and handover.
- P-1 green on couplers, 5 mm closure, 15-minute swap, wall coupon, plank/hatch handling, pump and washout, shutter, battery enclosure and panel AIC.
- Construction at or below 4.0x the floor and falling, with CA-01 and CA-02 evidence.
- The residual bound demonstrated, not targeted.
- One unsupervised V0 with zero unprotected entries, a signed ODD and measured hours below the P0 cap.
- B-grade test reports and A-grade P0 data for the four interfaces that decide the matrix.
- One written 104.11 or 1205 determination, and the V3 rerun before any bunker claim.
- A human review of v1 and the cost model by someone who did not write them; R4 is the fourth review and it is AI.

## 8. Overall verdict

**DOES NOT SERVE.**

I agree with the matrix's verdict and count: 2 MET, 18 PARTLY, 8 NOT MET, and the eight NOT MET rows are exactly the requirements the brief makes decisive. I agree less with its two MET rows: "maintenance designed with the build" is a design rule and "separate from settlement-sim" is project hygiene, so the count flatters the corpus. The matrix is also generous on "hands-on minimized" and "quality", both PARTLY on unbuilt modules and unmeasured targets. This is not a near-miss: cheapness and autonomous maintenance are both NOT MET and no building exists. Calling the corpus served because the documents cohere would be the "polished nearby project" failure. SERVES WITH MAJOR GAPS would need cost and residual evidence; the loop's closing interfaces are unbuilt.

## 9. Recommended next wave

1. Sign ACMS-G0 and ACMS-G0F before P-1: V0-V4 scope, 60-year life, floor KPI; finance and offtake.
2. Fund and build P-1 T1-T9. Every gate above ACMS-G0 depends on the coupler, joint, wall, plank, pump, shutter and panel.
3. Commission a human independent review of v1 and the cost model. R4 is the fourth review but it is AI, every disposition is self-assessed, and the deciding number is 88.4% at 30 years and 102.2% at 60.
4. Execute CA-01 and CA-02: pilot BOM and a 12-month time study. Cost rests on guesses.
5. Build one supervised V0 house through S4B. Finish is untested and the shell defect is fixed only on paper.
6. Run the unsupervised V0-U house with human-hour measurement. The caps are estimates.
7. Only then P2M mansion and the V3 legal rerun. The cheap and bunker claims depend on sketches.

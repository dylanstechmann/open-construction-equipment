<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 review resolution

**Status:** AI-authored disposition record, concept-only, 2026-12-11. Every R1-R4 finding is listed. R4 has seen v1; no human has. `FIXED` means the change exists in [architecture-v1.md](architecture-v1.md) at the named section. `ACCEPTED WITH GATE` means the residual is accepted here with a named gate, signer, and missing evidence. `PARTIAL` means a change exists and named work remains. No finding is dropped.

**Counts:** 56 FIXED, 6 ACCEPTED WITH GATE, 0 PARTIAL across 62 distinct findings (45 R1-R3 IDs collapse to 40 distinct; R4 adds 22). Corrected headline: owner 30-year all-in 88.4% of conventional, construction 4.02x the materials-plus-energy floor (hard 3.16x), 19.3x over 30 years, 30.1x over 60. Biggest remaining blocker: the cost gap of USD 1,095,938 over 30 years, closable only by CA-01..03 evidence.

| ID | Disposition | v1 change | Residual risk | Closing evidence |
|---|---|---|---|---|
| R1-01 | FIXED | s4 S4B stage, finish class, clean, CAX, CO signer, completion definition | Finish quality unproven | P0 room release and signed sample card |
| R1-02 | FIXED | s5 residual table with frequency, prep, specialist hours, response, closure, signer, bound | Hours are targets | 12-month work-order audit, ACMS-G7 |
| R1-03 | FIXED | s10 human h/m2 and interventions, caps, budget, unsupervised V0, ACMS-G5 at P2 | Caps are estimates | P0-P2 time study and intervention log |
| R1-04 | FIXED | s12 floor multiple is KPI; 50% is M1; every phase lowers | No evidence yet | ACMS-G0 acceptance, per-phase ledger |
| R1-05 | FIXED | s12 hard numerator printed, hard defined once, percentages corrected to 70.2/88.4 | Conventional baseline is synthetic | ACMS-G1 BOM audit |
| R1-06 | FIXED | s6 single geometry, net/gross stated; s12 premium costed at 17,160 | V1 geometry unbuilt | ACMS-G2 mock-up at 132 m2 net |
| R1-07 | FIXED | s12 fleet BOM 0.5-1M per 5,000 m2, 7-year, 4,322/year | BOM is a target | ACMS-G3 fleet cost audit |
| R1-08 | FIXED | s7 Q12-Q21 benchmark, DnT,w+Ctr 45-50, fire, impact, finish, durability | No test assembly | ACMS-G4A furnace and field tests |
| R1-09 | FIXED | s5 refrigerant swap plus signature, gas out, only structure irreducible | Quick-connect untested | P-1 bench, ACMS-G7 trade audit |
| R1-10 | FIXED | s17 P2M mansion with basement; V4 before P3; V5 excluded | P2M unmodelled in detail | P2M cost ledger and ACMS-G2 basement detail |
| R1-11 | ACCEPTED WITH GATE | s14, s17 V3 rerun before P4, seven exit items, non-habitable | 600 m2 basis still absent | ACMS-G6: 600 m2 determination; AHJ and EOR sign |
| R1-12 | FIXED | s12 60-year case with refits, 30.1x stated | 60-year data absent | OD-15 durability program, ACMS-G2 |
| R2-01 | FIXED | s6 planks at or below 0.85 t, SAC-1, 1.25 t hoist, 5.2 t pods SAC-2 | Plank joint untested | ACMS-G2 payload and 100-passage trial |
| R2-02 | ACCEPTED WITH GATE | s6 roof depth, 20 kPa buoyancy, 120 anchors at 2.2 m at 150 kN (1.5x uplift), separate cover, duty/standby pumps | Water table is assumed | ACMS-G3: geotech and load test; geotech and EOR sign |
| R2-03 | FIXED | s6 one joint schedule, Q2 after closure, tracker 3 h/540 USD, P0 threshold | 5 mm closure unproven | P-1 metrology trial, ACMS-G2 |
| R2-04 | FIXED | s8 60-minute shutter and latch per bay, 90-minute battery enclosure, damper | Shutter cycle untested | ACMS-G4A 20,000-cycle and fire test |
| R2-05 | ACCEPTED WITH GATE | s14 same as R1-11; s17 P4 exit | Permit path absent | ACMS-G6 determination; AHJ, EOR, fire marshal sign |
| R2-06 | FIXED | s11 load schedule, 200-1,600 kVA, buffer, generator, outage | Loads are targets | ACMS-G4A instrumented peak |
| R2-07 | FIXED | s6 15%/12% cap, counted projection, fleet floor | V0 still tight | ACMS-G2 area survey |
| R2-08 | ACCEPTED WITH GATE | s6 rail beams, piles, 2 mm settlement, height wind limit | Rail foundation undesigned | ACMS-G3: pile load and track survey; competent person signs |
| R2-09 | FIXED | s6 312 mm total, 250 shell, 50 cavity, ties, cover, 0.58 t/m2 | Pump pressure unproven | ACMS-G2 wall mock-up and pump trial |
| R2-10 | FIXED | s4 MC-11 pump, s12 206 hours and 14,131 capital | 218 h with cleanup not repriced | ACMS-G3 12-month time study |
| R2-11 | FIXED | s10 PLr d build, PLr c/MPL c occupied, barrier fallback | Rating unverified | ACMS-G5 PLr validation |
| R2-12 | FIXED | s8 IEC 61439/UL 67, withstand, AIC, coordination | Assembly untested | ACMS-G4B type-test reports |
| R2-13 | FIXED | s7 DnT,w+Ctr 45-50; s6 eleven 20 kg battery modules | Wall assembly untested | ACMS-G4A field acoustic test |
| R2-14 | FIXED | s6 two-stair pressurized core, Type A/B, 100-125 A | Core layout absent | P3 core design, ACMS-G4B |
| R2-15 | FIXED | s17 seasonal loss by climate, shelter, named exclusions | Losses are assumptions | P0-P1 weather log |
| R2-16 | FIXED | s15, interface-register.csv: 13 actors, 3 splits, CTL-01 carrier | Rows are targets | ACMS-G0 register review |
| R2-17 | ACCEPTED WITH GATE | s7 sealed versus gasketed, access, 1% decay/10 min; s9 access | Sealant renewal remains | ACMS-G7 sealant route; LDP and insurer sign |
| R3-01 | FIXED | s12 206 hours, 49 sets, 155M capex, 7.7% capital | Utilization unproven | ACMS-G3 time study |
| R3-02 | FIXED | s12 m2-scaled fleet BOM and 4,322/year | Cluster BOM is a target | ACMS-G3 fleet audit |
| R3-03 | FIXED | s4 MC-11, s8 silo, water, washout, 45 kW, register ACMS-IF-031 | Pump trial absent | ACMS-G2 pump and washout trial |
| R3-04 | FIXED | s6 Q2 after gasket closure; P0 threshold matches | Closure unproven | 50-joint P-1 trial and 100-joint field survey at G3 |
| R3-05 | FIXED | s12 premium in materials, 17,160, ACMS-G2 exit number | Premium is a target | ACMS-G2 accepted number |
| R3-06 | ACCEPTED WITH GATE | s12 owner and utility columns, no mix; s16 ACMS-G0F | No term sheet | G0F term sheet and covenant; owner and lender sign |
| R3-07 | FIXED | s12 baseline 44.8/m2-y at 132 net, 67.6/42.1/29.8 at 60/85/97% | Baseline is synthetic | ACMS-G7 work-order audit |
| R3-08 | FIXED | s9 access, waste, spares, refurb; s15 ACMS-IF-015, ACMS-IF-027, ACMS-IF-028 | Access rows are targets | ACMS-G2 access check |
| R3-09 | ACCEPTED WITH GATE | s13 integrators, rent/buy, second source, qualification | No supplier named | ACMS-G3 supplier qualification; supply lead signs |
| R3-10 | FIXED | s11 combined load per variant, separate services | Loads are targets | ACMS-G4A metered peak |
| R3-11 | FIXED | s14, s17 P-1 bench, passages, swap, metrology, seeded faults; P0 additions | P-1 not built | P-1 exit at ACMS-G2 |
| R3-12 | FIXED | s14, s16 CA-01 ACMS-G1, CA-02 ACMS-G3, CA-03 ACMS-G7 with signers | Tests not run | Gate artifacts |
| R3-13 | FIXED | s18 one instrument per KPI, phase scope, disposition; s10 | Instrument cost | KPI audit at each gate |
| R3-14 | FIXED | s9 120 m2 store, 600 m2 refurb shop per 50,000 m2 | Sizing unproven | ACMS-G7 spares audit |
| R3-15 | FIXED | s12 multipliers with base and floor stated | Conventional base synthetic | ACMS-G1 ledger audit |
| R3-16 | FIXED | s15 TBD dates, ACMS-IF-029 return leg | Dates may slip | ACMS-G0 register review |

## Counts reconciliation

R1-R3 carry 45 finding IDs. Five pairs are duplicates: R1-11/R2-05, R2-03/R3-04, R1-07/R3-02, R2-06/R3-10, R2-10/R3-01. Merging the pairs gives 40 distinct findings: 34 FIXED and 6 ACCEPTED WITH GATE (the R1-11/R2-05 pair is one accepted finding). R4 adds 22 distinct findings, all FIXED. Total: 62 distinct findings, 56 FIXED, 6 ACCEPTED WITH GATE, 0 PARTIAL. No ID is dropped; duplicate pairs stay listed above with a shared disposition. All dispositions are AI self-assessed.

## R4 post-v1 readiness findings

R4 is a read-only review dated 2026-12-11 recorded in [reviews/R4-post-v1-readiness-review.md](../reviews/R4-post-v1-readiness-review.md). All 22 are FIXED in v1; the dispositions are self-assessed.

| ID | Disposition | v1 change | This-wave artifact |
|---|---|---|---|
| R4-01 | FIXED | s12 omissions corrected, ledger printed; s22 | cost-ledger.csv, p0-budget.csv |
| R4-02 | FIXED | s12/s18 K01 called arithmetic, not measured | kpi-protocol s7 |
| R4-03 | FIXED | s14 P-1 nine lines, C1-C12, red holds ACMS-G2 | p0 plan s2-s3 |
| R4-04 | FIXED | s17 two V0 houses, P0 exit ACMS-G5A, V0-U ACMS-G5 artifact | p0 plan s4, s6 |
| R4-05 | FIXED | s15 12 fields, 49 rows register with authority, owner, verification, safety | interface-register.csv |
| R4-06 | FIXED | s10 trust boundaries, controls, threat table, privacy rule | register ACMS-IF-036..041 |
| R4-07 | FIXED | s14-s16 ACMS gates and ACMS-IF IDs | architecture, register |
| R4-08 | FIXED | s12 88.4/102.2/19.3/30.1 supersede the summary values | matrix, FINAL, WAVE summary |
| R4-09 | FIXED | s6 312 mm wall; P0 coupon matches | p0 plan T5 |
| R4-10 | FIXED | s2/s6 V0 107 net / 125 gross, 15% cap holds | p0 plan s4 |
| R4-11 | FIXED | s6 1.35 m pinch; T2 proves it | p0 plan C3, T2 |
| R4-12 | FIXED | s6 0.85 t plank, 1.25 t hoist, 68% | p0 plan T8 |
| R4-13 | FIXED | s6/s12 132 net / 150 gross, ledger per 132 net | FINAL 2e |
| R4-14 | FIXED | s6 room programme, s17 P2M | architecture s6, s17 |
| R4-15 | FIXED | s6 cure and loading, s11 outage table | architecture |
| R4-16 | FIXED | s9 store, refurb shop, depot | register ACMS-IF-042 |
| R4-17 | FIXED | s6 ground and structure interface | register ACMS-IF-032..035 |
| R4-18 | FIXED | s14 C11/C12 and refusal cases | p0 plan T8, T9, s8 |
| R4-19 | FIXED | s10 telemetry lifecycle, rates, retention, ownership | register ACMS-IF-040/041 |
| R4-20 | FIXED | counts reconciliation above | review-resolution, reviews README |
| R4-21 | FIXED | ACMS-01 linked from root and project index | root README, project README |
| R4-22 | FIXED | ACMS-G0 first in next action | FINAL s9, WAVE s7 |

## Accepted-gate register

| ID | Gate | Signer | Missing evidence | Date |
|---|---|---|---|---|
| R1-11/R2-05 | ACMS-G6 | AHJ, EOR | 600 m2 V3 determination, egress, smoke, discharge, dewatering | Before P4 entry |
| R2-02 | ACMS-G3 | Geotechnical engineer, EOR | Water table, 120-anchor pull test at 2.2 m/150 kN, buoyancy calc | Before V3 foundation |
| R2-08 | ACMS-G3 | Competent person, EOR | Rail pile load, settlement survey | Before gantry erection |
| R2-17 | ACMS-G7 | LDP, insurer | Sealant route and renewal sample | Before maintenance release |
| R3-06 | ACMS-G0F | Owner, lender or utility | Term sheet, offtake covenant | Before ACMS-G1 |
| R3-09 | ACMS-G3 | Supply lead, owner | Two qualified integrators, second-source letters | Before P0 hardware order |
| Renewal (gap S2) | ACMS-G2 | Owner, EOR | Existing-stock survey and strip-out study; V1-V4 new-build only | Before first renovation claim |
| Transplant (gap S2) | ACMS-G6 | AHJ, EOR | One determination outside Florida | Before second jurisdiction |
| Evidence grade (gap S2) | ACMS-G1 | Owner, supply lead | Grade A/B rows for all CA-01 material claims | Before ACMS-G1 |

## Gap-audit S1/S2 closures

S1 apartments: s6 V4 core, s17 P3. S1 shell-as-building: s4 S4B. S1 cost metric: s12. S1 residual trades: s5. S2 urban/poor soil: s17 exclusions, site-specific ACMS-G3. S2 renovation: excluded from V1-V4, gate ACMS-G2. S2 build energy: s11. S2 commissioning authority: s4, s14 CAX. S3 water/waste: s8. S3 vertical transport: s6, s17. S3 spares base: s9, s13. S3 machine production: s13. S3 resident cyber/privacy: s10. S4 end-of-life: s13, s9. Settlement import: s2. Non-US jurisdictions: US-only, gate ACMS-G6. Evidence grade: s1 A-D labels, gate ACMS-G1.

## Remaining accepted risks

The house is 88.4% all-in, 4.02x the floor and hard 3.16x; M1 is missed by 38.4 points. The 60-year case is 102.2% and 30.1x. The gap to the floor is USD 1,095,938 over 30 years. V3-V5 evidence is thin. These are accepted as the honest state, not as success.

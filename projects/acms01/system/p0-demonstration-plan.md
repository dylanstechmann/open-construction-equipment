<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 P-1 and P0 demonstration plan

## 1. Status and governing reviews

**Status:** AI-authored plan, concept-only, unvalidated, written 2026-12-10 in the OCE source corpus; revised 2026-12-11 after the R4 read-only review. R4 reviewed 2026-12-11; P-1 has ten lines and claims C1-C12; fixes applied but nothing built. No rig is built, no instrument bought, no quote held, no permit filed, no gate passed. Every number is `target`, `assumption`, or an arithmetic pin; costs are 2026 USD planning ranges, not bids. The evidence labels of architecture v1 section 1 apply unchanged. All gates are `unsigned` and tracked in [gate-decision-register.csv](gate-decision-register.csv); [safety-case-v0.md](safety-case-v0.md) is the unsigned concept safety case. No gate acceptance exists until a signed [gate acceptance](../templates/gate-acceptance.md) does.

**Governing reviews:** R3-11 (P0 cannot be first evidence and tests no maintenance), R2-01 (cassette handling), R2-03 and R3-04 (joint tolerance contradiction), R2-04 (open fire compartment), R2-09 (wall section), R2-12 (panel type test), R2-17 (sealant and coupler), R3-03 (batching), R1-03 (autonomy accounting), R1-09 (residual trades). R5 is the specialist fleet follow-up listed in review-resolution (decision, schedule, goal-check and machine-safety findings). R4-01..22 (cost ledger, K01, P-1/ACMS-G2 contradictions, two-house scope, register fields, cyber and privacy, namespacing, stale values, wall, area, hoist, V0 MSL, M2, V2, outage, spares, interfaces, failure coverage, telemetry, counts, root integration, ACMS-G0). Architecture v1 section 14 makes P-1 the predecessor to P0, and sections 2 and 6 fix V0 at 107 m2 net / 125 m2 gross. This plan expands P-1 to ten test lines and refuses to let a house carry a claim the bench has not earned. ACMS-G0F needs the completed [finance term sheet](../templates/finance-term-sheet.md) and a signed offtake covenant, not a bare signature.

**Governing architecture:** ACMS-G2. v1 sections 5, 6, 7, 8, 10, 14, 16, 17. P-1 exits at ACMS-G2; P0 exits at ACMS-G5A, and its V0-U house produces the ACMS-G5 unsupervised-house artifact carried to P2.

## 2. Evidence logic

Every test exists to close a named claim. A claim without a test is not planned; a test without a gate is not funded. The rule is: calibrate the rig, sign the acceptance sheet with the independent reviewer, run, then log pass or fail. A failed test is evidence; a pass closes one claim only.

| Claim | Statement | Test | Gate | Finding |
|---|---|---|---|---|
| C1 | A dry-break coupler holds 1,000 cycles at or below 120 N with bounded leak and contamination | T1 | ACMS-G2 | R1-09, R2-17, Q4, ACMS-IF-012 |
| C2 | A cartridge swap at 40 kg and 250 kg closes at p95 15 min or less | T2 | ACMS-G2 (proxy) | R2-01, Q3, K11 |
| C3 | The 1.35 m pinch gallery passes 100 robot passages without contact above 5 N | T2 | ACMS-G2 (proxy) | R2-07, R4-11, ACMS-IF-015 |
| C4 | A bay shutter and latch hold 60 min after 20,000 cycles | T2 bench cycle, T6 fire | ACMS-G2 (bench), ACMS-G4A (fire) | R2-04, Q12 |
| C5 | Local metrology closes 20 mm navigation to 5 mm at the joint | T3 | ACMS-G2 | R2-03, R3-04, Q2 |
| C6 | The machine refuses a joint above 12 mm instead of forcing it | T3 | ACMS-G2 | R2-03, ACMS-IF-009 |
| C7 | Seeded faults are detected at or above 0.9 recall per family with false positives at or below 10 percent, recovery at or below 10 min, the PLr d stop holds, and two machines coordinate and recover from the pinch without an unprotected entry | T4, T10 | ACMS-G2 | R1-03, R3-11, Q6 |
| C8 | A 312 mm wall with a 250 mm printed shell, cage, cover and pumped infill holds section and mass | T5 | ACMS-G2 | R2-09, R4-09 |
| C9 | The battery enclosure holds 90 min and vents outward | T6 | ACMS-G2 (bench), ACMS-G4A (fire) | R2-04 |
| C10 | The rear-stab panel cartridge passes temperature rise at the declared AIC | T7 | ACMS-G2 (bench), ACMS-G4B (type test) | R2-12 |
| C11 | A plank/hatch pair seats at 5 mm after 100 hoist cycles and carries 24 kg/m2 plus a 250 kg point | T8 | ACMS-G2 | R4-12 |
| C12 | The batcher/pump places 600 mm lifts at 1.5x pressure with 2 m3 washout and no segregation | T9 | ACMS-G2 | R3-03, R4-18 |
| C13 | The S4B sequence runs in order: pods, joinery, finish, clean, commissioning, handover | P0 | ACMS-G4C | R1-01 |
| C14 | V0-U is built with zero unprotected entries and a signed ODD | P0 | ACMS-G5A | R1-03, R3-11 |

Claims C1-C12 are P-1. C13-C14 are P0 and depend on P-1 passing; together the claim set remains C1-C14. No P0 concrete is placed before ACMS-G2.

## 3. P-1, first 90 days

P-1 is ten test lines on three sites: a services laboratory, a structural bay, and a metrology pad. All rigs are new; rented plant is named where buying is wasteful. At P-1 entry the draft [evidence schema](evidence-schema.md) is issued, the distinct P-1 bench registry is frozen with a signed receipt before the T1 release, and every bench clock is signed under the P-1-only `attested_bench` time source, so T4 and T10 records are admissible before the week-17 ACMS-G3 freeze. One human independent reviewer finishes the v1, cost-model and P-1-plan review before spend and signs the written findings with a disposition; the review line is TBD in the budget. The independent reviewer signs every acceptance sheet. A test that cannot be calibrated is not run.

### T1 Coupler endurance bench

Rig: 3 m steel bench, supply and return loops at 0.35 MPa, six keyed coupler families in their production geometry, pneumatic stroke actuator with a 120 N load cell, automatic cycling at 6 cycles/min. Instruments: load cell +/-1 N, pressure transducer 0.1 percent full scale, 1 mL graduated tray, particle counter, gasket compression gauge. Sample: 1,000 cycles per family, 6,000 total; one gasket set per family, plus two spares for wear comparison. Acceptance (`target`): insertion at or below 120 N; external leak at or below 20 mL per break; compression stays in 4-9 mm; fluid cleanliness at or better than ISO 4406 -/16/13; no seal tear at the end. Cost: USD 90,000-150,000.

### T2 Mock gallery bay

Rig: 6 m x 1.8 m x 2.1 m bolted frame with one 600 x 1,800 mm cell, 250 mm recess, 350 mm projection, F2 floor, one rated shutter on a separate 20,000-cycle actuator, and a 1.35 m pinch gate. Instruments: laser gates, 5 N contact film, load cells on the 250 kg gantry, 10 ms timestamps, force plate. Sample: 100 passages with the M2 envelope proxy at 0.3-0.6 m/s; 40 swaps at 40 kg and 40 at 250 kg; 20,000 shutter cycles. Acceptance (`target`): 100 of 100 passages through the 1.35 m pinch, no contact above 5 N; swap p95 at or below 15 min; one 350 mm projection on one side, 1.35 m clear; fewer than 1 latch failure per 1,000 cycles; smoke seal intact at the end. Cost: USD 160,000-260,000.

### T3 Metrology trial

Rig: 12 x 18 m pad, eight pillars, tracker and total station on separate trips, 200 target poses and 50 cassette joints, 20 joints deliberately driven past 12 mm. Instruments: laser tracker 1-2 mm + 1.5 ppm, 1 second total station, covariance logger, independent check every 30 min or 50 m. Acceptance (`target`): navigation pose at or below 20 mm 1 sigma; local closure at or below 5 mm at 50 joints; 100 percent refusal above 12 mm; 3 h per house equivalent at the end. Cost: USD 60,000-95,000.

### T4 Seeded-fault trial

Rig: T2 bay plus a sensor kit and an injection rig; 50 fault-free cycles, then 200 family-balanced faults across the 16 DD06 task families. Minimum 10 seeded faults per family and at least 160 family-balanced faults inside the 200-fault campaign. The matrix includes leak, blockage, freeze, damper jam, latch fault, sensor drift, comms loss and person entry, plus brake and holding-brake, drive/encoder runaway, stuck-open valve, shutter actuator and BMS thermal faults. At least one brake test and one valve test are at machine level, not proxy-only. Two modalities confirm every safety-adjacent fault. Instruments: injection rig, thermal and acoustic sensors, work-order log, stopwatch, person tag, force plate, brake torque or displacement gauge, valve position and pressure transducer. Acceptance (`target`): recall at or above 0.9 per task family and at or above 0.9 aggregate; false positives at or below 10 percent; recovery at or below 10 min; zero unprotected entries.

PLr d stop matrix, run at the worst ODD load and surface: 0.3 and 0.6 m/s proxy, 0.83 m/s crane, and 1.2 m/s printer. Release rule: measured response at or below 100 ms **and** measured stop distance inside the 1.35 m detection zone with a named 0.15 m margin, leaving 1.20 m usable clearance; any failure caps the ODD speed below the failed point or blocks release. No achieved distance is claimed before the run. PLr c barrier fallback applies where the rating cannot be shown. The timing is PLr d evidence; ISO 13849-1 category, MTTFd, DCavg and proof-test interval are calculated in the safety case and validated at ACMS-G4B. PLr c is validated at ACMS-G5A before occupancy. Cost: USD 70,000-110,000.

### T5 Structural coupon

Rig: three 3 x 3 m coupons at 312 mm total: 250 mm printed shell, two-layer cage, 25 mm cover each face, 50 mm cavity, fibre-cement skin; infill pumped in 600 mm lifts at 0.35 MPa. Coupon 1 control, coupon 2 at 1.5x pump pressure, coupon 3 for cover and durability. Instruments: scan every 0.5 m, cover meter, core rig, pull-off tester, scale. Acceptance (`target`): section within +/-10 mm; cover at or above 25 mm; mass 0.58 t/m2 +/-5 percent; no segregation or void above 25 mm at 1.5x. Cost: USD 110,000-180,000.

### T6 Fire test of shutter and battery enclosure

Rig: shutter assembly on a 3 x 3 m furnace, 60 min exposure after 20,000 pre-cycles; battery enclosure with eleven 20 kg modules, 90 min exposure, outward vent and A2L detector. Instruments: furnace thermocouples, hose stream, latch monitor, vent flow meter. Acceptance (`target`): 60 and 90 min integrity; latch holds; smoke seal passes; vent flow stays outward; no module runaway. Cost: USD 90,000-140,000.

### T7 Panel cartridge temperature-rise and AIC plan

Rig: one rear-stab assembly and a type-test plan; temperature rise at the declared AIC target (10 kA V0-V3, 25 kA V4), short-circuit withstand, and a coordination study across service, panel and branch. Instruments: thermocouples, current injection set, coordination software. Acceptance (`target`): IEC 61439-2 design verification or UL 67 temperature rise within limits; withstand at declared AIC; series rating proven; AIC fixed before energization. Cost: USD 45,000-75,000.

### T8 Plank, hatch and hoist rig

Rig: 3 x 3 m two-plank frame, 1.25 t hoist, 1.3 x 2.5 m hatch, 0.85 t plank, 100 seat cycles. Instruments: laser gates, 5 N contact film, displacement gauges at the hatch, load cells, cycle counter. Acceptance (`target`): the plank/hatch pair seats at 5 mm closure after 100 hoist cycles; the frame carries 24 kg/m2 plus a 250 kg point; no latch or edge damage; plank enters edge-on at <=30 degrees; hatch clear 1.3 x 2.5 m. Cost: USD 80,000-120,000.

### T9 Batch, pump and washout trial

Rig: 30 t silo mock, 45 kW connected load, 600 mm lifts at 1.5x 0.35 MPa, 2 m3 washout, pH check. Instruments: pressure transducer, slump-flow cone, pH meter, sieve and segregation frames. Acceptance (`target`): 600 mm lifts at 1.5x pressure without blockage; washout at or below 2 m3; pH within 6.5-8.5; no segregation above 25 mm. Cost: USD 70,000-110,000.

### T10 Two-machine closed-zone coordination and recovery

Rig: the T2 gallery bay plus a second lane and a 1.35 m pinch, two real machine classes, crane and crawler or printer, represented by their envelope proxies, a shared zone controller, reservation log, and a stranded-crawler recovery kit. Owner: fleet controller with the safety engineer. Gate: ACMS-G2. Sequence: lane conflict, reservation handover, lease expiry, load handover, simultaneous stop, and deadlock timeout. Recovery: a crawler stranded in the 1.35 m pinch is recovered to a safe bay with the arm secured, first remote, then manual, then tow; the no-entry criterion names when a human may enter and what proves the zone dead. The second machine is not deferred to P1/P2; V0-U cannot start unsupervised without this line. Instruments: zone-state and lease log with timestamps, force plate, two person tags, brake and arm-secure sensors, recovery checklist. Acceptance (`target`): no contact above 5 N; every lease expires or hands over within 2 s; deadlock resolves within 30 s; recovery completes within 10 min without an unprotected entry; simultaneous stop latches both machines. Cost: USD 120,000-200,000.

[p0-budget.csv](p0-budget.csv) is the detailed P-1/P0 budget owner; each T1-T10 cost above is the same row, and the CSV carries every line, sum and contingency. Summary of that file: P-1 USD 1,002,000-1,613,000 including the 12 percent contingency and excluding the TBD independent-review line; P0 USD 1,828,500-2,875,000 including 15 percent contingency; combined USD 2,830,500-4,488,000. The CSV contains sums, not checksums.

P-1 exit needs C1-C12 green or a written waiver signed by the owner, engineer and independent reviewer that names the residual and the compensating measure and expires at P1. Any red C1-C12 holds ACMS-G2 unless waived.

## 4. P0, months 4-16

P0 builds two V0 houses at 107 m2 net / 125 m2 gross: the supervised sequence house and V0-U on the adjacent pad. One cell, conventional permit, F2 finish class, all services installed, dock and sensors fitted, then a 12-week maintenance shakedown. Net area is the reporting basis; 125 m2 gross holds the 15 percent MSL cap with 18 m2 MSL (v1 sections 2, 6). Human hookup is allowed on the sequence house but counted. The house is not the first evidence; it is the sequence proof. P0 exit is ACMS-G5A; V0-U produces the ACMS-G5 artifact carried to P2. Houses remain unoccupied until ACMS-G5A.

| Stage | Weeks | Work | Exit evidence |
|---|---|---|---|
| P0-S0 | 14-17 | Permit, pad, eight pillars, datum, lot passports, ODD draft; machine acceptance and identity/attestation/SBOM; key ceremony and vendor TTL record; PTP grandmaster, HSM head-sequence and archive receipt proof; evidence-schema freeze and initial P0 task-registry freeze with signed receipt before any release; command-envelope rejection first pass; first gallery bay, 100-passage trial and 100-joint survey; geotechnical report, test piles and rail pile load; privacy notice, DPA, subprocessor list, contacts and archive availability | Signed permit, datum certificate, lot passports, ODD draft; signed ACMS-G3 with all ACMS-G3 evidence; no release-zone entry before it |
| P0-S1 | 17-22 | First release-zone stage: production piles, interface slab, ports, sump, dock base, sensor conduit, egress path | Pile log, seat survey at or below 5 mm |
| P0-S2 | 22-28 | 312 mm walls, cage, pumped infill | Verticality at or below 10 mm RSS, cover at or above 25 mm |
| P0-S3 | 28-34 | Floor and roof planks, envelope, shutter | Blower door at 1.5 ACH50, joint at or below 12 mm, party-wall sample dispatched |
| P0-S4 | 34-40 | Panel stays dead, cold tests: water, HVAC cartridges, dock, sensors | 1.5x pressure, 500 V DC insulation resistance cold record |
| P0-S5 | 40-46 | Pods, joinery, F2 finish, CLEAN-1 clean | Signed sample card, room release |
| P0-S6 | 46-50 | Cold flush, cold balance, damper cycle, rig, CAX; ACMS-G4B panel type and AIC before energization; no live flush before ACMS-G4B | Signed ADP, fire final |
| P0-S7a | 50-52 | Punch, ACMS-G4B, brake and egress test, build-network cyber/privacy revalidation | ACMS-G4B signed, brake and egress test record, cyber matrix ACMS-G4B and vendor-session audit records |
| P0-S7b | 52-54 | ODD signed by owner and safety engineer, CO, handover, ACMS-G4C, pack | ODD signed, CO, handover pack, ACMS-G4C, owner acceptance |
| P0-S8 | 54-66 | V0-U unsupervised build with its own ACMS-G4B, ACMS-G4C and CO before occupancy release, shakedown, 200 maintenance tasks; ACMS-G5A audits run during the stage against the frozen registry and the final occupied candidate configuration and complete after shakedown | Closure at or above 80 percent within 24 h; 70 to below 80 percent holds ACMS-G5A for corrective action; below 70 percent stops for safety/reliability review; V0-U ACMS-G4B/ACMS-G4C/CO, signed evidence-chain audit, pen-test retest, signed safety-case revision and signed ODD, ACMS-G5A signed only at exit; houses unoccupied until then |

**Gate order.** Gates come in this order, and no stage starts before its predecessor gate closes:

- **ACMS-G0/ACMS-G0F before P-1.** Signed intent and finance/offtake precede any bench spend.
- **ACMS-G2 at week 13 closes P-1 and precedes P0.** P-1 all C1-C12 pass or the signed waiver that expires at P1. P0-S0 follows; the order is ACMS-G2 then ACMS-G3, not circular.
- **ACMS-G3 closes at the P0-S0 exit before any release-zone entry.** P0-S0 is outside the release zone and performs permit, pad, datum, machine acceptance, identity/attestation/SBOM, key ceremony, PTP/HSM/archive proof, schema and initial registry freeze with signed freeze receipt before any release, command-envelope rejection first pass, the first gallery 100-passage trial, the 100-joint survey, the geotechnical report and test piles, and the privacy/archive prerequisites. P0-S1 is the first release-zone stage and starts only after ACMS-G3 is signed.
- **ACMS-G1 pilot material release before P0-S2.** Lot passports and three supply scenarios; the full 10,000 t trial carries to P2.
- **ACMS-G4A at the P0-S3/P0-S4 boundary.** Envelope, fire/damper, blower door, loaded generator/transfer/shed test at measured derated capacity.
- **P0-S7a closes ACMS-G4B.** Systems only: panel type test and AIC fixed, `loto` prove-dead record, build-network cyber and privacy revalidation against the [cyber-acceptance-matrix](cyber-acceptance-matrix.md) and [data-policy](data-policy.md), command-envelope and update-safe-state tests, finish samples. **P0-S7b covers CO/handover/ACMS-G4C completion**, plus ODD sign.
- **ACMS-G5A at the P0-S8 exit.** The audits are scoped before S8, run during S8 against the frozen registry and final occupied candidate configuration, complete after shakedown, and are signed only at exit. Houses stay unoccupied until it closes. The ACMS-G5A run re-runs at P3 exit before V4 occupancy for the apartment-pair tenant-isolation row.
- **ACMS-G5 artifact at P0-S8/P2; ACMS-G5 at the P2 exit.** One unsupervised V0 house with zero unprotected entries and a signed ODD; two-machine, lease and canary at P1, PLr c and pen test at P2.

**Supervised-to-unsupervised ledger.** Twelve task groups move only on evidence: three consecutive clean runs, zero interventions in the last run, reviewer sign. Groups: survey, foundation, print, cassette, envelope, cartridge, finish, commissioning, maintenance swap, inspection, recovery, dock install. Recovery is proven by T10; without a green, signed T10, V0-U stays supervised. A group drops back one level on any safety event or two repeat NCRs.

**The one unsupervised house exit.** During the shakedown, weeks 54-66, V0-U is built on the adjacent pad with no human inside the release zone; a remote supervisor watches. Pass (`target`): zero unprotected entries, 100 percent evidence coverage against a frozen task registry with independent reconciliation and an explicit missing-task report, interventions at or below 18 per 100 tasks, human hours at or below 4.5 per net m2 (v1 section 10), signed ODD. The artifact, K12 report and reconciliation are carried to the ACMS-G5 decision at P2 exit.

P0 direct is USD 1.590M-2.500M; 15 percent contingency is USD 238,500-375,000; P0 alone totals USD 1.8285M-2.875M, dominated by supervised labour, machine rent and the second house. P-1 alone is USD 1,002,000-1.613M; combined P-1 plus P0 is USD 2.8305M-4.488M.

## 5. Team and roles

Minimum 8, rising to 16 at P0. In-house: programme lead and controls, autonomy and machine ops (2), metrology, safety, logistics, dock and sensor technician. Contracted: structural engineer, MEP engineer, independent reviewer, fire laboratory, AHJ liaison, commissioning agent, licensed contractor, privacy lead, data custodian, independent cost auditor, security lead, independent pen-test provider. Gate signers use the added roles. The independent reviewer has no delivery role. The AHJ liaison is part-time and starts at week 1, not at permit. One competent person signs excavation; one lift director signs every crane or gantry lift. The security lead owns the [cyber-acceptance-matrix](cyber-acceptance-matrix.md) rows, ACMS-IF-047 vendor access, key custody with the HSM ceremony and the incident contact table. The pen-test provider is independent of the controls team and signs its own scope and retest.

## 6. Budget

[p0-budget.csv](p0-budget.csv) is the sole detailed P-1/P0 budget owner and contains sums, not checksums. P-1 and P0 are separate; P-1 is not in the P0 subtotal; the independent human review line stays TBD and excluded from the P-1 subtotal. All gate signatures are outstanding.

| Printed total from p0-budget.csv | Low USD | High USD |
|---|---:|---:|
| P-1 incl. 12 percent contingency | 1,002,000 | 1,613,000 |
| P0 incl. 15 percent contingency | 1,828,500 | 2,875,000 |
| Combined | 2,830,500 | 4,488,000 |

Machine rent covers the first house only; the second house carries its own machine time. T1-T10 line costs are in the test descriptions in section 3 and must agree with the CSV.

**Cyber and evidence funding inside the existing lines, totals unchanged.** Instrumentation USD 90,000-140,000 covers the HSM ceremony bench, update-server rig and evidence/WORM test storage. Specialist, fire and metrology USD 110,000-170,000 covers the security lead and attack-surface support. Permits, insurance, independent review and cost audit USD 90,000-150,000 covers the independent pen-test provider and the evidence-chain audit. The internal split is TBD and no quote exists; ACMS-G4B and ACMS-G5A work is funded only from these named lines, never from contingency. Dominant costs are the mock bay and structural coupon (labour and rented print plant), fire furnace time, and supervised labour. Print plant and the cassette crane are rented with a buy option priced at ACMS-G3; the tracker, rig actuators and sensor kit are bought. No machine is bought before ACMS-G2.

## 7. Schedule logic and preconditions

P-1 runs weeks 1-13 in parallel lines. The draft schema is issued, the P-1 bench registry is frozen and receipted before T1, and bench clocks are signed under `attested_bench` at entry. T1 and T5 start week 1; T2 weeks 2-9; T8 weeks 2-10; T9 weeks 2-11; T3 weeks 3-13; T4 and T10 weeks 8-13; T6 and T7 weeks 6-13. ACMS-G2 sits at week 13.

Before each stage: P0-S0 needs permit, signed ODD draft, datum, lot passports and the machine/site acceptance work that earns ACMS-G3; its exit needs the signed ACMS-G3. P0-S1 needs signed ACMS-G3 plus pile capacity and the frozen [evidence-schema](evidence-schema.md) with PTP and HSM head proof, and is the first release-zone stage. P0-S2 needs the ACMS-G1 pilot material release, T5 coupon pass and T9 pump trial. P0-S3 needs P0-S2 verticality and the T1 coupler pass. P0-S4 needs P0-S3 envelope, ACMS-G3 sign-off (already held from S0) and ACMS-G4A sign-off. P0-S5 needs P0-S4 pressure and 500 V DC insulation resistance pass. P0-S6 needs P0-S5 room release. P0-S7a needs CAX, fire final and ACMS-G4B panel/AIC/LOTO evidence. P0-S7b needs ACMS-G4B signed. P0-S8 needs T10 green and signed, CO, a signed ODD, a trained resident fleet crew, and the ACMS-G5A audit scope and independent provider appointed before the build starts; the audits complete during and after shakedown, not as an entry precondition. Signed ODD is required before V0-U starts. Dependencies are hard, not advisory. Weeks are bands; ACMS-G2 slipping one week moves P0 one week.

## 8. Stop conditions and go/no-go

Preconditions: ACMS-G0 and ACMS-G0F signatures precede P-1; no P0 concrete before ACMS-G2.

| Order | Condition | Action |
|---|---|---|
| 1 | Construction multiple over the floor rises above 4.4x, or 30-year all-in above 92 percent of conventional | Hold P0 exit in 4.4-5.0x; above 5.0x redesign cost |
| 2 | Joint above 12 mm RSS twice at the same joint | Stop P0, remeasure, re-detail |
| 3 | Human hours above the section 10 P0 cap of 4.5 per net m2, or interventions above 18 per 100 tasks | Hold phase, retrain or re-scope |
| 4 | Shakedown closure below 70 percent within 24 h | Stop for safety/reliability review; 70 to below 80 percent holds ACMS-G5A for corrective action; 80 percent or above is the target |
| 5 | Any uncommanded motion into an occupied zone, or two false-negative person detections | Stop, safety review |
| 6 | AHJ refuses permit or CO, or the fire final fails | Stop, regulatory review |

Exceeding 80 percent of the intervention budget triggers review; exceeding the cap holds. A stop is a result, not a failure of the team.

## 9. Evidence package and independent review

Every record carries the applicability-matrix fields from [evidence-schema.md](evidence-schema.md). The producer signs a payload hash over its explicit field set with signer role, key ID, algorithm and nonce; the evidence service signs the ingest receipt with sequence, position and single combined uncertainty; a separate-domain witness acknowledgement record signs the subject payload and record hash and is committed by later records and heads. Gate-relevant `complete`, `fail` and `abort` terminals and every safety or security event stay pending until that acknowledgement is head-covered. PTP with a valid grandmaster attestation is required for P0 and ACMS-G3 onward safety and gate evidence; the P-1-only `attested_bench` source is admitted for P-1 and ACMS-G2 only and stops counting at ACMS-G3; authenticated time is diagnostic only. Records are SHA-256 chained in a named chain; one shift and day head per chain signs the prior head, head hash and sequence only after HSM recomputation, then a separate signed archive receipt follows. A fork, orphan, missing head or missing receipt is a finding. The package holds the calibrated acceptance sheets, raw files, witness signatures, ODD, safety case revision, `loto` prove-dead record, as-built model, registry freeze receipt and chain-head receipts.

The frozen registry is signed before execution by the owner or CAX authority and an independent reviewer, derived from room, programme and BOM source documents rather than the planner, trusted-timestamped and receipted by HSM and WORM; every release cites the freeze receipt. A release without a registry line and a registry line without a release are both reported, two-way. The independent validator runs the full set and records its identity, version and hash. The human sample of 1 percent or 30 tasks per house and phase, whichever is greater, plus 100 percent of safety and security records, estimates validator error; it is not the 100 percent claim. Retention follows [data-policy.md](data-policy.md): DD07-EV-002 as-built and DD07-EV-004 machine log live for the structure; DD07-EV-005 and DD07-EV-007 apply where pose evidence or NCR applies. **No 10-year limit is placed on 60-year K02 evidence.** AHJ and insurer get scoped read grants under 90 days, enforced in the IdP. A robot record is evidence, never a release.

## 10. Post-P0 decision

Go to P1 only if the construction multiple fell, ACMS-G5A closed, the unsupervised house passed and no stop condition fired. P1 is five V1 houses on one street with one crew. P2 needs the CA-02 provisional passed; the 12-month audit closes at ACMS-G7. Capital service at or below 8 percent. The owner 30-year all-in is 88.01% of conventional and 19.21x the floor, an M1 miss of 38.01 points; the 60-year owner case is 101.88% of conventional with a 51.88-point M1 miss and the utility path 77.26% at 30 years and 90.89% at 60; utility M1 misses are 27.26 at 30 years and 40.89 at 60. A result in 4.4-5.0x holds P0 exit; above 5.0x redesigns. Stop and redesign also if two tolerance stops occur, or if the residual trades exceed the section 5 bound. Redesign, not prose, is the response to a missed floor.

## 11. Limitations

One benign site, one climate, one US jurisdiction. Costs are ranges without quotes. Samples are small: 50 joints, three coupons, 200 faults. The M2 proxy is not a released machine. The panel test is one assembly, not a family. Nothing here is code approval, and BUNKER-01 stays non-habitable. V1-V4 remain untested. The biggest unknown is not the bench; it is whether a small team can hold the sequence without the house becoming a craft project.

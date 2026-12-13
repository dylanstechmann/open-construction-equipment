<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Validation, evidence, and release

No automated check can validate heavy machinery. Repository tests validate file behavior or structured content only. The following gates govern future, separately authorized work.

## Evidence records

Each engineering result shall identify its stable ID, machine configuration/revision, objective, method, inputs and uncertainties, raw-data location and integrity, units, tool/script version for analyses, personnel and competence where physical work is involved, calibrated instrument IDs/due dates, environmental/site conditions, deviations, and conclusion. Reviewer name/signature/date/scope and unresolved actions are mandatory for a reviewed result.

AI-generated calculations, plans, and test scripts are unreviewed assistance. They cannot be evidence of inspection, signed owner approval, component conformity, or field safety. Screenshots without raw records and prose that says “tested” without data are insufficient.

## Gates

| Gate | Allowed next activity | Minimum signed acceptance (not currently met) |
|---|---|---|
| G0 concept baseline | Calculations, requirements and simulation only | Owner confirms scope, target/assumption status, source/licensing, open hazards |
| G1 engineering definition | Procure controlled bench/prototype items; no assembly authorization | Approved requirements, current standards matrix, hazard reduction, calculations, drawings/schematics, interfaces, verification plans, safety requirements |
| G2 component/bench | Controlled component tests by qualified staff | Supplier/incoming evidence, calibrated setup, bench risk assessment, approved test procedures and reviewed results; NCR disposition |
| G3 prototype manufacture | Build identified unit under released instructions | Qualified organization/personnel, material and weld/WPS/PQR controls, torque/cleanliness/HV/hydraulic plans, traceability and inspection authorization |
| G4 restricted commissioning | Energize/commission per a specific approved sequence | Completed physical inspections, isolation/stored-energy controls, precharge/HV/hydraulic plans, guarded area, emergency arrangements and signed commissioning permit |
| G5 manual operational validation | Approved unoccupied/restricted then occupied manual tests as separately legal and safe | Site/ODD approval, stability/protective structures/braking/lifting/manual controls/e-stop evidence, emergency response, trained operators, residual-risk acceptance |
| G6 research autonomy bench/simulation | Software-in-loop/hardware-in-loop without hazardous motion | Validated simulator limits, independent safety path, fault injection, command freshness/limits, revised hazard analysis |
| G7 physical autonomy trial | Only a specifically bounded test configuration | New standards/legal assessment, independent safety validation, geofence/ODD/site plan, remote/local protective functions, contingency and human authorization; prior manual release alone is insufficient |
| Maintenance return | Return only the serviced unit to its previously authorized limited state | Closed work order, zero-energy work completion, guards/interlocks restored, calibrated function checks where required, qualified reviewer sign-off |

Passing a gate does not pass later gates or authorize another configuration. A failed test stops progression; disposition and regression scope are reviewed.

## The twelve ACMS gates (`projects/acms01/`)

For the integrated ACMS-01 concept corpus (`projects/acms01/`), this section is the **sole maintained ACMS gate crosswalk** (`ACMS-G0`..`ACMS-G7`). Every ACMS row is `unsigned`; no ACMS gate is passed, `BUNKER-01` (`BG-001`..`BG-015` in [projects/bunker01/README.md](../projects/bunker01/README.md)) remains non-habitable with all 15 human gates `UNRESOLVED`, and overall compliance remains **`DOES NOT SERVE`**.

| ACMS gate | Stage boundary | Minimum signed acceptance (not currently met) |
|---|---|---|
| ACMS-G0 | Before all physical work and P-1 spend | Owner confirms V0-V4 scope, 60-year life, floor KPI, evidence labels, source/licensing, open hazards and the BRIEF pin; safety-case v0 issued unsigned |
| ACMS-G0F | Before P-1 spend and any loan or offtake | Owner or utility model chosen, completed term sheet, signed offtake covenant, independent cost audit |
| ACMS-G1 | Before P0-S2 material use | Pilot material chain released with three supply scenarios and the full 10,000 t trial carried to P2 |
| ACMS-G2 | P-1 exit, week 13, before P0 | P-1 C1-C12 pass or a signed time-bound waiver; frozen bench registry; attested bench clocks; structure and safety-case revision signed; draft evidence schema issued |
| ACMS-G3 | P0-S0 exit, before the first release-zone entry | Geotechnical and pile/rail load report; machine and site readiness; frozen P0 registry and evidence-schema/data-policy prerequisites; identity, attestation, key ceremony, escrow and archive evidence; privacy notice, DPA and adjacent-occupier notice |
| ACMS-G4A | P0-S3/P0-S4 boundary | Envelope, fire compartment and outage plant evidence: blower door, fire shutter and damper cycles, furnace, acoustics, loaded generator and shed test |
| ACMS-G4B | P0-S7a exit, before energization | Fit-out and systems evidence, build-network cyber and privacy revalidation, validator manifest, key-custody/escrow revalidation, incident plan and session audits |
| ACMS-G4C | P0-S7b exit | Completion and handover: clean standard, CAX package, fire final, certificate of occupancy, handover pack, owner acceptance |
| ACMS-G5A | P0-S8 exit; re-run at P3 exit before V4 occupancy | Occupancy release after shakedown audits, scoped pen test with zero open critical/high, signed safety case and ODD, resident/guest isolation audit, evidence-chain audit, K12 report |
| ACMS-G5 | P2 | Autonomy evidence closed: two-machine trial, PLr c validation, autonomy pen test, canary acceptance, retained G5A audits |
| ACMS-G6 | P4 entry | Regulatory evidence and V3 600 m2 rerun, dewatering test, insurer endorsement and coverage plan |
| ACMS-G7 | After the 12-month maintenance audit | Maintenance release: key/CRL/restore/retention audit, support path, 30-year contract or year-10 controller replacement, spares commitment, reproducible build rehearsal |

The correspondence is semantic, not an equivalence: the stage boundary orders the gate, but passing one gate neither passes a later gate nor authorizes another configuration. `ACMS-G5A` is an earlier occupancy-release gate, not a parent of `ACMS-G5`; `G5` closes autonomy evidence at P2. The full order and register vocabulary are owned by [ACMS architecture v1 section 16](../projects/acms01/system/architecture-v1.md) and [gate-decision-register.csv](../projects/acms01/system/gate-decision-register.csv), alongside the unsigned [safety case v0](../projects/acms01/system/safety-case-v0.md).

**ACMS acceptance storage.** A signed ACMS gate needs one completed sheet at `projects/acms01/system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md`, every required signer, an ISO date, the `system/gate-acceptances/...` path token, and the sheet's separate 64-hex SHA-256 in `evidence`. The [gate acceptance store](../projects/acms01/system/gate-acceptances/README.md) is empty; see [templates/gate-acceptance.md](../projects/acms01/templates/gate-acceptance.md).

## Verification methods and claims

Use inspection, analysis, simulation, demonstration, and test explicitly. A model correlation plan must accompany simulation relied upon for physical decisions. Label uncertainty, invalid ranges, negative results, and untested conditions. Releases name exact hardware/software/document revisions and limited permitted activity; they do not imply production readiness or broad certification.

## Change and release control

Review every change to structure, cell/module, BMS, drive, hydraulic component, hose routing, fastener class, safety I/O, limits, firmware, perception, attachment, material, process, or service interval for safety impact. Major changes require hazard reassessment and potentially repeat earlier gates. A release bundle includes configuration index, BoM/drawings, instructions, risk/safety case, verification matrix, NCRs/deviations, manuals, calibration and sign-offs. No such bundle exists now.

## Limits of agent activity

Agents can prepare versioned documents and run non-physical software checks only. They cannot permit their own designs to progress, witness fabrication, apply a physical tag, sign a record, inspect an isolation, verify zero energy, or conduct a field trial. Human approval must not be inferred from silence or a merged pull request.

<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**CONTROL TEMPLATE:** OCE-MPG-01 | Revision 0.0-concept | Status **UNRELEASED — DO NOT EXECUTE** | Unit applicability and effective date: TBD | Approvals: none.

Physical use requires G4/G5 commissioning permits, local AHJ approvals, closed `QC-MPG-001..019`, rated mechanical service props (`TL-MPG-006`), and staffed exclusion perimeter. No physical commissioning or operational release is authorized in this concept baseline.

# WI-MPG-080: Staged interlock proof, timed stopping and final genealogy review

## Scope and mandatory prerequisites (`OP-MPG-150`, `QC-MPG-018..020`, `SR-MPG-001..014`)

Covers final pre-commissioning guard/prop audit, empty dry-cycle puzzle sequencing, calibrated ISO 13855 timed E-stop and light-curtain stopping verification (`TL-MPG-013`), cross-check of closed `AN-MPG-004A` proof-bench evidence, progressive instrumented test-mass lifting under authorized engineering supervision, and final unit genealogy dossier sign-off (`../traceability.md`, `maintenance/mpg01/procedures/PR-MPG-008`).

## Controlled sequence

1. Audit all fixed chain/sprocket guards, warning placards, LOTO points, 110% drip pan, and certified rated mechanical service props (`QC-MPG-018`, `SR-MPG-013`).
2. Audit the serialized unit genealogy dossier (`../traceability.md`) to confirm zero missing hold-point signatures, zero uncalibrated tools, and zero open NCRs (`QC-MPG-019`).
3. Under G4 permit, execute empty dry-cycle shuttle and lift runs verifying sequential 1-bay HPU interlock, drop-latch positive engagement, end-of-travel limits, and calibrated stopping-time measurements against released ISO 13855 setback limits (`TL-MPG-013`).
4. Under G5 permit and responsible-engineer witness, execute progressive calibrated test-mass runs (never human-occupied vehicles) while logging hydraulic pressure, oil temperature rise, pallet skew, and latch engagement; stop immediately on any anomaly.
5. Compile raw test curves, actual timed stopping values, closed NCRs, and handover maintenance baseline (`maintenance/mpg01/`) for named responsible-engineer review (`QC-MPG-020`).

## Hold points and records

**H1:** Guard/prop and complete genealogy audit closed (`QC-MPG-018`, `QC-MPG-019`). **H2:** Dry-cycle and ISO 13855 timed stopping accepted. **H3:** Final responsible-engineer review record (`QC-MPG-020`; no physical release exists in this concept repository).

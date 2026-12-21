<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**CONTROL TEMPLATE:** OCE-MPG-01 | Revision 0.0-concept | Status **UNRELEASED — DO NOT EXECUTE** | Unit applicability and effective date: TBD | Approvals: none.

Physical use requires licensed electrical personnel, PE/functional-safety-approved schematics (`IF-MPG-ELC-001/002`, `IF-MPG-SAF-001/002`), and lockable LOTO. No breaker setting, conductor size, or PL/SIL parameter is released here (`protectionSettingsStatus: TBD`).

# WI-MPG-060: Electrical, VFD and hardwired safety-chain wiring and de-energized checks

## Scope and mandatory prerequisites (`OP-MPG-120..130`, `QC-MPG-015..016`, `SR-MPG-004`, `SR-MPG-005`, `SR-MPG-007`, `SR-MPG-011`)

Covers mains lockable disconnect, dual series power contactors `KM1`/`KM2`, 10 kW HPU motor branch, 2x 2.2 kW shuttle VFDs with braking resistors, 24 V DC SELV PSU, PE protective-earth bonding, dual-channel safety relay with EDM feedback, dual-channel E-stops, OSSD entry light curtains, vehicle envelope photo-eyes, and galvanic read-only separation from the non-safety sequencing PLC (`BOM-MPG-SHT-002`, `BOM-MPG-SAF-001`, `BOM-MPG-SEN-001`).

## Controlled sequence

1. Verify lockable mains disconnect is open and locked (`TL-MPG-012`); inspect panel enclosure, component serials, and physical segregation of 400 V power, 24 V hardwired safety channels, and non-safety PLC signals.
2. Terminate mains, motor, VFD/braking-resistor, PE ground-bond conductors, and dual-channel safety loops strictly to released schematics; verify positive-opening NC wiring on E-stops, drop-latch switches, slack-chain switches, and 65 C oil thermal switch.
3. Perform de-energized calibrated PE continuity (`TL-MPG-011`), insulation resistance (with sensitive VFD/PLC isolated per test plan), polarity, and galvanic isolation checks between safety relay outputs and PLC telemetry (`QC-MPG-015`).
4. Verify entry light-curtain mounting setback against released ISO 13855 layout and verify VFD DC-bus bleed wait-time labeling and zero-voltage meter check procedure (`PR-MPG-002`).

## Hold points and records

**H1:** Wiring audit, galvanic PLC separation, and component genealogy accepted. **H2:** Calibrated PE bond, insulation, and LOTO bleed readiness accepted (`QC-MPG-015`) before any controlled low-voltage or mains energization (`WI-MPG-070`).

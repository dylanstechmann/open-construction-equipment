<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**CONTROL TEMPLATE:** OCE-MPG-01 | Revision 0.0-concept | Status **UNRELEASED — DO NOT EXECUTE** | Unit applicability and effective date: TBD | Approvals: none.

Physical use requires closed electrical hold `WI-MPG-060` H2, signed immutable software release manifest, and independent verifier. Ordinary sequencing software is strictly non-safety-rated and never substitutes for hardwired protection (`SR-MPG-007`). Agents never flash controllers or energize hardware.

# WI-MPG-070: Non-safety sequencing controller load and 24-sensor interlock verification

## Scope and mandatory prerequisites (`OP-MPG-140`, `QC-MPG-016..017`, `IF-MPG-DAT-001`, `SR-MPG-003`, `SR-MPG-004`, `SR-MPG-007`)

Covers authorized offline configuration loading of `BOM-MPG-CTL-001` from the signed air-gapped station (`TL-MPG-014`), verification of all 24 `BOM-MPG-SEN-001` sensors plus `BOM-MPG-SAF-001` safety-kit inputs, single-sensor discordance/fault injection, and unpowered/actuator-inhibited hardwired safety-chain verification.

## Controlled sequence

1. Independently verify the offline software/configuration SHA-256 hash and read-only research telemetry boundary before authorized controller loading (`QC-MPG-017`).
2. Keep main actuator power contactors `KM1`/`KM2` locked out; test every one of the 24 `BOM-MPG-SEN-001` sensors (12 drop-latch NC, 6 lift end, 4 shuttle end, 2 slack-chain) for debounce, wiring identity, and discordant-pair fault latching.
3. Inject single-channel faults on E-stops, OSSD light curtains, EDM contactor feedback, slack-chain switches, and 65 C thermal switch; confirm safety relay drops both `KM1`/`KM2`, preserves latched fault state on power cycle, and blocks auto-restart until zero-command manual reset (`QC-MPG-016`, `SR-MPG-004`).
4. Confirm PLC cannot energize lift, shuttle, or latch-release coils when hardwired safety chain is open or mutual-exclusion permissive (`SR-MPG-003`) is unmet.

## Hold points and records

**H1:** Signed software hash and galvanic isolation verified (`QC-MPG-017`). **H2:** All 24-sensor validity, dual-channel fault injection, EDM weld simulation, and zero-restart records signed by independent functional-safety verifier (`QC-MPG-016`) before any actuator motion (`WI-MPG-080`).

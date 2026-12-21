<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-MPG-01 maintenance planning - not an OEM manual

**No released machine, approved maintenance schedule, physical service, or return-to-service authorization exists.** These are AI-assisted proposed planning procedures for later qualified human review. They do not authorize inspection by untrained personnel, troubleshooting by energization, safety-relay bypasses, hydraulic pressure release, or operation of a damaged automated parking gantry.

## Proposed intervals versus obligations

Entries labeled `PROPOSED` are learning-project placeholders synced to `AN-MPG-001A`..`AN-MPG-004A`; they are not measured service-life recommendations or statutory lifting-device schedules. Final intervals must come from released OEM component manuals, local lifting/parking-machine regulations, duty/environment data, and signed engineering review. A missed inspection or missing completion record is a stop condition, never a reason to invent or reset an interval.

## Qualified work and four-source energy control (`SR-MPG-011`, `SR-MPG-013`)

- Maintain no gantry unless the owner has authorized the work and supplied exact released drawings and manuals.
- Keep people clear of all moving bays; never step under a suspended vehicle or pallet to inspect it.
- Hazardous maintenance requires lockable isolation and **measured/physical zero-energy verification** across all four energy sources:
  1. **Electrical mains & VFD capacitors (`IF-MPG-ELC-001`, `IF-MPG-ELC-002`):** lockable mains disconnect + wait for VFD DC-bus bleed and verify 0 V with a calibrated meter.
  2. **Hydraulic trapped pressure (`IF-MPG-HYD-001`):** depressurize manifold and cylinder lines to verified 0 MPa on calibrated gauges before cracking any fitting; never search pressurized leaks by hand.
  3. **Gravitational suspended load (`LC-MPG-007`, `SR-MPG-013`):** evacuate vehicles where feasible and install **rated mechanical under-pallet service props** independent of hydraulic cylinders, chains, and latches before any under-pallet access.
  4. **Stored mechanical spring and chain tension (`DI-MPG-CHN-001`, `SR-MPG-012`):** drop-latch helical return springs (`140 N` preload, `2800 N/m`) and horizontal shuttle tensioners (`1200 N` preload) remain energized even with electrical power off.
- Never defeat, jumper, tape, or leave bypassed any E-stop, entry light curtain, vehicle envelope sensor, drop-latch limit switch, slack-chain switch, counterbalance valve, or fixed guard (`SR-MPG-004`, `SR-MPG-007`, `SR-MPG-013`).
- `TBD` means stop; never substitute "standard" torque, oil, chain, or fastener values.

## Files

- `service-schedule.csv`: proposed inspection/service planning (`SVC-MPG-001`..`SVC-MPG-014`) and competency roles.
- `service-intervals.json`: machine-readable proposed intervals runnable via `oce maintenance --platform mpg01 --json`.
- `lubrication-register.csv`: lubrication points (`LUB-MPG-001`..`LUB-MPG-007`, including dry non-lubricated UHMWPE rail rule), all `TBD_not_released`.
- `parts-register.csv`: generic replaceable/wear parts (`PART-MPG-001`..`PART-MPG-012`) linked to `hardware/mpg01/bom/mpg01-bom.csv`.
- `torque-register.csv`: unresolved safety-critical joints (`TRQ-MPG-001`..`TRQ-MPG-010`) linked to `hardware/mpg01/bom/mpg01-bom.csv`, all `TBD_not_released`.
- `troubleshooting.md`: safe symptom triage across all 17 `InterlockReason` fault/inhibit states (zero bypasses).
- `service-record-template.json`: controlled unit-record structure (`UNRELEASED_TEMPLATE_NOT_EVIDENCE`, `returnToService.allowed: false`).
- `procedures/PR-MPG-001..008`: pre-start, LOTO/props, drop-latch, hydraulic/CBV, ANSI #80 chain gauge, shuttle/UHMWPE, structural/torque, and return-to-service templates.

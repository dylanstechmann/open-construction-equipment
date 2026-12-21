<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-MPG-01 portable C++17 safety-interlock host reference

**SIMULATION-ONLY, NON-SAFETY-RATED HOST REFERENCE.** This directory contains a portable, header-only C++17 host reference model (`oce::mpg01::InterlockGate`) mirroring `open_construction_equipment.mpg_sim.MpgInterlockSupervisor`. It contains **no** MCU, PLC, safety-relay, GPIO, or physical actuator API and is **not** certified to IEC 61508, ISO 13849, or any lifting-device safety standard.

## Files

- `interlock_gate.hpp`: header-only C++17 `oce::mpg01::InterlockGate` state machine (`DISABLED`, `ARMED`, `INHIBITED`, `FAULT_LATCHED`) with canonical `OCE-MPG-01` defaults (`2200 kg`, `4.90 x 2.05 x 1.85 m`, `65.0 C` oil inhibit / `60.0 C` resume, `0.015 m` drop arrest clearance, `10000 W` shared HPU cap).
- `host_tests.cpp`: standalone C++17 host unit tests compiled under `-std=c++17 -Wall -Wextra -Wpedantic -Werror -Wconversion -Wsign-conversion`.
- `parity_driver.cpp`: deterministic ASCII stdin/stdout vector harness used by `tests/test_mpg_firmware_parity.py` to assert exact step-by-step parity with Python `MpgInterlockSupervisor`.
- `run_host_tests.py`: portable build-and-run script invoked by `tools/check_all.py`.

## Proposed requirement traceability (all open/unverified)

| Requirement | Modeled host-reference behavior |
|---|---|
| `SR-MPG-001` | Latches `HYDRAULIC_PRESSURE_DROP` and reports `required_arrest_drop_m` (`0.015 m`) on supply loss |
| `SR-MPG-002` | Latches `LATCH_FAULT` on mechanical drop-latch confirmation discrepancy |
| `SR-MPG-003` | Hardwired grid occupancy, direction, slide-level, and active-vertical-bay mutual exclusion (`MUTUAL_EXCLUSION_BLOCK`) |
| `SR-MPG-004` | Latched faults preserve original cause(s), never auto-restart when inputs clear, and require zero-command manual reset (`DISABLED` -> explicit `arm(false)`) |
| `SR-MPG-005` | Rejects over-envelope, zero, negative, or non-finite vehicle mass/dimensions (`VEHICLE_OVER_ENVELOPE`) and latches `LIGHT_CURTAIN_BREACH` |
| `SR-MPG-006` / `SR-MPG-007` | Latches `LIMIT_SWITCH_FAULT` on end-of-travel faults or corrupted/non-finite/negative numeric telemetry |
| `SR-MPG-010` | Enforces `65.0 C / 60.0 C` oil over-temperature inhibit hysteresis and `10 kW` / 1-bay sequential HPU cap on `hyd_2to1` vertical moves |
| `SR-MPG-012` | Latches `SLACK_CHAIN_FAULT` independent of supervisory sequencing |

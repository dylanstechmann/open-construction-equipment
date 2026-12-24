<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-MPG-01 portable C++17 safety-interlock host reference

**SIMULATION-ONLY, NON-SAFETY-RATED HOST REFERENCE.** This directory contains a portable, header-only C++17 host reference model (`oce::mpg01::InterlockGate`) mirroring `open_construction_equipment.mpg_sim.MpgInterlockSupervisor`. It contains **no** MCU, PLC, safety-relay, GPIO, or physical actuator API and is **not** certified to IEC 61508, ISO 13849, or any lifting-device safety standard.

## Files

- `interlock_gate.hpp`: header-only C++17 `oce::mpg01::InterlockGate` v1 state machine (`DISABLED`, `ARMED`, `INHIBITED`, `FAULT_LATCHED`) with canonical `OCE-MPG-01` defaults (`2200 kg`, `4.90 x 2.05 x 1.85 m`, `65.0 C` oil inhibit / `60.0 C` resume, `0.015 m` drop arrest clearance, `10000 W` shared HPU cap).
- `host_tests.cpp`: standalone C++17 v1 host unit tests compiled under `-std=c++17 -Wall -Wextra -Wpedantic -Werror -Wconversion -Wsign-conversion`.
- `parity_driver.cpp`: deterministic ASCII stdin/stdout v1 vector harness used by `tests/test_mpg_firmware_parity.py`.
- `interlock_gate_v2.hpp`: additive header-only C++17 `oce::mpg01::v2::InterlockGateV2` mirroring `open_construction_equipment.mpg_interlock_v2.MpgInterlockSupervisorV2` (`AN-MPG-018A`): 1oo2 dual-channel fault OR + `20.0 ms` discordance debounce (`SENSOR_DISCORDANCE`), `25.0 mm` hydraulic cylinder-skew trip (`CYLINDER_SKEW_FAULT`), `REAR_BUMPER_IMPACT` latch, `-4.46 C` (ISO VG 46) / `-16.45 C` (HVLP VG 32) cold-oil cavitation hysteresis (`OIL_COLD_CAVITATION_INHIBIT`), cooler-fan hysteresis (`55/50 C`) with sticky `2000 ms` stall derate (`COOLER_FAN_STALL_DERATE` -> `60/55 C`), non-latching `BAY_QUARANTINED` & `EV_DOCK_ENERGIZED_BLOCK`, and `BACKUP_POWER_CAP_DEFER` (`min(10 kW, UPS/LFP rating)`).
- `host_tests_v2.cpp`: standalone C++17 v2 host unit tests covering `INV-08..14` boundaries under identical strict warning flags.
- `parity_driver_v2.cpp`: deterministic ASCII stdin/stdout v2 vector harness used by `tests/test_mpg_interlock_v2.py` to assert exact line-for-line parity across 13 HIL scenarios + 2,000 seeded random vectors.
- `run_host_tests.py`: portable build-and-run script invoked by `tools/check_all.py` for both v1 and v2 C++17 host tests and parity drivers.

## Proposed requirement traceability (all open/unverified)

| Requirement | Modeled host-reference behavior |
|---|---|
| `SR-MPG-001` | Latches `HYDRAULIC_PRESSURE_DROP` (`0.015 m` arrest drop) and v2 `CYLINDER_SKEW_FAULT` (`>= 25.0 mm` on `hyd_2to1` vertical moves) |
| `SR-MPG-002` | Latches `LATCH_FAULT` on drop-latch confirmation discrepancy; v2 blocks motion on energized latch-interlocked EV busbar pads (`EV_DOCK_ENERGIZED_BLOCK`) |
| `SR-MPG-003` | Hardwired grid occupancy, direction, slide-level, and active-vertical-bay mutual exclusion (`MUTUAL_EXCLUSION_BLOCK`); v2 adds non-latching `BAY_QUARANTINED` |
| `SR-MPG-004` | Latched faults preserve original cause(s), never auto-restart when inputs clear, and require zero-command manual reset (`DISABLED` -> explicit `arm(false)`); v2 adds 1oo2 dual-channel OR + `20.0 ms` `SENSOR_DISCORDANCE` |
| `SR-MPG-005` | Rejects over-envelope, zero, negative, or non-finite vehicle mass/dimensions (`VEHICLE_OVER_ENVELOPE`), latches `LIGHT_CURTAIN_BREACH`, and v2 latches `REAR_BUMPER_IMPACT` |
| `SR-MPG-006` / `SR-MPG-007` | Latches `LIMIT_SWITCH_FAULT` on end-of-travel faults or corrupted/non-finite/out-of-range numeric telemetry |
| `SR-MPG-010` | Enforces `65.0 C / 60.0 C` oil over-temperature hysteresis and `10 kW` / 1-bay HPU cap; v2 adds `-4.46 / -16.45 C` cold-oil cavitation hysteresis, `55/50 C` cooler-fan hysteresis + sticky `2000 ms` stall derate (`60/55 C`), and `BACKUP_POWER_CAP_DEFER` |
| `SR-MPG-012` | Latches `SLACK_CHAIN_FAULT` independent of supervisory sequencing |

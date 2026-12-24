<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-018A: OCE-MPG-01 Interlock v2 Dual-Channel HIL & Model-Check Screen

**CONCEPT ONLY -- SIMULATION-ONLY, NON-SAFETY-RATED HOST REFERENCE (`NOT_CERTIFIED_PL_SIL_TBD`).** This AI-assisted learning and engineering research note documents the additive **Interlock v2** host safety-gate reference (`open_construction_equipment.mpg_interlock_v2.MpgInterlockSupervisorV2`, mirrored in C++17 at `firmware/mpg01/interlock_gate_v2.hpp`). It contains **no** MCU, PLC, safety-relay, GPIO, or physical actuator API and provides **zero** ISO 13849 / IEC 61508 PL/SIL certification or physical release authority. All new v2 thresholds carry `v2SetpointStatus: "TBD"`.

## 1. Upstream Setpoint Synchronization

`calculate_mpg_interlock_v2()` cross-checks every v2 threshold against the live upstream analysis outputs and fails closed (`ConfigError`) on drift:

| Parameter | v2 Constant | Upstream Source | Status |
|---|---|---|---|
| `sensor_discordance_window_ms` | `20.0 ms` | `AN-MPG-005A` `sensorValidityMatrix.debounceWindow_ms` | Synced (`TBD`) |
| `cylinder_skew_trip_mm` | `25.0 mm` | `AN-MPG-007A` `dualCylinderSyncAndBinding.hardwiredSkewTripSetpoint_mm` | Synced (`TBD`) |
| `oil_cold_floor_vg46_c` | `-4.46 C` | `AN-MPG-010A` `summary.isoVg46ColdStartFloor_C` | Synced (`TBD`) |
| `oil_cold_floor_hvlp32_c` | `-16.45 C` | `AN-MPG-010A` `summary.hvlpVg32ColdStartFloor_C` | Synced (`TBD`) |
| `active_cooler_ua_w_k` | `25.0 W/K` | `AN-MPG-014A` `_ACTIVE_COOLER_UA_W_K` | Synced (`TBD`) |
| `small_ups_inverter_w` | `5000.0 W` | `AN-MPG-017A` `SMALL_UPS_INVERTER_KW * 1000` | Synced (`TBD`) |
| `shared_lfp_backup_w` | `18000.0 W` | `AN-MPG-017A` `SHARED_LFP_CONT_RATING_W` | Synced (`TBD`) |

Synthetic v2 hysteresis and timing assumptions (`v2SetpointStatus: "TBD"`):
- Cold-oil cavitation resume hysteresis: `+3.0 K` above fluid cold-start floor (`-1.46 C` for ISO VG 46; `-13.45 C` for HVLP VG 32).
- Cooler-fan hysteresis: ON `>= 55.0 C`, OFF `<= 50.0 C`; tach-loss stall timer `>= 2000.0 ms` latches sticky `fan_stall_derate` (cleared only by manual `reset()`), lowering over-temperature inhibit/resume from `65.0 / 60.0 C` to `60.0 / 55.0 C`.

## 2. Deterministic Evaluation Priority Order (Python & C++17 Identical)

1. **v2 Telemetry Validation:** Non-finite or out-of-range `scan_dt_ms` (`(0, 1000]`), non-finite `cylinder_skew_mm`, invalid `backup_inverter_rating_w`, out-of-range `quarantined_bays` / `ev_dock_energized_cells`, or malformed `channel_b` fail closed to `LIMIT_SWITCH_FAULT`.
2. **Cooler Fan Hysteresis & Stall Timer (`hyd_2to1` + finite oil temp):** Updates `cooler_fan_command` and accumulates `cooler_fan_stall_ms` on valid scan steps while commanded ON with tach fault; sets sticky `fan_stall_derate` at `>= 2000.0 ms`.
3. **1oo2 Dual-Channel OR & Discordance Timers:** Computes effective fault flags `ch_a OR ch_b` across all 6 channels and integrates per-channel discordance timers on valid scan steps while `ch_a != ch_b`, triggering `SENSOR_DISCORDANCE` at `>= 20.0 ms`.
4. **Latching Faults (`FAULT_LATCHED`):** Evaluates v1 `_collect_latching_causes` on effective 1oo2 flags plus `SENSOR_DISCORDANCE`, `CYLINDER_SKEW_FAULT` (`hyd_2to1` vertical moves when `|skew| >= 25.0 mm`), and `REAR_BUMPER_IMPACT`.
5. **Latched / Disabled Early Returns:** Preserves v1 zero-auto-restart (`FAULT_LATCHED`) and `DISABLED` gates verbatim.
6. **Degraded-Bay Quarantine (`BAY_QUARANTINED`):** Non-latching inhibit for any move whose source or destination bay is in `quarantined_bays`.
7. **EV Dock Energized Block (`EV_DOCK_ENERGIZED_BLOCK`):** Non-latching inhibit when `move.from_cell` is in `ev_dock_energized_cells`.
8. **Cold-Oil Cavitation Hysteresis (`OIL_COLD_CAVITATION_INHIBIT`):** Non-latching inhibit on `hyd_2to1` vertical moves below fluid floor until oil reaches `floor + 3.0 K`.
9. **Over-Temperature Hysteresis (`OIL_OVERTEMP_INHIBIT` [+ `COOLER_FAN_STALL_DERATE`]):** Uses `60.0 / 55.0 C` when derated or `65.0 / 60.0 C` nominally on `hyd_2to1` vertical moves.
10. **Backup Inverter / HPU Sequential Power Cap:** Under `on_backup_power`, caps `active + requested <= min(hpu_nominal_rating_w, backup_inverter_rating_w)` across all move kinds (`BACKUP_POWER_CAP_DEFER`), then applies the 1-bay concurrent lift cap on `hyd_2to1` vertical moves (`HPU_POWER_CAP_DEFER`).
11. **Permit (`ARMED` / `OK`).**

## 3. Model Checking (`INV-01..14`) & 13 HIL Scenarios

- **Backward Compatibility (`INV-01..07`):** Re-runs `AN-MPG-008A` `run_interlock_model_check(cfg, supervisor_cls=MpgInterlockSupervisorV2)` (`2,455` live transitions, `0` counterexamples), proving v2 preserves all v1 safety invariants verbatim while v1 outputs stay byte-identical.
- **Additive v2 Invariants (`INV-08..14`):** Exhaustively verifies 1oo2 dual-channel trip & 20 ms discordance (`INV-08`), 25 mm cylinder-skew / non-finite fail-closed / chain bypass / rear-bumper latching (`INV-09`), VG46 & HVLP32 cold-oil hysteresis (`INV-10`), cooler-fan hysteresis & sticky stall derate (`INV-11`), non-latching bay quarantine (`INV-12`), non-latching EV-dock energized block (`INV-13`), and 5 kW UPS / 18 kW LFP backup power caps (`INV-14`), all with `0` counterexamples.
- **13 Deterministic HIL Scenarios & C++17 Parity:** Replays 13 end-to-end fault-injection timelines (`NOMINAL_2L3B_RETRIEVAL` through `ALL_CHAIN_4L2B_IGNORES_HYD_GATES`) plus 2,000 seeded random vectors in `tests/test_mpg_interlock_v2.py` across both Python `MpgInterlockSupervisorV2` and C++17 `oce::mpg01::v2::InterlockGateV2` (`parity_driver_v2.cpp`) for exact line-for-line parity.

## 4. Reproduction

```bash
oce mpg-interlock-v2 --output-dir builds/analysis/mpg-interlock-v2
python3 firmware/mpg01/run_host_tests.py
```

Writes `result.json` and pure-ASCII CSP-safe `DWG-MPG-18-interlock-v2-dual-channel-hil-and-model-check.svg`.

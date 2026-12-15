<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# RIG3-TEST-PROTOCOL - ACMS-V2 Rig 3 M-SET Modular Truss & 50-Trial Zero-Operator Placement Protocol

**Status:** `AGENT_AUTHORED_UNREVIEWED` - concept test protocol only; requires functional safety & PE sign-off prior to energized hardware execution.

## 1. Pre-Run Checks & Safety Interlocks
1. Verify `4x M20 Gr 10.9` midspan splice bolt preloads, twin `D30 mm` climbing-pawl pin engagement, and slab tie-downs.
2. Perform `125%` static proof load (`1,250 kg` at midspan) measuring bending + shear-lag deflection (`<= L/600 = 10.0 mm`) and zero splice slip.
3. Verify hardwired dual-channel E-stop, perimeter light curtain, `12 m/s` anemometer wind-hold relay, and fail-safe Z-hoist brake stop time (`<= 100 ms`).
4. Verify mechanical core-bore backup fingers retain a `150 kg` dummy block across a deliberate actuator power cut (zero drop).

## 2. Phase 1 - Taguchi L9(3^4) Disturbance-Rejection Matrix (27 Trials)
Execute `R3-L9-01..09` (`3` replicates each = `27` trials) sweeping `init_xy_offset_mm (-20, 0, +20)`, `init_z_sag_thermal_mm (-15, 0, +15)`, `wind_gust_N (0, 300, 600)`, and `sensor_mode (nominal_dual, dust_haze, single_tracker_occlusion)`.

## 3. Phase 2 - 50 Consecutive Autonomous Placement Trials (`R3-T50-01..50`) & Fault Check (`R3-FLT-01`)
Execute `50` consecutive placements from `+/-20 mm` XY / `+/-15 mm` Z disturbances including:
- `5x` seeded single-tracker line-of-sight occlusions (`trials 10, 20, 30, 40, 50`)
- `5x` seeded `600 N` gust + dust haze runs (`trials 8, 18, 28, 38, 48`)
- `5x` seeded `0.35 mm` adjacent-block lip steps (`trials 6, 16, 26, 36, 46`)
- `5x` quick-change glazing/door dry-gasket cassette installations (`trials 12, 24, 34, 44, 49`)
- Plus `1x` mandatory negative-falsification **dual-tracker loss** check (`phase = fault_check`, `run_id = R3-FLT-01`, `sensor_mode = dual_tracker_loss`) verifying hard `SAFE_HOLD` with zero collision (`78` total audited records).

## 4. Data Ingestion & Gate Audit
Record all runs into the 19-column CSV template (`protocol/run-record-template.csv`) and audit offline via:
```bash
oce acms-v2 --rig3 --rig3-data path/to/rig3-runs.csv --json
```
All six assumed targets (`G-R3-01..06`) remain `ASSUMED_TARGET_UNREVIEWED` until reviewed and physically validated.

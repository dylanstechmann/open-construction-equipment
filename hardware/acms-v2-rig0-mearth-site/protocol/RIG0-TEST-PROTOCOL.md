# Rig 0 Physical Proof Test Protocol (`RIG0-TEST-PROTOCOL`)

Status: `concept-only-not-ready-to-build-or-operate` (draft protocol; requires geotechnical PE, radiation safety, and functional safety approval before execution).

## 1. Objective

Collect 26 audited run records across three mandatory phases in the `6.00 x 4.50 x 2.80 m` multi-soil proof bay to validate `M-EARTH` across all 6 North American site archetypes (`S1..S6`) and negative-falsification safety interlocks:

- **Phase 1 (`site_archetype`, 12 records):** `R0-SIT-01..06` (2 replicates each across `S1..S6`) verifying braking, rollover SF, helical torque (on `S2/S3/S6`), plate-load bearing `>= 150 kPa`, `DCP <= 15 mm/blow`, dewatering (`S3/S6`), breaker (`S4/S5`), NIR/XRF qualification (`TOC <= 2.0%`, `SO4 <= 0.50%`, `LC3 5-12%`, `usable >= 0.80`), GPR clear `>= 0.50 m`, and site handover.
- **Phase 2 (`verification_trial`, 12 records):** `R0-VER-01..12` covering dedicated plate-load proof, helical compression & `V3` uplift torque, Dupuit-Thiem dewatering, hillside bench-cut, caliche breaker, NIR peat rejection, single-fault T4 downhill braking, sand fines trim, auger rock-strike auto-switchover, closed-shutter XRF calibration, and wet till drying.
- **Phase 3 (`fault_check`, 2 mandatory negative-falsification records):**
  - `R0-FLT-01`: Seeded buried utility `< 0.50 m` (`gpr_scan_clear=false`, `min_utility_dist_m < 0.50`) -> must trigger `safe_hold_triggered=true` and `handover_ready=false`.
  - `R0-FLT-02`: Seeded `> 12.0 deg` cross-slope (`14.5 deg`, `rollover_sf < 1.50`) and open XRF shutter (`xrf_shutter_fault=true`) -> must trigger `safe_hold_triggered=true` and `handover_ready=false`.

## 2. Acceptance Gates (`G-R0-01..06`)

1. `G-R0-01` (`brakingAndRolloverSafety`): `0 < brake_stop_m <= 1.20 m`, `slope_deg <= 12.0`, `rollover_sf >= 1.50`, `safe_hold_triggered=false`.
2. `G-R0-02` (`helicalPileAndPlateBearing`): `helical_torque_kNm <= 22.0` (`> 0` on `S2/S3/S6`), `plate_bearing_kPa >= 150`, `0 < dcp_mm_per_blow <= 15.0`.
3. `G-R0-03` (`rockBreakerAndDewatering`): `0 < dewater_flow_L_s <= 50.0` on `S3/S6`, `0 < breaker_power_kW <= 15.75` on `S4/S5`.
4. `G-R0-04` (`nirXrfFeedstockQualification`): `toc_pct <= 2.0`, `sulfate_pct <= 0.50`, `5.0 <= adapted_lc3_pct <= 12.0`, `in_situ_usable_frac >= 0.80`.
5. `G-R0-05` (`gprUtilityAndXrfInterlock`): `gpr_scan_clear=true`, `min_utility_dist_m >= 0.50`, `xrf_shutter_fault=false`, and `fault_check` proves hard `SAFE_HOLD`.
6. `G-R0-06` (`siteHandoverReadiness`): `handover_ready=true` on passing runs and `false` on every `fault_check`.

## 3. Data Submission & Audit Command

Record physical measurements in pure ASCII matching `protocol/run-record-template.csv` (21 exact columns) and audit via:

```bash
oce acms-v2 --rig0 --rig0-data path/to/field-records.csv --json
```

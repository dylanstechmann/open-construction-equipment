# Fleet Bootstrap & Stage 5 Swarm Verification Protocol (`FLEET-TEST-PROTOCOL`)

Status: `concept-only-not-ready-to-build-or-operate` (draft protocol; requires functional safety, logistics, and pilot operations review before field execution).

## 1. Objective

Collect 24 audited campaign records across three mandatory phases validating multi-site dispatch, storm-blackout thermal protection, self-replication kit handoff, Stage 5 roving maintenance scaling (`100..5,000` mansions), and negative-falsification dispatch interlocks:

- **Phase 1 (`multisite_campaign`, 12 records):** `FB-MS-01..12` across `Q1..Q3` and profiles `P1_nominal_multisite`, `P2_storm_blackout_4day`, `P3_mode_a_replication`, `P4_mode_b_replication` verifying `0` double-bookings, `0` crucible freezes, `0 < max_pod_gross_t <= 20.0 t`, `min_van_soc_pct >= 25.0%`, and selective exterior `M-SET` disable whenever `wind_gust_mps > 12.0` while indoor `M-SERVE` remains enabled.
- **Phase 2 (`stage5_maintenance`, 10 records):** `FB-S5-01..10` across `M1..M5` (`100`, `500`, `1,000`, `2,500`, `5,000` occupied mansions -- nominal P1/P2 + 2x surge / T10 rescue) verifying `roving_vans >= 2`, `0 < p1_sla_99_h <= 4.0 h`, `c5_refurb_reuse_frac >= 0.85`, and `0 < annual_maint_kwh_per_mansion <= 55.0`.
- **Phase 3 (`fault_check`, 2 mandatory negative-falsification records):**
  - `FB-FLT-01`: Seeded machine double-booking (`double_book_count=1`) + overweight pod (`22.4 t > 20.0 t`) -> must prove `safe_hold_triggered=true` and `dispatch_authorized=false`.
  - `FB-FLT-02`: Seeded `> 12.0 m/s` storm crane override (`16.5 m/s`, `mset_ext_enabled=true`) + `< 25%` SoC (`14.0%`) -> must prove `safe_hold_triggered=true` and `dispatch_authorized=false`.

## 2. Data Submission & Audit Command

Record pure-ASCII campaign data matching `protocol/run-record-template.csv` (19 exact columns) and audit via:

```bash
oce acms-v2 --fleet --fleet-data path/to/campaign-records.csv --json
```

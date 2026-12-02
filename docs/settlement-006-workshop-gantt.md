<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-006` Phase 4.1 Workshop Gantt, Slot-Resolved Power Profile & CTL-01 Reconciliation (`oce workshop-gantt-v1`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-006` Phase 4.1 workshop Gantt and power profile artifact ([`examples/settlement-006/workshop-gantt-and-power-profile.json`](../examples/settlement-006/workshop-gantt-and-power-profile.json)) are AI-assisted, agent-run personal hobby and learning exercises. All OCE hardware platforms, CTL-01 attachments, workshop shift schedules, electrical/thermal load profiles, `deep-space-ship` zero-g workshop allowances, and active `CAP-INC-01/02/03/05` (`10` parts) build queues are synthetic, illustrative, and strictly **`R0` concept only** (`physical_fabrication_completed=false`, `synthetic_illustrative_only=true`). Upstream `follow-me-drone-agent` 4 printable CAD parts remain unprinted **`R2` slicer estimates** (`measured=false`, `r3_printed=false`, `r4_tested=false`, `r5_released=false`, none is a flight part) and its 3 BOM items remain unmodeled `R0` placeholders. **`BG-001`–`BG-015` remain UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), lifecycle gates **`G0`–`G7`** remain **`not_met`**, `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, `habitability_assessed` remains **`false`**, and consumable/part masses remain `null` (`not_assessed`). Owner review pending (not owner-supplied requirements).

## Overview and provenance

Phase 4.1 builds `open-construction-equipment`'s `settlement-006` deterministic integer-week workshop Gantt (`P1–P2` pre-build/commissioning + `W1..W11` fabrication weeks), slot-resolved daily electrical and thermal load profiles across all 9 sites, Florida storm-window avoidance proof, and rural-Florida CTL-01 charger/energy reconciliation directly from vendored Hub Phase-3 allocation CSVs and local OCE fixtures:

- **Vendored canonical scenario:** [`examples/settlement-006/scenario.json`](../examples/settlement-006/scenario.json) (`16069` bytes, SHA-256 `ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8`).
- **Vendored Hub Phase-3 allocation CSVs (byte-identical from `habitat-resource-sandbox`):**
  - [`examples/settlement-006/hub/task-assignments.csv`](../examples/settlement-006/hub/task-assignments.csv) (`76071` bytes, SHA-256 `3d7a84c5bf3f34e7f85f8b9bcfa8073255366a6bdcdb1528b795efbdc8535936`).
  - [`examples/settlement-006/hub/site-summary.csv`](../examples/settlement-006/hub/site-summary.csv) (`2203` bytes, SHA-256 `1b05b34a101a60f4ce982014cd9f19d3675774213e8256dca9b7b25a39923a34`).
  - [`examples/settlement-006/hub/counterfactual-cap-inc.csv`](../examples/settlement-006/hub/counterfactual-cap-inc.csv) (`11704` bytes, SHA-256 `bc39b6f51908caf6dbcbe7c8473b204e8fa582f126d1e1a22d8274f9923d794f`).
- **Emitted workshop Gantt & power profile v1:** [`examples/settlement-006/workshop-gantt-and-power-profile.json`](../examples/settlement-006/workshop-gantt-and-power-profile.json) (`535814` bytes, SHA-256 `d88b48e9228af6e095e99f5bd6c143f1242e275e191f99b00663692cf6cb4670`), conforming to `open-construction-equipment/workshop-gantt-and-power-profile/1` (`schema_version: 1.0.0`).
- **Emitter module:** [`src/open_construction_equipment/workshop_gantt_v1.py`](../src/open_construction_equipment/workshop_gantt_v1.py).
- **Regression test suite:** [`tests/test_workshop_gantt_v1.py`](../tests/test_workshop_gantt_v1.py).
- **Frozen Phase-2 contribution preserved byte-exact:** [`examples/settlement-006/operations-contribution.json`](../examples/settlement-006/operations-contribution.json) (`12633` bytes, SHA-256 `f52ac637e783d55b2e10c2ec6b23bfa653c62b91ee6b4ec2d077326246a93f9c`) is completely untouched.
- **Cross-repo read-only reference pins:** `rural-florida-agriculture/examples/settlement-006/storm-resilience-and-nutrient-replenishment.json` (`154771` bytes, SHA-256 `ccd5c0f823c5f7aa4cd5e6ec56723562001b13350b93c6d0163d78866dfef65b`), `habitat-resource-sandbox/examples/settlement-006/allocation/allocation.json` (`1592555` bytes, SHA-256 `c0ba3a89a0501267e5c3a54ebf138d2a6adfd78c59292f9a857c6e4ace77c7c9`, Hub commit `27b8ed8c7a`), `follow-me-drone-agent/examples/settlement-005/spares-fab-coupling-v2.json` (`39723` bytes, SHA-256 `86b1d10caa1b3d91f9a72b886e94db34b03c4b8bec3fc3ad296bf32bd3f6a18e`), and `humanoid-robotics/examples/settlement-003/capability-roadmap.json` (`51697` bytes, SHA-256 `ab1434ba09064fe0dbc0df20cedf1034f9dba9afd232d2c0e269aa2d592ebae4`).

## Commands

Reproduce the committed `workshop-gantt-and-power-profile/1` JSON artifact byte-for-byte from a source checkout and run offline self-checks:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment workshop-gantt-v1 \
  --scenario examples/settlement-006/scenario.json \
  --task-assignments examples/settlement-006/hub/task-assignments.csv \
  --site-summary examples/settlement-006/hub/site-summary.csv \
  --counterfactual-cap-inc examples/settlement-006/hub/counterfactual-cap-inc.csv \
  --out examples/settlement-006/workshop-gantt-and-power-profile.json

PYTHONPATH=src python3 -B -m open_construction_equipment.workshop_gantt_v1 check
```

After wheel installation, `oce workshop-gantt-v1` and `oce validate` (`workshopGanttV1Checked: 1`) execute the same offline emitter and verification checks against installed package data under `share/open-construction-equipment`.

## 1. Programmatic Phase-3 Least-Displacement `fabrication_bay` Reconciliation (`80.652354` h/wk)

`workshop_gantt_v1.py` parses all `283` rows of [`examples/settlement-006/hub/task-assignments.csv`](../examples/settlement-006/hub/task-assignments.csv) directly and cross-checks every site against `site-summary.csv` and all 4 counterfactual scenarios in `counterfactual-cap-inc.csv`:

- **Portfolio `fabrication_bay` invariant under `prefer_non_humanoid_stationary_first`:** **`80.652354` h/wk** (`23.652354` h/wk `additive_fabrication` + `57` h/wk `machine_maintenance`) across all 9 sites and **all 4 counterfactual scenarios**, with **`0` h/wk `fabrication_bay -> humanoid` displacement** and **`0` crew hours lost** vs legacy `standard`.
- **Stationary-first vs legacy `standard` delta:** In `baseline_r0`, `prefer_non_humanoid_stationary_first` retains **`+32.5` h/wk** of `machine_maintenance` on stationary `fabrication_bay` benches (`80.652354` vs `48.152354` h/wk), saving **`65` / `0` / `6` / `102` kWh/wk** of humanoid Pocket Pal charging across `baseline_r0` / `same_fleet` / `targeted_fleet_relief` / `full_fleet_relief` while keeping `BAY-FAB-01` additive headroom unchanged at every site.

| Scenario | Primary `fabrication_bay` (`h/wk`) | Legacy `standard` `fabrication_bay` (`h/wk`) | Primary `fab -> humanoid` Displacement (`h/wk`) | Legacy `fab -> humanoid` Displacement Below Base (`h/wk`) | Pocket Pal Charging Saved vs Legacy (`kWh/wk`) | Crew Delta (`h/wk`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline_r0` | `80.652354` | `48.152354` | `0` | `0` | `65` | `0` |
| `post_cap_inc_same_fleet` | `80.652354` | `80.652354` | `0` | `0` | `0` | `0` |
| `post_cap_inc_targeted_fleet_relief` | `80.652354` | `77.652354` | `0` | `3` | `6` | `0` |
| `post_cap_inc_full_fleet_relief` | `80.652354` | `29.652354` | `0` | `18.5` | `102` | `0` |

## 2. Deterministic Integer-Week Workshop Gantt (`P1–P2` + `W1..W11`): Pooled vs Dedicated

> Comparative alternative sites are evaluated individually per site and are never summed as concurrent multi-planet deployments.

- **Pre-build / commissioning phase (`P1–P2`):** On the 3 atmospheric sites (`earth-subsurface`, `earth-surface-rural-florida`, `sky-island`), pre-ops `WO-DRN-001` (`3.5` h/wk) runs the 4-part unprinted `R2` CAD commissioning kit (`DRONE-PRINTABLE-SPARES-KIT`: `flex_test_bars`, `fit_gauge`, `thrust_stand`, `tag_enclosure`; `5.569722` h print + `4 × 0.25 = 1` h setup = **`6.569722` h/kit**: `3.5` h in `P1` + `3.069722` h in `P2`, `0.430278` h residual `P2` slack), strictly mutually exclusive from `W1..W11` recurring drone spares (`3.019618` h/wk envelope -> `0.480382` h/wk headroom).
- **Steady-state + one-time `CAP-INC` phase (`W1..W11`):** Schedules all `10` active `CAP-INC` parts (`CAP-INC-01` [3 parts, `14` h], `CAP-INC-03` [2 parts, `10` h], `CAP-INC-02` [3 parts, `14` h, enclosed sites only], `CAP-INC-05` [2 parts, `7` h]; `45` h/enclosed site, `31` h rural Florida; `301` h 7-site roadmap, `+45` h optional `deep-space-ship` = `346` h; `WO-LS-001` preserved at full `5.25` h/wk after retiring `open-perfusion-rig`).

| Site ID | Fab Bay Cap (`h/wk`) | Phase-3 Recurring (`h/wk`: Add / Maint) | `BAY-FAB-01` Headroom (`h/wk`) | One-Time `CAP-INC` (`h`) | `P1–P2` Drone Kit (`h`) | Pooled `BAY-FAB-01` (`wk` exact / int) | Dedicated Slots (`wk` exact / int, bottleneck) | Weeks Saved by Pooling (int) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `earth-subsurface` | `35` | `22.698568` (`5.448568` / `17.25`) | `12.051432` | `45` | `6.569722` | `3.733996` / **`4`** (`W1–W4`) | `8.507471` / **`9`** (`WO-ROB-001`) | **`5`** |
| `earth-surface-rural-florida` | `35` | `20.269618` (`3.019618` / `17.25`) | `14.480382` | `31` | `6.569722` | `2.140828` / **`3`** (`W1–W3`) | `6.24503` / **`7`** (`WO-DRN-001` env; `4` duty-scaled) | **`4`** |
| `earth-underwater` | `29.75` | `5.2512` (`2.2512` / `3`) | `15.2488` | `45` | `0` | `2.951052` / **`3`** (`W1–W3`) | `8.003201` / **`9`** (`WO-ROB-001`) | **`6`** |
| `mars-subsurface` | `40.25` | `5.799548` (`2.799548` / `3`) | `14.700452` | `45` | `0` | `3.06113` / **`4`** (`W1–W4`) | `9.794111` / **`10`** (`WO-ROB-001`) | **`6`** |
| `moon-subsurface` | `42` | `5.986927` (`2.986927` / `3`) | `14.513073` | `45` | `0` | `3.100653` / **`4`** (`W1–W4`) | `10.605049` / **`11`** (`WO-ROB-001`) | **`7`** |
| `orbital-station` | `29.75` | `3.814275` (`0.814275` / `3`) | `16.685725` | `45` | `0` | `2.696916` / **`3`** (`W1–W3`) | `5.410615` / **`6`** (`WO-ROB-001`) | **`3`** |
| `sky-island` | `29.75` | `11.132218` (`5.132218` / `6`) | `12.367782` | `45` | `6.569722` | `3.638486` / **`4`** (`W1–W4`) | `7.649646` / **`8`** (`WO-ROB-001`) | **`4`** |
| `deep-space-ship` | `14` | `5.7` (`1.2` / `4.5`) | `9.3` nom (`8.3` net) | `0` (`+45` opt.) | `0` | `0` (`2.891566` opt. add only) | `0` (`21` h mach pre-launch req.) | `0` |
| `satellite-platform` | `0` | `0` (`0` / `0`) | `0` | `0` | `0` | `0` | `0` | `0` |

Pooling idle `BAY-FAB-01` slot headroom cuts `CAP-INC` one-time completion time from **`6–11` integer weeks** down to **`3–4` integer weeks** (`3–7` weeks saved per site) without exceeding `BAY-FAB-01` (`17.5` h/wk) or site `fabrication_bay` capacity in any week. On `deep-space-ship`, retaining `+4.5` h/wk of stationary zero-g bench maintenance (`2.5` h/wk anchored-unit self-maintenance + `2` h/wk OCE printer maintenance) uses `1` h/wk of pooled workbench time above the nominal `3.5` h/wk bench slot, leaving `8.3` h/wk net full workshop headroom (`9.3` h/wk nominal additive slot) while keeping `machining_welding` strictly excluded.

## 3. Slot-Resolved Daily Electrical & Thermal Load Profiles & Florida Storm-Window Proof

All terrestrial and habitat workshop electrical schedules are derived verbatim from [`examples/settlement-002/fab-schedule.json`](../examples/settlement-002/fab-schedule.json) with 24-hour hourly bins closing identically (`0` residual) to the daily totals, conservative first-law waste heat (`kWh_th/d = kWh_e/d`), and Hub `+8%` closed-habitat thermal-rejection electrical coupling (`0.08 kWh_e/kWh_th`):

| Site ID | Daily Electricity (`kWh/d`) | `BAY-FAB-01` / `BAY-MAINT-01` (`kWh/d`) | Peak Slot Power (`kW` / `kW_th`) | Applied Thermal Overhead (`kWh/d`) | Coupled Demand (`kWh/d`) | Active Window (`HH:MM`) | Phase-3 Recurring Utilized (`kWh/d`) |
| --- | ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| `earth-subsurface` | **`5.65`** | `3.6` / `2.05` | `1.6` | `0.452` (`+8%`) | `6.102` | `08:00–14:10` | `3.141573` |
| `earth-surface-rural-florida` | **`5.65`** | `3.6` / `2.05` | `1.6` | `0` (ambient; `0.452` ref) | `5.65` | **`08:00–14:10`** | `2.641893` |
| `moon-subsurface` | **`7.535`** | `3.96` / `3.575` | `1.76` | `0.6028` (`+8%`) | `8.1378` | `08:00–15:20` | `1.114021` |
| `mars-subsurface` | **`7.04`** | `3.96` / `3.08` | `1.76` | `0.5632` (`+8%`) | `7.6032` | `08:00–15:05` | `1.039815` |
| `earth-underwater` | **`4.9`** | `3.6` / `1.3` | `1.6` | `0.392` (`+8%`) | `5.292` | `08:00–13:15` | `0.781451` |
| `orbital-station` | **`3.675`** | `2.7` / `0.975` | `1.2` | `0.294` (`+8%`) | `3.969` | `08:00–13:15` | `0.36404` |
| `sky-island` | **`3.92`** | `2.88` / `1.04` | `1.28` | `0.3136` (`+8%`) | `4.2336` | `08:00–13:15` | `1.353988` |
| `deep-space-ship` (declared 0 g) | **`2.1`** | `1.8` / `0.3` | `1.2` | `0.168` (`+8%`) | `2.268` | `08:00–10:10` | `0.591429` |
| `satellite-platform` | **`0`** | `0` / `0` | `0` | `0` | `0` | inactive | `0` |

- **Rural Florida `15:00–19:00` storm-outage avoidance proof:** All 8 scheduled rural-Florida workshop slots execute between **`08:00` and `14:10`** (`1.266667` kWh in `08:00–09:00`, `4.216666` kWh = `74.631257%` inside `09:00–14:00` solar envelope, `0.166667` kWh in `14:00–14:10`, and **`0` kWh** inside `15:00–19:00`), providing a **`50`-minute pre-storm buffer** and **`0` kWh workshop storm shed**. Because active `CAP-INC` build batches consume only unallocated `BAY-FAB-01` headroom inside those already-scheduled `08:00–14:10` slots, build weeks preserve the exact `14:10` completion boundary and `0` kWh storm shed.

## 4. Rural-Florida CTL-01 Charger & Energy Reconciliation

| Ledger Basis | Duty (`h/wk`) | Machine Energy | AC Charger Input (`0.9` eff) | Window & Charger Fit |
| --- | ---: | ---: | ---: | --- |
| OCE light-yard baseline (`synthetic-operating-handoff.json`) | `11.7` | `7.542857` kWh/d (`52.8` kWh/wk) | **`8.380952` kWh/d** (`~8.38` kWh/d; `58.666667` kWh/wk) | `42.328%` of `3.3 kW × 6 h = 19.8 kWh/d` single-phase window |
| OCE full-attachment rural-Florida (`implement-matrix.json`, 6 op-days/wk) | `24` (`23` Phase-3 alloc) | `31.575` kWh/op-day (`189.45` kWh/wk) | **`35.083333` kWh/op-day** (`210.5` kWh/wk) | `4.18608×` baseline; exceeds `19.8` kWh `6 h` single-phase window by `+15.283333` kWh/op-day |
| RFA midday solar charging block (`10:00–11:30`, `8` kW) | — | `10.8` kWh/op-day (`64.8` kWh/wk) | **`12` kWh/op-day** (`72` kWh/wk) | Covers `34.204276%` of full CTL-01 duty inside `09:00–14:00` solar envelope |
| **Overnight split top-up (`00:00–07:00`, `7` h off-storm grid)** | — | `20.775` kWh/op-day (`124.65` kWh/wk) | **`+23.083333` kWh/op-day** (`+138.5` kWh/wk) | **`3.297619` kW `<= 3.3` kW** OCE single-phase charger (`0.002381` kW margin); restores **`0` kWh** wet-season storm shed vs `19.151824` kWh shed under full midday charging (`135/140` kWh battery) |

Combined rural-Florida OCE op-day load (`5.65` kWh workshop `08:00–14:10` + `12` kWh CTL-01 midday solar `10:00–11:30` + `23.083333` kWh CTL-01 overnight `00:00–07:00` = `40.733333` kWh/op-day) places **`0` kWh** inside the `15:00–19:00` storm window while keeping one-time `BUNKER-01` construction energy (`246` kWh modeled subtotal) strictly excluded and RFA's farm energy ledger unmodified.

## Standing gates, packaging, and untouched baselines

- `BG-001`–`BG-015` remain **UNRESOLVED** (`bunker_gates_status: "BG-001..015 UNRESOLVED"`); any resolved gate fails the emitter closed.
- Lifecycle gates **`G0`–`G7`** remain **`not_met`** (`readiness: "R0"`, `physical_fabrication_completed: false`, `synthetic_illustrative_only: true`, `fabricationRelease: false`, `physical_operation_authorized: false`, `physicalValidationPerformed: false`).
- `CERN-OHL-S-2.0` `.scad` files remain strictly excluded from `pyproject.toml` `data-files` and `src/` (`0` `.scad` entries).
- `examples/settlement-006/operations-contribution.json` (`f52ac637e783d55b2e10c2ec6b23bfa653c62b91ee6b4ec2d077326246a93f9c`), `examples/settlement-006/scenario.json`, `src/open_construction_equipment/settlement_006_contract.py`, and all `settlement-001..005` files remain byte-untouched.

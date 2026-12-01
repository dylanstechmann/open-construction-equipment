<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-002` Multi-Site Contribution & Fabrication-Bay Scheduler (`oce fab-schedule`, `oce settlement-multisite`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-002` artifacts are AI-assisted, agent-run personal hobby and learning exercises. All quantities, workshop work orders, site envelopes, and service links are synthetic and illustrative. `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), integrated `deep-space-ship` remains **deferred**, and `sustainability` remains **`not_assessed`**. No physical, habitation, agronomic, fabrication, or construction readiness is claimed.

## Overview and provenance

`open-construction-equipment` maps to zone `fabrication-yard` (`Fabrication & Construction Yard`) across all **7** modeled sites in the cross-repository `settlement-002` multi-site comparative scenario (`settlement-scenario/2`): `earth-subsurface`, `earth-underwater`, `mars-subsurface`, `moon-subsurface`, `orbital-station`, `satellite-platform`, and `sky-island` (with `deep-space-ship` explicitly deferred).

- **Vendored canonical scenario:** [`examples/settlement-002/scenario.json`](../examples/settlement-002/scenario.json) (`9129` bytes, SHA-256 `6ea84242c01b3dfdb44ce62723e6de99651c0ccab531f7f120cfd0ea1b35e9ea`), vendored byte-exact from the hub `settlement-scenario/2` fixture.
- **Emitted workshop schedule:** [`examples/settlement-002/fab-schedule.json`](../examples/settlement-002/fab-schedule.json) (`113438` bytes, SHA-256 `154a30339c26320c7b6b5c350d41e51c75ad6d8dbe804d360677f72a126d973a`), conforming to `open-construction-equipment/fabrication-bay-schedule/1`.
- **Emitted multi-site contribution:** [`examples/settlement-002/contribution.json`](../examples/settlement-002/contribution.json) (`44573` bytes, SHA-256 `0dced13845bb2ab6e3d73a5121e2389b63f18b218d29b7f632e909803867dbec`), conforming to `settlement-contribution/2`.
- **Emitter modules:** [`src/open_construction_equipment/fab_schedule.py`](../src/open_construction_equipment/fab_schedule.py) and [`src/open_construction_equipment/settlement_multisite.py`](../src/open_construction_equipment/settlement_multisite.py).
- **Provenance & upstream credit:** AI-assisted and agent-run from existing repository fixtures (`settlement-001` baseline, operating-handoff, agriculture-support, BUNKER-01 registers, concept BOM, proposed maintenance intervals, and synthetic pathways); not owner-supplied requirements and not personally performed engineering review. Upstream hub contract and multi-site validator credit belongs to the sibling `habitat-resource-sandbox` repository (`settlement_multisite.py`), with cross-zone coordination spanning `humanoid-robotics`, `follow-me-drone-agent`, `aerial-workload-study`, `rural-florida-agriculture`, and `uniStemCourseSimulators`.

## Commands

Reproduce `examples/settlement-002/fab-schedule.json` and `examples/settlement-002/contribution.json` byte-for-byte from a source checkout:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment fab-schedule \
  --scenario examples/settlement-002/scenario.json \
  --out examples/settlement-002/fab-schedule.json

PYTHONPATH=src python3 -B -m open_construction_equipment settlement-multisite \
  --scenario examples/settlement-002/scenario.json \
  --out examples/settlement-002/contribution.json
```

Write deterministic rollups and artifacts into ignored `builds/fab-schedule/` and `builds/settlement-002/`:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment fab-schedule --json
PYTHONPATH=src python3 -B -m open_construction_equipment settlement-multisite --json
```

After installation, `oce fab-schedule` and `oce settlement-multisite` run the same commands using installed package data under `share/open-construction-equipment`.

## Fabrication-bay & maintenance work-order scheduler (`fab_schedule.py`)

`build_fabrication_bay_schedule()` deterministically allocates non-overlapping sequential daily workshop slots (`08:00`–`16:00`, `480 min` shift window, `10 min` synthetic lockout/setup changeover gap between slots) across two synthetic stations — **`BAY-FAB-01`** (`fabrication_bay_time`) and **`BAY-MAINT-01`** (`equipment_maintenance`) — ordered by `(priority, work_order_id)`.

### Earth subsurface baseline work-order schedule (`earth-subsurface`)

| Work order | Priority | Requesting zone | Service | Station | Slot (clock) | Duration (min / h) | Power (kW) | Energy (kWh/d) | Part family / scope |
| --- | ---: | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `WO-LS-001` | 1 | `life-support` | `fabrication_bay_time` | `BAY-FAB-01` | 08:00–08:45 | 45 / 0.75 | 1.6 | 1.20 | Scrubber & water-pump mounting brackets |
| `WO-LS-002` | 1 | `life-support` | `equipment_maintenance` | `BAY-MAINT-01` | 08:55–09:40 | 45 / 0.75 | 0.8 | 0.60 | Scrubber blower, treatment pump & thermal-rejection bench repair |
| `WO-ROB-001` | 2 | `robotics-bay` | `fabrication_bay_time` | `BAY-FAB-01` | 09:50–10:35 | 45 / 0.75 | 1.6 | 1.20 | Humanoid robot wear parts, brackets & adapters (`RI-015/019/020`) |
| `WO-ROB-002` | 2 | `robotics-bay` | `equipment_maintenance` | `BAY-MAINT-01` | 10:45–11:15 | 30 / 0.50 | 0.8 | 0.40 | Humanoid joint-harness & actuator bench inspection |
| `WO-DRN-001` | 3 | `drone-ops` | `fabrication_bay_time` | `BAY-FAB-01` | 11:25–11:55 | 30 / 0.50 | 1.2 | 0.60 | Drone airframe struts, skids & optical sensor-mount spares |
| `WO-DRN-002` | 3 | `drone-ops` | `equipment_maintenance` | `BAY-MAINT-01` | 12:05–12:35 | 30 / 0.50 | 0.6 | 0.30 | Drone motor-mount, gimbal & telemetry-harness bench diagnostics |
| `WO-FRM-001` | 3 | `farm` | `fabrication_bay_time` | `BAY-FAB-01` | 12:45–13:15 | 30 / 0.50 | 1.2 | 0.60 | Hydroponic tray brackets, manifold clips & irrigation fixtures |
| `WO-OCE-001` | 4 | `fabrication-yard` | `equipment_maintenance` | `BAY-MAINT-01` | 13:25–14:10 | 45 / 0.75 | 1.0 | 0.75 | `OCE-CTL-01` (`BF-001`) daily proposed `SVC-001..SVC-020` inspection |

Earth baseline workshop totals: **`2.5 h/d` `fabrication_bay_time` (`3.6 kWh/d`) + `2.5 h/d` `equipment_maintenance` (`2.05 kWh/d`) = `5.0 h/d` and `5.65 kWh/d`** in a declared `24.0 m2` enclosed workshop bay. Daily consumables mass (`consumables_kg_per_day`) and workshop water (`water_l_per_day`) remain **`null` (`not_assessed`)** and are never imputed.

Site-specific schedule rules:

- **`moon-subsurface`** (`0.165 g`, vacuum external): adds priority-2 **`WO-DUST-001`** (`60 min`, `1.2 kW` nominal) for abrasive lunar regolith airlock decontamination and vacuum-seal inspection, with `1.1x` workshop filtration/thermal power overhead (`6.0 h/d`, `7.535 kWh/d`, 9 slots).
- **`mars-subsurface`** (`0.38 g`, thin CO2 external): adds priority-2 **`WO-DUST-001`** (`45 min`, `1.0 kW` nominal) for Martian fine-dust filter cleaning, perchlorate-safe seal checks, and battery pre-heat verification, with `1.1x` filtration/thermal power overhead (`5.75 h/d`, `7.04 kWh/d`, 9 slots).
- **`earth-underwater`, `orbital-station`, `sky-island`**: compact indoor workshop/maintenance bay only — excludes heavy earthmoving fleet work order `WO-OCE-001` and schedules all 7 cross-zone client slots (`4.25 h/d`) with site power multipliers (`1.0x` subsea = `4.9 kWh/d`, `0.75x` orbital microgravity rack = `3.675 kWh/d`, `0.8x` lightweight wind-intermittent sky-island = `3.92 kWh/d`).
- **`satellite-platform`**: uncrewed platform — `active=false`, `0` scheduled slots, all 8 base work orders recorded as deferred/inapplicable.

## 7-site applicability & resource breakdown

On `earth-subsurface`, `settlement-002` **integrates** the derived `settlement-001` baseline (`8.380952 kWh/d` charger input, `192.0 m2` yard geofence, `2.171429 crew h/d`, `1.0 robot h/d`) with the declared workshop bay schedule from `fab-schedule.json` (`5.65 kWh/d`, `24.0 m2` enclosed bay, `5.0 crew h/d`). Combined electricity, floor area, and crew totals are marked `declared_assumption` because synthetic workshop load declarations are added to the derived baseline; `robot_hours_per_day` (`1.0 h/d`) remains `derived` on `earth-subsurface`.

| Site (`site_id`) | Applicability | Mode | Electricity (kWh/d) | Floor area (m2) | Crew (h/d) | Robot (h/d) | Workshop WOs (fab / maint h/d) |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `earth-subsurface` | `applicable` | Full yard + enclosed workshop | `14.030952` (`8.380952` + `5.65`) | `216.0` (`192.0` + `24.0`) | `7.171429` (`2.171429` + `5.0`) | `1.0` (`derived`) | 8 (`2.5` / `2.5`) |
| `earth-underwater` | `limited_envelope` | Compact subsea indoor bay | `4.9` | `18.0` | `4.25` | `0.5` | 7 (`2.5` / `1.75`) |
| `mars-subsurface` | `limited_envelope` | Fine-dust regolith + workshop | `16.468571` (`9.428571` + `7.04`) | `144.0` (`120.0` + `24.0`) | `7.921429` (`2.171429` + `5.75`) | `1.25` | 9 (`2.5` / `3.25`) |
| `moon-subsurface` | `limited_envelope` | Vacuum/regolith + workshop | `18.01119` (`10.47619` + `7.535`) | `120.0` (`96.0` + `24.0`) | `8.171429` (`2.171429` + `6.0`) | `1.5` | 9 (`2.5` / `3.5`) |
| `orbital-station` | `limited_envelope` | Compact 0 g rack/glovebox | `3.675` | `12.0` | `4.25` | `0.0` | 7 (`2.5` / `1.75`) |
| `satellite-platform` | `not_applicable` | Uncrewed, no local workshop | `0.0` | `0.0` | `0.0` | `0.0` | 0 (`0.0` / `0.0`) |
| `sky-island` | `limited_envelope` | Compact lightweight deck bay | `3.92` | `16.0` | `4.25` | `0.5` | 7 (`2.5` / `1.75`) |

Across **all 7 sites**, the five out-of-scope canonical resources — `water_l_per_day`, `drone_flight_minutes_per_day`, `oxygen_kg_per_day`, `consumables_kg_per_day`, and `food_kcal_per_day` — remain strictly **`not_assessed` (`null`)** and are never imputed.

## Cross-zone services

- **Provides:**
  - `excavation_and_earthworks` (`counterpart_zone: "life-support"`, `status: "planned"`) — synthetic BUNKER-01 earthmoving quantity/schedule modeling for Earth, Moon, and Mars subsurface profiles (`109.5 m3` terrestrial reference; inapplicable on underwater, orbital, sky-island, and satellite sites; `BG-001`–`BG-015` UNRESOLVED).
  - `equipment_maintenance` (`counterpart_zone: null`, `status: "derived"`) — 20 proposed non-OEM `SVC-001`–`SVC-020` intervals, 8 `PR-001`–`PR-008` procedures, and scheduled daily `BAY-MAINT-01` slots in `examples/settlement-002/fab-schedule.json`.
  - `fabrication_bay_time` (`counterpart_zone: null`, `status: "derived"`) — deterministic daily `BAY-FAB-01` schedule in `examples/settlement-002/fab-schedule.json` allocating slots for humanoid robot wear parts/brackets (`robotics-bay`), drone airframe/mount spares (`drone-ops`), hydroponic/irrigation fixtures (`farm`), and scrubber/pump brackets (`life-support`), with `fabricationRelease=false`.
- **Needs:**
  - `power_and_water_utilities` (`counterpart_zone: "life-support"`, `status: "derived"`)
  - `robot_labor` (`counterpart_zone: "robotics-bay"`, `status: "derived"`)
  - `aerial_inspection` (`counterpart_zone: "drone-ops"`, `status: "planned"`)
  - `crew_training` (`counterpart_zone: "training-center"`, `status: "planned"`)

## Open gates and boundaries

- `BG-001`–`BG-015` remain **UNRESOLVED**; any resolved gate fails both `fab-schedule` and `settlement-multisite` closed.
- `sustainability` remains **`not_assessed`** across all 7 sites.
- Integrated `deep-space-ship` remains **deferred** per `examples/settlement-002/scenario.json`.
- `constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `habitable=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`, and `fabricationRelease=false`.
- Fail-closed privacy validation (`reject_private_location_data`) runs on both scenario inputs and emitted artifacts.
- `examples/settlement-001/*` and all existing pinned outputs remain byte-identical.

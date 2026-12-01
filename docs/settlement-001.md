<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-001` Fabrication-Yard Contribution (`oce settlement`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-001` artifacts are AI-assisted, agent-run personal learning exercises. All quantities, service links, and fabrication-bay capacity declarations are synthetic and illustrative. `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), and `sustainability` remains **`not_assessed`**. No physical, habitation, agronomic, or construction readiness is claimed.

## Overview and provenance

`open-construction-equipment` maps to zone `fabrication-yard` (`Fabrication & Construction Yard`) on site `earth-subsurface` in the cross-repository `settlement-001` synthetic scenario (`settlement-scenario/1`).

- **Vendored canonical scenario:** [`examples/settlement-001/scenario.json`](../examples/settlement-001/scenario.json) (`6432` bytes, SHA-256 `7f0afd3e4553a3ba2560fba8256aba6ba68c4c8fb0c75b495e51cb2317f73e00`), vendored byte-exact from the hub scenario definition.
- **Emitted contribution:** [`examples/settlement-001/contribution.json`](../examples/settlement-001/contribution.json) (`10197` bytes, SHA-256 `12ecab632b3105eb03a3e8ae3d1952c0a1f88811522ba7bb356bd9d53c7c939d`), conforming to `settlement-contribution/1`.
- **Emitter module:** [`src/open_construction_equipment/settlement.py`](../src/open_construction_equipment/settlement.py).
- **Provenance:** AI-assisted and agent-run from existing repository fixtures; not owner-supplied requirements and not personally performed engineering review. Upstream hub contract credit belongs to the sibling `habitat-resource-sandbox` scenario and balance validator.

## Commands

Reproduce `examples/settlement-001/contribution.json` byte-for-byte from a source checkout:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment settlement \
  --scenario examples/settlement-001/scenario.json \
  --out examples/settlement-001/contribution.json
```

Write both the fabrication-bay & fleet daily-demand rollup (`result.json`, schema `open-construction-equipment/fabrication-yard-rollup/1`) and `contribution.json` into ignored `builds/settlement-001/`:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment settlement --json
```

After installation, `oce settlement` runs the same command using installed package data under `share/open-construction-equipment`.

## Fabrication-bay and fleet daily-demand rollup

`build_fabrication_yard_rollup()` links OCE's existing synthetic exports without mutating any pinned artifact or mixing one-time construction energy into daily operating demand:

1. **Recurring operating duty cycles (`examples/operations/synthetic-operating-handoff.json`):** `OCE-CTL-01` (`BF-001`) daily battery-charging input (`8.380952 kWh/day` = `7.542857 kWh/day` delivered / `0.9` charging efficiency) and daily supervised operating hours (`1.671429 h/day`), strictly separated from one-time `BUNKER-01` construction energy (`246 kWh` modeled subtotal; 14 packages and `BF-006` remain `null`/UNKNOWN).
2. **Agriculture-support task windows (`examples/operations/synthetic-agriculture-support-tasks.json`):** pins the `agriculture-support` export SHA-256 (`362ae091f82de71cf81473ea8954ed34df038efd8d9fe9fe6449bef4c33f4c71`) and draws the `human` walkdown window (`30 min = 0.5 h/day`) and `humanoid-concept` tote handoff window (`60 min = 1.0 h/day`) with `farm_energy_ledger.joined=false` and `agronomic_claim_allowed=false`.
3. **BUNKER-01 human gates (`projects/bunker01/construction/quality-gates.csv`):** enforces fail-closed that all 15 `BG-001`–`BG-015` human gates remain `UNRESOLVED` (`human_gates_resolved=0`, `acceptance_performed=false`, `constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`).
4. **Shared fabrication-bay capacity declarations (synthetic, `status: "planned"`, `fabricationRelease=false`):** declares conceptual workshop machining, welding, and part fabrication scopes covering:
   - `oce_machinery_parts` (`fabrication-yard` / `open-construction-equipment`) — linked to the 63-item concept BOM and 120 h one-time DIY reference labor in `examples/economics/synthetic-pathways.json`.
   - `humanoid_robot_parts` (`robotics-bay` / `humanoid-robotics`) — linked to `RI-015`, `RI-019`, `RI-020` and `humanoid_tote_handoff_window`.
   - `drone_airframe_and_mount_parts` (`drone-ops` / `follow-me-drone-agent`, `aerial-workload-study`) — bracket, skid, and sensor-mount spare part fabrication alongside `compare-bunker-schedule` coordination.

Daily bay hours and consumable masses remain `not_assessed` (`null`) rather than imputed.

## Resource breakdown (all 9 canonical resources)

| Resource | Direction | Value | Status | Source reference |
| --- | --- | ---: | --- | --- |
| `electricity_kwh_per_day` | `demand` | `8.380952` | `derived` | `examples/operations/synthetic-operating-handoff.json` |
| `water_l_per_day` | `demand` | `null` | `not_assessed` | `examples/operations/synthetic-operating-handoff.json` |
| `floor_area_m2` | `demand` | `192.0` | `derived` | `examples/missions/synthetic-yard.json` |
| `crew_hours_per_day` | `demand` | `2.171429` | `derived` | `examples/operations/synthetic-operating-handoff.json; examples/operations/synthetic-agriculture-support-tasks.json` |
| `robot_hours_per_day` | `demand` | `1.0` | `derived` | `examples/operations/synthetic-agriculture-support-tasks.json` |
| `drone_flight_minutes_per_day` | `demand` | `null` | `not_assessed` | `docs/bunker-planning.md` |
| `oxygen_kg_per_day` | `demand` | `null` | `not_assessed` | `projects/bunker01/construction/quality-gates.csv` |
| `consumables_kg_per_day` | `demand` | `null` | `not_assessed` | `hardware/ctl01/bom/ctl01-bom.csv; maintenance/ctl01/service-intervals.json` |
| `food_kcal_per_day` | `demand` | `null` | `not_assessed` | `examples/operations/synthetic-agriculture-support-tasks.json` |

## Cross-zone services

- **Provides:**
  - `excavation_and_earthworks` (`counterpart_zone: "life-support"`, `status: "planned"`) — BUNKER-01 synthetic earthmoving quantity/schedule modeling (`109.5 m3` excavation; `constructionBlocked=true`, `BG-001`–`BG-015` UNRESOLVED).
  - `equipment_maintenance` (`counterpart_zone: null`, `status: "derived"`) — 20 proposed non-OEM `SVC-001`–`SVC-020` intervals and 8 `PR-001`–`PR-008` procedures.
  - `fabrication_bay_time` (`counterpart_zone: null`, `status: "planned"`) — shared workshop machining, welding, and part fabrication covering humanoid robot parts (`robotics-bay`), drone airframe/mount parts (`drone-ops`), and OCE machinery/attachment parts.
- **Needs:**
  - `power_and_water_utilities` (`counterpart_zone: "life-support"`, `status: "derived"`)
  - `robot_labor` (`counterpart_zone: "robotics-bay"`, `status: "derived"`)
  - `aerial_inspection` (`counterpart_zone: "drone-ops"`, `status: "planned"`)
  - `crew_training` (`counterpart_zone: "training-center"`, `status: "planned"`)

## Open gates and boundaries

- `BG-001`–`BG-015` remain **UNRESOLVED**; any resolved gate fails the emitter closed.
- `sustainability` remains **`not_assessed`**.
- `constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `habitable=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`, and `fabricationRelease=false`.
- Fail-closed privacy validation (`reject_private_location_data`) runs on both scenario inputs and emitted artifacts.
- Existing pinned artifacts (including `builds/agriculture-support/result.json`, `operating-handoff`, and `bunker` outputs) remain byte-identical.

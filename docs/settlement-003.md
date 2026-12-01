<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-003` Operations Contribution & CTL-01 Implement Matrix (`oce implement-matrix`, `oce emit-settlement-003`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-003` artifacts are AI-assisted, agent-run personal hobby and learning exercises. All hardware platforms, CTL-01 attachments, weekly duty hours, power draws, and fabrication-bay capacities are synthetic, illustrative, and strictly **`R0` concept only**. `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), lifecycle gates **`G0`–`G7`** remain **`not_met`**, `sustainability` remains **`not_assessed`**, and integrated `deep-space-ship` remains **`exploratory_deferred`**. No physical, habitation, agronomic, fabrication, or construction readiness is claimed.

## Overview and provenance

`open-construction-equipment` maps to zone `fabrication-yard` (`Fabrication & Construction Yard`) in the cross-repository `settlement-003` operations and longevity scenario (`settlement-operations-scenario/1`, 9 sites across 15 repositories).

- **Vendored canonical scenario:** [`examples/settlement-003/scenario.json`](../examples/settlement-003/scenario.json) (`11221` bytes, SHA-256 `c5ec0463af9f6ed752ff8cb39713ca837bd8c80b98f7d0114fa46f3c4c8219c6`), vendored byte-exact from `habitat-resource-sandbox`.
- **Vendored contract & validator:** [`src/open_construction_equipment/settlement_operations.py`](../src/open_construction_equipment/settlement_operations.py) (SHA-256 `fb45a5010c0db2917913efa9fc7dfab8d63b81b9a0612ff7718751b9122ec402`), vendored byte-exact from `habitat-resource-sandbox`.
- **Emitted CTL-01 implement matrix:** [`examples/settlement-003/implement-matrix.json`](../examples/settlement-003/implement-matrix.json) (`23784` bytes, SHA-256 `86448e2cfa7bc9416226ab2d250af4ea3178d2a084b51a44dfb7ec0409190cc0`), conforming to `open-construction-equipment/implement-matrix/1`.
- **Emitted operations contribution:** [`examples/settlement-003/operations-contribution.json`](../examples/settlement-003/operations-contribution.json) (`8954` bytes, SHA-256 `b3a30ab65a4e02d1e13f657e3318bba80b70414e99f7babb560fb0f9188a59b1`), conforming to `operations-contribution/1`.
- **Emitter module:** [`src/open_construction_equipment/settlement_003.py`](../src/open_construction_equipment/settlement_003.py).
- **Provenance & upstream credit:** AI-assisted and agent-run from existing repository fixtures (`projects/bunker01/construction/work-breakdown.csv`, `projects/bunker01/construction/quality-gates.csv`, `hardware/ctl01/bom/ctl01-bom.csv`, `maintenance/ctl01/service-intervals.json`, `examples/operations/synthetic-operating-handoff.json`, `examples/operations/synthetic-agriculture-support-tasks.json`, and `examples/settlement-002/fab-schedule.json`); not owner-supplied requirements and not personally performed engineering review. Upstream hub contract and validator credit belongs to `habitat-resource-sandbox` (`settlement_operations.py`), with cross-zone coordination spanning `rural-florida-agriculture`, `humanoid-robotics`, `follow-me-drone-agent`, `aerial-workload-study`, and `uniStemCourseSimulators`.

## Commands

Reproduce both committed JSON artifacts byte-for-byte from a source checkout and validate with the contract validator:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment implement-matrix \
  --scenario examples/settlement-003/scenario.json \
  --out examples/settlement-003/implement-matrix.json

PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-003 \
  --scenario examples/settlement-003/scenario.json \
  --out examples/settlement-003/operations-contribution.json

PYTHONPATH=src python3 -B -m open_construction_equipment.settlement_operations \
  validate-contribution examples/settlement-003/operations-contribution.json \
  --scenario examples/settlement-003/scenario.json \
  --repo-root .
```

After installation, `oce implement-matrix` and `oce emit-settlement-003` run the same deterministic emitters against installed package data under `share/open-construction-equipment`.

## CTL-01 concept implement matrix (`implement-matrix.json`)

The matrix maps seven conceptual `OCE-CTL-01` (`BF-001`) attachments (`readiness: "R0"`) to both rural-Florida surface farm tasks (`earth-surface-rural-florida`) and real `BUNKER-01` work-breakdown packages from [`projects/bunker01/construction/work-breakdown.csv`](../projects/bunker01/construction/work-breakdown.csv) (`earth-subsurface`). All decimal strings are formatted via `fmt_decimal`.

> **Auxiliary-hydraulics and BOM boundary:** Only the general-purpose concept `bucket` (`BOM-ATT-002`) is listed in [`hardware/ctl01/bom/ctl01-bom.csv`](../hardware/ctl01/bom/ctl01-bom.csv) (`concept_unreleased`). The remaining six attachments (`auger`, `box_blade`, `grapple`, `mulcher_brush_cutter`, `pallet_forks`, `trencher`) are conceptual `SYS-ATT` placeholders (`IF-MEC-003` / `IF-MEC-004` TBD). Powered hydraulic attachments (`auger`, `grapple`, `mulcher_brush_cutter`, `trencher`) additionally require an unreleased auxiliary hydraulic circuit (`DI-HYD-002` TBD) and thermal envelope verification (`DI-THM-001` TBD).

### Rural-Florida farm task mappings (`earth-surface-rural-florida`)

| Mapping ID | Attachment | Farm task | Skills | Duty (h/wk) | Power (kW) | Energy (kWh/wk) | Readiness |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `FARM-MAP-001` | `mulcher_brush_cutter` | `palmetto_scrub_clearing` | `earthmoving_bulk`, `grading` | `4` | `11.5` | `46` | `R0` |
| `FARM-MAP-002` | `auger` | `fence_post_holes` | `trenching` | `2.5` | `7.5` | `18.75` | `R0` |
| `FARM-MAP-003` | `trencher` | `irrigation_trenching` | `trenching` | `3.5` | `10` | `35` | `R0` |
| `FARM-MAP-004` | `bucket` | `raised_bed_shaping` | `earthmoving_bulk`, `grading`, `material_transport` | `3` | `6.5` | `19.5` | `R0` |
| `FARM-MAP-005` | `pallet_forks` | `raised_bed_shaping` | `lifting_heavy`, `material_transport` | `2.5` | `4.8` | `12` | `R0` |
| `FARM-MAP-006` | `box_blade` | `retention_pond_ditch_maintenance` | `grading` | `3` | `7.5` | `22.5` | `R0` |
| `FARM-MAP-007` | `bucket` | `retention_pond_ditch_maintenance` | `earthmoving_bulk`, `material_transport` | `2` | `7` | `14` | `R0` |
| `FARM-MAP-008` | `grapple` | `hurricane_debris_cleanup` | `lifting_heavy`, `material_transport` | `3.5` | `6.2` | `21.7` | `R0` |
| **Total** | **7 attachments** | **6 farm tasks** | **5 skills** | **`24`** | — | **`189.45`** | **`R0`** |

### BUNKER-01 work-breakdown mappings (`earth-subsurface`)

Every `wbs_id`, `wbs_name`, one-time `wbs_duration_hours`, and `required_gate_ids` list is loaded and verified directly from [`projects/bunker01/construction/work-breakdown.csv`](../projects/bunker01/construction/work-breakdown.csv). Per [`projects/bunker01/construction/fleet-register.csv`](../projects/bunker01/construction/fleet-register.csv), `BF-001` (`OCE-CTL-01`) cannot excavate, haul, or compact a full bunker alone (`BF-002`, `BF-003`, and `BF-004` remain missing); these rows express only synthetic `R0` support envelopes while keeping one-time construction energy (`246 kWh` modeled subtotal) strictly excluded from recurring operations.

| Mapping ID | Attachment | WBS ID | Category | WBS one-time duration (h) | Weekly support duty (h/wk) | Power (kW) | Energy (kWh/wk) | Required gates |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `BUNKER-MAP-001` | `bucket` | `BW-008` | `excavation` | `40` | `4` | `8` | `32` | `BG-002`, `BG-003`, `BG-005`, `BG-006`, `BG-007` |
| `BUNKER-MAP-002` | `bucket` | `BW-009` | `excavation` | `24` | `3` | `7` | `21` | `BG-006`, `BG-007` |
| `BUNKER-MAP-003` | `trencher` | `BW-010` | `excavation` | `24` | `3` | `9.5` | `28.5` | `BG-005`, `BG-006`, `BG-007` |
| `BUNKER-MAP-004` | `box_blade` | `BW-010` | `grading` | `24` | `2.5` | `7.5` | `18.75` | `BG-005`, `BG-006`, `BG-007` |
| `BUNKER-MAP-005` | `bucket` | `BW-016` | `backfill` | `32` | `3.5` | `7` | `24.5` | `BG-010`, `BG-011` |
| `BUNKER-MAP-006` | `box_blade` | `BW-016` | `grading` | `32` | `2.5` | `7.2` | `18` | `BG-010`, `BG-011` |
| `BUNKER-MAP-007` | `pallet_forks` | `BW-007` | `site_staging` | `24` | `2` | `4.5` | `9` | `BG-002`, `BG-003`, `BG-005`, `BG-006`, `BG-007` |
| `BUNKER-MAP-008` | `auger` | `BW-007` | `site_staging` | `24` | `1.5` | `7.5` | `11.25` | `BG-002`, `BG-003`, `BG-005`, `BG-006`, `BG-007` |
| `BUNKER-MAP-009` | `grapple` | `BW-007` | `site_staging` | `24` | `1` | `6.2` | `6.2` | `BG-002`, `BG-003`, `BG-005`, `BG-006`, `BG-007` |
| `BUNKER-MAP-010` | `mulcher_brush_cutter` | `BW-007` | `site_staging` | `24` | `1` | `11.5` | `11.5` | `BG-002`, `BG-003`, `BG-005`, `BG-006`, `BG-007` |
| **Total** | **7 attachments** | **5 WBS IDs** | — | — | **`24`** | — | **`180.7`** | **`BG-001`–`BG-015` UNRESOLVED** |

## Earth/Florida operational sites vs Moon/Mars `R0` exploratory boundary

- **Active `construction_equipment` capability sites (`operations-contribution.json`):** Strictly **`earth-subsurface`** and **`earth-surface-rural-florida`** (`open-construction-equipment:ctl01-construction-equipment`, `24 h/week`, `S2_human_in_loop`, `R0`, skills `earthmoving_bulk`, `grading`, `lifting_heavy`, `material_transport`, `trenching`). Both sites are 1.0 g terrestrial environments where a battery-electric compact track loader concept and universal-style quick-attach implements are physically meaningful concepts to study.
- **Moon and Mars earthmoving (`R0` exploratory only — NOT active capability sites):** `moon-subsurface` (`0.165 g`, vacuum external, abrasive electrostatic regolith, no convective hydraulic/motor cooling) and `mars-subsurface` (`0.38 g`, thin `CO2`, perchlorate dust, severe thermal swings) require fundamentally different vacuum/cryogenic actuators, dust-sealed drivetrains, and traction-reaction mass than a terrestrial electro-hydraulic CTL-01. Accordingly, Moon and Mars earthmoving is documented **only here as `R0` exploratory context** and is **intentionally omitted** from active `construction_equipment` `site_ids` in `examples/settlement-003/operations-contribution.json`.
- **Inapplicable / deferred sites:** `earth-underwater`, `orbital-station`, `sky-island`, and `satellite-platform` have no earthmoving equipment capability; `deep-space-ship` remains `exploratory_deferred`.

## Fabrication-bay derived weekly capacities (`examples/settlement-002/fab-schedule.json`)

All `fabrication_bay` capabilities in `examples/settlement-003/operations-contribution.json` carry `skills: ["additive_fabrication", "machine_maintenance", "machining_welding"]`, `max_safety_class: "S2_human_in_loop"`, `readiness: "R0"`, and `status: "derived"` from [`examples/settlement-002/fab-schedule.json`](../examples/settlement-002/fab-schedule.json) (`total_workshop_hours_per_day × 7`, combining `BAY-FAB-01` + `BAY-MAINT-01`):

| Capability ID | Active site IDs | Daily workshop hours (`BAY-FAB-01` + `BAY-MAINT-01`) | Derived weekly capacity (`h/wk`) | Basis |
| --- | --- | ---: | ---: | --- |
| `open-construction-equipment:fabrication-bay-earth-terrestrial` | `earth-subsurface`, `earth-surface-rural-florida` | `2.5 + 2.5 = 5.0` | `35` | `earth-subsurface` 1.0 g enclosed workshop baseline extended to `earth-surface-rural-florida` |
| `open-construction-equipment:fabrication-bay-moon-subsurface` | `moon-subsurface` | `2.5 + 3.5 = 6.0` | `42` | `moon-subsurface` pressurized bay including `WO-DUST-001` |
| `open-construction-equipment:fabrication-bay-mars-subsurface` | `mars-subsurface` | `2.5 + 3.25 = 5.75` | `40.25` | `mars-subsurface` pressurized bay including `WO-DUST-001` |
| `open-construction-equipment:fabrication-bay-compact-indoor` | `earth-underwater`, `orbital-station`, `sky-island` | `2.5 + 1.75 = 4.25` | `29.75` | Compact indoor bay (excludes `WO-OCE-001`) |

Uncrewed `satellite-platform` (`active=false`, `0` slots) and `exploratory_deferred` `deep-space-ship` have no active `fabrication_bay` capability.

## Maintenance tasks and longevity boundary

`examples/settlement-003/operations-contribution.json` declares three `S2_human_in_loop` `machine_maintenance` tasks (`11.25 h/week` total per Earth site, `longevity_hallmarks: []`) across `earth-subsurface` and `earth-surface-rural-florida`:

- `open-construction-equipment:ctl01-fleet-preventive-maintenance` (`5.25 h/wk`, `status: "derived"` from `WO-OCE-001` = `0.75 h/d × 7` in `examples/settlement-002/fab-schedule.json`).
- `open-construction-equipment:ctl01-implement-coupler-inspection` (`2.5 h/wk`, `status: "declared_assumption"`, `source_ref: "maintenance/ctl01/service-intervals.json"` covering `SVC-004` / `SVC-010` / `PR-006`).
- `open-construction-equipment:fabrication-bay-tooling-maintenance` (`3.5 h/wk`, `status: "declared_assumption"`, `source_ref: "examples/settlement-002/fab-schedule.json"`).

`longevity_links` is explicitly `[]` with a non-empty `longevity_note` explaining that `open-construction-equipment` models conceptual machinery and workshop maintenance rather than biological aging hallmarks directly.

## Standing gates and boundaries

- `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `acceptance_performed=false`); any resolved gate fails both emitters closed.
- Lifecycle gates **`G0`–`G7`** from [`docs/validation-and-release.md`](validation-and-release.md) remain **`not_met`** (`fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`).
- All hardware platforms, implements, and workshop bays remain **`R0` concept only**.
- `sustainability` remains **`not_assessed`** across all 9 `settlement-003` sites.
- Integrated `deep-space-ship` remains **`exploratory_deferred`**.
- `CERN-OHL-S-2.0` `.scad` files remain excluded from the `Apache-2.0` wheel; `examples/settlement-003/*.json` data files are packaged in `pyproject.toml` so `oce validate` passes in both `source-repository` and `package-resources` scopes.
- `examples/settlement-001/*`, `examples/settlement-002/*`, and `examples/fabrication-readiness/*` remain untouched and byte-identical.

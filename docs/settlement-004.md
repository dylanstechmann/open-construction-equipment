<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-004` CAP-INC Workshop Fabrication Plan & Operations Contribution (`oce cap-inc-fab-plan`, `oce emit-settlement-004`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-004` artifacts are AI-assisted, agent-run personal hobby and learning exercises. All OCE hardware platforms, CTL-01 attachments, weekly duty hours, fabrication-bay capacities, compact `deep-space-ship` zero-g workshop allowances, and `CAP-INC-01..06` build queues are synthetic, illustrative, and strictly **`R0` concept only**. Upstream `open-perfusion-rig` `syringe_carriage` and `follow-me-drone-agent` printable parts remain unprinted **`R2` slicer estimates** (`measured=false`, `r3_printed=false`, `r4_tested=false`, `r5_released=false`, `sterile_fluid_path=false`, none is a flight part). `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), lifecycle gates **`G0`–`G7`** remain **`not_met`**, `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**. No flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or construction readiness is claimed.

## Overview and provenance

`open-construction-equipment` maps to zone `fabrication-yard` (`Fabrication & Construction Yard`) in the cross-repository `settlement-004` operations and longevity scenario (`settlement-operations-scenario/2`, 9 sites across 20 repositories, upgrading `deep-space-ship` to `comparative_transit_ledger` via 5/5 synthetic physical ledgers in `habitat-resource-sandbox`).

- **Vendored canonical scenario:** [`examples/settlement-004/scenario.json`](../examples/settlement-004/scenario.json) (`12094` bytes, SHA-256 `a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b`), vendored byte-exact from `habitat-resource-sandbox`.
- **Vendored contract & validator:** [`src/open_construction_equipment/settlement_004_contract.py`](../src/open_construction_equipment/settlement_004_contract.py) (`47100` bytes, SHA-256 `79caca0e4e5c874382bf08ba822a8ce6b73cd934e2cd99ef1244705afa416a47`), vendored byte-exact from `habitat-resource-sandbox`.
- **Emitted CAP-INC & cross-repo workshop fabrication plan:** [`examples/settlement-004/cap-inc-fab-plan.json`](../examples/settlement-004/cap-inc-fab-plan.json) (`86145` bytes, SHA-256 `6704c05aefff4eec239be8771012f593d3ed0c5de483bbde6d7ca71a32af0a40`), conforming to `open-construction-equipment/cap-inc-fab-plan/1`.
- **Emitted operations contribution:** [`examples/settlement-004/operations-contribution.json`](../examples/settlement-004/operations-contribution.json) (`11571` bytes, SHA-256 `44e4be47af7af404096d5ab482e88a8923afd36e6df74f9d6af064a2d1d18388`), conforming to `operations-contribution/2`.
- **Emitter module:** [`src/open_construction_equipment/settlement_004.py`](../src/open_construction_equipment/settlement_004.py).
- **Provenance & upstream credit:** AI-assisted and agent-run from local OCE fixtures ([`examples/settlement-002/fab-schedule.json`](../examples/settlement-002/fab-schedule.json), [`examples/settlement-003/implement-matrix.json`](../examples/settlement-003/implement-matrix.json), [`projects/bunker01/construction/work-breakdown.csv`](../projects/bunker01/construction/work-breakdown.csv), [`projects/bunker01/construction/quality-gates.csv`](../projects/bunker01/construction/quality-gates.csv), [`maintenance/ctl01/service-intervals.json`](../maintenance/ctl01/service-intervals.json)) and pinned read-only cross-repository references (`habitat-resource-sandbox` `settlement_004_contract.py` & `examples/settlement-004/scenario.json`, `humanoid-robotics` `examples/settlement-003/capability-roadmap.json`, `open-perfusion-rig` `fabrication/readiness.json`, and `follow-me-drone-agent` `cad/parts.json` + `fabrication/readiness.json`). Not owner-supplied requirements and not personally performed engineering review.

## Commands

Reproduce both committed JSON artifacts byte-for-byte from a source checkout and validate against the vendored `settlement-004` contract validator:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment cap-inc-fab-plan \
  --scenario examples/settlement-004/scenario.json \
  --out examples/settlement-004/cap-inc-fab-plan.json

PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-004 \
  --scenario examples/settlement-004/scenario.json \
  --out examples/settlement-004/operations-contribution.json

PYTHONPATH=src python3 -B -m open_construction_equipment.settlement_004_contract \
  validate-contribution examples/settlement-004/operations-contribution.json \
  --scenario examples/settlement-004/scenario.json \
  --repo-root .
```

After wheel installation, `oce cap-inc-fab-plan` and `oce emit-settlement-004` run the same deterministic offline emitters against installed package data under `share/open-construction-equipment`.

## Compact `deep-space-ship` onboard zero-g workshop boundary

In `settlement-004`, `deep-space-ship` enters `comparative_transit_ledger` operations bookkeeping (`physical_flight_ready=false`, `habitability_assessed=false`). OCE adds a single compact, strictly bounded onboard zero-g workshop allowance:

- **Capability (`open-construction-equipment:fabrication-bay-deep-space-ship`):** `14 h/week` (`2 h/day × 7`), `performer_class: "fabrication_bay"`, `max_safety_class: "S2_human_in_loop"`, `readiness: "R0"`, `status: "declared_assumption"`, `source_ref: "examples/settlement-004/cap-inc-fab-plan.json"`.
- **Allowed skills:** `["additive_fabrication", "machine_maintenance"]` (`10.5 h/wk` enclosed zero-g additive printing slot + `3.5 h/wk` small benchtop hand-tool/fixture servicing rack).
- **Explicitly excluded skills:** `machining_welding` (heavy welding, open chip-generating metal cutting) and all earthmoving/construction skills (`earthmoving_bulk`, `grading`, `lifting_heavy`, `material_transport`, `trenching`).
- **Recurring onboard maintenance task (`open-construction-equipment:deep-space-workshop-printer-maintenance`):** `2 h/week`, `machine_maintenance`, `S2_human_in_loop`, `site_ids: ["deep-space-ship"]`, leaving `12 h/week` total remaining workshop headroom (`10.5 h/week` additive printing headroom).
- **CAP-INC boundary:** Because `CAP-INC-01..06` include `machining_welding` components prohibited in closed-cabin 0 g, `deep-space-ship` carries `0 h` local `CAP-INC` fabrication demand; any future onboard robotics end-effector kits require pre-launch docking cargo manifests or enclosed additive-only redesign.

## Coupled cross-repository fabrication demands (`cap-inc-fab-plan.json`)

1. **`humanoid-robotics` `CAP-INC-01..06` one-time build (`373 h` study sum, all `R0`):**
   - **6 enclosed sites** (`earth-subsurface`, `earth-underwater`, `mars-subsurface`, `moon-subsurface`, `orbital-station`, `sky-island`): **`57 h/site`** (`28 h` `additive_fabrication` + `29 h` `machining_welding`, spanning `WO-ROB-001` `28 h`, `WO-LS-001` `15 h`, `WO-FRM-001` `11 h`, `WO-DRN-001` `3 h`; `CAP-INC-04` is `0 h` `software_only`).
   - **Rural Florida field site** (`earth-surface-rural-florida`): **`31 h`** (`CAP-INC-01`, `CAP-INC-03`, `CAP-INC-05`: `17 h` `additive_fabrication` + `14 h` `machining_welding`).
   - **Study sum conservation:** `6 × 57 + 31 = 373 h` (`185 h` additive + `188 h` machining; `185 h` `humanoid_wear_parts_and_brackets`, `90 h` `scrubber_and_pump_brackets`, `77 h` `hydroponic_and_irrigation_fixtures`, `21 h` `drone_airframe_and_mount_spares`, `0 h` `none_software_boundary`).
2. **`open-perfusion-rig` `syringe_carriage` recurring print slot (`0.82 h/wk × 6` enclosed sites = `4.92 h/wk` study sum):**
   - `hardware/syringe_carriage.scad` (`2952 s` = `49.2 min` = `0.82 h/unit`, `10.14 g` PLA on assumed `generic-fdm-220-0.4mm` profile).
   - Strictly `R2` slicer estimate (`measured: false`, `sterile_fluid_path: false`, `r3_printed: false`, `r4_tested: false`, `r5_released: false`); printed fixture pushes a disposable syringe plunger externally only.
3. **`follow-me-drone-agent` printable bench/mount spares (`WO-DRN-001` = `3.5 h/wk` on atmospheric sites):**
   - 4 unprinted `R2` parts from `cad/parts.json` and `fabrication/readiness.json` (`flex_test_bars` `40.0 min`, `fit_gauge` `38.2 min`, `thrust_stand` `176.1 min`, `tag_enclosure` `79.9 min`; total `20051 s` = `5.569722 h/kit`, `61.64 g`, `measured: false`, **none is a flight part**).
   - Scheduled into `WO-DRN-001` (`drone_airframe_and_mount_spares`, `3.5 h/wk`) on the 3 atmospheric sites (`earth-subsurface`, `earth-surface-rural-florida`, `sky-island`; `16.709167 h` study sum), alongside `CAP01-PART-03` (`3 h/site`). Non-atmospheric enclosed sites carry `0 h` drone kit demand and use `WO-DRN-001` solely for `CAP01-PART-03` interior sensor-dock shrouds (`0.857143 wk`).

## Multi-week workshop queue timelines by site

> Comparative alternative sites are evaluated individually per site and are not summed as concurrent multi-planet deployments.

| Site ID | Tier | Fab bay cap (`h/wk`) | `BAY-FAB-01` cap (`h/wk`) | Recurring fab+maint (`h/wk`) | Full headroom (`h/wk`) | `BAY-FAB-01` headroom (`h/wk`) | `CAP-INC` one-time (`h`) | Drone kit (`h`) | `CAP-INC` wks @ full headroom | Combined wks @ `BAY-FAB-01` | Multi-slot parallel makespan (`wk`) | `CAP-INC` wks in `WO-ROB-001` only |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `deep-space-ship` | `comparative_transit_ledger` | `14` | `10.5` | `2` | `12` | `10.5` | `0` | `0` | `None` | `None` | `None` | `None` |
| `earth-subsurface` | `priority_integrated` | `35` | `17.5` | `5.74895` | `29.25105` | `14.25105` | `57` | `5.569722` | `1.948648` | `4.390534` | `9.925382` | `20.205243` |
| `earth-surface-rural-florida` | `terrestrial_field_site` | `35` | `17.5` | `11.25` | `23.75` | `17.5` | `31` | `5.569722` | `1.305263` | `2.089698` | `3.238095` | `5.904762` |
| `earth-underwater` | `comparative_exploration` | `29.75` | `17.5` | `3.0712` | `26.6788` | `14.4288` | `57` | `0` | `2.136528` | `3.950432` | `9.337068` | `19.007603` |
| `mars-subsurface` | `priority_integrated` | `40.25` | `17.5` | `6.619548` | `33.630452` | `13.880452` | `57` | `0` | `1.694892` | `4.106495` | `11.426463` | `23.261015` |
| `moon-subsurface` | `priority_integrated` | `42` | `17.5` | `6.806927` | `35.193073` | `13.693073` | `57` | `0` | `1.619637` | `4.162689` | `12.372557` | `25.186991` |
| `orbital-station` | `comparative_exploration` | `29.75` | `17.5` | `4.634275` | `25.115725` | `15.865725` | `57` | `0` | `2.269495` | `3.59265` | `6.312384` | `12.850211` |
| `satellite-platform` | `comparative_exploration` | `0` | `0` | `0` | `0` | `0` | `0` | `0` | `None` | `None` | `None` | `None` |
| `sky-island` | `comparative_exploration` | `29.75` | `17.5` | `5.9326` | `23.8174` | `14.5674` | `57` | `5.569722` | `2.393208` | `4.295188` | `8.924587` | `18.16791` |

Routing each `CAP-INC` part to its declared OCE work-order slot (`WO-ROB-001`, `WO-LS-001`, `WO-FRM-001`, `WO-DRN-001`) cuts the dedicated-slot bottleneck roughly in half compared to serializing all `57 h` into `WO-ROB-001` alone (e.g., `moon-subsurface` drops from `25.186991 wk` to `12.372557 wk`, and `earth-subsurface` drops from `20.205243 wk` to `9.925382 wk`), while `BAY-FAB-01` pooled headroom completes the combined queue in `2.09–4.39` weeks (`3–5` integer weeks).

## Operations contribution summary (`operations-contribution/2`)

[`examples/settlement-004/operations-contribution.json`](../examples/settlement-004/operations-contribution.json) preserves every `settlement-003` capability and task and adds the bounded `deep-space-ship` workshop entries:

- **6 `R0` capabilities (`S2_human_in_loop`):**
  - `open-construction-equipment:ctl01-construction-equipment` (`24 h/wk`, `earth-subsurface` + `earth-surface-rural-florida`, `construction_equipment`; Moon/Mars earthmoving remains `R0` exploratory only in [`docs/settlement-003.md`](settlement-003.md)).
  - `open-construction-equipment:fabrication-bay-earth-terrestrial` (`35 h/wk`), `fabrication-bay-moon-subsurface` (`42 h/wk`), `fabrication-bay-mars-subsurface` (`40.25 h/wk`), `fabrication-bay-compact-indoor` (`29.75 h/wk`) — all `derived` from `examples/settlement-002/fab-schedule.json`.
  - `open-construction-equipment:fabrication-bay-deep-space-ship` (`14 h/wk`, `deep-space-ship`, skills `["additive_fabrication", "machine_maintenance"]`, `declared_assumption`, `source_ref: "examples/settlement-004/cap-inc-fab-plan.json"`).
- **4 `S2_human_in_loop` `machine_maintenance` tasks (`longevity_hallmarks: []`):**
  - `ctl01-fleet-preventive-maintenance` (`5.25 h/wk`, Earth + Florida), `ctl01-implement-coupler-inspection` (`2.5 h/wk`, Earth + Florida), `fabrication-bay-tooling-maintenance` (`3.5 h/wk`, Earth + Florida), and `deep-space-workshop-printer-maintenance` (`2 h/wk`, `deep-space-ship`).
- **`longevity_links: []`** with an honest `longevity_note` citing the biological/longevity repositories (`bio-lab`, `gene-editing-evidence`, `medical-research`, `neonatal-support-research`, `training-center`).

## Standing gates, packaging, and untouched baselines

- `BG-001`–`BG-015` remain **UNRESOLVED**; any resolved gate fails both emitters closed.
- Lifecycle gates **`G0`–`G7`** remain **`not_met`** (`fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`).
- `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**.
- `CERN-OHL-S-2.0` `.scad` files remain excluded from the `Apache-2.0` wheel; `examples/settlement-004/*.json` data files are packaged in `pyproject.toml` so `oce validate` passes in both `source-repository` and `package-resources` scopes.
- `examples/settlement-001/*`, `examples/settlement-002/*`, `examples/settlement-003/*`, `examples/fabrication-readiness/*`, and `src/open_construction_equipment/settlement_operations.py` remain completely untouched and byte-identical.

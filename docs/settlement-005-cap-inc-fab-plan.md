<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-005` Phase 4.1 Unified CAP-INC & Cross-Repo Workshop Fabrication Plan (`oce cap-inc-fab-plan-v2`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-005` Phase 4.1 unified fabrication queue plan (`cap-inc-fab-plan-v2.json`) are AI-assisted, agent-run personal hobby and learning exercises. All OCE hardware platforms, CTL-01 attachments, weekly duty hours, fabrication-bay capacities, compact `deep-space-ship` zero-g workshop allowances, and active `CAP-INC-01`/`02`/`03`/`05` build queues are synthetic, illustrative, and strictly **`R0` concept only**. Upstream `follow-me-drone-agent` printable CAD parts remain unprinted **`R2` slicer estimates** (`measured=false`, `r3_printed=false`, `r4_tested=false`, `r5_released=false`, none is a flight part) and its 3 BOM printed spares remain unmodeled `R0` placeholders. `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), lifecycle gates **`G0`–`G7`** remain **`not_met`**, `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, `habitability_assessed` remains **`false`**, and consumable/part masses remain `null` (`not_assessed`). No flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or construction readiness is claimed.

## Overview and provenance

Phase 4.1 updates `open-construction-equipment`'s multi-site workshop fabrication queue plan from `settlement-004` (`cap-inc-fab-plan/1`) to `settlement-005` (`open-construction-equipment/cap-inc-fab-plan/2`), eliminating stale hardcoded `settlement-003` recurring maintenance tables by driving recurring `fabrication_bay` loads directly from the frozen Phase-3 Hub allocation output (`task-assignments.csv`), unifying `WO-DRN-001` (`3.5 h/wk`) with `follow-me-drone-agent`'s `spares-fab-coupling-v2.json`, removing retired `open-perfusion-rig` (`0.82 h/wk` `syringe_carriage`), and trimming the one-time `CAP-INC` build queue to the 4 active `settlement-005` increments (`CAP-INC-01`, `CAP-INC-02`, `CAP-INC-03`, `CAP-INC-05`).

- **Vendored canonical scenario:** [`examples/settlement-005/scenario.json`](../examples/settlement-005/scenario.json) (`15581` bytes, SHA-256 `0be359efe13d7fd471f9e825d8a384507638dda0080895e984ff94ad61611217`).
- **Vendored Phase-3 Hub task assignments:** [`examples/settlement-005/allocation/task-assignments.csv`](../examples/settlement-005/allocation/task-assignments.csv) (`72746` bytes, SHA-256 `53bc0da4604d6d0ed819a8c43081c2b4ace4355119e4f27325ba81db85c9475f`), vendored byte-exact from `habitat-resource-sandbox` commit `77cce813e8e77cc1556fadc1c169bbdbab8464cf` (matching `allocation.json`, `1468270` bytes, SHA-256 `9fb0aadcd290c60f155ef4da096dcb9b797b63fb6bf743c3ead6e6d26f18d178`).
- **Pinned Phase-2.5c drone spares reference:** `follow-me-drone-agent` commit `5bf9cc7c28`, `examples/settlement-005/spares-fab-coupling-v2.json` (`39723` bytes, SHA-256 `86b1d10caa1b3d91f9a72b886e94db34b03c4b8bec3fc3ad296bf32bd3f6a18e`).
- **Emitted unified workshop plan v2:** [`examples/settlement-005/cap-inc-fab-plan-v2.json`](../examples/settlement-005/cap-inc-fab-plan-v2.json) (`122939` bytes, SHA-256 `b2561472eb2fd47e2829f6bef8c8aa00ecee66b0cc97339808e85969bbc0f1d7`), conforming to `open-construction-equipment/cap-inc-fab-plan/2` (`schema_version: 2.0.0`).
- **Emitter module:** [`src/open_construction_equipment/cap_inc_fab_plan_v2.py`](../src/open_construction_equipment/cap_inc_fab_plan_v2.py).
- **Regression test suite:** [`tests/test_cap_inc_fab_plan_v2.py`](../tests/test_cap_inc_fab_plan_v2.py).
- **Frozen Phase-2 contribution preserved byte-exact:** [`examples/settlement-005/operations-contribution.json`](../examples/settlement-005/operations-contribution.json) (`11997` bytes, SHA-256 `c82f918acd44a53269b1984d81b39c0f51bf2ed0caa3143355cedfc03fb8b689`) is untouched.
- **Provenance & upstream credit:** AI-assisted and agent-run from local OCE fixtures ([`examples/settlement-002/fab-schedule.json`](../examples/settlement-002/fab-schedule.json), [`examples/settlement-003/implement-matrix.json`](../examples/settlement-003/implement-matrix.json), [`examples/settlement-004/cap-inc-fab-plan.json`](../examples/settlement-004/cap-inc-fab-plan.json), `projects/bunker01/construction/*.csv`), vendored `habitat-resource-sandbox` Phase-3 `task-assignments.csv`, and pinned read-only `follow-me-drone-agent` / `humanoid-robotics` upstream parameters. Not owner-supplied requirements and not personally performed engineering review.

## Commands

Reproduce the committed `cap-inc-fab-plan/2` JSON artifact byte-for-byte from a source checkout:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment cap-inc-fab-plan-v2 \
  --scenario examples/settlement-005/scenario.json \
  --task-assignments examples/settlement-005/allocation/task-assignments.csv \
  --out examples/settlement-005/cap-inc-fab-plan-v2.json
```

After wheel installation, `oce cap-inc-fab-plan-v2` and `oce validate` run offline with zero sibling-repository dependency against installed package data under `share/open-construction-equipment`.

## Key Phase 4.1 updates over `settlement-004` (`cap-inc-fab-plan/1`)

1. **Recurring `fabrication_bay` baselines driven directly from Phase-3 `task-assignments.csv` (`48.152354 h/wk` comparative sum):**
   - Eliminates hardcoded `settlement-003` maintenance tables completely. Every site's `total_recurring_fab_bay_hours` and `remaining_full_site_fab_bay_headroom` are parsed from `examples/settlement-005/allocation/task-assignments.csv` and match `habitat-resource-sandbox/examples/settlement-005/allocation/allocation.json` verbatim across all 9 sites.
   - On `deep-space-ship`, Phase 3 allocates `1.2 h/wk` (`humanoid-robotics:wear-part-spares-fabrication-deep-space-ship`) to `fabrication-bay-deep-space-ship` (while OCE's `2 h/wk` `deep-space-workshop-printer-maintenance` task is dispatched to `humanoid-deep-space-ship`), yielding `12.8 h/wk` total workshop headroom and `9.3 h/wk` additive printing headroom.
2. **Unified `WO-DRN-001` (`3.5 h/wk`) coupling with `follow-me-drone-agent` (`spares-fab-coupling-v2.json`):**
   - **Recurring steady-state weekly replenishment (mutually exclusive from pre-ops commissioning):** `3.019618 h/wk` conservative Phase-3 envelope (`0.613368 h/wk` across 4 unprinted `R2` CAD parts + `2.40625 h/wk` across 3 unmodeled `R0` BOM parts; `2.769618 h/wk` print + `0.25 h/wk` setup), leaving **`0.480382 h/wk`** remaining `WO-DRN-001` headroom (`86.2748%` utilization) across the 3 atmospheric sites (`9.058854 h/wk` 3-site comparative study sum).
   - **Duty-scaled atmospheric breakdown (reported alongside conservative envelope):**
     - `earth-subsurface` (`14 h/wk` flight, scale `1`): **`3.019618 h/wk`** → **`0.480382 h/wk`** `WO-DRN-001` headroom
     - `earth-surface-rural-florida` (`12 h/wk` flight, scale `0.857143`): **`2.588244 h/wk`** → **`0.911756 h/wk`** `WO-DRN-001` headroom
     - `sky-island` (`7 h/wk` flight, scale `0.5`): **`1.509809 h/wk`** → **`1.990191 h/wk`** `WO-DRN-001` headroom
     - 3-site comparative duty-scaled sum: `7.117671 h/wk`.
   - **One-time pre-operations 4-part CAD commissioning kit (`DRONE-PRINTABLE-SPARES-KIT`):** cleanly separated from recurring replenishment (`double_counting_prevented: true`, `streams_are_mutually_exclusive_phases: true`): `5.569722 h` pure print (`20051 s`, `61.64 g`) + `4 × 0.25 = 1 h` bed setup = **`6.569722 h/kit`** (`19.709167 h` 3-site comparative study sum), completing in **`1.877063 wk`** (`2` integer weeks; `1.591349 wk` print-only) inside the pre-operations `3.5 h/wk` `WO-DRN-001` slot.
3. **Retired `open-perfusion-rig` removed (`WO-LS-001` restored to full `5.25 h/wk`):**
   - Removing the retired `0.82 h/wk` `syringe_carriage` recurring print slot restores `WO-LS-001` (`scrubber_and_pump_brackets`) to its full **`5.25 h/wk`** across all 6 enclosed habitat sites (`4.92 h/wk` study sum removed).
4. **One-time `CAP-INC` build queue trimmed to the 4 active increments (`301 h` 7-site roadmap / `346 h` incl. optional `deep-space-ship`):**
   - Active increments ordered by `settlement-005` Phase-3 `humanoid_skill_gaps` priority:
     1. **`CAP-INC-01`** (`instrument_operation`, `86.5 h/wk` gap, 7 roadmap sites): `14 h/site` (`8` add + `6` mach) → `98 h` (`+14 h` optional `deep-space-ship` = `112 h`).
     2. **`CAP-INC-03`** (`planting_harvesting`, `61 h/wk` gap, 7 roadmap sites): `10 h/site` (`6` add + `4` mach) → `70 h` (`+10 h` optional `deep-space-ship` = `80 h`).
     3. **`CAP-INC-02`** (`liquid_handling`, `44 h/wk` gap, 6 enclosed sites): `14 h/site` (`7` add + `7` mach) → `84 h` (`+14 h` optional `deep-space-ship` = `98 h`).
     4. **`CAP-INC-05`** (`irrigation_maintenance`, `30 h/wk` gap, 7 roadmap sites): `7 h/site` (`3` add + `4` mach) → `49 h` (`+7 h` optional `deep-space-ship` = `56 h`).
   - Retired increments dropped: **`CAP-INC-04`** (`0 h`, software-only mask-QC triage boundary) and **`CAP-INC-06`** (`12 h/site × 6 = 72 h`, `sterile_technique` glovebox cuff), reducing 7-site `CAP-INC` demand from `373 h` to **`301 h`** (`45 h/enclosed site × 6 + 31 h` rural Florida; `161 h` additive + `140 h` machining).
   - **Optional `deep-space-ship` (`+45 h` → `346 h` 8-site total; `185 h` additive + `161 h` machining):** because `deep-space-ship`'s compact `14 h/wk` zero-g workshop strictly excludes `machining_welding` (`heavy_welding_allowed: false`, `earthmoving_allowed: false`), `deep-space-ship` retains `0 h` local onboard `CAP-INC` queue and records `45 h` as optional pre-launch cargo (`21 h` `machining_welding` strictly pre-launch required; only the `24 h` additive portion could conceptually run onboard in `2.580645 wk` at `9.3 h/wk` remaining additive headroom if zero-g qualified).

## Per-site unified `fabrication_bay` load & multi-week queue timelines

> Comparative alternative sites are evaluated individually per site and are never summed as concurrent multi-planet deployments.

| Site ID | Tier | Fab bay cap (`h/wk`) | `BAY-FAB-01` cap (`h/wk`) | Phase-3 `fabrication_bay` (`h/wk`) | Full headroom (`h/wk`) | `BAY-FAB-01` headroom (`h/wk`) | `CAP-INC` one-time (`h`) | Pre-ops drone kit (`h`) | `CAP-INC` wks @ full headroom | `CAP-INC` wks @ `BAY-FAB-01` | Dedicated-slot parallel makespan (`wk`) | `CAP-INC` wks in `WO-ROB-001` only |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `deep-space-ship` | `comparative_transit_ledger` | `14` | `10.5` | `1.2` | `12.8` | `9.3` | `0` (`+45` opt.) | `0` | `None` | `None` | `None` | `None` |
| `earth-subsurface` | `priority_integrated` | `35` | `17.5` | `8.948568` | `26.051432` | `12.051432` | `45` | `6.569722` | `1.727352` | `3.733996` | `8.507471` (`WO-ROB-001`) | `15.951507` |
| `earth-surface-rural-florida` | `terrestrial_field_site` | `35` | `17.5` | `15.019618` | `19.980382` | `14.480382` | `31` | `6.569722` | `1.551522` | `2.140828` | `6.24503` (`WO-DRN-001`) | `5.904762` |
| `earth-underwater` | `comparative_exploration` | `29.75` | `17.5` | `2.2512` | `27.4988` | `15.2488` | `45` | `0` | `1.636435` | `2.951052` | `8.003201` (`WO-ROB-001`) | `15.006002` |
| `mars-subsurface` | `priority_integrated` | `40.25` | `17.5` | `5.799548` | `34.450452` | `14.700452` | `45` | `0` | `1.306224` | `3.06113` | `9.794111` (`WO-ROB-001`) | `18.363959` |
| `moon-subsurface` | `priority_integrated` | `42` | `17.5` | `5.986927` | `36.013073` | `14.513073` | `45` | `0` | `1.249546` | `3.100653` | `10.605049` (`WO-ROB-001`) | `19.884467` |
| `orbital-station` | `comparative_exploration` | `29.75` | `17.5` | `3.814275` | `25.935725` | `16.685725` | `45` | `0` | `1.735058` | `2.696916` | `5.410615` (`WO-ROB-001`) | `10.144903` |
| `satellite-platform` | `comparative_exploration` | `0` | `0` | `0` | `0` | `0` | `0` | `0` | `None` | `None` | `None` | `None` |
| `sky-island` | `comparative_exploration` | `29.75` | `17.5` | `5.132218` | `24.617782` | `12.367782` | `45` | `6.569722` | `1.827947` | `3.638486` | `7.649646` (`WO-ROB-001`) | `14.343087` |

- Under pooled `BAY-FAB-01` remaining headroom, the 4 active `CAP-INC` increments complete in **`2.14–3.73` weeks** (`3–4` integer weeks; or `2.59–4.28` weeks if the pre-ops `6.569722 h` drone CAD commissioning kit is queued sequentially).
- Under strict per-slot isolation, `WO-LS-001` clears `CAP-INC-02` (`7 h`) in **`1.333333` weeks** (`2` integer weeks) across all 6 enclosed sites (down from `3.386005 wk` in `settlement-004`). On `earth-surface-rural-florida`, `WO-DRN-001` (`0.480382 h/wk` conservative envelope headroom) becomes the steady-state `CAP01-PART-03` (`3 h`) slot bottleneck at **`6.24503` weeks** (`3.290354 wk` under Florida's duty-scaled `0.911756 h/wk` headroom), whereas `moon-subsurface` remains the tightest `WO-ROB-001` site at **`10.605049` weeks** (down from `12.372557 wk` in `settlement-004`).

## Standing gates, packaging, and untouched baselines

- `BG-001`–`BG-015` remain **UNRESOLVED**; any resolved gate fails the emitter closed.
- Lifecycle gates **`G0`–`G7`** remain **`not_met`** (`fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`).
- `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, `habitability_assessed` remains **`false`**, and consumable/part masses remain `null` (`not_assessed`).
- `CERN-OHL-S-2.0` `.scad` files remain strictly excluded from the `Apache-2.0` wheel; `examples/settlement-005/cap-inc-fab-plan-v2.json` and `examples/settlement-005/allocation/task-assignments.csv` are packaged in `pyproject.toml` so `oce validate` (`capIncFabPlanV2Checked: 1`) and `oce cap-inc-fab-plan-v2` pass offline in both `source-repository` and `package-resources` modes.
- `examples/settlement-001/*` through `examples/settlement-004/*`, `examples/settlement-005/scenario.json`, `examples/settlement-005/operations-contribution.json`, `src/open_construction_equipment/settlement_004*.py`, and `src/open_construction_equipment/settlement_005_contract.py` remain byte-frozen and untouched.

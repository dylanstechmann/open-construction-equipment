<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-005` Operations Contribution (`oce emit-settlement-005`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-005` artifact are AI-assisted, agent-run personal hobby and learning exercises. All OCE hardware platforms, CTL-01 attachments, weekly duty hours, fabrication-bay capacities, and compact `deep-space-ship` zero-g workshop allowances are synthetic, illustrative, and strictly **`R0` concept only**. Upstream `follow-me-drone-agent` printable bench/mount parts remain unprinted **`R2` slicer estimates** (`measured=false`, `r3_printed=false`, `r4_tested=false`, `r5_released=false`, none is a flight part). `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), lifecycle gates **`G0`–`G7`** remain **`not_met`**, `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**. No flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or construction readiness is claimed.

## Overview and provenance

`open-construction-equipment` maps to zone `fabrication-yard` (`Fabrication & Construction Yard`) in the cross-repository `settlement-005` operations and longevity scenario (`settlement-operations-scenario/3`, 9 sites across 14 active repositories and 10 zones, with 6 pruned `settlement-004` repositories recorded read-only in `scenario.retired_repos` and `deep-space-ship` retained as `comparative_transit_ledger` via 5/5 synthetic physical ledgers in `habitat-resource-sandbox`).

- **Vendored canonical scenario:** [`examples/settlement-005/scenario.json`](../examples/settlement-005/scenario.json) (`15581` bytes, SHA-256 `0be359efe13d7fd471f9e825d8a384507638dda0080895e984ff94ad61611217`), vendored byte-exact from `habitat-resource-sandbox`.
- **Vendored contract & validator:** [`src/open_construction_equipment/settlement_005_contract.py`](../src/open_construction_equipment/settlement_005_contract.py) (`66976` bytes, SHA-256 `e7835fac2ac0c7d4af753f0c92c229546ca0ee2c5e6a015a1b4ac8db3dfd5607`), vendored byte-exact from `habitat-resource-sandbox`.
- **Emitted operations contribution (Phase 2):** [`examples/settlement-005/operations-contribution.json`](../examples/settlement-005/operations-contribution.json) (`11997` bytes, SHA-256 `c82f918acd44a53269b1984d81b39c0f51bf2ed0caa3143355cedfc03fb8b689`), conforming to `operations-contribution/3`.
- **Emitter module:** [`src/open_construction_equipment/settlement_005.py`](../src/open_construction_equipment/settlement_005.py).
- **Regression test suite:** [`tests/test_settlement_005.py`](../tests/test_settlement_005.py).
- **Phase scope note:** Phase 2 emits `operations-contribution/3` ([`examples/settlement-005/operations-contribution.json`](../examples/settlement-005/operations-contribution.json), frozen byte-exact). Phase 4.1 adds the unified post-allocation workshop queue plan [`examples/settlement-005/cap-inc-fab-plan-v2.json`](../examples/settlement-005/cap-inc-fab-plan-v2.json) driven directly from vendored Phase-3 `task-assignments.csv`; see [`docs/settlement-005-cap-inc-fab-plan.md`](settlement-005-cap-inc-fab-plan.md).
- **Provenance & upstream credit:** AI-assisted and agent-run from local OCE fixtures ([`examples/settlement-002/fab-schedule.json`](../examples/settlement-002/fab-schedule.json), [`examples/settlement-003/implement-matrix.json`](../examples/settlement-003/implement-matrix.json), [`examples/settlement-004/cap-inc-fab-plan.json`](../examples/settlement-004/cap-inc-fab-plan.json), [`projects/bunker01/construction/work-breakdown.csv`](../projects/bunker01/construction/work-breakdown.csv), [`projects/bunker01/construction/quality-gates.csv`](../projects/bunker01/construction/quality-gates.csv), [`maintenance/ctl01/service-intervals.json`](../maintenance/ctl01/service-intervals.json)) and vendored `habitat-resource-sandbox` Phase 1 contract inputs. Not owner-supplied requirements and not personally performed engineering review.

## Commands

Reproduce the committed `operations-contribution/3` JSON artifact byte-for-byte from a source checkout and validate against the vendored `settlement-005` contract validator:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-005 \
  --scenario examples/settlement-005/scenario.json \
  --out examples/settlement-005/operations-contribution.json

PYTHONPATH=src python3 -B -m open_construction_equipment.settlement_005_contract \
  validate-contribution examples/settlement-005/operations-contribution.json \
  --scenario examples/settlement-005/scenario.json \
  --repo-root .
```

After wheel installation, `oce emit-settlement-005` and `oce validate` run the same deterministic offline emitter and contract check against installed package data under `share/open-construction-equipment`.

## Delta from `settlement-004` (retired bio-lab perfusion slot & active dependencies)

Between `settlement-004` and `settlement-005`, 6 repositories were pruned and pinned read-only in `scenario.retired_repos`, including `open-perfusion-rig` (zone `bio-lab`). `settlement_005_contract.py` strictly forbids referencing any retired repository in `dependencies`.

- **Dropped retired perfusion slot (`0.82 h/wk` `syringe_carriage`):** Removing the recurring `0.82 h/wk` `syringe_carriage` additive print slot (previously deducted across the 6 enclosed sites in `settlement-004`) restores `WO-LS-001` (`scrubber_and_pump_brackets`) to its full **`5.25 h/wk`** (`0.75 h/day × 7`) capacity across all 6 enclosed habitat sites (`earth-subsurface`, `earth-underwater`, `mars-subsurface`, `moon-subsurface`, `orbital-station`, `sky-island`).
- **Active live dependencies only (6 repositories):**
  - `bioprinting-workbench` — sole active `bio-lab` repository in `settlement-005`; non-sterile benchtop printer fixture/enclosure coordination boundary (no sterile fluid path or biological validation claimed).
  - `follow-me-drone-agent` — yard/field aerial spot inspection, unprinted `R2` drone bench/mount spares (`WO-DRN-001` / `WO-DRN-002`, `measured=false`, none is a flight part), and `CAP01-PART-03` calibration dock alignment.
  - `habitat-resource-sandbox` — `settlement-005` contract, multi-site electrical/crew ledgers, comparative 5/5 `deep-space-ship` ledgers, and life-support work orders (`WO-LS-001` restored to full `5.25 h/wk`, `WO-LS-002`).
  - `humanoid-robotics` — supervised humanoid-concept interfaces (`RI-015`, `RI-019`, `RI-020`), recurring wear-part spares (`WO-ROB-001`, `WO-ROB-002`), and `CAP-INC-01..06` workshop queue coupling (baseline in `examples/settlement-004/cap-inc-fab-plan.json`; post-Phase 3 update deferred to Phase 4).
  - `rural-florida-agriculture` — rural Florida field-site (`earth-surface-rural-florida`) implement-matrix alignment and irrigation-fixture fabrication (`WO-FRM-001`).
  - `uniStemCourseSimulators` — operator safety-boundary, lockout/tagout (`PR-002`), implement inspection (`PR-006`), and fabrication-bay training simulations.

## Operations contribution summary (`operations-contribution/3`)

[`examples/settlement-005/operations-contribution.json`](../examples/settlement-005/operations-contribution.json) retains every `R0` capability and maintenance task from `settlement-004` under the strict `operations-contribution/3` schema:

- **6 `R0` capabilities (`S2_human_in_loop`):**
  - `open-construction-equipment:ctl01-construction-equipment` (`24 h/wk`, `earth-subsurface` + `earth-surface-rural-florida`, `construction_equipment`, `source_ref: "examples/settlement-003/implement-matrix.json"`; Moon/Mars CTL-01 earthmoving remains `R0` exploratory only in [`docs/settlement-003.md`](settlement-003.md)).
  - `open-construction-equipment:fabrication-bay-earth-terrestrial` (`35 h/wk`), `fabrication-bay-moon-subsurface` (`42 h/wk`), `fabrication-bay-mars-subsurface` (`40.25 h/wk`), `fabrication-bay-compact-indoor` (`29.75 h/wk`) — all `derived` from `examples/settlement-002/fab-schedule.json` (`satellite-platform` remains inactive with no local fabrication bay).
  - `open-construction-equipment:fabrication-bay-deep-space-ship` (`14 h/wk`, `deep-space-ship`, skills `["additive_fabrication", "machine_maintenance"]`, strictly excluding `machining_welding` and earthmoving, `declared_assumption`, `source_ref: "examples/settlement-004/cap-inc-fab-plan.json"`).
- **4 `S2_human_in_loop` `machine_maintenance` tasks (`longevity_hallmarks: []`):**
  - `ctl01-fleet-preventive-maintenance` (`5.25 h/wk`, Earth + Florida, `derived` from `WO-OCE-001` in `examples/settlement-002/fab-schedule.json`).
  - `ctl01-implement-coupler-inspection` (`2.5 h/wk`, Earth + Florida, `declared_assumption`, `maintenance/ctl01/service-intervals.json`).
  - `fabrication-bay-tooling-maintenance` (`3.5 h/wk`, Earth + Florida, `declared_assumption`, `examples/settlement-002/fab-schedule.json`).
  - `deep-space-workshop-printer-maintenance` (`2 h/wk`, `deep-space-ship`, `declared_assumption`, `examples/settlement-004/cap-inc-fab-plan.json`).
- **`longevity_links: []`** with an honest `longevity_note` pointing to the active `bio-lab`, `gene-editing-evidence`, `medical-research`, `neonatal-support-research`, and `training-center` repositories (which author graded `evidence_depth` and `owner_review_status` links).

## Standing gates, packaging, and untouched baselines

- `BG-001`–`BG-015` remain **UNRESOLVED**; any resolved gate fails the emitter closed.
- Lifecycle gates **`G0`–`G7`** remain **`not_met`** (`fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`).
- `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**.
- `CERN-OHL-S-2.0` `.scad` files remain strictly excluded from the `Apache-2.0` wheel; `examples/settlement-005/scenario.json` and `examples/settlement-005/operations-contribution.json` are packaged in `pyproject.toml` so `oce validate` passes in both `source-repository` and `package-resources` scopes.
- `examples/settlement-001/*` through `examples/settlement-004/*`, `examples/fabrication-readiness/*`, `src/open_construction_equipment/settlement_004.py`, `src/open_construction_equipment/settlement_004_contract.py`, and `src/open_construction_equipment/settlement_operations.py` remain completely untouched and byte-identical.

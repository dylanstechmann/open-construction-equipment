<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-007` Operations Contribution (`oce emit-settlement-007`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-007` artifact are AI-assisted, agent-run personal hobby and learning exercises. All OCE hardware platforms, CTL-01 attachments, weekly duty hours, fabrication-bay capacities, and compact `deep-space-ship` zero-g workshop allowances are synthetic, illustrative, and strictly **`R0` concept only**. Upstream `follow-me-drone-agent` printable bench/mount parts remain unprinted **`R2` slicer estimates** (`measured=false`, `r3_printed=false`, `r4_tested=false`, `r5_released=false`, none is a flight part). `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), lifecycle gates **`G0`–`G7`** remain **`not_met`**, `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**. No flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or construction readiness is claimed.

## Overview and provenance

`open-construction-equipment` maps to zone `fabrication-yard` (`Fabrication & Construction Yard`) in the cross-repository `settlement-007` operations, physical closure, transient storage, virtual-cell tool-hook catalog, and owner-S3 adjudication scenario (`settlement-operations-scenario/5`, 9 sites across 14 active repositories and 10 zones, with 6 pruned `settlement-004` repositories recorded read-only in `scenario.retired_repos`, `deep-space-ship` retained as `comparative_transit_ledger` via 5/5 synthetic physical ledgers in `habitat-resource-sandbox`, and primary allocation tie-break policy `prefer_non_humanoid_stationary_first` with `standard` retained for legacy comparison).

- **Vendored canonical scenario:** [`examples/settlement-007/scenario.json`](../examples/settlement-007/scenario.json) (`16908` bytes, SHA-256 `c116fd948ed6bd31aa4b4f4145330ab20ae06b77cb656273a021050c145ab475`), vendored byte-exact from `habitat-resource-sandbox`.
- **Vendored contract & validator:** [`src/open_construction_equipment/settlement_007_contract.py`](../src/open_construction_equipment/settlement_007_contract.py) (`107744` bytes, SHA-256 `90c3245a41067833281c309ffb885be0e30c7be7a5256885f92b5f444c2f511e`), vendored byte-exact from `habitat-resource-sandbox`.
- **Emitted operations contribution (Phase 2 pin):** [`examples/settlement-007/operations-contribution.json`](../examples/settlement-007/operations-contribution.json) (`12745` bytes, SHA-256 `5bcb5791207367aaf151ea15a8ef72f1a685d26785a655018c4363a63f0821d9`), conforming to `operations-contribution/5`.
- **Emitter module:** [`src/open_construction_equipment/settlement_007.py`](../src/open_construction_equipment/settlement_007.py).
- **Regression test suite:** [`tests/test_settlement_007.py`](../tests/test_settlement_007.py).
- **Phase scope note:** Phase 2 pins the contract v5 scenario and emits `operations-contribution/5` ([`examples/settlement-007/operations-contribution.json`](../examples/settlement-007/operations-contribution.json), frozen byte-exact). Phase 4.2 adds the deterministic 13-week (`P1–P2` + `W1..W11`) workshop campaign energy/thermal/`+8%` coupling ledger and honest 2-tier BOM rollup ([`examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json`](../examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json)) driven directly from vendored Hub Phase-3 CSVs under `examples/settlement-007/hub/`; see [`docs/settlement-007-campaign-bom.md`](settlement-007-campaign-bom.md).
- **Provenance & upstream credit:** AI-assisted and agent-run from local OCE fixtures ([`examples/settlement-002/fab-schedule.json`](../examples/settlement-002/fab-schedule.json), [`examples/settlement-003/implement-matrix.json`](../examples/settlement-003/implement-matrix.json), [`examples/settlement-004/cap-inc-fab-plan.json`](../examples/settlement-004/cap-inc-fab-plan.json), [`projects/bunker01/construction/work-breakdown.csv`](../projects/bunker01/construction/work-breakdown.csv), [`projects/bunker01/construction/quality-gates.csv`](../projects/bunker01/construction/quality-gates.csv), [`maintenance/ctl01/service-intervals.json`](../maintenance/ctl01/service-intervals.json)) and vendored `habitat-resource-sandbox` Phase 1 contract inputs. Not owner-supplied requirements and not personally performed engineering review.

## Commands

Reproduce the committed `operations-contribution/5` JSON artifact byte-for-byte from a source checkout and validate against the vendored `settlement-007` contract validator:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-007 \
  --scenario examples/settlement-007/scenario.json \
  --out examples/settlement-007/operations-contribution.json

PYTHONPATH=src python3 -B -m open_construction_equipment.settlement_007 check

PYTHONPATH=src python3 -B -m open_construction_equipment.settlement_007_contract \
  validate-contribution examples/settlement-007/operations-contribution.json \
  --scenario examples/settlement-007/scenario.json \
  --repo-root .
```

After wheel installation, `oce emit-settlement-007` and `oce validate` execute the same deterministic offline emitter and contract check against installed package data under `share/open-construction-equipment`.

## Operations contribution summary (`operations-contribution/5`)

[`examples/settlement-007/operations-contribution.json`](../examples/settlement-007/operations-contribution.json) carries forward every active `R0` capability, `S2_human_in_loop` maintenance task, and active dependency under the strict `operations-contribution/5` contract:

- **6 `R0` capabilities (`S2_human_in_loop`):**
  - `open-construction-equipment:ctl01-construction-equipment` (`24 h/wk`, `earth-subsurface` + `earth-surface-rural-florida`, `construction_equipment`, `source_ref: "examples/settlement-003/implement-matrix.json"`; Moon/Mars CTL-01 earthmoving remains `R0` exploratory only in [`docs/settlement-003.md`](settlement-003.md)).
  - `open-construction-equipment:fabrication-bay-earth-terrestrial` (`35 h/wk`), `fabrication-bay-moon-subsurface` (`42 h/wk`), `fabrication-bay-mars-subsurface` (`40.25 h/wk`), `fabrication-bay-compact-indoor` (`29.75 h/wk`) — all `derived` from `examples/settlement-002/fab-schedule.json`, with `WO-LS-001` preserved at its restored full `5.25 h/wk` across all 6 enclosed sites (retired `0.82 h/wk` `syringe_carriage` slot dropped) and `satellite-platform` inactive.
  - `open-construction-equipment:fabrication-bay-deep-space-ship` (`14 h/wk`, `deep-space-ship`, skills `["additive_fabrication", "machine_maintenance"]`, strictly excluding `machining_welding` and earthmoving, `declared_assumption`, `source_ref: "examples/settlement-004/cap-inc-fab-plan.json"`).
- **4 `S2_human_in_loop` `machine_maintenance` tasks (`longevity_hallmarks: []`):**
  - `ctl01-fleet-preventive-maintenance` (`5.25 h/wk`, Earth + Florida, `derived` from `WO-OCE-001` in `examples/settlement-002/fab-schedule.json`).
  - `ctl01-implement-coupler-inspection` (`2.5 h/wk`, Earth + Florida, `declared_assumption`, `maintenance/ctl01/service-intervals.json`).
  - `fabrication-bay-tooling-maintenance` (`3.5 h/wk`, Earth + Florida, `declared_assumption`, `examples/settlement-002/fab-schedule.json`).
  - `deep-space-workshop-printer-maintenance` (`2 h/wk`, `deep-space-ship`, `declared_assumption`, `examples/settlement-004/cap-inc-fab-plan.json`).
- **6 active live dependencies (zero retired `settlement-004` repos):** `bioprinting-workbench`, `follow-me-drone-agent`, `habitat-resource-sandbox`, `humanoid-robotics`, `rural-florida-agriculture`, and `uniStemCourseSimulators`.
- **`longevity_links: []`** with an explicit `longevity_note` pointing to the active biological/longevity and training repositories that author `evidence_depth`, `owner_review_status`, optional `in_silico_or_synthetic_only` `virtual_cell_tool_hooks`, and non-authorizing `owner-s3-adjudication-worksheet/1` packets.

## Standing gates, packaging, and untouched baselines

- `BG-001`–`BG-015` remain **UNRESOLVED**; any resolved gate fails the emitter closed.
- Lifecycle gates **`G0`–`G7`** remain **`not_met`** (`fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`).
- `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**.
- `CERN-OHL-S-2.0` `.scad` files remain strictly excluded from the `Apache-2.0` wheel (`0` `.scad` entries in `pyproject.toml` `data-files` and `src/`); `examples/settlement-007/scenario.json` and `examples/settlement-007/operations-contribution.json` are packaged in `pyproject.toml` so `oce validate` passes in both `source-repository` and `package-resources` scopes.
- All prior `examples/settlement-001/*`..`examples/settlement-006/*` artifacts remain completely untouched and byte-identical.

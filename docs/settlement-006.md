<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-006` Operations Contribution (`oce emit-settlement-006`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-006` artifact are AI-assisted, agent-run personal hobby and learning exercises. All OCE hardware platforms, CTL-01 attachments, weekly duty hours, fabrication-bay capacities, and compact `deep-space-ship` zero-g workshop allowances are synthetic, illustrative, and strictly **`R0` concept only**. Upstream `follow-me-drone-agent` printable bench/mount parts remain unprinted **`R2` slicer estimates** (`measured=false`, `r3_printed=false`, `r4_tested=false`, `r5_released=false`, none is a flight part). `BG-001`–`BG-015` remain **UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), lifecycle gates **`G0`–`G7`** remain **`not_met`**, `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**. No flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or construction readiness is claimed.

## Overview and provenance

`open-construction-equipment` maps to zone `fabrication-yard` (`Fabrication & Construction Yard`) in the cross-repository `settlement-006` operations, physical closure, and owner-S3 adjudication scenario (`settlement-operations-scenario/4`, 9 sites across 14 active repositories and 10 zones, with 6 pruned `settlement-004` repositories recorded read-only in `scenario.retired_repos`, `deep-space-ship` retained as `comparative_transit_ledger` via 5/5 synthetic physical ledgers in `habitat-resource-sandbox`, and primary allocation tie-break policy `prefer_non_humanoid_stationary_first` with `standard` retained for legacy comparison).

- **Vendored canonical scenario:** [`examples/settlement-006/scenario.json`](../examples/settlement-006/scenario.json) (`16069` bytes, SHA-256 `ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8`), vendored byte-exact from `habitat-resource-sandbox`.
- **Vendored contract & validator:** [`src/open_construction_equipment/settlement_006_contract.py`](../src/open_construction_equipment/settlement_006_contract.py) (`96957` bytes, SHA-256 `334ecabac318a5b1de02e80c9c0de48862f680bea3ca8269428d02e5cadc6aca`), vendored byte-exact from `habitat-resource-sandbox`.
- **Emitted operations contribution (Phase 2):** [`examples/settlement-006/operations-contribution.json`](../examples/settlement-006/operations-contribution.json) (`12633` bytes, SHA-256 `f52ac637e783d55b2e10c2ec6b23bfa653c62b91ee6b4ec2d077326246a93f9c`), conforming to `operations-contribution/4`.
- **Emitter module:** [`src/open_construction_equipment/settlement_006.py`](../src/open_construction_equipment/settlement_006.py).
- **Regression test suite:** [`tests/test_settlement_006.py`](../tests/test_settlement_006.py).
- **Phase scope note:** Phase 2 pins the contract v4 scenario and emits `operations-contribution/4` ([`examples/settlement-006/operations-contribution.json`](../examples/settlement-006/operations-contribution.json), frozen byte-exact). Phase 4.1 adds the deterministic post-allocation workshop Gantt (`P1–P2` + `W1..W11`), slot-resolved daily electrical/thermal load profiles, Florida storm-window avoidance proof, and CTL-01 charger/energy reconciliation ([`examples/settlement-006/workshop-gantt-and-power-profile.json`](../examples/settlement-006/workshop-gantt-and-power-profile.json)) driven directly from vendored Hub Phase-3 CSVs under `examples/settlement-006/hub/`; see [`docs/settlement-006-workshop-gantt.md`](settlement-006-workshop-gantt.md).
- **Provenance & upstream credit:** AI-assisted and agent-run from local OCE fixtures ([`examples/settlement-002/fab-schedule.json`](../examples/settlement-002/fab-schedule.json), [`examples/settlement-003/implement-matrix.json`](../examples/settlement-003/implement-matrix.json), [`examples/settlement-004/cap-inc-fab-plan.json`](../examples/settlement-004/cap-inc-fab-plan.json), [`projects/bunker01/construction/work-breakdown.csv`](../projects/bunker01/construction/work-breakdown.csv), [`projects/bunker01/construction/quality-gates.csv`](../projects/bunker01/construction/quality-gates.csv), [`maintenance/ctl01/service-intervals.json`](../maintenance/ctl01/service-intervals.json)) and vendored `habitat-resource-sandbox` Phase 1 contract inputs. Not owner-supplied requirements and not personally performed engineering review.

## Commands

Reproduce the committed `operations-contribution/4` JSON artifact byte-for-byte from a source checkout and validate against the vendored `settlement-006` contract validator:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-006 \
  --scenario examples/settlement-006/scenario.json \
  --out examples/settlement-006/operations-contribution.json

PYTHONPATH=src python3 -B -m open_construction_equipment.settlement_006 check

PYTHONPATH=src python3 -B -m open_construction_equipment.settlement_006_contract \
  validate-contribution examples/settlement-006/operations-contribution.json \
  --scenario examples/settlement-006/scenario.json \
  --repo-root .
```

After wheel installation, `oce emit-settlement-006` and `oce validate` execute the same deterministic offline emitter and contract check against installed package data under `share/open-construction-equipment`.

## Operations contribution summary (`operations-contribution/4`)

[`examples/settlement-006/operations-contribution.json`](../examples/settlement-006/operations-contribution.json) carries forward every active `R0` capability, `S2_human_in_loop` maintenance task, and active dependency under the strict `operations-contribution/4` contract:

- **6 `R0` capabilities (`S2_human_in_loop`):**
  - `open-construction-equipment:ctl01-construction-equipment` (`24 h/wk`, `earth-subsurface` + `earth-surface-rural-florida`, `construction_equipment`, `source_ref: "examples/settlement-003/implement-matrix.json"`; Moon/Mars CTL-01 earthmoving remains `R0` exploratory only in [`docs/settlement-003.md`](settlement-003.md)).
  - `open-construction-equipment:fabrication-bay-earth-terrestrial` (`35 h/wk`), `fabrication-bay-moon-subsurface` (`42 h/wk`), `fabrication-bay-mars-subsurface` (`40.25 h/wk`), `fabrication-bay-compact-indoor` (`29.75 h/wk`) — all `derived` from `examples/settlement-002/fab-schedule.json`, with `WO-LS-001` preserved at its restored full `5.25 h/wk` across all 6 enclosed sites (retired `0.82 h/wk` `syringe_carriage` slot dropped) and `satellite-platform` inactive.
  - `open-construction-equipment:fabrication-bay-deep-space-ship` (`14 h/wk`, `deep-space-ship`, skills `["additive_fabrication", "machine_maintenance"]`, strictly excluding `machining_welding` and earthmoving, `declared_assumption`, `source_ref: "examples/settlement-004/cap-inc-fab-plan.json"`).
- **4 `S2_human_in_loop` `machine_maintenance` tasks (`longevity_hallmarks: []`):**
  - `ctl01-fleet-preventive-maintenance` (`5.25 h/wk`, Earth + Florida, `derived` from `WO-OCE-001` in `examples/settlement-002/fab-schedule.json`).
  - `ctl01-implement-coupler-inspection` (`2.5 h/wk`, Earth + Florida, `declared_assumption`, `maintenance/ctl01/service-intervals.json`).
  - `fabrication-bay-tooling-maintenance` (`3.5 h/wk`, Earth + Florida, `declared_assumption`, `examples/settlement-002/fab-schedule.json`).
  - `deep-space-workshop-printer-maintenance` (`2 h/wk`, `deep-space-ship`, `declared_assumption`, `examples/settlement-004/cap-inc-fab-plan.json`).
- **6 active live dependencies (zero retired `settlement-004` repos):** `bioprinting-workbench`, `follow-me-drone-agent`, `habitat-resource-sandbox`, `humanoid-robotics`, `rural-florida-agriculture` (noting rural-Florida CTL-01 `189.45 kWh/wk` machine / `210.5 kWh/wk` AC = `35.083333 kWh/op-day` at `0.90` efficiency alignment), and `uniStemCourseSimulators`.
- **`longevity_links: []`** with an explicit `longevity_note` pointing to the active biological/longevity and training repositories that author `evidence_depth`, `owner_review_status`, and non-authorizing `owner-s3-adjudication-worksheet/1` packets.

## Standing gates, packaging, and untouched baselines

- `BG-001`–`BG-015` remain **UNRESOLVED**; any resolved gate fails the emitter closed.
- Lifecycle gates **`G0`–`G7`** remain **`not_met`** (`fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`).
- `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**.
- `CERN-OHL-S-2.0` `.scad` files remain strictly excluded from the `Apache-2.0` wheel (`0` `.scad` entries); `examples/settlement-006/scenario.json` and `examples/settlement-006/operations-contribution.json` are packaged in `pyproject.toml` so `oce validate` passes in both `source-repository` and `package-resources` scopes.
- All prior `examples/settlement-001/*`..`examples/settlement-005/*` artifacts remain completely untouched and byte-identical.

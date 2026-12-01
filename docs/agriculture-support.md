<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic agriculture-support role-class task-window export

> **SIMULATION ONLY — NOT A FARM SCHEDULE.** `oce agriculture-support` is a host-only identity/vocabulary cross-reference for a civilian hobby concept. It is not a farm operating plan, equipment capability claim, agronomic result, machine control interface, or authorization for any physical work.

## Purpose

The command maps the shared OCE role-class vocabulary to synthetic farm task windows:

```sh
PYTHONPATH=src python3 -m open_construction_equipment agriculture-support --json
```

After installation, use `oce agriculture-support` with the same options and no checkout paths. Defaults resolve canonical installed resources; controlled failures print `ERROR: ...` and exit 2 without a traceback.

The output is `builds/agriculture-support/result.json` (ignored build output) with schema `open-construction-equipment/agriculture-support/1` ([schemas/agriculture-support.schema.json](../schemas/agriculture-support.schema.json)). The deterministic JSON is also emitted to stdout with `--json`.

## Input

`examples/operations/synthetic-agriculture-support-tasks.json` is entirely AI-authored, synthetic, and unreviewed. It declares five placeholder task windows across the four role classes:

| Window | Role class | Task family | Window |
|---|---|---|---|
| `tracked_loader_staging_window` | `tracked-concept` | `equipment_staging` | 600–690 min |
| `humanoid_tote_handoff_window` | `humanoid-concept` | `material_handoff` | 700–760 min |
| `wheeled_survey_window` | `wheeled-concept` | `survey_walkdown` | 780–840 min |
| `tracked_standby_contrast_window` | `tracked-concept` | `standby_contrast` | 900–960 min |
| `human_supervised_walkdown_window` | `human` | `survey_walkdown` | 990–1020 min |

The loader rejects duplicate JSON keys, unknown fields, missing provenance, nonstandard numeric constants, empty/whitespace-only strings, non-integer or out-of-range window minutes, unknown role classes or task families, duplicate window IDs, and any input that tries to authorize physical work, claim agronomic outcomes, join farm energy, or add construction energy.

The runtime reuses the fail-closed privacy boundary (`reject_private_location_data`): GPS/GNSS fields, latitude/longitude, geohashes, street addresses, and parcel/APN/assessor/deed/tax identifiers are rejected recursively, in both keys and free text.

## Vocabulary alignment

The four role-class strings — `human`, `wheeled-concept`, `tracked-concept`, `humanoid-concept` — are the same strings used by `projects/bunker01/construction/robot-interface-register.csv`. The sibling
[rural-florida-agriculture](https://github.com/dylanstechmann/rural-florida-agriculture)
farm yard schedule tags its loader staging task as `role_class: "tracked-concept"` with `component_id: "BF-001"` and its pocket-pal tote handoff as `role_class: "humanoid-concept"`. This export records that shared vocabulary for cross-project identity linkage only. It does not copy farm text or data, does not read or join any farm energy ledger, and makes no summed-energy or capability claim. Each project keeps its own synthetic, non-operational ledgers; the farm repository remains the authoritative description of its own yard-task model.

## Boundaries and fail-closed rules

- `simulation_only: true`, `physical_operation_authorized: false`, and `agronomic_claim_allowed: false` are constants that runtime validation enforces on every export; no input flag can enable them.
- `farm_energy_ledger` records `joined: false`, `farm_energy_values_imported: false`, and `curtailed_solar_allocation_performed: false`. The export carries task windows only and contains no kWh values.
- `construction_energy_separation` records `one_time_construction_energy_added: false` and `construction_energy_ledger_mutated: false`; one-time BUNKER-01 construction energy is neither read nor added.
- `source_pins` records exact SHA-256 digests of the tasks example and `quality-gates.csv`.
- `human_gate_rollup` shows all 15 `BG-001`–`BG-015` human gates remain `UNRESOLVED` with `acceptance_performed: false`; a resolved gate in the supplied register fails the command closed before any output is written.
- Task windows are placeholder time blocks. They model no machine duty, payload, weather, storm behavior, human factors, sensing performance, or site suitability.

## Related documentation

- [BUNKER-01 planning](bunker-planning.md) — the recurring operating-handoff, robot-interface, and operating-cycles exports that share the same role-class vocabulary.
- [Rural geohazards and privacy](geohazard-rural.md) — the fail-closed privacy boundary reused by this export.

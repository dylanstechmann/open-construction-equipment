<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Frontier versus established — 2026-11-28

This note separates reproducible host-software evidence from unresolved engineering and physical-work questions. It records agent-run checks for an AI-assisted personal hobby/learning project; it is not an owner review, engineering release, or physical validation record.

## Established: reproducible software, schema, and accounting behavior

- `PYTHONDONTWRITEBYTECODE=1 python3 -B tools/check_all.py` (run in an isolated **CPython 3.12.3 environment with jsonschema 4.25.1** on 2026-11-28) completed with `ALL CHECKS PASSED — SIMULATION ONLY` and reported **400 tests run, OK, 1 skipped**. All ten previously unavailable-jsonschema tests executed and passed; the sole remaining unit-test skip requires opt-in external tests and optional MuJoCo. Wheel smoke was explicitly skipped because preinstalled pip and setuptools 77+ were unavailable, and optional OpenSCAD rendering was not run.
- The strict C++17 host suite reported **45 checks passed**. These are non-safety-rated host checks, not MCU, deployment, or independent protective-function evidence.
- The current synthetic BUNKER-01 register produces a **246 kWh modeled-only construction-energy subtotal** from eight explicit assumptions. This is arithmetic coverage, not total construction energy.
- The construction-energy export retains **14 work-package entries with unknown energy** and **BF-006 as the one fleet entry with unknown energy**. Unknown values remain `null`, not zero.
- Repeated BUNKER-01 CLI runs produce byte-identical `result.json`, `schedule.svg`, `construction-energy.json`, `component-manifest.json`, and `construction-resources.json`. The strict export schemas and runtime checks retain stable source/work-package/fleet IDs, parsed-content revision fingerprints, modeled values, and explicit unknowns. The component manifest covers 30 identities and all 15 unknown-energy IDs. The construction-resource export recomputes and exactly reconciles its quantities and nested energy against existing synthetic inputs and a shared parsed-plan revision.

## Frontier and not established

- **Total construction energy and missing estimates:** the 246 kWh subtotal excludes unknown package and fleet energy. No total project energy, peak power, charger size, charging schedule, tariff, cost, or autonomous-readiness estimate is established.
- **Engineering adequacy:** structural, geotechnical, excavation-protection, electrical, fire, ventilation, waterproofing, drainage, lifting, confined-space, and other discipline adequacy remain unresolved specialist questions. OCE-CTL-01 remains an unvalidated concept with no real-machine actuation or field-autonomy release.
- **Fabrication readiness and permits:** no fabrication-ready design, procurement authority, site-specific release, permit, inspection, or authorization having jurisdiction acceptance is established.
- **Physical validation:** no physical inspection, construction, energization, controller flashing, machine test, or site validation has been performed. Software and accounting checks do not close any BUNKER-01 human gate.
- **Occupancy and protective use:** BUNKER-01 remains a synthetic, unoccupied, non-habitable utility-enclosure concept. No occupancy, habitation, entry, safe-room, shelter, or protective-use authorization is established.
- **Habitat sustainability:** one-time construction energy is separate from habitat daily operating demand. No habitat load balance, recurring resource sufficiency, life-support performance, or sustainability claim is established by this export.

## Update when evidence changes

Update this note whenever reproducible evidence changes: record the exact source revision, command, test counts and skips, deterministic export totals, and explicit unknowns. Move a frontier item only with durable, scope-appropriate evidence and the required named human review; never promote software consistency into engineering adequacy, fabrication readiness, permission, physical validation, occupancy, or habitat sustainability.

## Update — component manifest export (2026-11-27, agent-run)

Added a `BUNKER-01-COMPONENT-MANIFEST` export to the bunker module and CLI:
per-component identity (BW-/BF- IDs, names, r0 revisions, provenance blocks),
modeled one-time construction energy with explicit null unknowns, and
coverage counts. Focused BUNKER discovery reported 78 tests (3 optional skips)
and the full `tools/check_all.py` run reported 400 tests with 11 optional skips
and 45 firmware checks; dual CLI builds were byte-identical for all four
BUNKER-01 artifacts.
The manifest supplies no failure rates, repair times or spares quantities
and authorizes no physical work; generated `component-manifest.json` build
artifacts remain ignored rather than tracked source.


## Update — optional JSON Schema closure (2026-11-28, agent-run)

At HEAD `961e6d598c27c6a6e5b3364d493246cc449f9e48`, with the pre-existing working-tree changes preserved, an isolated local CPython 3.12.3 environment supplied jsonschema 4.25.1 without installation or network access. Focused BUNKER discovery ran **78 tests, OK, 0 skipped**; schema-filtered discovery ran **15 tests, OK, 0 skipped**, including all ten formerly skipped optional-jsonschema tests. Both generated component manifests validated as Draft 2020-12 against `schemas/bunker-component-manifest.schema.json`.

The dual-run BUNKER artifacts remained byte-identical to the prior bytes. Their SHA-256 values are `435dd3223942f464e2bb5118522d60145b71572f8f1afe4c48dad675150eab36` (`result.json`), `472f3b64259fe078a0d81968f202adcaf03f629ec050afdf5d3b56a540171f74` (`schedule.svg`), `ff2c4115ba7adb5146dc4126fcc92994bfe9d7e89b3a9c9523ed1c2ddc858bac` (`construction-energy.json`), and `e295a1fd6c7e1519a96bbef4bf86736b5f6d16b393f0f9151eaa8df93b44c736` (`component-manifest.json`). No external CAD, rendering, or physics application was executed.

## Update — construction-resource handoff (2026-11-28, agent-run)

At unchanged HEAD `961e6d598c27c6a6e5b3364d493246cc449f9e48`, with the
pre-existing BUNKER-01/component-manifest working-tree package preserved, the
new producer artifact is `builds/bunker01/construction-resources.json` and its
strict schema is `schemas/bunker-construction-resource.schema.json`. The
verified 19,407-byte export has SHA-256
`412a6bea0ca27b56fb70c8e7e6d8c8e621f544dac57de5fdcc4b2a25cf694c95`
and parsed-plan revision
`sha256:b60b2fff66a3a33058dfb475e4c63df46e0d4f01311834d955fffac93539fab9`.
Its quantities and nested construction energy are runtime-reconciled; it adds
no habitat load, site/location, water, price, or maintenance input.

Using CPython 3.12.3 and jsonschema 4.25.1 from the existing diagnosis
environment, focused BUNKER discovery ran **83 tests, OK, 0 skipped**. Full
`tools/check_all.py` ran **405 tests, OK, 1 optional-MuJoCo skip**, passed
repository validation (33 JSON and 19 CSV, no errors) and 45 firmware checks,
and finished with `ALL CHECKS PASSED — SIMULATION ONLY`. Wheel smoke skipped
because pip/setuptools 77+ were unavailable; OpenSCAD rendering and external
CAD/physics applications were not run. Fresh dual CLI runs were byte-identical
for all five artifacts. The previous four artifacts also matched their
pre-change bytes and SHA-256 values exactly: result
`435dd3223942f464e2bb5118522d60145b71572f8f1afe4c48dad675150eab36`, schedule
`472f3b64259fe078a0d81968f202adcaf03f629ec050afdf5d3b56a540171f74`,
construction energy
`ff2c4115ba7adb5146dc4126fcc92994bfe9d7e89b3a9c9523ed1c2ddc858bac`,
and component manifest
`e295a1fd6c7e1519a96bbef4bf86736b5f6d16b393f0f9151eaa8df93b44c736`.
All BG-001 through BG-015 remain unresolved; this is no physical validation,
construction authorization, occupancy approval, or habitat integration.

## Update — fail-closed recurring work-package linkage (2026-11-30, agent-run)

The recurring-work exports (`open-construction-equipment/operating-handoff/1` and
`open-construction-equipment/operating-cycles/1`) now fail closed when a task cycle
declares an optional `workPackageId` that is absent from the canonical
work-breakdown register (or that cannot be checked because no register was
supplied), and when a supplied `--manifest` SHA-256 differs from the canonical
manifest computed from the same register inputs. Export envelopes and the pinned
export schemas are unchanged: the existing example input still produces
byte-identical output (SHA-256 `cd786bfc00b591bac2b99f91e0ee49a9f045fa40496e003c9fe40da2fbb15dd7`
for the handoff export; `35c1ebd94d65db4d7e0795da1cea6a28d8a97e0977fe36ff08a9a3e7fc7d760f`,
`6bfcd1c3dde13955b273ebf784c1143532359e737e6be44e6da537038fde5144`,
`4925d70bdecb347d9079e073f4c6536a42a0629292e3c41821fb5fb01f0cc8cf` and
`c4b291329ff2d7076cc38d94eda5d83d2ef50e70fc8c24ccf50daf679a3662f8` for the
operating-cycles export at 1, 3, 7 and 30 days). The negative fixture
`examples/operations/synthetic-operating-handoff-missing-work-package.json`
(`BW-999`) is rejected with a clear error and writes no output. On the committed
repository tree, `PYTHONDONTWRITEBYTECODE=1 python3 -B tools/check_all.py`
reported **450 tests, OK, 17 optional skips**, `ALL CHECKS PASSED — SIMULATION ONLY`,
45 strict C++17 host checks, byte-identical dual runs for every command, and the
documented wheel-smoke skip because preinstalled pip and setuptools 77+ were
unavailable. OpenSCAD rendering and
external CAD/physics applications were not run. All BG-001 through BG-015 remain
unresolved; this is no physical validation, construction authorization or
operating release.

## Update — Phase 1 correctness, performance, and hygiene foundation (2026-12-08, agent-run)

On branch `agy/settlement-007` (package version unchanged at `0.5.0`, `dependencies = []`, `0` `.scad` files in `src/` or wheel `data-files`), Phase 1 resolved powertrain floating-point ULP boundary defects (zero-minimum full discharge, zero-surplus hydrogen curtailment, unity-efficiency fuel conversion loss, and sub-ULP hydrogen storage tracking, adding symmetric `hydrogenStorage` mass closure and strict non-negative flow/storage checks), fixed Python and C++17 reference safety-gate edge cases (guarded age comparisons, preserved latched causes across `RESET_REQUIRES_ZERO`, prevented non-latching stops from downgrading a latched `FAULT` to `STOPPED`, and tested `INVALID_TIME` and `RESET_CAUSE_ACTIVE` / `reset_cause_active`), expanded wheel smoke and CLI/packaging test coverage to all 30 subcommands (29 wheel-runnable plus fail-closed exit `2` for `fab-readiness`), updated documentation parity while scrubbing host-specific paths, and reduced full `python3 -B tools/check_all.py` wall-clock runtime to well under 180 s with exact validation report parity (`64` JSON and `28` CSV files checked).

Observed agent-run verification results:
- `python3 -B tools/check_all.py`: `ALL CHECKS PASSED — SIMULATION ONLY`, **592 Python tests across 33 modules** (`OK`, 20 optional-tool skips in stdlib-only Python), **65 strict C++17 host checks**, byte-identical dual runs across all deterministic CLI commands (preserving all frozen `settlement-001`–`settlement-007`, `fabrication-readiness`, `BUNKER-01`, `operating-handoff`, and `operating-cycles` artifacts), and documented wheel-smoke skip where preinstalled setuptools 77+ is absent.
- Optional JSON Schema suite (isolated CPython 3.12.3 with `jsonschema`): **28 schema tests run, OK, 0 skipped**.
- Simulated wheel-package verification in `tests/test_packaging.py`: `0` `.scad` entries, complete `pyproject.toml` `data-files`, all package-scoped validation counters passing, all 29 wheel-runnable commands exiting `0`, and `fab-readiness` exiting `2`.
- OpenSCAD rendering and external CAD/physics applications were not executed. All `BG-001`–`BG-015` human gates and lifecycle gates `G0`–`G7` remain unresolved; no physical validation, fabrication release, construction authorization, or operational release occurred.

## Update — Wave 2 schema strictness, OCE-CTL-01 calculations, offline explorer, and portfolio receipt (2026-12-09, agent-run)

On branch `agy/settlement-007` (package version unchanged at `0.5.0`, `dependencies = []`, `0` `.scad` and `0` `docs/` entries in `src/` or wheel `data-files`), Wave 2 expanded strict Draft 2020-12 schema coverage to 35 strict `additionalProperties: false` schemas (36 total, adding five v0.5.0 result schemas, eight extended-analysis input/result schemas, `explorer-bundle` and `portfolio-summary` schemas, and tightening `simulation-config`, `mission`, `service-interval-plan`, and `service-history` with runtime unknown-key checks), extended `oce analyze --case` from `AN-LC-001A` alone to five deterministic pure-ASCII SI concept calculations (`AN-LC-001A`, `AN-LC-002A`, `AN-LC-003A`, `AN-HYD-001A`, `AN-ELC-001A`; `acceptanceStatus: NOT_ASSESSED`, `reviewStatus: UNREVIEWED`, `physicalValidationPerformed: false`, all `load-case-register.csv` statuses still `TBD`), and added the deterministic zero-CDN offline explorer (`docs/index.html`, `docs/data/explorer-bundle.json`, `docs/.nojekyll`) and compact acyclic receipt (`docs/data/portfolio-summary.json`) behind source-only CLI subcommands `oce build-explorer` and `oce portfolio-summary` (bringing total CLI subcommands to `32`: `29` wheel-runnable plus fail-closed exit `2` for `fab-readiness`, `build-explorer`, and `portfolio-summary`).

Observed agent-run verification results:
- `python3 -B tools/check_all.py`: `ALL CHECKS PASSED — SIMULATION ONLY`, **616 Python tests across 34 modules** (`OK`, 30 optional-tool skips in stdlib-only Python), repository validation with `85` JSON and `28` CSV files checked (`errors: []`, `analysisTraceIdsChecked: 9`, `extendedAnalysisTraceIdsChecked: 69`, `explorerArtifactsChecked: 1`, `portfolioSummaryChecked: 1`), **65 strict C++17 host checks**, inline explorer JavaScript `node --check` passing, acyclic SHA-256 verification passing, byte-identical dual runs across all deterministic CLI commands (including all five `oce analyze --case` modes, preserving all frozen `settlement-001`–`settlement-007`, `fabrication-readiness`, `BUNKER-01`, `operating-handoff`, `operating-cycles`, and `AN-LC-001A` artifacts), and documented wheel-smoke skip where preinstalled pip/setuptools 77+ are absent.
- Optional JSON Schema suite (isolated CPython 3.12.3 with `jsonschema`): **38 schema tests run, OK, 0 skipped**.
- Simulated wheel-package verification in `tests/test_packaging.py`: `0` `.scad` and `0` `docs/` entries, complete `pyproject.toml` `data-files`, all package-scoped validation counters passing, all 29 wheel-runnable commands (including all five `analyze --case` modes) exiting `0`, and `fab-readiness`, `build-explorer`, and `portfolio-summary` exiting `2`.
- OpenSCAD rendering and external CAD/physics applications were not executed. All `BG-001`–`BG-015` human gates, `G0`–`G7` lifecycle gates, and `LC-001`–`LC-004` load cases remain unresolved/`TBD`; no physical validation, structural verification, protection-setting release, fabrication release, construction authorization, or operational release occurred.

## Update — ACMS-01 Established vs. Frontier (`projects/acms01/`, 2026-12-13, agent-run)

Consolidating `projects/acms01/` into the OCE source repository establishes reproducible document, arithmetic, and offline simulation behavior without resolving any physical engineering or gate requirement:

- **Established (software, schema & simulation consistency):**
  - `projects/acms01/BRIEF.md` matches `projects/acms01/BRIEF.sha256`; all 61 interface rows (`13` fields), 12 ACMS gates (`all unsigned`), 28-row compliance matrix (`2 MET / 18 PARTLY / 8 NOT MET`, `DOES NOT SERVE`), 26-row cyber acceptance matrix, cost ledgers/inputs/baselines, P0 budget, and 8-row drift register validate deterministically under `oce acms-check` and `oce validate`.
  - Pillar 1–3 engineering alignment (`acms_alignment.py`, `acms_safety_gate.py`, `acms_pinch_coordination.py`, `acms_engineering.py`) audits all 22 live OCE `IF-*` boundaries, surfaces 10 quantitative contradictions (`ENG-C01`..`ENG-C10`), verifies `ADR-0002` clause alignment (`DI-SAF-001`, `DI-SOF-001`), enforces `SF1` parity with `safety.py` (`SafetySupervisor`) and `firmware/ctl01/command_gate.hpp`, evaluates 8 `T4` fault scenarios + 15% downhill stopping physics, runs 5 `T10` `1.35 m` pinch recovery scenarios, and renders the offline SHA-256-CSP studio `docs/acms-engineering.html` (`oce acms-engineering`).
  - Study 1–2 (`acms_workcell.py`, `acms_room.py`, `acms_workcell_studio.py`) deterministically generate 9 service-bay and 5 room-assembly scenarios, GLB/CERN-OHL-S-2.0 OpenSCAD snapshots (`projects/acms01/cad/{service-bay-section,room-assembly}.scad`), and the offline SHA-256-CSP studio `docs/acms-workcell.html` (`oce acms-workcell`).
  - Supply & equipment automation (`acms_supply_equipment.py`, `oce acms-supply`) renders Visuals 1–6 in `docs/acms-supply-equipment.html` covering 17 `DD03` materials, 9 pairwise-disjoint USGS regional mineral-belt archetypes (`NOT A SITE SELECTION`), tonnage-scaled pit-to-site transport & `SUP-C01..C03`, true-scale `80 x 50 m` build-site layout, `39 + 10` equipment/rig matrix, live catalog bootstrap graph (`17` shop tools, `26` shared parts across `5` catalog machines + `4` non-catalog concept targets), and 2D envelope comparator.
  - Five Tier A ACMS concept machines (`ACMS-PRINTER-01`, `ACMS-BATCHER-01`, `ACMS-CARRIER-01`, `ACMS-CRAWLER-M2`, `ACMS-RAIL-ARM-01`) are integrated into `hardware/catalog/equipment-database.json` (`19` total equipment items, `25` application profiles) and the ground-rooted 3D showroom / 10-tab offline explorer (`docs/index.html`, `docs/data/explorer-bundle.json`, `docs/data/portfolio-summary.json`, `examples/fabrication-readiness/readiness.json`).
- **Observed agent-run verification results (`agy/acms01-integration`, stdlib-only CPython + Node v24.18.1 + `g++`):**
  - `python3 tools/check_all.py`: `ALL CHECKS PASSED — SIMULATION ONLY`, **816 Python tests across 42 modules** (`OK`, 36 optional-tool skips in stdlib-only Python), repository validation with `94` JSON and `40` CSV files checked (`errors: []`, `acmsCorpusChecked: 1`, `acmsStudiosChecked: 3`, `explorerArtifactsChecked: 1`, `portfolioSummaryChecked: 1`, `fabricationReadinessChecked: 1`, `equipmentCatalogChecked: 1`, `mpgMechanicsChecked: 1`), **65 strict C++17 host checks**, dual deterministic CLI runs (`PYTHONHASHSEED=0` vs `42`), Node `--check` & DOM/SVG audits across all 4 offline HTML studios (`docs/index.html`, `docs/acms-supply-equipment.html`, `docs/acms-engineering.html`, `docs/acms-workcell.html`), static checks across all 8 tracked OpenSCAD sources, and documented wheel-smoke skip where preinstalled `pip`/`setuptools >= 77` are absent (with simulated wheel-package tests in `tests/test_packaging.py` passing across all 32 wheel-runnable commands, all 7 source-only fail-closed exit `2` commands, and `0` `.scad`/`docs/`/`projects/acms01/` archive guards).
  - External headless browser pixel rendering, OpenSCAD rendering, Blender/FreeCAD/Godot, and optional `jsonschema`/`cadquery`/`mujoco` tools were not executed.
- **Frontier and not established:**
  - All 12 ACMS gates (`ACMS-G0`..`ACMS-G7`) remain `unsigned`; all 15 `BG-001`..`BG-015` human gates remain `UNRESOLVED`; all 8 OCE lifecycle gates (`G0`..`G7`) remain `not_met`; `BUNKER-01` remains **non-habitable**; ACMS compliance remains **`DOES NOT SERVE`**.
  - No physical rig, house, cartridge, or crawler exists; no grade A or B evidence exists; owner 30-year all-in (`88.01%` of conventional, `19.21x` floor, `4.02x` construction) misses the M1 50% target by `38.01` points; 19/22 OCE `IF-*` boundaries remain unmapped in `ACMS-IF-030`; supply-chain and equipment-gap analyses remain concept-only targets (`R0`/`R1`).

<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Open Construction Equipment (OCE)

> **CONCEPT ONLY — NOT READY TO BUILD OR OPERATE.** Open Construction Equipment is a personal hobby and learning project. Nothing here is a validated machine design, fabrication release, certified protective structure, validated safety function, or declaration of standards compliance. Do not fabricate, energize, lift, tow, or operate equipment from this material. All dimensions, capacities, masses, voltages, speeds, intervals, and architecture choices are unvalidated targets or assumptions unless an evidence record explicitly says otherwise. Qualified engineers and technicians must complete the applicable design, risk, manufacturing, inspection, test, and legal review before any physical work.

OCE publishes lifecycle information and host-only learning tools for the **OCE-CTL-01** reference concept: a battery-electric compact track loader with dual electric traction drives, electro-hydraulic lift/tilt, a universal-*style* quick attach interface, manual controls, an independent safety-chain intent, and an autonomy-ready sensing/control boundary. “Style” denotes an interface concept only; attachment interchangeability is unvalidated.

**Software boundary:** every executable is **SIMULATION/CALCULATION-ONLY and host-testable**. There is no real actuation, hardware I/O, controller flashing, deployment mechanism or bypass of the independent protective chain. The Python supervisor and C++ gate are ordinary non-certified reference logic, not safety functions.

**Second reference concept:** [BUNKER-01](projects/bunker01/README.md) is a civilian, non-habitable cut-and-cover utility-enclosure documentation/design baseline. It is not a habitable bunker, storm safe room, protective structure, excavation plan, or construction release. No occupancy, blast/ballistic/CBRN protection, site safety, physical autonomous construction, or code compliance is claimed.

**Third reference concept:** [ACMS-01](projects/acms01/README.md) is a concept-only system-level research corpus for autonomous construction, systems integration and lifelong machine maintenance of complete buildings. It links the fixed owner brief to OCE machines and BUNKER-01, keeps a `DOES NOT SERVE` compliance verdict, and authorizes no construction, occupancy or physical autonomy.

**ACMS-01 goal and current state:** extremely inexpensive mansion-like housing approaching the cost of bulk materials plus energy. Milestone M1 is 50% of conventional and the construction KPI K01 target is 4.0x the floor and falling. Nothing is built, measured or gate-passed; the corpus is AI-authored on `agy/acms01-wave1`, unreleased, and its R5 follow-up is AI self-assessed. Publication does not authorize construction, sign gates, or update the default branch.

| ACMS metric | Target | Result |
|---|---:|---:|
| Owner 30-year all-in | M1 50% | 88.01% (missed by 38.01 points) |
| Construction multiple K01 | 4.0x, falling | 4.02x |
| Hard multiple | Below K01 | 3.16x |
| Owner 60-year all-in | M1 50% | 101.88% (missed by 51.88 points) |
| Utility 30-year all-in | M1 50% | 77.26% (missed by 27.26 points) |
| Utility 60-year all-in | M1 50% | 90.89% (missed by 40.89 points) |
| Compliance | Serve the brief | DOES NOT SERVE (2 MET / 18 PARTLY / 8 NOT MET) |

No ACMS gate is passed and all 12 ACMS gates are `unsigned`; ACMS-G3 closes at the P0-S0 exit (week 17) before release-zone entry and the ACMS-G5A audits complete after the P0-S8 shakedown. No construction, occupancy or physical autonomy authorization exists, and BUNKER-01 stays non-habitable.

## Reference design targets — not released specifications

The numeric targets below were **initially authored by an AI implementation prompt; owner review is pending**. They were not supplied as owner-approved requirements.

| Topic | Current target or assumption | Status |
|---|---|---|
| Operating mass | approximately 2,200 kg | Initial AI-authored unvalidated target |
| Rated operating capacity | 500 kg target | Unvalidated; stability, structure, hydraulics and standards assessment TBD |
| Energy storage | 96 V nominal LFP, approximately 30 kWh | Initial AI-authored architecture target; integration and safe limits TBD |
| Traction | two 15 kW electric motors | Target envelope; gearing, thermal limits and braking TBD |
| Hydraulic pump | 10 kW electric drive | Target envelope; pressure, flow, cooling and controls TBD |
| Width | approximately 1.5 m | Envelope target only, not a manufacturing dimension |
| Manual travel | 6 km/h maximum | Unvalidated target; stopping behavior and stability TBD |
| Simulated autonomy travel | 0.8 m/s maximum | Synthetic assumption only; no physical capability claim |

No manufacturing dimensions, weld sizes, fastener torques, hydraulic pressure settings, structural thicknesses, or ROPS/FOPS compliance claims are released. Those values are **TBD pending calculations, supplier data, applicable standards, risk assessment, and signed responsible engineering review**.

## Quickstart — host tools only

Requirements: Python 3.11 or newer; a C++17 compiler for firmware host tests. Python runtime and tests use only the standard library.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
oce --help
oce validate
oce simulate
oce analyze
oce analyze --case lc002
oce analyze --case lc003
oce analyze --case hydraulic
oce analyze --case electrical-thermal
oce bunker
oce maintenance
oce bom
oce physics
oce export-cad
oce powertrain
oce site --mode screen
oce site --mode adapt
oce economics
oce operating-handoff
oce robot-interfaces
oce operating-cycles
oce agriculture-support
oce settlement
oce fab-schedule
oce settlement-multisite
oce fab-readiness --check
oce implement-matrix
oce emit-settlement-003
oce cap-inc-fab-plan
oce emit-settlement-004
oce emit-settlement-005
oce cap-inc-fab-plan-v2
oce emit-settlement-006
oce workshop-gantt-v1
oce emit-settlement-007
oce workshop-campaign-bom-v1
oce build-explorer --check
oce portfolio-summary --check
make check
```

The same defaults work after a non-editable wheel install: runtime data is discovered from the installation's `share/open-construction-equipment` directory. In that mode `oce validate` explicitly reports package-resource validation, not a full source-checkout validation. `python tools/wheel_smoke.py --require-build-tools` verifies a clean offline build/install using preinstalled setuptools 77+ and pip, without downloading dependencies.

An installation-free alternative is:

```sh
PYTHONPATH=src python3 -m open_construction_equipment simulate
PYTHONPATH=src python3 -m open_construction_equipment analyze
PYTHONPATH=src python3 -m open_construction_equipment bunker
PYTHONPATH=src python3 -m open_construction_equipment physics
PYTHONPATH=src python3 -m open_construction_equipment export-cad
PYTHONPATH=src python3 -m open_construction_equipment powertrain
PYTHONPATH=src python3 -m open_construction_equipment site --mode screen
PYTHONPATH=src python3 -m open_construction_equipment site --mode adapt
PYTHONPATH=src python3 -m open_construction_equipment economics
PYTHONPATH=src python3 -m open_construction_equipment operating-handoff
PYTHONPATH=src python3 -m open_construction_equipment robot-interfaces
PYTHONPATH=src python3 -m open_construction_equipment operating-cycles
PYTHONPATH=src python3 -m open_construction_equipment agriculture-support
PYTHONPATH=src python3 -m open_construction_equipment settlement
PYTHONPATH=src python3 -m open_construction_equipment fab-schedule
PYTHONPATH=src python3 -m open_construction_equipment settlement-multisite
PYTHONPATH=src python3 -m open_construction_equipment fab-readiness --check
PYTHONPATH=src python3 -m open_construction_equipment implement-matrix
PYTHONPATH=src python3 -m open_construction_equipment emit-settlement-003
PYTHONPATH=src python3 -m open_construction_equipment cap-inc-fab-plan
PYTHONPATH=src python3 -m open_construction_equipment emit-settlement-004
PYTHONPATH=src python3 -m open_construction_equipment emit-settlement-005
PYTHONPATH=src python3 -m open_construction_equipment cap-inc-fab-plan-v2
PYTHONPATH=src python3 -m open_construction_equipment emit-settlement-006
PYTHONPATH=src python3 -m open_construction_equipment workshop-gantt-v1
PYTHONPATH=src python3 -m open_construction_equipment emit-settlement-007
PYTHONPATH=src python3 -m open_construction_equipment workshop-campaign-bom-v1
PYTHONPATH=src python3 -m open_construction_equipment build-explorer --check
PYTHONPATH=src python3 -m open_construction_equipment portfolio-summary --check
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 tools/check_all.py
```

The deterministic default demo plans around two circular obstacles in a synthetic rectangular yard. Expected console summary:

```text
Simulation status: succeeded (GOAL_REACHED)
Goal error: 0.293 m; duration: 25.9 s
Reports: .../builds/demo/result.json and .../builds/demo/trajectory.svg
```

The JSON contains structured termination/event data, paths and metrics; the SVG is self-contained. Reports go under ignored `builds/`. See [examples](examples/README.md), [simulation](docs/simulation.md) and [autonomy](docs/autonomy.md).

`oce analyze` runs five deterministic, unreviewed OCE-CTL-01 concept calculations on explicitly synthetic SI inputs (`--case lc001` default `AN-LC-001A`, plus `lc002`/`AN-LC-002A`, `lc003`/`AN-LC-003A`, `hydraulic`/`AN-HYD-001A`, and `electrical-thermal`/`AN-ELC-001A`). Default `oce analyze` writes deterministic `builds/analysis/lc001/result.json` (total mass 2020 kg, resultant x 0.144059405940594 m). Acceptance remains `NOT_ASSESSED` and all load cases remain `TBD`: these are neither stability ratings nor capacity or protection specifications. See [engineering calculations](docs/engineering-calculations.md).

**Offline Concept Explorer & Portfolio Summary Receipt:** [`docs/index.html`](docs/index.html) is a deterministic, zero-CDN, pure-ASCII offline static explorer generated from [`docs/data/explorer-bundle.json`](docs/data/explorer-bundle.json) (with accessible keyboard-navigable tabs (including the ACMS-01 concept-corpus tab), persistent `SIMULATED_UNREVIEWED` / `CONCEPT ONLY` banners, and browser-local `CLIENT_PREVIEW_UNREVIEWED` sensitivity sliders). [`docs/data/portfolio-summary.json`](docs/data/portfolio-summary.json) is a compact, acyclic SHA-256 receipt summarizing repository invariants (`dependencies=[]`, `0` `.scad` in `src/` or wheel, unresolved `G0`–`G7` and `BG-001`–`BG-015` gates) and pinning committed source/explorer artifacts. Both `oce build-explorer` and `oce portfolio-summary` require a full source checkout and fail closed with exit `2` in a wheel install.

`oce bunker` runs blocked BUNKER-01 synthetic quantity/dependency/energy arithmetic and writes deterministic `builds/bunker01/result.json`, `construction-energy.json`, `component-manifest.json`, `construction-resources.json` plus `schedule.svg`. The default geometric excavation is 109.5 m³, gross concrete is 17.6625 m³, relative duration is 472 h, and the eight-assumption energy subtotal is 246 kWh. The [component-manifest schema](schemas/bunker-component-manifest.schema.json) describes the fourth output: 30 component identities (22 work packages and eight fleet entries), with 15 null unknown-energy IDs and no failure rates, repair times or spares quantities. The [construction-resource schema](schemas/bunker-construction-resource.schema.json) describes the fifth output: exact quantity and construction-energy payloads, existing synthetic geometry/soil/waste inputs, and their shared parsed-plan revision fingerprint. Its one-time construction scope excludes habitat operating demand, site/location, water, prices and maintenance inputs. An opt-in `bunker --gate-evidence-ledger` flag additionally writes a read-only `gate-evidence-ledger.json` projecting all 15 unresolved BG gates with `acceptance_performed: false` and `construction_authorized: false`. An opt-in `bunker --multilevel` variant writes a separate synthetic stacked-level resource export with per-level, lift-shaft, egress-stair and vertical-transport quantities; it is Silo-inspired fiction, not a habitable design or construction release. These are not order quantities, total project energy, an excavation/structural design, or an executable construction schedule. All 15 human gates remain unresolved. See [BUNKER-01 planning](docs/bunker-planning.md).

## v0.5.0 deterministic trade studies and interchange

All 32 CLI subcommands work from a source checkout, and 29 work from an installed wheel (`analyze` supports all five `--case` modes, `site` has both `screen` and `adapt` modes, `bunker` supports `--multilevel` and `--gate-evidence-ledger`, and `compare-bunker-schedule` compares an archived package graph; `fab-readiness`, `build-explorer`, and `portfolio-summary` require a source checkout and fail closed with exit `2` in a wheel). The v0.5.0 and settlement additions write only ignored `builds/` outputs (or explicitly requested `--out` paths) and return `SIMULATED_UNREVIEWED` / `simulation_only` results; threshold findings and unresolved gates do not constitute acceptance, physical validation, construction, procurement, or operational release.

- **`oce physics`** evaluates transparent track/soil, bearing, infinite-slope, buoyancy, concrete-maturity, and weather-derating screens. These are simplified arithmetic models, not finite-element/CFD analysis, concrete acceptance, or an equipment rating. Output: `builds/physics/result.json`. See [multi-physics and CAD](docs/multiphysics-and-cad.md).
- **`oce export-cad`** writes `scene.obj`, `scene.mtl`, `blender_scene.py`, `ctl01_bunker_physics.xml` (MuJoCo MJCF), `scene.scad`, `scene_freecad.py`, and their `result.json` manifest under `builds/cad/`. Geometry is generated natively without importing Blender, FreeCAD, OpenSCAD, MuJoCo, or a CAD kernel. Running those applications is a separate manual opt-in; generated geometry and scripts are not released manufacturing CAD or physical simulation evidence. See [external tools](docs/cad-external-tools.md).
- **`oce powertrain`** compares LFP battery, solar-hydrogen PEMFC/H2-ICE, diesel, and gasoline paths using interval energy/mass ledgers, cold derating, curtailment, water/CHP, fuel logistics, noise/exhaust indicators, and allocated versus one-time costs. It does not design an electrical/hydrogen system, establish ventilation or safe entry, or authorize equipment operation. Output: `builds/powertrain/result.json`. See [powertrain microgrid](docs/powertrain-microgrid.md).
- **`oce site --mode screen`** compares anonymous candidate parcels; **`--mode adapt`** derives concept adaptations and signed cost/schedule deltas for one anonymous existing site. Inputs fail closed on GPS/GNSS, latitude/longitude, geohashes, addresses, assessor/APN/parcel identifiers, and similar real-location data. Use only anonymous labels and local relative metres. Outputs under `builds/geohazard/{screen,adapt}/` omit raw feature vertices, retain no location data, make no purchase/permit decision, and leave all human gates unresolved. See [rural geohazards and privacy](docs/geohazard-rural.md).
- **`oce economics`** compares DIY, rental, and hybrid pathways across tooling, fabrication, labor, wear, rental proration, energy, and selected site adaptations, with break-even operating hours. Every amount is synthetic and unquoted; results are not supplier prices or procurement authorization. Output: `builds/economics/result.json`. See [fabrication economics](docs/fabrication-economics.md).
- **`oce operating-cycles`** repeats the synthetic `operating-handoff` day cycle over a bounded 1-30 day window (`--days`, default 7), writing per-day recurring energy rows, per-work-package totals, cumulative operating energy strictly separate from one-time BUNKER-01 construction energy, and a rollup showing all 15 `BG-*` human gates remain UNRESOLVED. Output: `builds/operating-cycles/result.json`. See [BUNKER-01 planning](docs/bunker-planning.md).
- **`oce agriculture-support`** maps the shared OCE role-class vocabulary (`human`, `wheeled-concept`, `tracked-concept`, `humanoid-concept`) to synthetic farm task windows with `simulation_only: true`, `physical_operation_authorized: false`, and `agronomic_claim_allowed: false`. It joins no farm energy ledger, adds no construction energy, and keeps all 15 `BG-*` human gates UNRESOLVED. Output: `builds/agriculture-support/result.json`. See [agriculture-support](docs/agriculture-support.md).
- **`oce settlement`** builds the synthetic `settlement-001` fabrication-bay and fleet daily-demand rollup (`builds/settlement-001/result.json`) and emits the canonical `settlement-contribution/1` ledger (`examples/settlement-001/contribution.json`) linking recurring operating energy, yard geofence, agriculture-support windows, unresolved `BG-001`–`BG-015` gates, and humanoid/drone/machinery part-fabrication declarations with `constructionBlocked=true`, `nonHabitable=true`, and `sustainability: not_assessed`. See [settlement-001](docs/settlement-001.md).
- **`oce fab-schedule`** deterministically schedules daily synthetic `fabrication_bay_time` and `equipment_maintenance` workshop slots across requesting zones (`life-support`, `robotics-bay`, `drone-ops`, `farm`, plus subsurface fleet/dust-mitigation maintenance) for all 7 `settlement-002` sites, emitting `examples/settlement-002/fab-schedule.json` (`open-construction-equipment/fabrication-bay-schedule/1`, `simulation_only=true`, `fabricationRelease=false`, `BG-001`–`BG-015` UNRESOLVED). See [settlement-002](docs/settlement-002.md).
- **`oce settlement-multisite`** builds the synthetic 7-site `settlement-002` fabrication-yard rollup (`builds/settlement-002/result.json`) and emits the canonical `settlement-contribution/2` ledger (`examples/settlement-002/contribution.json`) integrating the derived `settlement-001` Earth baseline with `fab-schedule.json`, compact indoor workshop envelopes, lunar/Martian dust-mitigation notes, uncrewed `satellite-platform` inapplicability, and `sustainability: not_assessed`. See [settlement-002](docs/settlement-002.md).
- **`oce fab-readiness`** audits `ctl01_concept` (`R0`), `bunker01_concept` (`R0`), and `cad_scene_obj` (`R1` watertight positive-volume Wavefront mesh exceeding a `220×220×250 mm` bed) purely with Python stdlib, marking all three `non_printable_full_scale_concept` with `slicing_applicable=false`, lifecycle gates `G0`–`G7` `not_met`, and `BG-001`–`BG-015` `UNRESOLVED`, verified against [`examples/fabrication-readiness/readiness.json`](examples/fabrication-readiness/readiness.json). Requires a source checkout with `CERN-OHL-S-2.0` `.scad` files and fails closed (exit `2`) when those files are absent (such as inside an installed `Apache-2.0` wheel). See [fabrication readiness](docs/fabrication-readiness.md).
- **`oce implement-matrix` & `oce emit-settlement-003`** emit the `settlement-003` CTL-01 `R0` concept implement matrix ([`examples/settlement-003/implement-matrix.json`](examples/settlement-003/implement-matrix.json), mapping 7 concept attachments to 6 rural-Florida farm tasks and real `BUNKER-01` WBS items) and canonical `operations-contribution/1` ledger ([`examples/settlement-003/operations-contribution.json`](examples/settlement-003/operations-contribution.json), Earth/Florida `construction_equipment`, `settlement-002`-derived `fabrication_bay` weekly capacities, `S2_human_in_loop` maintenance tasks, `longevity_links: []`, `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, and `sustainability: not_assessed`). See [settlement-003](docs/settlement-003.md).
- **`oce cap-inc-fab-plan` & `oce emit-settlement-004`** emit the `settlement-004` workshop queue plan ([`examples/settlement-004/cap-inc-fab-plan.json`](examples/settlement-004/cap-inc-fab-plan.json), coupling OCE `fabrication_bay` weekly capacities plus a compact `14 h/wk` `deep-space-ship` zero-g additive/small-bench allowance with NO heavy welding or earthmoving against `humanoid-robotics` `CAP-INC-01..06` `373 h`, `open-perfusion-rig` `0.82 h/wk` `syringe_carriage`, and `follow-me-drone-agent` printable bench/mount spares) and canonical `operations-contribution/2` ledger ([`examples/settlement-004/operations-contribution.json`](examples/settlement-004/operations-contribution.json), `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, `sustainability: not_assessed`, `physical_flight_ready=false`, `habitability_assessed=false`). See [settlement-004](docs/settlement-004.md).
- **`oce emit-settlement-005` & `oce cap-inc-fab-plan-v2`** emit the `settlement-005` canonical `operations-contribution/3` ledger ([`examples/settlement-005/operations-contribution.json`](examples/settlement-005/operations-contribution.json)) validated against the 14-repository `settlement_005_contract.py` and `examples/settlement-005/scenario.json`, and the Phase 4.1 unified post-allocation workshop queue plan ([`examples/settlement-005/cap-inc-fab-plan-v2.json`](examples/settlement-005/cap-inc-fab-plan-v2.json)) driving recurring `fabrication_bay` baselines directly from vendored Phase-3 [`examples/settlement-005/allocation/task-assignments.csv`](examples/settlement-005/allocation/task-assignments.csv) (`48.152354 h/wk` comparative sum), unifying `WO-DRN-001` (`3.5 h/wk`) with `follow-me-drone-agent` (`3.019618 h/wk` recurring envelope / `0.480382 h/wk` headroom; duty-scaled `3.019618` Earth / `2.588244` FL / `1.509809` Sky; separately tracking the `6.569722 h/kit` setup-inclusive 4-part CAD commissioning kit), dropping retired `open-perfusion-rig` (`WO-LS-001` restored to full `5.25 h/wk`), and updating active `CAP-INC-01/02/03/05` (`301 h` 7-site roadmap, `+45 h` optional `deep-space-ship` = `346 h`; retired `CAP-INC-04` and `CAP-INC-06` dropped), preserving `R0` concept boundaries, `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, `sustainability: not_assessed`, `physical_flight_ready=false`, and `habitability_assessed=false`. See [settlement-005](docs/settlement-005.md) and [settlement-005 CAP-INC fab plan v2](docs/settlement-005-cap-inc-fab-plan.md).
- **`oce emit-settlement-006` & `oce workshop-gantt-v1`** emit the `settlement-006` canonical `operations-contribution/4` ledger ([`examples/settlement-006/operations-contribution.json`](examples/settlement-006/operations-contribution.json)) validated against `settlement_006_contract.py`, and the slot-resolved post-allocation workshop Gantt, daily electrical/thermal load profile, Florida `15:00–19:00` storm-window avoidance check, and CTL-01 charger/energy reconciliation ([`examples/settlement-006/workshop-gantt-and-power-profile.json`](examples/settlement-006/workshop-gantt-and-power-profile.json)) driven from vendored Hub Phase-3 CSVs under `examples/settlement-006/hub/`, keeping `R0` boundaries, `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, and `sustainability: not_assessed`. See [settlement-006](docs/settlement-006.md) and [settlement-006 workshop Gantt](docs/settlement-006-workshop-gantt.md).
- **`oce emit-settlement-007` & `oce workshop-campaign-bom-v1`** emit the `settlement-007` canonical `operations-contribution/5` ledger ([`examples/settlement-007/operations-contribution.json`](examples/settlement-007/operations-contribution.json)) validated against `settlement_007_contract.py`, and the 13-week (`P1–P2` + `W1..W11`) campaign energy/thermal rollup and honest two-tier BOM ([`examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json`](examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json), keeping Tier-1 quantified `R2` drone filament separate from Tier-2 unquantified `R0` CAP-INC concept parts with `null` mass), preserving `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, and `sustainability: not_assessed`. See [settlement-007](docs/settlement-007.md) and [settlement-007 campaign BOM](docs/settlement-007-campaign-bom.md).

Core runtime remains `dependencies = []`. Optional extras `cad` (`cadquery`), `physics` (`mujoco`), and `schema` (`jsonschema`) support only local inspection/validation experiments. They are not needed to build, install, run any CLI command, or pass offline tests; `tools/check_all.py` never installs or executes them. Blender, OpenSCAD, and FreeCAD remain separate optional applications.

## Repository guide

- [`src/open_construction_equipment/`](src/open_construction_equipment/) — strict config loaders, geometry, A*, pure pursuit, supervisor, kinematic simulator, mission, maintenance, BOM, deterministic engineering (`engineering.py`, `engineering_cases.py`), BUNKER-01 planning, multi-physics, CAD/interchange, microgrid, privacy-safe geohazard, economics, operations/readiness/`settlement-001`–`settlement-007` ledgers, offline concept explorer (`explorer.py`), validation and CLI modules.
- [`configs/`](configs/ctl01.simulation.json) and [`schemas/`](schemas/) — explicit simulation assumptions and interchange schemas; internal runtime validation needs no schema package.
- [`examples/`](examples/README.md) — synthetic yard, analysis, BUNKER-01 planning, service history, multi-physics, CAD scene, microgrid, anonymous geohazard and lifecycle-economics envelopes only.
- [`firmware/ctl01/`](firmware/ctl01/) — portable non-safety-rated C++17 command-gate reference and host tests.
- [`tests/`](tests/) and [`tools/check_all.py`](tools/check_all.py) — offline unit/integration/CLI tests and unified verification.
- [`docs/`](docs/engineering-status.md) — status, architecture, safety case, algorithms, engineering calculations, maintenance tooling, standards, decisions, plus the offline zero-CDN concept explorer ([`docs/index.html`](docs/index.html), [`docs/data/explorer-bundle.json`](docs/data/explorer-bundle.json)) and acyclic portfolio summary receipt ([`docs/data/portfolio-summary.json`](docs/data/portfolio-summary.json)).
- [`hardware/ctl01/`](hardware/ctl01/README.md) — concept breakdown, interfaces, BOM, hazards and visualization-only OpenSCAD.
- [`manufacturing/ctl01/`](manufacturing/ctl01/README.md) — **unreleased controlled templates**, not permission to fabricate.
- [`maintenance/ctl01/`](maintenance/ctl01/README.md) — **proposed** service planning and procedures, not an OEM manual.
- [`projects/bunker01/`](projects/bunker01/README.md) — **BUNKER-01 concept-only** civilian non-habitable utility enclosure requirements, null site-input register, safety/architecture, human gates, fleet gaps, conceptual BOM and synthetic visualization CAD; host-only synthetic quantity/schedule software is available through `oce bunker`; no construction or entry is authorized.
- [`projects/acms01/`](projects/acms01/README.md) — **ACMS-01 concept-only** automated construction and maintenance system intent, fixed brief, 61-row interface register, 26-row cyber acceptance matrix, evidence/data/incident designs, P-1 bench and two-house P0 plan, review record and `DOES NOT SERVE` compliance verdict; no construction, occupancy or physical autonomy is authorized.

## Lifecycle map

| Phase | Purpose | Exit evidence | Current state |
|---|---|---|---|
| 0. Concept and scope | Establish targets, interfaces, hazards and licensing | Traceable concept baseline; no physical readiness implied | **Current repository phase** |
| 1. Engineering definition | Calculations, supplier selection, drawings and verification plans | Signed design reviews and controlled prerelease artifacts | Not started/released |
| 2. Component and bench verification | Controlled non-operational part/function verification | Calibrated records and reviewed deviations | Not performed |
| 3. Prototype manufacturing | Build only from released instructions by qualified personnel | Traceability and physical inspections | Not authorized |
| 4. Manual machine validation | Progressive protective/manual function validation | Approved plans, measured evidence and signed release | Not authorized |
| 5. Autonomy investigation | Simulation first; separately gated later research | Simulation is not physical validation | **Host reference simulation only** |

A target cannot become “measured,” “reviewed,” or “released” through documentation or passing simulation. See [validation and release](docs/validation-and-release.md).

## Safety and contribution boundaries

Read the [pre-release safety case](docs/safety-case.md), [hazard register](hardware/ctl01/safety/hazard-register.csv), [ADR-0002](docs/decisions/ADR-0002-independent-safety-and-simulation.md), and [contributing guide](CONTRIBUTING.md). Manual controls and independent protection are intended to keep supervisory autonomy out of the sole protective path. A simulation never authorizes energizing hardware, flashing controllers or a field trial. A far-future ROS 2 or real-machine integration would still require the engineering, validated dynamics/perception, independent protection, legal/site and signed-review work described in the new software documents; no deployment instructions are supplied.

## AI-assisted project status

AI coding/research agents have assisted with repository structure, documentation, conceptual registers, visualization, simulation software and host tests. This is transparent assistance, not evidence of engineering competency, human approval, manufacture, inspection or physical testing. Agent-run analyses are not personally performed owner review. No person has reviewed or approved a physical machine design. External standards and publications retain their own copyrights and licenses.

## Licensing

Original software is offered under **Apache-2.0**, original hardware designs under **CERN-OHL-S-2.0**, and original documentation/media under **CC-BY-SA-4.0**, as scoped in [`LICENSE`](LICENSE). Full license texts are under [`LICENSES/`](LICENSES/) and are included with NOTICE in installed wheels under `dist-info/licenses`. Sharing source does not make hardware safe, certified or suitable for any purpose. See [`NOTICE.md`](NOTICE.md).

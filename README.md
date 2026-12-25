<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Open Construction Equipment (OCE)

> **CONCEPT ONLY — NOT READY TO BUILD OR OPERATE.** Open Construction Equipment is a personal hobby and learning project. Nothing here is a validated machine design, fabrication release, certified protective structure, validated safety function, or declaration of standards compliance. Do not fabricate, energize, lift, tow, or operate equipment from this material. All dimensions, capacities, masses, voltages, speeds, intervals, and architecture choices are unvalidated targets or assumptions unless an evidence record explicitly says otherwise. Qualified engineers and technicians must complete the applicable design, risk, manufacturing, inspection, test, and legal review before any physical work.

OCE publishes lifecycle information and host-only learning tools for the **OCE-CTL-01** reference concept: a battery-electric compact track loader with dual electric traction drives, electro-hydraulic lift/tilt, a universal-*style* quick attach interface, manual controls, an independent safety-chain intent, and an autonomy-ready sensing/control boundary. “Style” denotes an interface concept only; attachment interchangeability is unvalidated.

**Software boundary:** every executable is **SIMULATION/CALCULATION-ONLY and host-testable**. There is no real actuation, hardware I/O, controller flashing, deployment mechanism or bypass of the independent protective chain. The Python supervisor and C++ gate are ordinary non-certified reference logic, not safety functions.

**Second reference concept:** [BUNKER-01](projects/bunker01/README.md) is a civilian, non-habitable cut-and-cover utility-enclosure documentation/design baseline. It is not a habitable bunker, storm safe room, protective structure, excavation plan, or construction release. No occupancy, blast/ballistic/CBRN protection, site safety, physical autonomous construction, or code compliance is claimed.

**Third reference concept & unified equipment showroom:** [OCE-MPG-01](hardware/mpg01/README.md) is an open-source modular miniature automated parking garage concept (2-level × 3-bay 2:1 chain-over-sheave hydraulic lift + roller-chain horizontal shuttle puzzle grid, plus 2-car stacker, 4-level chain tower, and all-chain mechanical comparison variants) backed by the `AN-MPG-001A` v2 mechanics/hydraulics/5-way lift/shuttle/drop-latch/foundation/batch-fab screen (`oce mpg-analyze` / `oce analyze --case mpg001`, [AN-MPG-001A](hardware/mpg01/analysis/AN-MPG-001A-mechanics-hydraulics-chain.md)). All 27 cataloged open-source equipment items (14 OCE + 5 Tier A ACMS + 8 Wave 32 deep-excavation/quarry/underground-mining concept machines), 10 shared materials, 17 canonical shop tooling items, 26 interchangeable parts, synthetic fabrication/assembly/cost estimates, 38 space/time application profiles, 3 engineering planners (Fabrication Stock Cut-List, 5-Stage Assembly DAG, 1/5/10-Year Preventive Wear Schedule), multi-equipment kit consolidation planner (`oce catalog --kit ...`), and ground-rooted 3D showroom primitives live in [`hardware/catalog/equipment-database.json`](hardware/catalog/equipment-database.json), inspected offline via the zero-CDN WebGL + 2D-fallback 3D Showroom in [`docs/index.html`](docs/index.html) or exported as a 15-artifact interchange & CAM bundle (Wavefront OBJ/MTL, car-free mm ASCII STL + Kiri:Moto CAM manifest + 4 real CAM/flat-pattern files `cam_scale_mockup_mm.stl`, `cam_uhmwpe_guide_rail_mm.stl`, `cam_plate_flat_patterns.svg`, `cam_plate_flat_patterns.dxf`, linear-PBR animated glTF 2.0 `.gltf`, OpenSCAD, Blender 4.x Python, FreeCAD Python, and playable Godot 4 project `project.godot`, `showroom_camera.gd`, `showroom_godot.tscn`) via `oce showroom-export`. Scope is engineering research and theoretical creation only (no commercial distribution, insurance, or political deployment framing).

**Fourth reference concept (ACMS-01 consolidation):** [`projects/acms01/`](projects/acms01/README.md) consolidates the concept-only ACMS-01 automated construction, supply-chain, and maintenance corpus (`0 / 12` gates signed, compliance verdict **`DOES NOT SERVE`** across `2 MET / 18 PARTLY / 8 NOT MET`), paired with three zero-CDN offline HTML studios: [`docs/acms-supply-equipment.html`](docs/acms-supply-equipment.html) (`oce acms-supply`), [`docs/acms-engineering.html`](docs/acms-engineering.html) (`oce acms-engineering`), and [`docs/acms-workcell.html`](docs/acms-workcell.html) (`oce acms-workcell`).

**ACMS-V2 & Multi-Scale Bunker / Mining trade studies:** `oce acms-v2` ([`docs/acms-v2-machines.html`](docs/acms-v2-machines.html)) models the four ACMS-V2 Super-Machine platforms (`M-EARTH`, `M-PRESS`, `M-SET`, `M-SERVE`) and Proof Rigs 0–5, while `oce bunker-mining` ([guide](docs/bunker-mining-guide.md), [`docs/bunker-mining-studio.html`](docs/bunker-mining-studio.html)) models multi-scale bunkers (`12`–`600 m²`), deep-reach excavation (`OCE-EXC-DEEP-01`), surface quarry and compact underground mining fleets, USGS-indexed synthetic material prices, mass-conserving excavated spoil economics, and dispersed rural logistics while keeping legacy [BUNKER-01](projects/bunker01/README.md) strictly untouched and non-habitable. All outputs remain `SIMULATED_UNREVIEWED` / `CONCEPT ONLY` with zero supplier quotes or construction/occupancy authority.

## Material to mansion and shipbuilding

Open the [offline equipment planner](docs/build-plan.html) in a browser or run `oce build-plan`. Choose a non-habitable utility bunker, multistory mansion, steel superyacht or cruise ship. Select a task to inspect the machines, materials, proposed feedback and human reviews. Exclude a machine to trace the work that depends on it.

The first equipment issue is **excavator reach**. The existing synthetic enclosure needs a 3.65 m cut. The `OCE-EXC-01` placeholder lists about 2.5 m. Its one nominal pack also falls 50 kWh short of the modeled excavation energy. The [excavator concept study](hardware/exc01/README.md) identifies the missing design evidence. The [planner guide](docs/build-plan.md) explains ground and shipyard comparisons, the optional humanoid console and how to interpret the partial costs. These AI-assisted studies have no physical release.

[Compare excavation fleets](docs/build-plan.html#earthworks) or run `oce build-plan --earthworks --haulers 3`. See how skip volume, spoil density and return time change the number of haulers needed. Select a missing receipt to see which loads remain unconfirmed. The [earthworks study](docs/earthworks.md) documents the machine references, simulated timing and extra catalog cost. The [hauler design study](hardware/haul01/README.md) identifies sourcing and fabrication gaps.

[Explore reach and single-charge limits](docs/build-plan.html#excavator). Change which side of the cut faces the excavator and test energy budgets for the excavator and each hauler. The [range and energy guide](docs/excavator.md) explains how to check an anonymous synthetic working-range chart. The [fleet comparison](docs/earthworks.md#one-charge-for-the-fleet) compares the number of haulers needed for energy and loading throughput.

[Check excavator motion and hauler clearance](docs/build-plan.html#excavator-cycle). The two arm fixtures share the same work geometry. The extended lift crosses the far wall between reachable poses and holds the simulated dig. The [cycle guide](docs/excavator-cycle.md) gives the fixtures, the checks and the equipment evidence still needed.

[Compare loaded arm and track support](docs/build-plan.html#excavator-load). The same modeled arm path clears with damp loam and holds with the heavier wet-gravel case. The [load guide](docs/excavator-load.md) explains the cylinder pressure, track reactions and ground-review gaps.

[Replay autonomous excavation handoffs](docs/build-plan.html#earthwork-mission) to see how the excavator, assigned hauler and destination match each load. A missing return can keep a hauler reserved even after the destination accepted its material. The [mission guide](docs/earthwork-mission.md) explains the fault cases, exact energy cutoffs and downstream concrete hold.

[Compare bunker support and dewatering](docs/build-plan.html#temporary-works). The [temporary works study](docs/temporary-works.md) adds depth stages, support and discharge checks, and a standby pump power comparison to the excavator and hauler replay.

[Compare renting and buying the bunker excavation fleet](docs/build-plan.html#earthwork-costs). The [cash comparison](docs/earthwork-costs.md) uses staged missions, checks full haul and return completion, and prices machine hire or purchase, staff and power across repeated cuts.

[Follow screened spoil back into the enclosure project](docs/build-plan.html#backfill). The [backfill study](docs/backfill.md) balances dry solids and supplemental fill, compares narrow and wide compactor access, and holds the next lift on missing or failed tests.

[Open the mansion ground replay](docs/build-plan.html#ground-monitor) to trace geophysical survey, borings, laboratory records and groundwater observations. The [mansion guide](docs/mansion-ground.md) shows how repeated survey readings and uncertainty can hold the next storey.

[Compare profile saws and storey kits](docs/build-plan.html#frame-shop). The [steel frame study](docs/frame-shop.md) links mill receipts to cut stock, member inspections, delivery and the next ground and connection review.

[Compare shipyard block schedules](docs/build-plan.html#hull-blocks) for the yacht and cruise ship. Follow steel and outfit lots into individual blocks, compare panel-bay capacity and inspect why a block or seam is held. The [shipyard guide](docs/shipyard-blocks.md) describes equipment, material records and the `--block-plan` fixture.

[Follow plate sheets to hull blocks](docs/build-plan.html#plate-shop). The [plate shop study](docs/plate-shop.md) tracks shared sheet cuts, inspected blanks and rejected pieces, and compares adding a cutter or a panel bay.

[Check dock transporter and gantry loads](docs/build-plan.html#dock-handling). Individual hoists and bridge ends can reach their limits under a block that fits the combined crane mass input. The same [dock handling replay](docs/dock-handling.md) keeps a berth assigned until both setdown and gantry clearance are confirmed.

[Check float-out and quay handoff](docs/build-plan.html#float-out). The [float-out study](docs/float-out.md) follows the block weight into dock support loads, ballast, initial stability and exit clearance. The reference and held cases use separate afloat and quay receipts.

[Fit accommodation modules at the outfitting quay](docs/build-plan.html#quay-outfit). The [quay outfitting study](docs/quay-outfit.md) links float-out weight and tanks to shore module manufacturing, crane and 90-degree corridor clearances, transient under-keel margins and step-by-step crane, carrier and seating custody.

[Follow steel from source through receiving](docs/build-plan.html#steel-receipts). The planner compares ore and scrap, tracks rebar, sections and plate as separate orders, and passes matched steel lot arrival times into the shipyard replay. The [steel-flow guide](docs/steel-flow.md) explains the material balance and synthetic costs.

[Follow concrete from stock to placement](docs/build-plan.html#concrete-work) for the bunker and mansion. Compare mixer counts, track ingredient lots and inspect how missing arrival or placement records and rejected quality reviews hold downstream work. The [concrete guide](docs/concrete-flow.md) lists sourcing and equipment by stage.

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
oce build-plan --project bunker
oce maintenance
oce maintenance --platform mpg01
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
oce catalog
oce catalog --kit OCE-CTL-01*1 OCE-MPG-01:APP-MPG-COMPACT-2L3B*2
oce mpg-analyze
oce mpg-sim --scenario dining-rush
oce mpg-detail
oce mpg-bench
oce mpg-electrical
oce mpg-frame
oce mpg-lift-sync
oce mpg-safety-case
oce mpg-foundation
oce analyze --case mpg001
oce analyze --case brk001
oce acms-hardware --machine all
oce showroom-export
oce showroom-export --equipment OCE-MPG-01 --application APP-MPG-TOWER-4L2B
oce build-explorer --check
oce portfolio-summary --check
oce acms-check --json
oce acms-engineering --check
oce acms-workcell --check
oce acms-supply --check
oce acms-v2 --check
oce bunker-mining --check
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
PYTHONPATH=src python3 -m open_construction_equipment acms-check --json
PYTHONPATH=src python3 -m open_construction_equipment acms-engineering --check
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --check
PYTHONPATH=src python3 -m open_construction_equipment acms-supply --check
PYTHONPATH=src python3 -m open_construction_equipment acms-v2 --check
PYTHONPATH=src python3 -m open_construction_equipment bunker-mining --check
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

`oce analyze` runs nine deterministic, unreviewed OCE-CTL-01 concept calculations on explicitly synthetic SI inputs (`--case lc001` default `AN-LC-001A`, plus `lc002`/`AN-LC-002A`, `lc003`/`AN-LC-003A`, `hydraulic`/`AN-HYD-001A`, `electrical-thermal`/`AN-ELC-001A`, and four analytical TBD sizing screens: `brk001`/`AN-BRK-001A`, `str001`/`AN-STR-001A`, `hyd002`/`AN-HYD-002A`, `thm001`/`AN-THM-001A`, while keeping all 10 `hardware/ctl01/design-inputs.json` physical-release rows `TBD`), plus `--case mpg001` as a byte- and text-identical alias for standalone `oce mpg-analyze` (`AN-MPG-001A` v2: AISC E3 inelastic column buckling, 2:1 chain-over-sheave reeved hydraulic baseline vs. 1:1 direct-acting hydraulic, ANSI-80 roller-chain hoist, wire-rope winch, and self-locking trapezoidal screw jack, 3-bay shared-HPU interlock/thermal screen, horizontal shuttle kinematics & UHMWPE `PV` tribology, pallet/header `L/360` deflection, `LC-MPG-007` drop-latch arrest, `LC-MPG-008` foundation bearing/overturning, and 1/10/100-unit shop-floor batch amortization). Standalone `oce acms-hardware` additionally runs deterministic SI mechanics/kinematics/safety screens (`AN-APR/ABT/ACR/AM2/ARA-001A`) across the 5 Tier A ACMS 12-file hardware packages under `hardware/acms-*/`. Default `oce analyze` writes deterministic `builds/analysis/lc001/result.json` (total mass 2020 kg, resultant x 0.144059405940594 m). Acceptance remains `NOT_ASSESSED` and all load cases remain `TBD`: these are neither stability ratings nor capacity or protection specifications. See [engineering calculations](docs/engineering-calculations.md) and [`AN-MPG-001A`](hardware/mpg01/analysis/AN-MPG-001A-mechanics-hydraulics-chain.md).

Run `oce mpg-bench` to inspect the [MPG-01 proof bench](hardware/mpg01/analysis/AN-MPG-004A-chain-fatigue-and-proof-bench.md#2-reproduction). Open `builds/analysis/mpg-bench/report.html` offline to search runs, compare readings with their limits and see which records are missing. The bundled example exercises the analyzer with synthetic data. All physical acceptance and release decisions remain open.

**Offline Concept Explorer, Native WebGL 3D Showroom, Sibling Offline Studios & Portfolio Summary Receipt:** [`docs/index.html`](docs/index.html) is a deterministic, zero-CDN, pure-ASCII offline static explorer with SHA-256-pinned CSP generated from [`docs/data/explorer-bundle.json`](docs/data/explorer-bundle.json) (`schema_version: 1.10.0`, with 11 keyboard-navigable tabs including `MPG-01 Puzzle, Safety & Detail` covering `AN-MPG-002A`..`018A`, all 18 pure-ASCII engineering drawings `DWG-MPG-01`..`18`, and interactive `CLIENT_PREVIEW_UNREVIEWED` sensitivity/fault-tree/foundation/HIL explorers, plus `ACMS-01 System, Supply & Fleet`, a native zero-CDN WebGL 1/2 3D showroom with automatic 2D-canvas fallback across 27 cataloged equipment units, shared-part highlighting, interactive Multi-Equipment Fleet/Kit Consolidation Planner, in-browser OBJ/STL/glTF/OpenSCAD export, persistent `SIMULATED_UNREVIEWED` / `CONCEPT ONLY` banners, and browser-local `CLIENT_PREVIEW_UNREVIEWED` sensitivity sliders). Sibling offline studios under `docs/` cover ACMS-01 supply/materials/equipment ([`docs/acms-supply-equipment.html`](docs/acms-supply-equipment.html)), OCE-CTL-01 <-> ACMS-01 engineering alignment/safety/pinch verification ([`docs/acms-engineering.html`](docs/acms-engineering.html)), Study 1–2 workcell/room replays ([`docs/acms-workcell.html`](docs/acms-workcell.html)), ACMS-V2 Super-Machines & Proof Rigs 0–5 ([`docs/acms-v2-machines.html`](docs/acms-v2-machines.html)), and Wave 32 Multi-Scale Bunker & Mining trade studies ([`docs/bunker-mining-studio.html`](docs/bunker-mining-studio.html)). [`docs/data/portfolio-summary.json`](docs/data/portfolio-summary.json) is a compact, acyclic SHA-256 receipt (`schema_version: 1.0.0`) summarizing repository invariants (`dependencies=[]`, `0` `.scad` in `src/` or wheel, `55` tracked OpenSCAD sources, `27` equipment items, `38` application profiles, unresolved `G0`–`G7` and `BG-001`–`BG-015` gates) and pinning committed source/explorer artifacts. All 8 source-only commands (`fab-readiness`, `mpg-safety-case`, `build-explorer`, `portfolio-summary`, `acms-check`, `acms-engineering`, `acms-workcell`, `acms-supply`) require a full source checkout and fail closed with exit `2` in a wheel install (as do `acms-v2 --studio/--check` and `bunker-mining --studio/--check`).

`oce bunker` runs blocked BUNKER-01 synthetic quantity/dependency/energy arithmetic and writes deterministic `builds/bunker01/result.json`, `construction-energy.json`, `component-manifest.json`, `construction-resources.json` plus `schedule.svg`. The default geometric excavation is 109.5 m³, gross concrete is 17.6625 m³, relative duration is 472 h, and the eight-assumption energy subtotal is 246 kWh. The [component-manifest schema](schemas/bunker-component-manifest.schema.json) describes the fourth output: 30 component identities (22 work packages and eight fleet entries), with 15 null unknown-energy IDs and no failure rates, repair times or spares quantities. The [construction-resource schema](schemas/bunker-construction-resource.schema.json) describes the fifth output: exact quantity and construction-energy payloads, existing synthetic geometry/soil/waste inputs, and their shared parsed-plan revision fingerprint. Its one-time construction scope excludes habitat operating demand, site/location, water, prices and maintenance inputs. An opt-in `bunker --gate-evidence-ledger` flag additionally writes a read-only `gate-evidence-ledger.json` projecting all 15 unresolved BG gates with `acceptance_performed: false` and `construction_authorized: false`. An opt-in `bunker --multilevel` variant writes a separate synthetic stacked-level resource export with per-level, lift-shaft, egress-stair and vertical-transport quantities; it is Silo-inspired fiction, not a habitable design or construction release. These are not order quantities, total project energy, an excavation/structural design, or an executable construction schedule. All 15 human gates remain unresolved. See [BUNKER-01 planning](docs/bunker-planning.md).

## v0.5.0 deterministic trade studies and interchange

All 61 CLI subcommands work from a source checkout, and 53 have installed-wheel modes (`analyze` supports all nine `OCE-CTL-01` `--case` modes plus `--case mpg001`, `acms-hardware` runs deterministic SI screens across the 5 Tier A ACMS hardware packages, `acms-v2` runs ACMS-V2 platform/compiler/rig analysis in a wheel while `--studio/--check` require a source checkout, `bunker-mining` runs multi-scale bunker/mining JSON & `DWG-BM-01..06` SVG generation in a wheel while `--studio/--check` require a source checkout, `catalog` supports `--kit` multi-equipment fleet consolidation with 3 engineering planners, `showroom-export` emits 15 deterministic 3D interchange & CAM artifacts including Wavefront OBJ/MTL, car-free mm ASCII STL + Kiri:Moto CAM manifest + 4 real CAM/flat-pattern files, linear-PBR animated glTF 2.0 `.gltf`, OpenSCAD, Blender 4.x, FreeCAD, and playable Godot 4 scenes, `site` has both `screen` and `adapt` modes, `bunker` supports `--multilevel` and `--gate-evidence-ledger`, and `compare-bunker-schedule` compares an archived package graph; the 8 source-only commands `fab-readiness`, `mpg-safety-case`, `build-explorer`, `portfolio-summary`, `acms-check`, `acms-engineering`, `acms-workcell`, and `acms-supply` require a source checkout and fail closed with exit `2` in a wheel). The v0.5.0 and settlement additions write only ignored `builds/` outputs (or explicitly requested `--out` paths) and return `SIMULATED_UNREVIEWED` / `simulation_only` results; threshold findings and unresolved gates do not constitute acceptance, physical validation, construction, procurement, or operational release.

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
- **`oce fab-readiness`** audits 28 concept assets purely with Python stdlib — `ctl01_concept` (`R0`), `bunker01_concept` (`R0`), `mpg01_concept` (`R0`, `8930×5500×4400 mm` outer envelope), the five Tier A ACMS hardware OpenSCAD packages (`R0`), the 14 ACMS-V2 platform/rig/cell/bootstrap OpenSCAD packages (`R0`), the four Wave 32 deep-excavation/quarry/underground-mining/multi-scale-bunker OpenSCAD packages (`R0`), `cad_scene_obj` (`R1` watertight positive-volume Wavefront mesh), and `showroom_obj` (`R1` collective 27-item showroom Wavefront mesh, `216.202395 m³` across `537` connected components, all bodies exceeding a `220×220×250 mm` bed) — marking all 28 `non_printable_full_scale_concept` with `slicing_applicable=false`, lifecycle gates `G0`–`G7` `not_met`, and `BG-001`–`BG-015` `UNRESOLVED`, verified against [`examples/fabrication-readiness/readiness.json`](examples/fabrication-readiness/readiness.json). Requires a source checkout with `CERN-OHL-S-2.0` `.scad` files and fails closed (exit `2`) when those files are absent (such as inside an installed `Apache-2.0` wheel). See [fabrication readiness](docs/fabrication-readiness.md).
- **`oce catalog`, `oce mpg-analyze` (`oce analyze --case mpg001`), `oce mpg-sim`..`mpg-interlock-reliability`, `oce mpg-safety-case`, & `oce showroom-export`** manage the unified 27-equipment open hardware database ([`hardware/catalog/equipment-database.json`](hardware/catalog/equipment-database.json), 14 OCE + 5 Tier A ACMS + 8 Wave 32 deep-excavation/quarry/underground-mining concept machines), 26 interchangeable shared parts, 10 materials, 17 shop tooling items, 38 application profiles, Multi-Equipment Fleet/Kit Consolidation Planner (`--kit`) with Cut-List, 5-Stage Assembly DAG, and per-equipment 1/5/10-Year Wear Schedule planners, `OCE-MPG-01` miniature parking garage analyses (`AN-MPG-001A`..`AN-MPG-019A` and `DWG-MPG-01..19` spanning mechanics/hydraulics/5-way lift, puzzle/interlock/thermal/MJCF simulation, connections/FMEA, chain fatigue & 37-run proof bench, electrical/VFD/light-curtain, 2D portal frame & 3D C-box space frame, dual-cylinder hydraulic sync & transients/acoustics, erection/climate/modal/fatigue, stochastic dispatch/queue, fire/corrosion/embodied carbon, vehicle ergonomics, blackout/LFP/PV/EV charging, dual-channel Interlock v2 Python/C++17 HIL & CTMC reliability, foundation punching/anchors, and source-checkout-only formal Boolean FTA + model-checking safety case `NOT_CERTIFIED_PL_SIL_TBD`), and deterministic 15-artifact collective or individual 3D showroom & CAM interchange bundles (`showroom.obj`/`mtl`, car-free mm `showroom.stl`, `kirimoto_cam_manifest.json`, `showroom.gltf`, `showroom.scad`, `showroom_blender.py`, `showroom_freecad.py`, `showroom_godot.tscn`, `project.godot`, `showroom_camera.gd`, `cam_scale_mockup_mm.stl`, `cam_uhmwpe_guide_rail_mm.stl`, `cam_plate_flat_patterns.svg`, `cam_plate_flat_patterns.dxf`). All pricing, wear intervals, electrical protection settings, and fabrication hours are synthetic `SIMULATED_UNREVIEWED` research figures with `commercial_distribution_in_scope: false`.
- **`oce acms-check`, `oce acms-engineering`, `oce acms-workcell`, & `oce acms-supply`** validate the consolidated `projects/acms01/` corpus (`0 / 12` gates signed, verdict `DOES NOT SERVE`), audit live `OCE-CTL-01` / `OCE-MPG-01` / `safety.py` alignment + `ENG-C01..C10` + `T4`/`T10` simulations (`docs/acms-engineering.html`), render Study 1–2 service-bay & room-assembly replays (`docs/acms-workcell.html`), and render Visuals 1–6 supply-chain, USGS regional mineral-belt, `SUP-C01..C03`, metric build-site, `39 + 10` equipment matrix, live `17`-tool/`26`-part bootstrap graph, and 2D envelope comparator (`docs/acms-supply-equipment.html`). All four commands require a source checkout and fail closed with exit `2` in a wheel install.
- **`oce acms-v2`** runs the deterministic ACMS-V2 four-platform (`M-EARTH`, `M-PRESS`, `M-SET`, `M-SERVE`) physics, `V0`–`V4` building compiler, Proof Rigs 0–5, feedstock cells, and fleet-bootstrap suites (wheel-runnable for JSON/drawings; source-checkout-only `--studio` / `--check` for [`docs/acms-v2-machines.html`](docs/acms-v2-machines.html)). All outputs are `AGENT_AUTHORED_UNREVIEWED` / `NOT_ASSESSED` with zero physical validation.
- **`oce bunker-mining`** runs the deterministic Wave 32 multi-scale bunker (`MINI_12M2`, `MEDIUM_100M2`, `MANSION_600M2_1L`, `MANSION_600M2_2L` with code-gated habitable study for medium/mansion scales), deep-excavation (`OCE-EXC-DEEP-01`), surface quarry train, and compact underground mining suite with 6 pure-ASCII blueprints (`DWG-BM-01..06`), 21-item USGS-indexed synthetic material price register, Buy/Rent/DIY TCO, 6 mass-conserving spoil strata with `0–100 km` NRV curves and lawful sale channels, and dispersed rural logistics + honest unincorporated county millage sensitivity with fail-closed `reject_private_location_data()` (wheel-runnable for JSON/SVGs; source-checkout-only `--studio` / `--check` for [`docs/bunker-mining-studio.html`](docs/bunker-mining-studio.html); see [bunker-mining guide](docs/bunker-mining-guide.md)). Legacy `projects/bunker01/` and default `oce bunker` outputs remain untouched and non-habitable; all outputs are `SIMULATED_UNREVIEWED` with `quotesObtained: false` and `occupancyAuthorized: false`.
- **`oce implement-matrix` & `oce emit-settlement-003`** emit the `settlement-003` CTL-01 `R0` concept implement matrix ([`examples/settlement-003/implement-matrix.json`](examples/settlement-003/implement-matrix.json), mapping 7 concept attachments to 6 rural-Florida farm tasks and real `BUNKER-01` WBS items) and canonical `operations-contribution/1` ledger ([`examples/settlement-003/operations-contribution.json`](examples/settlement-003/operations-contribution.json), Earth/Florida `construction_equipment`, `settlement-002`-derived `fabrication_bay` weekly capacities, `S2_human_in_loop` maintenance tasks, `longevity_links: []`, `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, and `sustainability: not_assessed`). See [settlement-003](docs/settlement-003.md).
- **`oce cap-inc-fab-plan` & `oce emit-settlement-004`** emit the `settlement-004` workshop queue plan ([`examples/settlement-004/cap-inc-fab-plan.json`](examples/settlement-004/cap-inc-fab-plan.json), coupling OCE `fabrication_bay` weekly capacities plus a compact `14 h/wk` `deep-space-ship` zero-g additive/small-bench allowance with NO heavy welding or earthmoving against `humanoid-robotics` `CAP-INC-01..06` `373 h`, `open-perfusion-rig` `0.82 h/wk` `syringe_carriage`, and `follow-me-drone-agent` printable bench/mount spares) and canonical `operations-contribution/2` ledger ([`examples/settlement-004/operations-contribution.json`](examples/settlement-004/operations-contribution.json), `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, `sustainability: not_assessed`, `physical_flight_ready=false`, `habitability_assessed=false`). See [settlement-004](docs/settlement-004.md).
- **`oce emit-settlement-005` & `oce cap-inc-fab-plan-v2`** emit the `settlement-005` canonical `operations-contribution/3` ledger ([`examples/settlement-005/operations-contribution.json`](examples/settlement-005/operations-contribution.json)) validated against the 14-repository `settlement_005_contract.py` and `examples/settlement-005/scenario.json`, and the Phase 4.1 unified post-allocation workshop queue plan ([`examples/settlement-005/cap-inc-fab-plan-v2.json`](examples/settlement-005/cap-inc-fab-plan-v2.json)) driving recurring `fabrication_bay` baselines directly from vendored Phase-3 [`examples/settlement-005/allocation/task-assignments.csv`](examples/settlement-005/allocation/task-assignments.csv) (`48.152354 h/wk` comparative sum), unifying `WO-DRN-001` (`3.5 h/wk`) with `follow-me-drone-agent` (`3.019618 h/wk` recurring envelope / `0.480382 h/wk` headroom; duty-scaled `3.019618` Earth / `2.588244` FL / `1.509809` Sky; separately tracking the `6.569722 h/kit` setup-inclusive 4-part CAD commissioning kit), dropping retired `open-perfusion-rig` (`WO-LS-001` restored to full `5.25 h/wk`), and updating active `CAP-INC-01/02/03/05` (`301 h` 7-site roadmap, `+45 h` optional `deep-space-ship` = `346 h`; retired `CAP-INC-04` and `CAP-INC-06` dropped), preserving `R0` concept boundaries, `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, `sustainability: not_assessed`, `physical_flight_ready=false`, and `habitability_assessed=false`. See [settlement-005](docs/settlement-005.md) and [settlement-005 CAP-INC fab plan v2](docs/settlement-005-cap-inc-fab-plan.md).
- **`oce emit-settlement-006` & `oce workshop-gantt-v1`** emit the `settlement-006` canonical `operations-contribution/4` ledger ([`examples/settlement-006/operations-contribution.json`](examples/settlement-006/operations-contribution.json)) validated against `settlement_006_contract.py`, and the slot-resolved post-allocation workshop Gantt, daily electrical/thermal load profile, Florida `15:00–19:00` storm-window avoidance check, and CTL-01 charger/energy reconciliation ([`examples/settlement-006/workshop-gantt-and-power-profile.json`](examples/settlement-006/workshop-gantt-and-power-profile.json)) driven from vendored Hub Phase-3 CSVs under `examples/settlement-006/hub/`, keeping `R0` boundaries, `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, and `sustainability: not_assessed`. See [settlement-006](docs/settlement-006.md) and [settlement-006 workshop Gantt](docs/settlement-006-workshop-gantt.md).
- **`oce emit-settlement-007` & `oce workshop-campaign-bom-v1`** emit the `settlement-007` canonical `operations-contribution/5` ledger ([`examples/settlement-007/operations-contribution.json`](examples/settlement-007/operations-contribution.json)) validated against `settlement_007_contract.py`, and the 13-week (`P1–P2` + `W1..W11`) campaign energy/thermal rollup and honest two-tier BOM ([`examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json`](examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json), keeping Tier-1 quantified `R2` drone filament separate from Tier-2 unquantified `R0` CAP-INC concept parts with `null` mass), preserving `BG-001`–`BG-015` UNRESOLVED, `G0`–`G7` `not_met`, and `sustainability: not_assessed`. See [settlement-007](docs/settlement-007.md) and [settlement-007 campaign BOM](docs/settlement-007-campaign-bom.md).

Core runtime remains `dependencies = []`. Optional extras `cad` (`cadquery`), `physics` (`mujoco`), and `schema` (`jsonschema`) support only local inspection/validation experiments. They are not needed to build, install, run any CLI command, or pass offline tests; `tools/check_all.py` never installs or executes them. Blender, OpenSCAD, and FreeCAD remain separate optional applications.

## Repository guide

- [`src/open_construction_equipment/`](src/open_construction_equipment/) — strict config loaders, geometry, A*, pure pursuit, supervisor, kinematic simulator, mission, maintenance, BOM, deterministic engineering (`engineering.py`, `engineering_cases.py`, `mpg_mechanics.py`, `equipment_catalog.py`), BUNKER-01 planning, ACMS-01 & ACMS-V2 corpus/alignment/safety/workcell/supply/platform modules (`acms_*.py`), Wave 32 multi-scale bunker & mining modules (`bunker_multiscale.py`, `bunker_mining_*.py`), multi-physics, CAD/interchange, microgrid, privacy-safe geohazard, economics, operations/readiness/`settlement-001`–`settlement-007` ledgers, offline concept explorer (`explorer.py`), validation and CLI modules.
- [`configs/`](configs/ctl01.simulation.json) and [`schemas/`](schemas/) — explicit simulation assumptions and interchange schemas; internal runtime validation needs no schema package.
- [`examples/`](examples/README.md) — synthetic yard, analysis, BUNKER-01 planning, service history, multi-physics, CAD scene, microgrid, anonymous geohazard and lifecycle-economics envelopes only.
- [`firmware/ctl01/`](firmware/ctl01/), [`firmware/acms_v2/`](firmware/acms_v2/), and [`firmware/mpg01/`](firmware/mpg01/README.md) — portable, non-safety-rated C++17 host models and tests.
- [`tests/`](tests/) and [`tools/check_all.py`](tools/check_all.py) — offline unit/integration/CLI tests and unified verification.
- [`docs/`](docs/engineering-status.md) — status, architecture, safety case, algorithms, engineering calculations, maintenance tooling, standards, decisions, ACMS engineering/workcell and Wave 32 [bunker-mining](docs/bunker-mining-guide.md) guides, the offline zero-CDN 11-tab concept explorer (`v1.10.0`: [`docs/index.html`](docs/index.html), [`docs/data/explorer-bundle.json`](docs/data/explorer-bundle.json)), five sibling offline studios ([`docs/acms-supply-equipment.html`](docs/acms-supply-equipment.html), [`docs/acms-engineering.html`](docs/acms-engineering.html), [`docs/acms-workcell.html`](docs/acms-workcell.html), [`docs/acms-v2-machines.html`](docs/acms-v2-machines.html), [`docs/bunker-mining-studio.html`](docs/bunker-mining-studio.html)), and the acyclic portfolio summary receipt ([`docs/data/portfolio-summary.json`](docs/data/portfolio-summary.json)).
- [`hardware/ctl01/`](hardware/ctl01/README.md), [`hardware/mpg01/`](hardware/mpg01/README.md), `hardware/acms-*/`, `hardware/acms-v2-*/`, & `hardware/{oce-exc-deep01,oce-quarry-plant01,oce-mine-underground01,bunker-multiscale}/` — concept-only OCE hardware packages (design inputs, interfaces, BOMs, hazards, safety requirements, load cases, SI analysis specs, and `55` tracked `CERN-OHL-S-2.0` OpenSCAD CAD sources across `hardware/` and `projects/`, `0` in wheels).
- [`manufacturing/ctl01/`](manufacturing/ctl01/README.md) and [`manufacturing/mpg01/`](manufacturing/mpg01/README.md) — **unreleased controlled templates**, not permission to fabricate or erect hardware.
- [`maintenance/ctl01/`](maintenance/ctl01/README.md) and [`maintenance/mpg01/`](maintenance/mpg01/README.md) — proposed service planning and unreleased templates.
- [`projects/bunker01/`](projects/bunker01/README.md) — **BUNKER-01 concept-only** civilian non-habitable utility enclosure requirements, null site-input register, safety/architecture, human gates, fleet gaps, conceptual BOM and synthetic visualization CAD; host-only synthetic quantity/schedule software is available through `oce bunker`; no construction or entry is authorized.
- [`projects/acms01/`](projects/acms01/README.md) — **ACMS-01 concept-only** AI-authored autonomous construction & maintenance research corpus (`BRIEF.md`/`BRIEF.sha256`, 9 deep dives & goal checks, 61-row interface register, 12 unsigned ACMS gates, cost/budget ledgers, Godot viewer, and Study 1–2 CERN-OHL-S-2.0 OpenSCAD models); validated offline via `oce acms-check`, `acms-engineering`, `acms-workcell`, and `acms-supply` (all source-checkout-only). Compliance remains `DOES NOT SERVE`; no physical build or gate sign-off is authorized.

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

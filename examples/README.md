<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic host-only examples

No file contains real site coordinates, bystander data, a physical machine record or operational authorization. Analysis geometry is hypothetical and agent-authored. BUNKER-01 example geometry exactly matches its canonical visualization CAD parameters after mm-to-m conversion; neither is a structural or excavation design. The mission uses dimensionless-site Cartesian coordinates expressed in metres. Service examples explicitly state that no maintenance, event, inspection, measurement or approval occurred.

From the repository root with Python 3.11+:

```sh
# Deterministic obstacle-avoidance demo; writes ignored builds/demo/.
PYTHONPATH=src python3 -m open_construction_equipment simulate

# Complete structured result and explicit report destination.
PYTHONPATH=src python3 -m open_construction_equipment simulate \
  --config configs/ctl01.simulation.json \
  --mission examples/missions/synthetic-yard.json \
  --output-dir builds/yard --json

# Unreviewed OCE-CTL-01, OCE-MPG-01, and Tier A ACMS synthetic SI analyses; writes ignored builds/analysis/<case>/.
PYTHONPATH=src python3 -m open_construction_equipment analyze \
  --input examples/analysis/synthetic-lc001.json \
  --output-dir builds/analysis/lc001 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case lc002 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case lc003 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case hydraulic --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case electrical-thermal --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case brk001 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case str001 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case hyd002 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case thm001 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case mpg001 --json
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine all --json

# Blocked BUNKER-01 synthetic quantities, relative schedule and selected energy assumptions.
PYTHONPATH=src python3 -m open_construction_equipment bunker \
  --input examples/bunker/synthetic-bunker01.json \
  --output-dir builds/bunker01 --json

# Proposed, non-OEM maintenance calculations from synthetic supplied history.
PYTHONPATH=src python3 -m open_construction_equipment maintenance \
  --plan maintenance/ctl01/service-intervals.json \
  --records examples/maintenance/synthetic-service-history.json --json
```

## OCE-CTL-01 synthetic analysis inputs

| Input | Command and default ignored output | Scope |
|---|---|---|
| `analysis/synthetic-lc001.json` | `oce analyze` (`--case lc001`) → `builds/analysis/lc001/result.json` | `AN-LC-001A`: unreviewed static longitudinal load-moment arithmetic on three synthetic point masses and two level supports (`LC-001` remains `TBD`). |
| `analysis/synthetic-lc002.json` | `oce analyze --case lc002` → `builds/analysis/lc002/result.json` | `AN-LC-002A`: unreviewed forward braking and dynamic longitudinal load-transfer screen separating supplied deceleration kinematics from the adhesion-limited bound (`LC-002` remains `TBD`). |
| `analysis/synthetic-lc003.json` | `oce analyze --case lc003` → `builds/analysis/lc003/result.json` | `AN-LC-003A`: unreviewed cross-slope combined tip-margin and single-drive asymmetric traction-fault screen with signed faulted-track force and explicit scrub-resistance exclusion (`LC-003` remains `TBD`). |
| `analysis/synthetic-hyd001.json` | `oce analyze --case hydraulic` → `builds/analysis/hydraulic/result.json` | `AN-HYD-001A`: unreviewed hydraulic concept power, volumetric flow, cylinder force/speed envelope, and separated electric-motor vs hydraulic-oil thermal screen (partial `LC-004` hydraulic screen only; no lift-arm structural FEA; `LC-004` remains `TBD`). |
| `analysis/synthetic-elc001.json` | `oce analyze --case electrical-thermal` → `builds/analysis/electrical-thermal/result.json` | `AN-ELC-001A`: unreviewed 96 V / 30 kWh LFP electrical-thermal screen (lower stable quadratic pack-current root, exact finite-fraction precharge resistor energy, guarded bleed discharge, adiabatic $I^2R$ rise; protection settings remain `TBD`). |
| `analysis/synthetic-brk001.json` | `oce analyze --case brk001` → `builds/analysis/brk001/result.json` | `AN-BRK-001A`: unreviewed adhesion-capped spring-applied brake sizing on 15% grade with single-brake fault retention and T4 stop clearance (`DI-BRK-001` remains `TBD`). |
| `analysis/synthetic-str001.json` | `oce analyze --case str001` → `builds/analysis/str001/result.json` | `AN-STR-001A`: unreviewed HSS chassis rails, twin cantilever ($K=2.0$) lift-arm booms, fillet-weld shear, and slip-critical undercarriage bolt screen (`DI-STR-001`/`DI-FST-001` remain `TBD`). |
| `analysis/synthetic-hyd002.json` | `oce analyze --case hyd002` → `builds/analysis/hyd002/result.json` | `AN-HYD-002A`: unreviewed pump displacement, pressure/relief hierarchy, 4:1 hose burst ratio, Darcy-Weisbach line velocities, counterbalance, and hose-burst descent (`DI-HYD-002`/`DI-HYD-003` remain `TBD`). |
| `analysis/synthetic-thm001.json` | `oce analyze --case thm001` → `builds/analysis/thm001/result.json` | `AN-THM-001A`: unreviewed hot-ambient LMTD cooling conductance, fan parasitic draw, 5-min peak burst margin, and `-20 -> +5 degC` LFP cold-soak preheat screen (`DI-THM-001` remains `TBD`). |
| `analysis/synthetic-mpg001.json` | `oce mpg-analyze` (`--case mpg001`) → `builds/analysis/mpg001/result.json` | `AN-MPG-001A`: unreviewed `OCE-MPG-01` modular parking garage cantilever, hydraulic lift, shuttle kinematics, and cycle-time screen (`R0` concept-only). |
| `analysis/synthetic-acms-printer01.json` | `oce acms-hardware --machine printer01` → `builds/analysis/acms-hardware/printer01/result.json` | `AN-APR-001A`: unreviewed `ACMS-PRINTER-01` portal rail bending/deflection, ANSI-80 chain drive, wind overturning, and mortar extrusion power screen. |
| `analysis/synthetic-acms-batcher01.json` | `oce acms-hardware --machine batcher01` → `builds/analysis/acms-hardware/batcher01/result.json` | `AN-ABT-001A`: unreviewed `ACMS-BATCHER-01` 4-post silo column buckling/bearing, empty-silo wind, pump connected load, and Buckingham-Reiner Bingham hose drop screen. |
| `analysis/synthetic-acms-carrier01.json` | `oce acms-hardware --machine carrier01` → `builds/analysis/acms-hardware/carrier01/result.json` | `AN-ACR-001A`: unreviewed `ACMS-CARRIER-01` twin-spine bending/sag, uphill power, downhill braking, cycle endurance, leveling cylinders, and twist-lock shear screen. |
| `analysis/synthetic-acms-crawler-m2.json` | `oce acms-hardware --machine crawler-m2` → `builds/analysis/acms-hardware/crawler-m2/result.json` | `AN-AM2-001A`: unreviewed `ACMS-CRAWLER-M2` gallery pinch/corner clearance (`ENG-C07`), `ENG-C03` tip-over matrix, SF0 stop, and 48 V dock recharge screen. |
| `analysis/synthetic-acms-rail-arm01.json` | `oce acms-hardware --machine rail-arm01` → `builds/analysis/acms-hardware/rail-arm01/result.json` | `AN-ARA-001A`: unreviewed `ACMS-RAIL-ARM-01` overhead rail bending, M8 printed-wall anchor pullout (`ACC-014`), catch-line arrest, and ceiling stack (`ENG-C04`) screen. |

## v0.5.0 synthetic inputs

| Input | Command and default ignored output | Scope |
|---|---|---|
| `physics/synthetic-physics.json` | `oce physics` → `builds/physics/result.json` | Unreviewed terramechanics, bearing, slope, buoyancy, curing and weather screening arithmetic. |
| `cad/synthetic-scene.json` | `oce export-cad` → `builds/cad/` | Local synthetic boxes, materials and relative-time animation exported as six OBJ/MTL, Blender, MJCF, OpenSCAD and FreeCAD artifacts plus a manifest; no external application is run. |
| `powertrain/synthetic-microgrid.json` | `oce powertrain` → `builds/powertrain/result.json` | Battery, solar-hydrogen and fossil-path interval energy, storage, water, logistics, acoustic/exhaust indicators and synthetic costs. |
| `geohazard/synthetic-screen.json` | `oce site --mode screen` → `builds/geohazard/screen/result.json` | Relative comparison of multiple anonymous candidates; never a purchase recommendation. |
| `geohazard/synthetic-adapt.json` | `oce site --mode adapt` → `builds/geohazard/adapt/result.json` | As-is-site concept adaptations and signed synthetic deltas; never construction authorization or completed engineering. |
| `economics/synthetic-pathways.json` | `oce economics` → `builds/economics/result.json` | Explicit unquoted DIY, rental and hybrid lifecycle assumptions and break-even arithmetic. |

`examples/operations/` holds the synthetic recurring-duty-cycle and farm-support inputs: `synthetic-operating-handoff.json` is the canonical example used by `oce operating-handoff` and `oce operating-cycles`, `synthetic-agriculture-support-tasks.json` is the input for `oce agriculture-support`, and `synthetic-operating-handoff-missing-work-package.json` is an intentionally rejected negative fixture whose `raised_bed_supply_staging` cycle cross-references `BW-999`, a work package absent from the canonical work-breakdown register. Both operating commands must fail closed on that negative fixture with a clear error and write no output; the fixture exists only to prove the fail-closed work-package linkage and is never a valid operating input.

## Readiness and settlement fixtures (simulation-only)

| Directory or file | Command(s) | Scope |
|---|---|---|
| `fabrication-readiness/readiness.json` | `oce fab-readiness --check` | Pure-stdlib R0/R1 concept and Wavefront mesh readiness audit (`slicing_applicable=false`, source checkout required). |
| `settlement-001/` | `oce settlement` | Vendored `settlement-scenario/1` input and byte-exact `contribution.json` (`settlement-contribution/1`). |
| `settlement-002/` | `oce fab-schedule`, `oce settlement-multisite` | Vendored 7-site `settlement-scenario/2` input, deterministic `fab-schedule.json`, and `contribution.json`. |
| `settlement-003/` | `oce implement-matrix`, `oce emit-settlement-003` | Vendored operations scenario, CTL-01 `R0` `implement-matrix.json`, and `operations-contribution.json` (`operations-contribution/1`). |
| `settlement-004/` | `oce cap-inc-fab-plan`, `oce emit-settlement-004` | Vendored scenario v2, `cap-inc-fab-plan.json`, and `operations-contribution.json` (`operations-contribution/2`). |
| `settlement-005/` | `oce emit-settlement-005`, `oce cap-inc-fab-plan-v2` | Vendored scenario v3, Hub Phase-3 `allocation/task-assignments.csv`, `cap-inc-fab-plan-v2.json`, and `operations-contribution.json` (`operations-contribution/3`). |
| `settlement-006/` | `oce emit-settlement-006`, `oce workshop-gantt-v1` | Vendored scenario v4, Hub Phase-3 CSVs (`hub/`), `workshop-gantt-and-power-profile.json`, and `operations-contribution.json` (`operations-contribution/4`). |
| `settlement-007/` | `oce emit-settlement-007`, `oce workshop-campaign-bom-v1` | Vendored scenario v5, Hub Phase-3 CSVs (`hub/`), `workshop-campaign-energy-and-bom-rollup.json`, and `operations-contribution.json` (`operations-contribution/5`). |

To substitute site information, preserve the exact schema and replace only synthetic assumptions with **anonymous labels and local relative metre coordinates from an arbitrary unnamed origin**. Do not insert GPS/GNSS coordinates, latitude/longitude, geohashes, URLs with geolocation queries, street addresses, postcodes, assessor/APN/parcel/tax/deed identifiers, legal-location descriptions, or real-property identifiers. Privacy validation is recursive and fails before output creation. Professional unknowns remain `null`/`UNKNOWN`; do not invent distances, capacities, field evidence, costs, or resolved gates.

All v0.5.0 commands accept `--input` and `--output-dir`; `site` chooses its input and output defaults from `--mode`. For example:

```sh
PYTHONPATH=src python3 -m open_construction_equipment physics --json
PYTHONPATH=src python3 -m open_construction_equipment export-cad --json
PYTHONPATH=src python3 -m open_construction_equipment powertrain --json
PYTHONPATH=src python3 -m open_construction_equipment site --mode screen --json
PYTHONPATH=src python3 -m open_construction_equipment site --mode adapt --json
PYTHONPATH=src python3 -m open_construction_equipment economics --json
```

All fifteen synthetic SI analysis results (`AN-LC-001A..003A`, `AN-HYD-001A/002A`, `AN-ELC-001A`, `AN-BRK-001A`, `AN-STR-001A`, `AN-THM-001A`, `AN-MPG-001A`, and `AN-APR/ABT/ACR/AM2/ARA-001A`), default mission result/SVG, BUNKER-01 result/schedule SVG, and every v0.5.0 result/CAD artifact are deterministic. BUNKER-01 unmodeled energy is `null`, never zero; its 246 kWh subtotal covers eight explicit assumptions only and is not total project energy. Every BUNKER-01 result remains construction-blocked with all human gates unresolved. All fifteen SI analyses are partial unreviewed synthetic calculations with acceptance `NOT_ASSESSED`, not stability, capacity, structural, protection, or operational verdicts. Expected default mission termination is `succeeded` / `GOAL_REACHED`; mission result and SVG are deterministic. `no_path`, `stopped`, and `timeout` are explicit non-success outcomes. `synthetic-service-record.json` illustrates incomplete controlled-record semantics; the two files under `examples/maintenance/` illustrate explicit synthetic work-entry linkage used by the history. None can return equipment to service.

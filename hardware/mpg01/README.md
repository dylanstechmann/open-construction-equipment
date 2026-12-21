<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-MPG-01 miniature automated parking garage concept

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **OCE-MPG-01**, an open-source modular miniature automated parking garage. Nothing here is a validated structural design, fabrication release, certified lifting device, or code-compliant building structure. All dimensions, payload targets, cycle times, motor powers, and mechanical trade-offs are unvalidated synthetic assumptions with owner review pending.

## Scope and engineering focus

This concept focuses exclusively on **mechanical engineering, structural framing, actuation trade-offs, programmatic open-source CAD, shared-part interchangeability, and space/time physics** for theoretical creation and research. Commercial distribution, insurance, municipal permitting politics, and vendor sales models are intentionally out of scope.

## Contents

- `design-inputs.json`: machine-readable conceptual targets, actuation assumptions, and unresolved `TBD` engineering decisions (`DI-MPG-*`).
- `system-breakdown.csv`: functional product structure for gantry, vertical lift, horizontal shuttle, pallets, power unit, controls, and independent safety interlocks.
- `interface-control.md`: preliminary interface control register defining all nine `IF-MPG-*` mechanical, hydraulic, electrical, data, and independent safety boundaries.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-MPG-001`..`HZ-MPG-012`) and proposed safety requirements (`SR-MPG-001`..`SR-MPG-014`), all open/unassessed.
- `mechanical/load-case-register.csv`: preliminary structural, actuation, thermal, and foundation load cases (`LC-MPG-001`..`LC-MPG-008`) linked to `AN-MPG-001A`.
- `analysis/AN-MPG-001A-mechanics-hydraulics-chain.md`: deterministic SI equations for `oce mpg-analyze` / `oce analyze --case mpg001`.
- `analysis/AN-MPG-002A-puzzle-sequencing-thermal-interlock.md`: deterministic puzzle-grid BFS sequencing, hardwired safety-interlock supervisor (`SR-MPG-001`..`012`), bulk oil thermal ODE, and MuJoCo 3.x MJCF generator for `oce mpg-sim` (`examples/mpg01/synthetic-{dining-rush,tower-4l2b}.json`).
- `analysis/AN-MPG-003A-connections-latch-manifold-fmea.md`: bolted/welded column-base and header-end-plate connection screens, `LC-MPG-007` drop-latch pawl passive-spring timing, `IF-MPG-HYD-001` hydraulic manifold/CBV/secondary-containment sizing, 10-item Component FMEA (`FMEA-MPG-01`..`10`, all `OPEN_UNASSESSED`), and 3 deterministic pure-ASCII SVG drawings (`DWG-MPG-01..03*.svg`) for `oce mpg-detail` and the offline Explorer `MPG-01 Puzzle & Detail` tab.
- `analysis/AN-MPG-004A-chain-fatigue-and-proof-bench.md`: ANSI #80 roller-chain S-N fatigue, sprocket chordal action, tensioner sag, 10-pitch wear-gauge (`254.00 / 257.81 / 259.08 mm`) & slack-chain fault screen (`DI-MPG-CHN-001`, still `status: "TBD"`), plus the 3-phase 37-run `LC-MPG-007` / `IF-MPG-HYD-001` proof-bench matrix, 7-gate analyzer (`examples/mpg01/synthetic-bench-runs.json`, `SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE`), and pure-ASCII drawing `DWG-MPG-04-proof-bench-and-chain-gauge.svg` for `oce mpg-bench`.
- `analysis/AN-MPG-005A-electrical-vfd-safety-chain.md`: 400 V 3-phase mains feeder & branch voltage-drop screen, VFD DC-bus LOTO bleed timing (`88.02 / 96.82 s`), shuttle braking resistor / holding brake / `1.5x` runaway mechanical hard-stop crash screen (`SR-MPG-006`), piecewise `ISO 13855` light-curtain setback (`286.4 mm` vs `420 mm` apron), dual-channel safety-relay concept screen (`CONCEPT_SCREEN_NOT_CERTIFIED_PL_SIL`, `protectionSettingsStatus: "TBD"`), 24-sensor validity & discordance matrix (`BOM-MPG-SEN-001`), and pure-ASCII schematic `DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg` for `oce mpg-electrical`.
- `../../firmware/mpg01/`: portable, header-only C++17 non-safety-rated host safety-interlock gate (`oce::mpg01::InterlockGate`) mirroring `MpgInterlockSupervisor` with strict warning-clean host tests and cross-language Python ↔ C++17 parity tests (`tests/test_mpg_firmware_parity.py`).
- `../../maintenance/mpg01/`: proposed non-OEM maintenance planning package (`SVC-MPG-001`..`014`, `PR-MPG-001`..`008`, lubrication/parts/torque registers, 17-code interlock triage, controlled record template, and `examples/maintenance/synthetic-mpg01-service-history.json`) runnable via `oce maintenance --platform mpg01`.
- `../../manufacturing/mpg01/`: unreleased fabrication, erection, and quality-gate templates (`OP-MPG-000`..`150`, `QC-MPG-001`..`020`, `TL-MPG-001`..`014`, `WI-MPG-010`..`080`, incoming inspection, make-buy, nonconformance, and serialized genealogy aligned with `SR-MPG-009` and `SR-MPG-014`; zero released parameters).
- `bom/mpg01-bom.csv`: generic make/buy concept BOM (compatible with `oce bom --bom hardware/mpg01/bom/mpg01-bom.csv`) with zero vendor part numbers or commercial quotes.
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `mpg01_concept.scad`) compatible with programmatic OpenSCAD, FreeCAD Python, and open CAM pipelines (e.g., Kiri:Moto).

## Baseline mechanical architecture (2-level x 3-bay puzzle grid)

The reference concept packs **5 vehicle pallets** into a **2-level x 3-bay** bolted/welded steel portal grid (leaving 1 ground-level bay open as a vertical transfer lane so upper pallets can lower without clearing other vehicles):

1. **Structural gantry (`SYS-MPG-STR`)**: modular HSS structural steel columns, top tie beams, cross-bracing, and bolted baseplates sized conceptually around a 7.8 m x 6.0 m x 4.4 m 3-bay structural grid (8.9 m total showroom envelope including the side HPU/safety utility pad).
2. **Vertical lift actuation (`SYS-MPG-LIFT`)**: canonical baseline pairs **2:1 chain-over-sheave reeved hydraulic cylinders** (halving extended rod buckling length from 4.40 m to 2.35 m and doubling rod seal stroke life) driven by a compact **10 kW electric-hydraulic power unit** (sharing pump/valve/hose concepts with `OCE-CTL-01`) with load-holding counterbalance valves and **positive mechanical drop-latch safety dogs** at each parked elevation. Side-by-side comparisons against **upsized 1:1 direct-acting cylinders (`>= 65 mm` rod)** and **all-chain mechanical hoists** are computed in `AN-MPG-001A`.
3. **Horizontal shuttle (`SYS-MPG-SHUT`)**: **ANSI #80-class roller-chain and sprocket linear drive** guided by **UHMWPE polymer wear rails** to translate lower-level pallets laterally into the open transfer bay before upper pallets descend.
4. **Actuation trade-off study (2:1 reeved hydraulics vs. upsized direct-acting vs. all-chain)**:
   - *2:1 reeved hydraulics* provide high force density, smooth overload relief, short `2.35 m` extended rod buckling length, and ~10-year synthetic seal stroke life, at the cost of `55 L` pressurized ISO 46 oil management and lowering potential-energy heat (`~51.87 kJ/cycle`) across metering valves.
   - *All-chain roller-chain hoists* eliminate pressurized hydraulic seals and oil leaks (`0.0 L` fluid) and offer direct mechanical synchronization, at the cost of periodic chain pitch-elongation gauging (`2.0%` limit), tensioning, and overhead gearmotor envelopes.
   - Alternative configurations (2-car single-bay hydraulic stacker, 4-level x 2-bay chain/counterweight tower, and all-chain 2-level puzzle grid) are captured in `hardware/catalog/equipment-database.json` with exact variant-specific BOM deltas (zero hydraulic parts in `APP-MPG-ALL-CHAIN-2L3B`, zero shuttle parts in `APP-MPG-STACKER-2CAR`).
5. **Independent safety boundary (`SYS-MPG-SAF`)**: mechanical anti-drop latches, hardwired emergency stops, vehicle envelope/presence interlocks, and limit switches remain functionally independent from any open-source supervisory controller or computer-vision occupancy experiment.

## Research workflow notes

- Programmatic geometry lives in OpenSCAD (`cad/parameters.scad`, `cad/mpg01_concept.scad`) and in the canonical `hardware/catalog/equipment-database.json` showroom geometry, which exports natively to Wavefront OBJ/MTL, ASCII STL, glTF 2.0 (`.gltf`), Kiri:Moto CAM manifest, OpenSCAD, Blender Python, FreeCAD Python, and Godot 4 `.tscn` via `oce showroom-export`.
- No dimensional datum, weld size, fastener torque, hydraulic relief pressure, electrical protection setting, or anchor-bolt rating is released in this Phase 0 concept baseline; all `AN-MPG-001A`..`AN-MPG-005A` numbers are `SIMULATED_UNREVIEWED` / `NOT_ASSESSED` conceptual screening values with physical validation and qualified review pending.

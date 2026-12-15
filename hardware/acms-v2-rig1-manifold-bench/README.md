<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-V2 Rig 1: `MANIFOLD-6S` 1,000-cycle automated blind-mate endurance bench

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** Rig 1 is the AI-assisted personal hobby and engineering research plan for the physical test bench that verifies **ACMS-V2-MANIFOLD-6S** (`400 x 300 x 140 mm` 6-service blind-mate interface dropping indoor `F-REF` in favor of `<150 g` R290/CO2 hermetic thermal blades). Nothing here is a validated pressure test stand, UL/IEC dielectric test system, or measured endurance result. Every constant is an unreviewed assumption.

## Why Rig 1 matters

Autonomous MEP installation and Stage-5 maintenance (`M-SERVE` inside `SPINE-2700`) depend on blind-mating all 6 building services (`F-PWR`, `F-DATA`, `F-SUP`, `F-RET`, `F-CON`, `F-AIR`) across `+/-10 mm` docking errors with `<= 120 N` cam force, `< 5.0 mL` spill, `+/-0.20 mm` repeatability, `1.5x` (`900 kPa`) proof hold, and `< 100 us` zero-arc SSCB unmating. Rig 1 tests those 7 gates across a 45-cycle `L9(3^4)` misalignment matrix followed by 1,000 automated pressurized mate/unmate cycles.

## Contents

- `design-inputs.json`: Rig 1 bench targets (`DI-V2R1-*`).
- `system-breakdown.csv` & `interface-control.md`: subsystem decomposition (`SYS-V2R1-*`) and interface boundaries (`IF-V2R1-*`).
- `analysis/AN-V2R1-001A-blind-mate-bench-and-endurance-screen.md`: cone capture, cam torque, `HSS 80x80x6 mm` frame stiffness, proof-pressure bending, spill budget, and 7 acceptance gates matching `src/open_construction_equipment/acms_v2_rig1.py`.
- `protocol/RIG1-TEST-PROTOCOL.md` & `protocol/run-record-template.csv`: Phase 1 (`L9`) + Phase 2 (`1,000` cycles) test procedure and strict 19-column CSV template.
- `drawings/`: three deterministic pure-ASCII concept SVGs (`DWG-R1-01` bench elevation, `DWG-R1-02` exact `MANIFOLD-6S` port map, `DWG-R1-03` axial mating & zero-arc SSCB timeline).
- `cad/`: parametric `CERN-OHL-S-2.0` OpenSCAD bench envelope (`1200 x 900 x 1100 mm`, R0 concept-only OpenSCAD envelope; external OpenSCAD mesh check not run by automated gates).
- `bom/acms-v2-rig1-bom.csv`: generic make/buy concept BOM (`ACMS-V2-RIG1-MANIFOLD-BENCH`, compatible with `oce bom --bom`).
- `mechanical/load-case-register.csv`, `safety/hazard-register.csv`, `safety/safety-requirements.csv`: open concept-only load cases and safety registers (`LC-V2R1-*`, `HZ-V2R1-*`, `SR-V2R1-*`).
- `firmware/acms_v2/rig1_blind_mate_bench.hpp`: portable C++17 non-safety-rated bench sequencer (`53` host-test checks).
- `examples/acms-v2-rig1/synthetic-self-test-records.csv`: deterministic synthetic records (`85` rows) exercising the analyzer; never physical evidence.

## Commands

```sh
oce acms-v2 --rig1 --json                                 # bench suite + synthetic self-test analysis
oce acms-v2 --rig1 --rig1-data my-runs.csv --json         # analyze your own Rig 1 run records
oce acms-v2 --rig1 --drawings-out hardware/acms-v2-rig1-manifold-bench/drawings
```

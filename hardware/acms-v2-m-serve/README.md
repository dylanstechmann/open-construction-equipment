<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-V2-M-SERVE compact holonomic indoor service and MEP maintenance robot concept (`V2R`)

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-V2-M-SERVE** (`V2R`), the ACMS-V2 compact `0.85 x 0.60 x 1.40 m`, `220 kg` 4-wheel holonomic scissor-lift indoor service and MEP maintenance robot replacing legacy `ACMS-CRAWLER-M2`, `MC-07`, `MC-09`, `MC-12..14`, and `FLT-001..007`. Nothing here is a validated mechanical design, fabrication release, certified mobile manipulator, or code-compliant building maintenance system. All dimensions, corridor clearance margins, tip stability factors, outrigger capacities, wrist compliance forces, and micro-jetter ratings are unvalidated synthetic assumptions (`AGENT_AUTHORED_UNREVIEWED`, `physicalValidationPerformed: false`) with owner review pending.

## Scope and engineering focus

This concept focuses exclusively on **compact holonomic 4-wheel steer-drive kinematics inside `1.20 m` corners/doors, `1.35 m` pinch points, `0.90 m` terminal passages, and the `2.70 x 1.50 m` structural service spine; low-CG cantilever tip stability (`SF = 4.40` @ `50 kg`); deployable `450 mm` front outriggers placing `250 kg` MEP cartridge CG strictly inside the support polygon; 6-DOF compliant blind-mate wrist docking (`<= 120 N`) for `ACMS-V2-MANIFOLD-6S`; integrated `DN 32-150` branch-drain micro-jetting; unified `48 V / 5 kWh / 30 kg` LFP brick power; and independent SF0 protective safety boundaries** for theoretical creation and research. Commercial distribution, building permitting, and physical autonomous operation are intentionally out of scope.

## Contents

- `design-inputs.json`: machine-readable conceptual targets, mobility/stability assumptions, and unresolved `TBD` engineering decisions (`DI-V2R-*`).
- `system-breakdown.csv`: functional product structure for 4-wheel holonomic drive pods, low-CG chassis and front outriggers, multi-stage scissor lift, 6-DOF compliant blind-mate wrist, onboard tool magazine (`DN 32-150` micro-jetter), unified 48 V LFP brick power, autonomy controls, and independent SF0 safety interlocks.
- `interface-control.md`: preliminary interface control register defining all ten `IF-V2R-*` mechanical, fluid/drain, electrical, metrology/data, and independent SF0 safety boundaries mapped to ACMS-V2 and `ADR-0002`.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-V2R-001`..`HZ-V2R-008`) and proposed safety requirements (`SR-V2R-001`..`SR-V2R-010`), all `Open unassessed` and `proposed unverified`.
- `mechanical/load-case-register.csv`: preliminary cantilever tip-over, outrigger `250 kg` cartridge support-polygon, scissor-lift anti-drop, 6-DOF wrist `<= 120 N` mating, wet-floor braking, and T10 recovery tow load cases (`LC-V2R-001`..`LC-V2R-006`), all `TBD` and linked to `AN-V2R-001A`.
- `analysis/AN-V2R-001A-m-serve-holonomic-stability-screen.md`: deterministic SI screening analysis covering the `1.0404 m` plan diagonal, `+309.6 mm` pinch margin, `+159.6 mm` zero-radius turn margin, `150 mm/side` terminal clearance, `SF = 4.40` @ `50 kg` cantilever stability, `0.45 m` outrigger polygon capture for `250 kg` cartridges, `<= 120 N` 6-DOF blind-mate wrist, `DN 32-150` micro-jetter, and `STUDY12-GEOM-DRIFT` unification (matching `src/open_construction_equipment/acms_v2_physics.py`).
- `bom/acms-v2-m-serve-bom.csv`: generic make/buy concept BOM (compatible with `oce bom --bom hardware/acms-v2-m-serve/bom/acms-v2-m-serve-bom.csv --json`) with zero vendor part numbers or commercial quotes.
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `acms_v2_m_serve_concept.scad`) with kinematic `lift_frac` and `outrigger_frac` preview controls.

## Baseline mechanical architecture (`0.85 x 0.60 x 1.40 m` holonomic service robot)

The reference concept closes legacy contradictions `ENG-C03`, `ENG-C05`, `ENG-C07`, `ENG-C09`, and `STUDY12-GEOM-DRIFT` while mating cleanly with `ACMS-V2-SPINE-2700` and `ACMS-V2-MANIFOLD-6S`:

1. **4-wheel holonomic swerve undercarriage & low-CG `220 kg` chassis (`SYS-V2R-DRV`, `SYS-V2R-FRM`)**: four independent 48 V steer-drive wheel pods with fail-safe spring-applied holding brakes achieve zero-radius `360-deg` rotation inside `1.20 m` corners/doors (`+159.6 mm` margin vs. `1.0404 m` diagonal) and side-approach crabbing in the `1.50 m` spine aisle (`+300 mm` clearance). Twin `450 mm` telescoping front outriggers with drop-down stabilizer pads extend ahead of the front axle so heavy `250 kg` MEP cartridge CGs (`0.35 m` ahead of axle) stay strictly inside the support polygon.
2. **Multi-stage scissor lift & 6-DOF compliant blind-mate wrist (`SYS-V2R-LFT`, `SYS-V2R-WRS`)**: X-linkage scissor lift with positive mechanical anti-drop pawl elevates the 6-DOF compliant wrist across `1.80 m` modular spine bays, capturing `+/- 10 mm` initial misalignment down to `+/- 0.2 mm` locked repeatability with `<= 120 N` cam insertion force and `< 5 mL` coupler spill across all six `ACMS-V2-MANIFOLD-6S` services (`F-PWR`, `F-DATA`, `F-SUP`, `F-RET`, `F-CON`, `F-AIR`).
3. **Rear interchangeable service tool magazine (`SYS-V2R-MAG`)**: integrates a `DN 32-150` micro-jetter hose reel and articulating borescope (closing legacy unserved `40-75 mm` branch drains), SSCB self-test probe, thermal/mmWave leak inspection pod, and dry-gasket/M12 torque driver.
4. **Unified `48 V / 5 kWh` LFP brick & independent SF0 safety chain (`SYS-V2R-PWR`, `SYS-V2R-CTL`, `SYS-V2R-SAF`)**: powered by one `30 kg` `48 V / 5 kWh` unified LFP brick (`1S`, `0.543 h` top-up on `10 kW` DC fast dock); non-safety-rated SLAM/twin controller remains strictly separated from the hardwired SF0 `<= 5 N` bumper, dual mushroom E-stops, outrigger-deployment heavy-load interlock, and wheel/lift brakes (`ADR-0002`).

## Research workflow notes

- All physics numbers in `analysis/AN-V2R-001A-m-serve-holonomic-stability-screen.md` trace directly to `solve_m_serve_and_spine()` in `src/open_construction_equipment/acms_v2_physics.py`.
- No structural frame FEA, scissor-lift pin certification, compliant wrist wear-cycle proof (`Rig 1`), spine mock-bay trial (`Rig 4`), or functional-safety performance level is released in this Phase 0 concept baseline.

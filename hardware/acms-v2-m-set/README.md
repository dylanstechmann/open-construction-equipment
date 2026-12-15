<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-V2-M-SET open-web triangular truss gantry and robotic setter concept (`V2S`)

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-V2-M-SET** (`V2S`), the ACMS-V2 standardized `15.0 x 4.0 x 5.2 m` baseline open-web triangular steel truss gantry and multi-head robotic assembly platform replacing legacy `ACMS-PRINTER-01`, `MC-03`, `MC-04`, `MC-05`, and `MC-08`. Nothing here is a validated structural design, fabrication release, certified lifting crane, or code-compliant construction machine. All dimensions, truss deflections, climbing mast capacities, head payloads, and servo tolerances are unvalidated synthetic assumptions (`AGENT_AUTHORED_UNREVIEWED`, `physicalValidationPerformed: false`) with owner review pending.

## Scope and engineering focus

This concept focuses exclusively on **open-web tubular triangular truss structural efficiency versus legacy HSS rails and falsified cable-driven parallel robots (CDPRs), V4 multi-storey core-climbing mast kinematics, V3 bunker excavation bridging, active dual total-station/laser-tracker Z-servo precision, four quick-change robotic assembly heads, and independent protective safety boundaries** for theoretical creation and research. Commercial distribution, building permitting, crane certification, and physical autonomous operation are intentionally out of scope.

## Contents

- `design-inputs.json`: machine-readable conceptual targets, structural/metrology assumptions, and unresolved `TBD` engineering decisions (`DI-V2S-*`).
- `system-breakdown.csv`: functional product structure for twin open-web trusses, V4 climbing masts, rolling trolley carriage, four quick-change robotic heads, microgrid power/festoon, active metrology, motion controls, and independent safety interlocks.
- `interface-control.md`: preliminary interface control register defining all ten `IF-V2S-*` mechanical, electrical, metrology/data, and independent safety boundaries mapped to ACMS-V2 and `ADR-0002`.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-V2S-001`..`HZ-V2S-008`) and proposed safety requirements (`SR-V2S-001`..`SR-V2S-010`), all `Open unassessed` and `proposed unverified`.
- `mechanical/load-case-register.csv`: preliminary truss bending, climbing mast buckling, trolley braking, wind overturning, PT downward reaction, and thermal/metrology load cases (`LC-V2S-001`..`LC-V2S-006`), all `TBD` and linked to `AN-V2S-001A`.
- `analysis/AN-V2S-001A-m-set-truss-vs-cdpr-screen.md`: deterministic SI screening analysis comparing legacy `ACMS-PRINTER-01` `HSS 220x160x8 mm` rails, the M-SET `3x CHS 88.9x5.0 mm` open-web triangular truss (`h = 1.0 m` and `h = 1.6 m`), active `<= 0.5 mm` laser-tracker Z-servo, and the physics-falsified 4-cable CDPR counterfactual (matching `src/open_construction_equipment/acms_v2_physics.py`).
- `bom/acms-v2-m-set-bom.csv`: generic make/buy concept BOM (compatible with `oce bom --bom hardware/acms-v2-m-set/bom/acms-v2-m-set-bom.csv --json`) with zero vendor part numbers or commercial quotes.
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `acms_v2_m_set_concept.scad`) with kinematic `trolley_x_frac` and `hoist_z_frac` preview controls.

## Baseline mechanical architecture (`15.0 x 4.0 x 5.2 m` house-span baseline)

The reference concept replaces wet concrete extrusion gantries and cable robots with a stiff, modular dry-stack and cassette erection gantry spanning `15.0 m` (scaling via deeper `1.6 m` truss modules to `22.0 m` mansions and climbing vertically on V4 4-8 storey apartment cores):

1. **Twin open-web triangular steel bridge trusses (`SYS-V2S-TRS`)**: bolted 3.0 m modular triangular trusses built from `3x CHS 88.9 x 5.0 mm` S355 steel chords plus 35% tubular Warren lacing (`41.9 kg/m` per truss — `8.4%` lighter than legacy `HSS 220x160x8 mm` at `45.7 kg/m`) achieving `Ix = 8.821e-4 m^4` (`22.0x` HSS) at `h = 1.0 m` and `Ix = 2.253e-3 m^4` (`56.2x` HSS) at `h = 1.6 m`.
2. **Four V4 core-climbing mast towers (`SYS-V2S-MST`)**: anchored corner climbing masts with hydraulic jack-screw collars, positive mechanical anti-drop pawls, and core tie-in frames supporting 6-storey V4 vertical climbing and V3 bunker excavation bridging without perimeter crane pads.
3. **Rolling twin-truss trolley & 4 quick-change robotic heads (`SYS-V2S-TRL`, `SYS-V2S-HED`)**: rack-and-pinion VFD trolley carrying a telescoping Z-servo mast (`<= 0.5 mm` active laser-tracker residual) with a standardized quick-changer serving four heads: (1) dry-stack interlocking block/voussoir setter, (2) `2.0-2.5 t` structural cassette/roof-slab spreader, (3) recycled EAF `1,860 MPa` post-tensioning (PT) strand threader/jack reacting downward against the rigid truss, and (4) `3 mm` integral mineral-burnish / dry-gasket / laser-QA head.
4. **Metrology, controls, and independent safety boundary (`SYS-V2S-MET`, `SYS-V2S-CTL`, `SYS-V2S-SAF`)**: dual total-station/laser-tracker and AprilTag/F-T closed-loop positioning (`Rig 3` convergence `+/- 20 mm -> +/- 0.2 mm`) and the motion PLC remain strictly non-safety-rated and separated from the hardwired perimeter exclusion, load-cell overload, anemometer weather-hold, and dual-channel STO/brake safety relay chain (`ADR-0002`, `PLr d` target).

## Research workflow notes

- All physics numbers in `analysis/AN-V2S-001A-m-set-truss-vs-cdpr-screen.md` trace directly to `solve_m_set_truss_vs_cdpr()` in `src/open_construction_equipment/acms_v2_physics.py`.
- No structural weld schedule, chord buckling certification, mast climbing lock rating, crane hoisting certification, or functional-safety performance level is released in this Phase 0 concept baseline.

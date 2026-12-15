<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-M-SERVE visualization-only CAD (`V2R`)

This OpenSCAD source depicts a conceptual envelope for the **ACMS-V2-M-SERVE** (`V2R`) `0.85 x 0.60 x 1.40 m`, `220 kg` compact holonomic indoor service and MEP maintenance robot: four independent steer-drive (swerve) wheel pods touching `z = 0`, a low-CG chassis tub ringed by a wrap-around `<= 5 N` SF0 tactile bumper and rear T10 recovery hitch, twin deployable `450 mm` telescoping front steel outriggers with drop-down stabilizer pads, a unified `1S` `48 V / 5 kWh / 30 kg` LFP battery brick bay with `10 kW` fast-dock contacts and LOTO switch, a three-stage X-linkage scissor-lift mechanism with linear lift actuator and anti-drop ratchet pawl, an elevated service deck carrying the forward `320 mm` 6-DOF compliant blind-mate wrist (`ACMS-V2-MANIFOLD-6S` cones, 6 coupler bosses, `<= 120 N` cam lever, and AprilTag cameras), a rear onboard tool magazine (`DN 32-150` micro-jetter hose reel, borescope, and SSCB/thermal diagnostic pods), SF1 PLC and independent SF0 dual E-stop pods, and a protective top 2D LiDAR roll-hoop arch reaching exact `1,400 mm` stowed height.

It is **not** fabrication CAD, a structural calculation, a stability proof, or an autonomous hardware release. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-v2-m-serve/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_v2_m_serve_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-v2-m-serve/cad/acms_v2_m_serve_concept.scad
openscad -o build/acms_v2_m_serve_concept.stl hardware/acms-v2-m-serve/cad/acms_v2_m_serve_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using pure constants and basic arithmetic compatible with `fabrication_readiness._parse_scad_parameters` and exposes `lift_frac` (`0.0`..`1.0`) and `outrigger_frac` (`0.0`..`1.0`) for three-stage scissor elevation and `450 mm` front outrigger deployment previews.
- Do not derive chassis weldments, scissor-lift pin shear capacities, outrigger buckling margins, blind-mate cam tolerances, or functional-safety clearances from this visualization model.

<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-M-SET visualization-only CAD (`V2S`)

This OpenSCAD source depicts a conceptual envelope for the **ACMS-V2-M-SET** (`V2S`) `15.0 x 4.0 x 5.2 m` baseline open-web triangular steel truss gantry and multi-head robotic setter: four corner V4 core-climbing mast towers on anchored baseplates with hydraulic jack-screw climbing collars and end-portal cross-beams, twin parallel open-web triangular steel bridge trusses (`3x CHS 88.9 x 5.0 mm` chords with gapped K-joint Warren tubular lacing and modular 3.0 m bolted flange splices), a rolling twin-truss trolley carriage with four VFD rack-and-pinion travel drives and dual laser-tracker retroreflector prism masts, a telescoping Z-servo hoist mast carrying the ISO blind-mate quick-changer and dry-stack block/cassette setter head, a grounded power/PLC cabinet, and four independent perimeter E-stop safety stanchions.

It is **not** fabrication CAD, a structural calculation, a certified crane design, or a construction drawing. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-v2-m-set/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_v2_m_set_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-v2-m-set/cad/acms_v2_m_set_concept.scad
openscad -o build/acms_v2_m_set_concept.stl hardware/acms-v2-m-set/cad/acms_v2_m_set_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using pure constants and basic arithmetic compatible with `fabrication_readiness._parse_scad_parameters` and exposes `trolley_x_frac` (`0.0`..`1.0`) and `hoist_z_frac` (`0.0`..`1.0`) for longitudinal trolley travel and telescoping Z-servo descent previews.
- Do not derive CHS weld schedules, K-joint buckling factors, splice bolt preloads, climbing pawl shear ratings, or functional-safety clearances from this visualization model.

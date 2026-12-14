<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-RAIL-ARM-01 visualization-only CAD

This OpenSCAD source depicts a conceptual envelope for the **ACMS-RAIL-ARM-01** (`DD06-FLT-005`) `3.2 x 1.2 x 2.1 m` overhead gallery rail-arm service unit: four wall-anchored HSS stanchions on floor baseplates, four M8 wall-anchor brackets with bolt markers spaced at `1,000 mm` pitch along the back gallery wall ledger (`ACC-014`), twin overhead `140 x 90 mm` HSS rail beams and cross tie-beams seated at the `2,100 mm` gallery ceiling datum (`ENG-C04`), sacrificial UHMWPE linear wear strips, a translating twin-beam overhead trolley with ANSI-80 linear roller-chain drive and `2.2 kW` geared electric drives, a vertical articulated/telescoping service arm mast reaching `1,100 mm` with a quick-change tool wrist (`PART-QA-COUPLER-PLATE`), a stanchion-mounted open-source SF1 PLC node, and an independent SF0 catch-line and E-stop safety box with overhead drop-arrest tether.

It is **not** manufacturing CAD, a structural calculation, an anchor embedment design, or an overhead lifting certification. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-rail-arm01/design-inputs.json`) and explicitly leave R0 corpus blockers `ENG-C04` and `ACC-014` unresolved.

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_rail_arm01_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-rail-arm01/cad/acms_rail_arm01_concept.scad
openscad -o build/acms_rail_arm01_concept.stl hardware/acms-rail-arm01/cad/acms_rail_arm01_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using pure scalar assignments compatible with OCE's static readiness parser (`fabrication_readiness._parse_scad_parameters`).
- Kinematic preview fractions `trolley_x_frac` (`0.0` = west home `-600 mm`, `0.5` = center `0 mm`, `1.0` = east `+600 mm` across `trolley_travel_mm = 1,200 mm`) and `arm_extend_frac` (`0.0` = stowed vertically under trolley, `1.0` = extended to `arm_reach_mm = 1,100 mm` along `-Y` toward gallery bays) can be swept via `-D trolley_x_frac=0.5 -D arm_extend_frac=0.5`.
- Do not derive anchor embedment depths, steel beam sections, weld specs, or ceiling clearances from this visualization model.

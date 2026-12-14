<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-CRAWLER-M2 visualization-only CAD

This OpenSCAD source depicts a conceptual envelope for the **ACMS-CRAWLER-M2** (`M2` / `DD06-FLT-002`) `1.10 x 0.70 x 1.45 m` resident gallery mobile manipulator: a low-CG tubular indoor crawler chassis wrapped by a perimeter SF0 E-stop bumper ring, four compact drive rollers inside narrow gallery track housings, a rear-biased 48 V dock-chargeable LFP battery bay with dock contact shoes and LOTO disconnect, an open-source SF1 PLC/twin node and independent SF0 holding-brake/E-stop pod, twin vertical UHMWPE-lined manipulator mast columns, a passive mechanical anti-drop latch pawl and toothed rack, an elevating manipulator carriage, and an extending blind-mate cassette docking coupler fork.

It is **not** manufacturing CAD, a structural calculation, a tip-over stability proof, or a physical autonomy release. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-crawler-m2/design-inputs.json`) and explicitly leave R0 corpus contradictions `ENG-C03` and `ENG-C07` unresolved.

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_crawler_m2_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-crawler-m2/cad/acms_crawler_m2_concept.scad
openscad -o build/acms_crawler_m2_concept.stl hardware/acms-crawler-m2/cad/acms_crawler_m2_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using pure scalar assignments compatible with OCE's static readiness parser (`fabrication_readiness._parse_scad_parameters`).
- Kinematic preview fractions `mast_lift_frac` (`0.0` = retracted lower carriage, `1.0` = elevated `+320 mm` mast stroke) and `arm_reach_frac` (`0.0` = retracted inside `1,100 mm` bumper envelope, `1.0` = extended `+260 mm` blind-mate coupler stroke) can be swept via `-D mast_lift_frac=0.5 -D arm_reach_frac=0.5`.
- Do not derive structural sections, weld specs, battery containment walls, or pinch clearances from this visualization model.

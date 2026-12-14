<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-PRINTER-01 visualization-only CAD

This OpenSCAD source depicts a conceptual envelope for the **ACMS-PRINTER-01** (`DD04-MC-03`) `6.0 x 3.0 x 4.0 m` portal 3D concrete printer gantry: four bolted HSS steel corner columns on anchored baseplates with knee braces, dual longitudinal overhead X-rails with UHMWPE linear wear guide strips, front/rear end tie-beams, ANSI-80 roller-chain drive housings, a translating twin-beam X-bridge carriage with dual 5.5 kW VFD gearmotors, a vertical Z-printhead mast carrying the 2.2 kW Z-drive, rotary concrete extruder, and 60 mm conceptual nozzle, a grounded PLC control cabinet, concrete umbilical standpipe, and four perimeter E-stop / light-curtain safety posts.

It is **not** manufacturing CAD, a structural calculation, a certified concrete-printing system, or a construction drawing. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-printer01/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_printer01_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-printer01/cad/acms_printer01_concept.scad
openscad -o build/acms_printer01_concept.stl hardware/acms-printer01/cad/acms_printer01_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres and exposes `bridge_x_frac` (`0.0`..`1.0`) and `z_mast_frac` (`0.0`..`1.0`) so researchers can preview X-bridge longitudinal travel and Z-printhead mast descent cleanly without rebuilding scripts.
- Do not derive structural steel wall thicknesses, weld sizes, anchor bolt grades, chain tensioner geometry, or functional-safety clearances from this visualization model.

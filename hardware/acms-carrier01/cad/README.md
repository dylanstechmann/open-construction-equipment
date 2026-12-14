<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-CARRIER-01 visualization-only CAD

This OpenSCAD source depicts a conceptual envelope for **ACMS-CARRIER-01** (`DD04-MC-06`), the `14.0 x 2.5 x 1.1 m` autonomous `8 t` flatbed cassette and utility-module carrier: twin longitudinal HSS main spine beams with cross-members, four steerable electric bogie axles (`8` wheels) with `4x 15 kW` traction drive pods and spring-brake housings, dual under-slung `96 V / 30 kWh` LFP battery enclosures, dual `96 V` traction inverter boxes, a `10 kW` electro-hydraulic leveling power pack with load-holding valve manifold and four corner hydraulic lift cylinders, a lifting `4`-segment flatbed cassette deck with perimeter rub rails and four corner positive mechanical twist-lock drop-latch blocks, front/rear `+/-15 mm` docking sensor bars, drive-by-wire PLC and hardwired safety relay cabinets, and full-width front/rear compressible E-stop bumpers.

It is **not** manufacturing CAD, a structural calculation, a braking/steering validation, or a vehicle homologation drawing. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-carrier01/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_carrier01_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-carrier01/cad/acms_carrier01_concept.scad
openscad -o build/acms_carrier01_concept.stl hardware/acms-carrier01/cad/acms_carrier01_concept.scad
openscad -o build/acms_carrier01_preview.csg -D deck_lift_frac=0.5 -D wheel_steer_frac=0.5 hardware/acms-carrier01/cad/acms_carrier01_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using simple scalar assignments compatible with `fabrication_readiness._parse_scad_parameters` and exposes `deck_lift_frac` (`0.0` stowed to `1.0` full `+100 mm` leveling lift) and `wheel_steer_frac` (`-1.0` to `+1.0` counter-steered four-axle bogie preview).
- Coordinates match `hardware/catalog/equipment-database.json` (`+X` longitudinal along `14000 mm`, `+Y` lateral across `2500 mm`, `+Z` vertical up from ground `z = 0`).
- Do not derive structural steel wall thicknesses, weld specs, steering kingpin clearances, brake ratings, or hydraulic port layouts from this visualization model.

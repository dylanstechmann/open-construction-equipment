<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-M-EARTH visualization-only CAD

This OpenSCAD source depicts a conceptual envelope for **ACMS-V2-M-EARTH** (`V2E`), a `3.4 x 1.8 x 2.2 m` autonomous tracked site-preparation, helical-pile driving, and inline soil-assay crawler: dual `2.15 x 0.34 m` elastomer/steel track pods with bogie rollers and 3-circuit spring-applied brake/drive hubs, a welded steel lower chassis tub with rear boom towers, a central 9-brick (`48 V / 5 kWh`, `45 kWh` total) 2S LFP battery bay, an auxiliary `45 L/min @ 21 MPa` HPU and `15 kW` electric PTO bulkhead, a rear `0.96 m` jaw/hammer soil-assay crusher hopper with inline NIR/XRF sensor bridge and interlocked safety grate, an unrated top dual-LiDAR / survey-truth prism sensor arch, twin `1.85 m` cantilevered `HSS 180x100x8 mm` loader boom arms with hydraulic lift cylinders, and a front quick-attach rotary helical-pile / earth-auger driver.

It is **not** manufacturing CAD, a structural calculation, a certified ROPS/FOPS enclosure, a braking qualification model, or a construction drawing. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-v2-m-earth/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_v2_m_earth_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-v2-m-earth/cad/acms_v2_m_earth_concept.scad
openscad -o build/acms_v2_m_earth_concept.stl hardware/acms-v2-m-earth/cad/acms_v2_m_earth_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using pure constants and basic arithmetic compatible with `fabrication_readiness._parse_scad_parameters`, and exposes `boom_lift_frac` (`0.0`..`1.0`) and `auger_tilt_frac` (`0.0`..`1.0`) so researchers can preview loader boom elevation and helical-pile auger pitch cleanly.
- At the default stowed home pose (`boom_lift_frac = 0.0`, `auger_tilt_frac = 0.0`), the exported 2-manifold STL matches the `3400 x 1800 x 2200 mm` conceptual envelope (`3.4 x 1.8 x 2.2 m`).
- Do not derive structural steel wall thicknesses, pin-boss clearances, weld sizes, brake disc dimensions, hydraulic fittings, or functional-safety clearances from this visualization model.

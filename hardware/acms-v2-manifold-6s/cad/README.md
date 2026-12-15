<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-MANIFOLD-6S visualization-only CAD

This OpenSCAD source depicts a conceptual mechanical assembly for the **ACMS-V2-MANIFOLD-6S** (`V2M`) `0.40 x 0.30 x 0.14 m` (`400 x 300 x 140 mm`) universal 6-service blind-mate compliant coupler plate:

- **Fixed spine-side mating plate (`400 x 300 x 18 mm`)** with rear spine mounting standoffs, rear service bulkheads, a hydrophobic gravity-segregation drip baffle separating upper electrical ports from lower wet ports, and a bottom drained `120 mL` drip tray with leak sensor.
- **Four corner tapered alignment cones (`36 mm` base, `32 mm` height)** engaging chamfered hardened receiver bushings on the floating plate (`+/-10 mm` capture -> `+/-0.2 mm` lock).
- **Six distinctly keyed service ports** (with indoor `F-REF` permanently omitted): upper `F-PWR` (recessed IP2X shroud, twin power blades, `+6 mm` leading first-make/last-break PE ground pin, recessed interlock pilot) and D-keyed `F-DATA`; lower 2-lug `F-SUP`, 3-lug `F-RET`, and low-datum `F-CON` dry-break fluid couplers; `+X` large-bore DN80 `F-AIR` flange with captive dry EPDM compression gasket; plus the commissioning diagnostic test-port block (`1.5x` pressure tap, `500 V DC` insulation socket, bleed/air tap).
- **Floating cartridge-side mating plate** suspended on four 6-DOF elastomeric compliance isolator mounts under the cartridge rear bulkhead frame (`z = 140 mm`), latched over-center by a dual-eccentric `170 mm` U-bail cam lever (`<= 120 N` target).

It is **not** manufacturing CAD, a certified pressure coupling, an electrical connector drawing, or a fabrication release. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-v2-manifold-6s/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_v2_manifold_6s_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-v2-manifold-6s/cad/acms_v2_manifold_6s_concept.scad
openscad -o build/acms_v2_manifold_6s_concept.stl hardware/acms-v2-manifold-6s/cad/acms_v2_manifold_6s_concept.scad
openscad -o build/acms_v2_manifold_6s_open.stl -D mate_gap_frac=0.8 -D cam_lock_frac=1.0 hardware/acms-v2-manifold-6s/cad/acms_v2_manifold_6s_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using pure constants and basic arithmetic so `fabrication_readiness._parse_scad_parameters` parses cleanly.
- Kinematic preview controls `mate_gap_frac` (`0.0` = mated/locked inside exact `400 x 300 x 140 mm` envelope, `1.0` = unmated capture separation exposing alignment cones and all 6 keyed couplers) and `cam_lock_frac` (`0.0` = cam bail locked over-center, `1.0` = cam bail pivoted open `85 deg`) allow interactive inspection without modifying source files.
- Do not infer O-ring gland dimensions, electrical creepage/clearance distances, thread pitches, or material specs from this visualization model.

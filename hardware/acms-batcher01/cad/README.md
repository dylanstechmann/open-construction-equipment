<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-BATCHER-01 visualization-only CAD

This OpenSCAD source depicts a conceptual envelope for the **ACMS-BATCHER-01** (`DD04-MC-11`) `4.2 x 2.2 x 3.6 m` integrated edge concrete batcher, mixer, and pump skid: a welded HSS structural steel base skid frame, four braced HSS silo support columns and mounting flange ring, a cylindrical + conical vertical binder silo with top baghouse vent and level sensor pod, an inclined binder screw-auger tube with 5.5 kW feeder motor, a continuous paddle mixer drum with AR400 wear-liner saddle, interlocked safety hopper grate, and rotating rotor preview, a concrete pump block with dual 15 kW mixer/pump drive motors and 10 kW S-valve hydraulic power unit (HPU), a process water tank, a 2 m^3 enclosed washout settling bay, an articulated deploying concrete discharge chute, and a grounded gravimetric PLC cabinet with crimson hopper-grate & E-stop safety relay box.

It is **not** manufacturing CAD, a structural silo calculation, a pressure-equipment design, or a construction drawing. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-batcher01/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_batcher01_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-batcher01/cad/acms_batcher01_concept.scad
openscad -o build/acms_batcher01_concept.stl hardware/acms-batcher01/cad/acms_batcher01_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres and exposes `chute_deploy_frac` (`0.0`..`1.0`) and `mixer_rotor_frac` (`0.0`..`1.0`) so researchers can inspect articulated discharge-boom deployment and paddle-mixer rotation cleanly.
- Do not derive silo plate thicknesses, structural weld sizes, pressure-relief valve orifices, or pad anchor ratings from this visualization model.

<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-MPG-01 visualization-only CAD

This OpenSCAD source depicts a conceptual envelope for the **OCE-MPG-01** 2-level x 3-bay (5-stall) miniature automated parking garage: bolted/welded HSS columns on widened cylinder-pedestal baseplates, overhead cross-beams and rear-plane horizontal sway girders, 2:1 chain-over-sheave hydraulic lift cylinders with clevis sheave housings and vertical leaf-chain runs, a compact electro-hydraulic power pack, roller-chain floor shuttle rails with UHMWPE wear guides, 4-corner mechanical drop-latch markers per elevated stall, and 5 steel wheel-tray vehicle pallets (plus an optional grounded 2-box vehicle reference envelope).

It is **not** manufacturing CAD, a structural calculation, a lifting-device certification, or an architectural construction drawing. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/mpg01/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/mpg01_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/mpg01/cad/mpg01_concept.scad
openscad -o build/mpg01_concept.stl hardware/mpg01/cad/mpg01_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres and exposes `bay_count`, `level_count`, `lift_elevation_frac`, and `shuttle_shift_frac` so researchers can inspect puzzle-grid kinematics or export STL/STEP meshes via OpenSCAD, FreeCAD Python, or Kiri:Moto.
- Do not derive structural steel sizes, weld specs, cylinder bores, or clearances from this visualization model.

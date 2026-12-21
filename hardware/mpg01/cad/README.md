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

## Parametric workflow & isolated sub-assembly inspection

- `parameters.scad` defines all geometry in millimetres and exposes `bay_count`, `level_count`, `lift_elevation_frac`, `shuttle_shift_frac`, `show_reference_vehicles`, and `show_subassembly_detail` so researchers can inspect puzzle-grid kinematics or export STL/STEP meshes via OpenSCAD, FreeCAD Python, or Kiri:Moto.
- `subassemblies.scad` (`CERN-OHL-S-2.0`, visualization-only) defines 4 detailed concept mechanical sub-assemblies synced to `AN-MPG-003A..005A`:
  - `drop_latch_pawl_assembly()` (clevis ears, 30 mm pivot pin, 25×40 mm pawl, return spring, 24 V DC solenoid, NC limit switch)
  - `reeving_sheave_clevis_assembly()` (rod-top clevis yoke, 35 mm pin, keeper plates, grooved 2:1 sheave wheel)
  - `column_baseplate_anchor_assembly()` (300×300×25 mm baseplate + pedestal, 4× M24 anchors, 8 mm weld collar, gussets)
  - `shuttle_hard_stop_and_curtain_assembly()` (UHMWPE rail keepers, 25 mm elastomer runaway hard stops, switch flags, 1.85 m front entry ISO 13855 light-curtain posts)
- Inspect any sub-assembly in isolation via OpenSCAD `-D`:
  ```sh
  openscad -D 'render_mode="drop_latch"' -o build/mpg01_drop_latch.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="sheave_clevis"' -o build/mpg01_sheave_clevis.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="baseplate"' -o build/mpg01_baseplate.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="hard_stop"' -o build/mpg01_hard_stop.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  ```
- Do not derive structural steel sizes, weld specs, cylinder bores, or clearances from this visualization model.

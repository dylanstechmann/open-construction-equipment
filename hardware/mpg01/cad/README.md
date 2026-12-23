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

- `parameters.scad` defines all geometry in millimetres and exposes `bay_count`, `level_count`, `lift_elevation_frac`, `shuttle_shift_frac`, `show_reference_vehicles`, `show_subassembly_detail`, `show_diagonal_bracing`, and `show_service_props` so researchers can inspect puzzle-grid kinematics or export STL/STEP meshes via OpenSCAD, FreeCAD Python, or Kiri:Moto.
- `subassemblies.scad` (`CERN-OHL-S-2.0`, visualization-only) defines 11 detailed concept mechanical/structural sub-assemblies synced to `AN-MPG-003A..011A`:
  - `drop_latch_pawl_assembly()` (clevis ears, 30 mm pivot pin, 25x40 mm pawl, return spring, 24 V DC solenoid, NC limit switch)
  - `reeving_sheave_clevis_assembly()` (rod-top clevis yoke, 35 mm pin, keeper plates, grooved 2:1 sheave wheel)
  - `column_baseplate_anchor_assembly()` (300x300x25 mm baseplate + pedestal, 4x M24 anchors, 8 mm weld collar, gussets)
  - `shuttle_hard_stop_and_curtain_assembly()` (UHMWPE rail keepers, 25 mm elastomer runaway hard stops, switch flags, 1.85 m front entry ISO 13855 light-curtain posts)
  - `rear_diagonal_bracing_bay()` (rear-plane 75 mm HSS diagonal X-bracing & corner gusset plates per `AN-MPG-006A` & `AN-MPG-009A`)
  - `wheel_chock_stop_assembly()` (90 mm bolted wheel chocks with 2x M12 Class 8.8 fasteners passing `AN-MPG-007A` SUV crash & seismic screen)
  - `guide_shoe_carriage_assembly()` (0.90 m anti-jam vertical guide-shoe carriage with 4 mm guide clearance; `B = 0.807 < 1.0` even at `mu = 0.30`)
  - `foundation_anchor_cone_assembly()` (baseplate + 4x M24 anchors embedded `h_ef = 150 mm` into a 200 mm concrete slab cutaway showing overlapping `1.5*h_ef` ACI 318-19 breakout cones per `AN-MPG-009A`)
  - `service_prop_assembly()` (paired telescoping `HSS 80x80x6.3` / `HSS 60x60x6.3` maintenance service props, 20 mm AISI 4140 positive-lock pin, 200x200x16 mm foot/head plates passing `AN-MPG-010A` 2.0x proof load)
  - `slotted_guide_rail_bracket_assembly()` (column-mounted field-shimmed vertical guide bracket with `+-14 mm` / 28 mm slot adjustment and M16 lock bolts preserving `+2.20 mm` WC clearance per `AN-MPG-010A`)
  - `hpu_isolator_pad_assembly()` (4-corner bonded elastomer vibration isolation mounts under the 10 kW HPU skid decoupling `29.5 Hz` 60 Hz motor forcing from 2L braced `f1 = 33.64 Hz` per `AN-MPG-011A`)
- Inspect any sub-assembly in isolation via OpenSCAD `-D` (`9` `render_mode` views):
  ```sh
  openscad -D 'render_mode="drop_latch"' -o build/mpg01_drop_latch.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="sheave_clevis"' -o build/mpg01_sheave_clevis.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="baseplate"' -o build/mpg01_baseplate.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="hard_stop"' -o build/mpg01_hard_stop.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="guide_shoe"' -o build/mpg01_guide_shoe.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="foundation"' -o build/mpg01_foundation.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="service_prop"' -o build/mpg01_service_prop.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  openscad -D 'render_mode="hpu_isolator"' -o build/mpg01_hpu_isolator.png --viewall --autocenter hardware/mpg01/cad/mpg01_concept.scad
  ```
- Do not derive structural steel sizes, weld specs, cylinder bores, or clearances from this visualization model.

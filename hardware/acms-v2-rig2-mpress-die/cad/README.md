<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-V2 Rig 2 / Rig 2B bench die concept CAD

**CONCEPT ONLY -- NOT FOR FABRICATION.** Parametric `CERN-OHL-S-2.0` OpenSCAD visualization envelope (`320 x 320 x 480 mm` nominal home stack) showing the Rig 2B split 5-deg self-locking wedge-backed adjustable walls, twin `40 kN` post-unload wedge-release hydraulic cylinders, removable Mode B single central `D=100.1 mm` 35% hollow-core mandrel (`24.6 mm` uniform perimeter earth web), and upper perimeter shear-key compaction punch.

## Preview parameters (`parameters.scad`)

- `ram_stroke_frac = 0.0..1.0`: previews upper compaction punch descent (`45 mm`, from `195 mm` loose-fill top at `z = 309 mm` to `150 mm` compacted coupon top at `z = 264 mm`).
- `wedge_release_frac = 0.0..1.0`: previews post-unload 5-deg wedge retraction (`4.0 mm` downward) and mated wear-wall lateral relief (`0.35 mm/wall`) prior to ejection.
- `hollow_core_mode = 1 | 0`: toggles Mode B central 35% hollow-core mandrel (`1`) vs Mode A solid coupon (`0`).

No wall stress, wedge contact FEA, hardness, or containment rating may be inferred from this envelope.

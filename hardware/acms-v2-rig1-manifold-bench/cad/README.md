<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-V2 Rig 1 blind-mate endurance bench concept CAD

**CONCEPT ONLY -- NOT FOR FABRICATION.** Parametric `CERN-OHL-S-2.0` OpenSCAD visualization envelope (`1200 x 900 x 1100 mm`) showing the welded `HSS 80x80x6 mm` frame, fixed `MANIFOLD-6S` spine bulkhead, 4-axis misalignment stage, Z ball-screw drive, overhead cam-lever actuator, `0.01 g` gravimetric spill balance beneath the `120 mL` drip tray, `900 kPa` proof-pressure hydronics bay, and `500 V DC` hipot/SSCB verification cabinet.

## Preview parameters (`parameters.scad`)

- `stage_dx_mm`, `stage_dy_mm`: injected misalignment offsets (`-10..+10 mm`).
- `mate_z_frac = 0.0..1.0`: axial mating separation stroke (`48 mm`).
- `cam_lock_frac = 0.0..1.0`: cam-lever actuator swing (`85 deg`).

No structural certification, pressure-vessel approval, or electrical dielectric enclosure rating may be inferred from this envelope.

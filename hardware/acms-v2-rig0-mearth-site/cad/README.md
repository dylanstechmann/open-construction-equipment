# ACMS-V2-RIG0-MEARTH-SITE Concept CAD

Status: `concept-only-not-ready-to-build-or-operate` (AI-authored display geometry only; zero PE structural or geotechnical review).

## Files

- `parameters.scad` -- Parametric dimensions in mm (`6000 x 4500 x 2800 mm` overall multi-soil proof bay, `1800 mm` outer `M-EARTH` track stance, `300 mm` plate-load disk, `600 mm` dewatering sump, kinematic `boom_lift_frac` and `pile_drive_frac`).
- `acms_v2_rig0_mearth_concept.scad` -- Top-level 2-manifold concept envelope (`Simple: yes`, `Volumes: 2`) combining the multi-soil containment pit, `M-EARTH` tracked base with front GPR/EM antenna bar and shielded NIR/XRF hopper, rotary helical-pile auger head, `25 kN` plate-load reaction gantry, and Dupuit-Thiem dewatering sump.

## Kinematic Preview Parameters

- `boom_lift_frac` (`0.0..1.0`): raises the articulated boom and rotary drive head by `+320 mm` while staying clear of the `25 kN` plate-load gantry (`>= 280 mm` horizontal clearance).
- `pile_drive_frac` (`0.0..1.0`): drives the helical screw-pile shaft `-350 mm` into the soil bed (`z = 590 -> 240 mm`, staying `>= 40 mm` clear of the `z = 200 mm` concrete containment slab).

## Prohibited Inferences

This OpenSCAD model is a concept envelope only. It is not fabrication CAD, not a retaining-wall structural design, and not a geotechnical or utility-locate clearance.

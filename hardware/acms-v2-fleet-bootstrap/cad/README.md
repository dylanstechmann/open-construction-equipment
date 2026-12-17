# ACMS-V2-FLEET-BOOTSTRAP Concept CAD

Status: `concept-only-not-ready-to-build-or-operate` (AI-authored display geometry only; zero PE civil or structural review).

## Files

- `parameters.scad` -- Parametric yard dimensions in mm (`16000 x 12200 x 3400 mm` regional dispatch & Stage 5 service apron, `20-ft` ISO delivery pod, `3x` roving electric `M-SERVE` vans, Cell `C5` refurbishment dock, kinematic `pod_dock_frac` and `van_dispatch_frac`).
- `acms_v2_fleet_bootstrap_concept.scad` -- Top-level 2-manifold concept envelope (`Simple: yes`, `Volumes: 2`) combining the `20 t` weigh-bridge pod loading lane, overhead weigh/canopy portal (`3400 mm` exact height), Cell `C5` cartridge wash/burn-in dock, thermal sand/LFP charge kiosk, and `3x` Stage 5 roving electric `M-SERVE` van bays.

## Kinematic Preview Parameters

- `pod_dock_frac` (`0.0..1.0`): advances the `20-ft` ISO pod hauler `+900 mm` along the north weigh lane while staying `>= 1440 mm` clear of the weigh portal gantry.
- `van_dispatch_frac` (`0.0..1.0`): deploys Stage 5 roving electric `M-SERVE` vans `+1100 mm` out of their charging bays while staying clear of the charging pedestals, C5 dock, and portal gantry.

## Prohibited Inferences

This OpenSCAD model is a concept envelope only. It is not fabrication CAD, not a civil site plan, and not a yard permitting release.

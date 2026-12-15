<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-RIG4-MSERVE-SPINE - M-SERVE Holonomic Prototype & 2.70x1.50 m Spine Mock-Bay Proof Bench

**Status:** `AGENT_AUTHORED_UNREVIEWED` / `concept-only-not-ready-to-build-or-operate` (Readiness `R0`/`R1` only; zero physical hardware built or tested).

## Purpose
Rig 4 is the full-scale 3-bay `SPINE-2700` structural steel mock-up (`3.60 x 2.20 x 2.70 m` clear; `1.50 m` aisle + exact `1.20 m` clear zero-radius turn vestibule, `4x M12 Gr 8.8` through-bolted bay channels, `60-min` motorized fire shutters, `MANIFOLD-6S` docking plates, live `48 V / 384 V DC` SSCB test bus, and transparent `DN 40/50/75` swept-elbow acrylic drain loop) paired with the `M-SERVE` (`0.85 x 0.60 x 1.40 m`, `220 kg`) holonomic test mule in true side-approach orientation (`0.60 m` face toward bay, `0.42 m` wheel track) verifying:
1. Zero-clash navigation across `1.50 m` aisle (`+300 mm` side-pull margin) and `1.20 m` zero-radius turn vestibule (`+79.8 mm/side`).
2. Deployable `0.60 m` outrigger support-polygon stability (`y_out = +0.81 m`, `SF_tip = 1.865 >= 1.50` @ `250 kg`, worst-case `1.55 m` top bay height, `2.5 m/s^2` arrest impulse, `1.0 deg` slope; floor pad bearing `0.1729 MPa <= 0.50 MPa`) with strict wheel-vs-outrigger and dual-preload interlocks.
3. Autonomous prove-dead `<= 1.0 V` LOTO, cartridge swap (`<= 180 s`), `< 5.0 mL` dry-break spill, shutter-closed-before-SSCB-close sequencing, and post-swap SSCB (`<= 50 us`), `500 V` IR (`>= 100 MOhm`), PE (`<= 0.10 ohm`), and `900 kPa` proof decay (`<= 1.0 kPa`) commissioning.
4. `DN 40-75` micro-jetter/borescope branch-drain clearing (`12.0 MPa` pump -> `9.69 MPa` Darcy-corrected nozzle pressure `<= 18.0 MPa`, `SF_prop = 1.93 >= 1.50` around `2x 90 deg` elbows with pressurized hose bend stiffness) and `T10` stranded-robot tow recovery with outriggers stowed (`260 s <= 600 s`, net drawbar `SF_traction = 3.218 >= 2.0`).

## Package Index
- `design-inputs.json`, `interface-control.md`, `system-breakdown.csv`, `bom/acms-v2-rig4-bom.csv`
- `mechanical/load-case-register.csv`, `safety/hazard-register.csv`, `safety/safety-requirements.csv`
- `analysis/AN-V2R4-001A-mserve-spine-mock-bay-screen.md`
- `cad/` - 2-manifold OpenSCAD assembly (`acms_v2_rig4_spine_concept.scad`, `parameters.scad`)
- `drawings/` - deterministic SVGs (`DWG-R4-01..03.svg`)
- `protocol/` - `RIG4-TEST-PROTOCOL.md` & 22-column `run-record-template.csv`.

<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-RIG3-MSET-TRUSS - M-SET Modular Truss & Zero-Operator Placement Proof Bench

**Status:** `AGENT_AUTHORED_UNREVIEWED` / `concept-only-not-ready-to-build-or-operate` (Readiness `R0`/`R1` only; zero physical hardware built or tested).

## Purpose
Rig 3 is the `6.0 m` full-cross-section open-web triangular truss proof bay (`7.50 x 3.00 x 4.20 m` overall workshop envelope; `3x CHS 88.9 x 5.0 mm` S355 chords, `CHS 48.3 x 3.2 mm` Warren diagonal bracing, midspan `4x M20 Gr 10.9` bolted flange splice, twin `HSS 160x160x8 mm` stub climbing masts with mechanical pawls) verifying:
1. Bending + Castigliano web shear-lag + bolted-splice stiffness and `20 K` solar thermal bow scaling to `15.0 m` (`V0`/`V1`) and `22.0 m` (`V2`/`V3`).
2. Zero-operator dual total-station (`200 Hz`) -> local AprilTag (`30 Hz`) -> 6-DOF F/T shear-key impedance seating from `+/-20 mm` XY / `+/-15 mm` Z disturbances down to `<= 0.20 mm` across **50 consecutive trials**, including single-tracker occlusion handover and hard `SAFE_HOLD` on dual-tracker loss.
3. Non-spalling green-block gripping (`0.0744 MPa <= 0.20 MPa`, core-bore mechanical backup fingers) and quick-change envelope glazing/door dry-gasket cassette setting (`1.20 x 2.10 m`, `110 kg`, zero wet caulk) plus reusable folding steel arch-truss vault centering.

## Package Index
- `design-inputs.json` - concept targets, assumptions, and unresolved `TBD` engineering inputs.
- `interface-control.md` - `IF-V2R3-*` mechanical, optical metrology, power, data, and safety interfaces.
- `system-breakdown.csv` - subsystem hierarchy (`SYS-V2R3-*`).
- `bom/acms-v2-rig3-bom.csv` - 12-line concept BOM (`BOM-V2R3-*`).
- `mechanical/load-case-register.csv` - `LC-V2R3-001..005` (`status: TBD`).
- `safety/hazard-register.csv` & `safety/safety-requirements.csv` - `HZ-V2R3-*` <-> `SR-V2R3-*` (hardwired safety chain per ADR-0002).
- `analysis/AN-V2R3-001A-truss-placement-and-finish-screen.md` - SI mechanics & 50-trial placement screen.
- `cad/` - 2-manifold concept OpenSCAD assembly (`acms_v2_rig3_truss_concept.scad`, `parameters.scad`).
- `drawings/` - deterministic SVGs (`DWG-R3-01..03.svg`).
- `protocol/` - `RIG3-TEST-PROTOCOL.md` & 19-column `run-record-template.csv`.

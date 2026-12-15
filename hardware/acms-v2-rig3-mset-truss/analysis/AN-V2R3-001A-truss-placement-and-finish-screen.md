<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# AN-V2R3-001A - ACMS-V2 Rig 3 M-SET Modular Truss, Dual-Tracker/AprilTag/F-T Placement & Envelope Finish Screen

**Status:** `AGENT_AUTHORED_UNREVIEWED` / `SIMULATED_UNREVIEWED` (`physicalValidationPerformed: false`, evidence grades C/D only).

## 1. Modular Open-Web Triangular Truss Mechanics (`3x CHS 88.9x5.0 mm` + `CHS 48.3x3.2 mm`)
Computed deterministically by `solve_rig3_bench_mechanics()` in `src/open_construction_equipment/acms_v2_rig3.py`:
- Exact geometric linear truss mass (3 chords + 4 Warren diagonals + bottom cross-tie per 1.0 m panel): `52.032 kg/m` at `h = 1.0 m` (`6 m` & `15 m`) and `59.500 kg/m` at `h = 1.6 m` (`22 m`).
- **6.0 m Workshop Proof Bay (`1,000 kg` proof load, `h = 1.0 m`):** Euler-Bernoulli bending `0.250 mm` + exact Castigliano Warren-web shear lag `0.298 mm` + midspan `4x M20 Gr 10.9` bolted-flange splice compliance `0.008 mm` = **`0.556 mm`** total live deflection (`<< 10.0 mm` `L/600` ceiling). Solar `20 K` top-vs-bottom differential bow = `1.080 mm`. Perry-Robertson buckling `SF_chord = 21.23`, `SF_web = 22.18`, EN 1993-1-8 tension-shear slip-critical splice `SF_preload = 66.33`, `SF_slip = 79.95`.
- **15.0 m V0/V1 Twin-Truss (`2,000 kg` cassette, `h = 1.0 m`):** Total live sag **`4.704 mm`**, solar `20 K` bow **`6.750 mm`**, `SF_chord = 7.28`, `SF_web = 17.06`, `SF_preload = 22.75`, `SF_slip = 60.56`.
- **22.0 m V2/V3 Twin-Truss (`2,500 kg` cassette, `h = 1.6 m`):** Total live sag **`7.643 mm`**, solar `20 K` bow **`9.075 mm`** (exceeding live elastic sag and proving why external optical metrology is physically mandatory!), combined open-loop Z disturbance `16.72 mm` (`<= 20 mm` Rig 3 test envelope), `SF_chord = 5.88`, `SF_web = 8.08`, `SF_preload = 18.36`, `SF_slip = 42.58`.

## 2. Non-Spalling Green-Block Gripper, Dry-Gasket Glazing Head (#5) & Vault Centering
- **Head #1 (Green-Block Gripper):** `150.15 kg` `750x350x400 mm` 35% hollow-core green block (`UCS_green = 1.20 MPa`), `300x120 mm` PU pads (`mu = 0.55`, `SF_grip = 2.0`) -> `2,677.2 N` normal clamp/side -> **`0.0744 MPa <= 0.20 MPa`** (`SF_spall = 16.14`) + core-bore expanding mechanical safety fingers (zero drop on power loss) + `15 mm` / `30 deg` trapezoidal shear-key (`8.660 mm` mechanical lead-in).
- **Head #5 (Dry-Gasket Glazing/Door Cassette Setter):** `1.20x2.10 m` (`110 kg`) triple-glazed recycled-Al frame, `4x D180` vacuum cups @ `60 kPa` (`6,107 N`: normal peel `SF = 5.66`, vertical friction `SF = 1.98` at `mu = 0.35`) + positive mechanical bottom sill lip + `6x` progressive eccentric cam latches (`2,200 N`/latch -> `13.2 kN` total dual-lip dry EPDM compression at `20 N/cm`; zero wet caulk, zero human glaziers).
- **Reusable Folding Steel Arch-Truss Vault Centering & V4 Climbing Pawls:** `1,250 kg` half-arch load on `40 kN` synchronized screw jacks (`SF = 3.26`, zero timber falsework); twin `D30 mm` 4140 climbing pawls in single shear (two shear planes across twin pawls) carry `530.2 kN` vs `18.63 kN` single-fault mast load (`SF = 28.46`).

## 3. 50-Trial Zero-Operator Placement & Fail-Closed Interlocks
- Closed-loop cascade (noisy `200 Hz` dual total stations -> `30 Hz` local AprilTag -> `200 Hz` 6-axis F/T shear-key impedance, zero omniscient ground-truth feedback, physical wind drift + drag-derived wind speed) converges `+/-20 mm` XY / `+/-15 mm` Z disturbances + `600 N` gusts + single-tracker occlusion across 78 audited synthetic records (`27` L9 + `50` consecutive + `1` `fault_check` `R3-FLT-01`) to `<= 0.089 mm` XY and `<= 0.058 mm` Z (`<= 0.20 mm` gate) in `<= 28.24 s/block` (`<= 30.0 s` gate) with `0` collisions.
- Explicit negative falsification (`R3-FLT-01`) confirms **dual-tracker loss** triggers hard `SAFE_HOLD` (`placed = False`, `collisions = 0`, `STO = 38.0 ms`), and `rig3_truss_placement.hpp` passes `54` strict C++17 host interlock checks.

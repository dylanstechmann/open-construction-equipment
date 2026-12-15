<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-V2R1-001A -- Rig 1 `MANIFOLD-6S` 1,000-cycle automated blind-mate bench screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Deterministic solver:** `solve_rig1_bench_mechanics()` and `run_acms_v2_rig1_suite()` in [`src/open_construction_equipment/acms_v2_rig1.py`](../../../src/open_construction_equipment/acms_v2_rig1.py).

All inputs are hypothetical, agent-authored SI values. They are not measured, not CAD-derived, and not reviewed.

## Key screened outputs

| Quantity | Value |
|---|---|
| Welded bench frame (`HSS 80x80x6 mm`) / manifold envelope | `1200 x 900 x 1100 mm` / `400 x 300 x 140 mm` |
| Cone capture / taper / half-angle / non-self-locking unmate / insert centering | `11.0 mm >= 10.0 mm` / `22 mm` taper + `8 mm` dowel / `26.565 deg` / `3.333x` / `13.333x` |
| Compliance centering force (`10 mm`) / axial ramp force / worst-case L9 corner shift | `40.0 N` / `28.11 N` / `10.163 mm <= 11.0 mm` (`+0.837 mm` clearance) |
| Cam-lever (`85 deg` throw) IMA / AMA / nominal & 1,000-cycle aged force | `18.014` / `12.970` / `63.22 N` -> `113.80 N` (`<= 120 N`) |
| Cam-lever torque (aged) vs `30 N*m` servo-gearbox | `19.35 N*m` (`SF = 1.551`) |
| `1.5x` hydrostatic proof (`900 kPa`) hydraulic + seal total load | `746.44 N + 820.0 N = 1566.44 N` |
| 6061-T6 plate bending stress / midspan bow | `3.87 MPa` (`1.61%` yield) / `0.0266 mm` |
| `HSS 80x80x6 mm` bulkhead stanchion deflection (`0.90 m` span) | `0.0365 mm <= 0.050 mm` metrology floor (`<< 0.20 mm`) |
| Dry-break spill (`F-SUP` + `F-RET` + `F-CON`) nominal / `2.5x` worn | `1.582 mL` / `3.954 mL < 5.0 mL` over `120 mL` tray (`0.01 g` balance) |
| Axial engage timeline (`cone -> PE -> wet -> power -> pilot`) | `32 -> 14 -> 10 -> 8 -> 3 mm`; SSCB trip `< 100 us`; hipot `500 V DC >= 100 MOhm` |

## Test matrix & 7 acceptance gates (all `ASSUMED_UNREVIEWED`)

- **Phase 1 Capture Matrix (`L9(3^4)` x 5 = 45 cycles):** `dx_mm in {-5, 0, +5}`, `dy_mm in {-5, 0, +5}`, `dyaw_deg in {-1.0, 0, +1.0}` (`10.16 mm` worst-case combined 3-axis corner-cone shift `<= 11.0 mm` cone capture), `line_pressure_kPa in {0, 300, 600}`.
- **Phase 2 1,000-Cycle Endurance Schedule (`8` checkpoints x 5 offsets = 40 audited records):** checkpoints at cycles `1, 10, 50, 100, 250, 500, 750, 1000` testing combined 3-axis corner+yaw (`(-5,-5,-1 deg)`, `(5,-5,+1 deg)` -> `10.16 mm`) plus pure `10.0 mm` single-axis X & Y radial offsets and centered `(0, 0, 0 deg)`.
- **Gates (`G-R1-01..07`):** `100%` capture & axial force `<= 120 N`; cam force `<= 120 N`; 3-sigma radial repeatability `<= 0.20 mm`; spill `< 5.0 mL`; `900 kPa` drop `<= 2.0 kPa/60s` & `+/-500 Pa` air leak `<= 0.50 L/s`; PE first-make `< 0.10 ohm` & SSCB `< 100 us`; `500 V DC` insulation `>= 100 MOhm`.

## Exclusions

- UL/IEC connector certification, NSF-61 potable-water elastomer compliance, chlorinated water aging, 3D FEA port-ligament stress concentration, and seismic vibration qualification.

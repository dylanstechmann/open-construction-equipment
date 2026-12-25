# Engineering Calculation Screen Note: AN-V2R0-001A -- Rig 0 (`M-EARTH`) Site-Variability & Foundation Proof

Status: `AGENT_AUTHORED_UNREVIEWED` | `acceptanceStatus: NOT_ASSESSED` | `physicalValidationPerformed: false` | Evidence grade: `C/D` (analytical screening only).

## 1. Scope & Engineering Purpose

Evaluates autonomous site preparation, slope stability, foundation verification, dewatering, rock pre-fracturing, and inline soil feedstock qualification for `M-EARTH` across six canonical North American site archetypes (`S1..S6`) prior to building a `6.00 x 4.50 x 2.80 m` physical multi-soil proof bay.

## 2. Mobility, 3-Circuit Braking & Dynamic Rollover Stability

- Loaded operating mass: `4,200 kg` crawler (`z=0.85 m`) + `900 kg` raised boom/implement (`z=1.45 m`) = `5,100 kg`, composite `z_cg = 0.9559 m` over `1.80 m` outer stance (`340 mm` track shoes -> `half_track = 0.730 m`).
- Redundant 3-circuit spring brakes (`1.75 m/s^2` per circuit; 2 circuits active under single-fault T4): on `15%` downhill grade (`8.53 deg`), stopping distance is `0.504 m` at `1.11 m/s` autonomous and `0.980 m` at `1.67 m/s` manual (`<= 1.20 m` target).
- Lateral rollover safety factor (with `+0.25 g` dynamic lateral inertia):
  - At `8.53 deg` (`15%` slope): static `SF_roll = 5.092`, dynamic `SF_roll_dyn = 1.838 >= 1.50`.
  - At `12.0 deg` hard IMU tilt cutoff: static `SF_roll = 3.593`, dynamic `SF_roll_dyn = 1.563 >= 1.50`.
  - At `14.5 deg` seeded fault (`R0-FLT-02`): dynamic `SF_roll_dyn = 1.404 < 1.50` -> hard `SAFE_HOLD`.

## 3. Helical Screw-Piles, Plate-Load Proof & Six-Archetype Matrix

- Hoyt-Clemence torque correlation (`K_t = 23 m^-1`, `16.0 kNm` nominal installation <= `22.0 kNm` stall): `Q_ult = 368.0 kN`, `Q_allow = 184.0 kN` (`FS = 2.0`).
- `V2` `600 m^2` mansion (`6,343 kN` gravity demand): `39` helical piles (`SF = 2.263 >= 2.0`).
- `V3` buried bunker (`18 MN` hydrostatic uplift @ `0.68` multi-helix uplift factor, `FS = 2.0` allowable `125.12 kN/anchor` vs `250.24 kN` ultimate): `144` allowable tie-down anchors (reconciled with `acms_v2_compiler.py`).
- `300 mm` hydraulic plate-load proof (`25.0 kN` axial ram): `353.68 kPa >= 250 kPa`, paired with `DCP <= 15.0 mm/blow`.
- Dupuit-Thiem radial dewatering (`S3` coastal sand, `k = 1.2e-4 m/s`, `H = 4.0 m`, `1.8 m` drawdown, `R = 60 m`, `r_eq = 9.77 m`): `Q = 2.318 L/s`, hydraulic power `0.231 kW` (`<= 15.0 kW` electric PTO).
- Rock breaker (`45 L/min @ 21 MPa` = `15.75 kW` hydraulic, `1.2 kJ/blow @ 600 bpm`): fractures `S4` hillside boulders and `S5` `32 MPa` caliche crust prior to inline crushing (`96%` usable earth recovery).
- Inline NIR/XRF qualification: rejects `S6` organic peat overburden (`TOC = 8.5% > 2.0%`) and any high-sulfate layer (`SO4 > 0.50%`) to spoil stockpile while dosing `6.0%-10.0%` LC3 + sand/fines trim so qualified mineral earth enters `M-PRESS`.

## 4. Open Engineering Gaps & Mandatory Physical Validation

- Site-specific Hoyt-Clemence `K_t` calibration requires physical ASTM D1143 / D3689 load testing in clay, sand, and till (`DI-V2R0-TBD-001`).
- XRF shutter interlocks require independent hardwired relay audit and radiation licensing (`DI-V2R0-TBD-002`).
- Wet-clay single-fault downhill stopping distance requires physical ISO 10265 ramp testing (`DI-V2R0-TBD-003`).
- Source solver: `src/open_construction_equipment/acms_v2_rig0.py` + `firmware/acms_v2/rig0_mearth_site_prep.hpp`.

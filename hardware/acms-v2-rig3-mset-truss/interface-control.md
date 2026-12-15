<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-RIG3-MSET-TRUSS Interface Control Document (Concept Only)

| Interface ID | From -> To | Domain | Specification / Boundary (Concept Unreviewed) |
|---|---|---|---|
| IF-V2R3-MEC-001 | Stub Climbing Masts -> 6.0 m Truss Span | Mechanical | Twin HSS 160x160x8 mm masts with positive twin D30 mm 4140 shear pawls (`SF > 20`) and bolted bearing saddles |
| IF-V2R3-MEC-002 | Truss Half-Span A <-> Truss Half-Span B | Mechanical | Midspan bolted flange splice (`4x M20 Gr 10.9` slip-critical bolts per chord, EN 1993-1-8 tension-shear interaction, `mu = 0.30`, `SF_slip >= 42`) |
| IF-V2R3-MEC-003 | Trolley Z-Servo -> Quick-Change Heads (#1/#5) | Mechanical | ISO/blind-mate quick-changer carrying 150 kg green-block gripper (Head #1) or 110 kg glazing setter (Head #5) with power-off latch retention |
| IF-V2R3-OPT-001 | Dual Total Stations (TS-A/TS-B) -> Active Z-Servo | Optical Metrology | 200 Hz 360-deg prism tracking (`<= 1.5 mm` divergence check; single-tracker degraded handover; hard SAFE_HOLD on dual loss) |
| IF-V2R3-OPT-002 | Wrist AprilTag Camera + 6-Axis F/T -> Impedance Controller | Vision / Force | 30 Hz local fiducial alignment (`<= 1.0 mm` entry into `8.66 mm` 30-deg shear-key funnel) + 200 Hz F/T clamp (`<= 250 N`) |
| IF-V2R3-PWR-001 | 48V/384V Site DC Bus -> Trolley & Hoist Drives | Electrical | Hardwired STO contactor feed, regen braking chopper, and independent 24 V fail-safe spring-applied Z-hoist brake |
| IF-V2R3-DAT-001 | Rig 3 Sequencer -> CSV Logger / CLI Analyzer | Data | Non-safety-rated `rig3_truss_placement.hpp` outputting 19-column CSV parsed by `oce acms-v2 --rig3 --rig3-data` |
| IF-V2R3-SAF-001 | Perimeter Light Curtain / E-Stop / Anemometer -> Safety Relay | Safety | Hardwired dual-channel safety chain (`<= 100 ms` STO & hoist brake; `12 m/s` wind-hold) strictly independent of sequencer per ADR-0002 |

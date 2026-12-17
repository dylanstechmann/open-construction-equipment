<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-RIG0-MEARTH-SITE Interface Control Document (Concept Only)

Status: `concept-only-not-ready-to-build-or-operate` (unreviewed AI-authored concept ICD).

| Interface ID | From | To | Medium / Signal | Concept Requirement |
|---|---|---|---|---|
| IF-V2R0-MOB-001 | M-EARTH 3-circuit spring brakes | Pit ramp / ground | Mechanical friction & hydraulic release | Fail-safe spring-applied brakes; single-fault stop <= 1.20 m on 15% grade; IMU cutoff at 12.0 deg roll / 15.0 deg pitch. |
| IF-V2R0-GPR-001 | Front 1600 mm GPR/EM bar | Safety relay & rig0_mearth_site_prep.hpp | Dual-band RF/EM + digital clear interlock | Must assert gpr_scan_clear with min_utility_dist_m >= 0.50 m prior to any bucket, auger, breaker, or plate-load motion. |
| IF-V2R0-PTO-001 | M-EARTH 15 kW electric/hydraulic PTO | Helical auger / 12 kW breaker / dewatering pump | 480 V DC / 21 MPa @ 45 L/min | Hard torque relief <= 22.0 kNm, pressure relief <= 23.0 MPa, PTO current limit <= 15.0 kW, sump dry-run cutout. |
| IF-V2R0-ASY-001 | Shielded NIR/XRF assay hopper | M-PRESS feedstock feed / spoil chute | Closed-shutter NIR + XRF + diverter gate | Interlocked hopper lid required before XRF energization; diverts TOC > 2.0% or SO4 > 0.50% to spoil stockpile. |
| IF-V2R0-FND-001 | 25 kN 300 mm plate-load gantry & DCP | Handover verifier | Load cell + LVDT + blow-count encoder | Handover requires plate_bearing_kPa >= 150 kPa, DCP <= 15.0 mm/blow, and verified pile torque when piled. |
| IF-V2R0-DAT-001 | Rig 0 Sequencer | CSV Logger / CLI Analyzer | 21-column pure-ASCII run-record CSV | Non-safety-rated rig0_mearth_site_prep.hpp outputs audited via oce acms-v2 --rig0 --rig0-data. |
| IF-V2R0-SAF-001 | Hardwired E-stop, tilt relay & XRF shutter | All M-EARTH actuators | Dual-channel hardwired STO (ADR-0002) | Strictly independent of rig0_mearth_site_prep.hpp; opens contactor and sets spring brakes on any trip. |

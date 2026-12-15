<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# RIG1 test protocol (concept)

Concept-only campaign plan for the Rig 1 `MANIFOLD-6S` 1,000-cycle automated blind-mate bench. Execute only on qualified test hardware with interlocked `500 V DC` hipot guarding and pressurized-water containment reviewed by a qualified safety engineer.

## 0. Setup & Calibration

1. Verify current calibration for the 6-axis F/T sensor, cam load cell, `0.01 g` analytical spill balance, pressure transducers (`900 kPa` hydronic, `+/-500 Pa` air), milliohmmeter, `500 V DC` insulation tester, and laser/dial concentricity gauge (`<= 0.01 mm` R&R).
2. Confirm independent hardwired E-stop, enclosure door interlock, `500 V DC` hipot interlock, drip-pan overflow switch, and mechanical `950 kPa` relief valve before energizing the bench.

## 1. Phase 1 — Multi-Axis Capture Matrix (`L9(3^4)` x 5 = 45 cycles)

1. Execute all 9 orthogonal offset combinations (`+/-5 mm X`, `+/-5 mm Y`, `+/-1.0 deg Yaw` -> `10.16 mm` worst-case corner-cone shift `<= 11.0 mm` capture, `0/300/600 kPa` hydronic line pressure) for 5 replicates each.
2. On every cycle confirm: zero cone wedging, axial force `<= 120 N`, cam force `<= 120 N` (`85 deg` throw), PE first-make before power blades (`R_PE < 0.10 ohm`), `900 kPa` proof drop `<= 2.0 kPa/60s`, `+/-500 Pa` `F-AIR` leak `<= 0.50 L/s`, pilot break -> SSCB trip `< 100 us`, and gravimetric uncouple spill `< 5.0 mL`.

## 2. Phase 2 — 1,000-Cycle Pressurized Endurance Campaign

1. Run automated `600 kPa` pressurized mate/unmate cycles from cycle `1` to `1,000`, pausing at checkpoints `1, 10, 50, 100, 250, 500, 750, 1000` to execute 5 rosette offset audit cycles (`(-5,-5,-1 deg)`, `(5,-5,+1 deg)`, `(0,0,0 deg)`, `(10,0,0 deg)`, `(0,10,0 deg)` -> `40` audited records, all strictly inside `11.0 mm` cone capture).
2. Record dry and post-wet-uncouple `500 V DC` insulation (`>= 100 MOhm`) and plot cam force, spill volume, and 3-sigma repeatability drift vs cycle count.

## 3. Analysis

1. Populate `protocol/run-record-template.csv` (19 exact columns) and run `oce acms-v2 --rig1 --rig1-data <file> --json`.
2. Inspect gate pass/fail status (`G-R1-01..07`) and wear trends across checkpoints.

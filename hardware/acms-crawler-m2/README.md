<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-CRAWLER-M2 resident gallery mobile manipulator concept (`M2` / `DD06-FLT-002`)

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-CRAWLER-M2** (`M2` / `DD06-FLT-002`), a compact `1.10 x 0.70 x 1.45 m` (`1.3038 m` plan diagonal) resident gallery mobile manipulator for indoor utility-gallery inspection and cassette swapping. Nothing here is a validated structural design, fabrication release, certified robotic manipulator, or approved autonomous indoor machine. All dimensions, mass targets, payload ratings, 48 V battery sizing, braking margins, and mechanical trade-offs are unvalidated synthetic assumptions with owner review pending.

## Surfaced ACMS R0 corpus contradictions (preserved unmodified)

This hardware package **intentionally preserves the upstream ACMS R0 corpus unmodified** and explicitly documents two surfaced, unresolved cross-document contradictions that gate engineering progression:

1. **`ENG-C03` (mass and arm-payload mismatch)**: `projects/acms01/deep-dives/02-building-product-architecture.md` specifies `M2` as an **80 kg** mobile manipulator without an independent lift rating, whereas `projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md` specifies `DD06-FLT-002` as a **150 kg** floor crawler carrying only an **8 kg** manipulator arm. Neither unifies the body mass nor meets the **20 kg** routine cassette target (`DD06-AS-03`, `-12 kg` arm shortfall), **35-70 kg** typical cartridges (`DD02-CT-01/03/05/07`), **180 kg** AHU/ERV (`DD02-CT-02`), or **250 kg** bay cap (`ACMS-IF-011`) without unified chassis/arm sizing and bay-integrated lift assist.
2. **`ENG-C07` (1.35 m pinch margin vs. 0.90 m orthogonal corner clash)**: `architecture-v1.md` s6 permits straight travel through `1.35 m` pinch corridors (`+46.16 mm` exact diagonal margin above `1.30384 m`, vs. the rounded `50 mm` narrative figure; `325 mm` lateral clearance per side) and restricts turns strictly to `>= 1.80 m` turn nodes. However, `architecture-v1.md` s9 (`ACC-006`) retains `DD06`'s `900 mm` marked route with a `1.20 m` turn spec: as a turn circle, `1.20 m` is `-103.84 mm` smaller than `M2`'s exact diagonal (`-600 mm` below `1.80 m`), and even as a `1.20 m` centerline radius (`R_in = 0.850 m`), an orthogonal `0.90 m` corridor places its inner corner at `1.0607 m`, producing a **`-210.7 mm` inner-corner clash**. Related `ENG-C06` also flags straight axial pull-out (`600 mm` cartridge + `1,100 mm` crawler = `1,700 mm`) exceeding `1,350 mm` pinches (`-350 mm`).

## Contents

- `design-inputs.json`: machine-readable conceptual targets (`1.10 x 0.70 x 1.45 m`, `80-150 kg`, `8 kg` vs `20 kg`, `0.60 m/s`, `48 V / 10 A`), architecture assumptions, and unresolved `TBD` engineering decisions (`DI-AM2-*`).
- `system-breakdown.csv`: functional product structure for the lightweight indoor frame, narrow crawler tracks, 48 V LFP dock-charged power bay, UHMWPE vertical manipulator mast, mechanical anti-drop latch, sensing, SF1 controller, and independent SF0 safety chain.
- `interface-control.md`: preliminary interface control register defining all ten `IF-AM2-*` mechanical, electrical, data, safety, and depot service boundaries mapped to `ACMS-IF-*`, `ADR-0002`, `SF0`/`SF1`, `48 V / 10 A` dock, and `P-1 T10` pinch lease rules.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-AM2-001`..`HZ-AM2-008`, all `Open unassessed`) and proposed safety requirements (`SR-AM2-001`..`SR-AM2-010`, all `proposed unverified`).
- `mechanical/load-case-register.csv`: preliminary geometric clearance, stability, mast, braking, electrical-duty, and docking load cases (`LC-AM2-001`..`LC-AM2-006`, all `TBD`) linked to `AN-AM2-001A`.
- `analysis/AN-AM2-001A-gallery-pinch-stability-screen.md`: deterministic SI screening equations for `1.30384 m` plan diagonal, `+46.16 mm` pinch clearance, `-210.7 mm` `ENG-C07` inner-corner clash, `80 kg` vs `150 kg` / `8 kg` vs `20 kg` `ENG-C03` tip-over, `48 V / 10 A` dock recharge vs `6 h` shift, and `0.60 m/s` `SF0` stopping distance.
- `bom/acms-crawler-m2-bom.csv`: generic make/buy concept BOM (`BOM-AM2-*`, aligned 1:1 with `ACMS-CRAWLER-M2` `part_usages` in `hardware/catalog/equipment-database.json` plus TBD lightweight indoor chassis and 48 V LFP items; zero `OCE-CTL-01` 2.2 t / 96 V parts, zero vendor part numbers or quotes).
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `acms_crawler_m2_concept.scad`) with `mast_lift_frac` and `arm_reach_frac` kinematic previews.

## Baseline mechanical architecture

1. **Lightweight indoor chassis and tracks (`SYS-AM2-FRM`, `SYS-AM2-TRK`)**: low-CG `1.10 x 0.70 m` footprint (`1.00 x 0.68 m` core frame inside a wrap-around SF0 bumper ring) running on four compact drive rollers/narrow tracks at `<= 0.60 m/s` (`0.30 m/s` limp, `0.15 m/s` tow) for clean indoor utility galleries.
2. **48 V / 10 A dock-charged LFP power (`SYS-AM2-PWR`)**: rear-biased 48 V LFP battery bay (intentionally distinct from `OCE-CTL-01`'s 96 V / 30 kWh exterior pack) charging via `DD06-ACC-004` `48 V / 10 A` depot dock contact shoes/wireless pad, with a lockable LOTO zero-energy disconnect (`ACMS-IF-043`).
3. **Vertical manipulator mast and mechanical drop latch (`SYS-AM2-MST`, `SYS-AM2-LAT`)**: twin vertical UHMWPE-lined mast columns (`1,180 mm` tall, `320 mm` preview lift stroke), elevating manipulator carriage, extending cassette docking coupler fork (`260 mm` preview extension), and passive gravity-biased mechanical anti-drop pawl (`PART-LATCH-MECH-DROP`).
4. **Independent SF0 safety boundary (`SYS-AM2-SAF`)**: hardwired dual-channel E-stops, wrap-around `<= 5 N` bumper ring, fail-safe spring-applied holding brakes, and positive mast drop latch remain strictly independent from the `SF1` autonomy/twin controller (`SYS-AM2-CTL`) and `P-1 T10` pinch lease orchestrator per `ADR-0002`.

## Research workflow notes

- Programmatic geometry lives in OpenSCAD (`cad/parameters.scad`, `cad/acms_crawler_m2_concept.scad`) and in the canonical `hardware/catalog/equipment-database.json` entry `ACMS-CRAWLER-M2`.
- No dimensional datum, weld size, fastener torque, battery thermal certification, brake friction rating, or physical autonomy authorization is released in this R0 concept baseline.

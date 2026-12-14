<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-CARRIER-01 autonomous flatbed cassette and utility-module carrier concept

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-CARRIER-01** (`DD04-MC-06`, code `ACR`, machine key `carrier01`), an open-source `14.0 x 2.5 x 1.1 m` autonomous `8 t` flatbed cassette and utility-module carrier. Nothing here is a validated structural design, fabrication release, certified road or off-road vehicle, or approved autonomous mobile platform. All dimensions, payload targets, grade-braking margins, battery endurance estimates, and mechanical trade-offs are unvalidated synthetic assumptions with owner review pending.

## Scope and engineering focus

This concept focuses exclusively on **mechanical engineering, twin-spine chassis framing, four-axle electric bogie traction and braking, electro-hydraulic deck leveling, positive mechanical cassette retention, programmatic open-source CAD, shared-part interchangeability, and grade/energy physics** for theoretical creation and research. Commercial distribution, road homologation, insurance, municipal permitting politics, and vendor procurement authority are intentionally out of scope.

## Contents

- `design-inputs.json`: machine-readable conceptual targets, actuation/safety assumptions, and unresolved `TBD` engineering decisions (`DI-ACR-*`).
- `system-breakdown.csv`: functional product structure for twin-spine flatbed chassis, four-axle electric bogie traction, dual `96 V` LFP energy storage, `10 kW` electro-hydraulic deck leveling, positive mechanical twist-lock drop latches, docking metrology, drive-by-wire controls, and independent safety interlocks (`SYS-ACR-*`, `IF-ACR-*`).
- `interface-control.md`: preliminary interface control register defining all twelve `IF-ACR-*` mechanical, hydraulic, electrical, data, and independent safety boundaries mapped to `ACMS-IF-*` and `ADR-0002` (including the crane slew exclusion zone interlock).
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-ACR-001`..`HZ-ACR-008`, all `Open unassessed`) and proposed safety requirements (`SR-ACR-001`..`SR-ACR-010`, all `proposed unverified`), bidirectionally closed and aligned with `ADR-0002`.
- `mechanical/load-case-register.csv`: preliminary axle-load, twin-spine bending, grade traction/braking, LFP endurance, hydraulic/twist-lock, and steering load cases (`LC-ACR-001`..`LC-ACR-006`, all `TBD`) linked to `AN-ACR-001A`.
- `analysis/AN-ACR-001A-flatbed-bogie-grade-screen.md`: deterministic SI equations for `PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine carrier01 --json`.
- `bom/acms-carrier01-bom.csv`: generic make/buy concept BOM (`BOM-ACR-*`, compatible with `oce bom --bom hardware/acms-carrier01/bom/acms-carrier01-bom.csv`) aligned 1:1 with `ACMS-CARRIER-01` `part_usages` in `hardware/catalog/equipment-database.json`, with zero vendor part numbers or commercial quotes.
- `cad/`: parametric `CERN-OHL-S-2.0` OpenSCAD envelope visualization (`parameters.scad`, `acms_carrier01_concept.scad`) with kinematic deck-lift and multi-axle bogie steering previews.

## Baseline mechanical and electrical architecture

The reference concept transports prefabricated `1.2 x 2.4 m` floor/roof planks (`<= 0.85 t`), floor/roof cassettes (`<= 5.2 t`), and set-once SAC-2 utility pods (`<= 5.2 t`, up to `8 t` gross deck payload target) between the near-site staging rack and build-cell crane transfer lane:

1. **Twin-spine chassis and flatbed deck (`SYS-ACR-STR`)**: twin longitudinal A500 HSS main spine beams (`280 x 180 mm` visual envelope) supporting four bolted/spliced A36 steel flatbed deck segments (`14.0 x 2.5 m` nominal plan), perimeter rub rails, bogie bolsters, and structural splice fasteners.
2. **Four-axle electric bogie traction (`SYS-ACR-TRAC`)**: four steerable bogie axles (`8` wheels, `580 mm` nominal tire diameter) driven by `4x 15 kW` brushless electric traction drive pods (`60 kW` installed nominal) fed by dual `96 V` traction inverters, equipped with spring-applied fail-safe axle brakes. Downhill braking on `15%` ODD site grades (`ENG-C02` / `ACMS-IF-036`) requires grade-dependent speed caps below the `8 km/h` (`2.2222 m/s`) flat-pad target and expanded forward detection clearance.
3. **Under-deck 96 V LFP energy storage (`SYS-ACR-ENG`)**: two shared modular `96 V / 30 kWh` LFP battery packs (`60 kWh` installed vs. the `40 kWh` `DD04-MC-06` floor, shared with `OCE-CTL-01`) slung cleanly between the twin spine beams with BMS isolation, precharge, and lockable manual HV disconnect.
4. **Electro-hydraulic leveling deck and twist-locks (`SYS-ACR-HYD`, `SYS-ACR-LATCH`)**: a `10 kW` electro-hydraulic power pack, pilot-operated counterbalance load-holding valve manifold, and four corner double-acting leveling cylinders (`100 mm` nominal stroke) adjust deck height/attitude at staging and docking lanes, paired with four positive mechanical AR400/4140 twist-lock drop latches with positive engagement switches.
5. **Docking metrology and independent safety chain (`SYS-ACR-SEN`, `SYS-ACR-CTL`, `SYS-ACR-SAF`)**: front and rear `+/-15 mm` docking proximity sensor bars and wheel odometry encoders feed the non-safety-rated drive-by-wire PLC under `ACMS-IF-016` fail-closed leases, while an independent hardwired safety relay chain (`ADR-0002`) enforces perimeter E-stop bumpers, spring-brake release inhibit, and the `DD04-MC-05` crane slew exclusion zone interlock (`ACMS-IF-007`, `ACMS-IF-035`).

## Research workflow notes

- Programmatic concept geometry lives in OpenSCAD (`cad/parameters.scad`, `cad/acms_carrier01_concept.scad`) and in the canonical `hardware/catalog/equipment-database.json` `ACMS-CARRIER-01` entry.
- Physical autonomy is prohibited prior to lifecycle gate `G7`; manual-first commissioning and signed engineering reviews (`G0`..`G6`) remain open and unassessed.
- No dimensional datum, weld size, fastener torque, brake stopping curve, steering knuckle rating, or electrical schematic is released in this Phase 0 concept baseline.

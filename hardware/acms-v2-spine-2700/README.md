<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-V2-SPINE-2700 modular structural service spine bay concept

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-V2-SPINE-2700** (code `V2B`), a standardized `2.40 x 2.20 x 2.70 m` (`2400 x 2200 x 2700 mm`) modular internal structural service spine bay section for the **ACMS-V2** architecture. Nothing here is a validated building structure, fire-rated assembly listing, electrical switchgear certification, or construction drawing. All dimensions, structural margins, fire ratings, and mechanical trade-offs are unvalidated synthetic assumptions with owner review pending.

## Scope and engineering focus

This concept closes legacy ACMS-01 contradictions **`ENG-C04`**, **`ENG-C06`**, **`ACC-014`**, and **`STUDY12-GEOM-DRIFT`** by replacing the legacy wall-recessed `2.10 m` gallery and `ACMS-RAIL-ARM-01` M8 printed-wall anchors with a dedicated internal structural steel service spine:

- **`2.70 m` full clear internal height (`ENG-C04` closed):** Eliminates the legacy `-345 mm` ceiling stack clash, delivering **`+405 mm`** overhead clearance above `1.80 m` modular MEP blades (`0.495 m` hoist/rail/clearance stack) and **`+255 mm`** even above legacy `2.10 m` tall cartridges (`2.445 m` stack).
- **`0 mm` exterior wall recess and `1.50 m` unobstructed clear aisle (`ENG-C06` & `STUDY12-GEOM-DRIFT` closed):** The `2.20 m` transverse module splits cleanly into a `0.10 m` rear structural steel C-channel spine frame (`0 mm` cut into the exterior load-bearing wall), a `0.60 m` internal MEP cartridge bay, and a `1.50 m` column-free clear aisle supporting `M-SERVE` (`0.85 x 0.60 x 1.40 m`) side-approach extraction (`1.20 m` swept envelope -> **`+300 mm`** clear aisle margin).
- **Through-bolted M12 Grade 8.8 steel spine channels (`ACC-014` closed):** Replaces `SF = 1.30` M8 anchors in printed mortar with through-bolted M12 Gr 8.8 steel channel connections (`29.0 kN` capacity vs. `2.942 kN` upper bolt tension under a `250 kg` blade cantilevered at `0.60 m` across `0.50 m` vertical spacing -> **`SF = 9.86 >= 4.0`**).
- **Fire compartmentation and standardized active MEP slots:** Includes `60-minute` fire-rated hinged bay shutters with intumescent seals, a motorized combination fire/smoke damper on the overhead `F-AIR` ventilation trunk (`ACMS-IF-023`), vertically segregated overhead utility lanes (`>= 200 mm` separation, water strictly below power), a `2%` drained floor spill trench, and zero-stacking front-access slots for `<150 g` hermetic R290/CO2 thermal+ERV blades, self-testing Solid-State Circuit Breaker (**SSCB**) cartridges, hydronic/water-heater cartridges, and `10 kW` `48 V 5 kWh` fast-charge docks mating via `ACMS-V2-MANIFOLD-6S`.

## Contents

- `design-inputs.json`: machine-readable conceptual targets, structural/clearance assumptions, and unresolved `TBD` engineering decisions (`DI-V2B-*`).
- `system-breakdown.csv`: functional product structure across steel spine portal frame, unobstructed `1.50 m` aisle, modular cartridge bays, segregated overhead utility lanes, 60-min fire shutters/smoke damper, `<150 g` thermal blade slot, SSCB/DC-busway slot, floor drainage/leak sensing, controls, and independent safety boundary (`SYS-V2B-*`).
- `interface-control.md`: preliminary interface control register defining all ten `IF-V2B-*` structural, aisle, manifold, electrical, hydronic, air, fire-compartmentation, telemetry, and independent safety boundaries mapped to `ACMS-IF-*`, `ACMS-V2-MANIFOLD-6S`, `ACMS-V2-M-SERVE`, and `ADR-0002`.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-V2B-001`..`HZ-V2B-008`) and proposed safety requirements (`SR-V2B-001`..`SR-V2B-010`), all open/unassessed and proposed/unverified.
- `mechanical/load-case-register.csv`: preliminary M12 channel anchor tension, stanchion buckling/bending, overhead clearance & side-approach aisle sweep, 60-min fire shutter thermal distortion, floor drain/spill containment, and seismic storey-drift load cases (`LC-V2B-001`..`LC-V2B-006`), all `TBD` and linked to `AN-V2B-001A`.
- `analysis/AN-V2B-001A-structural-service-spine-screen.md`: worked first-principles SI equations reproducing exact `src/open_construction_equipment/acms_v2_physics.py` clearances (`+405 mm`, `+255 mm`, `+300 mm`), `0 mm` exterior recess, M12 through-bolt `SF = 9.86`, and `HSS 100x100x6 mm` column bending/Euler buckling margins.
- `bom/acms-v2-spine-2700-bom.csv`: generic make/buy concept BOM (`BOM-V2B-*`, compatible with `oce bom --bom hardware/acms-v2-spine-2700/bom/acms-v2-spine-2700-bom.csv --json`) with zero vendor part numbers or commercial quotes.
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `acms_v2_spine_2700_concept.scad`) with kinematic `shutter_open_frac` and `cartridge_pull_frac` preview controls.

## Baseline mechanical architecture (`2.40 x 2.20 x 2.70 m` bay module)

1. **Cantilevered C-frame steel spine structure (`SYS-V2B-STR`)**: three vertical `100 x 100 mm` HSS/C-channel steel portal stanchions along the rear spine wall (`0 mm` exterior wall recess) with floor/ceiling tie-downs and M12 Grade 8.8 through-bolted rail brackets supporting cantilevered `250 kg` cartridges and overhead utility trusses while keeping the entire `1.50 m` floor aisle completely column-free.
2. **Modular MEP bays and `ACMS-V2-MANIFOLD-6S` rear docks (`SYS-V2B-BAY`, `SYS-V2B-THM`, `SYS-V2B-PWR`)**: Bay 1 (`1.0 m` wide) houses an extractable `1.80 m` tall `<150 g` R290/CO2 hermetic thermal + ERV blade cartridge on telescopic rails; Bay 2 (`1.0 m` wide) houses an upper self-testing **SSCB** + Al DC busway cartridge stacked vertically over a modular heat-pump water heater / hydronic manifold cartridge and `10 kW` `48 V 5 kWh` fast-charge dock (zero module-behind-module layering).
3. **Overhead utility lanes, fire shutters, and drainage (`SYS-V2B-UTL`, `SYS-V2B-FIR`, `SYS-V2B-DRN`)**: overhead `48 V / 384 V` Al DC busway strictly `>= 200 mm` above PP-R `F-SUP`/`F-RET` headers; overhead `F-AIR` trunk with motorized 60-min combination fire/smoke damper; `60 mm` thick 60-min fire-rated hinged bay shutters with intumescent seals; and a continuous `2%` sloped floor spill trench with leak sensors below every wet joint.
4. **Controls and independent safety boundary (`SYS-V2B-CTL`, `SYS-V2B-SAF`)**: non-safety OT telemetry/guidance controller separated per `ADR-0002` from hardwired fire-alarm shutter/damper release, SSCB fault trip, hardware leak-sensor valve shutoff, aisle E-stop, and LOTO prove-dead isolation (`ACMS-IF-023`, `ACMS-IF-037`, `ACMS-IF-043`).

## Research workflow notes

- Programmatic concept geometry lives in OpenSCAD (`cad/parameters.scad`, `cad/acms_v2_spine_2700_concept.scad`) and aligns with `ACMS_V2_HARDWARE_PACKAGES` in `src/open_construction_equipment/acms_v2_physics.py`.
- No UL/EN 60-minute fire-endurance furnace listing, signed structural PE stamp, NEC/IEC switchgear listing, or physical **Rig 4** mock-bay demonstration is claimed or released in this Phase 0 concept baseline.

<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-RAIL-ARM-01 overhead gallery rail-arm service unit concept (`DD06-FLT-005`)

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-RAIL-ARM-01** (`DD06-FLT-005`), a `3.2 x 1.2 x 2.1 m` wall-anchored overhead gallery rail-arm service unit with `100 kg` payload capacity, `1.1 m` articulated service reach, M8 wall anchors on a `1.0 m` pitch, UHMWPE-guided trolley, ANSI-80 roller-chain travel drive, `2.2 kW` geared electric drives, and quick-change tool wrist. Nothing here is a validated structural design, anchor engineering release, certified overhead lifting device, or code-compliant building installation. All dimensions, payload ratings, anchor reactions, rail beam sections, and mechanical trade-offs are unvalidated synthetic assumptions with owner review pending.

## Surfaced ACMS R0 corpus contradictions and open engineering gates (preserved unmodified)

This hardware package **intentionally preserves the upstream ACMS R0 corpus unmodified** and explicitly documents two surfaced, unresolved engineering blockers:

1. **`ENG-C04` (2,100 mm gallery ceiling vs. 2,100 mm cartridge + overhead rail-arm stack clash)**: `ACMS-IF-015` sets gallery structural clear ceiling height to `2,100 mm`, while full-height cartridges `DD02-CT-02` (AHU/ERV, `180 kg`) and `DD02-CT-06` (battery buffer, `220 kg`) are `2,100 mm` tall with bay openings of `cell + 25 mm = 2,125 mm` (`-25 mm` deficit before any overhead rail hardware). Adding `ACMS-RAIL-ARM-01`'s `140 mm` overhead rail beam plus `180 mm` trolley stack (`320 mm` total, inside the `150-350 mm` parametric hoist range) leaves only `1,780 mm` clear beneath the trolley — producing a **`-320 mm` headroom deficit** against `2,100 mm` cartridges and **`-345 mm` deficit** against `2,125 mm` bay openings (`-175 to -375 mm` across the parametric range). Resolution requires capping full-height cartridges at `<= 1,800 mm` or raising gallery clear height to `>= 2,500 mm`.
2. **`ACC-014` (M8 wall anchor pullout in 3D-printed concrete cavity walls)**: `architecture-v1.md` s9 (`ACC-014`, echoing `DD06-ACC-007`) specifies `M8` wall anchors on a `1.0 m` pitch at a `150 kg` (`1,471 N`) anchor reaction datum to carry climber and rail-arm loads without a floor prop. When `ACMS-RAIL-ARM-01` handles `100 kg` dynamically (`1,226 N`) at `1.1 m` cantilevered reach (`1,348 N*m` payload moment plus trolley/arm deadweight), per-bracket vertical shear exceeds the `150 kg` datum (`1.32x`) and closely spaced M8 tension anchors risk concrete cone breakout / interlayer delamination in unreinforced 3D-printed concrete cavity walls (`250 mm` shell + `50 mm` cavity + `12 mm` skin, cf. `ENG-C06`) unless backed by continuous steel ledger channels / cast-in structural embeds verified by `ACMS-G3` pullout tests.

## Contents

- `design-inputs.json`: machine-readable conceptual targets (`3.2 x 1.2 x 2.1 m`, `100 kg`, `1.1 m` reach, `1.0 m` M8 anchor pitch), actuation/safety assumptions, and unresolved `TBD` engineering decisions (`DI-ARA-*`).
- `system-breakdown.csv`: functional product structure for the HSS stanchions/overhead rails, M8 wall-anchor mounts, UHMWPE wear guides, ANSI-80 trolley drive, articulated service arm & quick-change wrist, sensing, SF1 controller, and independent SF0 catch-line / E-stop chain.
- `interface-control.md`: preliminary interface control register defining all ten `IF-ARA-*` mechanical, electrical, data, and safety boundaries mapped to `ACMS-IF-*`, `ACC-014`, `ENG-C04`, `ADR-0002`, and `SF0`/`SF1`.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-ARA-001`..`HZ-ARA-008`, all `Open unassessed`) and proposed safety requirements (`SR-ARA-001`..`SR-ARA-010`, all `proposed unverified`).
- `mechanical/load-case-register.csv`: preliminary ceiling-clearance, M8 printed-wall anchor pullout, rail bending, arm cantilever, trolley chain/UHMWPE wear, and catch-line arrest load cases (`LC-ARA-001`..`LC-ARA-006`, all `TBD`) linked to `AN-ARA-001A`.
- `analysis/AN-ARA-001A-overhead-rail-anchor-clearance-screen.md`: deterministic SI screening equations for `ENG-C04` ceiling stack deficit, `ACC-014` M8 anchor pullout / cone breakout, HSS `140 x 90 x 6.3 mm` rail bending and `L/360` deflection, ANSI-80 drive / UHMWPE `PV`, and catch-line dynamic drop arrest.
- `bom/acms-rail-arm01-bom.csv`: generic make/buy concept BOM (`BOM-ARA-*`, aligned 1:1 with all 9 `ACMS-RAIL-ARM-01` `part_usages` in `hardware/catalog/equipment-database.json` plus TBD trolley weldment, service-arm mast, and passive catch-line items; zero vendor part numbers or quotes).
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `acms_rail_arm01_concept.scad`) with `trolley_x_frac` and `arm_extend_frac` kinematic previews.

## Baseline mechanical architecture

1. **Wall-anchored HSS stanchions and twin overhead rails (`SYS-ARA-STR`, `SYS-ARA-ANC`)**: four HSS stanchion posts (`110 mm` section), `1.0 m`-pitch M8 wall-anchor brackets along the back gallery wall datum (`ACC-014`), twin `140 x 90 mm` overhead longitudinal rails spanning `3.2 m` up to the `2.10 m` ceiling datum, cross tie-beams, and bolted mechanical end stops.
2. **UHMWPE-guided overhead trolley and ANSI-80 travel drive (`SYS-ARA-GUI`, `SYS-ARA-TRL`)**: twin-beam overhead trolley carriage (`800 mm` length, `1,200 mm` preview stroke) sliding on sacrificial UHMWPE linear wear strips (`PART-GUIDE-UHMWPE-RAIL`), driven by an ANSI-80 roller-chain loop (`PART-CHAIN-80-DRIVE`) and `2.2 kW` geared electric drives (`PART-ELC-MOTOR-2KW`) with fail-safe holding brakes.
3. **Articulated service arm and quick-change tool wrist (`SYS-ARA-ARM`)**: vertical `840 mm` mast with telescoping/articulated forearm reaching `1.1 m` (`100 kg` target) into high gallery bays and terminating in a quick-change tool-magazine wrist (`PART-QA-COUPLER-PLATE`, `DD06-FLT-007` six-tool magazine).
4. **Independent SF0 safety chain and passive catch-line (`SYS-ARA-SAF`)**: hardwired dual-channel E-stop box, overhead passive steel catch-line drop arrestor (`DD06 s4.8`), fail-safe holding brakes, and dual hardware end-of-travel limits remain strictly independent from the `SF1` PLC node (`SYS-ARA-CTL`) per `ADR-0002`.

## Research workflow notes

- Programmatic geometry lives in OpenSCAD (`cad/parameters.scad`, `cad/acms_rail_arm01_concept.scad`) and in the canonical `hardware/catalog/equipment-database.json` entry `ACMS-RAIL-ARM-01`.
- No anchor embedment, weld specification, fastener torque, ceiling clearance waiver, or overhead lifting certification is released in this R0 concept baseline.

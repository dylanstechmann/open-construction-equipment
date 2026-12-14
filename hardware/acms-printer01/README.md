<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-PRINTER-01 portal 3D concrete printer gantry concept (DD04-MC-03)

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-PRINTER-01** (`DD04-MC-03`), a compact open-source `6.0 x 3.0 x 4.0 m` portal 3D concrete printer gantry for the ACMS-01 automated construction machine suite. Nothing here is a validated structural design, fabrication release, certified concrete-printing system, or code-compliant construction machine. All dimensions, travel speeds, repeatability targets, motor powers, extrusion rates, and mechanical trade-offs are unvalidated synthetic assumptions with owner review pending.

## Scope and engineering focus

This concept focuses exclusively on **mechanical engineering, portal frame stiffness vs. repeatability, linear actuation and drive chains, programmatic open-source CAD, shared-part interchangeability across OCE equipment, and independent protective safety boundaries** for theoretical creation and research. Commercial distribution, building permitting, structural code certification, and physical autonomous operation are intentionally out of scope.

## Contents

- `design-inputs.json`: machine-readable conceptual targets, actuation assumptions, and unresolved `TBD` engineering decisions (`DI-APR-*`).
- `system-breakdown.csv`: functional product structure for gantry structure, linear guidance, translating X-bridge, vertical Z-printhead mast, concrete umbilical, controls, sensing, and independent safety interlocks.
- `interface-control.md`: preliminary interface control register defining all ten `IF-APR-*` mechanical, concrete-delivery, electrical, metrology/data, and independent safety boundaries mapped to `ACMS-IF-*` and `ADR-0002`.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-APR-001`..`HZ-APR-008`) and proposed safety requirements (`SR-APR-001`..`SR-APR-010`), all open/unassessed and proposed/unverified.
- `mechanical/load-case-register.csv`: preliminary structural, chain-drive, wind-overturning, extrusion, and thermal/settlement load cases (`LC-APR-001`..`LC-APR-006`) linked to `AN-APR-001A`.
- `analysis/AN-APR-001A-portal-gantry-extrusion-screen.md`: deterministic SI equations for X-rail bending/deflection, ANSI-80 drive chain tension and power, 15 m/s wind overturning, and 5 m^2/h dual-bead volumetric flow vs. 30 kW peak budget (`PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine printer01 --json`).
- `bom/acms-printer01-bom.csv`: generic make/buy concept BOM (compatible with `oce bom --bom hardware/acms-printer01/bom/acms-printer01-bom.csv`) aligned 1:1 with `ACMS-PRINTER-01` `part_usages` in `hardware/catalog/equipment-database.json` with zero vendor part numbers or commercial quotes.
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `acms_printer01_concept.scad`) with kinematic X-bridge and Z-mast preview controls.

## Baseline mechanical architecture (`6.0 x 3.0 x 4.0 m` compact print cell)

The reference concept frames a compact single-cell concrete-printing gantry derived from ACMS-01 class `DD04-MC-03` (`30 kW` peak draw, `+/-3 mm` repeatability target, `1.2 m/s` max travel speed, `~5 m^2/h` printed cavity-wall rate):

1. **Portal structural frame (`SYS-APR-STR`)**: four bolted HSS steel corner columns on anchored baseplates supporting dual longitudinal overhead X-rails and two end tie-beams sized conceptually around a `6.0 x 3.0 x 4.0 m` envelope (requiring an `18 x 14 m` build cell with a `3 m` fenced exclusion ring on site).
2. **Translating X-bridge and guidance (`SYS-APR-BRG`, `SYS-APR-GUI`)**: twin overhead carriage beams and end trucks gliding on sacrificial **UHMWPE polymer linear wear strips** driven by dual **5.5 kW VFD gearmotors** coupled to **ANSI #80-class roller-chain linear drive loops** (sharing drive components with `OCE-MPG-01` and other OCE concepts).
3. **Vertical Z-printhead mast and concrete delivery (`SYS-APR-ZHD`, `SYS-APR-HYD`)**: guided vertical Z-mast powered by a **2.2 kW drive motor with fail-safe mechanical holding brake**, carrying a rotary concrete extruder/auger head, `60 mm` conceptual bead nozzle, and flexible delivery/flush umbilical fed by edge batcher `ACMS-BATCHER-01` (`ACMS-IF-031`).
4. **Controls, metrology, and independent safety boundary (`SYS-APR-CTL`, `SYS-APR-SEN`, `SYS-APR-SAF`)**: open-source 3-axis sequencing PLC and laser-tracker/bead-profile sensing (`ACMS-IF-008`/`009`/`010`) remain strictly non-safety-rated and separated from the hardwired perimeter light-curtain, fence-gate, and dual-channel E-stop safety relay chain (`ADR-0002`, `ACMS-IF-036`, `PLr d` target).

## Research workflow notes

- Programmatic concept geometry lives in OpenSCAD (`cad/parameters.scad`, `cad/acms_printer01_concept.scad`) alongside the canonical `hardware/catalog/equipment-database.json` showroom model.
- No structural weld size, HSS wall thickness, anchor rating, drive brake rating, concrete mix formulation, or functional-safety performance level is released in this Phase 0 concept baseline.

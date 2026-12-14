<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-BATCHER-01 edge batcher, mixer, and concrete pump skid concept (DD04-MC-11)

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-BATCHER-01** (`DD04-MC-11`), a `4.2 x 2.2 x 3.6 m` integrated edge concrete batching, continuous mixing, and pumping skid bridging bulk dry-binder supply (`S2`/`S3`) to the `ACMS-PRINTER-01` (`DD04-MC-03`) concrete printing cell. Nothing here is a validated structural silo design, pressure-vessel calculation, certified concrete pump, or environmental discharge permit. All capacities, pumping rates, power budgets, wear-liner specifications, and mechanical trade-offs are unvalidated synthetic assumptions with owner review pending.

## Scope and engineering focus

This concept focuses exclusively on **mechanical engineering, skid and silo structural framing, powder-auger and paddle-mixer drives, hydraulic S-valve concrete pumping, closed-loop washout containment, programmatic open-source CAD, shared-part interchangeability across OCE equipment, and independent protective safety interlocks** for theoretical creation and research. Commercial distribution, pressure-equipment certification, municipal washout permitting, and physical autonomous plant operation are intentionally out of scope.

## Contents

- `design-inputs.json`: machine-readable conceptual targets, actuation assumptions, and unresolved `TBD` engineering decisions (`DI-ABT-*`).
- `system-breakdown.csv`: functional product structure for heavy skid deck, 4-post silo frame, vertical binder silo and screw auger, paddle mixer, concrete pump, 10 kW S-valve HPU, process water and washout tanks, batching PLC, sensing, and independent safety interlocks.
- `interface-control.md`: preliminary interface control register defining all ten `IF-ABT-*` mechanical, hydraulic/slurry, electrical, data/telemetry, and independent safety boundaries mapped to `ACMS-IF-*` and `ADR-0002`.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-ABT-001`..`HZ-ABT-008`) and proposed safety requirements (`SR-ABT-001`..`SR-ABT-010`), all open/unassessed and proposed/unverified.
- `mechanical/load-case-register.csv`: preliminary silo Janssen pressure, column buckling, skid bearing, mixing/pumping hydraulics, and discharge-chute load cases (`LC-ABT-001`..`LC-ABT-006`) linked to `AN-ABT-001A`.
- `analysis/AN-ABT-001A-silo-mixer-pump-screen.md`: deterministic SI screening equations for 4-post silo column axial/Euler buckling and baseplate bearing, empty-silo wind overturning, 20 m^3/h pump power vs. 45 kW connected load, and first-order Buckingham-Reiner Bingham plastic hose delivery drop (`PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine batcher01 --json`).
- `bom/acms-batcher01-bom.csv`: generic make/buy concept BOM (compatible with `oce bom --bom hardware/acms-batcher01/bom/acms-batcher01-bom.csv`) aligned 1:1 with `ACMS-BATCHER-01` `part_usages` in `hardware/catalog/equipment-database.json` with zero vendor part numbers or commercial quotes.
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `acms_batcher01_concept.scad`) with deploying discharge-chute and mixer-rotor preview controls.

## Baseline mechanical architecture (`4.2 x 2.2 x 3.6 m` build-cell edge skid)

The reference concept integrates bulk binder storage, gravimetric batching, continuous mixing, concrete pumping, and closed-loop washout on a compact `9.24 m^2` heavy steel skid (`14.0 m^2` pad allocation adjacent to the `S4` build cell):

1. **Heavy steel skid and 4-post silo frame (`SYS-ABT-SKD`, `SYS-ABT-STR`)**: welded heavy plate/HSS structural skid deck (`4.2 x 2.2 m`) with lifting/anchor lugs supporting four braced `160 x 160 x 9.5 mm` HSS silo columns (`1.42 m` clear height) and a bolted mounting flange ring sized conceptually for the `30 t` binder storage target (`DI-ABT-SILO-001`; note that full `30 t` dry binder bulk volume exceeds the compact `3.6 m` transportable day-bin shell and requires an on-site extension or nurse silo, while `AN-ABT-001A` screens column load at the full `36.5 t` filled gross mass).
2. **Binder screw-auger and continuous paddle mixer (`SYS-ABT-SIL`, `SYS-ABT-MIX`)**: cylindrical + conical steel binder silo discharging through a `5.5 kW` inclined screw-auger feeder into a `15 kW` continuous paddle mixer drum fitted with bolt-on **AR400 abrasion-resistant wear liners** and an interlocked safety hopper grate.
3. **Concrete pump and 10 kW hydraulic S-valve HPU (`SYS-ABT-PMP`, `SYS-ABT-HPU`)**: `15 kW` concrete pump drive coupled to a **10 kW electro-hydraulic S-valve and hopper-agitator power pack** (sharing nominal HPU and directional valve-block concepts with `OCE-CTL-01` and `OCE-MPG-01`) targeting up to `20 m^3/h` continuous delivery (`ACMS-IF-031`) within a `45 kW` connected load envelope (`DI-ABT-PWR-001`).
4. **Process water, enclosed washout bay, controls, and independent safety (`SYS-ABT-WAT`, `SYS-ABT-CTL`, `SYS-ABT-SEN`, `SYS-ABT-SAF`)**: `3.0 m^3` process water supply (with backflow prevention per `ACMS-IF-024`) and `2.0 m^3` enclosed alkaline-slurry washout settling bay (`ACMS-IF-019b`) paired with a non-safety-rated gravimetric batching PLC (`SYS-ABT-CTL`) strictly separated from the hardwired hopper-grate interlock and dual-channel E-stop safety relay chain (`ADR-0002`, `ACMS-IF-036`).

## Research workflow notes

- Programmatic concept geometry lives in OpenSCAD (`cad/parameters.scad`, `cad/acms_batcher01_concept.scad`) alongside the canonical `hardware/catalog/equipment-database.json` showroom model.
- No silo shell plate thickness, weld joint efficiency, concrete mix formulation, hydraulic relief setting, or environmental washout permit is released in this Phase 0 concept baseline.

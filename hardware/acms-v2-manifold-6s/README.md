<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-V2-MANIFOLD-6S universal 6-service blind-mate manifold concept

**CONCEPT ONLY -- NOT READY TO BUILD OR OPERATE.** This directory defines an AI-assisted personal hobby and engineering research concept for **ACMS-V2-MANIFOLD-6S** (code `V2M`), a standardized `0.40 x 0.30 x 0.14 m` (`400 x 300 x 140 mm`) universal 6-service blind-mate compliant coupler plate for the **ACMS-V2** architecture. Nothing here is a validated pressure-retaining coupling, certified electrical connector, fabrication release, or code-compliant building interface. All dimensions, actuation forces, capture tolerances, seal lifetimes, and mechanical trade-offs are unvalidated synthetic assumptions with owner review pending.

## Scope and engineering focus

This concept closes ACMS-01 contradiction **`ENG-C08`** (legacy 7 coupler families vs. 6 tested vs. a 4-port-plus-condensate plate leaving `F-AIR` and `F-REF` unallocated) by replacing the legacy 4-port plate and `ACMS-IF-011/012` ambiguity with a single mechanically keyed, robot- and human-serviceable 6-service blind-mate interface:

- **Indoor `F-REF` permanently dropped:** Zero field-broken indoor refrigerant couplings are permitted. Thermal blades use factory-sealed `<150 g` R290/CO2 hermetic monobloc heat-pump modules (`EPA-608` exempt class), exchanging thermal energy exclusively through dry-break hydronic (`F-SUP`/`F-RET`) and ventilation (`F-AIR`) ports.
- **Six geometrically keyed services on one `400 x 300 x 140 mm` plate:** `F-PWR` (with first-make / last-break PE ground pin and last-make SSCB interlock pilot), `F-DATA` (isolated low-voltage telemetry/control bus), `F-SUP` (dry-break supply), `F-RET` (distinctly keyed dry-break return), `F-CON` (low-datum gravity/pumped condensate drain above a drained drip tray), and `F-AIR` (large-bore dry EPDM compression-gasket air port).
- **Blind-mate compliance and low-effort latching:** Four tapered alignment cones funnel `+/-10 mm` gross cartridge approach misalignment down to `+/-0.2 mm` precision dowel lock across a 6-DOF elastomeric/flexure floating plate, latched over-center by a dual-eccentric cam lever requiring `<= 120 N` actuation force with `< 5 mL` combined dry-break uncoupling spill (`Rig 1` physical bench proof required across `1,000` cycles).

## Contents

- `design-inputs.json`: machine-readable conceptual targets, actuation assumptions, and unresolved `TBD` engineering decisions (`DI-V2M-*`).
- `system-breakdown.csv`: functional product structure across fixed backplate, 6-DOF compliant floating plate, alignment cones, cam-lever latch, power/data couplers, hydronic/condensate dry-break couplers, `F-AIR` compression port, diagnostic test ports/drip tray, and independent safety interlocks (`SYS-V2M-*`).
- `interface-control.md`: preliminary interface control register defining all ten `IF-V2M-*` mechanical, electrical, data, hydronic, condensate, air, commissioning-test, and independent safety boundaries mapped to `ACMS-IF-011`, `ACMS-IF-012`, `ACMS-IF-013`, `ACMS-IF-043`, `DD05-KEY-001/-002`, and `ADR-0002`.
- `safety/hazard-register.csv` and `safety/safety-requirements.csv`: concept-only seed hazard register (`HZ-V2M-001`..`HZ-V2M-008`) and proposed safety requirements (`SR-V2M-001`..`SR-V2M-010`), all open/unassessed and proposed/unverified.
- `mechanical/load-case-register.csv`: preliminary alignment-cone jamming, cam-lever insertion force, 1.5x hydrostatic proof-pressure bending, 1,000-cycle wear, thermal-expansion, and seismic/vibration retention load cases (`LC-V2M-001`..`LC-V2M-006`), all `TBD` and linked to `AN-V2M-001A`.
- `analysis/AN-V2M-001A-universal-6s-blind-mate-screen.md`: worked first-principles SI equations matching `src/open_construction_equipment/acms_v2_physics.py` for tapered-cone capture/anti-jamming, cam-lever mechanical advantage (`<= 120 N`), first-make ground/pilot sequencing, `< 5 mL` dry-break spill estimation, and 1.5x proof-pressure plate stress.
- `bom/acms-v2-manifold-6s-bom.csv`: generic make/buy concept BOM (`BOM-V2M-*`, compatible with `oce bom --bom hardware/acms-v2-manifold-6s/bom/acms-v2-manifold-6s-bom.csv --json`) with zero vendor part numbers or commercial quotes.
- `cad/`: parametric CERN-OHL-S-2.0 OpenSCAD envelope visualization (`parameters.scad`, `acms_v2_manifold_6s_concept.scad`) with kinematic `mate_gap_frac` and `cam_lock_frac` preview controls.

## Baseline mechanical architecture (`400 x 300 x 140 mm`)

1. **Fixed spine plate and floating compliant plate (`SYS-V2M-PLT`, `SYS-V2M-CMP`)**: secondary-recycled 6061-T6 aluminum mating plates (`18 mm` nominal concept thickness) coupled via four vulcanized elastomer 6-DOF compliance isolators on the cartridge side so `M-SERVE` (`+/-10 mm` docking envelope) transfers zero parasitic bending moment into the fluid or electrical contacts.
2. **Tapered alignment cones and dual-eccentric cam latch (`SYS-V2M-ALG`, `SYS-V2M-CAM`)**: four hardened tapered guide cones (`36 mm` base, `14 mm` tip, `32 mm` height) guide into chamfered bronze/steel receiver bushings to `+/-0.2 mm` concentricity before any seal or electrical pin engages; a `170 mm` U-bail cam lever pulls the plates home over-center at `~60 N` nominal (`<= 120 N` ceiling).
3. **Gravity-segregated 6-service port array (`SYS-V2M-ELC`, `SYS-V2M-HYD`, `SYS-V2M-AIR`)**: `F-PWR` (first-make PE ground, IP2X shroud, recessed pilot) and `F-DATA` occupy the upper dry zone (`+Y`), strictly above `F-SUP`, `F-RET`, and low-datum `F-CON` (`-Y`) over a drained `120 mL` drip tray with leak sensor, while large-bore `F-AIR` (`96 mm` OD compression ring) occupies the `+X` bay side.
4. **Commissioning diagnostic ports and independent safety boundary (`SYS-V2M-TST`, `SYS-V2M-SAF`)**: integral 1.5x proof-pressure test tap, 500 V DC insulation test socket, drip-cup leak detector, and dual hardware mate/cam-lock interlock switches hardwired to the bay SSCB and motorized isolation valves independently of non-safety telemetry (`ADR-0002`).

## Research workflow notes

- Programmatic concept geometry lives in OpenSCAD (`cad/parameters.scad`, `cad/acms_v2_manifold_6s_concept.scad`) and aligns with `ACMS_V2_HARDWARE_PACKAGES` in `src/open_construction_equipment/acms_v2_physics.py`.
- No seal compound certification, UL/IEC connector dielectric listing, potable-water NSF-61 approval, or 1,000-cycle Rig 1 endurance test is claimed or released in this Phase 0 concept baseline.

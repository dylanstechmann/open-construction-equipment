<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-QUARRY-PLANT-01 — Modular Surface Quarry & Spoil Processing Fleet (Concept Only)

**Status:** Phase 0 conceptual design (`R0`, `SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `physicalValidationPerformed: false`, `fabricationRelease: false`). All values are AI-authored synthetic concept targets with owner review pending.

## Fleet Scope

Unifies five road-width-legal (`<= 2.40 m` width, `6.8–17.5 t` operating skid mass; note `26.8–37.5 t` gross tractor-lowboy combinations require route/bridge clearance on posted `20 t` rural bridges, and `OCE-CRUSH-JAW-01` removes swappable LFP packs/feeder skid for `<= 36.3 t` federal limits) battery/shore-electric surface quarrying and bunker-spoil processing machines sharing OCE modular parts:

1. `OCE-QUARRY-DRILL-01`: Tracked surface rock drill (`45-76 mm`, `6 m` depth) & non-explosive `350 t` hydraulic wedge splitter (`38 t/h`, `20 kW`).
2. `OCE-CRUSH-JAW-01`: Mobile `600 x 400 mm` tracked electric primary jaw crusher (`45 t/h`, `45 kW` jaw drive / `56 kW` total connected incl. feeder & belt).
3. `OCE-CRUSH-SEC-01`: Mobile secondary cone/VSI aggregate & manufactured-sand crusher (`35 t/h`, `45 kW` rotor/cone drive / `55 kW` total connected).
4. `OCE-SCREEN-WASH-01`: 3-deck vibrating screener, rotary trommel & closed-loop sand-washer dewatering skid (`60 t/h` dry / `30 t/h` wet, `85%` water recycle).
5. `OCE-STACK-CONV-01`: Tracked `15 m` radial stacker conveyor (`120 t/h`).

## Contents

- `bom/oce-quarry-plant01-bom.csv`: Consolidated conceptual BOM across the 5 quarry/processing machines (`TBD` physical release).
- `cad/parameters.scad` and `cad/oce_quarry_plant01_concept.scad`: `CERN-OHL-S-2.0` parametric concept CAD (`render_mode`: `"full"`, `"rock_drill"`, `"jaw_crusher"`, `"sec_crusher"`, `"screener_washer"`, `"stacker_conveyor"`). Excluded from Apache-2.0 wheels.

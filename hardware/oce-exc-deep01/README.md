<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-EXC-DEEP-01 — Deep-Reach Electric Excavator & Rock-Breaker Carrier (Concept Only)

**Status:** Phase 0 conceptual design (`R0`, `SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `physicalValidationPerformed: false`, `fabricationRelease: false`). All values are AI-authored synthetic concept targets with owner review pending.

## Engineering Purpose

Closes the two quantified `OCE-EXC-01` shortfalls against `BUNKER-01` (`3.65 m` cut depth, `80.0 kWh` modeled `BW-008` allowance) and resolves the `M-EARTH` (`1.85 m` compact loader boom) vs. deep-pit excavation contradiction:

- **Dig depth:** `4.85 m` max dig depth (`+1.20 m` margin over `3.65 m` `BUNKER-01` cut, vs. `-1.15 m` shortfall on `OCE-EXC-01`), `7.20 m` max ground reach, `4.60 m` dump height.
- **Usable battery energy:** `4 x 30 kWh = 120 kWh` nominal modular LFP bank (`91.8 kWh` usable @ 85% DoD x 90% discharge, `+11.8 kWh` margin over `80.0 kWh` `BW-008` allowance).
- **Auxiliary rock-breaking mode:** Dedicated `30 kW` combined electro-hydraulic pump manifold supporting `1,200 J` hydraulic breaker or `350 t` non-explosive hydraulic wedge splitter on rural bedrock cuts.

## Contents

- `bom/oce-exc-deep01-bom.csv`: Conceptual non-procurement BOM mapped to shared `equipment-database.json` parts (`TBD` physical release).
- `cad/parameters.scad` and `cad/oce_exc_deep01_concept.scad`: `CERN-OHL-S-2.0` parametric concept envelope (`render_mode`: `"full"`, `"breaker_mode"`, `"lfp_counterweight"`). Excluded from Apache-2.0 wheels.

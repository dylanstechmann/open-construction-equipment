<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-QUARRY-PLANT-01 Concept OpenSCAD CAD

Visualization-only parametric `CERN-OHL-S-2.0` CAD envelope (`R0`, non-fabrication, excluded from Apache-2.0 wheels).

## Inspection Modes (`-D render_mode=...`)

- `"full"` (default): Complete inline pit-to-stockpile surface quarry & aggregate processing train (`rock_drill -> jaw_crusher -> sec_crusher -> screener_washer -> stacker_conveyor`).
- `"rock_drill"`: Isolated `OCE-QUARRY-DRILL-01` tracked bench drill & hydraulic splitter.
- `"jaw_crusher"`: Isolated `OCE-CRUSH-JAW-01` primary electric jaw crusher (`600 x 400 mm`).
- `"sec_crusher"`: Isolated `OCE-CRUSH-SEC-01` secondary cone/VSI crusher.
- `"screener_washer"`: Isolated `OCE-SCREEN-WASH-01` 3-deck vibrating screener & closed-loop sand washer.
- `"stacker_conveyor"`: Isolated `OCE-STACK-CONV-01` tracked radial stacker conveyor.

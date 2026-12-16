<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-FEEDSTOCK-CELLS - Stage 1-3 Containerized Solar Feedstock-to-Part Micro-Factory Cells

**Status:** `AGENT_AUTHORED_UNREVIEWED` / `concept-only-not-ready-to-build-or-operate` (Readiness `R0`/`R1` only; zero physical pilot cells built or tested).

## Purpose
`ACMS-V2-FEEDSTOCK-CELLS` specifies the 5 standardized ISO 40-ft (`12.19 x 2.44 m` bay pitch: `9.27 m` insulated process cell shell + integrated `2.52 m` East Stage 2 pod dock, `2.89 m` top roof height) autonomous solar-powered feedstock-to-part cells arranged in a `12.19 x 12.20 x 3.20 m` regional hub yard alongside Stage 2 `20-ft` ISO bulk storage pods and Stage 3 autonomous `20 t`-gate electric transport:
1. **Cell C1 (`1.50 MW`, `780 C`, `70%` heat recuperation):** Solar-electric LC3 clay flash calciner (produces metakaolin pozzolan blended with separately sourced lime/clinker rather than `1,450 C` clinkering) + mineral insulation precursor & burnish mill (`40.28 MWh`, `63.0 t`, `26.85 h` per V2 mansion).
2. **Cell C2 (`0.85 MW`, `1,580 C`):** Modular induction scrap-steel caster, cold wire-drawing & `1,860 MPa` PT-strand line + secondary copper wire (`18.50 MWh`, `4.68 t`, `21.76 h`), with honest inline OES chemistry routing (`0.78-0.85% C` -> `1,860 MPa` `>= 1,395 MPa` proof; `0.55-<0.78% C` -> `1,450 MPa` derate `>= 1,087.5 MPa` proof, `+1.27 t / +4.95 MWh`; mild scrap quarantined).
3. **Cell C3 (`1.00 MW`):** Secondary `6061/6063` Al extrusion (`0.35 MW`, `8 MN` press) + all-electric `1,350 C` recycled cullet glazing cassette line (`0.65 MW`, `30.56 h` hub bottleneck cell).
4. **Cell C4 (`0.70 MW`):** Recycled PP-R/HDPE twin-screw pipe/geomembrane extrusion (`0.42 MW`) + dry-EPDM compression gasket molding (`0.28 MW`, `26.79 h`).
5. **Cell C5 (`0.35 MW`):** Automated active-MEP cartridge fabrication, sanitary fittings/preforms (final mineral-cast sanitary finished on-site by `M-PRESS` or at hub), `<150 g` R290 charging & burn-in (`23.95 h`), explicitly separating compact purchased commodity sub-components (`~35 kg`/mansion: SiC SSCB dies, mini-compressors, BLDC stators, LEDs, mmWave/NIR sensors).

Paired with a `5.0 MWp` dedicated solar PV + `20 MWh` thermal-sand/LFP buffer (`27.5 MWh/day`), one regional hub outputs **70.3 V2 Mansions/yr** (`5.19 d/mansion`, `5` ISO pods vs `43` legacy DD03 trucks = `8.60x` cut, closed-loop energy+mineral+OEM-IC floor `$3,040-$4,467` = `$0.47-$0.69/sq ft`) or **242.6 V1 Houses/yr** (`1.50 d/house`, `$1,150-$1,563`).

## Package Index
- `design-inputs.json`, `interface-control.md`, `system-breakdown.csv`, `bom/acms-v2-feedstock-cells-bom.csv`
- `mechanical/load-case-register.csv`, `safety/hazard-register.csv`, `safety/safety-requirements.csv`
- `analysis/AN-V2FC-001A-solar-feedstock-cells-screen.md`
- `cad/` - 2-manifold OpenSCAD yard assembly (`acms_v2_feedstock_cells_concept.scad`, `parameters.scad`)
- `drawings/` - deterministic SVGs (`DWG-FC-01..03.svg`)
- `protocol/` - `CELLS-TEST-PROTOCOL.md` & 18-column `run-record-template.csv`.

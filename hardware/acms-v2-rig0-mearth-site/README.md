# ACMS-V2-RIG0-MEARTH-SITE -- Rig 0 (`M-EARTH`) Multi-Soil Site-Variability & Foundation Proof Bay

Status: `concept-only-not-ready-to-build-or-operate` (`AGENT_AUTHORED_UNREVIEWED`, `acceptanceStatus: NOT_ASSESSED`, `physicalValidationPerformed: false`).

## Purpose

Closes the final unverified ACMS-V2 super-machine (`M-EARTH`) before site deployment by establishing a `6.00 x 4.50 x 2.80 m` multi-soil proof bay testing autonomous site preparation, foundation verification, and inline feedstock qualification across 6 canonical North American site archetypes:

- `S1_midwest_silty_loam` -- 2.0 deg grade, compacted pad, 94% usable local earth, 7.0% LC3.
- `S2_texas_expansive_clay` -- PI=44 expansive CH clay, helical screw-piles + void-form slab, 10.0% LC3 + sand trim.
- `S3_florida_high_wt_sand` -- WT=0.80 m coastal sand, Dupuit-Thiem sump dewatering (`2.318 L/s`), helical piles, elevated plinth.
- `S4_rocky_boulder_slope` -- 10.5 deg hillside, 1.5 m frost depth, bench-cut terracing, `12 kW` rock breaker, insulated frost skirt.
- `S5_southwest_caliche_hardpan` -- 32 MPa caliche crust, `45 L/min @ 21 MPa` rock-breaker pre-fracturing, 96% feedstock recovery.
- `S6_pnw_wet_glacial_till_peat` -- 0.75 m `TOC=8.5%` peat overburden rejected & stripped by inline NIR/XRF, wet till dried + helical piles.

## Key Analytical Targets (Unreviewed)

- Redundant 3-circuit spring braking on 15% grade (`1.11 m/s` auto `0.504 m <= 1.20 m`; `1.67 m/s` manual `0.980 m <= 1.20 m`).
- Static & `+0.25 g` dynamic lateral rollover stability (`4,200 kg` crawler + `900 kg` boom over `1.80 m` outer stance -> `z_cg = 0.956 m`, `SF_roll_dyn = 1.838 >= 1.50` at 8.53 deg, `1.563 >= 1.50` at 12.0 deg IMU cutoff).
- Hoyt-Clemence helical screw-piles (`K_t = 23 m^-1`, `16.0 kNm` install <= `22.0 kNm` stall -> `Q_ult = 368 kN`, `39` V2 piles `SF = 2.263`, `144` V3 18 MN allowable uplift anchors @ `125.12 kN` `FS = 2.0`, reconciled with `acms_v2_compiler.py`) plus `300 mm` `25 kN` hydraulic plate-load proof (`353.68 kPa`) and `DCP <= 15 mm/blow`.
- Hard subsurface GPR/EM utility exclusion (`>= 0.50 m` standoff) and closed-shutter NIR/XRF qualification (`TOC <= 2.0%`, `SO4 <= 0.50%`).

## Package Contents

- `design-inputs.json` -- Parametric design inputs and open `TBD` physical validation rows.
- `interface-control.md` -- Mechanical, electrical/PTO, utility-locate, NIR/XRF, and safety ICD.
- `system-breakdown.csv` -- Subsystem hierarchy.
- `bom/acms-v2-rig0-bom.csv` -- Concept bill of materials (unreleased).
- `mechanical/load-case-register.csv` -- Analytical load cases (`LC-V2R0-001..004`).
- `safety/hazard-register.csv` & `safety/safety-requirements.csv` -- Hazard & independent safety requirements per `ADR-0002`.
- `analysis/AN-V2R0-001A-mearth-site-variability-screen.md` -- Engineering calculation screen note.
- `protocol/RIG0-TEST-PROTOCOL.md` & `protocol/run-record-template.csv` -- 26-record physical proof protocol.
- `drawings/DWG-R0-01..03.svg` -- Deterministic pure-ASCII vector engineering sheets.
- `cad/` -- Parametric 2-manifold OpenSCAD concept envelope (`6000 x 4500 x 2800 mm`).

## CLI Usage

```bash
oce acms-v2 --rig0 --json
oce acms-v2 --rig0 --rig0-data examples/acms-v2-rig0/synthetic-self-test-records.csv --json
```

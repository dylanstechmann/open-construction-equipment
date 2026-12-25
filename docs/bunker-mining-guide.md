<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Wave 32 Multi-Scale Bunker, Surface Quarry & Compact Underground Mining Guide

> **STATUS: CONCEPT ONLY (`SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `UNREVIEWED`)** — AI-authored pure-stdlib engineering trade-study for a personal hobby and learning project. Zero physical validation, zero supplier quotes (`USD_SYNTHETIC_UNQUOTED`), zero geotechnical or structural engineering sign-off, zero occupancy/construction/mining authority, and zero concealment or tax-evasion advice.

**CLI entry point:** `oce bunker-mining` (wheel-runnable for analysis JSON + 6 SVG blueprints `DWG-BM-01..06`; source-only `--studio` / `--check` for [`docs/bunker-mining-studio.html`](bunker-mining-studio.html))  
**Schema:** `schemas/bunker-mining-result.schema.json` (Draft 2020-12 strict closed schema, `open-construction-equipment/bunker-mining/1`)  
**3D CAD packages (`CERN-OHL-S-2.0`, `R0`):** `hardware/oce-exc-deep01/`, `hardware/oce-quarry-plant01/`, `hardware/oce-mine-underground01/`, `hardware/bunker-multiscale/`

---

## 1. Multi-Scale Bunker Parametric Sizing & `BUNKER-01` Boundary

Legacy `projects/bunker01/` inputs, default `oce bunker` 5-artifact outputs, and downstream `operating-handoff`, `operating-cycles`, and `settlement-001..007` SHA-256 locks remain strictly unmodified and **non-habitable** (`BG-001..BG-015` unresolved).

Wave 32 adds a separate deterministic multi-scale planner (`bunker_multiscale.py`) across four reference scales (benched `1:1` slope default or shored vertical-cut option):

| Scale ID | Area & Levels | Cut Depth | Benched Bank Cut | Concrete (w/ 5% waste) | Conv. Rebar | Helical Anchors (125.12 kN allow) | Synthetic Material Mid (Low–High) | Habitability Boundary |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `MINI_12M2` | `12 m²` (1L, `4.0 x 3.0 x 2.4 m`) | `3.65 m` | `320.8 m³` | `18.6 m³` | `2.03 t` | `4` | `$39,370` (`$26,995–$59,196`) | **Non-habitable utility only** (matches `BUNKER-01`) |
| `MEDIUM_100M2` | `100 m²` (1L, `12.5 x 8.0 x 2.8 m`) | `4.90 m` | `1,574.3 m³` | `142.5 m³` | `15.60 t` | `25` | `$241,184` (`$165,903–$366,470`) | Code-gated study (`occupancyAuthorized: false`, CO/AHJ unresolved) |
| `MANSION_600M2_1L` | `600 m²` (1L, `30.0 x 20.0 x 3.2 m` + `2.0 m` outer gallery) | `5.75 m` | `8,286.0 m³` | `1,022.8 m³` | `112.03 t` | `212` | `$1,028,636` (`$726,489–$1,504,408`) | Code-gated study (`occupancyAuthorized: false`, CO/AHJ unresolved) |
| `MANSION_600M2_2L` | `600 m²` (2L x `300 m²` + lift/stairs + `2.0 m` gallery) | `8.90 m` | `10,344.3 m³` | `917.8 m³` | `100.52 t` | `214` | `$946,944` (`$668,275–$1,388,586`) | Code-gated study (`occupancyAuthorized: false`, CO/AHJ unresolved) |

For medium and mansion scales, the separate `habitableCodeGateStudy` explicitly sizes dual remote exits (`>= D/2` unsprinklered or `>= D/3` sprinklered), smoke-relief shafts, ASHRAE 62.2 continuous mechanical outdoor air and dehumidification, sub-slab radon mitigation, multi-gas (`O2`, `CO`, `CO2`, `CH4`, `Radon`) monitoring, `72 h` LFP critical-load backup (prohibiting indoor combustion), duplex sump dewatering, and sewage ejector lift stations, with every AHJ / Certificate of Occupancy gate held `UNRESOLVED`.

---

## 2. Bunker Earthmoving, Surface Quarry & Compact Underground Mining Fleet

The unified catalog (`hardware/catalog/equipment-database.json`) expands from `19 -> 27` equipment concepts (`38` application profiles, reusing strictly the existing `17` shop tools and `26` shared parts) and resolves four pre-existing gaps:

1. **`OCE-EXC-01` depth & energy shortfalls closed via `OCE-EXC-DEEP-01`:** Legacy `OCE-EXC-01` (`2.50 m` max depth, `23.04 kWh` usable) fell `1.15 m` short of `BUNKER-01`'s `3.65 m` cut and `56.96 kWh` short of `BW-008`'s `80 kWh` allowance. `OCE-EXC-DEEP-01` (`10 t` class, `4.85 m` dig depth, `7.20 m` reach, `4x 30 kWh = 120 kWh` / `91.8 kWh` usable LFP, hydraulic breaker/auger auxiliary) clears single-bench mini/medium pits with `+1.20 m` depth margin and `+11.8 kWh` energy margin.
2. **`OCE-HAUL-01` & `OCE-COMP-01` specification profiles added:** Resolved profiles `APP-HAUL-SPOIL-SPEC` (`3,000 kg`, `60 kWh` LFP, `1.8 m³` tipping skip, grounded `haul_spoil_spec` 3D variant) and `APP-COMP-BACKFILL-SPEC` (`18 kN` vibratory roller, `30 kWh` LFP, grounded `comp_backfill_spec` 3D variant) resolve earlier placeholder gaps while leaving legacy `applications[0]` profiles untouched for backward compatibility.
3. **`ACMS-V2 M-EARTH` vs `OCE-EXC-01` deep-pit contradiction resolved:** `M-EARTH` (`1.85 m` compact loader boom) is scoped to shallow pad grading, inline soil assay/crushing, and `16 kNm` helical-pile installation, while `OCE-EXC-DEEP-01` handles deep bunker excavations (`3.65–8.90 m`).
4. **Surface Quarry / Aggregate Processing Train (`5` tracked road-legal `<= 2.40 m` modules) & Compact Underground Mining Suite (`2` low-profile machines + shotcrete/vent/gas skid):**
   - **Surface Quarry Train:** `OCE-QUARRY-DRILL-01` (surface rock drill & non-explosive hydraulic splitter, `38 t/h`, `20 kW`) + `OCE-EXC-DEEP-01` (pit loading & secondary rock breaking, `65 t/h`, `30 kW`) -> `OCE-CRUSH-JAW-01` (primary `600x400 mm` jaw crusher, `45 t/h`, `56 kW` connected) -> `OCE-CRUSH-SEC-01` (secondary cone/VSI crusher, `35 t/h`, `55 kW` connected) -> `OCE-SCREEN-WASH-01` (3-deck vibrating screener + closed-loop sand washer, `60 t/h`, `30 kW`) -> `OCE-STACK-CONV-01` (`15 m` radial stacker conveyor, `120 t/h`, `11 kW`). Bottleneck throughput: `35 t/h` crushed bedrock, `60 t/h` alluvial screen/wash only; `202 kW` total connected electric load across all 6 pit-to-stockpile stages (`85%` closed-loop water recycle).
   - **Compact Underground Hard-Rock Adit (`3.5 x 3.5 m` horseshoe):** `OCE-MINE-JUMBO-01` (low-profile battery-electric single-boom drill/bolter/shotcrete carrier, `2.00 m W x 2.20 m H`) + `OCE-MINE-LHD-01` (`3.5 t` / `1.6 m³` articulated electric LHD, `1.75 m W x 1.85 m H`) + `600 mm` `12 m³/s` auxiliary ventilation ducting and continuous gas monitoring (`O2`, `CO`, `NO2`, `CH4`, `H2S`, `Radon`), modeled at `3.0 m` advance pull (`36.75 m³` / `93.71 t` granite) per `6.69 h` round.

### Verified Pre-Existing Defect Closures

- **Wear-schedule LFP inflation fix (`equipment_catalog.py` & `explorer.py`):** Replaced the hardcoded `7,300` garage lift cycles/yr applied uniformly to non-garage machines with per-equipment mechanical and LFP battery charge-cycle profiles (`10 yr` calendar cap, `3,500` FEC rated life), eliminating `20x–40x` battery replacement inflation on `OCE-CTL-01`, `OCE-EXC-01`, `OCE-HAUL-01`, and `ACMS-CARRIER-01` while keeping `OCE-MPG-01` unchanged at `7,300` lift cycles/yr.
- **`ACMS-V2 V3` buried bunker reconciliation (`acms_v2_physics.py`, `acms_v2_compiler.py`, `acms_v2_rig0.py`, `acms_v2_feedstock_cells.py`):** Removed erroneously scaled `7.04 t` glass windows and `WP-07` glazing from the buried `600 m²` bunker; added `380 m` dual HDPE geomembrane (`8.40 t`), `144` allowable helical uplift anchors (`9.36 t` @ `125.12 kN` allowable / `FS = 2.0` Hoyt-Clemence, reconciling the prior `72` vs `120` vs `144` discrepancy), watertight bulkhead hatches (`2.40 t`), and `2.0 m` outer drainage gallery (`115.0 t` local blocks); replaced the `30 h` site-prep assumption with realistic excavation/anchors (`101.2 h`) + engineered backfill (`28.0 h`), eliminating the `82.59 h` vs `84.0 h` duration drift (`181.79 h` exact critical-path match).

---

## 3. Material Price Register, Maintenance & Multi-Site Buy / Rent / DIY TCO

The machine-readable register (`21` civil, structural, waterproofing, MEP, off-grid LFP/PV, and mining ground-support items) carries low/mid/high sensitivity bands grounded in public **USGS Mineral Commodity Summaries 2025/2026** benchmarks (e.g., U.S. crushed stone ~$16.50–$18.20/t FOB quarry; construction sand & gravel ~$12.00–$14.50/t FOB plant; Portland cement ~$155–$165/t) alongside `USD_SYNTHETIC_UNQUOTED` fabricated/system proxies (`quotesObtained: false`).

Buy vs. Rent vs. DIY Open-Hardware TCO (`$45/h` shop labor proxy, realistic LFP cycles, `35%` commercial / `25%` DIY end-of-campaign salvage):

- **Single mini or medium bunker (`1–3` sites):** Commercial rental (`$6.6k/wk` earthmoving core) decisively beats purchasing (`$379k` commercial capex; `47.1` mini / `15.8` medium break-even builds) or DIY fabricating (`$206.3k` incl. `$24k` shop tooling; `29.6` mini / `9.9` medium break-even builds).
- **Mansion-scale multi-site campaigns (`MANSION_600M2_1L / 2L`, earthmoving + quarry train):** Commercial capex (`$1.29M`) breaks even vs. rental at `3.4–4.5` builds, while DIY open-hardware fabrication (`$523.1k` incl. shop tooling) breaks even at **`1.6–2.1` builds**.

---

## 4. Excavated Ground ("Spoil") Stratigraphy, Sellable Mass & Lawful Sale Channels

Every `(scale, strata)` pair strictly conserves wet mass (`internalOnSiteReuse + offSiteSellable + disposalTippingWaste = 100.0%`, residual `<= 1e-6 t`):

- **Mini (`12 m²`, `520–818 t` wet cut):** **`76–88%`** of usable spoil is consumed on-site for backfill and earth cover ("internal sale" avoiding `$14–$36/t` gross / `$12.80–$27.90/t` net-of-processing imported fill); only `2–8%` (`12–65 t`, `$579–$3,141` gross FOB mid) is surplus, rarely covering commercial testing, permits, and mobilization alone.
- **Mansion (`600 m²` 1L, `13,423–21,129 t` wet cut):** **`58.8–60.0%`** serves on-site backfill/cover, leaving **`18.0–34.2%`** (`2,804–7,218 t`) realistically sellable off-site on competent strata (`$67.9k–$202.7k` gross FOB mid), with NRV break-even haul distance at **`51–80 km`** (`$0.24/t-km` tandem dump freight erodes margin to zero beyond that radius).
- **Karst / expansive clay / peat exclusion (`STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION`):** `0%` off-site sellable (`82%` tipping liability plus `404–5,734 t` imported engineered backfill deficit) — site rejection screen.
- **Mineralized belt honesty (`STRATA_MINERALIZED_BELT_HONEST`):** Over `99.9%` of ordinary rural parcels contain zero commercial ore; even inside mapped mineralized provinces, any mineral claim requires split-estate mineral-rights title review, certified assay, and custom mill/smelter contract (`mineralAssayPerformed: false`).
- **Six lawful sale channels:** (1) On-site structural/cover reuse, (2) Direct local road-crew / earthwork contractor bulk loads (`100 t+`), (3) Landscape & stone yards (screened topsoil & decorative boulders), (4) Rural dirt-exchange / classifieds clean-fill boards, (5) Ready-mix / asphalt plants (strict ASTM C33 / DOT gradation, LA abrasion & ASR testing), (6) Certified mineral-assay & custom mill/collector path — all gated by mineral-rights deed, clean-fill environmental screening, state surface-mining/quarry permit exemptions, EPA/state SWPPP (`>= 1 acre / 4,047 m²` disturbance), and DOT axle-weight compliance.

---

## 5. Dispersed Rural Logistics & Honest Unincorporated Property-Tax Reality

- **Rural bridge & axle screening (`20 t` posted county bridge proxy):** Compact machines (`OCE-CTL-01` `9.6 t` gross, `OCE-HAUL-01` `10.8 t` gross, `OCE-COMP-01` `9.2 t` gross) clear `20 t` posted rural bridges on tandem gooseneck trailers. Heavier 3-axle lowboy moves (`OCE-STACK-CONV-01` `26.8 t`, `OCE-QUARRY-DRILL-01` `27.8 t`, `OCE-EXC-DEEP-01` `30.2 t`, `OCE-MINE-LHD-01` `31.4 t`, `OCE-MINE-JUMBO-01` `32.5 t`, `OCE-SCREEN-WASH-01` `34.2 t`, `OCE-CRUSH-SEC-01` `35.8 t`) clear the `36.29 t` (`80,000 lb`) federal highway limit but require bridge-posting route clearance, county road bond, or split-load battery/counterweight transport across `20 t` rural bridges. `OCE-CRUSH-JAW-01` (`17.5 t` machine -> `37.5 t` gross combo) requires removing swappable LFP packs / feeder skid (`~1.5 t`) to stay within `36.29 t` federal road limits without an overweight permit.
- **Off-grid mobile solar + LFP charging trailer:** An `18 kWp` fold-out PV + `240 kWh` (`204 kWh` usable, `8x 30 kWh` swappable packs) gooseneck trailer supplies `47.1%` of `165 kWh/day` active-fleet demand in summer (`5.4 PSH`) and `27.9%` in winter (`3.2 PSH`), transparently flagging `87–119 kWh/day` grid or generator make-up energy.
- **Unincorporated U.S. property-tax legal reality:** Unincorporated rural land avoids **municipal (city)** property taxes and city zoning, **NOT** county, school-district, fire-district, or special-district real-property taxation. County assessors use aerial/satellite imagery, permit records, utility hooks, and field inspections; unpermitted or undisclosed structures risk retroactive back taxes, statutory penalties, stop-work orders, and uninsurable title defects. Wave 32 provides transparent county millage sensitivity bands (`5 / 12 / 22 mills`) and a 6-item lawful AHJ checklist (`AHJ_CONFIRMATION_REQUIRED`), enforces fail-closed `reject_private_location_data()`, and contains zero concealment or tax-evasion advice.

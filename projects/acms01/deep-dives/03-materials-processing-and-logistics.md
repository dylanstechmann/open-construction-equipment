<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 03 - Materials, processing, and logistics

> **Errata 2026-12-11:** Kept as the independent original. Architecture v1 and cost-ledger.csv supersede the values below. 132 m2 is net; 150 m2 gross remains correct; the wall is 312 mm; the 100-year fabric, 30-year plant and 60-year cost case stand. See architecture v1 sections 2, 5, 6, 12.

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

Core question: can a material palette and supply chain close the loop from mineral extraction through processing, bulk storage, transport, and site staging for a machine-only build, at house and mansion scale, with quality high enough for mansion-like durability?

In scope: materials by building function; a structural binder comparison; an approximate mass, energy, carbon, and water bill of materials; the physical chain from pit to site buffer; throughput arithmetic at 10,000 and 100,000 homes per year; bottleneck ranking; and an end-of-life loop. Excluded: mix design and admixture selection, structural calculation, geotechnical site inputs, plumbing/HVAC sizing and controls (deep dive 05), capital cost and price (deep dive 08), and code acceptance (deep dive 07).

## 2. Inherited constraints

- DD03-IC-01 `target`: bulk materials produced by machines with as little human labor as possible (brief, Material Production).
- DD03-IC-02 `target`: large-scale bulk storage at a logistics hub, optimized for automated handling (brief, Bulk Storage).
- DD03-IC-03 `target`: autonomous long-haul transport to site or regional staging (brief, Transport).
- DD03-IC-04 `target`: quality not traded for cost; mansion-like durability (brief, Core Goal).
- DD03-IC-05 `target`: scale from a house to a 600 m2 mansion and beyond (brief, Key Requirements).
- DD03-IC-06 `assumption`: a Midwest rail-served hub is the first geography, as the brief suggests; not a site selection.
- DD03-IC-07 `target`: maintainable, non-destructive service implies materials that can be opened, re-entered, and patched, not welded shut.
- DD03-IC-08 `TBD`: acceptance of printed, blended, and recycled materials by codes and authorities.
- DD03-IC-09 `assumption`: BUNKER-01's buried enclosure is one case; burial adds waterproofing and sulfate exposure a house lacks.

## 3. Labeled assumptions

- DD03-AS-01 `assumption`: house is 150 m2 gross floor area over two storeys; mansion is 600 m2 over three. Both are mid-range concrete-frame houses.
- DD03-AS-02 `assumption`: walls are printed concrete 0.30 m thick with 60-100 kg/m3 of reinforcement; slabs and footings are conventional.
- DD03-AS-03 `assumption`: binder is 320 kg/m3 at 50-60% clinker replacement, giving 45-60 MPa at 28 days with a superplasticizer.
- DD03-AS-04 `assumption`: design life 100-150 years; the palette targets chloride, sulfate, and freeze-thaw exposure classes above current code minimums.
- DD03-AS-05 `assumption`: quarry and clay pit within 80 km of the hub; rail siding within 8 km; last-mile haul under 120 km.
- DD03-AS-06 `assumption`: aggregate is a typical 75% of concrete mass, so aggregate transport volume dominates; cement is 10-15% of mass but most of the energy and carbon.
- DD03-AS-07 `assumption`: 2-day site buffer, 5-day hub aggregate stock, 3-day cement silo stock, 85% plant utilization, 250 working days per year.
- DD03-AS-08 `assumption`: recycled feedstock share 70% steel, 50% aluminum, 40% copper; concrete returns as crushed aggregate, not new binder.
- DD03-AS-09 `assumption`: 170 kg water per m3 of concrete, 70% of it recovered wash water; curing water additional.
- DD03-AS-10 `target`: every material below is deliverable in a dimensionally stable kit that a machine can pick, place, and fasten without hand fitting.

## 4. Analysis

### 4.1 Palette by function

Ratings: abundance is relative US supply; automation 1 (pick-and-place) to 5 (expert control). Energy is AI-authored primary energy per tonne.

| ID | Material | Function, why, abundance | Route and energy GJ/t | Recycle or substitute (auto 1-5) |
|---|---|---|---|---|
| DD03-ST-01 | Blended concrete, 45-60 MPa | Structure, thermal mass, fire separation, printed walls; very high (limestone, sand, stone) | Quarry, crush, blend, print, cure, 0.7-1.2 | Down-cycled to aggregate; substitute steel frame (3) |
| DD03-ST-02 | Rebar, ASTM A615 Gr. 60 or B500 | Crack control, ductility, seismic ties; high (scrap-based) | EAF melt, roll, cut, bend, weld, 8-15 | 90%+ recycled; substitute basalt or steel fiber (3) |
| DD03-ST-03 | Structural steel, ASTM A992 | Long spans, roof, moment frames, connectors; high | EAF, fabrication, bolted erection, 15-25 | 90%+ recycled; substitute glulam/CLT (2) |
| DD03-ST-04 | Aluminum 6063-T6 | Window frames, curtain wall, cladding; moderate (bauxite, 47% import reliance) | Bayer, Hall-Heroult, extrusion, 55-170 | 95% recycled at 5% energy; substitute PVC or steel (2) |
| DD03-EN-01 | Mineral wool, rock or slag | Non-combustible insulation, acoustic, drainage; high (basalt, slag) | Melt 1,400 degC, fiberize, cure, 15-25 | Re-meltable; substitute cellulose or foam (2) |
| DD03-EN-02 | PIR or XPS foam | Thin high-R insulation, underslab, details; moderate (petrochemical) | Polymerize, foam, cut, 70-95 | Energy recovery only; substitute mineral wool (2) |
| DD03-EN-03 | Soda-lime flat glass, coated | Daylight, views, solar control; very high (silica sand) | Float line, coat, temper, IGU, 15-25 | Recyclable; substitute polycarbonate (3) |
| DD03-EN-04 | Fiber cement board | Rain screen, soffit, fire-resistant sheathing; very high (cement, cellulose, sand) | Hatschek slurry, press, autoclave, 5-8 | Down-cycled; substitute brick or metal panel (2) |
| DD03-UT-01 | Copper tube and conductor | Potable water, refrigerant, power; moderate (1.1 Mt US mine output) | Mine, concentrate, smelt, electro-refine, draw, 45-70 | 100% recyclable; substitute PEX or aluminum (2) |
| DD03-UT-03 | PEX-a and PP-R pipe | Domestic water, hydronic; high (polymer) | Extrude, crosslink or random-copolymerize, 65-85 | PP-R recyclable, PEX mostly not; substitute copper (2) |
| DD03-UT-04 | PVC and PP drainage | Soil, waste, vent, rainwater; high (chlorine, petrochemical) | Polymerize, extrude, solvent-weld or fusion, 50-65 | PVC difficult, PP easy; substitute cast iron (2) |
| DD03-UT-05 | Galvanized steel duct | Supply, return, exhaust; high | Roll-form, fold, seam, 22-30 | Recyclable; substitute fiberglass duct board (3) |
| DD03-IN-01 | Gypsum board and plaster | Interior lining, fire rating, finish; very high (gypsum, FGD gypsum) | Calcine 150 degC, form, dry, 3-5 | Recyclable; substitute fiber cement (2) |
| DD03-IN-02 | Porcelain and stone | Wet areas, thresholds, wear surfaces; high | Mine, fire 1,200 degC, cut, 6-12 | Down-cycled; substitute sheet goods (3) |
| DD03-IN-03 | Engineered timber, CLT | Floors, stairs, millwork, warm interiors; moderate (forest) | Kiln dry, laminate, CNC, 2-6 | Reusable, biogenic; substitute steel (2) |
| DD03-SE-01 | Silicone and MS-polymer sealant | Joints, penetrations, glazing; moderate | Batch synthesis, cartridge fill, 80-120 | Not recyclable; substitute EPDM gaskets (3) |
| DD03-SE-02 | Silicate and acrylic coatings | Weathering, anti-carbonation, color; high (silicate) | Mix, mill, package, 5-60 | Low; substitute integral pigment (2) |

US 2024 output was 84 Mt cement, 890 Mt construction sand and gravel, 81 Mt raw steel (72% electric arc), 1.1 Mt recoverable copper, and 0.67 Mt primary aluminum with 47% import reliance (USGS MCS 2025). Stone, sand, gypsum, and slag are not the near-term wall; processed cement, refined copper, and plant technicians are.

### 4.2 Binder and structural comparison

| System | GWP t CO2e/t binder | 28-day strength | Durability | Supply | Automation | Verdict |
|---|---|---|---|---|---|---|
| Pure OPC | 0.85-0.95 | 45-60 MPa at 0.45 w/b | Good, mature; high heat, high shrinkage | 99 US plants, 22% imports | Kiln control mature | Baseline; too carbon-heavy to scale |
| OPC + 30-50% fly ash or slag | 0.45-0.65 | 35-50 MPa, slower | Better sulfate/chloride at high slag; fly ash declining | Slag stable; fly ash shrinking as coal retires | Easy blending, needs longer cure | Preferred where slag is local |
| Calcined clay limestone cement (LC3) | 0.35-0.5 at 50% clinker | 40-45 MPa | Good; needs kaolinitic clay and quality control | Clay abundant | Calciner 800 degC, tight chemistry | Best abundance-to-carbon compromise |
| Geopolymer | 0.2-0.4 | 40-70 MPa; heat cure often needed | Immature: shrinkage, efflorescence, no mature standard | Sodium silicate constrained | Alkali handling, batch control | Pilot, not baseline |
| Steel or hybrid frame | 1.5-1.9 per t steel, less mass | High, ductile, repairable | Excellent if fire-protected; thermal bridging | Scrap-driven | Bolted, robot-friendly | Use where spans or demountability win |

The honest tradeoff: every clinker substitute buys carbon at the cost of early strength and predictability. LC3 at 50% replacement cuts binder GWP by roughly a third to a half (Scrivener et al., 2018); geopolymer can cut it a further 30-50% but is not yet a commodity with 50 years of field records. OPC stays the reference for a first wave; clinker factor falls as labs mature.

### 4.3 Bill of materials per building

Ranges, `assumption`; midpoints drive totals.

| Item | House 150 m2 | Mansion 600 m2 |
|---|---|---|
| Concrete, m3 (t) | 75-100 (176-235) | 200-290 (470-682) |
| Binder, t (clinker fraction) | 24-32 (13-19) | 64-93 (35-51) |
| Rebar, t | 9-16 | 28-50 |
| Structural steel, t | 3-6 | 12-24 |
| Aluminum, t | 0.4-0.9 | 1.8-4.0 |
| Copper, kg | 100-200 | 450-800 |
| PEX/PP-R, kg | 150-300 | 600-1200 |
| PVC/PP, kg | 250-450 | 900-1800 |
| Duct steel, kg | 100-200 | 400-800 |
| Mineral wool, t | 3.5-6.5 | 14-26 |
| Foam, t | 0.5-1.2 | 2.0-5.0 |
| Glass, t | 2.0-3.5 | 8-14 |
| Fiber cement, t | 5-8 | 20-32 |
| Gypsum, t | 8-14 | 30-55 |
| Ceramic/stone, t | 3-6 | 12-24 |
| Sealant/coating, t | 0.3-0.7 | 1.2-2.8 |
| Total mass, t | 235-315 | 650-950 |
| Primary energy, GJ (MWh) | 700-1050 (194-292) | 2800-4200 (778-1167) |
| Embodied CO2e, t | 70-115 | 280-460 |
| Water, m3 | 20-30 | 80-120 |

Carbon and energy per m2 land within 10% across the two, so area drives the bill. Embodied carbon is not abolished: at 0.5-0.7 t CO2e/m2 this is at or above a current code house; the levers are clinker factor, foam-to-wool ratio, and recycled metal. A 100,000-home year is roughly 1.6 Mt clinker, 15.8 Mt aggregate, 15 kt copper, 2.5 Mt water, and 0.4-0.6 TWh of plant electricity.

## 5. Candidate design or process

One chain, five tiers, with a prefab factory at tier 4. It replaces distant ready-mix plants, retail-yard deliveries, and hand-fitted components.

1. DD03-STEP-01: quarry and clay pit with autonomous face mapping, drill rigs, 40 t battery haulers or a 2 km conveyor; no continuous human presence.
2. DD03-STEP-02: crushing, washing, grading; clay flash-calciner at 800 degC; kiln at 1,450 degC with inline XRF/XRD and expert control of free lime; 5% gypsum in grinding.
3. DD03-STEP-03: EAF rebar from 70% scrap; aluminum extrusion; copper SX-EW and drawing; polymer pelletizing.
4. DD03-STEP-04: hub with six 1,200 t silos, a 10,000 t dehumidified aggregate barn, 2,000 kit positions, and a 1,500 m siding.
5. DD03-STEP-05: 100-car unit trains and autonomous last-mile tractors; containers are the handling unit from hub to site.
6. DD03-STEP-06: staging yard with a prefab hall that prints panels, casts stairs, and assembles bathroom and mechanical pods; shipping panels instead of water and air is the main volume reducer.
7. DD03-STEP-07: two-day site buffer in 20 ft containers: cement in 1 t FIBCs, aggregate in 10 m3 skips, pre-bent rebar, pods in erection order.
8. DD03-STEP-08: return leg carries separated demolition and reject material to the hub, not empty.

End of life mirrors the build: a material passport per element, bolted and gasketed joints, and single-material layers let machines strip in reverse. Steel, aluminum, and copper return to melt; concrete becomes graded fill; mineral wool re-melts; foam goes to energy recovery. Composite sandwich is the recycle loser and stays out of primary structure.

Standard corner castings let one spreader work at hub, train, yard, and site. Silos vent through dust collectors; the barn holds 35-45% RH with slab heating. The buffer is about 420 t per house, some 40 container moves.

Throughput at 250 days/year, house midpoint 210 t concrete:

| Metric | 10,000 homes/yr | 100,000 homes/yr |
|---|---|---|
| Homes per day | 40 | 400 |
| Concrete, t/day | 8,400 | 84,000 |
| Cement, t/day | 1,180 | 11,800 |
| Clinker, t/day | 650 | 6,500 |
| Aggregate, t/day | 6,300 | 63,000 |
| Unit trains per day (10,000 t) | 0.9 | 8.6 |
| Last-mile truck loads per day (25 t) | 340 | 3,400 |
| Electric load, MW average | 5-7 | 55-70 |
| Kiln thermal load, MW | 27 | 270 |
| Water, m3/day | 1,000 | 10,000 |

The binding constraints in order are: clinker kiln capacity, washed and ASR-tested specification sand, copper refining, rail path capacity, and certified plant and machine technicians. At 100,000 homes/year the chain consumes about 2% of US clinker capacity and needs one to two new kiln lines, which have multi-year lead times; that, not ore abundance, sets the ramp rate. Ten thousand homes/year fits inside existing capacity in most regions except copper and specification sand.

Nearly human-free: drilling, haulage, crushing and screening, bulk storage and reclaim, rail loading, train driving on equipped corridors, last-mile platooning, batching, and silo/barn inventory. Specialist-retained: kiln refractory and coating control, potline and electrolysis chemistry, weld procedure qualification, geotechnical and mix-design sign-off, first article inspection, and recovery of failed machine clusters.

## 6. Interfaces and dependencies

| ID | Interface | Status |
|---|---|---|
| DD03-IF-01 | Hub rail siding to mainline, 25 t axle, 1,500 m | `TBD` |
| DD03-IF-02 | Container spreader standard, corner castings | `assumption` |
| DD03-IF-03 | Silo and barn to batching, dust and RH control | `target` |
| DD03-IF-04 | Prefab hall panel and pod output to site sequence | `TBD` |
| DD03-IF-05 | Site buffer footprint and machine laydown | `TBD` |
| DD03-IF-06 | Reject and demolition material return stream | `target` |
| DD03-DEP-01 | Deep dive 04 machine suite sets lift and reach, hence panel mass limit | `TBD` |
| DD03-DEP-02 | Deep dive 05 sets embedded conduit, pipe, and duct geometry | `TBD` |
| DD03-DEP-03 | Deep dive 07 sets code acceptance of blended and printed material | `TBD` |
| DD03-DEP-04 | Deep dive 08 sets the affordable mass and energy budget | `TBD` |
| DD03-DEP-05 | Deep dive 06 needs replaceable joint and patch materials from this palette | `target` |

## 7. Failure modes and mitigations

| ID | Failure | Detection | Mitigation | Residual |
|---|---|---|---|---|
| DD03-FM-01 | Kiln refractory failure stops clinker | Shell thermocouples, torque trend | Brick inventory, second line, import buffer | 3-6 week repair |
| DD03-FM-02 | Silo moisture and caking | RH and level probes, reclaim torque | Dehumidified aeration, 3-day turnover | Wall buildup |
| DD03-FM-03 | Rail disruption | Path and dwell telemetry | 5-day hub stock, truck surge plan | Capacity loss |
| DD03-FM-04 | Alkali-silica reaction in recycled aggregate | Petrography, expansion prisms | Low-alkali binder, 30% slag, reactive-stone exclusion | Slow cracking |
| DD03-FM-05 | Maintenance fleet cannot patch a joint | Post-repair pull-off and leak test | Compatible patch kit, joint register, mock-up | Aesthetics |
| DD03-FM-06 | Expert-system fault makes off-spec clinker | Free lime, XRD, autoclave | Hold-and-retest, low-grade diversion | Rework energy |

## 8. Open questions and TBDs

- DD03-OQ-01: what clinker factor can be reached without exceeding 45 MPa and 100-year durability in each exposure class? Needs a 5-year field and laboratory program.
- DD03-OQ-02: is printed concrete with 60-100 kg/m3 reinforcement genuinely repairable by machine, or does it need a demountable skin? Needs mock-up patch trials.
- DD03-OQ-03: what is the real recycled-aggregate ceiling before ASR and freeze-thaw force down-cycling to fill? Needs regional petrography.
- DD03-OQ-04: can specification sand be manufactured at acceptable energy from local rock, and at what cost? Needs a pilot plant.
- DD03-OQ-05: how much buffer can be removed by a pull-based call system before machine starvation dominates? Needs discrete-event simulation.

## 9. Goal check

1. Complete buildings, not subsystems: **Partly.** The palette covers every function and the chain reaches a staged site, but building design belongs to deep dive 02.
2. Systems integrated during build: **Partly.** Embedded conduit, pipe, and duct routes are assumed printable and prefab pods carry services, but the geometry contract with deep dive 05 is open.
3. Maintenance autonomous and non-destructive: **Not met.** Materials are chosen for patchability and demountability, yet no maintenance procedure, access path, or machine is demonstrated here.
4. Real-world variability: **Partly.** Ore, clay, moisture, and mix variability are handled by blending, buffering, and inline analysis; site geotechnical and code variability are outside this dive.
5. Cheap, high-quality mansion-like outcome: **Partly.** Material cost per m2 is low and durability targets exceed code, but plant capital, energy, and the capacity ramp are not costed; cheapness is plausible, not shown.

## 10. Sources

All accessed 2026-12-10.

- USGS, Mineral Commodity Summaries 2025: Cement; Sand and Gravel (Construction); Iron and Steel; Copper; Aluminum; Lime. https://pubs.usgs.gov/periodicals/mcs2025/
- Global Cement and Concrete Association, Concrete Future and 2050 Net Zero Roadmap (clinker substitution and CCUS levers). https://gccassociation.org/concretefuture/
- Portland Cement Association, Design and Control of Concrete Mixtures (kiln temperature, w/b, curing).
- ASTM C150, C595, C618, A615, A992, B88, F877, D2665, C553, and UL 181 (product standards, clauses not reproduced).
- ACI 318 and AISC 360 (structural and steel detailing context).
- Scrivener, K. et al., "Calcined clay limestone cements (LC3)", Cement and Concrete Research 112, 2018 (clinker replacement and strength).
- North American Insulation Manufacturers Association, mineral wool recycled content and fire data. https://www.naima.org/
- US DOE, Industrial Decarbonization Roadmap, DOE/EE-2713, 2022 (hard-to-abate cement energy intensity context).
- Inventory of Carbon and Energy (ICE) v3, University of Bath (embodied factor ranges).

Unsourced figures in sections 4.3 and 5 are AI-authored arithmetic on the assumptions above, not measured or quoted values.

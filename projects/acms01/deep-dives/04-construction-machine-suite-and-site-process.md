<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 04 - Construction machine suite and site process

> **HISTORICAL ORIGINAL - the current integrated reference is [architecture-v1.md](../system/architecture-v1.md).** This deep dive keeps its original analysis and verdict; current changes and errata are in v1 and [review-resolution.md](../system/review-resolution.md).

> **Errata 2026-12-11:** Kept as the independent original. Architecture v1 and cost-ledger.csv supersede the values below. The house is 132 m2 net/150 m2 gross; the gallery pinch is 1.35 m; the wall is 312 mm; the 206-hour figure governs. See architecture v1 sections 2, 6, 12.

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

Core question: which machine classes, in what sequence and site arrangement, can build a complete house, mansion, or low-rise apartment from a prepared pad to handover?

In scope: survey and digital-twin capture, erosion control, foundation and utility trenching, structural printing or assembly with reinforcement, floor and roof cassettes, envelope sealing, utility modules, interior finishing, commissioning, cleanup, fleet classes and target envelopes, fleet size and task times for two reference buildings, parallel versus sequential critical path, site layout, metrology and tolerance, weather and maturity hold points, error detection and rework, human exception roles, night work, dust and noise, autonomous delivery, and a process comparison.

Excluded: product architecture (DD02), materials (DD03), services connection design (DD05), maintenance fleet (DD06), code acceptance (DD07), cost (DD08), fleet software (DD09). Numbers are `target` or `assumption` unless labeled.

## 2. Inherited constraints

From BRIEF.md: complete buildings, systems installed during build, machine-accessible non-destructive maintenance, variability handled, scale to apartments, cost as a metric, full autonomy as target.

From OCE-CTL-01 (`hardware/ctl01/design-inputs.json` `DI-MASS-001`, `DI-ROC-001`, `DI-BAT-V001`, `DI-BAT-E001`): 1.5 m width, 2,200 kg, 500 kg capacity, 96 V 30 kWh, 6 km/h manual, 0.8 m/s simulation-only autonomy, manual-first, independent safety-chain intent (`target`, unvalidated). Quick attach and service/test-port boundaries are `hardware/ctl01/interface-control.md` `IF-MEC-003`, `IF-MEC-004` and `IF-SRV-001`, and the direction is `docs/decisions/ADR-0001-electric-compact-track-loader.md`; none is a released machine.

Its gaps bind: it is a track loader, not an excavator, crane, printer, or survey instrument; 30 kWh limits a high-draw shift; no load chart, grade control, perception, or released protective structure. It can be the utility base (MC-02), not the fleet.

From BUNKER-01: cut-and-cover reinforced concrete is a foundation precedent; all `BG-*` gates stay unresolved; no bystanders in machine areas; autonomy stays separate from protection.

## 3. Labeled assumptions

- AS-01 (`assumption`): house is 150 m2, 15 x 10 m, 50 m perimeter, 0.4 ha pad.
- AS-02 (`assumption`): mansion is 600 m2 over two storeys, 20 x 15 m footprint.
- AS-03 (`assumption`): low-rise is 900 m2 per floor over three floors, 2,400 m2 wall area.
- AS-04 (`assumption`): screw piles are default; raft or strip is the soil/load fallback.
- AS-05 (`assumption`): walls are printed 260 mm cavity formwork with robot cages and pumped infill.
- AS-06 (`assumption`): floor/roof cassettes are 3.0 x 4.5 m, max 5.2 t, prefinished.
- AS-07 (`assumption`): utility modules are 2.8 x 2.6 x 2.9 m, max 6 t, plug-in.
- AS-08 (`assumption`): 10 h staffed shift plus 8 h unmanned print; 12 percent weather loss.
- AS-09 (`assumption`): near-site yard within 45 min; 100 kVA feed with 300 kWh buffer.

## 4. Analysis

### 4.1 Process sequence and stage time

Durations are `assumption` machine-hours for one unit, excluding weather and rework.

| ID | Stage | House h | Mansion h | Predecessor | Lead | Hold point |
|---|---|---:|---:|---|---|---|
| DD04-S-01 | Survey, control, digital twin | 8 | 14 | - | MC-01 | control sign-off |
| DD04-S-02 | Erosion control, fencing, staging | 12 | 20 | S-01 | MC-02 | SWPPP inspection |
| DD04-S-03 | Utility trench and foundation | 26 | 44 | S-02 | MC-02 | pile torque log |
| DD04-S-04 | Gantry erection and calibration | 10 | 18 | S-03 start | MC-05 | tracker certificate |
| DD04-S-05 | Print, reinforce, infill | 52 | 260 | S-03, S-04 | MC-03 | lift inspection |
| DD04-S-06 | Floor and roof cassettes | 18 | 60 | S-05 zone | MC-05 | seat survey |
| DD04-S-07 | Envelope and seal | 16 | 44 | S-06 | MC-08 | blower door |
| DD04-S-08 | Utility modules | 6 | 16 | S-06 | MC-06 | pressure decay |
| DD04-S-09 | Interior finishing | 34 | 140 | S-07, S-08 | MC-08 | room release |
| DD04-S-10 | Commissioning and demobilization | 24 | 56 | S-09 | MC-09 | signed handover |

Sequential totals are 206/672 h, or 20.6/67.2 ten-hour days. Wall areas (260 and 1,380 m2) imply about 5 m2/h.

### 4.2 Machine classes and target envelopes

All `target`. Reach is horizontal at rated payload.

| ID | Class | Envelope m | Reach m | Payload | Tolerance | Travel | Energy | Autonomy |
|---|---|---|---|---|---|---|---|---|
| DD04-MC-01 | Survey drone, 25 kg | 0.9 x 0.9 x 0.35 | - | 3 kg | 5 mm GSD at 25 m | 15 m/s | 0.6 kWh | A3 |
| DD04-MC-02 | Earthmoving base | 3.4 x 1.9 x 2.6 | 2.6 | 900 kg | +/-20 mm grade | 4 km/h | 45 kWh | A2 (CTL-01 base: DI-ROC-001 500 kg, DI-BAT-E001 30 kWh) |
| DD04-MC-03 | Gantry/crawler printer | 24 x 50 x 10 or 6 x 3 x 4 | cell | - | +/-3 mm | 1.2 m/s | 30 kW | A3 |
| DD04-MC-04 | Rebar/mesh layer | 4.2 x 2.1 x 2.8 | 3.2 | 60 kg | +/-5 mm | 3 km/h | 20 kWh | A2 |
| DD04-MC-05 | Cassette crane | 12 x 3.0 x 4.0 | 22 | 6.5 t at 14 m | +/-8 mm | 3 km/h | 60 kWh | A2 |
| DD04-MC-06 | Module carrier | 14 x 2.5 x 1.1 | - | 8 t | +/-15 mm dock | 8 km/h | 40 kWh | A3 |
| DD04-MC-07 | Connector robot | 1.6 x 0.9 x 1.9 | 2.2 | 50 kg | +/-1 mm | 2 km/h | 12 kWh | A2 |
| DD04-MC-08 | Finishing robot | 1.4 x 0.9 x 2.1 | 3.2 | 30 kg | +/-0.5 mm | 2 km/h | 8 kWh | A2 |
| DD04-MC-09 | Commissioning cart | 2.4 x 1.3 x 1.8 | - | 250 kg | - | 1 km/h | 6 kWh | A1 |
| DD04-MC-10 | Site power unit | 6.0 x 2.4 x 2.6 | - | - | static | - | 120 kVA | A0 |

The gantry defines cell, exclusion, and tolerance. Crawler arms (Apis Cor analogue) suit tight plans; gantries suit repetition and height. The candidate adds a crawler arm for the first and last 2 m. Autonomy: A0 manual, A1 teleop, A2 supervised task, A3 supervised cell, A4 restricted autonomous; all are ceilings.

### 4.3 Fleet size and critical path

Fleet follows the critical path; idle specialty machines are rented.

| Resource | House | Mansion | Apartment |
|---|---:|---:|---:|
| Active machines | 12 | 21 | 27 |
| Printers / cranes | 1 / 1 | 2 / 2 | 3 / 3 |
| Finish robots | 1 | 2 | 4 |
| Sequential days | 20.6 | 67.2 | 96 |
| Parallel critical path | 14.0 | 30.8 | 38.5 |
| Saving | 32% | 54% | 60% |

House chain: S-01 (0.8 d), S-02 (1.2), S-03 with two rigs (1.3), S-05 at 18 h/day (2.9), S-06 (1.8), S-07 (1.6), S-09 (3.4), S-10 (1.0). The mansion runs 30.8 d with two gantries; the apartment 38.5 d with three. Parallelism buys nothing on S-01, S-02, and S-10, so those are the real schedule risks.

One printer per cell, so a second gantry needs a split footprint. Cranes need a zone interlock, not a geofence, and carriers cannot enter during slew. The path is chain-linked, not resource-flat.

### 4.4 Site layout

Zones are fixed; moving them is a change.

```
+----------------------------------------------------------+
| public road | gate | stabilised entrance | wheel wash     |
| [delivery hold 4] [guard/control cabin]                   |
| +------------------+  +-------------------------------+   |
| | material buffer  |  | waste segregation, 4 bays     |   |
| | 30 x 12 m        |  | concrete/metal/timber/general |   |
| +------------------+  +-------------------------------+   |
| [charging 6] [maintenance 8 x 6] [power unit]             |
|       +----------------------------------+                |
|       | build cell 18 x 14 m             |                |
|       | 3 m exclusion ring, 2.4 m fence  |                |
|       | gantry rails on 0.3 m kerbs      |                |
|       +----------------------------------+                |
| [module staging 3 x 12]     [cassette rack 20 x 6]        |
| [drone dock] [8 survey pillars] [sediment basin]          |
+----------------------------------------------------------+
```

Layout dimensions are `assumption`; the buffer is covered and racked to decouple delivery from build. Waste sits downstream, so loaded machines never cross the print path. Charging is opposite the buffer, so a fire does not block egress. Repairs stay in the bay; the basin is at the low corner; the ring is fenced, not painted.

### 4.5 Metrology and tolerance stack

Control is eight pillar targets on a 30 m grid outside the ring, a 1 second total station, a laser tracker for the gantry, drone photogrammetry at 5 mm GSD, and scan-to-model every 0.5 m of wall. Pillars are the datum; drone-only control is insufficient.

All values `target`.

| Link | ID | Value mm |
|---|---|---:|
| Pile position | DD04-MET-01 | 10 |
| Pile head level | DD04-MET-02 | 5 |
| Beam seat | DD04-MET-03 | 4 |
| Wall base | DD04-MET-04 | 3 |
| Verticality over 2.9 m | DD04-MET-05 | 3 |
| Cassette seat | DD04-MET-06 | 5 |
| Envelope joint | DD04-MET-07 | 2 |

Worst case sums to 32 mm; root-sum-square is 13.7 mm. The seal allows 12 mm. Allocation: 8 mm grout shim and a 6 mm adjustable seat set from scan; residual is 18 mm, so the joint becomes a 20 mm two-stage gasket, surveyed before sealing. No stack closes by one machine.

Survey each pile, seat, 0.5 m of print, and coupler, plus a final scan, against the model.

### 4.6 Weather hold points and concrete maturity

| ID | Condition | Action |
|---|---|---|
| DD04-WX-01 | wind > 10 m/s sustained | stop print |
| DD04-WX-02 | gust > 12 m/s | stop crane |
| DD04-WX-03 | rain > 1 mm/h | stop print/seal |
| DD04-WX-04 | air < 5 C or > 32 C | stop print |
| DD04-WX-05 | lightning within 10 km | clear cell |
| DD04-WX-06 | visibility < 50 m | hold carriers |

These follow vendor practice loosely (BOD2: 5-45 C, light rain; Hadrian X: 60 km/h gust), not a code.

Each lift carries thermocouples. Strength is estimated by ASTM C1074 maturity against a trial curve; the next lift starts at 70 percent design strength (`target`). Maturity is not a cylinder test.

### 4.7 Error detection and rework

Layers: layer-profile laser, 0.5 m verticality scan, pile torque logs, seat survey, blower door at 1.5 ACH50, infrared envelope scan, pressure decay, circuit test.

Rework: R1 under 10 mm grind; R2 10-25 mm shim or repour; R3 over 25 mm cut out; R4 cassette returns. R2+ opens a nonconformance and hold. Plan 8 percent rework hours (`assumption`).

### 4.8 Human exception roles and night work

Humans own supervision, survey of record, competent excavation person, lift director, energization, commissioning, AHJ inspection, and maintenance handover: 2 supervisors/surveyors, 2 feeders, 1 fleet controller, specialists on call. They resolve exceptions.

Night is print-only plus charging: four 20 klm towers at 50 lux general and 150 lux at the head (`target`), shielded; unstaffed after 22:00 under remote oversight. Lifting stops at 20:00 (`assumption`).

Dust: enclosed plant, wet cutting, vacuum finishing (Canvas captures 99.9 percent of sanding dust). Noise target 75 dB(A) at 15 m by day, 65 at night; assessment owed.

### 4.9 Autonomous delivery interface

Deliveries book a 30 min slot and dock outside; entry releases only when crane and carrier zones are clear. Site speed 15 km/h, 20 t maximum (`assumption`). Handshake: identity, manifest, axle load, bay, gate interlock. Einride's L4 trucks in a defined ODD are the closest analogue; a site is harsher. Keep a manual mode.

### 4.10 On-site versus near-site factory versus hybrid

Ranking is `assumption`; no cost is modelled.

| Criterion | On-site | Near-site | Hybrid |
|---|---|---|---|
| Weather | high | low | medium |
| Tolerance | medium | high | high, components |
| Logistics | many trips | shuttle | balanced |
| Capex | lowest | highest | medium |
| Schedule | 14-31 d | 8-18 d | 12-24 d |
| Custom geometry | best | poor | good |

McKinsey reports 20-50 percent faster delivery and up to 20 percent saving, but a possible 10 percent loss when logistics turn. Katerra shows the downside: close to USD 3 billion raised, Chapter 11 in 2021. A factory without a pipeline eats the saving.

Recommendation: hybrid, first on the 150 m2 house, with the near-site yard supplying cassettes, modules, and cages within 45 min. Print walls on site because they are bulkiest and most geometry-bound; factory-build the rest because repetition and tolerance live there. Keep raft as fallback, one gantry, two cranes, and human final module hookup until DD05 proves the connector.

## 5. Candidate design or process

A fenced build area with one cell per gantry, fixed zones, chain-linked schedule. Drone and pillars produce the twin; earthmoving trenches and drives piles; the gantry is erected and calibrated; the printer lays a two-bead cavity while the mesh layer follows; infill is pumped in maturity-controlled lifts. Cassettes land as zones close; the envelope robot seals and tests; modules dock; finishing runs room by room; the commissioning cart and authority sign handover. It replaces the trade-by-trade site with a cell, buffer, and small crew.

## 6. Interfaces and dependencies

- DD04-IF-01: DD02 supplies cassette grid, wall cavity, and connector datum.
- DD04-IF-02: DD03 supplies infill, bead geometry, and maturity curve.
- DD04-IF-03: DD05 owns module connectors and the MC-09 test set.
- DD04-IF-04: DD06 must reach modules and cassettes from outside.
- DD04-IF-05: DD07 defines hold points and zone release.
- DD04-IF-06: DD09 owns traffic and zone interlock.
- DD04-IF-07: energy 100 kVA, 300 kWh buffer, 6 bays (`assumption`); peak TBD.
- DD04-IF-08: delivery slots, gate interlock, 20 t limit, manual fallback.
- DD04-IF-09: eight pillars and as-built archive; datum TBD by surveyor.
- DD04-IF-10: named human roles TBD.

## 7. Failure modes and mitigations

| ID | Failure | Detection | Mitigation | Residual |
|---|---|---|---|---|
| DD04-FM-01 | Pile refusal | torque shortfall | re-drive, relocate, raft | capacity TBD |
| DD04-FM-02 | Wall drift | 0.5 m scan | stop, mill, reprint | cold joint |
| DD04-FM-03 | Infill segregation | maturity, core | repour zone | schedule |
| DD04-FM-04 | Seat out of tolerance | seat survey | shim, recast | joint width |
| DD04-FM-05 | Envelope leak | blower door, IR | reseal, retest | hidden path |
| DD04-FM-06 | Coupler leak | pressure decay | remake joint | access |
| DD04-FM-07 | Crane/gantry conflict | zone interlock | stop, re-sequence | dropped load |
| DD04-FM-08 | Datum loss | pillar check | independent re-observation | scrap zone |
| DD04-FM-09 | Network loss | heartbeat | local stop, manual | throughput |
| DD04-FM-10 | Maintenance fleet late | work-order age | spares, rental swap | downtime |

## 8. Open questions and TBDs

- OQ-01: does a printed cavity wall with robot cages meet the code path, and who signs it? Evidence: full-scale test and engineer review.
- OQ-02: real pile capacity in the first soil, and does AC358 scope (SDC A-C, benign soils) cover it? Evidence: load test and geotechnical report.
- OQ-03: achieved gantry repeatability in wind and sun? Evidence: 30-day tracker campaign.
- OQ-04: true peak load and buffer size? Evidence: instrumented first build.
- OQ-05: can the seal take the real stack without a 20 mm gasket? Evidence: 100-joint survey.
- OQ-06: achievable rate at 40 mm layer and 300 mm bead? Evidence: timed pump trials.
- OQ-07: which tasks still need a human on build one, and how long? Evidence: time study.
- OQ-08: cassette cost at 20 and 200 units per year? Evidence: DD08 study.

## 9. Goal check

The full five-question record, evidence and drift findings live in the paired [goal check](../goal-checks/DD04.md). Verdict: `INTEGRATED WITH UNRESOLVED DRIFT`. This section is a pointer only; the goal check is the single maintained five-question record.

## 10. Sources

All accessed 2026-12-10. Vendor figures are claims.

1. COBOD BOD2: 14.62 x 49.41 x 8.53 m area, 500 mm/s, 5-45 C, under 70 dB(A). https://cobod.com/technology/3d-construction-printers/bod2/
2. COBOD specification: 7.2 m3/h, 5-40 mm layer, 4-6 h setup. https://cobod.com/solution/bod2/specifications/
3. Apis Cor, on-site printing. https://www.apis-cor.com/
4. ICON, design-build. https://www.iconbuild.com/
5. FBR Hadrian X: 32 m reach, 45 kg block, 360 blocks/h, 60 km/h gust, 0-45 C. https://www.fbr.com.au/view/hadrian-x
6. Built Robotics RPD 35: 224 piles, 15 mm elevation. https://www.builtrobotics.com/
7. Dusty FieldPrinter, 1/16 in layout. https://www.dustyrobotics.com/fieldprinter
8. Construction Robotics MULE: 100-150 lb, 12 ft reach. https://www.construction-robotics.com/
9. Hilti Jaibot: semi-automated drilling, dust extraction. https://www.hilti.com/content/hilti/W1/US/en/business/business/trends/jaibot.html
10. Canvas 1200CX: 12 ft reach, 99.9 percent dust capture. https://canvas.build/products/canvas1200cx
11. Einride L4 freight with remote oversight. https://einride.tech/autonomous
12. ISO 17757:2019, autonomous machine system safety. https://www.iso.org/standard/76126.html
13. ISO 4463-1:1989, setting-out and permissible deviations. https://www.iso.org/standard/10356.html
14. ISO 3443-8:1989, dimensional inspection. https://www.iso.org/standard/8770.html
15. ASTM C1074-19, maturity method. https://www.astm.org/c1074-19.html
16. ICC-ES AC358 (24), helical piles, 2025. https://icc-es.org/acceptance-criteria/ac358-24/
17. US EPA construction stormwater, 40 CFR 450.21. https://www.epa.gov/npdes/stormwater-discharges-construction-activities
18. OSHA 1926.651, excavation. https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.651
19. OSHA crystalline silica. https://www.osha.gov/silica-crystalline
20. McKinsey, Modular construction, 2019. https://www.mckinsey.com/capabilities/operations/our-insights/modular-construction-from-projects-to-products
21. Construction Dive, Katerra Chapter 11, 2021. https://www.constructiondive.com/news/katerra-files-for-chapter-11/601439/

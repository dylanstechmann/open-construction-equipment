<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 06 - Autonomous maintenance and repair

> **Errata 2026-12-11:** Kept as the independent original. Architecture v1 and cost-ledger.csv supersede the values below. ACC-001 900 mm is a robot-only terminal, not the pinch; primary is 1.80 m and pinch 1.35 m. Conventional upkeep is 44.8 USD/m2-year at 132 m2 net; 8-15 USD/m2-year remains the service line only, not the full reserve. See architecture v1 sections 6, 12.

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

Core question: how can a resident machine fleet inspect, service, and repair a complete building for 30 years without opening walls or depending on human trades for routine work?

In scope: fleet and operating model; docking, charging, and spares; fixed and mobile sensing; fault isolation and false-positive control; non-destructive access required from DD02; tooling, contamination control, and waste; verification and records; degraded modes, human fallback, fleet failures, redundancy; metrics, a 30-year lifecycle, and comparison with warranty practice. Out of scope: construction (DD04), product architecture detail (DD02), commissioning (DD05), regulation (DD07), economics (DD08), and fleet software (DD09). Values are `target` or `assumption`.

The candidate fails if routine work still needs a trade, if a task needs destructive opening, or if the fleet becomes a single point of failure.

## 2. Inherited constraints

| ID | Constraint | Label |
|---|---|---|
| BRIEF-C1 | Maintenance is the fifth stage; service and repair stay automated. | target |
| BRIEF-C2 | Buildings expose machine routes and replaceable modules; routine work is non-destructive. | target |
| BRIEF-C3 | Recurring wear work is scheduled and executed autonomously. | target |
| BRIEF-C4 | Real-world variability, codes, wear, and scaling from house to bunker are handled. | target |
| BRIEF-C5 | Cost is a success metric; a large human burden fails the intent. | target |
| OCE-C1 | Concept-only; no validation or physical service; autonomy stays out of the sole protective path. | constraint |
| OCE-C3 | Isolation, zero-energy checks, closed orders, guards, and sign-off bound hazardous service. | constraint |
| BUNKER-C1 | No interval is approved; non-entry inspection is preferred and confined-space rules stay human. | constraint |
| BUNKER-C2 | Access to concealed work and lifecycle records precede concealment. | constraint |
| DD02-C1 | DD02 must deliver galleries, cassettes, hatches, ports, routes, anchors. | TBD |

## 3. Labeled assumptions

- AS-01 (`target`): design life is 30 years with a refit at year 12-15.
- AS-02 (`assumption`): serviceable assets sit in galleries or cassettes on a 1.2 m grid.
- AS-03 (`target`): routine parts are at most 20 kg and fit a 600 x 600 mm cassette.
- AS-04 (`assumption`): the digital twin is the authoritative configuration record.
- AS-05 (`assumption`): 12 months of wear parts and one spare robot per class are stocked.
- AS-06 (`target`): human response is 24 h non-safety and 4 h safety-adjacent.
- AS-07 (`assumption`): indoor robots meet IP54; drones fly under civil UAS rules.
- AS-08 (`target`): confirmed-fault precision is at least 90 percent.
- AS-09 (`target`): two crawlers, one climber, one pipe crawler, two rail arms per 5,000 m2; one drone per 10,000 m2.

## 4. Analysis

### 4.1 Fleet and operating model

Fixed sensors screen; robots confirm and act; neither is a safety function.

| ID | Element | Role | Figure |
|---|---|---|---|
| DD06-FLT-001 | Fixed sensor node | Thermal, acoustic, vibration, flow, pressure, gas, moisture, imaging | 1 per 2 cassettes |
| DD06-FLT-002 | Floor crawler | Gallery inspection, manipulation, part swap | 150 kg; 8 kg arm; 6 h |
| DD06-FLT-003 | Wall/ceiling climber | High wall, ceiling, soffit work | 20 kg payload |
| DD06-FLT-004 | Facade/roof drone | External imaging, sealant, latch release | Tethered or docked; 15 min |
| DD06-FLT-005 | Rail arm | Fixed high-reach work | 100 kg; 1.1 m reach |
| DD06-FLT-006 | Pipe crawler | Drain and vent inspection, jetting | DN 100-400; 150 m tether |
| DD06-FLT-007 | Tool magazine | Brush, spray, vacuum, torque, cutter, imaging | Six tools; 30 s change |

The route is seven days: sensors screen, crawlers sweep twice weekly, a rail arm covers high bays, and the drone flies monthly and after storms. Climbers need a rail or hatch; adhesion is weakest on wet, dusty, or curved surfaces (S-05, 2026-12-10). Analogues bound expectations: indoor drones fly 12.5 min (S-02); sewer crawlers reach 500 m (S-03); a jetting crawler works 150-1000 mm (S-04); a climber carried 18 kg (S-05); a facade arm claims triple speed with one operator (S-06); linear units carry 100-300 kg (S-07); a quadruped carries 20 kg (S-08); a legged inspector is IP67 (S-09, all 2026-12-10).

### 4.2 Docking, charging, and spares

Each zone has a covered dock with a 48 V pad and fire-separated battery bay. Wireless transfer targets 75-85 percent (S-11, 2026-12-10); a cited dock recharges 20-90 percent in 32 min (S-10, 2026-12-10). A 20 m2 depot per 5,000 m2 holds bins, RFID, and kitting. Removed parts return for recycling; consumables ride DD03. An orchestrator holds the twin, work queue, and spare state; it plans and records but does not certify.

### 4.3 Task families

A1 teleoperated, A2 supervised autonomous, A3 conditional autonomous in a marked zone, A4 full autonomous with verified exclusion. Durations are medians.

| ID | Task | Method | Cadence | Duration | Level |
|---|---|---|---|---|---|
| DD06-TSK-001 | Filter swap | Cassette out, bag, new filter, delta-P | 90-180 d | 8-12 min | A4 |
| DD06-TSK-002 | Belt service | Strobe, tension, swap, re-tension | 180 d / 3 y | 25 min | A3 |
| DD06-TSK-003 | Seal swap | Extract, clean, insert, leak check | 365 d or leak | 20 min | A3 |
| DD06-TSK-004 | Pump/valve/fan | Isolate, swap cartridge, align, test | 180-365 d | 30-60 min | A2 |
| DD06-TSK-005 | Coil cleaning | Contained spray, brush, rinse, extract | 180-365 d | 20-40 min | A3 |
| DD06-TSK-006 | Drain jetting | Camera, jet, debris extraction | 180 d or event | 15-30 min | A2 |
| DD06-TSK-007 | Roof/gutter | Drone survey; gutter crawler or vacuum | 90-180 d | 20-45 min | A2 |
| DD06-TSK-008 | Facade cassette | Release, suction cup, swap | 5-10 y or event | 60-120 min | A2 |
| DD06-TSK-009 | Sealant renewal | Route, clean, prime, inject, tool | 5-8 y | 30 min/joint | A3 |
| DD06-TSK-010 | Coating touch-up | Abrade, clean, spray, cure check | 3-5 y or condition | 20-40 min/m2 | A3 |
| DD06-TSK-011 | Crack mapping | Overlapping imaging, classify, overlay | 365 d | 15-30 min/100 m2 | A3 |
| DD06-TSK-012 | Crack injection | Port, seal, inject, cure, verify | event | 10-20 min/m | A2 |
| DD06-TSK-013 | Spall patch | Hydrodemolish or mill, clean, mortar, profile | event | 60-120 min | A2 |
| DD06-TSK-014 | Corrosion treat | Abrade, convert, prime, coat, thickness | event / 2-3 y | 30-60 min | A3 |
| DD06-TSK-015 | Pest/air response | Sample, image, treat or UV-C, re-test | event / 30 d | 10-20 min | A3 |
| DD06-TSK-016 | Battery/electronics | Isolate, unplug, swap, self-test | 3-7 y or condition | 15-30 min | A3 |

Mechanics have precedent: aerosol sealing closes 16 mm leaks (S-12); scheduled coil wash exists (S-13); hydrodemolition is selective and claimed 25x faster (S-14); a cable robot placed facade modules at 40 floors (S-15); roof drones make thermal records (S-16); a gutter crawler cleans 9 m in 5 min (S-17); a tethered drone washes facades (S-18, all 2026-12-10).

### 4.4 Access required from DD02

| ID | Requirement | Why |
|---|---|---|
| DD06-ACC-001 | Gallery 900 mm wide x 2100 mm high, 1.2 m grid | Passage and arm swing |
| DD06-ACC-002 | Front cassette 600 x 600 mm, blind-mate fluids and power | Swap without opening the wall |
| DD06-ACC-003 | Hatch 500 x 500 mm, 15 kg, captive, tool-operated | Plenum and sump access |
| DD06-ACC-004 | Port: 48 V 10 A, data, DN 15 supply, DN 20 drain | Tool power, water, extraction |
| DD06-ACC-005 | Test port: air DN 8, water DN 10, 25 mm surface | Tests without disassembly |
| DD06-ACC-006 | Marked route 900 mm, 1.2 m turn, 20 mm joints | Localization and repetition |
| DD06-ACC-007 | M8 rails and anchors at 1.0 m, 150 kg | Climber and rail support |
| DD06-ACC-008 | Facade anchor 200 kg, 6 m grid, latchable cassette | External work and tether |
| DD06-ACC-009 | Extraction collar DN 50 at wet or dusty tasks | Contaminant capture |
| DD06-ACC-010 | Sealed dockable waste cartridge 20 L | Spill-free removal |

Missing items drop the family to human work.

### 4.5 Diagnosis and fault isolation

Sensing covers thermal (-20 to 150 deg C), ultrasound, vibration, flow, pressure, gas, moisture, and imaging (DD06-SEN-001 to 008). Logic: detect, classify, run a port test, confirm by second modality or persistence, then log, inspect, or order. Confidence gates are 0.6 and 0.85; safety-adjacent faults need two modalities. The twin keeps evidence. False positives get baselines, drift checks, cross-voting, and no-fault review; false negatives are worse, so A4 stays below 0.9 recall (OQ-04).

### 4.6 Execution, contamination, and verification

Tools change from the magazine; a shrouded HEPA extractor and droplet tray with DN 20 drain contain dust and water. Debris is bagged; process water is filtered and returned. Tasks end on delta-P, flow within 10 percent, five-minute leak hold, torque within +/-10 percent, thermal delta, image match, or fill profile. The robot writes time, pose, tool, part lot, raw hash, and images. E1 is robot-verified; E2 adds human review for safety-adjacent and first-of-kind work. Records follow ISO 19650 (S-21), ISO 23247 (S-22), ISO 55000 (S-20), and EN 13306 (S-23, 2026-12-10). A robot record is not a release.

### 4.7 Degraded modes and fallback

| Condition | Response | Fallback |
|---|---|---|
| Radio loss | Stop, beacon, retry | Cached mission; human recovery |
| Localization loss | Stop, mark pose | Teleoperation or tow |
| Sensor failure | Redundant node, derate | Manual measurement |
| Dock or power loss | Second dock; park on 4 h UPS | Corded charge; generator |
| Water loss | Defer wet work | Bottled top-up |
| Orchestrator outage | Cached queue | Paper orders |
| Contamination | Isolate, extract | Human clean and clearance |
| Weather | Ground drone, defer | Temporary fix |

Manual valves, controls, schematics stay at each dock.

### 4.8 Fleet failure and redundancy

Each class has N+1 units per cluster; no dock, node, or orchestrator is unique. A second rail carriage covers rail loss. Serious failures are falls, drone loss, entrapment, wrong parts, contamination, and common-mode software; mitigations are catch lines, geofencing, RFID, extraction, and staged software.

### 4.9 Metrics

| ID | Metric | Target |
|---|---|---|
| DD06-MET-001 | Autonomous completion | >= 95 percent |
| DD06-MET-002 | Human interventions per 1,000 tasks | < 50 |
| DD06-MET-003 | Access time, p95 | 15 min indoor; 4 h facade |
| DD06-MET-004 | MTTR | <= 2 h |
| DD06-MET-005 | Scheduled-to-reactive | >= 80:20 |
| DD06-MET-006 | Unplanned downtime | <= 8 h/asset-year |
| DD06-MET-007 | Cost | 8-15 USD/m2-year (2026) |
| DD06-MET-008 | False work orders | <= 10 percent |
| DD06-MET-009 | Spares fill and verification | >= 99 percent |

Cost is weakest; capex may dominate small houses.

### 4.10 Thirty-year lifecycle (target)

| Years | Work | Change | Gate |
|---|---|---|---|
| 0-3 | Baseline, shadow, wear-in service | Calibration; twin loaded; tuning | Commissioning; first audit |
| 3-10 | Pumps, fans, seals, coating, gaskets | Restock; cassette and rail renewal | Condition and facade review |
| 10-15 | Plant refit, controls, relining | Fleet generation change | Refit gate |
| 15-20 | Second coating, concrete patches | Structural trials | Structural review |
| 20-30 | Major plant, roof membrane, end-of-life | Fleet refurbishment; reuse study | Capital renewal; decommission |

A 30-year life needs refit space and lifting designed now.

### 4.11 Current practice

Current practice is periodic human service under warranty: a van, a work order, and a call-out. Window cleaning may take four people (S-06); US drone work is visual-line-of-sight under 55 lb (S-19, 2026-12-10). Warranties demand approved technicians and exclude wear parts. The candidate moves access, spares, response, and records toward capex; warranties must accept robot evidence and handover must state access limits.

These stay human: major structural repair after settlement or impact (judgment and code sign-off); refrigerant charging and brazing (certified skill, A2L safety, vacuum tools); gas pipe and combustion service (purging, analysis); and electrical upgrades (circuits, panels, utility coordination, inspection). They are infrequent, high-consequence, and poorly suited to a general robot; the fleet isolates, photographs, and prepares, and a qualified person signs.

## 5. Candidate design or process

1. DD02 lays out the service anatomy; DD05 populates it; DD06 signs the access check bay by bay.
2. A 30-day shadow period baselines assets, maps routes, and seeds the twin.
3. Sensors screen and robots sweep; anomalies are isolated before any order exists.
4. The orchestrator kits the job and dispatches the nearest robot, which extracts and bags waste.
5. Verification passes the task or rework keeps it open; E2 waits for human review.
6. Removed parts return for recycling; stock and twin reconcile; the fleet self-inspects annually; the refit renews plant and fleet.

This replaces the service van, BMU crew, and paper record, not the engineer, electrician, or refrigerant technician.

## 6. Interfaces and dependencies

| ID | Interface | Counterpart | Status |
|---|---|---|---|
| DD06-IF-001 | Access anatomy and dimensions | DD02 | TBD |
| DD06-IF-002 | Connections and commissioning baseline | DD05 | TBD |
| DD06-IF-003 | As-built tolerance and hidden work | DD04 | TBD |
| DD06-IF-004 | Scheduling, map, command bus | DD09 | TBD |
| DD06-IF-005 | Evidence and liability rules | DD07 | TBD |
| DD06-IF-006 | Cost and lifecycle model | DD08 | TBD |
| DD06-IF-007 | Spares and consumables | DD03 | TBD |
| DD06-IF-008 | Dock power, 48 V bus, backup | Energy design | TBD |
| DD06-IF-009 | Entry, isolation, rescue | BUNKER-01 / OCE | constraint |

A CTL-01-derived base is plausible for floor work, but not yet a maintenance machine.

## 7. Failure modes and mitigations

| ID | Mode | Detection | Mitigation | Residual |
|---|---|---|---|---|
| DD06-FM-001 | Fall or drone loss | Tether load, vacuum, link, fence | Catch line, dual vacuum, tether, geofence | Anchor or roof damage |
| DD06-FM-002 | Crawler trapped | Tension, stall | Reverse, recovery hook | Pipe access |
| DD06-FM-003 | Wrong part or tool drop | RFID, load cell, vision | Kit check, tether, soft zone | Latent wear |
| DD06-FM-004 | Contamination spread | Particle counter | Source extraction, isolate | Duct re-clean |
| DD06-FM-005 | Missed fault or false flood | Trend, precision | Two modalities, baseline, review | Latent failure; visits |
| DD06-FM-006 | Dock or battery fire | Heat, gas, smoke | Separated bay, isolate, suppress | Depot loss |
| DD06-FM-007 | Cyber or orchestrator fault | Heartbeat, audit | Cached queue, signed commands | Manual period |
| DD06-FM-008 | Common-mode software | Canary robot | Staged versions, rollback | Fleet pause |

## 8. Open questions and TBDs

- OQ-01: What mass and payload can floors and galleries carry? Evidence: structural calculation on DD02 sections.
- OQ-02: Do 900 mm galleries cost more than they save? Evidence: DD08 trade study.
- OQ-03: Which refrigerant, gas, and electrical tasks can be certified for robots, by whom? Evidence: DD07 review.
- OQ-04: What seeded-fault test proves 0.9 recall? Evidence: full-scale mock bay trials.
- OQ-05: What twin schema and cyber boundary are acceptable? Evidence: DD09 threat model.
- OQ-06: Does the cost target hold at house scale? Evidence: DD08 model with fleet capex.
- OQ-07: Will insurers and authorities accept E1 records? Evidence: DD07 precedent and pilot audit.
- OQ-08: How do drones fly beyond line of sight at dense sites? Evidence: waiver case.

## 9. Goal check

1. Complete buildings, not subsystems? **Partly.** It covers fabric, envelope, drains, HVAC, and electrical wear, but depends on DD02/DD05 for the anatomy.
2. Systems integrated during the build? **Partly.** DD06 imposes ports and routes, but integration is DD05, not demonstrated here.
3. Maintenance autonomous and non-destructive? **Partly.** All 16 families are robot-assigned without wall opening, but refrigerant, gas, major electrical, and structural repair stay human.
4. Real-world variability handled? **Partly.** Sensing, baselines, degraded modes, and fallback address wear and weather; unusual defects and legacy buildings remain weak.
5. Cheap, high-quality, mansion-like outcome? **Partly.** It targets 8-15 USD/m2-year and mansion-grade fabric, but fleet capex may dominate small houses; DD08 has not tested it.

## 10. Sources

All accessed 2026-12-10.

- S-01: BRIEF.md, this repository, fixed owner prompt.
- S-02: Flyability, "Elios 3", https://www.flyability.com/elios-3.
- S-03: Envirosight, "ROVVER X", https://envirosight.com/products/rovver-x/.
- S-04: Sewer Robotics, "Water Jet Cutting", https://www.sewerrobotics.com/water-jet-cutting/.
- S-05: International Climbing Machines, "Vacuum Held Climbing Robots", https://www.climbing-robots.com/vacuum-held-climbing-robots.
- S-06: Skyline Robotics, "Meet Ozmo", https://skylinerobotics.com/meet-ozmo.
- S-07: KUKA, "Linear unit KL 100", https://www.kuka.com/en-us/products/robotics-systems/robot-periphery/linear-units/kl-100.
- S-08: Boston Dynamics, "Spot Arm", https://bostondynamics.com/products/spot/arm/.
- S-09: ANYbotics, "ANYmal", https://www.anybotics.com/robotics/anymal/.
- S-10: DJI, "DJI Dock 2 FAQ", https://enterprise.dji.com/dock-2/faq.
- S-11: WiBotic, "Wireless Charging Systems", https://www.wibotic.com/learn/how-it-works/.
- S-12: Aeroseal, "How Aeroseal Duct Works", https://aeroseal.com/how-aeroseal-duct/.
- S-13: Johan Filter, "Robowash", https://www.johanfilter.com/products/hvac-and-clean-room-products/robowash-automated-cooling-coil-cleaning-system.
- S-14: Conjet, "Hydrodemolition robots", https://www.conjet.com/hydrodemolition-robots/.
- S-15: Fraunhofer IPA, "Hephaestus", https://www.ipa.fraunhofer.de/en/reference_projects/Hephaestus.html.
- S-16: DroneDeploy, "Roofing", https://www.dronedeploy.com/solutions/roofing/.
- S-17: iRobot, "Looj 330 fast facts", https://media.irobot.com/download/00385.0414.FastFacts.Looj330_NoPricing.pdf.
- S-18: Aerones, https://aerones.com/.
- S-19: FAA, "Part 107", https://www.faa.gov/newsroom/small-unmanned-aircraft-systems-uas-regulations-part-107.
- S-20: ISO 55000:2024, https://www.iso.org/standard/83053.html.
- S-21: ISO 19650-1:2018, https://www.iso.org/standard/68078.html.
- S-22: ISO 23247-1:2021, https://www.iso.org/standard/75066.html.
- S-23: EN 13306:2017, https://shop.standards.ie/en-ie/standards/en-13306-2017-344714_saig_cen_cen_788741/.
- S-24: BS EN 1808:2015, https://knowledge.bsigroup.com/products/safety-requirements-for-suspended-access-equipment-design-calculations-stability-criteria-construction-examinations-and-tests.

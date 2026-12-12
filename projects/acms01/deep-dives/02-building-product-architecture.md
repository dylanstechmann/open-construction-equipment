<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 02 - Building product architecture

> **HISTORICAL ORIGINAL - the current integrated reference is [architecture-v1.md](../system/architecture-v1.md).** This deep dive keeps its original analysis and verdict; current changes and errata are in v1 and [review-resolution.md](../system/review-resolution.md).

> **Errata 2026-12-11:** Kept as the independent original. Architecture v1 and cost-ledger.csv supersede the values below. 120 m2 is superseded by 107 m2 net / 125 m2 gross (V0) and 132 m2 net / 150 m2 gross (V1); the 1.20 m pinch is superseded by 1.35 m and the terminal is 900 mm; the 60 A apartment service is superseded by 100-125 A; parked-M2 clear width 1.10 m; planks are 0.85 t on a 1.25 t hoist; the 32 dB Rw line is withdrawn. See architecture v1 sections 2, 6.

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

Core question: what must a building be like, physically and spatially, for machines to build it and then maintain it for decades without opening walls, while it stays mansion-like in space, systems, and durability?

The answer is a **product platform**, not one house: fixed layers, grids, joint logic, cartridge cells, gallery dimensions, and interface rules, with variant parameters for area, storeys, and service topology. In scope: layer separation, cartridges, cassettes, structure, foundations, lifts, robot routes, compartmentation, human coexistence, quality, a bunker variant, apartment stacking, and a variant matrix. Out of scope: materials, machines, commissioning, maintenance, code, cost, and software.

## 2. Inherited constraints

- IC-01 `target`: complete buildings with electrical, plumbing, HVAC, and controls integrated during the build, not retrofitted. [BRIEF.md](../BRIEF.md) lines 11-12, 15.
- IC-02 `target`: autonomous, non-destructive maintenance; access paths, modular parts, and service interfaces exist by design. BRIEF lines 13-14, 26-29.
- IC-03 `target`: scale from house through mansion-scale bunker to apartments and larger. BRIEF line 34.
- IC-04 `target`: mansion-like space, systems, and durability; quality not traded for cost. BRIEF lines 8, 16.
- IC-05 `target`: cost approaches bulk materials plus energy across life. BRIEF lines 9, 35.
- IC-06 `target`: handle real-world variability of site, codes, wear, and failure. BRIEF line 33.
- IC-07 `constraint`: BUNKER-01 is non-habitable with open gates; V3 cannot borrow a habitability claim.
- IC-08 `constraint`: OCE-CTL-01 is a loader concept, not an installer; machine envelopes are DD04 inputs.
- IC-09 `constraint`: every value is concept-only until signed human review.

## 3. Labeled assumptions

- AS-01 `target`: one parametric platform covers 120 m2 to 1,000 m2 without bespoke detailing; falsified above a 1.6x detail multiplier.
- AS-02 `target`: a 1.80 m wide, 2.10 m high gallery passes one M2 robot and one walking human; 1.20 m is the pinch minimum.
- AS-03 `target`: no cartridge exceeds 250 kg; most types stay at or below 60 kg for one-robot handling.
- AS-04 `assumption`: coded blind-mate couplers can be dry-break, self-sealing, and robot-latched; falsified by re-torquing or spills.
- AS-05 `target`: structure holds +-10 mm, setting layers absorb +-15 mm, robots dock to +-5 mm on fiducials.
- AS-06 `target`: the machine layer consumes at most 12 percent of gross floor area.
- AS-07 `target`: every fixture sits within a 10 m branch run of a cartridge bay.
- AS-08 `assumption`: fire-stopping can be a reusable block in a pre-formed frame, not site sealant.
- AS-09 `target`: 7.2-9.0 m column-free spans are normal; 12 m is a TBD larger-structure case.
- AS-10 `assumption`: owners accept visible cartridge fronts and service-side fasteners.

## 4. Analysis

### 4.1 Where current archetypes fail

| Archetype | Failure | Cause |
|---|---|---|
| Frame with cavity services | Every repair opens a wall, then paint and patch | Services buried in studs or floor zones |
| Printed or masonry walls | Chases cut by hand; pipes cast in, unreachable | No designed void, no removable layer |
| Volumetric prefab | Pump failure means pod surgery | Module finished before service separation |
| Unitized curtain wall | Needs external BMU and sealant renewal | Access outside, seals chemical |
| Office raised floor | Plenum only 150-300 mm, cable only, no fluids or robots | Sized for wire, not bodies or water |
| Basement plant room | Long branches, single failure point, entry into the dwelling | Centralized instead of distributed |
| Suspended ceiling | Unserviceable hidden void; fragile human-only panels | Access as afterthought |

In all of them access is what is left over; the brief requires the reverse.

### 4.2 The two-building principle

Every variant contains two buildings. The **Human Layer** (DD02-ITEM-001) is daylit, acoustically separate, generous, and almost service-free. The **Machine Service Layer** (MSL, DD02-ITEM-002) is a connected network of galleries, lofts, shafts, and cartridge bays carrying every wet, hot, moving, filtering, and consumable component. They meet only at coded penetration cells and coupler plates.

Normal housing squeezes servant space into remnants; here the MSL is planned first at machine dimensions and rooms fill the intervals: cell -> bay -> gallery -> grid -> room module -> facade module. If an item cannot be reached from the MSL it cannot be specified. Call this the **reachability rule** and gate design reviews on it.

The MSL is a separate environmental class: drainable, washable, separately conditioned, lit at 200 lux, zone-coloured, with 1 percent fall to sumps. No wet gallery sits above a habitable ceiling without a drip tray and tell-tale.

### 4.3 Service-layer topology

- **Spine** (V0, V1): one long-axis gallery plus a 1.80 m roof loft; cartridges sit on the spine and branches stay short.
- **Ring plus cross** (V2): 1.80 m perimeter ring, two cross galleries, service basement under the wet half.
- **Outer gallery** (V3): a 2.00 m ring between retaining wall and habitable envelope, doubling as drainage and dehumidification buffer, with sump, dual pumps, and inspection ports through the cover.
- **Utility core** (V4): shared 6.0 x 9.0 m core, 2.40 m floor landing; each unit's isolation cartridge sits on the landing, never inside the unit. A 600 mm chase behind the entry wall feeds kitchen and bathrooms.

Galleries stack where possible so shafts align and one lift serves all plant floors. Each ends at a 1.20 x 2.20 m service door to outside or common area.

### 4.4 Utility cartridges

All plant becomes a **cartridge** (DD02-ITEM-003): a sealed, labelled, mass-limited box in a standard cell, 300 mm module, 600 mm deep, 1,800 or 2,100 mm high; plant takes 600 or 900 mm double cells.

| ID | Cartridge | Cell (mm) | Mass target |
|---|---|---|---|
| DD02-CT-01 | Electrical panel | 600 x 1800 | 35 kg |
| DD02-CT-02 | AHU / ERV | 900 x 2100 | 180 kg |
| DD02-CT-03 | Water manifold | 600 x 1800 | 40 kg |
| DD02-CT-04 | Filter bank | 300 x 1800 | 5 kg each |
| DD02-CT-05 | Pump pair, duty/standby | 600 x 1800 | 45 kg |
| DD02-CT-06 | Battery buffer | 900 x 2100 | 220 kg |
| DD02-CT-07 | Dehumidifier (bunker) | 600 x 1800 | 70 kg |

Each cartridge meets its bay at one **coupler plate** (DD02-ITEM-004), 300 x 400 mm, with four keyed ports: power, data, supply, return, plus condensate. Keying makes misconnection impossible. One quarter-turn lever clamps and seals; the robot reaches it with one tool. Every bay has isolation, a test port (OCE `IF-SRV-001` pattern), and a drip cup. Wet services are N+1 and battery/AHU cells are twin, so a swap never drops load. Spent cartridges leave in sealed shells for refurbishment. Bay openings are cell size plus 25 mm; plant and roof hatches are 1.20 x 2.20 m.

### 4.5 Replaceable cassettes

The envelope is a cassette set (DD02-ITEM-005): floor 1,200 x 7,200 mm, partition 1,200 x 2,700 mm, facade 1,200 x 3,000 mm at 350 mm depth, roof 1,200 x 2,400 mm. Each is independently removable without touching neighbours. Joints are dry: EPDM gaskets compressed by cam latches at 600 mm centres. No adhesive, mortar bed, site sealant, or wet screed. Fasteners are captive and reachable from the service side or outside. Facades carry integrated shading, an operable vent, and a deep reveal; glazing is a serviceable sub-cassette.

Removal needs a 1.20 m handling zone and 1.50 m exclusion; ten percent spares of each type are stored on site.

### 4.6 Structure, grid, and tolerance

Structure is printed or precast with 200 mm service voids in beam webs and penetration cells at 600 mm centres. Grid is 7.2 m for houses and apartments, 8.4 m for the mansion, 9.0 m for the bunker; 12 m stays TBD. Floor cassettes bear on setting rails, never wet beds.

Tolerance is a budget:

| Interface | Structure | Setting layer | Robot |
|---|---|---|---|
| Position | +-10 mm | rail adjusts +-15 mm | dock +-5 mm on fiducial |
| Coupler | fixed | floats +-10 mm lateral, +-5 mm axial | compliant wrist |
| Cassette joint | 6 mm gap | gasket takes 4-9 mm | guided jig |

The foundation is the datum: interface slab with anchor channels, cast service ports, and sump, surveyed before anything lands. No post-handover drilling; new penetrations use reserved cells.

### 4.7 Access classes

Each object gets a class: **SAC-0** tool-free in-place service (filters, lamps, seals); **SAC-1** robot swap with isolation, no adjacent dismantling (cartridges, cassettes); **SAC-2** swap needing shutdown or prop (major plant); **SAC-3** structural or life-limited, human-supervised or crane (beams, raft). A specification without a class is incomplete. SAC-3 above 2.10 m needs a designed anchor and lift plan.

### 4.8 Compartmentation and acoustics

The MSL is its own 60-minute compartment; battery cells are 90 minutes and vent outward. Every habitable penetration sits in a pre-formed frame with a reusable intumescent block; dampers sit in the bay. Acoustic separation is 32 dB Rw target with independent 25 kg/m2 lining, resilient clips, decoupled sleeves, drop-sealed doors, and bay-side silencers. No downlight or switch pierces the membrane into a wet gallery; all are cassette-integrated, wired from the service side.

### 4.9 Human and robot coexistence

Robots have priority in the MSL; humans enter with a presence badge and local mute. Docking pads and charging docks sit at gallery ends, with a 1.50 m marked exclusion around any working robot. In the Human Layer, robots work to schedule and are otherwise absent. A 1.80 m gallery leaves 900 mm clear beside a parked M2. Stairs are 1.20 m clear; lifts are paired passenger and freight cars of 1.40 x 2.20 m, 1,000 kg, 1.10 m door, so cartridges never ride with people. A house uses a roof hatch and 1,000 kg hoist beam instead. Lighting, grabrails, and floor marking let a human do everything a robot can, slower.

### 4.10 Quality generators

The machine moves yield quality: no bulkheads or boxed pipes, so ceilings stay at 2.70 m minimum and 3.60 m in reception rooms; column-free rooms 4.50-6.50 m deep for daylight; facades at a 25-40 percent glazing target with external shading; quiet galleries buffering bedrooms; durable cassette surfaces; and systems upgradeable without touching finishes. The 12 percent premium buys back the bulkheads and chases conventional plans spend anyway.

### 4.11 Bunker variant

V3 wraps the platform in a BUNKER-01-like cut-and-cover enclosure: 0.8 m earth cover target, retaining wall, outer gallery, sump with duty/standby pumps, dehumidifier cartridges, moisture sensors on the earth face. The habitable envelope is structurally independent of the retaining wall, so earth pressure and settlement do not enter the cassettes. Habitability is unproven; BUNKER-01 stays non-habitable and every BG gate stays open. Depth, waterproofing, uplift, and egress are TBD from BUNKER-01 and DD07.

### 4.12 Apartment stacking

V4 stacks 4-8 storeys of the same bay around the core. Unit partitions are cassettes; party walls are double cassettes with a 50 mm cavity. The unit spine is the 600 mm entry chase, its isolation cartridge on the common landing, so a filter change never enters a dwelling. Risers sit in the core at every landing. Lobby and stair pressurization are TBD. Stacking repeats the plan, not the ground floor, which holds plant, store, and service entry.

### 4.13 Variant matrix

| Variant | Target GFA | Storeys | Grid | Service layer | Robot class | Status |
|---|---|---|---|---|---|---|
| V0 house | 120 m2 | 1 | 7.2 m | spine + roof loft | M2 | target |
| V1 house | 180-240 m2 | 2 | 7.2 m | spine both floors + loft | M2 | target |
| V2 mansion | 400-600 m2 | 2 + basement | 8.4 m | ring + cross + basement | M2, M3 | target |
| V3 mansion bunker | 600-1,000 m2 | 2 + basement | 9.0 m | outer ring 2.0 m | M2, M3 | TBD structure |
| V4 apartments | 1,200-4,000 m2 | 4-8 | 7.2 m + core | shared core | M2, M4 | TBD egress/fire |
| V5 larger | 5,000 m2+ | 1-3 | 12 m | street galleries | M2, M3 | TBD |

M2 mobile manipulator is 700 x 1,100 mm, 80 kg, 1.4 m reach; M3 facade crawler, M4 shaft climber, M5 plant gantry. All are envelope targets, not released machines.

## 5. Candidate design or process

Candidate: **Platform P2, Served Shell**. It replaces wet-trade fix, chasing, bulkheads, suspended ceilings, sealant facades, and trade sequencing with a layer order a machine can execute:

1. Survey datum; place interface slab, anchors, service ports, sump.
2. Erect gallery walls and frame; leave cartridge and penetration cells open.
3. Fix mains on gallery brackets; no burial.
4. Set floor cassettes on rails, then partitions, roof, and facades with robot jigs.
5. Fit cartridges, clamp couplers, test at bay ports.
6. Hand over with fiducial map, cartridge register, and tolerance record.
7. Operate by scheduled swaps, condition monitoring, cassette replacement.

Detailing rules make it checkable: no service in a cavity; every penetration in a cell; every replaceable item within M2 reach; no adhesive in removable joints; fasteners from the service side; nothing over 250 kg above 2.10 m without a hoist; independent cassette removal; isolation and test port per bay (OCE `IF-SRV-001` pattern); fiducials on every docking face; no wet screed.

## 6. Interfaces and dependencies

| ID | Counterpart | Content | Status |
|---|---|---|---|
| DD02-IF-01 | DD04 | Machine envelope, payload, docking, charging | TBD |
| DD02-IF-02 | DD03, DD05 | Coupler and cassette material/fire performance | TBD |
| DD02-IF-03 | DD05 | Test ports, flush and fill, commissioning | TBD |
| DD02-IF-04 | DD06 | Wear targets, swap intervals, inspection windows | TBD |
| DD02-IF-05 | DD07 | Evidence set, inspection access, classification | TBD |
| DD02-IF-06 | DD08 | Service-area ratio, refurbishment loop | TBD |
| DD02-IF-07 | DD09 | Fiducial map, twin, route graph | TBD |
| DD02-IF-08 | BUNKER-01 | Geometry, cover, drainage, gates | TBD |
| DD02-IF-09 | Energy | Charging dock, buffer battery, isolation | TBD |

Dependencies run through DD03, DD04, DD07, and DD08.

## 7. Failure modes and mitigations

| ID | Failure | Detection | Mitigation | Residual |
|---|---|---|---|---|
| DD02-FM-01 | Coupler leak at swap | Drip sensor, pressure decay | Dry-break, N+1, tray to sump | Seal wear |
| DD02-FM-02 | Blind-mate misalignment | Force spike, camera | Float, chamfer, compliant wrist | Connector damage |
| DD02-FM-03 | Robot stranded | Heartbeat loss | 1.20 m pinch, pull handles, manual tow | Blocked route |
| DD02-FM-04 | Cartridge over mass | Weigh-in | 250 kg cap, plant-room gantry | Two-robot lift |
| DD02-FM-05 | Damper jammed | Torque and position sensor | Reusable block, robot cycle | Compartment breach |
| DD02-FM-06 | Condensation in gallery | Humidity sensor | Drain fall, tray, dehumidifier | Lining mold |
| DD02-FM-07 | Tolerance stack closes joint | Survey audit | Setting rails, reserved cells | Cassette rework |
| DD02-FM-08 | Fleet unavailable | Backlog | On-site SAC-0 spares, human fallback | Deferred service |
| DD02-FM-09 | Human trapped | Badge, door contact | Two exits, manual release, 900 mm route | Smoke panic |
| DD02-FM-10 | Battery cell fire | Cell and bay sensors | 90 min cell, outward vent, isolation | Smoke damage |
| DD02-FM-11 | Cassette wind uplift | Pull test | Mechanical latch, not sealant | Gasket fatigue |

## 8. Open questions and TBDs

- OQ-01: What is the real M2 envelope and payload? Close in DD04.
- OQ-02: Can a dry-break coupler survive 1,000 cycles? Close with DD05 bench cycling.
- OQ-03: What is the fire rating of a printed cassette joint? Close with DD03 furnace data.
- OQ-04: Does the 12 percent premium survive DD08 costing including refurbishment?
- OQ-05: Which apartment egress and pressurization rules bind V4? Close in DD07.
- OQ-06: Can a reusable penetration block match a sealed one's rating? Close with test evidence.
- OQ-07: How is the fiducial map updated after a cassette change? Close in DD09.
- OQ-08: What is the V3 structural independence detail? Close with BUNKER-01.
- OQ-09: Does 2.10 m clear the tallest cartridge plus jig? Close with a DD04 handling study.

## 9. Goal check

The full five-question record, evidence and drift findings live in the paired [goal check](../goal-checks/DD02.md). Verdict: `INTEGRATED WITH UNRESOLVED DRIFT`. This section is a pointer only; the goal check is the single maintained five-question record.

## 10. Sources

Titles from general knowledge; contents not re-verified for this dive.

- ISO 20887:2020, Design for disassembly and adaptability - principles, requirements and guidance.
- ISO 15686-1:2011, Buildings and constructed assets - service life planning, Part 1.
- BS 8313:1997, Code of practice for accommodation of building services in ducts.
- Brand, S., *How Buildings Learn*, 1994; Habraken, N.J., *Supports: An Alternative to Mass Housing*, 1972.
- Read 2026-12-10: [BRIEF.md](../BRIEF.md), [BUNKER-01 requirements](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/projects/bunker01/requirements.md), [architecture](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/projects/bunker01/architecture.md), [safety](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/projects/bunker01/safety.md), [maintenance](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/projects/bunker01/maintenance.md), [handover](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/projects/bunker01/handover-requirements.md), [system architecture](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/docs/system-architecture.md), [validation and release](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/docs/validation-and-release.md), [terminology](https://github.com/dylanstechmann/open-construction-equipment/blob/c23d1b6/docs/terminology.md).
- All dimensions and masses are AI-authored targets or assumptions, not released values.

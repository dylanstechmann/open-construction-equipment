<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 05 - Systems integration and commissioning

> **Errata 2026-12-11:** Kept as the independent original. Architecture v1 and cost-ledger.csv supersede the values below. 120 m2 is superseded by 107 m2 net / 125 m2 gross (V0) and 132 m2 net / 150 m2 gross (V1); the 1.20 m pinch is superseded by 1.35 m; the 60 A apartment service is superseded by 100-125 A. See architecture v1 sections 6, 11.

> **HISTORICAL ORIGINAL - the current integrated reference is [architecture-v1.md](../system/architecture-v1.md).** This deep dive keeps its original analysis and verdict; current changes and errata are in v1 and [review-resolution.md](../system/review-resolution.md).

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

Can electrical, plumbing, HVAC, controls, and fire/water services be delivered as a closed set of machine-installable, machine-verifiable, and later machine-replaceable service modules, routed through an accessible service plenum, so that routine installation, commissioning, and replacement need no hand trade and no destructive opening of the building?

In scope: module taxonomy and docks; manipulation features; plenum routing; the set-couple-lock-bond-test process; a commissioning rig and acceptance data package; hot-swap versus isolated replacement; robot lockout/tagout; water and refrigerant containment; condensate and freeze protection; mansion and apartment capacity; load calculation, bonding, AFCI/GFCI, surge, and generator interface; disinfection and stagnation; drainage slope and venting; damper integration; comparison with stick-built and prefab; and the specialist human remainder.

Excluded: structural design, foundations, utility source sizing, gas piping, refrigeration cycle design, control software, apartment core planning, egress strategy, prices, and product selection.

## 2. Inherited constraints

| Source | Constraint | Label |
|---|---|---|
| BRIEF | Services are integrated during the build; hands-on trade work is minimized or eliminated. | target |
| BRIEF | Interfaces, replaceable modules, and machine-sized routes exist; maintenance must not open walls. | target |
| BRIEF | Scale from houses to mansions and apartments; cost is a success metric. | target |
| BUNKER-01 | Penetrations, drainage, and waterproofing stay maintainable before concealment (`BR-015`). | inherited |
| BUNKER-01 | All `BG-001`-`BG-015` gates are unresolved; nothing here authorizes entry or energization. | inherited |
| OCE-CTL-01 | Quick-attach interface and `IF-SRV-001` test-port intent exist; no field autonomy or lift rating exists. | inherited |
| Repository | Concept-only labels, SI units, standards as starting points, not compliance claims. | inherited |

## 3. Labeled assumptions

- `AS-01` (target): overhead service plenum, 350 mm deep x 600 mm wide at 1200 mm bays, in reach of a 1.5-2.0 m manipulator (TBD).
- `AS-02` (target): 20 kg module limit one-arm, 40 kg two-arm or hoist; 120 N insertion limit.
- `AS-03` (assumption): every module passes a factory acceptance test (FAT), ships capped, and is opened only at installation.
- `AS-04` (assumption): refrigerant stays in factory-sealed outdoor monoblocs; indoor distribution is hydronic, so no brazing or charging is routine.
- `AS-05` (target): 120/240 V single-phase houses, 208Y/120 V three-phase mansions and apartments; 200 A, 400 A, and 60 A services respectively (TBD).
- `AS-06` (assumption): the robot carries parallel-jaw, press-jaw, torque, and probe heads plus a calibrated meter.
- `AS-07` (assumption): an authority having jurisdiction (AHJ) accepts robot work and machine records subject to human sign-off; unproven.
- `AS-08` (target): every wet joint sits over a drained tray with a leak sensor.
- `AS-09` (assumption): house, mansion, and apartment share module families; only count and rating vary.

## 4. Analysis

Every dimension and rating below is a target or TBD, never a released value.

### 4.1 Module taxonomy

Each module is serialized, FAT-tested, and family-keyed so a potable unit cannot seat on a drain dock.

| ID | Service | Content and coupling | Isolation | Envelope (target) |
|---|---|---|---|---|
| `DD05-MOD-001` | Riser busway | 225 A feeder, 3 m, bolted joint cover, ground bus | dead | 25 kg |
| `DD05-MOD-002` | Branch busway | 100 A, 1.2 m, tap windows | dead | 12 kg |
| `DD05-MOD-003` | Panel cartridge | 24-space breaker carrier, pre-terminated harness, rear stabs | dead | 600 x 400 mm |
| `DD05-MOD-004` | Meter cartridge | Energy node, CT clamp, LV port | dead | 2 kg |
| `DD05-MOD-005` | Potable manifold | 3/4 in trunk, 1/2 in branches, lever-latch, drain cock | isolate | 600 mm |
| `DD05-MOD-006` | Drain manifold | 40 mm dry-break to 75 mm adapter, 2% seat, rodding eye | wet | 600 mm |
| `DD05-MOD-007` | Fixture dock | Angle stop, trap, vent tee | isolate | 300 mm |
| `DD05-MOD-008` | ERV cartridge | Core, filters, fans, pan, latch-in ports | isolate | 22 kg |
| `DD05-MOD-009` | Duct module | 150 mm insulated, cam-lever joint, pressure ports | air | 1.5 m |
| `DD05-MOD-010` | Condensate lift | Pan, pump, freeze stat, overflow switch | wet | 4 kg |
| `DD05-MOD-011` | Water heater | Heat-pump tank, flex jumpers, routed relief | isolate | 500 mm |
| `DD05-MOD-012` | Battery buffer | 5 kWh LFP, inverter, fire-resistant shell | dead | 55 kg |
| `DD05-MOD-013` | Filter | Sediment and carbon, bypass, dP port | isolate | 300 mm |
| `DD05-MOD-014` | Detection | Addressable base, smoke/heat/CO head, bus port | hot-swap | 1 kg |
| `DD05-MOD-015` | Suppression | Water-mist or clean-agent cylinder, release head | armed | 25 kg |
| `DD05-MOD-016` | Sprinkler branch | Flex drop, listed head, grooved or press tee | wet | 1 m |
| `DD05-MOD-017` | Damper | Motorized fire/smoke damper, feedback, test switch | air | 300 mm |
| `DD05-MOD-018` | LV bus | 24 VDC Class 2, RS-485/CAN, keyed, addressed drops | hot-swap | 1 m |
| `DD05-MOD-019` | Test-port cluster | Pressure, flow, insulation, bond, airflow | various | 2 kg |
| `DD05-MOD-020` | Dock receiver | Chamfers, latch, seal, datum | n/a | per module |

### 4.2 Manipulation features

| ID | Feature | Target | Reason |
|---|---|---|---|
| `DD05-HND-001` | Grip pads with retention groove | 40 mm | Hold without crushing |
| `DD05-HND-002` | Lifting eye | M8 | Hoist above 20 kg |
| `DD05-ALN-001` | Receiver lead-in chamfer | 15 deg | Absorb position error |
| `DD05-KEY-001` | Asymmetric clocking key | one way | No reversed insertion |
| `DD05-KEY-002` | Family keying by blade, pin count, color | per service | No 120/240 V or potable/drain cross-mate |
| `DD05-CAP-001` | Captive fastener | retained | No loose hardware |
| `DD05-FRC-001` | Insertion limit | 120 N | Abort before damage |
| `DD05-WIT-001` | Witness line, latch click, latch switch | flush and closed | Detect partial engagement |
| `DD05-GRD-001` | First-make, last-break ground pin | sequenced | Ground before power |
| `DD05-DRN-001` | Automatic bleed on break | < 20 mL | Spill backstop |

Geometry carries keying; color only confirms it.

### 4.3 Plenum and routing rules

- Power and water in separate lanes 200 mm apart (target), water below power.
- Drainage in a floor trench at 2% (target); supply, power, and air overhead.
- No module behind another; each removes along its own axis.
- Firestop module with inspection face at every rated boundary.
- No return air through the plenum unless lined and damper-protected.
- Every wet joint drains to a sump with level switch and pump.
- Printed bay codes match the controls map and data package.

### 4.4 Code and rating touchpoints

Targets and TBD only; cited documents are starting points.

| Topic | Concept position | Starting point | Unresolved |
|---|---|---|---|
| Load calculation | 200 A house, 400 A mansion, 60 A unit with diversity | NEC 220, 230 | Actual calc, utility capacity |
| Branch protection | AFCI bedrooms/kitchens, GFCI wet areas | NEC 210.8, 210.12 | Listing, robot test method |
| Bonding | Separate bus, 0.1 ohm target | NEC 250 | Electrode system, measured values |
| Assemblies | Form-separated modular assemblies | IEC 61439, UL 67, UL 857 | Temperature rise, fault rating |
| Surge | SPD at service and panels, status on bus | NEC 242 | Rating, coordination |
| Standby | Transfer switch, generator dock, load shed | NEC 702 | Sizing, interlock |
| Potable | Lead-free, disinfection, auto-flush, hot recirculation | NSF/ANSI 61, 372, EPA | Sampling, Legionella plan |
| Drainage | 2% slope, code venting, trap primers | IPC/UPC | Sizing, vent layout |
| HVAC | ERV, duct-leak test, balance +/-10% | ASHRAE 62.2, 90.2, ACCA J/D | Climate sizing |
| Dampers | Feedback and remote test | NFPA 90A, NFPA 72 | Rating, interval |
| Suppression | Addressable detection, cartridge agent | NFPA 72, 13/13R | Hazard class, agent |
| Robot safety | Tool flange, PL d interlock target | ISO 9409-1, 10218, 13849-1 | Gripper, validation |

### 4.5 Capacity and diversity

A 400 A mansion service (target) splits across two 200 A panels, with EV charging under load management. Apartments use a 60 A cartridge and multifamily optional-method diversity at 0.4 (target); house loads sit on a separate meter. A 25 kW generator (target) docks at one point and sheds EV, water heating, battery charging, then non-critical HVAC. The battery cartridge also buffers a 10 min target ride-through for controls and network as a local UPS. Each apartment repeats one service skid, and the riser is shared. Diversity is the only place module count varies by building type.

### 4.6 Containment and freeze protection

Water modules sit over secondary trays; each dock and manifold has a leak sensor feeding an automatic shutoff, and the service entry has a master valve and sump with pump. Refrigerant stays outdoors in factory-sealed monoblocs; where a split is unavoidable, a listed quick-connect pair replaces brazing and the mechanical bay gets a leak detector. Each cooling coil gets a pan, lift pump, freeze stat, secondary pan, and overflow switch. Exposed runs get heat trace and drain-down valves, with a -20 deg C ambient target (TBD).

### 4.7 Comparison

| Criterion | Stick-built | Prefab pod | DD05 modules |
|---|---|---|---|
| Site labor | High coordination | Factory, crane | Robot, low coordination |
| Inspection | Concealed, staged | Factory plus joints | Per-module records |
| Replacement | Destructive | Whole pod | One module |
| Tolerance | Cut and fit | Large, crane-set | 2 mm target |
| Failure scope | Distributed | Shared pod | Per-module |
| Cost driver | Trade hours | Factory volume, crane | Module count, rig |
| Code path | Familiar | Emerging | Unproven |

### 4.8 Human remainder

Utility service and meter, AHJ permits and fire final, agent weighing and certification, refrigerant charging where splits are used, gas piping, bacteriological sampling, logic changes, load-calculation sign-off, and seismic bracing review stay human or laboratory work. Reasons: signature authority, judgment, wet-lab analysis, tooling.

## 5. Candidate design or process

The candidate is a plenum-and-cartridge system with a fixed commissioning sequence. It replaces cut-and-fit rough-in and the prefab pod's all-or-nothing crane set.

1. Cast the plenum, receivers, and riser with the structure; record datums.
2. FAT every module: pressure, insulation, function, hash, cap, seal, record.
3. Robot uncaps, inspects the receiver, confirms keying, lifts.
4. Insert to the witness line under the force limit; abort on overload.
5. Latch and torque every captive fastener; record the trace.
6. Bond and prove continuity at the test port (OCE `IF-SRV-001` pattern).
7. Dead tests: continuity, 500 V insulation at 1 Mohm target, phase sequence.
8. Water pressure test at 1.5x working pressure, 60 min target, recorded.
9. Disinfect, flush, sample.
10. Energize in tiers; verify GFCI trip, AFCI test, SPD status.
11. Balance to +/-10% and cycle every damper with feedback.
12. Discover and bind from the address map; point-test every input.
13. Run the safety matrix: leak shutoff, freeze stat, smoke shutdown, transfer, shed.
14. Seal the package; a human reviews and signs the energization permit.

The commissioning rig (`DD05-RIG-001`) is a cart with insulation tester, low-resistance ohmmeter, programmable GFCI load, loop tester, pressure-decay rig, flow meter, balometer, thermal camera, leak detector, printer, camera, and terminal. It calibrates and records; it is not a safety device.

The acceptance data package (`DD05-ADP-001`) is JSON plus a human summary: serials, dock IDs, torque curves, values with units, instrument calibration IDs, photos, binding map, firmware hashes, deviations, NCRs, and empty reviewer fields. No raw traces, no acceptance.

Replacement policy: `DD05-SWP-001` LV nodes hot-swap. `DD05-SWP-002` busway tap-offs hot-swap only if load-break rated with arc-rated protection; otherwise dead. `DD05-SWP-003` water cartridges are isolated, depressurized, drained. `DD05-SWP-004` batteries are dead-swapped under lockout/tagout (LOTO). `DD05-SWP-005` suppression work is done in bypass with notification.

Robot LOTO uses a padlockable isolator with a robot shackle (`DD05-LOT-001`); the robot carries the key sealed, proves dead with its own meter, and writes a hashed tag (`DD05-LOT-002`). A second robot or human cross-checks (`DD05-LOT-003`). Unlocking needs key and tag, so a lost robot cannot leave a live ambiguity.

## 6. Interfaces and dependencies

| ID | Interface | Counterpart | Status |
|---|---|---|---|
| `DD05-IF-001` | Plenum recess and dock embeds | Structure deep dive | TBD |
| `DD05-IF-002` | Firestopping at rated boundaries | Envelope/fire deep dive | TBD |
| `DD05-IF-003` | Service entrance, meter, utility connection | Utility/AHJ | TBD |
| `DD05-IF-004` | Generator dock and transfer switch | Energy deep dive | TBD |
| `DD05-IF-005` | PV and battery inverter coupling | Energy deep dive | TBD |
| `DD05-IF-006` | Water main, meter, backflow assembly | Civil/utility | TBD |
| `DD05-IF-007` | Sump discharge and outfall | Civil/drainage | TBD |
| `DD05-IF-008` | Outdoor monobloc and hydronic loop | HVAC deep dive | TBD |
| `DD05-IF-009` | Controls network and supervisor | Controls deep dive | TBD |
| `DD05-IF-010` | Fire panel and responder interface | Fire deep dive | TBD |
| `DD05-IF-011` | Tool changer and reach envelope | OCE-CTL-01 / fleet | TBD |
| `DD05-IF-012` | Apartment riser and unit skid | Layout deep dive | TBD |

The CTL-01 quick attach could carry a probe head, but its ROC is unvalidated.

## 7. Failure modes and mitigations

| ID | Failure | Detection | Mitigation | Residual |
|---|---|---|---|---|
| `DD05-FM-001` | Wrong dock | Key will not seat | Keying, force abort | Key wear |
| `DD05-FM-002` | Partial latch | Switch, witness gap | Retry, quarantine | Switch fault |
| `DD05-FM-003` | Coupler leak | Tray sensor, decay | Dry-break, shutoff | Seep behind tray |
| `DD05-FM-004` | Condensate overflow | Overflow switch | Lift pump, secondary pan | Pump power loss |
| `DD05-FM-005` | Freeze burst | Thermistor | Heat trace, drain-down | Deep cold, no power |
| `DD05-FM-006` | Lost ground | Bond test | First-make pin, separate bus | Corrosion |
| `DD05-FM-007` | Arc at hot tap-off | Rig check | Load-break rating, dead default | Rating error |
| `DD05-FM-008` | Wrong binding | Address mismatch | Printed map, point test | Map drift |
| `DD05-FM-009` | Dropped module | Force and vision | Grip groove, hoist | Gripper wear |
| `DD05-FM-010` | LOTO error | Cross-check, meter | Key carrier, hashed tag | Override misuse |
| `DD05-FM-011` | Suppression discharge | Pressure switch | Bypass, safety pin | Human error |
| `DD05-FM-012` | Damper stuck | Feedback, cycle | Motorized test, access face | Linkage seizure |
| `DD05-FM-013` | Plenum fire spread | Detector, thermal camera | Plenum-rated parts, firestop | Fuel load |
| `DD05-FM-014` | Diversity trip | Meter data | Load calc, shed, unit limit | Calc error |

A failed rig blocks energization until a calibrated rig or human signs.

## 8. Open questions and TBDs

- `OQ-01`: What plenum section and bay pitch fit a real manipulator without wasting volume? Evidence: reach and volume study.
- `OQ-02`: Which couplers achieve dry-break, potable approval, and 120 N insertion together? Evidence: bench test.
- `OQ-03`: Will AHJs accept robot inspection of concealed work? Evidence: pre-submittal.
- `OQ-04`: What fault and temperature duty does a plug-in panel carry? Evidence: type test.
- `OQ-05`: Can AFCI/GFCI be tested with a recorded trace? Evidence: listed method or correlation.
- `OQ-06`: What stagnation and flush target suits seasonal mansion rooms? Evidence: water-quality study.
- `OQ-07`: Does a heat-pump water heater fit 40 kg and 500 mm? Evidence: mass survey.
- `OQ-08`: Which agent suits a battery room without harming electronics? Evidence: fire engineering.
- `OQ-09`: How does a robot bypass a suppression zone safely? Evidence: procedure trial.
- `OQ-10`: What premium do modules cost against trade hours? Evidence: takeoff with synthetic rates.

## 9. Goal check

The full five-question record, evidence and drift findings live in the paired [goal check](../goal-checks/DD05.md). Verdict: `INTEGRATED WITH UNRESOLVED DRIFT`. This section is a pointer only; the goal check is the single maintained five-question record.

## 10. Sources

All accessed 2026-12-10 as starting points, not compliance claims.

- NFPA 70 (Articles 210, 220, 230, 242, 250, 702), https://www.nfpa.org/codes-and-standards/nfpa-70-standard-development/70
- NFPA 72, https://www.nfpa.org/codes-and-standards/nfpa-72-standard-development/72
- NFPA 13 and 13R, https://www.nfpa.org/codes-and-standards/nfpa-13-standard-development/13
- NFPA 90A, https://www.nfpa.org/codes-and-standards/nfpa-90a-standard-development/90a
- IEC 61439-1, https://webstore.iec.ch
- UL 67, UL 857, UL 891, https://www.ul.com
- ASHRAE 62.2 and 90.2, https://www.ashrae.org/technical-resources/bookstore
- ACCA Manual J and D, https://www.acca.org/standards
- NSF/ANSI 61 and 372, https://www.nsf.org
- International Plumbing Code, https://codes.iccsafe.org
- US EPA building water quality and Legionella guidance, https://www.epa.gov/ground-water-and-drinking-water
- ISO 9409-1, ISO 10218-1, ISO 13849-1, https://www.iso.org
- Vendor analogues only: Starline https://www.starlinepower.com, Rittal https://www.rittal.com, Schneider https://www.se.com, ABB https://new.abb.com, CPC https://www.cpcworldwide.com, Staubli https://www.staubli.com, Uponor https://www.uponor.com, Viega https://www.viega.us, Zehnder https://www.zehnderamerica.com, Belimo https://www.belimo.com, Victaulic https://www.victaulic.com, Wago https://www.wago.com.

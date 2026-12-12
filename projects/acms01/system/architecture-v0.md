<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 integrated reference architecture v0

> **SUPERSEDED - historical original; see [architecture-v1.md](architecture-v1.md).** This file is kept as written for provenance. Do not treat its IDs, gates, 20-row register, or cost values as current.

## 1. Status and evidence

**Status:** AI-authored integration, concept-only, unreleased, unvalidated. One agent wrote this on 2026-12-10 from nine inputs, without building or testing anything. Source intent: [BRIEF.md](../BRIEF.md), transcribed verbatim and not edited to fit conclusions.

**Independence:** DD01-DD09 were each written by one independent agent that did not see the other dives. Their conflicts are real and are resolved here with reasons, not averaged. DD01 is survey evidence, not a design; DD02-DD09 supply the architecture. Every number is `target`, `assumption`, or `TBD`; none is `measured`, `reviewed`, or `released`. A citation in an input dive is a starting point, not a compliance claim. BUNKER-01 remains non-habitable and every `BG-*` gate stays open.

This document proves no buildability, cost, code acceptance, or autonomy; it names evidence each claim needs.

**Errata 2026-12-11:** the current register is 61 rows and 13 fields, not the v0 seven-field/20-row header below; v0 gate names are historical and current gates are `ACMS-G0`/`ACMS-G0F`-`ACMS-G7`, all unsigned; the current geometry is V0 107 m2 net / 125 m2 gross and V1 132 m2 net / 150 m2 gross, 1.35 m pinch and 100-125 A per apartment unit, superseding v0 120 m2, 1.20 m pinch and the 60 A compromise. Current values live in architecture-v1.md; v0 content below is not silently updated.

## 2. Purpose and system boundary

ACMS-01 is the closed loop of five stages: **ACMS-S1** material production, **ACMS-S2** bulk storage, **ACMS-S3** transport, **ACMS-S4** site or near-site build, **ACMS-S5** lifecycle maintenance. The product is complete buildings with services installed during the build and machine-reachable for life. The success condition is mansion-like space, systems, and durability at a price set by automation, not labor.

Variants: **V0** demo house (120 m2), **V1** repeat house (150-240 m2), **V2** mansion (600 m2), **V3** buried non-habitable bunker (600 m2), **V4** apartments (1,200-4,000 m2), **V5** larger structures (5,000 m2+). V0-V2 are `target`; V3-V5 are `TBD`.

Inside: the five stages, platform, fleet, digital thread, and evidence chain. Outside: land and entitlement, utility source capacity, mortgages, appliances, and municipal roads. Those are dependencies, not deliverables.

**living-settlement-sim boundary:** settlement scope, simulation assumptions, and repository structure are not imported. Ideas may be exchanged at integration pulses, but no settlement module, world model, or economy is a constraint. A future joint artifact needs an explicit import decision.

## 3. Design doctrine

Seven rules govern design.

1. **Access-first.** The machine service layer (MSL) is planned before rooms. If an asset cannot be reached from the MSL within a SAC class, it cannot be specified (DD02 reachability rule).
2. **Two-layer building.** A near-service-free human layer and a drainable, washable, separately conditioned machine layer meet only at coded penetration cells and coupler plates.
3. **Dry interfaces.** Gaskets, cam latches, captive fasteners, and dry-break couplers replace adhesive, mortar bed, wet screed, sealant, and site brazing.
4. **Machine metrology.** A monumented control network, laser tracker, lidar, and contact closing define truth; eye and tape are fallbacks.
5. **Evidence-first acceptance.** Every task emits a hash-chained record with pose, tool, lot, and result. A robot record is evidence, never a release.
6. **Stage gates.** No stage inherits the credibility of the previous one. Each gate has exit evidence and a named signer.
7. **No human-shoe retrofit.** A human may use a machine route more slowly; the route is not sized to a human and then declared machine-capable.

Quality attributes, all `target`:

| ID | Attribute | Measure |
|---|---|---|
| ACMS-Q1 | Reachability | 100% of serviceable assets SAC-0 or SAC-1 |
| ACMS-Q2 | Tolerance closure | interface stack RSS <= 12 mm before seal |
| ACMS-Q3 | Serviceability | swap p95 <= 15 min indoor |
| ACMS-Q4 | Containment | <= 20 mL per fluid break; dust captured at source |
| ACMS-Q5 | Evidence integrity | 100% of tasks hash-chained and time-synced |
| ACMS-Q6 | Recoverability | fault to safe state <= 10 min |
| ACMS-Q7 | Scalability | detail multiplier < 1.6 from 120 m2 to 1,000 m2 |
| ACMS-Q8 | Cost | 30-year all-in <= 50% of conventional same class |
| ACMS-Q9 | Spatial | 2.70 m ceiling, 3.60 m reception, 4.5-6.5 m room depth |
| ACMS-Q10 | Acoustic | 32 dB Rw between dwellings |
| ACMS-Q11 | Daylight | 25-40% glazing with external shading |

## 4. End-to-end architecture by stage

**ACMS-S1 Material production.** Actors: quarry, crushing, kiln, EAF, polymer plant. Machines: mapping, drills, haulers, crushers, XRF/XRD, packers. Inputs: ore, clay, scrap, energy, water. Outputs: aggregate, blended binder, rebar, sections, pipe, with a lot passport. Invariants: clinker factor <= 50% `target`, lot identity, ASR-tested sand. Gate G1. Human residual: kiln refractory, potline chemistry, weld qualification, mix design. Containment: three-day cement and five-day aggregate stock, second kiln line. DD03 steps 01-03, FM-01..06.

**ACMS-S2 Bulk storage.** Actors: hub operator, automated storage, dust and humidity control. Machines: reclaimers, spreaders, AS/RS, barn. Inputs: S1 output and returns. Outputs: released kits and bulk to S3. Invariants: 35-45% barn RH, FIFO, 1,200 t silo and 10,000 t barn limits, lot-to-kit trace. Gate: G1. Human residual: reclaim recovery, dust-collector service, inventory reconciliation. Containment: dehumidified aeration, level and torque probes. DD03-STEP-04, DD03-IF-03.

**ACMS-S3 Transport.** Actors: rail operator, last-mile tractor, site receiver. Machines: trains, tractors, spreaders, interlock. Inputs: sealed containers and bulk. Outputs: site or yard buffer. Invariants: booked slot, sealed manifest, 20 t site limit `assumption`, custody at named points. Gate G1. Human residual: path control, oversize permits, recovery. Containment: surge plan, five-day stock, return leg. DD03-STEP-05, DD04-IF-08.

**ACMS-S4 Site and near-site build.** Actors: site authority, surveyor of record, fleet controller, lift director, prefab hall, AHJ. Machines: DD04-MC-01..10 plus M2 and M3. Inputs: kits, cassettes, cartridges, datum. Outputs: shell, envelope, systems, as-built and acceptance package. Invariants: zone release before motion, datum re-observation each shift, 70% strength before next lift `target`, 3 m exclusion, no unprotected person in a released zone. Gates G2-G4. Human residual: competent excavation person, lift director, energization permit, AHJ. Containment: fenced cell, zone interlock, NCR quarantine, weather holds DD04-WX-01..06.

**ACMS-S5 Lifecycle maintenance.** Actors: resident fleet, orchestrator, depot, specialist pool, insurer. Machines: DD06-FLT-001..007. Inputs: work orders, condition data, spares, isolation. Outputs: restored function, E1/E2 record, waste cartridge. Invariants: prove dead before break, two modalities for safety-adjacent faults, N+1 per class, 24 h/4 h response `target`. Gate G7. Human residual: refrigerant, gas, major electrical, structural repair. Containment: fire-separated dock, extraction, sealed waste cartridge, cached queue. DD06-TSK-001..016, FM-001..008.

## 5. Building platform

Platform: DD02 two layers, reachability, SAC 0-3, 300 mm cartridges, coded couplers, dry joints, surveyed slab. The machine layer takes at most 12% of gross floor area `target`, is a 60-minute compartment, and every habitable penetration sits in a pre-formed frame with a reusable block. No SAC class means incomplete.

**Variant matrix, reconciled.** DD02's matrix is adopted with corrections noted.

| Variant | GFA | Storeys | Grid | Service layer | Class |
|---|---|---|---|---|---|
| V0 demo | 120 m2 | 1 | 7.2 m | spine + roof loft | M2, MC-05 |
| V1 repeat | 150-240 m2 | 1, 2 after G2 | 7.2 m | spine both floors | M2, M3 |
| V2 mansion | 600 m2 | 2 | 8.4 m | ring + cross + basement | M2, M3, M5 |
| V3 bunker | 600 m2 | 1 buried + outer ring | 9.0 m | 2.0 m outer gallery | M2, M3, FLT-002 |
| V4 apartments | 1,200-4,000 m2 | 4-8 | 7.2 m + core | shared core | M2, M4 |
| V5 larger | 5,000 m2+ | 1-3 | 12 m `TBD` | street galleries | M2, M3 |

**Conflict resolutions.** Each names the competing values, the reason, the adopted value, and the gate.

- **Gallery width.** DD02 sets 1.80 m design and 1.20 m pinch; DD06 requires 900 x 2,100 mm (DD06-ACC-001). Adopt **1.80 m primary, 1.20 m pinch, 900 mm terminal only** `target`. A 700 mm M2 plus 900 mm clear walking fits only at 1.80 m; 900 mm fails robot-plus-human. DD06-FLT-002 width is unstated; the crawler must fit 600 mm body and 1.20 m turn. Gate G4, measured envelope, 100 passages.
- **Module mass.** DD05 caps 20 kg one-arm and 40 kg two-arm/hoist; DD02 caps cartridges at 250 kg. Different limits. Adopt **40 kg insertion and 250 kg cell caps** `target`; above 40 kg uses a gantry or two-robot lift; nothing above 250 kg above 2.10 m without a hoist. The 220 kg battery is four 55 kg modules. Gate G3, payload and force test.
- **Design life.** DD03 assumes 100-150 years; DD06 assumes 30 years with a 12-15 year refit. Adopt **100-year fabric, 30-year plant horizon, refit at 12-15 years** `target`. DD08's 30 years is a slice, not a whole-life claim. Gate G2 on DD03-OQ-01 and DD06-OQ-01; cost beyond 30 years `TBD`.
- **House storeys and area.** DD02 V0 is 120 m2 single storey and V1 two storeys; DD03 and DD08 use 150 m2, DD03 over two storeys, DD04 and DD08 single storey. Adopt **V0 120 m2 single storey for P0, 150 m2 single storey as R1 cost case, V1 two storeys only after G2** `target`. DD03's two-storey 150 m2 is re-labelled.
- **Maintenance cost.** DD06 targets 8-15 USD/m2-year; DD08 models about 37 USD/m2-year. They measure different things. Adopt **37 USD/m2-year routine provision**: 8-15 autonomous service, 13.5 residual specialist at 85% autonomy, balance spares `target`. Major repairs add about 13. Gate G7 audit.

Further corrections: floor cassettes are DD02's **1.2 x 7.2 m** panels, not DD04's 3.0 x 4.5 m; the 5.2 t crane limit stays as a check. Walls are **300 mm nominal printed cavity**, 260 mm shell with robot cage and pumped infill. Mansion storeys are **two**, not three; the bunker is **600 m2**.

## 6. Systems architecture

The utility spine is the primary gallery: power and water in separate lanes 200 mm apart with water below power, drainage in a 2% floor trench, supply, power, and air overhead, and no module behind another. In-room branches use the DD05 350 x 600 mm plenum at 1,200 mm bays, fed from the gallery; it is a branch route, not a second spine. DD04's 6 t utility pod is a set-once room shell; its plant stays DD05 cartridge-scale, so a pod never returns whole.

Cartridge classes DD02-CT-01..07: panel 35 kg, AHU/ERV 180 kg (22 kg core), water 40 kg, filter 5 kg, pump 45 kg, battery 220 kg in four 55 kg modules, dehumidifier 70 kg. Each bay has isolation, test port, drip cup, and a 300 x 400 mm plate with four keyed ports plus condensate. Coupler families are **F-PWR** (first-make ground), **F-DATA** (keyed LV bus), **F-SUP**, **F-RET**, **F-CON**, **F-AIR**, **F-REF**; keying is geometric and colour only confirms it (DD05-KEY-001, -002).

Rig DD05-RIG-001 with DD05-ADP-001 JSON; no raw trace, no acceptance; a failed rig blocks energization. Isolation tiers: **T0 dead** (panel, battery, DD05-SWP-004), **T1 isolated and depressurized** (water, DD05-SWP-003), **T2 wet-live drains**, **T3 air**, **T4 hot-swap LV** (DD05-SWP-001), **T5 armed suppression** (DD05-SWP-005). LOTO uses DD05-LOT-001..003: robot-held key, own meter proof, hashed tag, second cross-check.

Containment: every wet joint over a drained tray with a leak sensor and automatic shutoff; refrigerant stays in factory-sealed outdoor monoblocs; condensate uses pan, lift pump, freeze stat, secondary pan, overflow switch; the MSL is 60-minute and battery cells 90-minute with outward vent. DD05-FM-001..014, DD02-FM-01, -05, -06, -10.

## 7. Maintenance architecture

The resident fleet is sized per 5,000 m2: two crawlers, one climber, one pipe crawler, two rail arms, and one drone per 10,000 m2 `target` (DD06-AS-09), with N+1 per class. Sensors screen; robots act; neither is a safety function. A 20 m2 depot per 5,000 m2 holds bins, RFID, kitting, a fire-separated battery bay, and a 48 V dock per zone.

Condition tiers: **C0** monitor (sensors, trend); **C1** minor service (filter, seal, clean, DD06-TSK-001, -003, -005); **C2** component swap (pump, valve, fan, battery, damper, DD06-TSK-004, -016); **C3** structural or refit (crack injection, spall patch, facade cassette, plant refit, DD06-TSK-008, -012, -013). Task families map one-to-one to DD06-TSK-001..016; no family may need wall opening.

Verification ends on delta-P, flow within 10%, five-minute leak hold, torque within +-10%, thermal delta, or image match. E1 is robot-verified; E2 adds human review for safety-adjacent and first-of-kind work. The orchestrator plans and records but does not certify. Human residual, named as gates: refrigerant charging and brazing, gas and combustion, major electrical upgrade, structural repair after settlement or impact. These isolate, photograph, and prepare, then a qualified person signs. Degraded modes follow DD06-IF-004 and DD06-FM-001..008; manual valves and schematics stay at every dock.

## 8. Autonomy and digital thread

Truth is hierarchical. **EP0** is the site-local metric frame tied to UTM by a recorded similarity transform; **EP1** is the shift epoch; **EP2** is the task epoch. A command carries its epoch; a mismatch holds the machine and never navigates a stale map (DD09-TRUTH-007). Re-observation against three control points precedes each shift and follows any impact. Drift budget is 10 mm and 0.05 deg per task with an independent check every 30 minutes or 50 m (DD09-TRUTH-006).

The task graph is typed AND/OR (DD09-PLAN-001): verb, object, tolerance class, resource, prerequisites, holds, evidence. Released nodes are immutable; re-planning versions the graph and freezes at most two tasks (DD09-PLAN-002). Custody transfers only at named points with position, load identity, and acknowledgement (DD09-COORD-002). Lanes are reserved as time windows, not claimed on arrival (DD09-COORD-001). Zones are CLOSED, RELEASED, OCCUPIED, or DEGRADED, and only the site authority releases one with epoch and exclusion status (DD09-COORD-004).

Safety tiers: **SF0** safety-rated e-stop, zone limit, overspeed inhibit; **SF1** ordinary command supervision and freshness; **SF2** reservation and lease; **SF3** planning. Motion needs healthy SF0, an unexpired lease, and local permissives; the lease expires into a controlled stop in 2 s `target` (DD09-SAFE-001). Speed and zone limits are enforced twice and disagreement stops the machine. Degraded modes are localized stop, limp to a safe bay at 0.3 m/s, reduced-limit remote manual, and tow with the arm secured. Cybersecurity uses IEC 62443 zones, per-device identity, time-limited vendor access, signed A/B images, and canary rollback (DD09-CYBER-001). Commissioning is simulation-first: nominal, degraded, and fault-injected runs on the twin, then survey verification, empty crawl, geofence shrink, and shadow mode (DD09-PHASE-001..004).

## 9. Supply and industrial model

The chain runs mine to processing, hub, staging, prefab hall, buffer, build, and a return leg for rejects. The hub carries six 1,200 t silos, a 10,000 t barn, 2,000 kit positions, and a 1,500 m siding (DD03-STEP-04). The unit is a container with corner castings, one spreader at every node. The site buffer is two days, about 420 t and 40 container moves per house.

Build is hybrid: print walls on site because they are bulkiest and geometry-bound; factory-build cassettes, pods, and cages within 45 minutes because repetition and tolerance live there (DD04-AS-09). Throughput cases are 1,000 homes/year `assumption`, 10,000/year per district, and 100,000/year industrial. At 10,000/year the chain needs about 8,400 t concrete and 6,300 t aggregate per day, 5-7 MW average, and 1,000 m3 water per day; at 100,000/year it uses about 2% of US clinker capacity and needs one or two new kiln lines. Binding constraints are kilns, specification sand, copper refining, rail paths, and technicians.

Recycling mirrors the build: element passports, bolted joints, single-material layers, reverse stripping. Steel, aluminum, and copper return to melt; concrete becomes graded fill; mineral wool re-melts; foam goes to energy recovery. Composite sandwich stays out of primary structure.

## 10. Economics

DD08 is the only cost model, integrated unchanged. The 1,000 homes/year automated house reaches **USD 702,776 30-year all-in, 54% of the USD 1,307,708 conventional mid**, and **USD 209,471 construction phase, 59% of conventional hard** excluding land and overhead. The bunker reaches 40% and the 600 m2 mansion 25%; the 150 m2 quality variant, not a mansion, 41%. The commodity house misses the dive's own 50% all-in and 55% hard target, and the miss is recorded.

The theoretical floor is USD 87,810, USD 585/m2, 32% of conventional hard: 61% material, 24% land, 7% energy, 8% capital. The brief says "bulk materials plus energy". Material plus process energy alone is USD 59,905, about 22% of conventional hard and 8.5% of the automated 30-year all-in. Construction is 3.5 times that floor and the 30-year total 11.7 times it; against the fuller floor, 2.4x and 8.0x. **The brief's phrase is not met.** What is met is a 1.7-to-four-fold cut in construction-phase price at scale, before land capture.

The case depends on three assumptions and their tests: **DD08-CA-01** materials hold near USD 143,000/house at 1.3x commodity prices (pilot BOM, three supply scenarios); **DD08-CA-02** a USD 1.5M set delivers 100 machine-hours/house at 70% utilization for 7 years (12-month line trial); **DD08-CA-03** maintenance stays 85% autonomous at USD 90/m2-year residual (instrumented house audit). Material price is the strongest sensitivity, then interest and autonomy. The reference commercial model is a utility-owned regional fabricator selling a 30-year service per m2-month; owner purchase is the variant. Values are 2025-2026 nominal USD `assumption`, not quotes.

## 11. Regulatory and evidence architecture

Acceptance is a four-stage ladder, each a fresh permit posture: **DD07-STG-01** supervised automation under conventional permits with human signatures; **STG-02** hybrid third-party verification with a controlled process specification; **STG-03** performance-based autonomous path under IBC 104.11 with a safety case, ODD, independent protection, and a pre-approved coverage plan; **STG-04** maintenance-fleet acceptance under a registered quality manual and ACI 562-25 for structural repair.

The evidence chain is DD07-EV-001..013: control survey, as-built model, lot trace, hashed machine log, metrology with calibration IDs, pose-stamped photo and sensor series, NCR and rework record, digital signature, safety case and ODD, commissioning results, post-repair verification, coverage plan, and audit. Retention exceeds the seven-year bar. Signers stay human: surveyor, civil engineer, EOR, special inspector, module inspector, electrician and utility witness, fire marshal, building official, LDP, and underwriter. The permit holder is a licensed contractor; a fleet is not a legal person.

DD07-LIA-01..06 allocates liability across owner, builder, vendor, software, professionals, insurer. Three gaps stay open: no autonomous-plant endorsement (DD07-BLOCK-010), chattel-versus-improvement classification, and the economic-loss rule pushing defects into warranty. No long-tail defect product exists; the UK BOPAS model is the nearest analogue.

Bunker occupancy boundary: the enclosure is Group U or S-2, non-habitable, and entry to maintain is not occupancy. DD07's analysis uses a 12 m2 enclosure; V3 at 600 m2 needs a rerun before that path transfers. Escalation is cumulative through DD07-OCC-01 routine entry, OCC-02 shift work with confined-space program, OCC-03 a bed, OCC-04 cooking or sanitation, OCC-05 change of use and a new certificate of occupancy. The trap is calling storage a space people sleep in. V3 carries no habitability claim.

## 12. Interface and ID register

System IDs: **ACMS-S1..S5** are the five stages; **ACMS-G0..G7** are the gates; **ACMS-I001..I020** are interfaces and match the CSV row for row; **ACMS-Q1..Q11** are quality attributes; **ACMS-K01..K10** are KPIs. Deep-dive IDs keep their names.

Groups: ACMS-I001-ACMS-I006 material chain, ACMS-I007 zone release, ACMS-I008-ACMS-I010 metrology, ACMS-I011-ACMS-I012 cartridge, ACMS-I013 test, ACMS-I014 utility, ACMS-I015 access, ACMS-I016 task state, ACMS-I017 evidence, ACMS-I018 covenant, ACMS-I019 bunker water, ACMS-I020 energy. [interface-register.csv](interface-register.csv) holds 20 rows with the fixed header `interface_id,from_actor,to_actor,medium,direction,key_parameter,status`. Status values are `target`, `assumption`, `TBD`, or `gate`. Every row is seven fields.

## 13. Stage gates

| Gate | Name | Exit evidence | Blocked human decision |
|---|---|---|---|
| ACMS-G0 | Intent | Signed brief acceptance and variant scope | Owner accepts V0-V5 and the cost definition |
| ACMS-G1 | Material chain | Lot passport, 10,000 t trial, ASR and freeze-thaw data, 5-day buffer | Owner accepts clinker factor and carbon |
| ACMS-G2 | Platform | Bay mock-up, 1,000 coupler cycles, 100-joint seal survey, cassette test | Owner accepts 12% MSL premium; engineer signs structure |
| ACMS-G3 | Machine suite | 30-day tracker campaign, pile load test, M2 payload and force test, 100-passage gallery trial | Competent person accepts soil envelope; lift director signs |
| ACMS-G4 | Systems | Rig calibration, 1.5x pressure test, 500 V insulation, GFCI/AFCI trace, damper cycle | AHJ accepts robot inspection of concealed work; electrician signs energization |
| ACMS-G5 | Autonomy | Two-machine closed-zone trial, zero unprotected human entries, lease expiry test, canary rollback | Site authority accepts ODD and exclusion rules |
| ACMS-G6 | Regulatory evidence | Written 104.11 determination or ICC/MBI 1205 amendment, insurer endorsement, coverage plan | AHJ and underwriter sign; owner accepts liability terms |
| ACMS-G7 | Maintenance release | 12-month work-order audit, 0.9 recall on seeded faults, E1/E2 sample audit, spares fill 99% | Insurer and LDP accept records; owner accepts residual trades |

No gate is passed; G0 needs the owner before any physical work.

## 14. Deployment path

**P0 demonstration house.** 120 m2 V0, one cell, supervised, conventional permit, human hookup allowed. Must prove shell, cassettes, modules, and commissioning as a sequence; tolerance stack closes; twin matches as-built. Stop if joint RSS exceeds 12 mm twice, or any module needs a new penetration.
**P1 street.** Five V1 houses, one crew, shared staging. Must prove repeatability, 1.20 m gallery passage, and autonomous share >= 50% of machine-hours. Stop if cost exceeds 70% of conventional or rework exceeds 8%.
**P2 district plant.** 1,000 houses/year, G1 chain live, 70% utilization. Must prove kiln and rail throughput and a two-day buffer. Stop if buffer starvation exceeds 5% of shifts or capital service exceeds 8% of construction cost.
**P3 apartments.** Four to eight storeys, shared core, paired lifts. Must prove egress, pressurization, and unit isolation. Stop if the core needs a detail multiplier above 1.6.
**P4 bunker.** 600 m2 V3, outer gallery, sump, dehumidification, 0.8 m cover. Must prove drainage, waterproofing, and non-entry inspection before concealment. Stop if any `BG-*` gate is unresolved at backfill.

Phases are sequential, may repeat but not skip; each needs its own safety case.

## 15. KPI set

All `target`; none measured.

| ID | KPI | Target |
|---|---|---|
| ACMS-K01 | 30-year all-in cost vs conventional | <= 50% (model 54%) |
| ACMS-K02 | Autonomous share of machine-hours | >= 85% |
| ACMS-K03 | Maintenance closed within 24 h | >= 95% |
| ACMS-K04 | Structure / MEP placement error | <= 10 / 5 mm |
| ACMS-K05 | Rework hours | < 2% |
| ACMS-K06 | Utilization | >= 65% build, 70% plant |
| ACMS-K07 | Build energy per house | <= 6.2 MWh |
| ACMS-K08 | Embodied carbon per house | <= 115 t CO2e |
| ACMS-K09 | Unplanned downtime | <= 8 h/asset-year |
| ACMS-K10 | Human interventions | < 50/1,000 tasks |

## 16. Brief compliance snapshot

| Brief requirement | Status | Evidence or gap |
|---|---|---|
| Complete buildings, not subsystems | Not met | Concept integrates all stages; nothing built |
| Systems integrated during build | Partly | DD05 modules and bays; mock-up absent |
| Hands-on installation minimized | Partly | 40 kg robot cap; energization still human |
| Non-destructive machine maintenance | Partly | SAC classes and cassettes; no fleet |
| Maintenance autonomous | Not met | Four trades stay human; no trial |
| Whole pipeline automated | Not met | S1-S3 concept chain; last-mile recovery manual |
| Quality not traded for cost | Partly | Mansion targets and 60-min compartment; unmeasured |
| Scale house to bunker/apartments | Partly | V0-V2 target; V3-V5 TBD |
| Real-world variability | Not met | Benign soil, greenfield, one AHJ assumed |
| Cost is a success metric | Partly | Model exists; house misses 50% |
| Cheap at bulk materials plus energy | Not met | 54% all-in; floor 32% of hard |
| Full autonomy target | Not met | Supervised at every gate |
| Machine-accessible future service | Partly | Designed in; unproven |
| Maintenance designed with the build | Met at architecture level | MSL and gates precede rooms |
| Separate from living-settlement-sim | Met | Boundary stated in section 2 |

## 17. Open decisions

| ID | Decision | Responsible |
|---|---|---|
| OD-01 | Accept 1.80 m gallery and area premium | Owner, on advice |
| OD-02 | Accept 40 kg / 250 kg mass caps | Engineering |
| OD-03 | Accept 100-year / 30-year life split | Owner and engineer |
| OD-04 | Set P0 at 120 m2 and R1 cost case at 150 m2 | Owner |
| OD-05 | Accept 37 USD/m2-year provision | Owner |
| OD-06 | Gas in or out of baseline scope | Owner |
| OD-07 | Apartment egress and pressurization route | AHJ and fire engineer |
| OD-08 | Bunker classification and any future habitability | Owner and AHJ |
| OD-09 | Insurer endorsement for autonomous plant | Insurer |
| OD-10 | Written 104.11 or 1205 determination | AHJ |
| OD-11 | Coupler approval route (ICC-ES or EAD) | Engineering and AHJ |
| OD-12 | 12% MSL premium | Owner |
| OD-13 | Screw-pile soil envelope | Geotechnical engineer |
| OD-14 | DD06 crawler width and turn radius | Engineering |
| OD-15 | 100-year durability test program | Owner and laboratory |

## 18. Traceability

| Dive | Families used | Sections | Goal-check disposition |
|---|---|---|---|
| DD01 | IC, AS, ITEM, FP, GAP, CAND, IF, FM, OQ | 1, 3, 9, 10, 16 | PC-1 as sequencing finding only |
| DD02 | IC, AS, ITEM, CT, IF, FM, OQ | 3, 5, 6, 7 | Coupler and fire-stop downgraded to TBD |
| DD03 | IC, AS, ST, EN, UT, IN, SE, STEP, IF, DEP, FM, OQ | 4, 9, 10, 15 | Life and carbon reconciled in 5 and 10 |
| DD04 | AS, S, MC, MET, WX, IF, FM, OQ | 4, 5, 13, 14 | Hybrid delivery and soil envelope named |
| DD05 | AS, MOD, HND, ALN, KEY, CAP, FRC, WIT, GRD, DRN, SWP, LOT, RIG, ADP, IF, FM, OQ | 6, 8, 13 | Gas as OD-06; AHJ to DD07 |
| DD06 | AS, FLT, TSK, ACC, SEN, MET, IF, FM, OQ | 4, 5, 7, 15 | Width and cost conflicts resolved |
| DD07 | GATE, LIA, BLOCK, EV, STG, OCC, IF, FM, OQ | 11, 13, 17 | Apartment and insurer gaps carried |
| DD08 | AS, ITEM, CA, IF, FM, OQ | 5, 10, 15, 16 | House miss stated; floor and geometry aligned |
| DD09 | TRUTH, TWIN, PLAN, COORD, MANIP, ERR, HUM, SAFE, HEALTH, DATA, CYBER, HAND, SCS, PHASE, IF, FM, OQ | 8, 13, 14 | S0 and third-party admission open |

Resolved: C-01 gallery, C-02 mass, C-03 life, C-04 storeys, C-05 cost, C-06 cassette, C-07 wall, C-08 autonomy share (85% cost / 95% target), C-09 mansion storeys, C-10 bunker area, C-11 hookup (robotic target, manual P0 fallback), C-12 pose versus seal (local metrology, not additive), C-13 gas (OD-06), C-14 piles (screw V0-V2, raft V3 and bad soils), C-15 pod scale.

Unresolved: apartment egress and pressurization; bunker classification (DD07 used 12 m2); coupler approval; insurer product; 100-year durability; crawler envelope; 12% premium; third-party machine admission; whole-life cost beyond 30 years.

## 19. Limitations

This architecture proves no physical capability: no test data, site, supplier, quote, or determination. Economics is one point estimate, not a bid. The fleet, couplers, printed wall, and 100-year life are unproven. V3-V5 are sketches; BUNKER-01 remains non-habitable. Next evidence must come from mock-ups and a supervised P0 house, not more prose.

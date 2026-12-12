<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 integrated reference architecture v1

## 1. Status and evidence

**Status:** AI-authored revision, concept-only, unreleased, unvalidated. Written 2026-12-10 on branch `agy/acms01-wave1` from the deep dives, v0, the gap audit, and R1-R3. R4 read-only AI review 2026-12-11; critical/high findings fixed; the R5 follow-up is also AI self-assessed; no human has reviewed current v1. R4 reviewed the pre-fix snapshot; pre-fix snapshot hash: TBD - not archived. **All ACMS gates are unsigned.** Nothing is physically built, measured, human-reviewed or released; only automated document tests exist.

**Supersession:** v1 supersedes [architecture-v0.md](architecture-v0.md) as the working integrated reference. v0 and its [synthesis log](synthesis-log.md) stay intact as history. Every BLOCKER and MAJOR finding in R1, R2, R3, R4 and every S1/S2 gap in [gap-audit-v0.md](gap-audit-v0.md) is dispositioned in [review-resolution.md](review-resolution.md); none is dropped. A finding marked `FIXED` has a matching change in this file, cited by section. A finding marked `ACCEPTED WITH GATE` has a named signer, gate, and missing evidence here and in the resolution.

**Evidence labels:** the corpus uses `target`, `assumption`, `TBD`, `arithmetic pin`, `simulated`, `measured`, `reviewed` and `released`; every number here is `target`, `assumption`, `TBD`, or an `arithmetic pin`, none is `measured`. A cited standard is a starting point, never compliance. Evidence grade per claim: A measured, B tested, C cited, D asserted. BUNKER-01 stays non-habitable; every `BG-*` gate stays open.

**What changed:** a fit-out stage; a residual-human bound; human-hour and intervention accounting; the floor multiple restored as the cost KPI with a printed whole-life ledger and corrected arithmetic; a 60-year case; one geometry authority at 132/150 m2; a 312 mm wall; a closed fire compartment; a combined load schedule; a V3 legal rerun; P-1 expanded to ten lines; ACMS gate namespacing; a KPI protocol; cyber, privacy, and telemetry; depot and outage tables; 55 register rows; evidence, data, incident and cyber acceptance documents; a safety-case v0; a gate decision register; and P-1 T10 two-machine coordination and recovery.

## 2. Purpose and system boundary

ACMS-01 is the closed loop of six stages: **S1** material production, **S2** bulk storage, **S3** transport, **S4A** structure and envelope, **S4B** fit-out, commissioning, and handover, **S5** lifecycle maintenance. The product is a complete building with services installed during build, finished to a declared class, commissioned, and machine-reachable for life. Success is mansion-like space, systems, and durability at a price set by automation, and that price must fall toward bulk materials plus energy over the whole life.

Variants: **V0** demo house, 107 m2 net / 125 m2 gross; **V1** repeat house, 132 m2 net / 150 m2 gross; **V2** mansion, 536 m2 net above grade plus 200 net basement, 600 gross excluding basement, total 736 net; **V3** buried non-habitable bunker, 536 m2 net / 600 m2 gross; **V4** apartments, 1,200-4,000 m2 gross; **V5** larger structures, excluded until a later gate. V0-V2 are `target`; V3-V4 are `TBD` research scope, not released scope; V5 is out of scope for v1.

Inside: the six stages, platform, fleet, digital thread, and evidence chain. Outside: land and entitlement, source utility capacity, mortgages, appliances, and municipal roads. Those are dependencies, not deliverables.

**Settlement boundary:** `living-settlement-sim` remains separate. DD07's "rural Florida, settlement-003" setting is an explicit import of fiction, marked `assumption`, used only to exercise Florida code clauses; it is not a site, a parcel, or a climate design. The legal import stays inside DD07; no settlement module, world model, or economy is adopted.

## 3. Design doctrine

Seven rules carry forward unchanged.

1. **Access-first.** The machine service layer (MSL) is planned before rooms. An asset without a SAC class cannot be specified.
2. **Two-layer building.** A near-service-free human layer and a drainable, washable, separately conditioned machine layer meet only at coded penetration cells and coupler plates.
3. **Dry interfaces.** Gaskets, cam latches, captive fasteners, and dry-break couplers replace adhesive, mortar bed, wet screed, and site brazing. Sealed and gasketed joints are named in section 6.
4. **Machine metrology.** A monumented control network, laser tracker, lidar, and contact closing define truth; eye and tape are fallbacks.
5. **Evidence-first acceptance.** Every task emits a hash-chained record. A robot record is evidence, never a release.
6. **Stage gates.** No stage inherits credibility. Each gate has exit evidence and a named human signer.
7. **No human-shoe retrofit.** A human may use a machine route more slowly; the route is not sized to a human and then called machine-capable.

Two rules are added. **8. Floor-first cost:** every phase reports its multiple over the materials-plus-energy floor; 50% of conventional is milestone M1, not the goal. **9. Finish is part of the building:** a stage is not complete while finish, clean, commissioning, certificate of occupancy, or handover is missing.

## 4. Lifecycle stages

**S1 Material production.** Quarry, crushing, kiln, EAF and polymer plant, with mapping, drills, haulers, crushers, XRF/XRD, packers, aggregate, blended binder, rebar, sections and pipe released under a lot passport [ACMS-IF-001/002]. Clinker factor is at or below 50% `target`; lot identity and ASR-tested sand are invariants. Cement holds a three-day and aggregate a five-day buffer, with a second kiln line as containment. Gate ACMS-G1. Human residual: kiln refractory, potline chemistry, weld qualification, mix design.

**S2 Bulk storage.** Hub barn and six 1,200 t silos, reclaimers, spreaders and AS/RS, with 35-45% barn RH, FIFO and lot-to-kit trace [ACMS-IF-003..006]. Inputs are S1 output and returns; output is released kit and bulk to S3. Gate ACMS-G1. Human residual: reclaim recovery, dust-collector service, inventory reconciliation. Containment: dehumidified aeration, level and torque probes.

**S3 Transport.** Booked slot, sealed manifest, 20 t site limit (`assumption`), custody at named points and a return leg [ACMS-IF-003/004/029]. Rail and last-mile tractors, spreaders and interlock move sealed containers to a site or yard buffer. Gate ACMS-G1. Human residual: path control, oversize permits, recovery. Containment: surge plan, two-day buffer and container corner castings.

**S4A Structure and envelope.** Site authority, surveyor of record, fleet controller, lift director, prefab hall, AHJ. Machines MC-01..MC-10 plus MC-11 batching. Outputs: foundations, walls, cassettes, envelope, roof, weather-tight shell. Gates ACMS-G2 to ACMS-G4A. The stage output is explicitly a served shell, not a finished building.

**S4B Fit-out, commissioning, and handover.** This is a distinct stage with its own machine content and exit. Actors: fit-out controller, independent commissioning agent (CAX), building official, fire marshal, owner. Machines: MC-08 finishing, MC-12 fit-out cart, MC-13 cleaning robot, MC-09 commissioning cart, MC-14 snag imaging. Content by variant: kitchen and sanitary pods set and coupled (SAC-2), joinery and door cassettes (SAC-1), floor and wall finish cassettes to class, decoration, builder clean, final clean to standard CLEAN-1/CLEAN-2, systems flush and balance, damper cycle, panel and rig tests, commissioning record, punch closure, certificate of occupancy, handover pack.

Finish class per variant: V0 F2, V1 F1 or F2, V2 F1, V3 F3, V4 F2. Classes: **F1** stone or engineered timber wear surfaces, flush shadow-gap junctions, class-1 decoration; **F2** porcelain, engineered board, class-2 decoration; **F3** sealed utility finish, exposed service faces acceptable. Cartridge fronts may be visible only in the MSL and F3 rooms; F1/F2 habitable rooms get flush doors.

Completion definition: a variant is complete only when (a) every room meets its finish class, (b) cleaning standard CLEAN-1 passed, (c) the DD05 acceptance data package is signed by the CAX, (d) the fire final is signed, (e) the certificate of occupancy is issued by the building official, and (f) the handover pack is accepted by the owner. Shell or systems alone never satisfy completion. Gate ACMS-G4C; the certificate-of-occupancy signer is the building official.

**S5 Lifecycle maintenance.** Resident fleet at N+1 per class, condition tiers C0-C3, task families, E1 robot-verified and E2 human-reviewed records, waste cartridges, spares and refurbishment. Sensors screen, robots act, and neither is a safety function. Prove dead before break; response targets are 24 h routine and 4 h safety-adjacent. Gate ACMS-G7. The bounded human residual and its exclusions are section 5. Containment: fire-separated dock, extraction, sealed waste cartridge and a cached queue. Access is section 9.

**Review response:** R1-01 (S4B and completion definition), R3-03 (MC-11 batching), R2-10 (206 hours plus pump), R3-11 (P-1 precedes P0).

## 5. Residual human work

The brief says a building maintainable only by human trades has missed the goal. v1 scopes every residual trade and bounds it. **Gas is out of the baseline**; a gas variant is `TBD` after ACMS-G7. Refrigerant is swap-plus-signature, not craft: sealed monobloc outdoor units, a cartridge swap, dry quick-connects indoors, no site brazing, no routine charging. Only structural repair is irreducible.

| Trade | Scope | Frequency | Robot prep h | Specialist h | Response | Closure | Signer |
|---|---|---|---|---|---|---|---|
| Refrigerant | Swap sealed monobloc or quick-connect pair; leak test; sign | 1 per 10 y | 2 | 2 | 72 h | 10 min pressure decay, 1% | EPA 608 technician |
| Gas (out) | If enabled: connect, purge, combustion analysis | 1 per 2 y | 1 | 1.5 | 48 h | analyser print | Licensed gas fitter |
| Major electrical | Service upgrade, panel or riser replacement; robot isolates and proves dead | 1 per 15 y | 3 | 3 | 72 h | insulation and trip test | Master electrician |
| Structural repair | Settlement or impact repair; robot maps, props, prepares | 1 per 25 y | 8 | 8 | 7 d | NDT and LDP letter | Licensed design professional |

Bound: at most one non-structural visit per 5 years and at most 8 specialist hours per visit, excluding structural repair. Target residual: 5 non-structural visits and 12 specialist hours per 30 years, plus about one structural event. The 8-hour bound is `target`; the exclusion is `assumption` until ACMS-G7.

**Review response:** R1-02 (table and bound), R1-09 (refrigerant scoped, gas removed, only structure irreducible), R1-12 (30-year residual supports the 60-year case).

## 6. Building platform and geometry

**Single geometry source.** This section owns variant geometry. No dive may set another area, storey count, grid, or wall section. V1 is **132 m2 net / 150 m2 gross**, with 18 m2 MSL; the cost ledger is per 132 m2 net and Q17 is the gross 150 m2 room schedule, 132 m2 habitable plus 18 m2 MSL. V0 is 107 m2 net / 125 m2 gross, V2 is 536 net above grade plus 200 net basement with 600 gross excluding basement and 736 net total, V3 536/600, V4 1,200-4,000 gross. V2's basement is 200 m2 net, modelled in P2M. V4 gets a two-stair pressurized core in P3.

**Wall section, one mass.** The wall is 312 mm total: a 250 mm printed shell including 25 mm cover each face and stainless ties, a 50 mm cavity, and a 12 mm fibre-cement skin. Shell mass is 0.58 t/m2. No second mass exists. Infill is pumped in 600 mm lifts at 0.35 MPa pump pressure. A 600 mm cartridge cell recesses 250 mm into the wall and projects 350 mm into the gallery; the projection is counted in MSL area. Cell projections are one-sided at pinch nodes; a two-sided cell bay locally widens clear width to 2.15 m.

**Ground and structure interface.** Every variant foundation follows an ACMS-G3 geotechnical report covering bearing, settlement, and water table. V0-V2 use screw piles, V3 a raft, V4 TBD. Gantry rails bear on 3 m screw piles. Hold-down anchors sit at 1.2 m centres and roof uplift anchors at 1.2 m. Pile load and pull tests and a survey of record close ACMS-G3. Settlement is limited to 2 mm over 30 m and 5 mm total.

**Floor and roof cassettes.** Structural floors and roofs split into 1.2 x 2.4 m planks at or below 0.85 t including an 8% rigging allowance, SAC-1 through a 1.3 x 2.5 m hatch and the 1,250 kg hoist; the gross lift is 68% of the rating, under 70%. A 5.2 t set-once pod is SAC-2 through an exterior bay with a spreader and the 6.5 t crane. A 250 kg plant cell is SAC-1 with a bay gantry. The battery is eleven 20 kg modules. Every object carries a SAC-0/1/2/3 class; SAC-3 is crane or human-supervised and anchors above 2.10 m are designed. A 24 kg/m2 floor allowance covers cassettes; galleries take 250 kg point loads at 1.2 m.

**Gallery.** Primary clear width is 1.80 m, pinch is 1.35 m, and a robot-only terminal is 900 mm. The pinch is the 1.30 m M2 diagonal plus a 50 mm margin. M2 turns only at 1.80 m nodes and travels straight through a 1.35 m pinch. A parked M2 is 0.70 m wide, so clear width beside it at 1.80 m is 1.10 m.

**Cure and loading.** Concrete holds 24 h between 600 mm lifts, monitored by maturity sensors. Floor cassettes land only after 70% design strength. S2 to S3 holds a minimum 72 h, with coupon cure records.

**MSL proportion.** The MSL cap is 15% of gross at V0 and 12% at V1 and above, with the counted projection. Shared depot area is excluded from the unit ratio. Fleet floor: depot at 0.6 m2 per 100 m2 gross, minimum 20 m2 per 5,000 m2 cluster, and the depot is a separate lease line, never inside the 12%.

**V3 structure and gantry.** Roof is a 400 mm slab with 700 x 400 mm beams at 4.5 m centres, designed for 0.8 m cover (14.4 kPa) plus 2.4 kPa live and 1.5 kPa services. Base slab is 500 mm. At a 2 m water table, buoyancy is 20 kPa. Cover 0.8 m at 20 kN/m3 gives 9,600 kN, separate from the 12,000 kN uplift. 120 anchors at 2.2 m centres, each 150 kN design, give 18,000 kN, 1.5x the uplift; plus a construction dewatering system of duty and standby 2.5 kW pumps held until backfill. Anchors, waterproofing, and dewatering are in the ACMS-G3/ACMS-G6 evidence set. Roof depth is checked at ACMS-G2 and by one bay at P4. Gantry rails are 300 x 300 mm RC beams on 3 m screw piles, 1.5 m deep minimum, surveyed daily; settlement is limited to 2 mm over 30 m and 5 mm total. Wind limit is 10 m/s at 10 m hook height, 8 at 14 m, 6 at 20 m, measured at the jib anemometer. Rail and pile evidence is in ACMS-G3.

**Joint schedule and tolerance.** One schedule governs. Navigation holds 20 mm (1 sigma) and is closed at the joint by local metrology: a laser tracker and operator for 3 hours per house (USD 540, costed). Setting rails take 15 mm. The gasketed cassette joint is 6 mm nominal, accepts 4-9 mm gasket compression after closure, and closes by contact to 5 mm. Q2 is restated as **at or below 12 mm RSS after gasket closure, not before**. P0 stops above 12 mm twice at the joint, matching Q2. Q4's 20 mL limit covers couplers only; cassette and pipe joints use a 1% pressure-decay test over 10 minutes, and a five-minute hold is a pass gate, not the sensitivity limit.

**V0 room programme.** `target`, m2 net: 3 bed 12/10/10, bath 6, kitchen-dining 18, living 20, study 8, utility 5, store 2, circulation 10, entry 6; total 107 net plus 18 m2 MSL.

**V2 room programme.** `target`, m2 net. The dining zone sits inside the kitchen-dining room and is not counted twice.

| Room | m2 | Room | m2 |
|---|---:|---|---:|
| Sleeping | 110 | Bathing | 30 |
| Kitchen-dining (dining 24) | 30 | Living | 40 |
| Family | 30 | Study | 18 |
| Library | 16 | Guest | 16 |
| Gym | 20 | Utility | 12 |
| Store | 10 | Circulation | 50 |
| Plant | 10 | Primary sitting | 20 |
| Walk-in | 12 | Pantry | 10 |
| Mudroom | 10 | Laundry | 10 |
| Office | 16 | Media | 24 |
| Play | 20 | Basement stair | 12 |
| Storage | 10 | | |
| **Net total** | **536** | **MSL** | **64** |

Sleeping is 22/20/18/16/14/10/10; bathing is 8/7/6/5/4. Net plus 64 m2 MSL is 600 m2 gross.

**Review response:** R1-06 (single geometry, net/gross), R2-01 (split cassettes, SAC classes), R2-07 (MSL cap, projection, fleet floor), R2-09 (312 mm section, ties, cover, one mass), R2-02 (roof depth, buoyancy, anchors, dewatering), R2-08 (rail and wind), R2-14 (V4 core), R2-03 and R3-04 (joint schedule and threshold), R4 (V0/V1 areas, hoist, gallery, ground and cure).

## 7. Quality benchmark

Quality is performance, not height alone. The benchmark applies to V1-V4; V0 uses F2 reduced rows, V3 F3.

| ID | Attribute | Target | Instrument |
|---|---|---|---|
| Q12 | Party-wall fire | 60 min each side, tested assembly | Furnace report, one bay |
| Q13 | Party-wall airborne | DnT,w+Ctr 45-50 dB, target 48 | ISO 16283-1 field test |
| Q14 | Party-wall impact | Ln,w 55 dB or lower | ISO 16283-2 field test |
| Q15 | Internal wall | Rw 40 dB | Laboratory report |
| Q16 | Finish | F1/F2/F3 per variant, 3 sample rooms | Signed sample card |
| Q17 | Room schedule | V1 gross 150: 132 m2 habitable (3 bed 14/12/11 m2, 2 bath 6/5, kitchen-dining 24, living 28, study 10, utility 6, store 2, circulation 14) plus 18 m2 MSL | Measured plan |
| Q18 | Daylight | 25-40% glazing, external shading, 2% daylight factor living and kitchen | Radiance model plus meter |
| Q19 | Ceiling | 2.70 m, 3.60 m reception | Laser measure |
| Q20 | Durability | 1 m2 sample per exposure class: 100 freeze-thaw, 25 wet-dry, 28 d chloride ponding | Laboratory report |
| Q21 | Visible cartridge | Flush F1/F2 doors, 2 mm joint | 10-door sample |

The 32 dB Rw line is withdrawn. The party wall is a double cassette with a 50 mm cavity, 2 x 25 kg/m2 lining, resilient clips, and decoupled sleeves.

**Review response:** R1-08 (benchmark, fire, impact, finish, durability), R2-13 (DnT,w+Ctr, 20 kg battery modules), R2-17 (sealed versus gasketed joints, access, decay method).

## 8. Systems architecture

The utility spine is the primary gallery: power and potable/process water in separate lanes 200 mm apart with water below power, drainage in a 2% floor trench, and supply, power and air overhead with no module behind another. In-room branches use the 350 x 600 mm plenum at 1,200 mm bays, fed from the gallery and never a second spine. Cartridge classes are panel 35 kg, AHU/ERV 180 kg (22 kg core), water 40 kg, filter 5 kg, pump 45 kg, battery 220 kg in eleven 20 kg modules, and dehumidifier 70 kg; each bay has isolation, a test port, a drip cup and a 300 x 400 mm plate with four keyed ports plus condensate (ACMS-IF-011/012). Coupler families are F-PWR first-make ground, F-DATA keyed LV bus, F-SUP, F-RET, F-CON, F-AIR and F-REF; keying is geometric and colour only confirms it. Isolation tiers T0 dead, T1 isolated and depressurized, T2 wet-live drains, T3 air, T4 hot-swap LV and T5 armed suppression apply, with LOTO DD05-LOT-001..003: robot-held key, own meter proof, hashed tag and a second cross-check. Every wet joint sits over a drained tray with a leak sensor and automatic shutoff; condensate uses pan, lift pump, freeze stat, secondary pan and overflow switch. Four changes follow.

**Fire compartment.** The 60-minute MSL claim is kept only with a rated closure on every cartridge bay: a 60-minute shutter and latch, tested for 20,000 cycles, with a smoke seal and a fire/smoke damper interface at each duct crossing (DD05-MOD-017, NFPA 90A/72 starting point). Battery cells sit in a 90-minute enclosure that vents outward and holds an A2L-rated detector. A bay without a shutter is not a compartment. Failure of a shutter to latch is an ACMS-G4A fail.

**Panel cartridge verification.** The rear-stab panel cartridge is a tested assembly, not a listed panel plus hope. ACMS-G4B requires IEC 61439-2 design verification or UL 67 temperature-rise, short-circuit withstand at the declared AIC, and a coordination study proving the series rating across the service, panel, and branch devices. The AIC target is 10 kA V0-V3 and 25 kA V4; an untested assembly stays dead.

**Water, waste, sanitary, stormwater.** Potable and process water separate; backflow assembly at the service; sanitary and grey drainage in separate lanes with 2% fall and rodding eyes; stormwater to a sediment basin and oil-grit separator; print washout to a 2 m3 settling tank with pH check; dust suppression from a non-potable tank. Discharge needs a utility or AHJ permit row (ACMS-IF-019b). Wet bays keep a leak sensor, tray, and shutout.

**Batching between bulk and print.** Class **DD04-MC-11** batcher/mixer/pump sits between the S2/S3 bulk delivery and MC-03. It has a 30 t silo, 3 m3 water tank, 2 m3 washout, 45 kW connected load, 20 m3/h output, and SAC-2. Print mix is batched at the cell edge, not hauled wet.

**Review response:** R2-04 (rated shutter, latch, battery enclosure, damper), R2-12 (IEC 61439/UL 67/AIC), R3-03 (batcher class and silo, water, washout, power).

## 9. Maintenance architecture

The resident fleet is sized per 5,000 m2: two crawlers, one climber, one pipe crawler, two rail arms and one drone per 10,000 m2 `target` (DD06-AS-09), with N+1 per class. Sensors screen; robots act; neither is a safety function. Condition tiers are C0 monitor, C1 minor service, C2 component swap and C3 structural or refit. Task families map one-to-one to DD06-TSK-001..016 and no family may need a wall opened. Verification ends on delta-P, flow within 10%, a five-minute leak hold, torque within +/-10%, thermal delta or image match. E1 is robot-verified; E2 adds human review for safety-adjacent and first-of-kind work. The orchestrator plans and records but does not certify. Degraded modes follow DD06-IF-004 and DD06-FM-001..008; manual valves and schematics stay at every dock. Additions:

**Access.** ACMS-IF-015 maps ACC-001..015. DD06-ACC-001..010 stay historical; ACC-011..015 are added here because v0 integration named them without definitions. A missing ACC drops the family.

| ID | Access | Machine-access purpose | Verification and gate |
|---|---|---|---|
| ACC-001 | 900 mm robot-only terminal | Single-machine terminal passage | T2 100-passage trial; ACMS-G2 |
| ACC-002 | 600 x 600 mm front cartridge, blind-mate | Swap without opening the wall | T2 40 kg/250 kg swaps; ACMS-G2 |
| ACC-003 | 500 x 500 mm captive hatch, 15 kg | Plenum and sump access | T2 hatch cycle; ACMS-G2 |
| ACC-004 | 48 V 10 A, data, DN 15 supply, DN 20 drain port | Tool power, water, extraction | ACMS-G2 bench continuity |
| ACC-005 | Air DN 8, water DN 10, 25 mm test port | Test without disassembly | ACMS-G2 bench pressure test |
| ACC-006 | Marked route 900 mm, 1.2 m turn, 20 mm joints | Localization and repetition | T3 tracker run; ACMS-G2 |
| ACC-007 | M8 rails and anchors at 1.0 m, 150 kg | Climber and rail support | Pull test; ACMS-G3 |
| ACC-008 | Facade anchor 200 kg, 6 m grid, latchable cassette | External work and tether | Pull test; ACMS-G3 |
| ACC-009 | Extraction collar DN 50 at wet or dusty tasks | Contaminant capture | T2 dust run; ACMS-G2 |
| ACC-010 | Sealed dockable 20 L waste cartridge | Spill-free removal | Dock scan; ACMS-G7 |
| ACC-011 | Cluster store, 120 m2 per 5,000 m2, 1.35 m approach, 250 kg racking | Spares and one spare per robot class reachable by the fleet | Layout audit; ACMS-G3, spares audit ACMS-G7 |
| ACC-012 | Waste dock at depot and cluster, 20 L cartridge seat, spill tray, RFID scan | Sealed waste handoff without a human carrying it out | Dock scan and return scan; ACMS-G7 |
| ACC-013 | Refurb dock at the 600 m2 per 50,000 m2 shop, returned cartridge and cassette pallet | Closed-shell return and refurbishment outside the building | Lot trace and intake audit; ACMS-G7 |
| ACC-014 | Rail anchors, 150 kg at 1.0 m, continuous rail datum | Climber and rail-arm reaction without a floor prop | Anchor pull test and rail survey; ACMS-G3 |
| ACC-015 | Facade anchors, 200 kg at 6 m grid, latchable cassette | External facade work and tether point | Anchor pull test; ACMS-G3 |

DD06 errata: DD06-ACC-001 900 mm is the robot-only terminal; primary is 1.80 m and pinch 1.35 m. ACC-011..015 exist only in this v1 table until a later dive replaces them.

**Waste.** Every wet or dusty task terminates in a sealed, dockable 20 L waste cartridge (DD06-ACC-010, register ACMS-IF-027) with a RFID lot and a return scan. Discharge without a cartridge is a task fail.

**Spares and refurbishment.** A cluster store of 120 m2 per 5,000 m2 holds 10% cassette spares, 12 months of wear parts, and one spare per robot class. A central refurb shop of 600 m2 per 50,000 m2 takes returned cartridges, cassettes, and tools; the closed shell is opened there, not in the building (register ACMS-IF-028). Depot-only storage is superseded.

**Depot.** Each 5,000 m2 cluster carries a depot at 0.6 m2 per 100 m2 gross, minimum 20 m2, with two service bays, charging, spares, and diagnostics, and one spare per robot class. The depot is a separate lease line.

**Residual.** Section 5 governs. The fleet isolates, photographs, prepares, and closes non-structural work; only the listed trades sign outside it.

**Review response:** R3-08 (access, waste, spares, refurb rows to register), R3-14 (cluster store and refurb shop), R1-09 (residual scope).

## 10. Autonomy, human detection, and digital thread

**Accounting.** Autonomy is reported as **human-hours per net m2** and **interventions per 100 tasks per phase**, not machine-hour share. Caps apply.

| Phase | Human h/m2 cap | Interventions/100 tasks cap | Intervention budget per house |
|---|---:|---:|---:|
| P0 | 4.5 | 18 | 60 |
| P1 | 2.8 | 12 | 40 |
| P2 | 1.3 | 6 | 25 |
| P2M | 1.3 | 6 | 30 |
| P3 | 0.9 | 5 | 15 |
| P4 | 1.1 | 5 | 15 |

Targets sit below caps: P0 3.5, P1 2.0, P2 0.8, P3 0.5, P4 0.7 h/m2. Exceeding 80% of the intervention budget triggers a review; exceeding the cap holds the phase. **One fully unsupervised V0 house is required before P2**, with zero unprotected entries and a signed ODD. **ACMS-G5 attaches to the P2 exit**, not to a free-standing trial.

**Human detection.** Person-in-zone stop is a protective function, not ordinary sensing. In build zones, physical barriers are primary and the stop is PLr d (ISO 13849-1), unverified until the T4 matrix produces measured records. The matrix covers 0.3 and 0.6 m/s proxy, 0.83 m/s crane and 1.2 m/s printer at the worst ODD load and surface. Release rule: measured response at or below 100 ms **and** measured stop distance inside the 1.35 m detection zone with a named 0.15 m margin, leaving 1.20 m usable clearance; any failure caps the ODD speed below the tested point or blocks release. No achieved stopping distance is claimed. In occupied maintenance, the stop is PLr c / MPL c (ISO 19014-1) with local sensing and human-confirmed resume; where PLr c cannot be shown, a barrier is mandatory. UWB alone is not rated. A tag absence is never proof. The [safety case v0](safety-case-v0.md) carries the hazard and ODD record.

### Cybersecurity and privacy

**Digital thread.** Truth is hierarchical. EP0 is the site-local metric frame tied to UTM by a recorded similarity transform; EP1 is the shift epoch; EP2 is the task epoch. A command carries its epoch and a mismatch holds the machine rather than navigating a stale map (DD09-TRUTH-007). Re-observation against three control points precedes each shift and follows any impact; the drift budget is 10 mm and 0.05 deg per task with an independent check every 30 minutes or 50 m (DD09-TRUTH-006). The task graph is typed AND/OR (DD09-PLAN-001); released nodes are immutable and re-planning versions the graph. Custody transfers only at named points with position, load identity and acknowledgement. Lanes are reserved as time windows. Zones are CLOSED, RELEASED, OCCUPIED or DEGRADED. Safety tiers are SF0 rated e-stop, zone limit and overspeed inhibit; SF1 ordinary supervision and freshness; SF2 reservation and lease; SF3 planning. Motion needs healthy SF0, an unexpired lease and local permissives, and the lease expires into a controlled stop in 2 s `target`. Every motion command is a signed envelope bound to the controller device identity, lease ID and expiry, and a monotonic per-controller sequence and epoch; the controller rejects an unsigned, stale, replayed, wrong-device or out-of-lease envelope before motion, and local safety permissives stay independent of the planner. A fully compromised planner may issue plausible valid-format commands; it cannot suppress SF0, the lease deadline, local permissives or the local latch. Degraded modes are a localized stop, limp to a safe bay at 0.3 m/s, reduced-limit remote manual, and tow with the arm secured. SF0 expands to include the rated person stop. Cybersecurity extends to the dwelling: per-device identity, a per-dwelling resident VLAN and VRF, local-first control, no cloud in the motion path, signed and anti-downgrade updates, and presence by thermal and mmWave rather than cameras in habitable rooms.

The guest VLAN is separate and has no path to build OT, the update server or a neighbour dwelling except declared ports.

**Evidence, telemetry, privacy, cyber and incident.** Detail is normative in four files, not duplicated here: [evidence-schema.md](evidence-schema.md) for record fields, event classes, K12, trusted time and signed chains; [data-policy.md](data-policy.md) for classes, roles, retention, isolation, buffer, deletion and export; [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) for one gated test per threat, CRL and support; [incident-response-plan.md](incident-response-plan.md) for severity, preservation and notification. These rules bind here:

- Raw 1 Hz presence is hot for 30 days then rolled up; 1-minute energy is hot for 90 days then rolled up to 15 minutes; safety, security and incident windows stream continuously to off-host WORM and live for the structure or legal hold; K02 evidence is 60 years; build images are raw for 90 days after acceptance unless held. Per-class archive receipt is required before local eviction, and a wipe before archive receipt is a finding.
- K12 denominator is an independently frozen registry per released graph, derived from room, programme and BOM source documents, signed before execution by the owner or CAX authority and an independent reviewer, trusted-timestamped and receipted by HSM and WORM. 100 percent means every released task has a complete required chain, validated over the full set by a recorded validator identity, version and hash; not a hash count from the same planner. The 1 percent or 30-task human sample estimates validator error and never substitutes for the full set. A missing registry, freeze receipt or reconciliation is `insufficient data` and holds the gate.
- A producer signs the `payload_hash` over its explicit field set; the evidence service adds a separately signed ingest receipt (`ingest_sequence`, `chain_position`, measured uncertainty, ingest time) bound to the subject payload and producer hash and computes the record hash. A required witness is a separate later `witness_ack` record, committed by subsequent records and heads; a gate record stays pending until that ack is head-covered. Producer attestation is verifier-signed over firmware, configuration, boot counter and nonce and is checked before acceptance.
- One signed shift head and day head exist per active chain, with `head_scope`, prior-head hash, head hash, sequence and receipt binding; an unchanged or lower sequence is rejected. Archive receipts are separate records written after head signing. Orphans are defined against completed signed-head intervals. A shorter valid chain, fork, orphan or missing head or receipt is a finding; the phase head is in the handover.
- The full-set validator and the chain auditor are independent of the planner, controller and delivery team, are appointed before the phase, and sign full-set manifests with the schema floor. A missing appointment or manifest holds the gate.
- A named PTP grandmaster role is the time authority with a signed grandmaster attestation; holder TBD before ACMS-G3. The evidence service records a single combined skew uncertainty; the boundary is 50 ms or less everywhere. Ingest is monotonic. NTP is non-safety only, and local time is non-counting for safety or gate evidence. Jumps, steps and failovers are logged; out-of-bound and untrusted-time records are excluded from KPI use.
- V4 has a VLAN and VRF per dwelling, mTLS identity, a persistent per-dwelling infrastructure key for energy, maintenance, machine-health, physical access and KPI evidence, persistent class-evidence keys, a separate pseudonym-map key domain and a tenancy period and ID; only explicitly tenant-personal payloads use destroyable per-tenancy keys, plus a separate guest VLAN. Build OT and each dwelling are segmented in both directions. The P0 ACMS-G5A run tests the V0 resident/guest boundary and dwelling segmentation; the V4 apartment-pair revalidation runs in the ACMS-G5A re-run at P3 exit before V4 occupancy.
- The CRL is signed, versioned and monotonic. Thirty stale days block updates while local control continues. Anti-downgrade covers firmware, manifests and CRLs. An update begins only at a task terminal with the zone latched and brake or energy safe state proven, and an independent watchdog supervises the flash.

| Threat | Mitigation | Matrix row | First gate | Repeat gate |
|---|---|---|---|---|
| Spoofed sensor | Authenticated sensor identity, plausibility cross-check | CY-01 | ACMS-G3 | ACMS-G4B, ACMS-G5A |
| Replay | Nonce and monotonic counter | CY-02 | ACMS-G3 | ACMS-G4B, ACMS-G5A, ACMS-G5 |
| Malicious update | Signed image, staged rollout, rollback | CY-03 | ACMS-G3 | ACMS-G5A, ACMS-G5, ACMS-G7 |
| Cloud compromise | Local-first, no cloud in motion path | CY-04 | ACMS-G4B | ACMS-G5A, ACMS-G7 |
| Resident device | VLAN isolation, least privilege | CY-05 | ACMS-G5A | ACMS-G7 |
| Insider | Role separation, audit log | CY-06 | ACMS-G4B | ACMS-G7 |
| Physical port | Locked enclosure, port disable | CY-07 | ACMS-G3 | ACMS-G4B, ACMS-G5A |
| Firmware supply chain | SBOM, signed builds, two sources | CY-08 | ACMS-G3 | ACMS-G7 |
| DoS or jamming | Local control, bounded retry, degraded mode, wired safety fallback | CY-09 | ACMS-G4B | ACMS-G5A, ACMS-G5, ACMS-G7 |
| Sensor blinding | Two modalities, plausibility monitor, barrier fallback | CY-10 | ACMS-G4B | ACMS-G5A |
| Credential or device theft | Hardware identity, revocation, two-person ceremony | CY-11 | ACMS-G3 | ACMS-G5A, ACMS-G7 |
| Telemetry exfiltration | Class-scoped keys, minimal payload, encryption | CY-12 | ACMS-G4B | ACMS-G5A, ACMS-G7 |
| Backup compromise | Encrypted offline backup, restore test, hash check | CY-13 | ACMS-G4B | ACMS-G7 |
| Hardware supply chain | Approved integrator, incoming hash and identity check, SBOM | CY-14 | ACMS-G3 | ACMS-G4B, ACMS-G7 |
| Firmware downgrade | Monotonic counter, signed manifest, rollback block | CY-15 | ACMS-G3 | ACMS-G4B, ACMS-G5A |
| Vendor access | Hardware MFA jump host, one-time vault credential, read-only default, hard TTL independent of session close, independently verified post-session diff | CY-16 | ACMS-G3 | ACMS-G4B, ACMS-G5A |
| Compromised planner | Signed command envelope bound to device identity, lease ID and expiry, monotonic sequence and epoch; controller rejects before motion; local SF0 and permissives independent | CY-23 | ACMS-G3 | ACMS-G4B, ACMS-G5A, ACMS-G5 |
| Health and calibration | Expired calibration, dead health service, stale health | CY-17 | ACMS-G3 | ACMS-G5A, ACMS-G5 |
| Trusted-time spoof or step | Signed grandmaster attestation, measured skew and uncertainty, monotonic head, step and spoof test | CY-24 | ACMS-G3 | ACMS-G4B, ACMS-G5A |
| Evidence archive fork or wipe | Continuous stream to off-host WORM, object-lock attestation, per-class receipts, digest and head alarm, fork and wipe drill | CY-25 | ACMS-G3 | ACMS-G4B, ACMS-G5A, ACMS-G7 |
| Update during active task | Terminal, latched zone, brake and energy safe state, watchdog, deferred flash | CY-26 | ACMS-G4B | ACMS-G5, ACMS-G7 |

**Gate binding.** ACMS-G3, before first release-zone entry, needs initial identity provisioning, secure boot and attestation, firmware hash and SBOM, key ceremony, vendor-account expiry and revoke check, signed grandmaster and HSM head proof, and the first privacy notice, DPA, subprocessor list, contacts and archive availability. ACMS-G4B revalidates build-network cyber and privacy, the command-envelope rejection paths, update safe state, and per-class archive receipts. ACMS-G5A before occupancy runs the audits during P0-S8 against the frozen registry and the final occupied candidate configuration, completes them after shakedown, and signs at exit: scoped pen test of each dwelling boundary and guest VLAN to build OT, build OT to every dwelling, dwelling to dwelling, update server to fleet, and telemetry archive and export, with zero open critical or high findings; signed independent evidence-chain audit; V0 resident/guest isolation and dwelling segmentation; retention, export and deletion audit; signed safety-case revision and signed ODD. All ACMS-G5A repeat rows in [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) repeat at ACMS-G5A. The V4 apartment-pair tenant-isolation revalidation runs in the ACMS-G5A re-run at P3 exit before V4 occupancy. ACMS-G5 at P2 keeps the autonomy pen test, canary and PLr c, and retains the ACMS-G5A repeats. No certification is claimed.

**Post-occupancy failure response.** Any safety or security failure after occupancy suspends autonomy to supervised or safe mode, restricts the affected zone, and notifies residents through the notice route. Autonomy resumes only after a targeted retest and signed resume record; the incident, restriction and retest form one package.

**Incident response.** [incident-response-plan.md](incident-response-plan.md) defines S1-S3, the 60-minute safety/control and 24-hour event rolling buffer, containment before recovery, legal hold, immediate S1 resident safety instruction with written follow-up within 72 h, owner notice within 24 h, authority notification immediately for S1, and the annual tabletop. Continued access after a grant expiry without renewal is a security incident. ACMS-IF-044 carries the plan and the ACMS-G5A audit.

**Review response:** R1-03 (human hours, interventions, caps, unsupervised house, ACMS-G5), R2-11 (PLr/MPL and barriers), R3-13 (phase-scoped instruments), R4 (telemetry, cyber, privacy), R5-02/04/05/14/16/17/19/33-36/38-48 (evidence, KPI, register, cyber, incident).

## 11. Energy and site services

Build service is separate from house service. Every variant has a combined load schedule, a transformer, a buffer, a generator, and an outage plan. Values are `target` kW.

The generator nameplate must satisfy the essential-load rule after site derating: essential load stays at or below 80 percent of the site-derated continuous rating. A conservative 0.8 derating covers altitude, ambient, enclosure and fuel derate until a selected set and site survey replace it; essential load is therefore at or below 64 percent of nameplate. Standard nameplates are chosen on that rule, not on the old values.

| Variant | Print | Batch | Crane charge | Drying | House kVA | Build kVA | Site | Peak kW | Transformer | Buffer | Generator nameplate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| V0 | 30 | 45 | 22 | 12 | 48 | 130 | 8 | 165 | 200 kVA | 480 kWh | 150 kW |
| V1 | 30 | 45 | 22 | 18 | 48 | 130 | 8 | 171 | 200 kVA | 480 kWh | 150 kW |
| V2 | 60 | 60 | 44 | 30 | 96 | 220 | 12 | 302 | 400 kVA | 960 kWh | 300 kW |
| V3 | 30 | 45 | 22 | 12 | 48 | 130 | 10 | 167 | 200 kVA | 480 kWh | 150 kW |
| V4 | 90 | 60 | 66 | 40 | 480 | 300 | 20 | 756 | 1,600 kVA | 1,720 kWh | 500 kW |

**Outage and reserve arithmetic.** Essential load is `target` kW. The buffer has two physically separate banks: an essential reserve bank and a peak-shave bank. Reserve energy is **4 h of essential load** and is never spent on shaving; the shave bank is sized for 2 h at the shave power and is unavailable to the reserve floor. Usable tank capacity must provide **12 h at measured essential load on the selected vendor fuel curve**; capacity stays TBD until a set is selected. A low-fuel alarm sounds at 8 h remaining and the refuel deadline is under 8 h; transfer is 10 s. Reserve bank plus generator gives 16 h total ride-through; the shave bank is excluded from that claim.

| Variant | Essential kW | Nameplate kW | Derated at 0.8 kW | Essential / derated | Reserve 4 h kWh | Shave kW for 2 h | Shave kWh | Buffer total kWh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V0 | 90 | 150 | 120 | 75% | 360 | 60 | 120 | 480 |
| V1 | 90 | 150 | 120 | 75% | 360 | 60 | 120 | 480 |
| V2 | 180 | 300 | 240 | 75% | 720 | 120 | 240 | 960 |
| V3 | 90 | 150 | 120 | 75% | 360 | 60 | 120 | 480 |
| V4 | 280 | 500 | 400 | 70% | 1,120 | 300 | 600 | 1,720 |

Three shed tiers are explicit: tier 1 nonessential peak shave and drying; tier 2 batch and crane deferrable loads; tier 3 everything except essential controls, person detection, communications, dewatering, and minimum life safety, which are preserved last. A loaded auto-start, transfer, and shed test at ACMS-G4A proves the tiers, records measured site-derated continuous capacity, includes the dewatering pumps, and proves the reserve-floor transition before the buffer is allowed to serve peak shave. A set that cannot hold essential load at or below 80 percent of measured derated capacity is upsized; no real equipment is validated here. Generator and buffer are tested monthly. The ACMS-G4A witness signs the test.

Dewatering duty and standby pumps sit on the essential/generator circuit with automatic restart, a high-level alarm, and a short battery backup for alarm and control; the circuit is tested before backfill at ACMS-G6.

Peak shave is 60 kW at V0-V1, 60 kW at V3, 120 kW at V2, and 300 kW at V4 for 2 h; the separate shave bank starts only after the 4 h essential reserve is held and the reserve floor stays untouched. The 100 kVA feed is undersized. House service is 200 A single-phase for V0-V1, 400 A for V2, and 100-125 A per all-electric unit for V4; build service is 130-300 kVA, metered separately; no gas means no 60 A compromise. Utility transformer, meter, and interconnection are rows ACMS-IF-014a/ACMS-IF-014b; the utility witness signs at ACMS-G4B. AIC target 10 kA V0-V3, 25 kA V4; fixed per variant in T7 and recorded at ACMS-G4B before energization.

**Review response:** R2-06 (combined schedule, separate service, transformer, peak shave, generator, outage), R3-10 (variant loads), R1-07 (fleet and capital context).

## 12. Cost governance and corrected economics

**Governing KPI.** The KPI is the **multiple over the materials-plus-energy floor**, construction and whole-life. 50% of conventional is milestone **M1**, not the goal. Every phase must lower it; a rise holds the phase. The floor is USD 59,905 (USD 454 per net m2): materials 53,700 plus energy 6,205. With the 12% MSL material premium on materials only (6,444) the premium floor is USD 66,349 (USD 503 per net m2). A fuller floor adds land 21,105 and capital 6,800 to the premium floor, USD 94,254 (USD 714 per net m2). The recomputable inputs are [cost-ledger-inputs.csv](cost-ledger-inputs.csv); baseline versions and prior restated values are in [cost-baseline-register.csv](cost-baseline-register.csv).

**Amount ownership.** [cost-ledger-inputs.csv](cost-ledger-inputs.csv) owns every recomputable input, [cost-ledger.csv](cost-ledger.csv) owns the owner and utility line amounts, and [cost-baseline-register.csv](cost-baseline-register.csv) owns versions and restated values. This section keeps the formulas, links and the two concise headline tables already cross-checked against the ledger by tests; it owns no separate detailed ledger.

**Hard and phase derived once.** Hard is structure, envelope, MEP, finishes, site work, transport, construction carry, and the capital service of build machines and fleet. Hard excludes land, permits, soft costs, overhead, finance, tax, and insurance. The hard numerator is printed: materials 143,000 + MSL premium 17,160 + energy 527 + machine capital 14,131 + factory capital 4,836 + fleet capital service 4,322 + transport 3,003 + carry 2,038 + local metrology 540 = **USD 189,557**. Capital service means machine 14,131 plus fleet 4,322 = 18,453, 7.7% of phase 240,783; factory capital 4,836 is reported separately and is not in the 8% P2 stop.

**Specialist and overhead, exclusion and rounding.** Overhead is 8% of hard **excluding the separately priced local metrology operator**: 8% x (189,557 - 540) = 8% x 189,017 = **15,121.36, rounded down to 15,121**. Permits are 15,000 and land 21,105. Phase = 189,557 + 15,121 + 15,000 + 21,105 = **USD 240,783**. The exclusion prevents the metrology operator being charged twice, once inside hard and again inside an overhead that is defined as a percentage of the trade and process scope.

**Financing recomputed independently.** Principal is 90% of phase after 10% down: 240,783 x 0.90 = **216,704.70**. The nominal annual rates are compounded monthly: owner r = 0.0721/12 and utility r = 0.055/12, over 360 months. Payment = principal x r / (1 - (1 + r)^-360). Owner payment is 1,472.433230... (USD 1,472.43) and interest is 1,472.433230... x 360 - 216,704.70 = 313,371.262855..., rounded to **USD 313,371**. Utility payment is 1,230.425452... (USD 1,230.43) and interest is 226,248.462721..., rounded to **USD 226,248**. Interest nearest whole USD is the ledger value; unrounded values stay in the inputs file.

**Omissions corrected 2026-12-11.** The whole-life ledger omitted fleet replacement, refits and major repairs across the term, and the utility correction. The operating lines rise, so the floor gap grows from 831,272 to 1,091,015. The construction multiple stays at 4.02x because every omission was operating-side. The 60-year base stays.

**Owner operating base.** Annual owner operating is energy 1,206 + maintenance, reserve and residual 5,563 + insurance 1,920 + property tax 1,781 + software and monitoring 600 = **USD 11,070**; 30 years 332,100 and 60 years 664,200. Insurance 1,920 is an **AI-authored planning assumption** for the autonomy, evidence and cyber case, not a quote; it supersedes DD08's old 733 for v1 and explains the old annual 9,883 against the current 11,070.

The current baselines are `synthetic-unaudited`, not owner-approved; proposed decision IDs `OD-W2-01..04` in [cost-baseline-register.csv](cost-baseline-register.csv) remain pending owner sign-off and independent cost-auditor review.

**Owner-owned ledger, USD.** The fleet line rests on the 206-hour correction, 49 sets per 1,000 homes, USD 0.75M per 5,000 m2 cluster, 7-year life, and 8% recovery. Refits are years 15 and 30 (92,000), or five refits at 15/30/35/45/50 already in the 60-year base (230,000). Fleet capital service runs years 2-30 at 29 x 4,322 = 125,338 and years 2-60 at 59 x 4,322 = 255,000 (rounded). Major repairs are 80% of conventional 59,160 = 47,328, and two events at 60 years = 94,656.

| Owner line, USD | 30-year | 60-year |
|---|---:|---:|
| Phase | 240,783 | 240,783 |
| Interest | 313,371 | 313,371 |
| Operating base | 332,100 | 664,200 |
| Refits | 92,000 | 230,000 |
| Fleet capital service | 125,338 | 255,000 |
| Major repairs | 47,328 | 94,656 |
| **All-in** | **1,150,920** | **1,798,010** |

Owner 30-year total **1,150,920 = 88.01% of conventional 1,307,707 and 19.21x the floor**. Owner 60-year total **1,798,010 = 101.88% of conventional 1,764,847 and 30.01x**. The gap to the floor is **1,091,015** at 30 years and **1,738,105** at 60 years. Per net m2 the all-in is **8,719** and **13,621**; phase is **1,824** at 132 m2 net. No 150-net scaling is applied.

The 60-year conventional base is one mortgage plus doubled operating: 394,354 principal + 456,213 interest + 2 x 457,140 operating = **1,764,847**; the 30-year base is 394,354 + 456,213 + 457,140 = **1,307,707**.

**Utility-owned column.** Same hard and phase; 5.5% finance, 10% down, no property tax. Utility annual operating is energy 1,206 + maintenance, reserve and residual 5,563 + insurance 1,920 + software and monitoring 600 = **USD 9,289**; 30 years 278,670 and 60 years 557,340. The prior utility bases are 769,265 at 30 years and 1,271,515 at 60 years, with deltas 264,666 and 349,656; the corrected bases split phase 240,783, interest 226,248, operating base 278,670 and 557,340, refits 92,000 and 230,000, fleet capital service 125,338 and 255,000, major repairs 47,328 and 94,656. The 60-year base already includes 230,000 refits; the 30-year base adds 92,000. The conventional comparator retains property tax because the owner path pays it.

| Utility line, USD | 30-year | 60-year |
|---|---:|---:|
| Phase | 240,783 | 240,783 |
| Interest | 226,248 | 226,248 |
| Operating base | 278,670 | 557,340 |
| Refits | 92,000 | 230,000 |
| Fleet capital service | 125,338 | 255,000 |
| Major repairs | 47,328 | 94,656 |
| **All-in** | **1,010,367** | **1,604,027** |

The corrected utility totals are **1,010,367 = 77.26% at 30 years, 16.87x** and **1,604,027 = 90.89% at 60 years, 26.78x**; per net m2 7,654 and 12,152. The model is chosen at ACMS-G0F and fixed per project; no column mixes utility finance with owner tax and insurance.

**Hard and M1.** Hard stays **189,557, 70.2% of conventional hard**, which is **3.16x the floor and 2.86x the premium floor**; the phase is **4.02x the floor and 3.63x the premium floor**. **M1 is missed by 38.01 points, not 18.** The construction multiple stays at 4.02x while whole life worsens; the omissions were operating-side, not construction-side.

**Fleet and plant capex check.** The 206 hours at 4,200 productive hours per machine-year give 49.05 machine sets per 1,000 homes, 73.57M of machine capex at USD 1.5M per set. A 5,000 m2 cluster is 33.3 houses at 150 m2 gross, so 1,000 homes need 30 clusters at USD 0.75M = 22.5M of fleet capex. Factory is 40,000 m2 at 1,100 = 44.0M and fixed plant 15.0M. Total is **USD 155.1M**, consistent with 18,453/240,783 = 7.7% capital service at the stated 7-year, 8% recovery. The old bare "155M" is therefore derived here, not carried.

**60-year whole life.** Chosen because the fabric is 100-year and plant 30-year; 60 years is two plant lives, about half a fabric half-life, and matches the 60-year durability assessment used by BOPAS. DD08's 30-year figure understated the multiple.

**The worsened honest result.** The v0 claim of 54% all-in and 59% hard becomes **88.01% all-in and 70.2% hard** on the owner path, and construction stays at **4.02x** the floor. The house misses M1 by 38.01 points at 30 years and 51.88 at 60; the utility path misses by 27.26 and 40.89. The new gap to the floor is USD 1,091,015 over 30 years.

**Maintenance reconcile.** Conventional upkeep is USD 44.8/m2-year (177,450/30/132). DD08's 37 USD/m2-year is gross; at 132 net it is 42.1 at 85% autonomy (11.5 routine service + 13.5 residual + 12 spares), 93.9% of conventional, only 6.1% lower. At 60% autonomy it is 67.6 (1.51x conventional); at 97% it is 29.8 (0.67x).

**KPI.** K01 is 4.02 arithmetic, unmeasured, against target 4.0. K02 target is **19.21, falling**. Measurement, report identity, retention and the `insufficient data` rule are defined in [kpi-protocol.md](kpi-protocol.md).

**Review response:** R1-04 (floor KPI, M1), R1-05 (numerator, hard definition, corrected percentages), R1-06 and R3-05 (premium in BOM, ACMS-G2 number), R1-07 and R3-02 (fleet BOM), R1-12 (60-year), R3-01 and R2-10 (206 hours and the 155.1M capex derivation), R3-06 (split finance, no mixing), R3-07 (autonomy cost rows), R3-15 (multipliers and base), R4 (omissions, ledger, utility correction), R5-03/06/12/13/16/17/18/19/20/24/42/43/45/50 (P1 stop, interest, insurance, KPI definitions and sampling, ledger units, capex, retention).

## 13. Supply, industrial base, and machine production

The chain runs mine to processing, hub, staging, prefab hall, two-day site buffer, build, and a return leg for rejects. The hub carries six 1,200 t silos, a 10,000 t barn, 2,000 kit positions and a 1,500 m siding (DD03-STEP-04, ACMS-IF-003..006). The unit is a container with corner castings, handled by one spreader at every node. Recycling mirrors the build with element passports, bolted joints, single-material layers and reverse stripping; steel, aluminium and copper return to melt, concrete to graded fill, mineral wool re-melts and foam goes to energy recovery.

**Industrial base.** No supplier exists for the suite, cartridges, couplers, or fleet. Plan: two qualified integrators per class; rent the first two sets and buy at ten; two sources per item; 12-week lead; qualification at ACMS-G3/ACMS-G4B; second-source clauses. P0 single sources keep bench spares.

**Machine production.** Integrators build robots until 10,000 homes/year; one assembly cell per class follows, and machine production need not be automated before 100,000/year. `target` only.

Spares as section 9; fill 99% at ACMS-G7, 95% is a hold.

**End-of-life.** Handover carries a take-back covenant, element passports, and a year-60 decommission order; reverse strip returns metals to melt and concrete to fill. No recovery credit counted.

**Review response:** R3-09 (integrators, rent/buy, second source, qualification), R3-14 (store and shop).

## 14. Regulatory and evidence architecture

The DD07-STG-01..04 ladder is the legal basis: STG-01 supervised automation under conventional permits with human signatures; STG-02 hybrid third-party verification under a controlled process specification; STG-03 a performance-based autonomous path under IBC 104.11 with a safety case, ODD, independent protection and a pre-approved coverage plan; STG-04 maintenance-fleet acceptance under a registered quality manual and ACI 562-25 for structural repair. The evidence chain is DD07-EV-001..013: control survey, as-built model, lot trace, hashed machine log, calibrated metrology, pose-stamped records, NCR and rework, digital signature, safety case and ODD, commissioning results, post-repair verification, coverage plan and audit; retention exceeds seven years. Signers stay human, the permit holder is a licensed contractor, and a fleet is not a legal person. DD07-LIA-01..06 allocates liability; no autonomous-plant endorsement exists, and chattel-versus-improvement and the economic-loss rule stay open.

**V3 legal rerun.** The only analysis is 12 m2; V3 is 600 m2. Before P4 the regulatory basis is rerun at 600 m2 and must produce: two remote egress points, smoke relief, mechanical ventilation, stormwater and groundwater discharge, dewatering, and a certificate-of-occupancy path. P4's exit adds second egress proof, smoke test, ventilation balance, discharge permit, and CO. Failure holds at P4 entry, not backfill. BUNKER-01 stays non-habitable; entry to maintain is not occupancy.

**Certificate of occupancy.** Signer is the building official (`DD07-GATE-012`). The CAX signs the commissioning record; the fire marshal signs the fire final. No robot signs.

**Pre-phase P-1.** P-1 has ten lines, T1-T10, closing claims C1-C12 before any P0 concrete: T1 coupler endurance, T2 gallery passage and cartridge swap, T3 metrology, T4 seeded faults, T5 wall coupon, T6 fire, T7 panel, T8 plank and hatch handling, T9 batch and pump trial, T10 two-machine closed-zone coordination and recovery. A draft evidence schema is issued and a distinct P-1 bench registry is frozen with a signed receipt at P-1 entry before the T1 release; bench clocks are signed under the P-1/ACMS-G2-only `attested_bench` time source before T4 and T10 so P-1 safety evidence is admissible at ACMS-G2 without claiming the later P0 grandmaster. C7 covers T4 and T10; C11 covers plank and hatch handling; C12 covers the batch and pump trial. T1 runs 1,000 coupler cycles at or below 120 N; T2 proves a 1.35 m gallery passage and a swap at p95 15 min; T3 closes 20 mm to 5 mm at 50 joints and proves refusal above 12 mm; T4 proves the PLr d stop against the speed/load matrix and holds 0.9 recall; T10 proves two machine classes in one closed lane, reservation handover, lease expiry, simultaneous stop, deadlock timeout, and a stranded-crawler recovery from the 1.35 m pinch to a safe bay with the arm secured and a remote/manual/tow ladder. T10 precedes V0-U unsupervised start, not P1. P0 adds dock and sensor installation and a brake and egress test. Any red C1-C12 holds ACMS-G2 unless a written waiver signed by the owner, engineer and independent reviewer that names the residual and the compensating measure and expires at P1. P-1 exit is ACMS-G2 evidence. T10 is owned by the fleet controller and safety engineer and costs USD 120,000-200,000.

**Load-bearing assumptions bound to gates.** CA-01 material: ACMS-G1 exit, owner and supply lead sign, artifact pilot BOM and three supply scenarios. CA-02 206 hours and USD 1.5M set: ACMS-G3 exit, owner and lift director sign, 90-day provisional time study; a 12-month audit closes it at ACMS-G7. CA-03 maintenance: ACMS-G7 exit, LDP and insurer sign, artifact 12-month work-order audit.

**Safety case.** [safety-case-v0.md](safety-case-v0.md) names machine, build and maintenance hazards, the barrier-first rule, PLr d build stop and PLr c occupied fallback, ODD fields, residual risks, security/privacy interfaces, signers and evidence status. It is concept-only v0, unsigned and unvalidated, and claims no PLr. Residual risk is signed by the safety engineer, building official, EOR, fire marshal, owner and security lead. The case is first issued at ACMS-G0 (v0), revised at ACMS-G2, and signed at ACMS-G4B and ACMS-G5A; the ACMS-G5A artifact carries its current revision, and a signed safety-case revision and signed ODD are ACMS-G5A register evidence. A [gate decision register](gate-decision-register.csv) records every gate as `unsigned` with evidence and required signers until a signed [gate acceptance](../templates/gate-acceptance.md) exists; statuses and the signing procedure are section 16.

**Independent human review before P-1.** One human independent reviewer who did not write v1, the cost model, or the P-1 plan reviews all three before P-1 spend using the [human independent review template](../templates/human-independent-review.md). The output is a written findings list with a signed disposition for each finding, plus a TBD budget line inside P-1 rather than a task deferred until after funding. A finding may be accepted with a gate only with a named signer and missing evidence. The review is a pre-P-1 milestone, not a substitute for the later owner signatures.

**Review response:** R1-11 and R2-05 (V3 rerun and P4 exit), R3-12 (CA bindings), R3-11 (P-1), R2-02 (V3 structure evidence).

## 15. Interface register

[interface-register.csv](interface-register.csv) holds **61 rows** with the fixed 13-field header `interface_id,from_actor,to_actor,medium,direction,key_parameter,authority,owner,verification,safety_security,status,verification_gate,evidence_artifact`. IDs are stable and contain no spaces. Status stays `target`, `assumption`, `gate`, or `TBD-YYYY-MM-DD`; every TBD carries a review date. `verification_gate` is mandatory on every row and is an ordered slash list: first evidence, then independent audits in ascending gate order. `evidence_artifact` names the record that closes the row; field, actor, authority, owner, medium, status, gate and evidence rules are in the normative [register dictionary](interface-register.md). `authority` is a document or standard, never a role; `owner` is a role. Groups: ACMS-IF-001..006 material chain, ACMS-IF-007 zone release, ACMS-IF-008..010 metrology, ACMS-IF-011..012 cartridge, ACMS-IF-013 test, ACMS-IF-014a/014b energy, ACMS-IF-015 access, ACMS-IF-016 state, ACMS-IF-017 evidence, ACMS-IF-018 covenant, ACMS-IF-019a/019b water, ACMS-IF-020 grid, ACMS-IF-021..029 external authorities and lifecycle, ACMS-IF-030..031 carrier and batching, ACMS-IF-032..035 ground, structure, roof and gantry load, ACMS-IF-036..047 person detection, occupied presence, OT/VLAN, update, telemetry, privacy, depot, zero-energy, incident response, key custody, resident record export and vendor remote access, ACMS-IF-048..050 trusted time, evidence service and WORM archive, ACMS-IF-051..052 attested producer ingest and independent validator manifest, and ACMS-IF-053..058 the worker/adjacent-occupier privacy, fleet/update-server vendor, machine attested-time and orchestrator ingest boundaries.

Added actors: AHJ, EOR, surveyor of record, fire authority, water/sewer authority, grid/utility, commissioning agent, spare-parts supplier, data custodian, safety engineer, privacy lead, security lead, resident representative, vendor, `loto`, time authority, evidence service and WORM archive. Split rows: ACMS-IF-008 instrument/trace and ACMS-IF-008b signed record; ACMS-IF-014a build service and ACMS-IF-014b house service/export; ACMS-IF-019a cover/sump and ACMS-IF-019b discharge. Return leg ACMS-IF-029. CTL-01 is a survey and utility carrier only (ACMS-IF-030, which cites OCE `DI-MASS-001`, `DI-ROC-001`, `IF-MEC-003`, `IF-MEC-004` and `IF-SRV-001` under `ctl01-interface-control`), unvalidated targets pending OCE design review, not a 900 kg/45 kWh machine. ACMS-IF-047 is vendor remote access through a hardware-MFA jump host with a one-time vault credential, read-only default and a hard TTL independent of session close, recorded off-host and independently diffed across build OT, fleet and update server, first evidence ACMS-G3 and audits ACMS-G4B and ACMS-G5A. ACMS-IF-016 is the signed command-envelope path with lease and health fail-closed semantics; the controller recomputes the envelope, lease and verdict. ACMS-IF-051 and ACMS-IF-058 are the machine and orchestrator attested ingest; ACMS-IF-057 is the machine attested-time path; ACMS-IF-052 is the independent full-set validator manifest. ACMS-IF-017 is evidence output from the evidence service, not directly from the planner, and is audit-owned and closed by a signed evidence-chain audit at ACMS-G5A. ACMS-IF-038 is the per-dwelling security boundary and belongs to the security lead; ACMS-IF-039 and ACMS-IF-040 carry ACMS-G3 update provisioning or ACMS-G5A retention evidence instead of an ungated TBD. ACMS-IF-048..058 carry the trusted-time, evidence-service, WORM, ingest, validator, worker/adjacent-occupier privacy and vendor fleet/update-server boundaries; ACMS-IF-016 and ACMS-IF-050 belong to the security lead with the data custodian as acceptor, and ACMS-IF-053/054 join ACMS-IF-041 under the privacy lead.

**Review response:** R2-16 (actors, splits, CTL-01), R3-16 (dates, return), R3-08 (lifecycle rows), R4 (cyber and telemetry IDs).

## 16. Stage gates

| Gate | Name | Exit evidence | Blocked human decision |
|---|---|---|---|
| ACMS-G0 | Intent | Unsigned; needs signed brief acceptance, V0-V4 scope, 60-year life, floor KPI, and issuance of the unsigned [safety-case v0](safety-case-v0.md) | Owner |
| ACMS-G0F | Finance and offtake | Unsigned; needs chosen model, completed [term sheet](../templates/finance-term-sheet.md) and signed offtake covenant, no mixed column | Owner, lender or utility, independent cost auditor |
| ACMS-G1 | Material chain | Unsigned; needs pilot lot passport and three supply scenarios before P0-S2; 10,000 t trial, ASR and freeze-thaw, 5-day buffer, CA-01 at P2 | Owner and supply lead |
| ACMS-G2 | Platform | Unsigned; needs P-1 all C1-C12 pass or a written waiver signed by owner, engineer and independent reviewer that names residual and compensating measure and expires at P1; draft evidence schema issued and a distinct P-1 bench registry frozen with a signed receipt at P-1 entry before T1; bench clocks signed under `attested_bench` before T4/T10; 1,000 coupler cycles; 50-joint metrology; 12 mm refusal; wall coupon; plank/hatch and pump trials; T10 two-machine coordination and recovery; MSL premium 17,160 accepted; structure signed; safety-case revision | Owner and engineer |
| ACMS-G3 | Machine suite and site readiness | Unsigned; closes at the P0-S0 exit before the first release-zone entry. Needs geotechnical report and test-pile/rail pile load, 30-day tracker, MC-11 pump trial, 100-passage trial on the P0-S0 gallery and 100-joint field survey, supplier letters, CA-02 90-day provisional time study; distinct initial P0 task registry frozen with a signed receipt before any release; [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) ACMS-G3 rows: identity provisioning, secure boot and attestation, firmware hash and SBOM, key-ceremony record, vendor expiry/revoke check, grandmaster and head-sequence proof, CY-23 command-envelope first pass, per-class archive receipt, named escrow agent with written release conditions and a first infrastructure/class-evidence key restore proof; frozen [evidence-schema.md](evidence-schema.md) and [data-policy.md](data-policy.md) buffer inventory; first privacy notice, DPA, subprocessor list, contacts, adjacent-occupier notice, sealed emergency pack and archive availability | Competent person, lift director, safety engineer, security lead, privacy lead |
| ACMS-G4A | Envelope | Unsigned; needs blower door, seat survey, fire shutter cycle, damper cycle, Q12-Q20 furnace, acoustics and durability lab evidence, loaded generator/transfer/shed test with dewatering and reserve floor | AHJ and fire marshal |
| ACMS-G4B | Fit-out and systems | Unsigned; needs rig calibration, 1.5x pressure, 500 V DC insulation resistance, panel type test and AIC fixed, `loto` prove-dead record, finish samples, safety-case revision signed; build-network cyber and privacy revalidation against [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) ACMS-G4B rows, revalidation of the ACMS-G3 notice, DPA, subprocessor list and archive prerequisite ([data-policy.md](data-policy.md)), egress allowlist, [incident-response-plan.md](incident-response-plan.md) issued with on-call and first tabletop, evidence manifest and chain-head check, per-class archive receipts, key-custody and escrow revalidation, an independent full-set validator manifest with an explicit schema-floor check, and ACMS-IF-047 and ACMS-IF-055/056 session audits | AHJ, electrician, CAX, security lead, privacy lead, safety engineer, EOR, licensed contractor |
| ACMS-G4C | Completion and handover | Unsigned; needs CLEAN-1 clean, CAX-signed DD05 acceptance package, fire final, CO, handover pack, twin match, dock/sensor record, brake/egress, owner acceptance | Building official, owner, CAX, licensed contractor |
| ACMS-G5 | Autonomy | Unsigned; needs two-machine closed-zone trial, lease expiry and canary rollback at P1; unsupervised V0 artifact with zero unprotected entries and signed ODD; PLr c validation, autonomy pen test and canary acceptance, and the ACMS-G5A evidence-chain, tenant and retention audits retained at P2 | Site authority, safety engineer, security lead, independent pen-test provider |
| ACMS-G5A | Occupancy release | Unsigned; P0-S8 audits run against the frozen registry and the final occupied candidate configuration, complete after shakedown, and are signed only at exit. Needs PLr c validation, signed safety-case revision, signed ODD, signed privacy recheck, resident acceptance; scoped pen test at P0 of the occupied dwelling boundary and guest VLAN to build OT, build OT to the dwelling, update server to fleet, and telemetry archive/export with zero open critical or high findings and medium only by time-bound signed waiver and retest evidence; CY-01, CY-02, CY-03, CY-04, CY-05, CY-07, CY-09, CY-10, CY-11, CY-12, CY-15, CY-16, CY-17, CY-18, CY-19, CY-20, CY-21, CY-22, CY-23, CY-24, CY-25 repeat rows; signed independent evidence-chain audit and signed full-set validator manifest with the schema-floor check repeated against [evidence-schema.md](evidence-schema.md); [data-policy.md](data-policy.md) V0 resident/guest isolation, dwelling segmentation, grant expiry, decrypt, turnover, retention, export and deletion audit, escrowed infrastructure and class-evidence key restore audit; [incident-response-plan.md](incident-response-plan.md) second tabletop and chain-of-custody sample; K12 report with no unexplained gap; signed archive receipt. Re-runs at P3 exit for V4 occupancy with the apartment-pair tenant-isolation and infrastructure/class-evidence key restore rows | Owner, safety engineer, privacy lead, resident representative, building official, fire marshal, EOR, security lead, independent reviewer/auditor, independent pen-test provider |
| ACMS-G6 | Regulatory evidence | Unsigned; needs 104.11 or 1205 determination, V3 600 m2 rerun, dewatering pump and alarm test, insurer endorsement, coverage plan | AHJ, underwriter, EOR |
| ACMS-G7 | Maintenance release | Unsigned; needs 12-month audit, 0.9 seeded recall, E1/E2 sample, 99% spares, residual bound, CA-03; 12-month key, CRL, account, restore, incident-hold and evidence-retention audit; support path chosen, 30-year contract or year-10 controller replacement, EOL notice and spares commitment, escrow agent/conditions named at ACMS-G3 and revalidated at ACMS-G4B/ACMS-G5A, reproducible build/sign/deploy rehearsal | Insurer, LDP, owner, security lead |

**Order.** ACMS-G0 and ACMS-G0F precede P-1 spend; ACMS-G2 closes P-1 at week 13; ACMS-G3 closes at the P0-S0 exit and precedes any P0-S1 release-zone entry; ACMS-G1 closes before P0-S2 material use; ACMS-G4A sits at the P0-S3/P0-S4 boundary; ACMS-G4B closes P0-S7a; ACMS-G4C closes P0-S7b; ACMS-G5A closes the P0-S8 exit. P0-S0 is outside the release zone: permit, pad, pillars, datum and the machine/site acceptance that earns ACMS-G3. No release-zone entry precedes a signed ACMS-G3. The ACMS-G5A P0 run is re-run at P3 exit before V4 occupancy.

ACMS-G5A is an earlier occupancy-release gate, not a parent of ACMS-G5; G5 closes autonomy evidence at P2. These are ACMS programme gates, not the repository G0-G7 validation ladder, and the two ladders pass independently. The sole ACMS-to-repository gate map is owned by `docs/validation-and-release.md` (repository-relative path; not restated here).

**Register status and signing.** `status` is `unsigned`, `signed`, `superseded` or `withdrawn`. `unsigned` keeps `signed_by` and `signed_date` blank. `signed` needs every required signer in `signed_by`, an ISO `signed_date`, a completed [gate acceptance](../templates/gate-acceptance.md) at a named revision stored at repository-relative `projects/acms01/system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md`, and that path token plus a separate 64-hex SHA-256 in `evidence`. A signed acceptance closes only its gate and revision. A later configuration change reopens the gate as `unsigned` with a note; the old acceptance stays. `superseded` is used only after a replacement acceptance is signed; `withdrawn` keeps the evidence and names the reason. Neither `superseded` nor `withdrawn` is a current pass; a superseded gate needs a fresh signed reacceptance before it can be current again. The evidence owner compiles the pack, each signer signs the acceptance, then the register row is updated by the programme lead; no signer edits the register alone.

All gates are `unsigned` now; no gate is passed and no signer or date is fabricated. ACMS-G0 and ACMS-G0F precede physical work. V3-V4 gate acceptance is bounded TBD research scope, not released scope: passing a V3/V4 gate does not release a production variant.

## 17. Deployment path

**P-1 bench and proxy.** Section 14, ten lines. T10 two-machine coordination and recovery is required before V0-U unsupervised start. Exit at ACMS-G2.
**P0 Demonstration house.** Two V0 houses at 107 m2 net: the supervised sequence house, then V0-U on the adjacent pad. One cell, conventional permit, human hookup allowed on the sequence house. ACMS-G0 and ACMS-G0F signatures precede P-1, and P-1 precedes any P0 concrete. P0-S0 is permit, pad, pillars, datum, lot passports, ODD draft, geotechnical report and test piles, machine and evidence acceptance and the schema freeze; it ends with a signed ACMS-G3, and no release-zone entry precedes that signature. The sequence house must prove the S4B sequence, 12 mm joint closure, twin match, dock and sensor install, brake and egress. V0-U runs with no human inside the release zone. P0 exit is ACMS-G5A occupancy release; V0-U produces the ACMS-G5 artifact carried to P2, not an ACMS-G5 pass, and both houses remain unoccupied until ACMS-G5A. Stop if the joint exceeds 12 mm twice.
**P1 street.** Five V1 houses at 132 m2 net, one crew, shared staging. Must prove repeatability, 1.35 m gallery passage, and 2.0 h/m2. Hold or stop on the same semantics as P0: hold if the construction multiple exceeds 4.4x the floor, if the 30-year owner all-in exceeds 92% of conventional, or if rework exceeds 8%. The KPI must fall between phases; a rise holds even inside those bounds, and above 5.0x redesigns as at P0.
**P2 District plant.** 1,000 houses/year, CA-02 provisional passed; 12-month audit at ACMS-G7, 7.7% capital service. Stop if capital service exceeds 8% (8.3% at the high fleet bound), if buffer starvation K13 exceeds 5% on insufficient data or measurement, or the unsupervised V0 is not signed.
**P2M Mansion.** 600 m2 V2 with basement, two storeys, ring and cross, two gantries. Modelled in the same cost ledger at net area. Stop if the detail multiplier exceeds 1.6 or the basement adds more than 18% to phase cost.
**P3 Apartments.** Two-stair pressurized core, Type A/B units, 100-125 A, paired lifts. Stop if the core multiplier exceeds 1.6 or egress is unresolved.
**P4 Bunker.** 600 m2 V3, outer gallery, sump, dehumidification, 0.8 m cover, two egress points. Stop if any `BG-*` gate is open at backfill or the ACMS-G6 rerun is unsigned.
**V5** is excluded until a written ACMS-G6 amendment.

Phases are sequential, never skipped. Renovation is excluded from V1-V4; an ACMS-G2 existing-stock survey precedes any renovation claim.

**Review response:** R1-10 (P2M, V4, V5 exclusion), R3-11 (P-1, P0 additions), R3-04 (P0 joint), R2-15 (site cases below), R4 (two V0 houses, 1.35 m proof).

**Site and weather limits.** Weather loss by climate, `assumption`: hot-humid 22%, cold 25%, marine 18%, arid 8%; a 12 x 18 m shelter cuts it to 8-10% and is required in hot-humid and cold. Exclusions for V0-V2: slope above 15%, water table above 1.5 m, rock within 1 m, fill over 3 m, urban infill below 0.2 ha. Excluded sites need a raft, geotech, and site-specific ACMS-G3. Poor soil is the V3 design case.

## 18. KPI set

One instrument per KPI, phase-scoped. Miss by 10% is corrective; more is a hold; two misses stop.

| ID | KPI | Instrument | Scope | Target |
|---|---|---|---|---|
| K01 | Construction multiple over floor | Audited BOM and ledger | P0-P4 | 4.0, falling each phase; 4.02 arithmetic |
| K02 | 30-year multiple over floor | Whole-life ledger | P1-P4 | 19.21, falling |
| K03 | Human h/net m2 | Time study | P0-P4 | Section 10 |
| K04 | Interventions/100 tasks | Work-order log | P0-P4 | Section 10 |
| K05 | First-pass yield | NCR count | P0-P4 | 95% |
| K06 | Rework hours | Timesheet | P0-P4 | 2-8% holds P1; above 8% stops |
| K07 | Utilization: productive machine time / available scheduled machine time | Orchestrator task and shift log | P1-P4 | 65% build, 70% plant |
| K08 | Build energy, separately metered at the build boundary | Build meter, house service excluded | P0-P4 | 47 kWh/net m2; 5.0 MWh at 107 m2 V0 and 6.2 MWh at 132 m2 V1, scaling with net area |
| K09 | Embodied carbon | Lot passport | P0-P4 | 0.87 t CO2e/net m2 ceiling; 93 t at 107 m2 and 115 t at 132 m2, arithmetic target scaling with net area |
| K10 | Unplanned downtime per asset-year, with named exclusions | Health and work-order log | P1-P4 | 8 h/asset-year |
| K11 | Swap p95, nearest-rank over start and terminal events | Orchestrator swap events | P2-P4 | 15 min indoor |
| K12 | Evidence coverage against a frozen registry | Full-set validator plus [evidence-schema.md](evidence-schema.md) chain and registry | P0-P4 | 100% of released tasks with valid chains; missing registry, freeze receipt or reconciliation is `insufficient data` |
| K13 | Buffer starvation | Material and energy buffer-controller telemetry plus task-wait log | P2-P4 | 5% or less; insufficient data is a hold |

K13 definition: line-side task wait machine-minutes caused by an empty material or energy buffer, divided by scheduled machine-minutes per shift. It reads the buffer controller, not the 45-day data-storage buffer: `buffer_class` material or energy, `buffer_level` or `energy_soc_percent`, `buffer_state` normal/low/reserve/empty against declared thresholds, and task-wait start and end. The P2 stop in section 17 carries K13 and the buffer alarm and residual-stop instruments. K07 numerator is productive time on a released task with a valid chain; denominator is available scheduled machine time after planned maintenance and charging. K10 excludes scheduled maintenance, planned swaps, weather inside the ODD, owner-caused outage and planned updates; failed updates, security containment and unplanned repair are included. K11 starts at the swap start event and ends at its terminal, reports nearest-rank p95 per house and phase, and reports cancelled swaps separately. K08 uses a meter at the build boundary and excludes house service and export. K12 validates the full set; the human sample only estimates validator error. Machine-hour share is a diagnostic. Removed: autonomous share as governing, and targets without an instrument.

**Review response:** R1-03 (accounting), R3-13 (one instrument, phase scope, disposition).

## 19. Brief compliance snapshot

| Brief requirement | Status | Evidence or gap |
|---|---|---|
| Complete buildings | Not met | S4B defined; nothing built |
| Systems integrated during build | Partly | Modules and bays; mock-up absent |
| Hands-on minimized | Partly | 20 kg modules, 40 kg insertion; energization human |
| Non-destructive machine maintenance | Partly | SAC, cassettes, waste cartridge; no fleet |
| Maintenance autonomous | Not met | Four residual trades; only structure irreducible |
| Whole pipeline automated | Not met | Concept chain; last-mile manual |
| Quality not traded | Partly | Q12-Q21; unmeasured |
| Scale house to bunker/apartments | Partly | V0-V4; V5 excluded |
| Real-world variability | Partly | Weather table, exclusions; no site |
| Cost is a metric | Partly | Floor KPI; house at 4.02x, hard 3.16x, 88.01% at 30 years and 101.88% at 60 |
| Cheap at materials plus energy | Not met | 4.02x construction, hard 3.16x, 19.21x life |
| Full autonomy | Not met | Supervised until P2; one unsupervised house required |
| Machine-accessible service | Partly | Designed; unproven |
| Maintenance designed with build | Met at architecture | MSL precedes rooms |
| Separate from settlement-sim | Met | Import marked in section 2 |

## 20. Open decisions

| ID | Decision | Responsible |
|---|---|---|
| OD-01 | Accept 1.80 m gallery and 15%/12% MSL | Owner |
| OD-02 | Accept 20 kg module, 250 kg cell, 0.85 t plank, 1.25 t hoist | Engineering |
| OD-03 | Accept 100-year fabric, 30-year plant, 60-year cost | Owner and engineer |
| OD-04 | Set P0 at 107 m2 net and V1 at 132 m2 net / 150 gross | Owner |
| OD-05 | Accept 42.1 USD/m2-year provision at 132 m2 net | Owner |
| OD-06 | Gas out of baseline; revisit after ACMS-G7 | Owner |
| OD-07 | Apartment core and pressurization | AHJ and fire engineer |
| OD-08 | Bunker classification and future habitability | Owner and AHJ |
| OD-09 | Insurer endorsement | Insurer |
| OD-10 | 104.11 or 1205 determination | AHJ |
| OD-11 | Coupler approval route | Engineering and AHJ |
| OD-12 | 12% MSL premium of 17,160 | Owner at ACMS-G2 |
| OD-13 | Screw-pile soil envelope | Geotechnical engineer |
| OD-14 | Crawler width and turn radius | Engineering |
| OD-15 | 60-year durability program | Owner and laboratory |
| OD-16 | Finance and offtake model | Owner, lender at ACMS-G0F |

## 21. Traceability

| Dive | Families used | Sections |
|---|---|---|
| DD01 | IC, AS, ITEM, FP, GAP, CAND, IF, FM, OQ | 1, 3, 9, 12, 19 |
| DD02 | IC, AS, ITEM, CT, IF, FM, OQ | 3, 6, 7, 8, 9 |
| DD03 | IC, AS, ST, EN, UT, IN, SE, STEP, IF, DEP, FM, OQ | 4, 8, 13, 18 |
| DD04 | AS, S, MC, MET, WX, IF, FM, OQ | 4, 6, 11, 14, 17 |
| DD05 | AS, MOD, HND, ALN, KEY, CAP, FRC, WIT, GRD, DRN, SWP, LOT, RIG, ADP, IF, FM, OQ | 6, 8, 9, 16 |
| DD06 | AS, FLT, TSK, ACC, SEN, MET, IF, FM, OQ | 5, 6, 9, 18 |
| DD07 | GATE, LIA, BLOCK, EV, STG, OCC, IF, FM, OQ | 5, 14, 16, 17 |
| DD08 | AS, ITEM, CA, IF, FM, OQ | 6, 12, 18, 19 |
| DD09 | TRUTH, TWIN, PLAN, COORD, MANIP, ERR, HUM, SAFE, HEALTH, DATA, CYBER, HAND, SCS, PHASE, IF, FM, OQ | 9, 10, 14 |
| v1 log | C-16..C-21 revision conflicts | 6, 12, 15, 18 |

Review dispositions: R1-01..12, R2-01..17, R3-01..16, R4-01..22 and R5-01..51 (specialist follow-up subset, including the Wave 3 evidence, KPI, register, cyber and incident subset and the R5-49 index and link work) all in [review-resolution.md](review-resolution.md). Resolved conflicts C-01..C-21, with dispositions per [synthesis-log.md](synthesis-log.md): C-03 extended to 60 years, C-06 replaced by the plank split, C-07 restated to 312/250/50, C-11 robotic coupling with manual P0 fallback, C-12 post-closure tolerance, C-15 6 t pod as a set-once shell with cartridge-scale plant, C-16 312 mm wall arithmetic, C-17 132 net/150 gross ledger basis, C-18 corrected ledger values, C-19 ACMS gate and ACMS-IF IDs, C-20 125 m2 gross and C-21 1.35 m pinch with the 1.30 m diagonal. Open: egress, classification, coupler approval, insurer product, durability, crawler envelope, premium acceptance, third-party admission, finance.

## 22. Limitations

v1 is paper: no test data, site, supplier, quote, term sheet, determination, archive region, DPA, pen tester, auditor, or signature. The 206 hours, 0.75M fleet, 12% premium, 5 mm closure, shutter rating, and 60-year life are unproven. Fleet replacement, refits, major repairs, the cyber controls, the evidence chain and the data policy are equally unproven. [evidence-schema.md](evidence-schema.md), [data-policy.md](data-policy.md), [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) and [incident-response-plan.md](incident-response-plan.md) are normative designs, not results. The economics worsened and still misses the brief: all-in is 88.01% of conventional over 30 years and 101.88% over 60, 19.21x and 30.01x the floor; construction is 4.02x the floor and hard 3.16x. The biggest remaining blocker is the cost gap; no text closes it, CA-01..03 evidence is needed. V3-V4 remain TBD research sketches, not released scope; BUNKER-01 is non-habitable. All gates are unsigned and the safety case is v0 concept text with no measured stop distance. Next evidence is the P-1 bench and the P0 house pair, not prose.

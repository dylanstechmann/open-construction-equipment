<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 integrated reference architecture v1

## 1. Status and evidence

**Status:** AI-authored revision, concept-only, unreleased, unvalidated. Written 2026-12-10 on branch `agy/acms01-wave1` from the deep dives, v0, the gap audit, and R1-R3. R4 read-only review 2026-12-11; critical/high findings fixed; no human review. Nothing is built, measured, human-reviewed, or released.

**Supersession:** v1 supersedes [architecture-v0.md](architecture-v0.md) as the working integrated reference. v0 and its [synthesis log](synthesis-log.md) stay intact as history. Every BLOCKER and MAJOR finding in R1, R2, R3, R4 and every S1/S2 gap in [gap-audit-v0.md](gap-audit-v0.md) is dispositioned in [review-resolution.md](review-resolution.md); none is dropped. A finding marked `FIXED` has a matching change in this file, cited by section. A finding marked `ACCEPTED WITH GATE` has a named signer, gate, and missing evidence here and in the resolution.

**Evidence labels:** every number is `target`, `assumption`, `TBD`, or an `arithmetic pin`; none is `measured`. A cited standard is a starting point, never compliance. Evidence grade per claim: A measured, B tested, C cited, D asserted. BUNKER-01 stays non-habitable; every `BG-*` gate stays open.

**What changed:** a fit-out stage; a residual-human bound; human-hour and intervention accounting; the floor multiple restored as the cost KPI with a printed whole-life ledger and corrected arithmetic; a 60-year case; one geometry authority at 132/150 m2; a 312 mm wall; a closed fire compartment; a combined load schedule; a V3 legal rerun; P-1 expanded to nine lines; ACMS gate namespacing; a KPI protocol; cyber, privacy, and telemetry; depot and outage tables; 49 register rows.

## 2. Purpose and system boundary

ACMS-01 is the closed loop of six stages: **S1** material production, **S2** bulk storage, **S3** transport, **S4A** structure and envelope, **S4B** fit-out, commissioning, and handover, **S5** lifecycle maintenance. The product is a complete building with services installed during build, finished to a declared class, commissioned, and machine-reachable for life. Success is mansion-like space, systems, and durability at a price set by automation, and that price must fall toward bulk materials plus energy over the whole life.

Variants: **V0** demo house, 107 m2 net / 125 m2 gross; **V1** repeat house, 132 m2 net / 150 m2 gross; **V2** mansion, 536 m2 net above grade plus 200 net basement, 600 gross excluding basement, total 736 net; **V3** buried non-habitable bunker, 536 m2 net / 600 m2 gross; **V4** apartments, 1,200-4,000 m2 gross; **V5** larger structures, excluded until a later gate. V0-V2 are `target`; V3-V4 are `TBD`; V5 is out of scope for v1.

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

**S1 Material production.** As v0: quarry, crushing, kiln, EAF, polymer plant; lot passport; gate ACMS-G1. Human residual: kiln refractory, potline chemistry, weld qualification, mix design.

**S2 Bulk storage.** As v0: barn, silos, AS/RS, FIFO, lot-to-kit trace; gate ACMS-G1.

**S3 Transport.** As v0: booked slot, sealed manifest, 20 t site limit, custody points, return leg. Residual: path control, oversize permits, recovery.

**S4A Structure and envelope.** Site authority, surveyor of record, fleet controller, lift director, prefab hall, AHJ. Machines MC-01..MC-10 plus MC-11 batching. Outputs: foundations, walls, cassettes, envelope, roof, weather-tight shell. Gates ACMS-G2 to ACMS-G4A. The stage output is explicitly a served shell, not a finished building.

**S4B Fit-out, commissioning, and handover.** This is a distinct stage with its own machine content and exit. Actors: fit-out controller, independent commissioning agent (CAX), building official, fire marshal, owner. Machines: MC-08 finishing, MC-12 fit-out cart, MC-13 cleaning robot, MC-09 commissioning cart, MC-14 snag imaging. Content by variant: kitchen and sanitary pods set and coupled (SAC-2), joinery and door cassettes (SAC-1), floor and wall finish cassettes to class, decoration, builder clean, final clean to standard C1/C2, systems flush and balance, damper cycle, panel and rig tests, commissioning record, punch closure, certificate of occupancy, handover pack.

Finish class per variant: V0 F2, V1 F1 or F2, V2 F1, V3 F3, V4 F2. Classes: **F1** stone or engineered timber wear surfaces, flush shadow-gap junctions, class-1 decoration; **F2** porcelain, engineered board, class-2 decoration; **F3** sealed utility finish, exposed service faces acceptable. Cartridge fronts may be visible only in the MSL and F3 rooms; F1/F2 habitable rooms get flush doors.

Completion definition: a variant is complete only when (a) every room meets its finish class, (b) cleaning standard C1 passed, (c) the DD05 acceptance data package is signed by the CAX, (d) the fire final is signed, (e) the certificate of occupancy is issued by the building official, and (f) the handover pack is accepted by the owner. Shell or systems alone never satisfy completion. Gate ACMS-G4C; the certificate-of-occupancy signer is the building official.

**S5 Lifecycle maintenance.** As v0, with the residual trades quantified in section 5. Fleet, condition tiers, work orders, E1/E2, waste cartridges, spares, refurbishment. Gate ACMS-G7.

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

**Gallery.** Primary clear width is 1.80 m, pinch is 1.35 m, and a robot-only terminal is 1.00 m. M2 turns only at 1.80 m nodes and travels straight through a 1.35 m pinch. Clear width beside a parked M2 at 1.80 m is 1.10 m.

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

The utility spine, cartridge classes, coupler families, isolation tiers, and LOTO carry forward. Four changes follow.

**Fire compartment.** The 60-minute MSL claim is kept only with a rated closure on every cartridge bay: a 60-minute shutter and latch, tested for 20,000 cycles, with a smoke seal and a fire/smoke damper interface at each duct crossing (DD05-MOD-017, NFPA 90A/72 starting point). Battery cells sit in a 90-minute enclosure that vents outward and holds an A2L-rated detector. A bay without a shutter is not a compartment. Failure of a shutter to latch is an ACMS-G4A fail.

**Panel cartridge verification.** The rear-stab panel cartridge is a tested assembly, not a listed panel plus hope. ACMS-G4B requires IEC 61439-2 design verification or UL 67 temperature-rise, short-circuit withstand at the declared AIC, and a coordination study proving the series rating across the service, panel, and branch devices. The AIC target is 10 kA V0-V3 and 25 kA V4; an untested assembly stays dead.

**Water, waste, sanitary, stormwater.** Potable and process water separate; backflow assembly at the service; sanitary and grey drainage in separate lanes with 2% fall and rodding eyes; stormwater to a sediment basin and oil-grit separator; print washout to a 2 m3 settling tank with pH check; dust suppression from a non-potable tank. Discharge needs a utility or AHJ permit row (ACMS-IF-019b). Wet bays keep a leak sensor, tray, and shutout.

**Batching between bulk and print.** Class **DD04-MC-11** batcher/mixer/pump sits between the S2/S3 bulk delivery and MC-03. It has a 30 t silo, 3 m3 water tank, 2 m3 washout, 45 kW connected load, 20 m3/h output, and SAC-2. Print mix is batched at the cell edge, not hauled wet.

**Review response:** R2-04 (rated shutter, latch, battery enclosure, damper), R2-12 (IEC 61439/UL 67/AIC), R3-03 (batcher class and silo, water, washout, power).

## 9. Maintenance architecture

Fleet density, N+1, condition tiers, task families, E1/E2, and degraded modes carry forward. Additions:

**Access.** ACMS-IF-015 maps ACC-001..015: access envelope, cluster store, waste and refurb docks, rail and facade anchors. A missing ACC drops the family.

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

**Human detection.** Person-in-zone stop is a protective function, not ordinary sensing. In build zones, physical barriers are primary and the stop is PLr d (ISO 13849-1) with a tested 0.3 m/s reduction. In occupied maintenance, the stop is PLr c / MPL c (ISO 19014-1) with local sensing and human-confirmed resume; where PLr c cannot be shown, a barrier is mandatory. UWB alone is not rated. A tag absence is never proof.

**Digital thread.** EP0/EP1/EP2, the drift budget, lease expiry, zone states, and SF0-SF3 carry forward. SF0 expands to include the rated person stop. Cybersecurity extends to the dwelling: resident VLAN, local-first control, no cloud in the motion path, signed updates for 10 years with per-device identity and safe-state-only A/B updates, and a privacy rule that presence is sensed by thermal and mmWave, not cameras, in habitable rooms. Occupied privacy acceptance is an ACMS-G4B notice before handover and an ACMS-G5A recheck with the resident representative.

**Telemetry lifecycle.** Data classes are presence, access, energy, maintenance, and as-built. Rates are 1 Hz presence, 1 min energy, event-driven access and maintenance, and one record per as-built revision. Retention is 10 years for telemetry and life of structure for as-built. The owner owns the data. Encryption is at rest and in transit. A local buffer holds 30 days offline. Export is CSV plus open format. Deletion is by class with a tombstone. Records are hash-chained and 1% is sampled for the KPI audit.

### Cybersecurity and privacy

**Trust boundaries.** Build OT, resident VLAN, fleet, update server, and cloud. Control is local-first; no cloud sits in the motion path.

**Assets and data.** Presence by thermal and mmWave, no cameras in habitable rooms; access logs, energy, maintenance, and as-built records.

**Privacy.** Purpose limitation, consent and legal basis per data class, withdrawal, subject access, and deletion on request within 30 days including backups. Rentals and apartments split controller and processor roles between owner and operator. Presence is not identity; a resident may opt out of non-safety presence features.

**Controls.** Network segmentation, mutual TLS, least privilege, signed updates with rollback, an audit log, a 10-year update support contract with source and key escrow and last-good-state restore, an SBOM, and a pen test. Add: a hardware root of trust, device identity provisioning, offline signing keys held in an HSM with a two-person ceremony, 12-month key rotation, a revocation list with a 30-day offline cache, an anti-downgrade counter, A/B partitions updated only in a safe state, and time-limited logged vendor access.

**Offline mode.** Local control continues; no cloud dependency in the motion path; updates defer until online; local HMI stays available; a 30-day CRL cache keeps revocation checks working; after 30 stale CRL days updates block, local control continues, and safety is unaffected. A cloud outage is not a house outage.

| Threat | Mitigation | Gate or verification |
|---|---|---|
| Spoofed sensor | Authenticated sensor identity, plausibility cross-check | Injection test at ACMS-G4B |
| Replay | Nonce and monotonic counter | Replay bench test |
| Malicious update | Signed image, staged rollout, rollback | Canary rollback at ACMS-G5 |
| Cloud compromise | Local-first, no cloud in motion path | Offline drill |
| Resident device | VLAN isolation, least privilege | VLAN scan |
| Insider | Role separation, audit log | Log review |
| Physical port | Locked enclosure, port disable | Port audit |
| Firmware supply chain | SBOM, signed builds, two sources | SBOM review |
| DoS or jamming | Local control, bounded retry, degraded mode, wired fallback on safety functions | Jamming drill at ACMS-G4B |
| Sensor blinding | Two modalities on safety-adjacent functions, plausibility monitor, barrier fallback | Blinding test at ACMS-G4B |
| Credential or device theft | Device identity in hardware, revocation list, two-person key ceremony | Revocation drill at ACMS-G5 |
| Telemetry exfiltration | Class-scoped keys, minimal payload, at-rest and in-transit encryption | Traffic audit at ACMS-G5 |
| Backup compromise | Encrypted offline backup, restore test, hash check | Restore test at ACMS-G5 |
| Hardware supply chain | Approved integrator, incoming hash and identity check, SBOM | Incoming audit at ACMS-G4B |
| Firmware downgrade | Anti-downgrade counter, signed manifest, rollback block | Downgrade test at ACMS-G4B |
| Vendor access | Time-limited, logged, least privilege, revoked on close | Access-log audit at ACMS-G5 |

ACMS-G4B carries build-network cyber acceptance and the privacy notice; ACMS-G5 carries pen-test acceptance; ACMS-G5A carries the occupied privacy recheck. No certification is claimed.

**Incident response.** S1-S3 severity tiers with a named on-call, containment before recovery, owner notification within 24 h and resident notification within 72 h, evidence preservation, restoration, and an annual drill. An incident is logged against the affected interface rows.

**Review response:** R1-03 (human hours, interventions, caps, unsupervised house, ACMS-G5), R2-11 (PLr/MPL and barriers), R3-13 (phase-scoped instruments), R4 (telemetry, cyber, privacy).

## 11. Energy and site services

Build service is separate from house service. Every variant has a combined load schedule, a transformer, a buffer, a generator, and an outage plan. Values are `target` kW.

| Variant | Print | Batch | Crane charge | Drying | House kVA | Build kVA | Site | Peak kW | Transformer | Buffer | Generator |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| V0 | 30 | 45 | 22 | 12 | 48 | 130 | 8 | 165 | 200 kVA | 360 kWh | 100 kW |
| V1 | 30 | 45 | 22 | 18 | 48 | 130 | 8 | 171 | 200 kVA | 360 kWh | 100 kW |
| V2 | 60 | 60 | 44 | 30 | 96 | 220 | 12 | 302 | 400 kVA | 720 kWh | 250 kW |
| V3 | 30 | 45 | 22 | 12 | 48 | 130 | 10 | 167 | 200 kVA | 360 kWh | 100 kW |
| V4 | 90 | 60 | 66 | 40 | 480 | 300 | 20 | 756 | 1,600 kVA | 1,200 kWh | 300 kW |

**Outage.** Essential load is `target` kW. The generator is sized above it and the buffer is 4 h at every variant. The generator carries 12 h of fuel, refuel within 8 h, and transfer is 10 s; buffer plus generator gives 16 h total ride-through.

| Variant | Essential load kW | Generator kW | Buffer |
|---|---:|---:|---|
| V0 | 90 | 100 | 4 h |
| V1 | 90 | 100 | 4 h |
| V2 | 180 | 250 | 4 h |
| V3 | 90 | 100 | 4 h |
| V4 | 280 | 300 | 4 h |

The generator runs 12 h on fuel, refuel is within 8 h, transfer is 10 s, load sheds in three tiers, and the set is tested monthly. The ACMS-G4A witness signs the test.

Peak shave is 60 kW at V0-V1, 120 kW at V2, and 300 kW at V4; the buffer covers 4 h and the generator 12 h. The 100 kVA feed is undersized. House service is 200 A single-phase for V0-V1, 400 A for V2, and 100-125 A per all-electric unit for V4; build service is 130-300 kVA, metered separately; no gas means no 60 A compromise. Utility transformer, meter, and interconnection are rows ACMS-IF-014a/ACMS-IF-014b; the utility witness signs at ACMS-G4B. AIC target 10 kA V0-V3, 25 kA V4; fixed per variant in T7 and recorded at ACMS-G4B before energization.

**Review response:** R2-06 (combined schedule, separate service, transformer, peak shave, generator, outage), R3-10 (variant loads), R1-07 (fleet and capital context).

## 12. Cost governance and corrected economics

**Governing KPI.** The KPI is the **multiple over the materials-plus-energy floor**, construction and whole-life. 50% of conventional is milestone **M1**, not the goal. Every phase must lower it; a rise holds the phase. The floor is USD 59,905 (USD 454 per net m2): materials 53,700 plus energy 6,205. With the 12% MSL material premium on materials only (6,444) the premium floor is USD 66,349 (USD 503 per net m2). A fuller floor adds land 21,105 and capital 6,800, USD 94,254 (USD 714 per net m2).

**Hard defined once.** Hard is structure, envelope, MEP, finishes, site work, transport, construction carry, and the capital service of build machines and fleet. Hard excludes land, permits, soft costs, overhead, finance, tax, and insurance. The hard numerator is printed: materials 143,000 + MSL premium 17,160 + energy 527 + machine capital 14,131 + factory capital 4,836 + fleet capital service 4,322 + transport 3,003 + carry 2,038 + local metrology 540 = **USD 189,557**. Capital service means machine 14,131 plus fleet 4,322 = 18,453, 7.7% of phase 240,783; factory capital 4,836 is reported separately and is not in the 8% P2 stop.

**Omissions corrected 2026-12-11.** The whole-life ledger omitted fleet replacement, refits and major repairs across the term, and the utility correction. The operating lines rise, so the floor gap grows from 831,272 to 1,095,938. The construction multiple stays at 4.02x because every omission was operating-side. The 60-year base stays.

**Owner-owned ledger, USD.** Phase and interest carry unchanged. The fleet line rests on the 206-hour correction, 49 sets per 1,000 homes, USD 0.75M per 5,000 m2 cluster, 7-year life, and 8% recovery. Operating base is 332,100 at 30 years and 664,200 at 60 years. Refits are years 15 and 30 (92,000), or five refits at 15/30/35/45/50 already in the 60-year base (230,000). Fleet capital service runs years 2-30 at 29 x 4,322 = 125,338 and years 2-60 at 59 x 4,322 = 255,000 (rounded). Major repairs are 80% of conventional 59,160 = 47,328, and two events at 60 years = 94,656.

| Owner line, USD | 30-year | 60-year |
|---|---:|---:|
| Phase | 240,783 | 240,783 |
| Interest | 318,294 | 318,294 |
| Operating base | 332,100 | 664,200 |
| Refits | 92,000 | 230,000 |
| Fleet capital service | 125,338 | 255,000 |
| Major repairs | 47,328 | 94,656 |
| **All-in** | **1,155,843** | **1,802,933** |

Owner 30-year total **1,155,843 = 88.4% of conventional 1,307,707 and 19.3x the floor**. Owner 60-year total **1,802,933 = 102.2% of conventional 1,764,847 and 30.1x**. The gap to the floor is **1,095,938** at 30 years and **1,743,028** at 60 years. Per net m2 the all-in is **8,756** and **13,659**; phase is **1,824** at 132 m2 net. No 150-net scaling is applied.

The 60-year conventional base is one mortgage plus doubled operating: 394,354 principal + 456,213 interest + 2 x 457,140 operating = **1,764,847**; the 30-year base stays 1,307,707.

**Utility-owned column.** Same hard and phase; 5.5% finance, 10% down, no property tax. The prior utility bases are 769,265 at 30 years and 1,271,515 at 60 years, with deltas 264,666 and 349,656; the corrected bases split phase 240,783, interest 249,812, operating base 278,670 and 550,920, refits 92,000 and 230,000, fleet capital service 125,338 and 255,000, major repairs 47,328 and 94,656. The 60-year base already includes 230,000 refits; the 30-year base adds 92,000. The conventional comparator retains property tax because the owner path pays it. The corrected totals are **1,033,931 = 79.1%, 17.3x** and **1,621,171 = 91.9%, 27.1x**. The model is chosen at ACMS-G0F and fixed per project; no column mixes utility finance with owner tax and insurance.

**Hard and M1.** Hard stays **189,557, 70.2% of conventional hard**, which is **3.16x the floor and 2.86x the premium floor**; the phase is **4.02x the floor and 3.63x the premium floor**. **M1 is missed by 38.4 points, not 18.** The construction multiple stays at 4.02x while whole life worsens; the omissions were operating-side, not construction-side.

**60-year whole life.** Chosen because the fabric is 100-year and plant 30-year; 60 years is two plant lives, about half a fabric half-life, and matches the 60-year durability assessment used by BOPAS. DD08's 30-year figure understated the multiple.

**The worsened honest result.** The v0 claim of 54% all-in and 59% hard becomes **88.4% all-in and 70.2% hard** on the owner path, and construction stays at **4.02x** the floor. The house misses M1 by 38.4 points. The new gap to the floor is USD 1,095,938 over 30 years.

**Maintenance reconcile.** Conventional upkeep is USD 44.8/m2-year (177,450/30/132). DD08's 37 USD/m2-year is gross; at 132 net it is 42.1 at 85% autonomy (11.5 routine service + 13.5 residual + 12 spares), 93.9% of conventional, only 6.1% lower. At 60% autonomy it is 67.6 (1.51x conventional); at 97% it is 29.8 (0.67x).

**KPI.** K01 is 4.02 arithmetic, unmeasured, against target 4.0. K02 target is **19.3, falling**. Measurement is defined in [kpi-protocol.md](kpi-protocol.md).

**Review response:** R1-04 (floor KPI, M1), R1-05 (numerator, hard definition, corrected percentages), R1-06 and R3-05 (premium in BOM, ACMS-G2 number), R1-07 and R3-02 (fleet BOM), R1-12 (60-year), R3-01 and R2-10 (206 hours), R3-06 (split finance, no mixing), R3-07 (autonomy cost rows), R3-15 (multipliers and base), R4 (omissions, ledger, utility correction).

## 13. Supply, industrial base, and machine production

The chain and hub carry forward: six 1,200 t silos, a 10,000 t barn, 2,000 kit positions, 1,500 m siding, two-day buffer; recycling mirrors the build.

**Industrial base.** No supplier exists for the suite, cartridges, couplers, or fleet. Plan: two qualified integrators per class; rent the first two sets and buy at ten; two sources per item; 12-week lead; qualification at ACMS-G3/ACMS-G4B; second-source clauses. P0 single sources keep bench spares.

**Machine production.** Integrators build robots until 10,000 homes/year; one assembly cell per class follows, and machine production need not be automated before 100,000/year. `target` only.

Spares as section 9; fill 99% at ACMS-G7, 95% is a hold.

**End-of-life.** Handover carries a take-back covenant, element passports, and a year-60 decommission order; reverse strip returns metals to melt and concrete to fill. No recovery credit counted.

**Review response:** R3-09 (integrators, rent/buy, second source, qualification), R3-14 (store and shop).

## 14. Regulatory and evidence architecture

The DD07-STG-01..04 ladder, DD07-EV-001..013 chain, signer ladder, and liability allocation carry forward. A fleet is not a legal person; the permit holder is a licensed contractor.

**V3 legal rerun.** The only analysis is 12 m2; V3 is 600 m2. Before P4 the regulatory basis is rerun at 600 m2 and must produce: two remote egress points, smoke relief, mechanical ventilation, stormwater and groundwater discharge, dewatering, and a certificate-of-occupancy path. P4's exit adds second egress proof, smoke test, ventilation balance, discharge permit, and CO. Failure holds at P4 entry, not backfill. BUNKER-01 stays non-habitable; entry to maintain is not occupancy.

**Certificate of occupancy.** Signer is the building official (`DD07-GATE-012`). The CAX signs the commissioning record; the fire marshal signs the fire final. No robot signs.

**Pre-phase P-1.** P-1 has nine lines, T1-T9, closing claims C1-C12 before any P0 concrete: T1 coupler endurance, T2 gallery passage and cartridge swap, T3 metrology, T4 seeded faults, T5 wall coupon, T6 fire, T7 panel, T8 plank and hatch handling, T9 batch and pump trial. C11 covers plank and hatch handling; C12 covers the batch and pump trial. T1 runs 1,000 coupler cycles at or below 120 N; T2 proves a 1.35 m gallery passage and a swap at p95 15 min; T3 closes 20 mm to 5 mm at 50 joints and proves refusal above 12 mm; T4 holds 0.9 recall and proves the PLr d stop at 100 ms, 0.15 m and a 1.35 m detection zone. P0 adds dock and sensor installation and a brake and egress test. Any red C1-C12 holds ACMS-G2 unless a written waiver signed by the owner, engineer and independent reviewer that names the residual and the compensating measure and expires at P1. P-1 exit is ACMS-G2 evidence.

**Load-bearing assumptions bound to gates.** CA-01 material: ACMS-G1 exit, owner and supply lead sign, artifact pilot BOM and three supply scenarios. CA-02 206 hours and USD 1.5M set: ACMS-G3 exit, owner and lift director sign, 90-day provisional time study; a 12-month audit closes it at ACMS-G7. CA-03 maintenance: ACMS-G7 exit, LDP and insurer sign, artifact 12-month work-order audit.

**Safety case.** The safety case names hazards, PLr, ODD, barriers, residual risk, and signers. Build zones rely on physical barriers first and a PLr d person stop; occupied maintenance relies on PLr c or a mandatory barrier; the ODD states speed, detection zone and surface limits. Residual risk is signed by the safety engineer, building official, EOR, fire marshal, owner and security lead. The safety case is first issued at ACMS-G0 (v0), revised at ACMS-G2, and signed at ACMS-G4B and ACMS-G5A; the ACMS-G5A artifact carries its current revision.

**Review response:** R1-11 and R2-05 (V3 rerun and P4 exit), R3-12 (CA bindings), R3-11 (P-1), R2-02 (V3 structure evidence).

## 15. Interface register

[interface-register.csv](interface-register.csv) holds **49 rows** with the fixed header `interface_id,from_actor,to_actor,medium,direction,key_parameter,authority,owner,verification,safety_security,status,gate`. Rows are 12 fields, stable IDs, no spaces. Status is `target`, `assumption`, `gate`, or `TBD-YYYY-MM-DD`; every TBD carries a review date. Groups: ACMS-IF-001..006 material chain, ACMS-IF-007 zone release, ACMS-IF-008..010 metrology, ACMS-IF-011..012 cartridge, ACMS-IF-013 test, ACMS-IF-014a/014b energy, ACMS-IF-015 access, ACMS-IF-016 state, ACMS-IF-017 evidence, ACMS-IF-018 covenant, ACMS-IF-019a/019b water, ACMS-IF-020 grid, ACMS-IF-021..029 external authorities and lifecycle, ACMS-IF-030..031 carrier and batching, ACMS-IF-032..035 ground, structure, roof and gantry load, ACMS-IF-036..046 person detection, occupied presence, OT/VLAN, update, telemetry, privacy, depot, zero-energy, incident response, key custody and resident record export.

Added actors: AHJ, EOR, surveyor of record, fire authority, water/sewer, grid/utility, commissioning agent, spare-parts supplier, data custodian, safety engineer, privacy lead, security lead, resident representative. Split rows: ACMS-IF-008 instrument/trace and ACMS-IF-008b signed record; ACMS-IF-014a build service and ACMS-IF-014b house service/export; ACMS-IF-019a cover/sump and ACMS-IF-019b discharge. Return leg ACMS-IF-029. CTL-01 is a survey and utility carrier only (ACMS-IF-030), not a 900 kg/45 kWh machine.

**Review response:** R2-16 (actors, splits, CTL-01), R3-16 (dates, return), R3-08 (lifecycle rows), R4 (cyber and telemetry IDs).

## 16. Stage gates

| Gate | Name | Exit evidence | Blocked human decision |
|---|---|---|---|
| ACMS-G0 | Intent | Signed brief acceptance, V0-V4 scope, 60-year life, floor KPI, safety-case v0 issued | Owner |
| ACMS-G0F | Finance and offtake | Chosen model, term sheet, offtake covenant, no mixed column | Owner, lender or utility, independent cost auditor |
| ACMS-G1 | Material chain | Pilot lot passport and three supply scenarios before P0; 10,000 t trial, ASR and freeze-thaw, 5-day buffer, CA-01 at P2 | Owner and supply lead |
| ACMS-G2 | Platform | P-1 all C1-C12 pass or a written waiver signed by owner, engineer and independent reviewer that names residual and compensating measure and expires at P1; 1,000 coupler cycles; 50-joint metrology; 12 mm refusal; wall coupon; plank/hatch and pump trials; MSL premium 17,160 accepted; structure signed; safety-case revision | Owner and engineer |
| ACMS-G3 | Machine suite | 30-day tracker, rail pile load, MC-11 pump trial, 100 real-gallery passages and 100-joint field survey, supplier letters, CA-02 90-day provisional time study | Competent person, lift director, safety engineer |
| ACMS-G4A | Envelope | Blower door, seat survey, fire shutter cycle, damper cycle, Q12-Q20 furnace, acoustics and durability lab evidence | AHJ and fire marshal |
| ACMS-G4B | Fit-out and systems | Rig calibration, 1.5x pressure, 500 V DC insulation resistance, panel type test and AIC fixed, LOTO record, build-network cyber, privacy notice, finish samples, safety-case revision signed, key-custody ceremony record | AHJ, electrician, CAX, security lead, privacy lead, safety engineer, EOR, licensed contractor |
| ACMS-G4C | Completion and handover | C1 clean, CAX-signed DD05 acceptance package, fire final, CO, handover pack, twin match, dock/sensor record, brake/egress, owner acceptance | Building official, owner, CAX, licensed contractor |
| ACMS-G5 | Autonomy | Two-machine closed-zone trial, lease expiry and canary rollback at P1; unsupervised V0 artifact with zero unprotected entries and signed ODD; PLr c validation and pen-test acceptance at P2 | Site authority, safety engineer, security lead |
| ACMS-G5A | Occupancy release | PLr c validation, safety-case revision signed, ODD signed, privacy recheck, incident tabletop, export/deletion audit, resident acceptance | Owner, safety engineer, privacy lead, resident representative, building official, fire marshal, EOR, security lead |
| ACMS-G6 | Regulatory evidence | 104.11 or 1205 determination, V3 600 m2 rerun, insurer endorsement, coverage plan | AHJ, underwriter, EOR |
| ACMS-G7 | Maintenance release | 12-month audit, 0.9 seeded recall, E1/E2 sample, 99% spares, residual bound, CA-03 | Insurer, LDP, owner |

ACMS-G5A is an earlier occupancy-release gate, not a parent of ACMS-G5; G5 closes autonomy evidence at P2. These are ACMS programme gates, not the repository G0-G7 validation ladder. ACMS-G0 maps to repository G0, ACMS-G1 to G1, ACMS-G2 to G2, ACMS-G3 to G3, ACMS-G4A/ACMS-G4B to G4, ACMS-G4C to G5, and ACMS-G5A to G6/G7; ACMS-G5 and ACMS-G6/ACMS-G7 are project-specific with no direct repository equivalent. See `docs/validation-and-release.md`.

No gate is passed. ACMS-G0 and ACMS-G0F precede physical work.

## 17. Deployment path

**P-1 Bench and proxy.** Section 14. Exit at ACMS-G2.
**P0 Demonstration house.** Two V0 houses at 107 m2 net: the supervised sequence house, then V0-U on the adjacent pad. One cell, conventional permit, human hookup allowed on the sequence house. ACMS-G0 and ACMS-G0F signatures precede P-1, and P-1 precedes any P0 concrete. The sequence house must prove the S4B sequence, 12 mm joint closure, twin match, dock and sensor install, brake and egress. V0-U runs with no human inside the release zone. P0 exit is ACMS-G5A occupancy release; V0-U produces the ACMS-G5 artifact carried to P2, not an ACMS-G5 pass, and both houses remain unoccupied until ACMS-G5A. Stop if the joint exceeds 12 mm twice.
**P1 Street.** Five V1 houses at 132 m2 net, one crew, shared staging. Must prove repeatability, 1.35 m gallery passage, and 2.0 h/m2. Stop above 70% of conventional or 8% rework.
**P2 District plant.** 1,000 houses/year, CA-02 provisional passed; 12-month audit at ACMS-G7, 7.7% capital service. Stop if capital service exceeds 8% (8.3% at the high fleet bound), buffer starvation exceeds 5%, or the unsupervised V0 is not signed.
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
| K02 | 30-year multiple over floor | Whole-life ledger | P1-P4 | 19.3, falling |
| K03 | Human h/net m2 | Time study | P0-P4 | Section 10 |
| K04 | Interventions/100 tasks | Work-order log | P0-P4 | Section 10 |
| K05 | First-pass yield | NCR count | P0-P4 | 95% |
| K06 | Rework hours | Timesheet | P0-P4 | 2-8% holds P1; above 8% stops |
| K07 | Utilization | Machine telemetry | P1-P4 | 65% build, 70% plant |
| K08 | Build energy | Meter | P0-P4 | 58 kWh/m2 net; 6.2 MWh/house at 107 net, scaling with net area |
| K09 | Embodied carbon | Lot passport | P0-P4 | 1.08 t CO2e/m2 net; 115 t CO2e/house at 107 net, scaling with net area |
| K10 | Downtime | Health log | P1-P4 | 8 h/asset-year |
| K11 | Swap p95 | Orchestrator timestamps | P2-P4 | 15 min indoor |
| K12 | Evidence coverage | Hash-chain count | P0-P4 | 100% of tasks |

Machine-hour share is a diagnostic. Removed: autonomous share as governing, and targets without an instrument.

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
| Cost is a metric | Partly | Floor KPI; house at 4.02x, hard 3.16x, 88.4% at 30 years and 102.2% at 60 |
| Cheap at materials plus energy | Not met | 4.02x construction, hard 3.16x, 19.3x life |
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

Review dispositions: R1-01..12, R2-01..17, R3-01..16, R4-01..22 all in [review-resolution.md](review-resolution.md). Resolved conflicts: C-01..C-15 as v0, with C-03 extended to 60 years, C-06 replaced by the plank split, C-07 restated to 312/250/50, C-11 power schedule, C-12 post-closure tolerance, C-15 wall arithmetic. Open: egress, classification, coupler approval, insurer product, durability, crawler envelope, premium acceptance, third-party admission, finance.

## 22. Limitations

v1 is paper: no test data, site, supplier, quote, term sheet, or determination. The 206 hours, 0.75M fleet, 12% premium, 5 mm closure, shutter rating, and 60-year life are unproven. Fleet replacement, refits, major repairs, the cyber controls, and the telemetry chain are equally unproven. The economics worsened and still misses the brief: all-in is 88.4% of conventional over 30 years and 102.2% over 60; construction is 4.02x the floor and hard 3.16x. The biggest remaining blocker is the cost gap; no text closes it, CA-01..03 evidence is needed. V3-V4 remain sketches; BUNKER-01 is non-habitable. Next evidence is the P-1 bench and the P0 house pair, not prose.

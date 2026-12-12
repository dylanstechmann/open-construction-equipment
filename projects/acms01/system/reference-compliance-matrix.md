<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 reference compliance matrix

**Status:** AI-authored test of architecture v1 against the fixed brief, concept-only, R4 read-only review 2026-12-11. v1 is paper: no test data, site, quote or determination (v1 section 22). A row is MET only where v1 supplies a concrete, complete mechanism; a table of targets is PARTLY even when the target is good. Nothing here promotes evidence status.

Method: each brief bullet and each stage is paraphrased and tested against the v1 mechanism, then against the review record. A mechanism that exists but is unbuilt or leaves the requirement to a later gate is PARTLY. A requirement whose core is assigned to permanent human work or misses its own metric is NOT MET. Review IDs are cited where a finding remains live.

| Brief requirement (paraphrase) | v1 section | Status | Evidence or remaining gap | Closing evidence/gate |
|---|---|---|---|---|
| Complete buildings, not shells (L8, L35) | 4, 17 | NOT MET | S4B and completion definition exist; no building, and P0 is the first full sequence | P0 handover, ACMS-G4C |
| Closed loop across materials, build, systems, upkeep, repair (L9, L15) | 2, 4 | NOT MET | Six stages named; no end-to-end handoff exercised; last mile manual | P1-P2 chain, ACMS-G5 |
| Cost approaches bulk materials plus energy (L9, L35) | 12 | NOT MET | Construction 4.02x the floor, hard 3.16x; M1 missed by 38.01 points | P0 ledger, ACMS-G2 premium |
| Stays cheap for life (L9) | 12 | NOT MET | 30-year 88.01% of conventional and 19.21x floor; 60-year 101.88% and 30.01x (utility 77.26% at 30 years and 90.89% at 60); M1 misses are 38.01 and 51.88 owner, 27.26 and 40.89 utility; both above the goal | Whole-life ledger, K02 |
| Electrical, plumbing, HVAC integrated during build (L11) | 4, 8 | PARTLY | Cartridge families and bays install in sequence; nothing energized (R1-09, R2-12) | ACMS-G4B rig and AIC |
| Hands-on installation minimized (L12) | 5, 6, 10 | PARTLY | 20 kg modules, 40 kg insertion, PLr planning; energization, CAX and metrology operator stay human | P0 time study, K03 |
| Machine-access, non-destructive maintenance design (L13-14) | 3, 6, 9 | PARTLY | MSL, SAC classes, cassettes and waste cartridges; 5 mm closure and access unproven (R2-03) | P-1 metrology, ACMS-G2 |
| Maintenance, inspection and repair autonomous (L14, L25) | 5, 9 | NOT MET | Four trades stay human; fleet unbuilt; 0.9 recall only an ACMS-G7 target (R1-02, R1-09) | 12-month audit, ACMS-G7 |
| Full autonomy is the target for build and maintenance (L31) | 10, 17 | NOT MET | Supervised through P0-P1; one unsupervised house is required before P2 but unbuilt; ODD unsigned | Unsupervised V0, ACMS-G5 |
| Same class builds and maintains, or dedicated fleet (L14) | 9 | PARTLY | Dedicated fleet defined with N+1 and depot; separate from build machines, untested | ACMS-G7 fleet audit |
| Whole pipeline automated (L15) | 4, 17 | NOT MET | Concept chain only; public road, gate reception and hookup manual (R3-09) | P1-P2 |
| Quality not traded; mansion-like (L16) | 7 | PARTLY | Q12-Q21 benchmark, F1/F2/F3, DnT,w 45-50; no test assembly (R1-08); 132 m2 net is not mansion-scale, and the only 600 m2 V2 case is unbuilt (R1-10) | ACMS-G4A furnace, acoustics and durability lab |
| Real-world variability handled (L33) | 17 | PARTLY | Weather loss, shelter, named exclusions; one benign site, no urban case (R2-15) | P0-P1 weather log, ACMS-G6 |
| Scale house to bunker, apartments, larger (L34) | 2, 6, 17 | PARTLY | V0-V4 defined; V5 excluded; P2M, P3, P4 are sketches (R1-10) | P2M/P3/P4 gates |
| Cost is a success metric (L35) | 12, 18 | PARTLY | Floor KPI K01 and per-phase fall required; house still fails | P0 ledger, ACMS-G2 |
| Automating build but leaving human maintenance fails (L35) | 5 | NOT MET | Residual bound exists but visits and specialist hours remain by design | ACMS-G7 trade audit |
| S1 material production, little human labour (L18) | 4 | PARTLY | Quarry, kiln, EAF chain defined; kiln, potline, weld and mix specialists stay | ACMS-G1, CA-01 |
| S2 bulk storage for automated handling (L19) | 4, 13 | PARTLY | Silos, barn, AS/RS, FIFO; building-specific pods and spares not tracked | ACMS-G1, ACMS-G3 |
| S3 autonomous or automated transport (L20) | 4 | PARTLY | Rail and platoon intent; public-road and gate manual (R3-16) | ACMS-IF-029 return leg, ACMS-G3 |
| S4 structural fabrication (L22) | 6, 17 | PARTLY | 312 mm section, planks, gantry; coupons unbuilt; P0 stops at 12 mm (R2-09) | P-1 coupon, ACMS-G2 |
| S4 placement and integration of systems (L23) | 8 | PARTLY | Module taxonomy and test ports; panel assembly untested (R2-12) | ACMS-G4B type tests |
| S4 machine coordination, minimal intervention (L24) | 10 | PARTLY | Zone states, leases, evidence chain; no fleet, PLr unverified (R2-11) | ACMS-G5 PLr validation |
| S5 machine-sized routes and interfaces (L26) | 6, 9 | PARTLY | 1.35 m pinch, ACC-001..015, cartridge cells; no passage trial has run, and DD06 still said 900 mm (R2-07) | 100-passage trial, ACMS-G3 |
| S5 diagnose, access, repair, verify without demolition (L27) | 9, 10 | PARTLY | Task families and NDT layers; diagnosis untested (R3-11) | Seeded faults, ACMS-G7 |
| S5 recurring work scheduled and autonomous (L28) | 9 | PARTLY | 16 families and condition tiers; no fleet and no completed order | 12-week shakedown, ACMS-G7 |
| Maintenance designed with the build (L29) | 3, 6 | MET | Access-first rule; MSL precedes rooms; no asset without SAC class | ACMS-G2 access check |
| Evidence and accounting per task (L33) | 10, 18 | PARTLY | Hash chain, K03/K04 caps; nothing recorded yet | P0 K12 coverage |
| Separate from settlement-sim (L38) | 2 | MET | Boundary stated; Florida import marked `assumption` | ACMS-G6 review |

**Summary:** 2 MET, 18 PARTLY, 8 NOT MET of 28 rows. Count audit: 28 rows = 2+18+8; the three cost and autonomy rows carry the verdict. The eight NOT MET rows are the ones the brief makes decisive: complete buildings, closed loop, cost floor, life cost, full autonomy, autonomous maintenance, whole pipeline, and the human-maintenance failure test.

**Overall verdict: DOES NOT SERVE.** v1 is a serious interface-first architecture and the most honest artifact in the set. It still fails the brief on the two tests the brief makes central: cheapness and autonomous maintenance. The 132 m2 net house is 88.01 percent of conventional all-in, 4.02x the materials-plus-energy floor (hard 3.16x), 19.21x over life, and 101.88 percent of conventional at 60 years (v1 section 12), so housing is not "extremely inexpensive" and does not approach bulk materials plus energy. Four trades remain human, which the brief says is a miss (v1 section 5). Nothing is built. V3-V4 are sketches and their gate acceptance is TBD research scope, not released scope. A verdict of SERVES WITH MAJOR GAPS would be defensible only if the cost and residual rows were evidence rather than targets; they are not.

## Redefined or substituted criteria

**50 percent instead of materials plus energy.** v0 made 50 percent of conventional the governing test, which is a different and easier mark. v1 restores the floor multiple as KPI K01 and calls 50 percent milestone M1 (v1 sections 3, 12). The correction is real but the arithmetic worsened: 70.2 percent hard, 88.01 percent all-in, 19.21x life. "Approaches materials plus energy" is still untested; the closest honest statement is 4x the floor.

**Machine-hours instead of human-hours.** v0 reported autonomous share of machine-hours, which hid human work. v1 reports human hours per net m2 and interventions per 100 tasks with caps by phase (v1 section 10). That is the right denominator. The caps are still estimates and P0's 4.5 h/m2 allows a crew larger than the machine content.

**Served shell treated as a building.** v0 stopped at shell. v1 adds S4B, finish classes, clean, CAX, certificate of occupancy and handover, and says shell or systems alone never satisfy completion (v1 section 4). The defect is fixed on paper; the first test is a house that has never been built.

**Specialist residual.** v1 removes gas, makes refrigerant a swap plus signature and bounds non-structural visits to one per five years and eight specialist hours (v1 section 5). Only structural repair is called irreducible. The bound is a `target` and its exclusion is an `assumption` until ACMS-G7. The brief's "minimal human intervention" is narrowed, not met.

**US-only regulation.** The regulatory base is one Florida fiction plus short EU, UK and Japan notes (v1 section 2; DD07). v1 adds ACMS-G6 and a transplant determination before a second jurisdiction, and the V3 legal rerun at 600 m2. US-only is explicit, not solved; the brief's code variability is wider than one state.

**Benign site.** v1 names exclusions: slope above 15 percent, water table above 1.5 m, rock within 1 m, fill over 3 m, urban infill below 0.2 ha (v1 section 17). Excluded sites need a raft, geotech and site-specific ACMS-G3. The first evidence is therefore a greenfield case, and the brief's "real-world variability" is deferred to a site class that is not yet designed.

**Other substitutions.** "Full autonomy" becomes supervised through P0-P1 with one unsupervised house as the P2 precondition (v1 section 10); "mansion-scale bunker" becomes a non-habitable V3 at P4 with BG gates open; "apartments" become a P3 sketch with the core multiplier as the only stop.

## Limits of this matrix

This is a text test, not a physical one. A MET row means the mechanism is written, not that it works; the two MET rows are design rules. Several PARTLY rows could become NOT MET on test: the 12 mm joint, the 60-minute shutter, the 90-minute battery enclosure and the panel AIC are all unproven and each has a stop. Counts are of rows, not of importance; the three cost and autonomy rows that decide the verdict are single rows but carry the brief.

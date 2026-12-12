<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 gap audit v0

> **Errata 2026-12-11:** v0 audit kept as history. Its 54%/59%, 3.5x/11.7x, 120 m2 and 12 m2 values are superseded. Current v1: 1,150,920, 88.01%, 19.21x, construction 4.02x and hard 3.16x, 107 net/125 gross V0, V3 600 m2. The pre-correction v1 values (88.4%, 19.3x, 1,155,843) are historical only. See [cost-baseline-register.csv](cost-baseline-register.csv).

## 1. Status

AI-authored, concept-only, adversarial, unreviewed. Nothing here is validated or released. Audited at working tree `1c019a5`, branch `agy/acms01-wave1`, 2026-12-10. Sources: `BRIEF.md`, nine `deep-dives/*.md`, nine `goal-checks/DD*.md`, `README.md`, `reviews/README.md`, both templates, and the binding OCE/BUNKER constraints (`docs/system-architecture.md`, `docs/validation-and-release.md`, `docs/terminology.md`, `docs/autonomy.md`, `docs/fabrication-economics.md`, `projects/bunker01/requirements.md`). `system/architecture-v0.md` does not exist; only `system/README.md` was read there, so this audit is independent of synthesis. No author or integrator was consulted.

## 2. Method and severity

Each core brief requirement is quoted compactly and scored across the nine dives: `covered`, `partial`, `missing`, or `contradicted`. Evidence is a file and line. A requirement is `covered` only if a dive supplies a coherent method with its interfaces; a table of targets is `partial`.

Severity: `S1` blocker, `S2` major, `S3` moderate, `S4` minor. A blocker is a design choice or metric that makes the goal unreachable as stated, not merely an unproven number. Missing evidence is called missing; wrong design is called wrong. Phase-0 absence alone is not S1. Line numbers will drift.

## 3. Brief requirement matrix

| Brief requirement | Score | Evidence |
|---|---|---|
| Stage 1: mines and processing with little human labor (L18) | partial | DD03 automates face, haul, crush, storage, rail (L110-111, L140); kiln, potline, weld, geotech and mix specialists remain (L140). |
| Stage 2: large-scale bulk storage for automated handling (L19) | partial | Silos, barn and kit positions (DD03 L113, L121); building-specific pods and spares are not tracked (DD01 L101). |
| Stage 3: autonomous or highly automated long-haul transport (L20) | partial | Unit trains, platooned last mile (DD03 L114); public road and gate reception stay manual (DD04 L169). |
| Stage 4: autonomous machines complete the building (L21-24) | partial | Full sequence and fleet (DD04 L42-55, L190); build one is supervised with manual module hookup (L186, L237). |
| Stage 5: autonomous non-destructive maintenance (L25-29) | partial | Sixteen task families (DD06 L67-84); four trades stay human permanently (L164). |
| Complete buildings, not shells (L8, L35) | partial | No dive delivers a whole building; DD01 concedes incompleteness (L163) and replaces half of site labor (L120). |
| MEP integrated; hands-on minimized (L11-12) | partial | Module taxonomy and commissioning (DD05 L44-67, L142-157); gas excluded (L137), hookup human at first (DD04 L186). |
| Maintenance designed in; no walls opened, no trades (L13-14, L29) | partial | Reachability and SAC classes (DD02 L57, L108); SAC-3 human-supervised or crane (L108); DD06 depends on DD02 (L27). |
| Quality not traded; mansion-like (L16) | partial | Ceilings 2.70 m, reception 3.60 m, glazing 25-40% (DD02 L120); no finish, acoustic, fire or durability test. |
| Cost approaches materials plus energy and stays (L9, L35) | contradicted | Floor 32% of conventional hard; build 2.4x floor; all-in 8x floor (DD08 L135); house misses its own target (L119, L137). |
| Real-world variability (L33) | partial | Weather and tolerance handled (DD04 L141-158); DD02 L206 and DD05 L224 say Not met; site stays benign. |
| Scale to bunkers, apartments, larger structures (L34) | partial | Variant matrix to 5,000 m2 (DD02 L132-139); apartments TBD (L138) and untested (DD07 L187). |
| Whole pipeline automated (L15) | partial | Stage chains exist separately (DD03, DD04, DD06); no end-to-end handoff is exercised. |
| Same class builds and maintains, or dedicated fleet (L14) | partial | Separate fleet proposed (DD06 L47-56); no commonality, shared spares or shared control stack. |
| Settlement-sim boundary (L38) | partial | DD07 imports settlement-003 Florida fiction without marking the import (L22). |

No row is `covered`. Three core rows are effectively contradicted by the corpus's own numbers.

## 4. Drift findings

**DRIFT-01 (S2). The flagship build is human-supervised and no exit milestone is set.** DD04 keeps "human final module hookup until DD05 proves the connector" (L186), staffs 3-5 roles every shift (L161), and its goal check says "build one is human-supervised" (L237). Full autonomy is the target (L31). Correction: name the tasks, hours and test that move each stage to restricted autonomous.

**DRIFT-02 (S2). A near-site factory becomes the real automation site.** DD04 recommends a hybrid and builds cassettes, modules and cages in a 45-minute yard (L186); DD01 starts with a factory pod line (L112); DD03 adds a prefab hall (L115). Near-site is permitted (L21), but the site becomes assembly and the hard interfaces move to transport and hookup, which stay manual (L169). Correction: state the split by mass and automate the hookup.

**DRIFT-03 (S1). A shell-and-pod sequence is treated as the complete building.** DD01's PC-1 prints walls and sets pods, then hands roof, tie-in, commissioning and repair to people (L112-120); DD04's print stage is 52 of 206 machine-hours (L55). Shell-only misses the goal (L35). Correction: make MEP, finish, commissioning and repair first-class stages, and stop scoring wall printing as the headline.

**DRIFT-04 (S1). Cost success is redefined from "bulk materials plus energy" to 50% of conventional.** DD08 sets 50% all-in and 55% hard as the target (L37), computes a floor of 32% of conventional hard (L135), reaches 3.5x that floor in construction and 11.7x over life, then calls 54%/59% a near miss (L119, L137). "Approaches materials plus energy" is never tested. Correction: report multiples over that floor; 50% is a milestone, not the goal.

**DRIFT-05 (S1). Maintenance is left to specialist trades as settled design.** DD06 says refrigerant, gas, major electrical and structural repair "stay human" (L164); DD05 repeats it (L137); DD02 makes SAC-3 human-supervised (L108). A building maintainable only by human trades has missed the goal (L29). Correction: decide gas and refrigerant in or out, quantify specialist hours, and add brazing-free modular tasks.

**DRIFT-06 (S2). The house is silently fixed as a 150 m2 single-storey greenfield unit.** DD08 AS-01 (L23) and DD04 AS-01 (L26) assume it; DD02's V0 is 120 m2 (L134); DD03 assumes two storeys (L26). One storey minimizes print height, stairs and lifts and flatters cost and schedule. Correction: one geometry authority and a two-storey case before synthesis.

**DRIFT-07 (S2). The site is benign.** DD04 assumes a 0.4 ha pad (L26), screw piles (L29), one fenced cell (L190) and a 45-minute yard (L34); DD03 puts the quarry within 80 km (L30); DD09 assumes a private network (L34). No clay, rock, water table, slope, utility congestion or limited laydown case exists. Correction: an urban-infill and poor-soil case with named exclusions.

**DRIFT-08 (S2). Regulation is US-only and mostly one state.** DD07 fixes one state, AHJ and code edition (L26), analyses Florida (L64, L93, L101-103) and gives the EU, UK and Japan short notes (L107). Variability is not geography-bound (L33). Correction: keep US-first but publish transplant tests and excluded jurisdictions.

**DRIFT-09 (S2). Vendor claims and asking prices carry evidence they cannot bear.** DD04 says vendor figures are claims then cites twelve vendor homepages (L241-252); DD05 cites landing pages without editions (L229-243); DD02 has no URLs (L211). DD01's cost evidence is asking price (L39). Correction: an evidence grade per row.

**DRIFT-10 (S2). The bunker is 12 m2 for law and 600 m2 for design and cost.** DD07 sizes BUNKER-01 at 12 m2 and reasons about the 120 sq ft exemption (L60, L101); DD02's V3 is 600-1,000 m2 (L137) and DD08 prices 600 m2 (L24). The mansion bunker's permit, egress, fire and inspection path is not the one analysed. Correction: rerun DD07 against V3; keep 12 m2 as a first article.

**DRIFT-11 (S2). Quality is asserted by dimensional minimums, not performance.** DD02's quality generators are ceiling height, room depth and glazing (L120); DD01's evidence is resident complaints and one inspection record (L167); no STC/Rw, fire rating, finish class, joint tolerance or durability sample is set. DD02 accepts visible cartridge fronts and fasteners (L35). Correction: a mansion benchmark with measurable fabric, acoustic, fire and finish criteria.

**DRIFT-12 (S2). Build energy is assumed, not engineered.** DD04 assumes a 100 kVA feed and 300 kWh buffer (L34); DD08 prices 6.2 MWh site energy (L99) while DD03's embodied primary energy is 194-292 MWh per house (L100). No grid upgrade, charging peak or outage plan exists. Correction: an energy case per site class and the embodied/site split.

**DRIFT-13 (S2). Every autonomy level is a ceiling.** DD04 says "all are ceilings" (L74); DD06's 95% completion and 0.9 recall are targets (L38, L136); DD09's metrics are targets (L138). No dive states a demonstrated level. Correction: a demonstrated-versus-target column per task, seeded-fault trials and an intervention budget.

**DRIFT-14 (S3). Settlement-sim fiction is imported silently.** DD07 lists a settlement-003 "Rural Florida setting" (L22) without marking it an import across the protected boundary (L38). Correction: mark imports and retest Florida.

**DRIFT-15 (S3). The product becomes a utility subscription.** DD08's candidate is a utility-owned fabricator selling a 30-year service per m2/month (L201-203); the household captures the saving only through the utility or by buying before land capitalises (L176). That is a delivery model. Correction: price owner and utility paths from the same cost.

## 5. Missing work

Ranked, with the nearest partial coverage.

**S1. Apartment and large-structure specifics.** No unit plan, core, riser, egress, compartmentation, lift traffic or structural sequence for V4/V5. DD02 has a matrix row (L138), DD04 a three-storey shell (L28), and DD07 calls apartments untested (L187).

**S2. Embedded and urban sites.** No infill lot, shared boundary, crane oversail, utility congestion or limited laydown. DD04's layout is greenfield (L97-114).

**S2. Renovation and existing stock.** DD02 assumes greenfield only (L206); DD06 calls legacy buildings weak (L222). No survey, strip-out or phased occupancy.

**S2. Energy supply for the build.** Only the 100 kVA assumption (DD04 L34). No grid connection, transformer, distribution, peak management or site generation.

**S2. Commissioning authority.** DD05 has a rig and a human signature (L156-158); DD07 has AHJ gates (L52-54). No independent commissioning agent, retro-commissioning or seasonal verification.

**S3. Water and waste.** No potable/process separation, dust suppression, washout, sanitary or stormwater treatment. DD04 has waste bays (L102) and DD03 a return stream (L117).

**S3. Vertical transport.** DD02's lifts are 1,000 kg (L116); DD04's cassettes are 5.2 t (L31). No goods lift, fleet stair geometry or apartment lift traffic.

**S3. Spare-parts industrial base.** On-site spares (DD02 L90; DD06 L35) and a registry (DD01 L118) exist; no second-source, lead time, obsolescence or supplier qualification.

**S3. Machine production itself.** DD08 prices a machine set and factory (L27-30) but not who builds the robots, at what volume, or whether machine production must be automated to reach the cost.

**S3. Cybersecurity of inhabited buildings.** DD09 covers the site (L128) and DD06 the orchestrator (L203); no resident controls, access control, PV/inverter or patch-for-decades security, and no privacy model.

**S4. End-of-life.** DD03 has a reverse-material loop (L119) and DD06 a decommission line (L157); no demolition machine, take-back contract or recycling economics (DD08 counts zero credit, L34).

## 6. Cross-dive contradictions

Beyond the three already logged (gallery width, maintenance cost, design life), the working tree contains:

- **C-01 House storeys:** DD03 two (L26) vs DD04/DD08 one (L26, L23) vs DD02 120 m2 one (L134). DD08 wins until a two-storey case is priced; DD02 must set geometry.
- **C-02 Mansion storeys:** DD03 three (L26) vs DD04 two (L27) vs DD02 2+basement (L136). DD02 wins; storeys drive wall area, print hours and lifts.
- **C-03 Wall build-up:** DD03 0.30 m printed (L27) vs DD04 260 mm cavity (L30). DD04 wins: it matches the two-bead print; 300 mm overstates mass about 15%.
- **C-04 Floor cassette:** DD02 1.2 x 7.2 m at 250 kg (L88) vs DD04 3.0 x 4.5 m at 5.2 t (L31). DD04 wins for structure; DD02's 250 kg is a finish panel.
- **C-05 Plant module scale:** DD02 cartridges to 250 kg (L77-82) vs DD04 6 t modules (L32) vs DD05 20-40 kg modules (L29). DD05 wins for modules and DD02 for plant; DD04 duplicates DD05.
- **C-06 Hoist capacity:** DD02 has a 1,000 kg roof hoist and lifts (L116) vs 5.2 t cassettes and 6 t modules (DD04 L31-32). DD04 wins for build; post-build cassette service needs a 5.2 t path that DD02 lacks.
- **C-07 Apartment height:** DD04 three storeys (L28) vs DD02 4-8 (L138). DD02 wins; DD04's 900 m2 three-floor case is a different building.
- **C-08 Bunker size:** DD07 12 m2 (L60) vs DD02 600-1,000 m2 (L137) vs DD08 600 m2 (L24). DD02/DD08 win; DD07's legal analysis is void for V3 until rerun.
- **C-09 Rebar and steel:** DD03 9-16 t rebar and 3-6 t steel (L85-86) vs DD08 4.5 t and 1.5 t (L25). DD03 wins; DD08's material line is about half on reinforcement.
- **C-10 Tolerance:** DD04 stack 32 mm worst, 13.7 mm RSS, seal 12 mm (L134) vs DD09 20 mm 1 sigma in a released zone (L31) vs DD02 +/-10 mm structure (L30). DD04 wins; DD09's 20 mm cannot close a 5 mm coupler without local metrology.
- **C-11 Site power:** DD04 100 kVA site feed (L34) vs DD05 200 A house and 400 A mansion services (L32), about 48 and 144 kVA before machines. A combined load is missing; 100 kVA is undersized.
- **C-12 Service-area cost:** DD02 adds a 12% floor-area premium (L31) that appears in no DD08 line (L98-107). DD02 wins as input; DD08 must cost the extra area.
- **C-13 OCE base:** DD04 calls a 900 kg, 45 kWh machine the CTL-01 utility base (L64) while inherited CTL-01 is 500 kg and 30 kWh (L18). The OCE constraint wins; MC-02 must be rescaled or renamed.
- **C-14 Candidate architecture:** DD01's factory pod line (L112) vs DD02's in-building gallery cartridges (L63-68) vs DD04's 6 t modules (L32). DD02 wins; the others conform.
- **C-15 Geometry arithmetic:** DD04 claims 260 m2 of wall for a 150 m2 single-storey house (L55); the 50 m perimeter at 2.9 m gives 145 m2, so 115 m2 must be partitions or the print rate is overstated.

Logged but unresolved: gallery 900 mm (DD06 L92) vs 1.20 m pinch and 1.80 m design (DD02 L27); maintenance 8-15 USD/m2-yr (DD06 L142) vs about 37 (DD08 L110); design life 100-150 years (DD03 L29) vs 30 (DD06 L31; DD08 L34). A 60-100 year structure with a 30-year service and refit cycle is the plausible reconciliation.

## 7. Autonomy-realism test

Fractions are AI estimates from the cited staffing and task lists, not measured.

| Stage | Machine share of direct work | Human work that remains | Disclosed? |
|---|---:|---|---|
| 1 Material production | about 95% of bulk hours | Kiln refractory, potline chemistry, weld qualification, geotech, mix design, first article | Yes, DD03 L140 |
| 2 Bulk storage | about 95% | Inventory exceptions, quality holds, reclaim faults | Yes, same list |
| 3 Transport | about 90% corridor, 50% last mile | Public-road driving, gate reception, securement, recovery | Partly, DD04 L169 |
| 4 Site build | about 30-50% at build one; 65-75% at maturity | 3-5 full-shift roles, survey of record, lift direction, energization, final hookup, commissioning, AHJ | Qualitatively, DD04 L161/L186; no fraction |
| 5 Maintenance | about 85% of routine task count | Refrigerant, gas, major electrical, structural repair, E2 review | Qualitatively, DD06 L164; no hours |

The build stage is weakest. DD04's 206 machine-hours for a house (L55) sit against a 3-5 person crew for 14-20 days, roughly 420-1,000 human-hours, so humans may outnumber machine-hours at build one. No dive publishes that ratio. At maturity the corpus might reach about 70% direct work; it cannot evidence 90% outside bulk handling.

## 8. Cost-realism test

No path reaches "materials plus energy, and stays that way". DD08's own floor for the house is 53,700 USD materials plus 6,205 USD energy, 59,905 USD or 399 USD/m2 (L127-132). Practical construction is 209,471 USD, 3.5x the floor. The 30-year all-in is 702,776 USD, 11.7x. On the fuller floor including land and capital (87,810 USD), the multiples are 2.4x and 8.0x; DD08 states the 8x itself (L135). Finance (34.9%) and maintenance (13.6%) are most of the all-in (L79-88), so a cheaper build cannot converge on the floor over life. Even the softened target fails: the house is 54% all-in and 59% hard (L119, L137), and the "mansion-grade" case is a 150 m2 variant (L119), not a mansion.

Claims that depend on unproven autonomy: the 5,563 USD/yr maintenance line (L110) rests on AS-08's 85% autonomy (L30) and CA-03 (L197); at 60% autonomy the all-in rises to 66% (L151) and fails harder. The 100 machine-hours and 1.5M USD set (AS-05 L27; CA-02 L196) are untested. Fleet capital of 261 USD/house (L102) is implausibly small against DD06's fleet of two crawlers, a climber, a pipe crawler, two rail arms and a drone per 5,000 m2 (L39). Land at 46.9 USD/m2 (L32) is rural; land is 24% of the floor.

## 9. Quality and mansion test

The product is a well-considered contemporary house, not a mansion. V0 is 120 m2 (DD02 L134); the 150 m2 case is called mansion-grade (DD08 L119); ceilings are 2.70 m minimum with 3.60 m reception (DD02 L120); rooms are 4.5-6.5 m deep, modest at mansion scale; glazing is 25-40%. Durability is a 100-150 year material assumption (DD03 L29) with no test. The architecture optimizes for machine convenience where it conflicts with quality: galleries are planned first (DD02 L57), cartridge fronts stay visible (L35), fasteners move to the service side, and a 12% floor-area premium is accepted before it is costed (L31). The quality claim is a dimensional proxy. It needs a room schedule, finish class, STC/Rw, fire separation and visible-joint standard against a named mansion benchmark.

## 10. Ranked correction plan

`P` marks a prerequisite for the first physical demonstration.

1. (P, S1) Restore the materials-plus-energy metric and report every case as a multiple of the floor; DD08.
2. (P, S1) Publish a per-stage autonomy ledger with measured human hours and an exit test; integrator.
3. (P, S2) Rerun DD07 for the 600 m2 V3 bunker and a four-storey apartment; DD07.
4. (P, S2) Make DD02's variant matrix the single geometry authority; integrator.
5. (P, S2) Build one full-scale mock bay: 1,000 coupler cycles, gallery trial, timed cassette swap; DD02/05/06.
6. (S1) Rebuild maintenance cost bottom-up including fleet capex and specialist hours; DD06/08.
7. (S2) Design the apartment core, riser, egress and goods lift; DD02/04/07.
8. (S2) Add an urban-infill and a poor-soil case; DD04/09.
9. (S2) Add a renovation/existing-stock pathway; DD02/06.
10. (S2) Engineer build energy and the combined site/building load; DD04/05/08.
11. (S2) Define an independent commissioning authority and seasonal verification; DD05/07.
12. (S3) Add an evidence-grade register to every claim; all authors.

## 11. Verdict

**FAIL.** The corpus is a strong interface-first research pass, but it does not serve the brief as written. Its own cost model lands 3.5x above the materials-plus-energy construction floor and 11.7x over life, and the house misses even the softened 50% target. Maintenance is permanently assigned to four human trades, which the brief says is a miss. Apartments are untested, the bunker legal case is sized to 12 m2 while design and cost use 600 m2, and the flagship build is human-supervised with no autonomy milestone. Quality is asserted by dimensional minimums; no finish, acoustic, fire or durability benchmark exists. Every goal check says INTEGRATED WITH UNRESOLVED DRIFT and several record Not met on core requirements without blocking integration, so drift is normal. It can claim a research agenda, not that the brief is served.

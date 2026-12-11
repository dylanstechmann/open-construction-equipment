<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 07 - Regulation, inspection, and liability

> **Errata 2026-12-11:** Kept as the independent original. Architecture v1 and cost-ledger.csv supersede the values below. The 12 m2 legal basis is void for V3; a 600 m2 rerun is required before P4 under ACMS-G6. BUNKER-01 stays non-habitable. See architecture v1 sections 14.

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

Core question: by what evidence chain, and through which route, can autonomous construction and machine maintenance become acceptable to an authority having jurisdiction (AHJ), an insurer, and a buyer, where no adopted code names a machine as builder, inspector, or maintainer?

In scope: US permits, inspections, factory approval, liability, and the BUNKER-01 non-habitable enclosure; short EU, UK, and Japan notes. Out of scope: structural and machine design, contract drafting, code text.

Autonomy is not primarily a regulatory problem; evidence is. Codes tolerate machines as *means and methods*, never as a *signatory*. Each pathway below produces evidence stronger than a human walk and shortens human presence only where argued.

## 2. Inherited constraints

| Constraint | Source | Label |
|---|---|---|
| Full autonomy for build and maintenance; complete buildings with integrated services; cheapness as a metric | BRIEF | target |
| Concept-only; a citation is not a compliance claim | repo rules | constraint |
| The enclosure is non-habitable; no occupancy claim | BUNKER-01 | constraint |
| Every `BG-*` gate stays unresolved and human-signed | BUNKER-01 | constraint |
| Rural Florida setting in current fiction | settlement-003 | assumption |

## 3. Labeled assumptions

- `AS-01` (assumption): one state, one AHJ, one adopted code edition can be fixed for a pilot.
- `AS-02` (target): an AHJ accepts machine evidence only when a licensed person attests and stays identifiable.
- `AS-03` (assumption): remote-inspection precedent generalizes from F.S. 553.791(9) and ICC/MBI 1205's optional remote virtual inspection.
- `AS-04` (assumption): in-plant approval absorbs most module inspection, leaving foundations, connections, and services local.
- `AS-05` (assumption): an ISO 17757-style operational design domain plus safety case becomes the de facto machine artifact, though no code requires one.
- `AS-06` (target): a named operator of record and engineer stay employed at a cost that still undercuts hand trades.
- `AS-07` (assumption): electronic records and signatures are usable under 15 U.S.C. 7001 and state UETA enactments; seals remain state licensing law.
- `AS-08` (target): inspection effort per dwelling falls rather than stacking onto manual inspection.

## 4. Analysis

Three objects get confused in every autonomy argument: a **product** (module, machine), a **process** (site operations), and **professional judgment** (the sealed decision). US law regulates the product heavily, the process thinly, and the judgment through licensing. A credible pathway shifts burden from judgment to evidence without pretending judgment vanished.

### 4.1 Gate map

| ID | Gate (authority) | Evidence the system must generate | Human who signs |
|---|---|---|---|
| `DD07-GATE-001` | Zoning, setbacks, floodplain | survey model, elevations | surveyor |
| `DD07-GATE-002` | Grading, erosion, stormwater | cut/fill log, model | civil engineer |
| `DD07-GATE-003` | Utility locate clearance (811, owner) | ticket ID, dig log | competent excavator |
| `DD07-GATE-004` | Permit, plan review (building official) | draw set, revision index | design professional |
| `DD07-GATE-005` | Engineer of record, delegated design | calculations, interfaces | EOR (107.3.4, 107.3.4.1) |
| `DD07-GATE-006` | Special inspections (agency) | coverage log, NDT, 1704.3 statement | special inspector |
| `DD07-GATE-007` | Factory module approval (state, third party) | serial genealogy, station records | third-party inspector |
| `DD07-GATE-008` | Foundations, connections | torque, grout logs | inspector; EOR |
| `DD07-GATE-009` | Energy, accessibility | blower-door data, measured slopes | tester; inspector |
| `DD07-GATE-010` | Fire, life safety (marshal) | detection tests, egress | fire marshal |
| `DD07-GATE-011` | Electrical, interconnection | relay settings, tests | electrician; utility |
| `DD07-GATE-012` | Certificate of occupancy | punch list, as-built | building official (111.1-111.3) |
| `DD07-GATE-013` | Warranty, insurance (insurer) | process spec, loss history | underwriter |
| `DD07-GATE-014` | Structural repair (AHJ, insurer) | NDT, monitoring | LDP (ACI 562-25) |

### 4.2 What the gates demand

Permits attach to work, not to who performs it: IBC 105.1 requires one, and the 120 square foot (11 m2) accessory exemption in 105.2 is narrow. The BUNKER-01 envelope is 12 m2 internally, so exemption is unlikely; exempt work also needs no certificate of occupancy (111.1 exception), removing the document that later proves configuration.

Everything else repeats one demand: a named professional must see enough to seal. Special inspection is the sharpest case: not the official's inspection (IBC 110) but an owner-employed agency's inspection, defined in a statement by the professional in responsible charge. A Group U accessory dwelling is exempt (1704.2 exception 2), easing the bunker but not a dwelling.

Both precedents stop short of machines. Florida lets a fee owner hire a private provider, virtual inspection included (553.791(2), (9)), but bars it for threshold-building structural inspection (553.79(6)) and denies the threshold inspector surrogate status (553.79(5)(a)). ICC/MBI 1205 makes remote virtual inspection an AHJ option, camera run by the permit holder under live direction (1205 Section 301.2). Both are remote *human* inspection; neither grants a robot standing.

### 4.3 The factory/site seam

The HUD program is the mature model: design approval by a Design Approval Primary Inspection Agency, in-plant surveillance by an Inspection Primary Inspection Agency, agency-controlled labels, 33 state agencies sharing enforcement (24 CFR 3280, 3282). State modular programs generalize it: Pennsylvania requires an approved building system, a compliance assurance program, contracted inspection, an insignia, monthly transport inspection, and site inspection, while officials check foundations, utilities, and transport damage (12 Pa. Code 145.70, 145.72a; PA DCED). ICC/MBI 1200 and 1205 codify the division.

That seam is the whole problem. Factory approval certifies a product and a plant quality system up to the plant gate; below it, site work is means and methods, bounded only by special inspection. A fleet that excavates, sets modules, connects, and commissions is neither, and has no address in the division. An approved module also loses approval on field modification, so machine rework re-enters the AHJ process.

### 4.4 Can machines substitute?

Four layers, unequally mature. **Observation**: a robot walk with video is accepted where virtual inspection is permitted. **Measurement**: calibrated metrology substitutes wherever a method is numeric (leakage, radar cover depth, torque, plumb); nothing cares what held the probe. **Coverage**: robots beat the human minimum, but continuous inspection is a presence obligation, so full logging exceeds the coverage without satisfying the wording; the fix is drafting an equivalent method. **Judgment**: irreducible, because a seal is exposure, not measurement.

Robots replace the walk, much measurement, and the coverage, never the seal. A machine makes a reviewer better informed, not more authorized.

### 4.5 Where a licensed human must remain

The EOR and professional in responsible charge, because deferred-submittal review and the inspection statement are theirs. The special inspector, because the agency is what gets approved and employed (1704.2). The building official, sole issuer of a certificate of occupancy. The threshold inspector in Florida. The tester who signs IECC C408.2 and R402.4.1.2. The electrician and utility witness. The fire marshal. The professional inside ACI 562-25. The competent person, alone able to order removal from an excavation (OSHA 1926.651(k)). OSHA certifies nothing yet binds everything: untabulated protective systems need a registered engineer (1926.652(c)(4)), and the General Duty Clause reaches whoever runs the site.

### 4.6 Liability allocation and gaps

| ID | Party | Exposure | Instrument |
|---|---|---|---|
| `DD07-LIA-01` | Owner | premises, negligent selection | homeowner policy |
| `DD07-LIA-02` | Builder | warranty, repose, employer duty | CGL, builder's risk |
| `DD07-LIA-03` | Machine vendor | product liability, implied warranty | products liability |
| `DD07-LIA-04` | Software supplier | negligent service, regression | technology E&O |
| `DD07-LIA-05` | EOR, special inspector | negligence, seal | professional liability |
| `DD07-LIA-06` | Insurer, buyer | rescission, latent defect | endorsements |

Three problems sit underneath. Classification: a module sold as a chattel attracts UCC warranties, while the same module affixed is an improvement to real property; vendors argue the first. The economic loss rule pushes pure defect claims into contract, making the owner depend on warranty text. Timing: Florida runs four years from discovery but an outer seven from the certificate of occupancy for latent defects (F.S. 95.11(3)(b)), cut from ten in 2023, with a pre-suit notice-and-repair duty (F.S. 558.004). Seven years is short for a durable building.

Name the gaps: no filed endorsement for autonomous plant near people; "your work" exclusions; builder's risk excluding redone work; silent cyber; indemnity written for consultants; no long-tail defect product. The UK's Buildoffsite Property Assurance Scheme is the nearest analogue: lender-facing accreditation and a 60-year durability assessment of the system, not of one inspection.

### 4.7 Bunker occupancy triggers

The label does legal work. Kept apart:

**Non-habitable enclosure.** Group U or S-2. Exempt from special inspection as a residential accessory, exempt from Chapter 11 as a detached accessory (1103.2.3), free of habitable-space rules. Still needs permit, inspections, and a certificate of occupancy unless the 120 square foot exemption fits, and still needs egress, because a locked buried box with one ladder is an entrapment argument. Entry to maintain is not occupancy.

**Habitable conversion.** Habitable space is defined by activity, not finish (IRC R202). Escalation is cumulative: `DD07-OCC-01` routine entry, no change; `DD07-OCC-02` shift work inside, confined-space program and rescue, still not habitable; `DD07-OCC-03` a bed, so R303 light and ventilation, R305 ceiling height, R310 escape opening, R314 smoke, R315 carbon monoxide -- only a basement of 200 square feet or less used solely for mechanical equipment escapes R310; `DD07-OCC-04` cooking or sanitation, making it a dwelling unit with energy, water, sewer, fire separation; `DD07-OCC-05` any of these, a change of use needing a new certificate of occupancy (111.1). The trap is calling a space storage while people sleep in it.

### 4.8 Alternative jurisdictions

The EU splits the question correctly: buildings are national (Eurocodes, CPR 305/2011 with CE marking via harmonised standards or a European Assessment Document where none exists); machines are product law (2023/1230, applicable 2027); safety-function AI in an Annex I product is high-risk under AI Act 2024/1689 Article 6, the 2026 AI Omnibus moving those duties into the Machinery Regulation from 2028. The UK contributes the most reusable idea: the Building Safety Act 2022 golden thread, made concrete by regulation 31 of the 2023 Higher-Risk Buildings Procedures Regulations -- mandated electronic facility, recorded change authorship. Japan already runs pre-qualification: Article 6 confirmation, Article 6-4 relief for certified types, Article 7 inspection by designated bodies.

### 4.9 Regulatory blocker register

| ID | Blocker | What clears it |
|---|---|---|
| `DD07-BLOCK-001` | No US code names a machine as inspector | ordinance or IBC 104.11 alternative-method approval |
| `DD07-BLOCK-002` | Continuous inspection is presence-worded | statement defining equivalent automated coverage |
| `DD07-BLOCK-003` | No product standard for autonomous plant | ISO 17757 ODD, type examination |
| `DD07-BLOCK-004` | No legal person holds the permit for a service | licensed contractor of record |
| `DD07-BLOCK-005` | Machine connections lack approval | ICC-ES report or European Assessment Document |
| `DD07-BLOCK-006` | Factory approval lapses at the gate | ICC/MBI 1205 amendment or state rule |
| `DD07-BLOCK-007` | Occupancy hinges on a final visual | remote pre-final protocol, AHJ audit |
| `DD07-BLOCK-008` | Florida bars virtual threshold inspection | amendment to F.S. 553.79(6) |
| `DD07-BLOCK-009` | Utility witness assumes a human sequence | pre-approved test protocol |
| `DD07-BLOCK-010` | Insurer excludes autonomous plant | filed endorsement, disclosure |
| `DD07-BLOCK-011` | Habitability warranty attaches on first sale | system-certified warranty, BOPAS model |
| `DD07-BLOCK-012` | Logs not evidentiary | time-synced, hash-chained, signed spec |

## 5. Candidate design or process

One candidate: an **evidence chain on a four-stage admission ladder**, each stage with a defined artifact set and named signer, promoted only when the previous stage survives audit. It replaces the single final inspection with staged, sampled proof.

| ID | Artifact | Signer | Retain |
|---|---|---|---|
| `DD07-EV-001` | Control survey, datum | licensed surveyor | permanent |
| `DD07-EV-002` | As-built deviation model and revision index | EOR | life of structure |
| `DD07-EV-003` | Material lot, heat traceability | supplier, receiver | life of structure |
| `DD07-EV-004` | Machine log, time-synced, hashed | countersigned per shift | life of structure |
| `DD07-EV-005` | Metrology, test records, calibration IDs | operator, tester | 10 years |
| `DD07-EV-006` | Photo, video, sensor series with pose and time | reviewer | 10 years |
| `DD07-EV-007` | Nonconformance and rework record | disposition authority | life of structure |
| `DD07-EV-008` | Digital signature per artifact (ESIGN, UETA) | signer | per artifact |
| `DD07-EV-009` | Safety case and ODD | independent reviewer | life of system |
| `DD07-EV-010` | Commissioning functional results | agent, AHJ | 10 years |
| `DD07-EV-011` | Work order, post-repair verification | LDP if structural | life of structure |
| `DD07-EV-012` | Pre-approved coverage plan | building official | project life |
| `DD07-EV-013` | Audit against re-inspection | auditor | 10 years |

Retention sits above the seven-year outer bar.

- `DD07-STG-01` **Supervised automation, conventional permits.** Machines work, signatures stay human, the contractor is permit holder and employer, autonomy is means and methods, logs are exhibits. Nothing novel is requested.
- `DD07-STG-02` **Hybrid, third-party verification.** The machine process becomes a controlled specification on the WPS/PQR pattern inspectors know; an agency samples output; the AHJ approves the process and audits instead of judging units. Hooks: F.S. 553.791, 1205 for factory work, deferred submittal in the field.
- `DD07-STG-03` **Performance-based autonomous path.** IBC 104.11 approval resting on a pre-qualified system, project safety case, ODD, independent protective functions, and the `DD07-EV-012` plan in lieu of presence. Humans left: EOR, periodic audit, occupancy signature.
- `DD07-STG-04` **Maintenance-fleet acceptance.** Fleet work under a registered maintenance quality manual, ACI 562-25 for structural repair, monitoring as the standing record, periodic LDP review, AHJ registration plus audit, annual insurer certification.

Each stage is a distinct permit posture needing a fresh determination; none implies the next.

## 6. Interfaces and dependencies

- `DD07-IF-001` to DD09: log schema, trusted time, hash chain, evidence-grade ODD encoding.
- `DD07-IF-002` to DD05: commissioning order maps onto `DD07-EV-010`; `DD07-IF-003` to DD06: every action emits a work order, or stage 4 collapses.
- `DD07-IF-004` to DD02: interfaces inspectable without demolition, or `DD07-EV-002` goes stale.
- `DD07-IF-005` AHJ; `DD07-IF-006` utility; `DD07-IF-007` insurer; `DD07-IF-008` state program.
- `DD07-IF-009` `TBD`: whether a fleet can itself be an approved agency.

## 7. Failure modes and mitigations

| ID | Failure | Detection | Mitigation | Residual |
|---|---|---|---|---|
| `DD07-FM-01` | Logs tampered | chain break, clock skew | trusted time, append-only store | insider access |
| `DD07-FM-02` | Robot passes a defect | human audit sample | `DD07-EV-013` floor | rare classes |
| `DD07-FM-03` | NCR hidden | count mismatch | NCR visible to AHJ | soft pressure |
| `DD07-FM-04` | Seal on superseded revision | index mismatch | seal bound to hash | late issue |
| `DD07-FM-05` | Rejected at final | pre-final audit | early staged audit | schedule loss |
| `DD07-FM-06` | Insurer void for non-disclosure | coverage review | written disclosure | premium |
| `DD07-FM-07` | Repair changes load path | model divergence | triage rule, LDP sign-off | small changes |
| `DD07-FM-08` | Insignia on modified module | site audit | re-approval trigger | transport damage |
| `DD07-FM-09` | Fleet fails in service | monitoring gap | self-test, human fallback | downtime |

## 8. Open questions and TBDs

- `OQ-01` Will any AHJ issue a written 104.11 approval for a machine process? Evidence: one determination letter.
- `OQ-02` What sampling rate defends a remote final? Evidence: policy or pilot result.
- `OQ-03` Can an agency count machines as instruments under 1704.2? Evidence: accreditation scope.
- `OQ-04` Does a BOPAS-like US warranty exist? Evidence: filed wording.
- `OQ-05` `TBD`: insurance treatment of an owner who is also the vendor, and sensing cost against one visit.

## 9. Goal check

1. Complete buildings -- **Partly**. Covers permitting through occupancy and repair, but only one- and two-family dwellings plus an accessory enclosure; apartments untested.
2. Integrated systems -- **Partly**. Commissioning, interconnection, and energy testing yield evidence, but every signer stays human, so integration is proven, not achieved.
3. Autonomous, non-destructive maintenance -- **Partly**. Stage 4 gives a legal route and NDT a method, yet ACI 562-25 still needs a licensed professional and no insurer product exists.
4. Real-world variability -- **Partly**. The ladder absorbs AHJ variation by making each stage local, but no national rule exists, so variation is managed, not solved, and Florida may not transplant.
5. Cheap, mansion-like housing -- **Not met**. Shows the compliance path, not its price; evidence automation plausibly cuts inspection labour, but nothing shows the saving survives metrology, logging, and insurance load.

## 10. Sources

All accessed 2026-12-10. Pointers only; editions and local adoption need qualified review.

1. ICC, 2021 IBC 104.11, 105.1, 105.2, 107.3.4, 107.3.4.1, 111.1-111.3, 1103.2.3, 1704.2, 1704.3. https://codes.iccsafe.org/content/IBC2021P1
2. ICC, 2021 IRC R202, R310; 2021 IECC R402.4.1.2, C408.2; ICC/ANSI A117.1-2017. https://codes.iccsafe.org/content/IECC2021P2/chapter-4-re-energy-efficiency
3. ICC and MBI, ICC/MBI 1200-2021 and 1205-2021. https://www.iccsafe.org/about/periodicals-and-newsroom/international-code-council-and-modular-building-institute-release-new-standards-for-off-site-construction/
4. HUD, 24 CFR 3280, 3282; State Administrative Agencies. https://www.ecfr.gov/current/title-24/subtitle-B/chapter-XX/part-3282
5. Pennsylvania DCED; 12 Pa. Code 145.70, 145.72a. https://dced.pa.gov/housing-and-development/industrialized-and-modular-housing/
6. OSHA, 29 CFR 1926.651(k), 1926.652(c)(4). https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.651
7. Florida Statutes 553.79(5)-(6), 553.791, 558.004, 95.11(3)(b). http://www.leg.state.fl.us/statutes/
8. NFPA 101 Chapter 42; ACI CODE-562-25; ACI 228.2R-13; IEEE 1547-2018; UL 1741; NFPA 70 Article 705. https://www.concrete.org/store/productdetail.aspx?ItemID=562U25
9. Regulations (EU) 305/2011, 2023/1230, 2024/1689 Article 6 and Annex I; AI Omnibus (EU) 2026/1744. https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689
10. Building Safety Act 2022; Higher-Risk Buildings Procedures Regulations 2023 reg. 31; BOPAS scheme guidance. https://www.legislation.gov.uk/uksi/2023/909/regulation/31
11. Japan Building Standards Act Articles 6, 6-4, 7, 7-2. https://www.japaneselawtranslation.go.jp/en/laws/view/4024
12. 15 U.S.C. 7001; ISO 19650, ISO 23247, ISO 17757. https://uscode.house.gov/us/usc/t15/s7001/

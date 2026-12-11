<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 01 - State of the art and precedent

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

What is actually automated today in building construction and building maintenance, where have attempts failed or stalled, and what must ACMS-01 beat?

In scope: built and commercially offered construction, prefabrication, robotics, logistics and maintenance automation with public evidence, 2014-2026, plus the audited failure record. Out of scope: machine design detail, building-less prototypes and renderings.

## 2. Inherited constraints

| ID | Constraint | Label |
|---|---|---|
| IC-01 | Five stages connect: material production, bulk storage, transport, site automation, lifecycle maintenance. | target |
| IC-02 | Complete buildings; electrical, plumbing and HVAC integrated during build. | target |
| IC-03 | Maintenance is a fifth stage, with machine-sized routes and non-destructive access. | target |
| IC-04 | Real-world variability, codes, inspection and wear are handled, not assumed away. | target |
| IC-05 | Scale from houses to mansion-scale bunkers, apartments and larger structures; cheap mansion-like quality. | target |
| IC-06 | BUNKER-01 case is cut-and-cover reinforced concrete, non-habitable, human-gated, maintainable before concealment. | assumption/TBD |

Deleted as non-binding: OCE-CTL-01 mass, capacity and speed targets (machine-level) and BUNKER-01 CAD dimensions (visualization only).

## 3. Labeled assumptions

- AS-01: A precedent counts only if it touches a real building or real maintenance task. `assumption`
- AS-02: Published price per square foot is the best cost evidence and is not lifecycle cost. `assumption`
- AS-03: A 20-30% wall-cost reduction does not reach "bulk materials plus energy". `assumption`
- AS-04: MEP and finishing carry roughly 30-60% of hard cost and most residual human labor. `assumption` (S-40)
- AS-05: MEP-loaded service pods can be standardized across house and bunker scale. `assumption`, TBD.
- AS-06: Robot economics need sustained utilization above about 70%. `target`
- AS-07: Monitoring is not maintenance; autonomous repair needs actuators, access and spares. `assumption`

## 4. Analysis

### 4.1 What the evidence shows

Concrete printing is the most visible category and the narrowest: it prints walls only. ICON built 100 homes at Wolf Ranch from 2022 to 2025; foundations, roofs, MEP and finish stayed conventional. Asking prices averaged USD 224/sq ft against USD 258 locally (S-01). Residents report cracks, pipe failures and HVAC problems, and the city confirms some homes failed initial inspection (S-02). ICON cut about 25% of staff in January 2025 (S-03). COBOD counted 130 printed buildings worldwide at end-2022 and 85+ structures by 2024, vendor-defined (S-04, S-44). The whole market was about USD 116 million in 2025 (S-05).

WinSun's "10 houses in a day" was factory panels plus assembly; critics called the material brittle and services were drilled afterwards (S-06, S-07). Mighty Buildings raised about USD 150 million, then assigned for creditors in May 2025 with nothing left (S-08). Apis Cor printed two Habitat homes but reported no printed structures in FY2023-24; a California project collapsed over price (S-09, S-10).

Masonry automation reached commercial sale, then stalled. SAM100 laid 800-1,200 bricks a day, but needed an operator, a tender and two masons correcting twisted bricks; only 11 existed at about USD 400,000 each, and the line was discontinued (S-11, S-12). FBR's Hadrian X survives with 42 structures, nine code-compliant US homes and under 1% waste, but needs manual reinforcement and bond beams; its US joint-venture option lapsed (S-13, S-14).

Layout and earthwork show the opposite pattern: narrow, measurable, adopted. Dusty's FieldPrinter holds 1/16 in to model across 327+ deployments (S-15, S-16). Built Robotics cut manning 67% in an ARENA trial, with 2.5x weekly output reported, but hard ground forced pre-drilling and cracked fill that caused rework (S-17, S-18). Autonomous haulage is the largest success by volume - 300 Komatsu trucks, 4.8 billion tonnes, 15% utilization gain - inside a fenced mine, with one controller per 25 trucks and multi-billion-dollar capex (S-19, S-20).

Factories automate the panel, not the building. Autovol runs 63 robots but installs MEP manually with about 200 workers (S-21). Daiwa moves modules on AGVs through 17 stations at 45-minute takt, claiming 95% prefabrication (S-22). Boxabl made 779 units and delivered 293 by November 2025; Arizona revoked approval over installation issues and the firm reports going-concern doubt (S-23). Katerra lost about USD 3 billion and entered Chapter 11 in 2021 (S-24). UK modular lost Ilke and L&G's 3,000-home-capacity factory in 2023 (S-25, S-26).

Warehouses are the maturity benchmark and still not closed loops. Ocado runs 17,000 grid bots and 65 picking arms covering 40% of picks at Luton, with 1,400 staff; robot collisions and a battery fault caused two fires (S-27, S-28). Amazon has over one million robots and 1.5 million employees (S-29).

Maintenance automation is monitoring and cleaning, not repair. Ozmo cleans facades three times faster but is supervised from the roof (S-30). Apellix takes 100+ contact readings per hour (S-31). New York's buildings department found drones cannot replace close-up examination or probes, with no clear cost saving (S-32). KONE has 800,000 connected units and claims 40% fewer call-outs, but technicians attend (S-33). Full self-maintaining data centers are "many years away" (S-34). Buildings are under-maintained anyway: guidance is 2-4% of replacement value per year, and NASA has funded under 0.9% (S-35).

### 4.2 Comparison table

| ID | Program | Stage | Automated | Quality | Remaining human work | Outcome | Source |
|---|---|---|---|---|---|---|---|
| DD01-ITEM-001 | ICON Wolf Ranch | 100-home series | Wall extrusion only | Inspected; some failures; crack reports | Foundation, roof, MEP, finish, repair | USD 224 vs 258/sq ft asking; 25% staff cut | S-01 to S-03 |
| DD01-ITEM-002 | COBOD BOD2 / PERI | Commercial vendor | Multi-storey wall printing | CE machine; AC509/ESR route | 4-person crew, crane, rebar, MEP | 85+ structures; cost undisclosed | S-04, S-36, S-44 |
| DD01-ITEM-003 | WinSun | Weakly verified claims | Factory panel extrusion | Disputed; brittle | Assembly, service drilling | "10 houses/day" unconfirmed | S-06, S-07 |
| DD01-ITEM-004 | Apis Cor | Pilot | Walls | Awaiting occupancy | All other work | 2 Habitat homes; 0 printed FY2023-24 | S-09, S-10 |
| DD01-ITEM-005 | Mighty Buildings | Failed | Factory panel printing | Panels still marketed | All site work, MEP | ~USD 150M raised; assignment 2025 | S-08, S-37 |
| DD01-ITEM-006 | FBR Hadrian X | Commercial early | Block pick and place | Engineer-verified; <1% waste | Reinforcement, bond beams, corners | 42 structures; JV option lapsed | S-13, S-14 |
| DD01-ITEM-007 | SAM100 | Commercial, stopped | Brick pick, mortar, place | 1/4 in twist corrected by hand | Operator, tender, two masons | ~11 units at ~USD 400k; discontinued | S-11, S-12 |
| DD01-ITEM-008 | Dusty FieldPrinter | Commercial | Layout printing | 1/16 in to model | Control points, operator | 327+ deployments; 5-12x faster | S-15, S-16 |
| DD01-ITEM-009 | Built RPD35 | Commercial early | Pile pick and drive | Meets tracker tolerance | Loading, pre-drilling, fill | 67% manning cut; rework from fill | S-17, S-18 |
| DD01-ITEM-010 | Rio Tinto AHS | Mature, captive | Haulage, rail | Bulk only | Controllers, maintenance | 300 trucks; 4.8 Bt; 15% utilization | S-19, S-20 |
| DD01-ITEM-011 | Katerra | Failed | Panels, integration | Defects and overruns | Site trades | ~USD 3B lost; Chapter 11 | S-24 |
| DD01-ITEM-012 | Autovol | Commercial factory | Framing and sheathing | Factory QC; USD 120/sq ft project | MEP manual, finish, transport | 944 modules in 2024 | S-21 |
| DD01-ITEM-013 | Daiwa / Boxabl | Commercial factory / stalled | Takt line / box assembly | 95% prefab claim / approval revoked | Many manual stations / site install | 2,000 modules/yr / 779 made, 293 delivered | S-22, S-23 |
| DD01-ITEM-014 | Ocado | Mature analogue | Storage, 40% of picks | Accurate; misses damage | 1,400 staff, exceptions | 17,000 bots; two fires | S-27, S-28 |
| DD01-ITEM-015 | Skyline / Apellix / KONE | Commercial early | Cleaning, contact NDT, monitoring | 3x faster / 100+ readings/h / informational | Supervisors, pilots, technicians | One tower / niche service / 800k connected | S-30, S-31, S-33 |

### 4.3 Recurring failure patterns

- DD01-FP-01 Single-task islands. Every successful machine automates one trade and leaves a worse interface to the next; Autovol still installs MEP by hand (S-21).
- DD01-FP-02 Low utilization and thin pipeline. L&G built for 3,000 homes a year and never filled it; Katerra's factory economics never amortized (S-26, S-24).
- DD01-FP-03 Standardization mismatch. Boxabl needs state-by-state approval; the US Department of Defense code limits printed concrete to one or two storeys and low seismic categories (S-23, S-38).
- DD01-FP-04 Tolerance and inspection. Machines hold model tolerance while the model meets site reality badly. SAM twists bricks; NYC still requires probes drones cannot take (S-12, S-32).
- DD01-FP-05 Site variability. Hadrian needs manual rebar; the Pilbara robot needed pre-drilling, then cracked fill (S-14, S-43, S-18).
- DD01-FP-06 Capital and payback. A BOD2 needs a crane; the Autovol plant cost USD 104M; Kajima estimated eight buildings to repay one Japanese system (S-36, S-21, S-39).
- DD01-FP-07 Market timing. Katerra lost its lender, Veev its final round, Mighty its buyers in the rate shock (S-24, S-41, S-08).
- DD01-FP-08 New maintenance burdens. Robot fleets add battery-fire and collision risk, as Ocado found twice, and funding already runs below the 2-4% guideline (S-28, S-35).
- DD01-FP-09 Labor displaced, not eliminated. Dusty still needs a surveyor and operator; Ocado still has 1,400 staff (S-15, S-27).

### 4.4 Lessons for ACMS-01

1. Automate the most frequent, measurable interface first: layout, structural placement, then service routing.
2. Standardize connections, not whole buildings. Pod-to-structure and service-coupling geometry must be fixed before buying machines.
3. Make maintenance access structural: shafts, removable panels and robot routes belong in the first model.
4. Treat inspection as a subsystem with sensors and acceptance criteria, or every automated step inherits a manual inspection queue.
5. Optimize annual utilization, not peak speed.
6. Count and publish residual human hours; "automated" without that measure is marketing.

A machine-only building differs: fixed interfaces replace tolerance absorbed by trades, and sensor checks replace eye inspection. That is a different product, not a conventional building with robots added.

### 4.5 Gap map against the five stages

| Stage | Current best | Gap |
|---|---|---|
| DD01-GAP-1 Materials | Automated mines, drills, rail; batched concrete | No building-driven material spec; cement is the cost and carbon floor |
| DD01-GAP-2 Storage | Automated bulk terminals | Building-specific pods and spares are not tracked inventory |
| DD01-GAP-3 Transport | Captive haulage and rail | Public-road, last-mile and site reception remain manual |
| DD01-GAP-4 Site | Wall printing and single-task robots | No multi-machine coordination; MEP, finish, roof, commissioning manual |
| DD01-GAP-5 Maintenance | Monitoring, cleaning, measurement | No autonomous diagnosis, access, repair or verification |

No program closes the loop; the closest stop at the factory gate.

## 5. Candidate design or process

DD01-CAND "Precedent Composite PC-1": the strongest configuration the evidence supports, in one sequence.

- S1 Factory pod line: print or frame wet cores with MEP and finish on a takt line, after Autovol and Daiwa (AS-05). Replaces site MEP rough-in for dense rooms.
- S2 Site preparation and laser-tracked datum; slab conventional.
- S3 Structural shell by gantry printer or block layer from the machine model. Replaces the wall crew only.
- S4 Print every trade's layout and robot-drill overhead holes, after Dusty and Hilti (S-42). Removes layout and drilling trades.
- S5 Place pods by crane or gantry into a fixed, tolerance-zoned connection.
- S6 Conventional roof, envelope closure, MEP tie-in and commissioning with human exception crews.
- S7 Lifecycle layer: fixed sensors, rooftop BMU with cleaning head, periodic contact measurement, and a spares registry keyed to pod IDs.

PC-1 replaces trade sequencing with parallel factory and site streams. It does not replace roof, tie-in, commissioning, diagnosis or repair. Its automation share is perhaps half of site labor, an AI-authored estimate.

## 6. Interfaces and dependencies

| ID | Interface | Status |
|---|---|---|
| DD01-IF-01 | Building model to machine code, with revision identity | TBD |
| DD01-IF-02 | Shared survey datum and control points | TBD |
| DD01-IF-03 | Pod-to-structure connection and tolerance zone | TBD |
| DD01-IF-04 | Site power, water and air at robot stations | TBD |
| DD01-IF-05 | Maintenance route, BMU rail and pod removal envelope | TBD |
| DD01-IF-06 | Sensor, log and spare-part data schema | TBD |
| DD01-IF-07 | Human gate and recovery procedure per autonomous step | TBD |

Dependencies on product architecture, structure, MEP, cost and maintenance fleet are unresolved.

## 7. Failure modes and mitigations

| ID | Failure mode | Detection | Mitigation | Residual |
|---|---|---|---|---|
| DD01-FM-01 | Robot breakdown strands sequence | Telemetry, missed takt | Redundant unit, spares, manual fallback | Schedule loss |
| DD01-FM-02 | Tolerance stack at pod joint | Scan before closure | Tolerance zone, shims, mock-up | Seam rework |
| DD01-FM-03 | Code rejection | Pre-submission review | ESR route, early AHJ engagement | Jurisdiction variance |
| DD01-FM-04 | Battery fire in fleet | Thermal and gas sensors | Charging separation, suppression | Smoke damage |
| DD01-FM-05 | Sensor drift, alert fatigue | Calibration records, cross-checks | Two-level alarms, scheduled calibration | Missed defect |
| DD01-FM-06 | Robot cannot reach failed part | Reach study | Shafts, removable panels, manual port | Wall opening |
| DD01-FM-07 | Model drifts from as-built | Scan-to-model compare | As-built gate before each trade | Wrong holes |
| DD01-FM-08 | Spare pod obsolete | Registry age report | Form-fit-function spare, supply contract | Custom repair |
| DD01-FM-09 | Weather stops outdoor robots | Weather feed, derating | Shift plan, covers, indoor queue | Idle capital |

## 8. Open questions and TBDs

- OQ-01: Measured all-in cost per square metre, including mobilization and rework? Evidence: audited accounts.
- OQ-02: How much residual labor is MEP tie-in, and can pods absorb it? Evidence: time studies.
- OQ-03: Which service interfaces standardize across scales? Evidence: two-product mock-up.
- OQ-04: Can printed shells be inspected without probes? Evidence: NDT correlation trials.
- OQ-05: What utilization makes each machine class beat manual cost? Evidence: availability and cost data.
- OQ-06: Which jurisdictions accept the composite without variance? Evidence: written AHJ positions.
- OQ-07: What are the seismic and blast limits of printed walls? Evidence: shake-table and blast tests.
- OQ-08: Who signs off a maintenance robot's work? Evidence: liability model.

## 9. Goal check

1. Complete buildings: Not met. The best precedent prints walls; every cited program needs conventional trades.
2. Systems integrated during build: Partly. Factory pods integrate MEP; site MEP, roof and commissioning stay manual.
3. Maintenance autonomous and non-destructive: Not met. Cleaning and monitoring are automated; diagnosis and repair are human.
4. Real-world variability: Not met. Every program narrows the site to suit the machine; the Pilbara trial re-sequenced and still reworked.
5. Cheap, mansion-like outcome: Partly. A roughly 13% asking-price gap is real but not an order of magnitude, and quality complaints exist.

Verdict: the state of the art is strong single-task machines and weak interfaces. ACMS-01 must be judged on the interfaces.

## 10. Sources (all accessed 2026-12-10)

- S-01: Spectrum News, 3D-printed community, 2025-07-08. https://spectrumlocalnews.com/tx/austin/news/2025/07/03/3d-printed-community
- S-02: Reporting Texas, resident experience. https://www.reportingtexas.com/climate-conscious-texans-are-buying-3d-printed-homes-commercial-developers-are-next/
- S-03: TechCrunch, ICON layoffs, 2025-01-09. https://techcrunch.com/2025/01/09/icon-a-builder-of-3d-printed-homes-last-valued-around-2-billion-cuts-about-25-of-staff/
- S-04: COBOD, Annual Report 2022. https://cobod.com/wp-content/uploads/2023/06/cobod-a4-brochure-annual-report-2022-online-version.pdf
- S-05: Global Market Insights, construction 3D printing market 2026. https://www.gminsights.com/industry-analysis/3d-printing-in-construction-market
- S-06: 3DPrint.com, WinSun claims, 2015-04-16. https://3dprint.com/57764/winsun-3d-print-fake/
- S-07: Wu et al., Automation in Construction, 2016. https://doi.org/10.1016/j.autcon.2016.04.005
- S-08: MB (ABC), Notice of Assignment, 2025-06-19. https://media.hometeamsonline.com/photos/htosports/ROCKCREEKFA/MB_(ABC)_LLC_Notice.pdf
- S-09: Apis Cor, SEC FY2024 annual report. https://www.sec.gov/Archives/edgar/data/1885037/000121465925006719/partii.htm
- S-10: Noozhawk, halted 3D-printed home, 2025-11-28. https://www.noozhawk.com/housing-trust-fund-halts-building-of-3d-printed-affordable-home-in-goleta/
- S-11: MIT Technology Review, SAM, 2015-09-02. https://www.technologyreview.com/2015/09/02/10587/robots-lay-three-times-as-many-bricks-as-construction-workers/
- S-12: Construction Executive, robotic masonry, 2019-04-20. https://constructionexec.com/article/robotic-masonry/
- S-13: FBR, US Demonstration completion, 2024-12-23. https://www.fbr.com.au/view/news-articles/20241223075813
- S-14: FBR, Annual Report 2025. https://investors.fbr.com.au/announcements/Q5QZnD-fbr-annual-report-2025
- S-15: Dusty, FieldPrinter specs. https://support.dustyrobotics.com/hc/en-us/articles/52682349645851-FieldPrinter-Specs
- S-16: Robots in Construction, FieldPrinter registry. https://www.robotsinconstruction.com/robots/dusty-fieldprinter/
- S-17: ARENA, Built Robotics lessons report 2, 2025-07. https://arena.gov.au/assets/2025/07/Built-Robotics-Australian-Robotic-Piling-Deployment-for-Large-Scale-Solar-Lesson-Learnt-Report-2.pdf
- S-18: ENR, Blattner autonomous piling, 2025-09-10. https://www.enr.com/articles/61329-blattner-picks-autonomous-pile-drivers-from-built-robotics-for-solar-projects
- S-19: Komatsu, 300th AHS delivery, 2024-08-11. https://www.komatsu.com/en-au/newsroom/2024/komatsu-and-rio-tinto-celebrate-300th-ahs-delivery
- S-20: BBC, driverless mine trucks, 2024-11-08. https://www.bbc.com/news/articles/cgej7gzg8l0o
- S-21: Building Design + Construction, Autovol, 2022-03-31. https://www.bdcnetwork.com/building-sector-reports/modular-building/article/55145854/rick-murdocks-dream-multifamily-housing-factory
- S-22: Daiwa House Modular Europe, factory opening, 2024-05-16. https://www.daiwahousemodular.eu/nieuws/hugo-de-jonge-opent-nieuwe-woningfabriek-daiwa-house-modular-factory/
- S-23: Boxabl, Form 10-Q Q3 2025. https://ebs.publicnow.com/view/A72EDEE93DC651DA3B1E51E5924E313A751563F6
- S-24: Architect Magazine, Katerra legacy, 2021-06-18. https://www.architectmagazine.com/technology/katerras-2-billion-legacy_o/
- S-25: Construction News, Ilke administration, 2023-06-30. https://www.constructionnews.co.uk/financial/administrations/ilke-homes-enters-administration-with-around-1000-staff-facing-axe-30-06-2023/
- S-26: Sky News, L&G factory closure, 2023-05-04. https://news.sky.com/story/l-g-shuts-modular-housing-factory-with-loss-of-450-jobs-12872759
- S-27: Ocado Group, FY2024 results. https://www.ocadogroup.com/investors/results-and-presentations/full-year-results-2024
- S-28: BBC, Ocado robot fire, 2021. https://www.bbc.com/news/business-57883332
- S-29: Ars Technica, Amazon robots, 2026-10. https://arstechnica.com/ai/2026/10/inside-amazons-robotic-arms-race-and-what-it-means-for-the-future-of-human-work/
- S-30: Durst Organization, Ozmo deployment, 2024-08-28. https://www.durst.org/news_items/5821
- S-31: Apellix, NDT drone. https://www.apellix.com/products/ndt/
- S-32: NYC Department of Buildings, Local Law 102 drone study. https://www.nyc.gov/assets/buildings/pdf/LL102of2020-DroneReport.pdf
- S-33: KONE and AWS, 2021-12-09. https://www.kone.com/global/en/newsroom/releases/2021/kone-works-with-aws-to-boost-the-power-and-scale-of-its-digital-services-for-smart-buildings-2021-12-09.html
- S-34: Hong et al., HotNets 2024. https://dl.acm.org/doi/10.1145/3696348.3696872
- S-35: APPA, deferred maintenance. https://www.appa.org/deferred-capital-renewal-and-deferred-maintenance
- S-36: COBOD, BOD2 page. https://cobod.com/technology/3d-construction-printers/bod2/
- S-37: Real World Wire, Mighty Buildings, December 2025. https://realworldwire.com/case/mighty-buildings-assignment-no-distribution/
- S-38: US DoD building code 2024, Chapter 19, via UpCodes. https://up.codes/viewer/department-of-defense/ibc-2024/chapter/19/concrete
- S-39: Construction Physics, Japan's skyscraper factories, 2021-11-04. https://www.construction-physics.com/p/japans-skyscraper-factories
- S-40: AEC Associates, MEP cost share. https://theaecassociates.com/blog/mechanical-electrical-plumbing-systems-commercial-buildings-design-cost/
- S-41: AP News, Veev shutdown, 2023-11-27. https://apnews.com/article/modular-homes-homebuilders-new-home-construction-c28ade759b710fe8e0d06d3b4171adc5
- S-42: Hilti, Jaibot release, 2020-10-28. https://www.hilti.group/content/hilti/CP/XX/en/company/media-relations/media-releases/Jaibot.html
- S-43: Construction Physics, robotic bricklayers, 2021-07-29. https://www.construction-physics.com/p/where-are-the-robotic-bricklayers
- S-44: COBOD, Annual Report 2024. https://cdnc.heyzine.com/files/uploaded/v3/2300f9f365347617c3dcba76323ed7e422b0a3a2.pdf

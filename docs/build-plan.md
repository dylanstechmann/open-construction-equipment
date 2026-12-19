<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Material to mansion and shipbuilding

[Open the offline planner](build-plan.html) · [Excavator study](../hardware/exc01/README.md) · [Equipment catalog](../hardware/catalog/equipment-database.json)

**AI-assisted hobby study. All physical work remains blocked.** Each scenario asks which equipment, inputs, inspections and interfaces a project would need. The models produce dependency graphs and arithmetic comparisons. No one has reviewed these routes for a real site or ship. No model authorizes mining, fabrication, excavation, autonomous control, occupation, launch or operation.

## Start with the task

Open `docs/build-plan.html` locally. The page works offline. Pick a project and select a work package. **Depends on** traces upstream materials and design work. **Feeds into** shows direct consumers. **Exclude** highlights every dependent task. Use **All phases** to browse the entire route. The initial bunker selection opens at excavation. The tables below the task list consolidate fabrication effort, make-or-buy decisions, stock and tooling for catalog concepts.

| Project | First equipment questions | What the model keeps open |
|---|---|---|
| BUNKER-01 | Can the excavator reach? Can the hauler and compactor serve the material flow? Where are shoring, water control and independent monitoring? | Non-habitable utility enclosure only. All 15 BG reviews unresolved |
| Multistory mansion | What survey, subsurface investigation, lifting and settlement monitoring equipment is needed before adding loads? | Ground voids, foundation choice, temporary works, design loads, fire and occupancy review |
| Steel superyacht | Can the yard handle formed plate, pre-outfitted blocks and bespoke interiors? | Block handling, stability, machinery, flag, class, trials and service classification |
| Cruise ship | Can the yard erect blocks and integrate repeated cabin modules, services and fire divisions? | Passenger safety, escape, subdivision, surveys and commissioning |

## Reproduce a scenario

From a source checkout, substitute `PYTHONPATH=src python3 -m open_construction_equipment` for `oce`. Every successful calculation writes `builds/build-plan/<project>/result.json` by default. Use `--output-dir` to keep separate runs. The `--json` option prints the same bytes. The command works from an installed wheel. The interactive page is a separate source artifact.

```sh
oce build-plan --project bunker
oce build-plan --earthworks --haulers 3 --missing-receipt 5 --output-dir builds/earthworks-hold
oce build-plan --project bunker --haulers 2 --repeats 10 --output-dir builds/two-haulers --json
oce build-plan --project mansion --storeys 5 --site-case B --without MONITOR --json
oce build-plan --project yacht --steel scrap --control legacy --json
oce build-plan --project cruise --without GANTRY --without CABIN --json
```

The CLI accepts multiple exclusions. The page compares a single missing system at a time using the precomputed dependency sets. A removed machine still belongs in the **required** kit. An outage cannot make a build cheaper by deleting a necessary item. An unrelated or unknown machine ID fails the CLI. Input errors return status 2 before a new report is written. Success means the calculation completed. Every task retains `physicalStartAllowed=false`.

### Read a result

- `tasks` are in dependency order. Each `needs` entry names a producer of a material, subassembly or review input. List order alone imposes no dependency. `directGaps` records specific conflicts and exclusions. `includingUpstreamGaps` propagates them without duplication. Even an empty list leaves human review unresolved.
- `equipment` maps each ID to its tasks, engineering need and `affectedIfAbsent` set. This set includes direct users and downstream dependants. A long dependency chain indicates where to investigate an alternative. It says nothing about probability of failure or elapsed time.
- `kit.selections` lists the unit concepts from the catalog. Each entry preserves its own component roles and fabrication stages. `kit.parts`, `kit.materials` and `kit.tools` cover the equipment itself. The project consumes different materials. A ship block, for instance, has no mass inferred from the steel in the shop carrier.
- `external_required` identifies a missing supplier or specialist capability in this study. No provider, specification or quote has been selected. The [fleet register](../projects/bunker01/construction/fleet-register.csv) remains authoritative for BF roles. `details.fleet` retains its availability and gaps.
- `--control native` favors machine control for explicitly modeled interfaces. `--control legacy` leaves those machines alone except for the parts carousel, where a digital humanoid could operate a guarded console. With `--without HUM-01` that role returns to a specialist. `--control manual` assigns every primary role to a specialist. Machine and humanoid counts measure proposed task roles only. They include unavailable resources, do not estimate hours and do not count as validated automation.
- `feedbackConcept` names observations and events that would require a hold. These are requirements for future simulation. The humanoid cannot take over excavation, operate a crane, accept work, bypass an interlock or automatically restart a faulted machine. The original BUNKER-01 [robot interface notes](../projects/bunker01/construction/robot-interface-register.csv) remain visible as optional support alongside human leads.

## Material and fabrication routes

| Input | Sourcing and conversion | Design and acceptance information |
|---|---|---|
| Ore or recycled steel | Mine and concentrate ore, then model ironmaking with purchased reductant, or start with sorted scrap. A mill casts and rolls stock for shipment. | Heat identity, grades, chemistry, receiving records and product form |
| Land structure | Quarried sand and aggregate, cement from limestone and clay, tested water and bent reinforcing bar feed the concrete supply and reinforcement branches. | Mix qualification, reinforcement schedules, temporary works review, placement and curing records |
| Building frame and envelope | Shop fixtures support frame packages. A crane, connection tools and survey instruments serve each level. Glazing and roof systems arrive from specialist suppliers. | Connections, load paths, weather seals, movement measurements, fire and life safety |
| Ship hull | Plate handling, nesting, cutting and forming feed panel assembly, joint examination, block assembly, coating, transport and dock erection. | Plate identity, joint records, distortion, module weights, lift points, closure and watertightness |
| Services and fit-out | Purchased power, pipe, ventilation and fire systems feed shop kitting and module delivery. Yacht joinery and cruise cabin lines use separate fixtures. | Traceable interfaces, weight control, accessibility, commissioning and emergency acceptance |

The routes simplify many suppliers into a single work package. The ore and scrap options select a dominant feedstock. They do not predict mill yield, alloy inputs, energy or material substitution. A concrete supply branch identifies dependencies without fixing delivery timing or a mix. The [World Steel Association process diagram](https://worldsteel.org/about-steel/steelmaking-process/) and [American Cement Association process overview](https://www.cement.org/cement-concrete/how-cement-is-made/) inform these material families.

`--steel-flow FILE` adds a [mass and receipt ledger](steel-flow.md) using caller-supplied synthetic recoveries and freight capacity. It compares both ore and scrap feed for distinct product orders. Use it with `--block-plan` for ship projects to link the steel receipts to yard readiness. [Inspect example deliveries offline](build-plan.html#steel-receipts).

`--concrete-flow FILE` adds a separate [stock and placement replay](concrete-flow.md) for land projects. It accounts for ingredient withdrawals, mixer journeys and arrival, placement and later review receipts. Known equipment gaps and a short linked rebar order can hold batching before the first load. [Compare mixers and receipts offline](build-plan.html#concrete-work).

## Bunker equipment and quantities

The planner imports the canonical [BUNKER-01 model](bunker-planning.md), work packages, gate evidence dependencies and fleet. It adds supply branches and links backfill to the spoil-handling study. It leaves the original schedule and energy ledgers unchanged. The independent protection and power systems required by the register remain in the task list.

| Package | Main machine study | Supporting capability |
|---|---|---|
| BW-003 to BW-006 | Survey rover, geophysical instruments, bore rig and laboratory | Official utility locates, groundwater, independent survey control and engineering |
| BW-007 | OCE-CTL-01 for staging | Temporary power, charging, exclusion and protection |
| BW-008 | OCE-EXC-01 excavator | Shoring plant, water control, movement monitoring and competent supervision |
| BW-009 | OCE-HAUL-01 site hauler | Loader assistance, characterization and lawful disposition |
| BW-010 to BW-015 | Rebar cell, forms, crane, batcher concept, external pump and sealing equipment | Foundation, lift, placement, curing, drainage and waterproofing reviews |
| BW-016 | OCE-COMP-01 compactor | Hauler, staging, monitoring and specialist acceptance |
| BW-017 to BW-022 | Service modules, commissioning instruments and survey control | Qualified trades, inspections and final limited-use review |

The synthetic model gives 109.5 m³ in place, 136.875 m³ loose spoil and 57.0375 m³ nominal compacted backfill. These volumes have different bases. The 57.65625 m³ excess loose quantity has no approved destination. Optional `--loose-density-kg-m3` estimates a payload-only lower bound by taking the ceiling of all loose spoil volume times the supplied synthetic density divided by the 1,500 kg placeholder payload. It assumes one movement of every loose unit. With density omitted, this lower bound stays unknown.

[Compare excavation fleets](build-plan.html#earthworks) or add `--earthworks levelled` or `--earthworks heaped` for a separate [load and haul simulation](earthworks.md). This uses published skip sizes and a default loose density of 1,400 kg/m³. It compares one excavator serving multiple haulers, keeps potential backfill separate from excess spoil, and holds the ledger on a missing receipt. Select a bar to change kit quantities and costs. The CLI also accepts a synthetic shuttle duration and a choice of which receipt to lose. Real geometry, routes, soil properties, endurance and disposal remain unresolved.

Add `--mission-case FILE` to replay the excavator, hauler and receiving-area acknowledgements on that schedule. The [mission panel](build-plan.html#earthwork-mission) distinguishes an accepted deposit from a confirmed empty return. A hold keeps unresolved assignments in place and stops the connected concrete replay before batching. The [mission guide](earthwork-mission.md) gives inputs and evidence requirements.

Gross concrete volume times catalog MAT-CONCRETE-RC density gives a 42,390 kg mass proxy. It does not establish a mix, reinforcement schedule or order quantity. The [excavator study](../hardware/exc01/README.md) explains the 1.15 m depth deficit and the single-charge comparisons. The latter use fleet-level selected energy allowances and appear once at first use. Unknown power demand or pack coverage stays null. Two catalog haulers have more combined nominal energy than the modeled hauling allowance under ideal sharing. No actual operating schedule or charging solution follows.

The [excavator comparison](excavator.md) adds a far-corner reach diagram and four single-charge projections. Supply a synthetic working-range chart with `--excavator-case FILE` alongside `--earthworks` to test both frontages, intermediate radii and the lift to the receiving height.

Use `--arm-cycle FILE` for a [synthetic boom, stick and bucket sweep](excavator-cycle.md) in the modeled cut and around the receiver. A failure holds BW-008 and the downstream concrete example. Combine it with `--mission-case` to check the work revision and hold the simulated fleet before its first assignment.

Add `--arm-load-case FILE` alongside `--arm-cycle` and `--earthworks` for a [gravity-only cylinder and track load screen](excavator-load.md). It derives payload from each pass on the selected schedule and binds load evidence to the arm cycle. A hold blocks the connected excavation mission and concrete example.

Add `--temporary-works FILE` with a mission case for the [staged bunker replay](temporary-works.md). It adds support and groundwater checks, discharge records and a water balance through a duty or power failure. [Compare the staged cases offline](build-plan.html#temporary-works).

With staged earthworks, add `--earthwork-costs FILE` for the [purchase and rental comparison](earthwork-costs.md). It tests candidate hauler counts against the same full work and prices only completed, eligible runs. [Open the offline comparison](build-plan.html#earthwork-costs).

Add `--backfill-case FILE` with the staged mission and concrete case for the [backfill replay](backfill.md). It links screened spoil, supplemental fill, cure and barrier records to compactor coverage and independent field tests. [Inspect the offline backfill comparison](build-plan.html#backfill).

## Ground and per-storey review

Without a site case, ground is unknown. `--site-case A`, `B` and `C` reuse the existing [anonymous geohazard examples](geohazard-rural.md) as independent sensitivity cases. Their BUNKER-01 screening decisions are context only for the mansion. They cannot establish its permit classification. A has low modeled karst indicators. B highlights shallow karst, groundwater and movement concerns. C demonstrates rejection on a separate access or setback constraint. No case rules out sinkholes. Construction loads and altered drainage can matter, as described in the [USGS sinkhole overview](https://www.usgs.gov/water-science-school/science/sinkholes?qt-science_center_objects=0). The [FHWA geotechnical discussion](https://www.fhwa.dot.gov/engineering/geotech/pubs/hif18031.pdf#page=39) illustrates why geophysical observations need corroboration. Its transportation scope supplies no building criteria.

`--storeys` accepts 2 to 100, with three illustrative levels by default. Each level has a new movement and connection review before the next. An optional `--foundation FILE` accepts exactly these JSON fields.

| Field | Required synthetic input |
|---|---|
| `synthetic` | Boolean true |
| `baseLoad_kN`, `contactArea_m2` | Positive base force and comparison area |
| `pressureLimit_kPa`, `settlementLimit_mm`, `differenceLimit_mm` | Positive caller-supplied comparison values |
| `levels` | One object per storey with positive `addedLoad_kN` and nonnegative `settlement_mm` and `difference_mm` magnitudes for that stage |

Mean pressure equals cumulative vertical force divided by the fixed area. Each stage compares pressure, supplied total settlement and supplied differential movement independently. The program does not predict settlement or subsurface cavities. An exceedance also flags the upstream design study. Equality still requires review. There is no bearing-capacity, eccentricity, lateral-load, soil-structure or foundation design model.

The [mansion monitoring replay](mansion-ground.md) checks working evidence separately. Run `oce build-plan --project mansion --site-case A --ground-case examples/mansion/synthetic-ground.json` to evaluate investigation results and compare repeated survey marks, reference and groundwater readings. The first unresolved hold latches and propagates through the work graph. [Open the offline example](build-plan.html#ground-monitor).

With `--frame-shop FILE`, the [mansion frame study](frame-shop.md) links `PROFILE` receipts to stock cuts and each storey's delivery, connection and movement checks. [Compare the saw and downstream holds offline](build-plan.html#frame-shop).

## Shipyard equipment comparison

The superyacht uses the published 100 m length and 13.60 m beam of [Feadship Project 824](https://feadship.nl/press/feadship-project-824-emerges-from-the-facility-at-kaag) for scale. The cruise case uses 345.4 m and 42 m from [MEYER WERFT’s Carnival Jubilee handover](https://www.meyerwerft.de/en/press/press_detail/meyer_werft_hands_over_cruise_ship_carnival_jubilee). These references provide two dimensions only. The project models do not reproduce those ships or their fabrication plans.

Optional `--yard FILE` accepts a JSON object with `synthetic` set to true and exactly six positive numerical fields. `netDockLength_m` and `netDockWidth_m` represent the comparison space after any caller deductions. The transporter comparison subtracts `outfittedBlock_kg` from `transporterLimit_kg`. The gantry comparison subtracts both that mass and `rigging_kg` from `gantryLimit_kg`. A negative difference identifies the affected stage. All real lift engineering, center of gravity, rigging geometry, dynamics, dock supports, water depth, access, trim, stability, watertightness and trial requirements remain unresolved.

The route draws on [MEYER WERFT’s modular production description](https://www.meyerwerft.de/en/technologies/optimized_processes) and [Konecranes’ shipyard equipment guide, pp. 30–38](https://www.konecranes.com/sites/default/files/download/kc_shipyard_book_smartbook-opti_0.pdf#page=30). The [IMO survey guidelines](https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/AssemblyDocuments/A.1207%2834%29.pdf#page=90) inform passenger-ship review topics. Flag, service and class applicability need specialist review for each vessel. No model establishes compliance.

Use `--block-plan FILE` for a separate [block production study](shipyard-blocks.md). It tracks lot consumption and individual block revisions, compares transporter and gantry margins, and schedules shops, dock erection and seam checks. The [offline block planner](build-plan.html#hull-blocks) compares additional bays and examples of blocked work.

For yacht and cruise layouts, add `--dock-handling FILE` alongside `--block-plan`. The [dock handling replay](dock-handling.md) compares both transporter saddles, two hoists, combined mass and bridge-end reactions, and traces which block retains custody of the berth.

Add `--plate-shop FILE` with `--steel-flow` for the [plate cutting and kit replay](plate-shop.md). It schedules shared sheets before block preparation and ties cut inspection, plate receipts and cutting capacity to the selected lot.

Add `--float-out-case FILE` to the linked block and dock handling studies for a [synthetic float-out screen](float-out.md). It checks the installed weight basis, dock supports, ballast, draft and sill clearance, and separates afloat from quay confirmation. Human stability, boundary and release reviews remain open.

Add `--quay-outfit FILE` to the linked dock handling and float-out studies for a [synthetic quay outfitting replay](quay-outfit.md). It connects shore-side cabin or joinery module manufacturing, stock conservation, crane and corridor-turn clearances, cumulative quay hydrostatics and step-by-step custody records through final weight review. [Inspect the offline quay outfitting comparison](build-plan.html#quay-outfit).

## What reuse can change

The nominal land kit includes seven catalog concepts. The example consolidates 75 machine-specific part lines into 23 distinct catalog identifiers. The physical parts are still counted. Reuse could focus tooling, fabrication and service research. A repeated identifier supplies no proof of interchangeability.

`--repeats N` divides the synthetic catalog kit subtotal by N identical builds, assuming full reuse. It cannot reduce material demand for each structure. The marine kit currently prices only the shop carrier concept. The hull, yard, cranes and machinery remain outside that subtotal. `projectCost_usd` and `automationSavings_usd` stay null for every route. The [economics calculator](fabrication-economics.md) covers selected separate loader pathways.

All numerical CLI limits are software bounds. Optional file inputs accept synthetic comparisons only and reject extra keys, private location fields and non-finite numbers. The [regression tests](../tests/test_build_plan.py) include small arithmetic fixtures for both input formats. External references were consulted 2026-12-18. Python standard-library code and the repository's existing synthetic studies provide the calculations. Neither owner review nor field observations are claimed.

After editing [routes](../src/open_construction_equipment/build_routes.py), [comparisons](../src/open_construction_equipment/build_screens.py), [earthworks](../src/open_construction_equipment/earthworks.py), [excavator checks](../src/open_construction_equipment/excavator.py), [quay outfitting](../src/open_construction_equipment/quay_outfit.py), [planner logic](../src/open_construction_equipment/build_plan.py) or the page script, run `python3 tools/build_plan_explorer.py` to refresh the inline data and script digest. Run `python3 tools/check_all.py` for offline verification.

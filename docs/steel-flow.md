<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Steel from source to fabrication

[Open the source and receipt comparison](build-plan.html#steel-receipts) · [Project routes](build-plan.md) · [Linked shipyard schedule](shipyard-blocks.md)

**AI-assisted hobby study. Owner review pending.** The material ledger compares ore-dominant and scrap-dominant alternatives for the same example demand. A fabricated part needs both the right product form and its corresponding lot. Every planned order follows the simulated source, mill, rolling, dispatch and receiving account. Site, supplier, grade, procurement and fabrication reviews remain open.

## What the replay connects

The [cruise fixture](../examples/shipyard/synthetic-cruise-blocks.json) calls for a 24,300 kg plate lot and a 9,100 kg profile lot at the yard. The steel planner uses the full ordered lot masses, including unassigned yard stock. It neither adds the individual block allocations again nor counts purchased outfit packages or coatings as mill stock.

| For the same example orders | Ore-dominant feed | Scrap-dominant feed |
|---|---:|---:|
| Minimum source input in the simplified mass model | 84,957 kg | 44,334 kg |
| Plate and profiles with matching simulated receipts | 33,400 kg | 33,400 kg |
| Tracked synthetic expenditure | USD 29,825.51 | USD 28,253.99 |

Both alternatives use the same synthetic product arrival times. In the yard-only replay, the first plate job starts at minute 0 and the block set finishes at minute 857. With linked steel deliveries, plate work first starts at minute 155 and the last seam finishes at minute 1,012. Withholding the matching profile receipt leaves the plate jobs able to run while the panels wait. A partial lot remains visible in the steel ledger and insufficient for the downstream order.

The bunker and mansion examples take explicitly supplied bar and section quantities. The model derives no structural steel requirement from concrete mass, building height or foundation pressure. For the mansion a missing section order holds FRAME and dependent work. The reinforcement branch can still be evaluated independently. The land route uses receipt coverage as a dependency and has no dated assembly schedule. Concrete, aggregate, water, electrical and other purchased systems remain separate branches in the project route.

## Source, equipment and traceability

| Stage | Equipment and source | Record needed downstream |
|---|---|---|
| Ore source and concentrating | Mine excavator and hauler, crushers, screens and concentrating equipment from a qualified mine and preparation plant | Source lot, measured grade, moisture, recovery, transport and environmental disposition |
| Separating and melting recyclable steel | Collection bins, sorting line, shear, inspection and characterization equipment. Source compatible scrap and other approved feed through an established recycler and mill | Feed identity, contaminant screening, accepted lots and chemistry control |
| Steelmaking and rolling | Specialist ironmaking where applicable, furnace, caster, stock preparation, rolling and product finishing | Heat number, grade and material certificates linked to rolled plate, sections or bar |
| Dispatch and receiving | Stock handling and weighing, freight consist, unloading equipment, marking scanner and receiving inventory | Product shape, bundle or lot identity, quantity, condition, certificate and independent receipt |
| Fabrication | Bar cutting and bending equipment for reinforcement, frame tooling for sections, nesting and panel preparation for marine stock | Preserved identity after parts are cut, bent or split. Review by the responsible fabricator, inspector or class body where applicable |

The two alternatives represent different dominant feed sources. Industrial ore-based and electric-arc routes can each include multiple metallic and supporting inputs. This ledger omits reductants, fluxes, additives, utilities, water, emissions, slag and the other process streams. Its recovery factors are arithmetic fixtures. Comparable grade, toughness, chemistry and suitability require independent evidence. [worldsteel raw materials](https://worldsteel.org/about-steel/raw-materials/) · [worldsteel metallic-yield accounting, §A2.6.1](https://worldsteel.org/wp-content/uploads/Life-cycle-inventory-methodology-report.pdf#page=32)

A mark or scanned barcode can help link a bundle or piece to a heat and certificate. Actual sourcing also needs verification of the record and custody, including after a stock split or cut. The project uses anonymous lot and product identifiers only. [CRSI mill bundle marking standard, pp. 3–4](https://www.crsi.org/wp-content/uploads/CRSI_Mill_Bundle_Barcode_Standard.pdf#page=3) · [AISC material identification discussion](https://www.aisc.org/aisc/solutions-center/engineering-faqs/2-general-fabrication/) · [IACS hull material identification example, Table 1 item 2.1](https://www.classnk.or.jp/hp/pdf/info_service/iacs_ur_and_ui/ur_z23_rev.7_corr.2_may_2023ul.pdf#page=13)

## Run the combined model

From the repository root use the installed CLI, or substitute `PYTHONPATH=src python3 -m open_construction_equipment` for `oce`.

```sh
oce build-plan --project cruise --steel scrap \
  --block-plan examples/shipyard/synthetic-cruise-blocks.json \
  --steel-flow examples/supply/synthetic-steel-flow.json \
  --output-dir builds/cruise-steel --json

oce build-plan --project mansion --steel ore \
  --steel-flow examples/supply/synthetic-steel-flow.json \
  --output-dir builds/mansion-steel --json
```

Use `--steel ore` or `--steel scrap` to select which flow supplies the work packages. `details.steelFlow` always compares both. For ship projects the requested stock comes from the supplied `--block-plan` file and enters `details.blockPlan` through projected lot arrival times. The local yard release and upstream proposed arrival must both exist. The later time controls readiness. The linked example tests these separate evidence states. A yard can still hold a lot after the upstream replay matches its order.

In the browser, choose **Missing product receipt** to remove the profile receipt for the yacht and cruise ship or the reinforcing bar receipt for the land projects. Choose **Freight capacity limit** to compare a partial delivery. The existing vessel yard panel continues to show a yard-only comparison. The steel panel reports the linked result separately.

## Input and account rules

The [single fixture file](../examples/supply/synthetic-steel-flow.json) supplies these fields. Keep real location identifiers and supplier records outside the input.

| Field | Requirements |
|---|---|
| `synthetic` | Boolean true |
| `routes` | Entries for ore and scrap. Both have integer `feedLimit_kg`, `feedCost_usd_t`, `millCost_usd_t` and `steelRecovery_ppm`. Ore adds `oreMetalFraction_ppm`, `concentrationRecovery_ppm` and `ironRecovery_ppm`. Scrap adds `sortingYield_ppm` |
| `products` | Entries for PLATE, PROFILE and REBAR with integer `rollingYield_ppm`, `freightLimit_kg`, `arrival_min`, `rollingCost_usd_t`, `freightCost_usd_t` and a receipt value MATCHED, MISSING or WRONG_PRODUCT |
| `landOrders_kg` | Whole nonnegative planned product masses keyed by project. Bunker uses REBAR. Mansion uses REBAR and PROFILE. At least one relevant demand must be positive |

Fractions are in parts per million, with one million representing 100%. Each stage rounds output down in whole kg. Planning works backward by rounding the required input up at each stage. For ore, the initial fraction estimates a contained-metal proxy. Later separation and recovery steps retain that basis through modeled semi-finished output. The input and each uncredited portion close only within this simplified stream. They do not describe the volume or composition of tailings or recycled residues. Residuals get neither a stock credit nor a resale credit.

When the available stream is short, the comparison allocates it in product and anonymous lot order. That deterministic rule supplies repeatable tests, with no claim of cost-optimal purchasing. A per-product freight limit is shared across all its orders. Inventory kept at the mill, dispatch awaiting a matching receipt and credited mass are distinct states. Each kg belongs to one of those states after rolling. An excluded source or mill stops that route in the model. With freight excluded, stock stays at the mill.

Synthetic costs are applied once per activity. Feed is charged on source mass, mill conversion on modeled mill output, rolling on rolling input and freight on dispatched stock. A full set of matched orders gives a cost per delivered tonne. An incomplete result leaves that field null and retains money already spent in the simulation. The rates are arbitrary accounting inputs, without market quotes, full project costs, equipment depreciation or operating schedules. References consulted 2026-12-18.

[Steel-flow source](../src/open_construction_equipment/steel_flow.py) · [Regression tests](../tests/test_steel_flow.py)

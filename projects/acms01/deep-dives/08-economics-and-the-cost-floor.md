<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 08 -- Economics and the cost floor

> **HISTORICAL ORIGINAL - the current integrated reference is [architecture-v1.md](../system/architecture-v1.md).** This deep dive keeps its original analysis and verdict; current changes and errata are in v1 and [review-resolution.md](../system/review-resolution.md).

> **Errata 2026-12-11:** Kept as the independent original. Architecture v1, cost-ledger-inputs.csv and cost-baseline-register.csv supersede the values below. The 54%/59% result, 100 machine-hours, 6,860 machine capital, 261 fleet capital, 702,776 all-in, 4,685 USD/m2 and 2.5x/8x are superseded. Current: 206 hours, 14,131 machine capital, 4,322/year fleet service, owner 30-year 1,150,920, 88.01%, 19.21x, 8,719 USD/net m2, construction 4.02x, hard 3.16x. Interest is recomputed at 90% LTV, 7.21% nominal compounded monthly over 360 months. The old annual insurance 733 is superseded for v1 by the labelled 1,920 planning assumption, so the old 9,883 annual base becomes 11,070. The 150 m2 case is 132 m2 net/150 m2 gross. See architecture v1 sections 6, 12.

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

What must the cost structure of a fully automated building lifecycle become for mansion-like housing to be extremely inexpensive, and what part of today's price can automation never remove?

In scope: a 30-year cost model for a 150 m2 house and 600 m2 mansion-scale bunker in the US; a bottom-up automated counter-model; a floor; sensitivities; volume; delivery models; irreducible costs. Figures are 2025-2026 nominal USD, labeled or cited. Out of scope: commercial, regional indices, land equilibrium, tax policy, quotations.

## 2. Inherited constraints

- `target` Complete buildings, integrated services, autonomous non-destructive maintenance, quality not traded for cost (BRIEF.md).
- `target` Cost must fall against labor-heavy buildings of comparable quality; a shell-only build is insufficient (BRIEF.md).
- `assumption` BUNKER-01 geometry is synthetic, so the 600 m2 case is a scaled concept, not a BUNKER-01 design (projects/bunker01/requirements.md).
- `assumption` The bunker is non-habitable; the case is a conditioned, mansion-grade enclosure without an occupancy claim.
- `assumption` OCE economics precedent: synthetic amounts, no supplier prices (docs/fabrication-economics.md); this dive uses public indices instead.
- `target` Amounts are estimates, not procurement authority.

## 3. Labeled assumptions

- `AS-01` House is 150 m2 gross, single storey, 3.0 m ceiling, 50 m perimeter, 450 m2 plot.
- `AS-02` Bunker is 600 m2 internal, 0.25 m walls and floor, 0.30 m roof, 1,200 m3 excavation including working space and disposal.
- `AS-03` Material quantities: house 95 m3 concrete, 4.5 t reinforcement, 1.5 t steel; bunker 450 m3 concrete, 30 t reinforcement, 5 t steel, 800 m2 waterproofing, 1,200 m3 excavation at $100/m3.
- `AS-04` Bulk prices: stone $18.50/t, sand and gravel $14.50/t, cement $160/t (USGS 2026); ready-mix $209/m3 plus 15% print-mix premium; rebar $1,020/t; steel $2,480/t.
- `AS-05` One build set costs $1.5M, does 100 machine-hours per house, runs 6,000 h/yr at 70% utilization, and lasts 7 years.
- `AS-06` Factory costs $1,100/m2, needs 40 m2 per annual home, lasts 30 years; fixed plant is $15M.
- `AS-07` Capital recovery is 8% for machines and 7% for buildings; consumer mortgage 7.21%; utility finance 5.5%.
- `AS-08` Maintenance is 85% autonomous by task; residual specialist labor is $90/m2/yr times the non-autonomous share.
- `AS-09` Operating energy is 7,000 kWh/yr for the house and 30,000 kWh/yr for the bunker; 17.23 c/kWh residential and 8.5 c/kWh industrial (EIA 2025).
- `AS-10` Land is $46.9/m2, from the NAHB 2024 finished-lot average of $91,057 over 1,942 m2.
- `AS-11` Permits, fees, and design are $15,000 for the house and $60,000 for the bunker.
- `AS-12` Horizon 30 years, no discounting, residual value, or recycling credit.
- `AS-13` Base volume is 1,000 homes/yr per plant; volume cases are 100, 10,000, and 100,000.
- `AS-14` Specialist, engineering, inspection, and administration overhead is 8% of construction-phase cost.
- `target` Extremely inexpensive means 30-year all-in at or below 50% of the conventional same-class median, with hard cost at or below 55%.

## 4. Analysis

### 4.1 Method and price basis

Conventional baselines use NAHB 2024 shares and public indices. The house baseline is $1,800/m2 hard cost, inside the NAHB $162/sq ft ($1,744/m2) and Census 2025 median contract $171.57/sq ft ($1,847/m2) band. The bunker baseline is $2,700/m2 for a heavy concrete enclosure. Conventional add-ons: soft costs; 20.3% overhead, marketing, commission and profit; 1.5% construction financing; 20% down and a 7.21% mortgage. Automated cases use 10% down and 5.5% utility finance. Both carry 0.85% property tax (Tax Foundation) and 30 years of energy, maintenance, insurance, and repair reserve.

Totals are nominal and undiscounted; no line is a bid.

### 4.2 What today's money buys

Table DD08-ITEM-001 gives ranges. Hard cost is structure, envelope, MEP, finishes; price adds land, soft costs, overhead, profit, finance.

| Item, 2026 USD | House low | House mid | House high | Bunker low | Bunker mid | Bunker high |
|---|---:|---:|---:|---:|---:|---:|
| Hard construction | 225,000 | 270,000 | 315,000 | 1,320,000 | 1,620,000 | 2,040,000 |
| Land, 450/2,000 m2 | 9,000 | 21,105 | 40,500 | 36,000 | 84,420 | 162,000 |
| Soft costs and fees | 14,400 | 17,280 | 20,160 | 158,400 | 194,400 | 244,800 |
| Completed price | 317,647 | 394,354 | 480,384 | 1,813,653 | 2,274,036 | 2,930,299 |
| Annual operating total | 9,002 | 15,238 | 24,510 | 45,849 | 74,527 | 126,690 |
| 30-year all-in | 955,178 | 1,307,707 | 1,771,416 | 5,287,271 | 7,140,590 | 10,120,936 |
| 30-year $/m2 | 6,368 | 8,718 | 11,809 | 8,812 | 11,901 | 16,868 |

The house mid is $2,629/m2 to build and $8,718/m2 over 30 years; the bunker is $3,790/m2 and $11,901/m2. Construction is under a third of ownership cost.

Table DD08-ITEM-002 splits house hard cost by NAHB stage share. Labor is inferred at 35-45% from the 84% subcontracted share and wage data; it is an inference, not a NAHB line.

| House hard-cost element | Amount | Share |
|---|---:|---:|
| Foundation and excavation | 28,350 | 10.5% |
| Structure and framing | 44,820 | 16.6% |
| Envelope, roof, windows | 36,180 | 13.4% |
| MEP rough-in | 51,840 | 19.2% |
| Interior finishes | 65,070 | 24.1% |
| Site work, final steps, other | 43,740 | 16.2% |
| Labor content (inference) | 94,500-121,500 | 35-45% |

### 4.3 Where the money goes over 30 years

DD08-ITEM-003 shows the mid totals. Principal is equity, not consumption. Finance is the largest line, 34.9% and 37.3%; other operating costs are 34.9% and 31.0%.

| 30-year owner cost | House | Share | Bunker | Share |
|---|---:|---:|---:|---:|
| Principal repaid | 394,354 | 30.2% | 2,274,036 | 31.8% |
| Mortgage interest | 456,213 | 34.9% | 2,630,741 | 37.3% |
| Maintenance | 177,450 | 13.6% | 682,200 | 9.6% |
| Energy | 54,900 | 4.2% | 155,070 | 2.2% |
| Insurance | 65,070 | 5.0% | 477,540 | 6.7% |
| Property tax | 100,560 | 7.7% | 579,870 | 8.1% |
| Major repairs | 59,160 | 4.5% | 341,100 | 4.8% |
| Total | 1,307,707 | 100% | 7,140,590 | 100% |

The conventional house carries $15,200/yr of non-mortgage cost, $1,270/month, on top of a $2,144 payment. A cheaper shell alone does not make housing cheap.

### 4.4 Bottom-up automated model

The model removes site and finish labor and most maintenance labor, keeping materials, energy, capital, transport, overhead, permits, land, and finance. DD08-ITEM-004 is the 1,000/yr result.

| Item, 2026 USD | House | Bunker |
|---|---:|---:|
| Bulk materials, products, earthworks | 143,000 | 576,000 |
| Site and process energy, 6.2/22 MWh | 527 | 1,870 |
| Machine capital service | 6,860 | 34,300 |
| Factory, plant, site capital | 4,836 | 4,836 |
| Fleet capital | 261 | 261 |
| Transport | 3,003 | 12,096 |
| Construction carry | 2,038 | 8,093 |
| Specialist and overhead, 8% | 12,842 | 50,996 |
| Permits, fees, design | 15,000 | 60,000 |
| Land | 21,105 | 84,420 |
| Construction-phase total | 209,471 | 832,870 |
| Annual energy | 1,206 | 4,480 |
| Annual maintenance, reserve, residual | 5,563 | 23,431 |
| Annual insurance | 733 | 4,997 |
| Annual property tax | 1,781 | 7,079 |
| Annual software and monitoring | 600 | 2,400 |
| 30-year all-in | 702,776 | 2,887,102 |
| 30-year $/m2 | 4,685 | 4,812 |
| Percent of conventional mid | 54% | 40% |
| Construction-phase $/m2 | 1,396 | 1,388 |

The automated house hard phase is 59% of conventional hard cost, but 30-year all-in is 54% of conventional all-in, because cheaper principal also cuts interest and tax. It misses the 50% target. Spares and fleet upkeep sit in the maintenance reserve; recycling is a net-zero end-of-life credit, not counted. The bunker meets it at 40%, a mansion-grade 150 m2 variant with $178,000 of materials reaches 41%, and a 600 m2 automated mansion at $456,000 reaches 25%. Automation helps most where conventional labor and finish content are highest.

### 4.5 Theoretical floor and practical target

The floor is materials at quarry or mill value, process energy, capital at best volume, and land, with zero labor, overhead, permits, profit, and finance (DD08-ITEM-005). It is a construction-phase number.

| Floor component | House | Bunker |
|---|---:|---:|
| Commodity materials, earthworks | 53,700 | 305,600 |
| Process energy | 6,205 | 17,170 |
| Capital at 100,000/yr | 6,800 | 18,200 |
| Land | 21,105 | 84,420 |
| Floor total | 87,810 | 425,390 |
| Floor $/m2 | 585 | 709 |
| Percent of conventional hard | 32% | 26% |

For the house, the floor is 32% of conventional hard cost, not 5%: 61% material, 24% land, 7% energy, 8% capital. Practical construction cost is about 2.5 times the floor; 30-year all-in is about eight times.

The practical target is 50% all-in and 55% hard. The model reaches 54% and 59% for the commodity house, 41% and 44% for the quality house, 25% and 22% for the mansion, and 40% and 39% for the bunker. The house is reachable with material learning, but not yet a success.

### 4.6 Sensitivity

DD08-ITEM-006 varies one input around the base house. Percentages are of conventional mid all-in.

| Input | Low | Base | High | $/m2 at low-high | Percent |
|---|---|---|---:|---:|---:|
| Machine utilization, % | 50 | 70 | 90 | 5,049-4,973 | 58-57% |
| Machine life, years | 4 | 7 | 12 | 5,069-4,963 | 58-57% |
| Electricity price, factor | 0.59 | 1.00 | 1.77 | 4,897-5,193 | 56-60% |
| Material price, factor | 0.70 | 1.00 | 1.30 | 4,065-5,935 | 47-68% |
| Interest rate, % | 3.0 | 5.5 | 8.0 | 4,339-5,751 | 50-66% |
| Build duration, days | 30 | 60 | 180 | 4,982-5,071 | 57-58% |
| Maintenance autonomy, % | 60 | 85 | 97 | 5,720-4,460 | 66-51% |

Material price is the strongest lever, then interest and autonomy. Utilization, life, energy, and duration are second-order at 1,000/yr: capital is 6% of construction cost and under 2% of all-in; energy is 5% of all-in. At scale, the cost problem is commodities and money, not robot productivity. Utilization matters mainly below 1,000/yr and inside the machine business.

### 4.7 Throughput

DD08-ITEM-007 uses 100 machine-hours per house and 4,200 productive hours per machine-year.

| Homes per year | Machine sets | Factory m2 | Total capex | Capital service $/home/yr | Share of construction cost |
|---|---:|---:|---:|---:|---:|
| 100 | 2.4 | 6,000 | 27.7M | 27,682 | 12.2% |
| 1,000 | 23.8 | 40,000 | 97.2M | 11,956 | 5.7% |
| 10,000 | 238 | 400,000 | 772M | 7,889 | 3.8% |
| 100,000 | 2,381 | 4,000,000 | 6.66B | 7,757 | 3.8% |

All cases assume 70% utilization; at 50% the fleet grows 40% and capital service rises 1.4x. Capital service per home falls 3.6x, but all-in falls only from $5,278 to $4,926/m2 (60% to 56%) because materials and land dominate. Low volume kills the fabricator's unit capital cost, not housing cost by itself. The useful threshold is 1,000-10,000/yr per plant, where capital falls below 6% of construction cost. Below 100/yr the plant needs subsidy or shared use. Robotic bricklaying reaches parity near 100 homes/yr and one large bricklaying machine serves 200-300/yr (FBR).

### 4.8 Ownership, lease, and utility models

| Model | Capex bearer | Who captures saving | Finance | Main risk |
|---|---|---|---|---|
| Owner purchase | Household | Household, then landowner | 7.21% | Income barrier; land bid absorbs gain |
| Developer lease | Developer | Developer and tenant | 6-7% | Vacancy, management, residual |
| Regulated utility | Utility / rate base | All ratepayers via tariff | 4.5-5.5% | Gold-plating, slow procurement |

The owner model captures most per household but needs $216,705 of borrowing, $24,078 down, and 30 years of waiting (the v1 phase; DD08's original 209,471 phase gave $188,500 and $20,900). Lease and utility models socialize capital and can pass a lower charge immediately. A utility service is the only model that turns a 47% construction saving into a 46% lifecycle saving without requiring poor households to borrow. Fixed land supply lets landowners bid the saving into lot prices; the household captures it only by buying before capitalization. Lenders need certification, a bond, a maintenance covenant, replacement-cost insurance, and a residual guarantee.

### 4.9 What automation cannot remove

- Land: 24% of the floor and the dominant cost in cities.
- Permits, inspections, code evidence: $15,000-$60,000.
- Utility connections and grid upgrades.
- Finance: 28-37% of 30-year cost, larger than construction.
- Major repairs: roof, windows, MEP, structure.
- Insurance and property tax, levied on value, not labor.
- Material commodities: 61% of the floor and the strongest sensitivity.
- Specialist design and liability.

Automation can remove 35-45% of hard cost, not the 55-65% that is material, land, and money.

### 4.10 Three load-bearing assumptions and tests

Three assumptions carry the case:

- `DD08-CA-01` Materials hold near $143,000/house and $576,000/bunker even at 1.3x commodity prices. Test: pilot BOM, design quantity audit, three supply scenarios.
- `DD08-CA-02` A $1.5M set delivers 100 machine-hours per house at 70% utilization for 7 years. Test: 12-month line trial, independent time study.
- `DD08-CA-03` Maintenance stays 85% autonomous at $90/m2 residual. Test: instrumented house and 12-month work-order audit.

## 5. Candidate design or process

One candidate: a utility-owned regional fabricator. A depot receives stock; a factory produces structure, service modules, and MEP skids; a fleet assembles, connects, commissions, and hands over on site; the operator maintains under a covenant and recycles modules. The unit of sale is a 30-year service per m2/month.

It replaces trade subcontracting, bespoke design, and homeowner repair, while keeping land, permits, and utility interfaces. The factory carries cost; the fleet carries quality; the covenant carries durability.

Sequence: demand aggregation, site and permit package, factory batch, transport, assembly and connection, commissioning evidence, handover, scheduled and condition-based maintenance, module renewal, recycling.

## 6. Interfaces and dependencies

- `DD08-IF-01` Bulk material supply and certification; DD03.
- `DD08-IF-02` Industrial electricity and grid capacity; `TBD`.
- `DD08-IF-03` Site machine fleet and control; DD04 and DD09.
- `DD08-IF-04` Product architecture and service interfaces; DD02.
- `DD08-IF-05` MEP modules and commissioning; DD05.
- `DD08-IF-06` Maintenance fleet, spares, and diagnosis; DD06.
- `DD08-IF-07` Code evidence, inspection, and liability; DD07.
- `DD08-IF-08` Digital twin and utilization data; DD09.
- `DD08-IF-09` Land assembly and permit throughput; `TBD`.
- `DD08-IF-10` Finance instrument; `TBD`.
- `DD08-IF-11` Recycling and take-back; `TBD`.

## 7. Failure modes and mitigations

| ID | Failure | Detection | Mitigation | Residual |
|---|---|---|---|---|
| DD08-FM-01 | Volume below 1,000/yr | Order book | Shared plant, phased cells, lease | Capital 2-10x |
| DD08-FM-02 | Material price spike | Index triggers | Contracts, substitution, allowance | 30% swing |
| DD08-FM-03 | Machine downtime | Telemetry | Redundancy, spares, service | Schedule slip |
| DD08-FM-04 | Autonomy below 85% | Work-order origin | Specialist pool, remote support | $90/m2 per missing share |
| DD08-FM-05 | Finance above 6% | Bond spread | Rate base, guarantees, phased draw | 8 points of all-in cost |
| DD08-FM-06 | Land captures saving | Repeat-sale index | Land trust, optioning | Affordability gain lost |
| DD08-FM-07 | Certification delay | Permit clock | Pre-certified catalogue, third-party inspection | Carrying cost |
| DD08-FM-08 | Maintenance fleet grounded | Fleet availability | Manual fallback, cross-training | Deferred repair |
| DD08-FM-09 | Software or cyber fault | Twin divergence | Local fallback, signed updates | Batch recall |

## 8. Open questions and TBDs

- `OQ-01` Measured machine-hours per m2 for a complete building? Pilot line time study.
- `OQ-02` Actual material reduction from design-for-automation? Full BOM comparison.
- `OQ-03` Autonomous maintenance share in a real house? 12-month instrumented trial.
- `OQ-04` Finance rate for a certified machine-built asset? Three term sheets.
- `OQ-05` How much saving capitalizes into land? Paired-lot repeat sales.
- `OQ-06` What utility regulation needs to rate-base housing? Jurisdictional opinion.
- `OQ-07` End-of-life recovery credit? Take-back pilot.

## 9. Goal check

The full five-question record, evidence and drift findings live in the paired [goal check](../goal-checks/DD08.md). Verdict: `INTEGRATED WITH UNRESOLVED DRIFT`. This section is a pointer only; the goal check is the single maintained five-question record.

## 10. Sources

Accessed 2026-12-10.

- NAHB, Cost of Constructing a Home 2024, January 2025: $162/sq ft, lot $91,057, stage shares. https://www.nahb.org/-/media/NAHB/news-and-economics/docs/housing-economics-plus/special-studies/2025/special-study-cost-of-constructing-a-home-2024-january-2025.pdf
- Census Survey of Construction 2025 via Buildermuse, April 2026: $171.57/sq ft. https://buildermuse.com/residential/cost-to-build-a-house-per-square-foot-2026
- USGS Mineral Commodity Summaries 2026: stone $18.50/t, sand $14.50/t, cement $160/t. https://pubs.usgs.gov/periodicals/mcs2026/mcs2026-stone-crushed.pdf
- NRMCA 2023 and 2026 concrete prices via SimplyWise, September 2026. https://www.simplywise.com/blog/concrete-cost-per-yard
- MEPS, rebar $880-930/short ton, January 2026. https://mepsinternational.com/gb/en/news/rising-us-rebar-prices-threaten-imports-resurgence
- Gordian, structural steel $2,477/ton, October 2025. https://www.gordian.com/resources/steel-price-updates/
- EIA, Electric Power Annual 2025: 17.23 c/kWh residential, 8.51 c/kWh industrial; diesel $3.66/gal 2025. https://www.eia.gov/electricity/annual/
- Freddie Mac PMMS via FRED, 7.21%, 2026-12-03. https://fred.stlouisfed.org/series/MORTGAGE30US
- Tax Foundation, 0.85% property tax. https://taxfoundation.org/data/all/state/property-taxes-by-state-county
- Bankrate, insurance $2,470, August 2025; Zillow/Thumbtack, maintenance $11,171, 2025. https://www.bankrate.com/press-releases/national-average-cost-of-home-insurance-in-the-united-states-is-2470
- COBOD, BOD2 $400,000 start, 1-4 days per 100 m2, 50-70 m2 wall/hour. https://cobod.com/solution/bod2
- FBR Hadrian, AUD 7.8M, 200-300 homes/yr, 2026; parity at 100/yr via Construction Supply Magazine. https://fbr.com.au/view/hadrian https://www.constructionsupplymagazine.com/blogs/news/robotic-bricklaying-2026-cost-per-brick-vs-manual-masonry-crews
- HBI/NAHB, 84% subcontracted, 2024. https://hbi.org/wp-content/uploads/2024/06/Spring-2024-CLMR-HBI-NAHB-FINAL.pdf

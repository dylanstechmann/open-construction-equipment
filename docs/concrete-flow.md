<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Concrete stock, delivery and placement

[Open the concrete replay](build-plan.html#concrete-work) · [Equipment and material routes](build-plan.md) · [Mansion ground investigation](mansion-ground.md)

**AI-assisted hobby study. Owner review pending.** This replay follows ingredient lot records into simulated mixer loads, placement receipts and later reviews. It connects a hold to BW-014 and its dependants for the non-habitable utility enclosure, or to FOUND and subsequent storeys for the mansion. The original project requires independently reviewed ground, support, reinforcement, formwork, concrete, curing and structural evidence.

## Machines and records along the route

| Stage | Equipment and sourcing | Record used in planning |
|---|---|---|
| Coarse and fine aggregate | Excavator or quarry loader, haulage, crushers, screen decks and segregated stockpiles. A supplier may also wash or classify the selected material | Source, grading, ticketed mass, separate fine and coarse identity, moisture and contamination evidence |
| Binder | Limestone and other specified mineral feed, cement plant proportioning, kiln, finish mill and silo loadout. Source the specified binder through a qualified supplier | Supplier lot and product certificate, storage identity and loading record |
| Water | Source and quality check, treatment where required, metered storage and isolation | Water source and evidence of suitability for the specified mix |
| Batching | Ingredient bins, binder silo, feed equipment, calibrated weigh hoppers, water metering and mixer. Existing ACMS-BATCHER-01 provides a concept to study | Current mix revision, inputs by lot, measured ingredient mass and uniquely identified load ticket |
| Transport and placement | Mixer trucks, independently verified route, receiving and pump equipment, washout containment and load disposition | Delivery acknowledgement, placement identity and volume, and return or disposition record |
| Quality and cure | Qualified sampling and testing equipment, specimen tracking, observation and review | Load, placement and test linkage, cure record, nonconformance decisions and separate structural release |

The process sources describe industrial and transportation practices. Project owners and qualified specialists determine the applicable supply, design and test requirements. Mineral or aggregate feed can lose mass during processing. The current replay begins the mass account at planned **ingredient lots at receiving**. Raw quarry or kiln yields, moisture corrections, water treatment and emissions remain outside that account. Sources consulted 2026-12-18. [EPA aggregate processing](https://www.epa.gov/sites/default/files/2020-10/documents/c11s1902.pdf#page=1) · [EPA cement manufacturing](https://www.epa.gov/system/files/documents/2025-02/c11s06_final_2-2025_0.pdf#page=1) · [EPA batching equipment overview](https://www.epa.gov/sites/default/files/2020-10/documents/c11s12.pdf#page=1)

The batcher and pump are distinct equipment roles. [ACMS-BATCHER-01](../hardware/acms-batcher01/README.md) focuses on a proposed skid, silo, metering, mixer, washout and independent protection. Its performance assumptions supply no structural placement rate in this study. The mixer truck and independent placement pump remain separate supplier studies. The route identifies which tasks could ingest lot and scale records digitally. Preplacement inspection, placement decisions and structural acceptance remain specialist-led. A local footing inspection form and a transportation manual illustrate the difference between a batch ticket and later evidence. [Chesterfield County footing placement report](https://www.chesterfield.gov/DocumentCenter/View/1271/Footing-Inspection-and-Concrete-Placement-Report-Form-PDF) · [Caltrans concrete construction manual](https://dot.ca.gov/programs/construction/construction-manual/section-4-90-concrete)

## Run the fixture

From the repository root, use the installed CLI or substitute `PYTHONPATH=src python3 -m open_construction_equipment` for `oce`.

```sh
oce build-plan --project bunker \
  --concrete-flow examples/concrete/synthetic-bunker.json \
  --output-dir builds/bunker-concrete --json
oce build-plan --project mansion \
  --concrete-flow examples/concrete/synthetic-mansion.json \
  --output-dir builds/mansion-concrete --json
```

The bunker model supplies 17.6625 m³ of gross geometry as the placement target and separately shows 18.545625 m³ with its existing theoretical allowance. The example plans a total of 18.545625 m³ in four loads. Its last load accounts for the 0.883125 m³ difference as a returned remainder. The ledger applies the allowance once. Geometric volume and theoretical allowance remain distinct from quantities to order. The mansion accepts a separate 28 m³ synthetic foundation demand. It derives no quantity from footprint, bearing pressure or storey count.

The input files contain artificial weighed-ticket amounts, output volumes and times for exercising the accounting. They supply no mix formula, procurement quantities, placement procedure, test criterion or actual curing period.

## Read the fleet comparison

| Bunker example | Minute of last recorded placement |
|---|---:|
| One batch unit and one mixer | 244 |
| One batch unit and two mixers | 128 |
| One batch unit and three mixers | 112 |
| One batch unit and four mixers | 94 |
| Two batch units and three mixers | 112 |

The replay assigns each ordered load to the earliest available batch unit and mixer, with ties resolved by unit number. It reserves the mixer through batching, travel, site queue, placement and return. One placement server processes loads in their ticket order. The extra-equipment rows change one resource at a time. The four-truck case reduces the time while one additional batch unit leaves the three-truck time unchanged. The continuous queue forecast includes later loads even if a hold prevents them from starting. Times and queue limits are fixture inputs. Terrain, crew shifts, pressure, mix behavior, permitted travel, real setup and supplier lead time are outside the comparison. Equipment cost and delivery cost remain unpriced.

## Receipt holds and accounting

- **Preflight.** A missing preplacement record, modeled site rejection, prior ground investigation hold, short linked reinforcement order or known equipment exclusion prevents batching. The existing work graph and human evidence remain unresolved even if all synthetic records match.
- **Batch.** A load needs the current revision, compatible hypothetical drum and batch capacities, payload envelope, forecast queue within the fixture limit and enough stock from every required lot. A known mismatch holds the batch with no partial debit.
- **After dispatch.** Arrival, placement and review are distinct events. The replay stops at the first missing or rejected receipt that comes due. It credits events strictly before that hold. It reserves ingredient kg for loads already started. A load, or the unaccounted remainder of a partly placed load, stays in doubt while evidence is unresolved. Future times in booked intervals are projections.
- **Later review.** In the three-mixer fixture, a C2 quality rejection holds at minute 76. The two earlier placement receipts still account for 10 m³. The reviewed total stays at 5 m³. The model preserves both totals and keeps downstream work held.
- **Material balance.** Planned load volume equals placed, returned, in doubt and unstarted volume combined. Returned material is credited after the return time, with a corresponding earlier placement receipt. Reviewed volume is part of placed volume. Ingredient withdrawals remain in kg. The scheduler does not convert them to fresh-concrete volume or return ingredient kg to the stock account.

The report appears in `details.concreteFlow`. It retains the first hold, elapsed horizon, booked-load ledger, ingredient reservations and remaining matched stock. It also gives the projected queue pressure and extra-equipment comparisons. A later matching record cannot advance the current replay beyond its hold. An authorized physical release would need evidence outside the fixture.

## Input fields

See the [bunker fixture](../examples/concrete/synthetic-bunker.json) and [mansion fixture](../examples/concrete/synthetic-mansion.json). The CLI accepts strictly synthetic data with anonymous IDs and rejects unknown fields and location data.

| Field | Input |
|---|---|
| `synthetic`, `revision`, `preplacementReceipt` | Boolean true, current positive numeric revision, and MATCHED, MISSING or REJECTED |
| `mansionVolume_m3` | Required for the mansion. Bunker uses its geometry |
| `stock` | 4–64 lots. Each has an S-prefixed numeric `id`, role COARSE, FINE, BINDER or WATER, positive whole `mass_kg` and `receipt` |
| `loads` | 1–128 ordered, unique C-prefixed load IDs. Each has a positive `revision`, `volume_m3`, `plannedPlacement_m3`, `withdrawals_kg` by lot, `placement_min`, and `arrivalReceipt`, `placementReceipt`, `qualityReceipt` |
| `yard` | 1–8 `batchers` and `mixers`, positive `drum_m3`, `batchVolume_m3` and `payloadLimit_kg`. Whole-minute clocks for `batch_min`, `outbound_min`, `return_min`, `reviewLag_min` and `queueLimit_min` |

Receipts are MATCHED, MISSING or REJECTED and describe hypothetical evidence for the purpose of replay. Volumes resolve to whole cm³. The declared placement for a load cannot exceed its volume, and total declared placement cannot exceed the synthetic demand. A plan with too little placed volume leaves a quantity hold even if its available receipts match.

[Concrete scheduler and ledger source](../src/open_construction_equipment/concrete_flow.py) · [Regression tests](../tests/test_concrete_flow.py)

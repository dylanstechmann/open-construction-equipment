<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Ship plate stock and hull blank kits

[Open the offline plate shop](build-plan.html#plate-shop) · [Steel source and receipts](steel-flow.md) · [Block fabrication and erection](shipyard-blocks.md)

**AI-assisted hobby study. Owner review pending.** These examples carry synthetic yacht and cruise ship plate from receiving through a cutting table and into identified block kits. Rectangular blanks represent a small set of flat plate parts. Hull contours, curved shell and forming, real grades and scantlings, welding, nondestructive examination and class acceptance require their own design and evidence.

| Linked replay with one cutter | Yacht sample | Cruise sample |
|---|---:|---:|
| Whole sheets opened | 4 | 8 |
| Raw stock issued | 12,000 kg | 24,000 kg |
| Inspected plate blanks | 9,600 kg | 20,100 kg |
| Edge trim and other residual | 2,400 kg | 3,900 kg |
| Last listed seam finished | 785 min | 1,139 min |
| Time saved by one additional cutting bay | 22 min | 22 min |
| Time saved by one additional panel bay | 75 min | 220 min |

The cruise example shares one 3,000 kg sheet across four block kits. A rejected blank for block B2 still spends the issued plate. Its 250 kg appears in quarantine, and the other identified pieces from the sheet can go to their own blocks. B1 can erect and B3 can reach survey, but the missing B2 kit stops its panel work and holds float-out. The smaller-infeed example holds all sheet work.

## Sourcing and equipment

| Stage | Equipment and inputs | Evidence in the comparison |
|---|---|---|
| Stock and transfer | Mill or supplier plate, controlled rack, plate crane, powered feed and alignment | A matched parent `PLATE` receipt, local arrival, sheet ID, lot and heat. The stock must fit the input length, width and mass envelopes. |
| Detail design and nesting | Reviewed geometry and part list, offline layout, marking system and guarded cutting table | Blank ID, target block and revision, plate lot, dimensions, spacing and explicit rotation permission. |
| Inspection and kit release | Datum instruments, marking reader and identified staging with a quarantine area | The simulated record follows the cut piece to its sheet, heat and destination block and checks dimensions against the supplied tolerance. |
| Panel and block work | Edge preparation, panel tables, stiffener alignment, joining equipment and downstream survey | The existing block schedule consumes inspected plate kits and profile orders. It retains separate panel inspection, dock and float-out gates. |

Commercial panel lines combine plate handling, alignment, cutting and marking with joining and stiffener work. Process order varies with the product and shipyard. The sample's separate stock cutter and prepared-kit handoff model one possible arrangement. Consulted 2026-12-19. [MicroStep shipyard cutting systems](https://microstep.com/en/Media/News/Panel-cutting-system-shipyards) · [Pemamek thin panel automation](https://pemamek.com/discover/automated-thin-panel-fabrication-for-shipbuilding/)

The cutting and marking station is a native machine interface concept. It needs observable material identity, position, table readiness and protective state. Inspectors retain authority over cut evidence and quarantine, and downstream joining retains its welding and class review. An autonomous or humanoid interface would still be subject to the independent protection and restart boundary. [Safety and simulation decision](decisions/ADR-0002-independent-safety-and-simulation.md)

## Reproduce

From a source checkout, substitute `PYTHONPATH=src python3 -m open_construction_equipment` for `oce`.

```sh
oce build-plan --project cruise \
  --block-plan examples/shipyard/synthetic-cruise-blocks.json \
  --steel-flow examples/supply/synthetic-steel-flow.json \
  --plate-shop examples/shipyard/synthetic-cruise-plate-shop.json \
  --dock-handling examples/shipyard/synthetic-cruise-handling.json \
  --float-out-case examples/shipyard/synthetic-cruise-float-out.json \
  --output-dir builds/plate-shop/cruise --json
```

For the yacht, use `--project yacht` and the corresponding yacht fixtures. The output appears under `details.blockPlan.plateShop`. Select a plate-shop scenario in the offline block panel and change the steel receipt scenario to see the consequences in the block schedule and float-out panel. Supply shortages can hold plate cutting or later profile work independently.

## Accounting and limits

The planner distributes parts across eligible sheets in erection order. Within a block kit it places larger blanks first and prefers already opened sheets. It reserves the whole kit in one step and rolls back tentative placements if it cannot fit a blank. The guillotine layout uses rectangular divisions, one edge-trim allowance on each side and a spacing allowance between blanks. A failed search is unresolved. The measured results do not establish a minimum stock order or toolpath.

The plate lot carries a declared areal mass. The planner reconciles exact whole-gram blank totals to each block's net plate allocation and limits gross sheet mass to the parent lot. The single `CUT` job for each opened sheet reserves a cutting bay after both parent and local receipt. Time uses input setup, summed rectangular contour length, a minutes-per-distance proxy and per-blank checks. The whole sheet's output becomes available together. The existing `PLATE` block job then represents kit receipt and edge preparation before `PANEL` starts. A kit waits for its last sheet and its own valid inspections. A reject affects its own part.

Only the sheet jobs spend raw plate stock. Separate balances track unopened sheets, incoming mass outside mapped sheets, inspected pieces, quarantine, trim and residual. Residual includes unused area and cutting allowances. Reusability and scrap proceeds remain unverified. Only net allocated plate enters block mass and float-out. The extra-bay study compares completion time for the same material and evidence case. Actual prices, qualified cutting programs, equipment ratings and cutting throughput remain open.

[Layout search](../src/open_construction_equipment/plate_nesting.py) · [Plate shop model](../src/open_construction_equipment/plate_shop.py) · [Regression tests](../tests/test_plate_shop.py)

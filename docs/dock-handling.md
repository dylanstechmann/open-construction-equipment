<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Transporter and gantry handling at the building dock

[Open the dock handling comparison](build-plan.html#dock-handling) · [Hull block schedule](shipyard-blocks.md) · [Steel receipt model](steel-flow.md)

**AI-assisted hobby study. Owner review pending.** This example follows individual synthetic yacht and cruise blocks from the end of coating to setdown in a building dock. It checks loads at two transporter saddles, two hoists and both gantry ends. It also models custody at one unbuffered berth. These teaching blocks, relative positions and capacities are fictional. Actual rigging, crane ratings, path clearance, foundations, operating procedures and vessel release remain open.

## What limits a block move

| Cruise block handling case | Outcome in the example |
|---|---|
| Reference two-hoist arrangement | All 6 blocks are seated and released. The listed seams finish at 857 min |
| Reduced hoist B allowance | B3 needs 3,818.39 kg-equivalent on hoist B against 3,750. Its peak combined demand is 5,830 against 6,500. The planner holds the dispatch of B3 before it enters the berth |
| Reduced right bridge-end allowance | B4 needs 7,319.02 kg-equivalent at the right end against 7,200. It stays in the shop while the earlier three blocks clear the berth |
| Missing dock arrival on B2 | Transfer time is recorded. The berth stays assigned to B2, and B2 has no confirmed arrival |
| Missing gantry clearance on B2 | B1 and B2 have confirmed setdown. Only B1 has completed release. The berth stays assigned to B2, so B3 cannot advance |

The reference yacht case seats and releases 3 blocks. Its block set and listed seams finish at 518 min. In both reference examples the existing shop sequence keeps the berth busy without changing the base completion time. With a handling hold, earlier confirmed work stays recorded and other blocks may finish shop preparation. The yard cannot claim a completed block set while any berth or seam remains unresolved.

The gantry comparison keeps individual hoist, combined lifted load and bridge-end reactions independent. The highest load on A and the highest load on B can occur at different ends of the centre uncertainty interval. Their separate maxima cannot be added to obtain a simultaneous load.

## Reproduce

Run from the repository root, using `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce` for a source checkout.

```sh
oce build-plan --project cruise \
  --block-plan examples/shipyard/synthetic-cruise-blocks.json \
  --dock-handling examples/shipyard/synthetic-cruise-handling.json \
  --output-dir builds/dock-handling/cruise

oce build-plan --project yacht \
  --block-plan examples/shipyard/synthetic-yacht-blocks.json \
  --dock-handling examples/shipyard/synthetic-yacht-handling.json \
  --output-dir builds/dock-handling/yacht
```

The optional case goes into `details.blockPlan.dockHandling`. Add `--steel-flow examples/supply/synthetic-steel-flow.json` to carry actual simulated lot arrivals into the same run. The separate `--yard` study can still hold the dock on an input dimensional conflict. In the offline yard selector, five dock cases compare the reference, an individual hoist limit, a bridge-end limit, an arrival fault and a clearance fault. Those cases and the steel panel use independent stored examples. The CLI runs the combined case when both inputs are supplied.

## What is calculated

The centre estimate comes from the same pre-outfit, plate, profile and coating allocations as the block schedule. For each block, the case declares independent bounds around its estimated mass and longitudinal centre. The model uses the corners of that envelope. Both saddles or picks must bracket the entire centre interval strictly. A centre on or beyond a pick can produce a slack load path in this model. A rack or sling under an unmodeled load case needs its own analysis.

For vertical load `M` and centre `c`, the right support of a two-point pair at `a,b` carries `M(c−a)/(b−a)` in kg-equivalent. The left support carries the remainder. The transporter uses block mass. Each hoist adds only its allocated below-hook rigging. The sum of both hoists includes the full rigging allocation once. Existing scalar transporter and gantry limits still apply to the upper mass bound.

The bridge is a simply supported model with one trolley above each pick, fixed separation, and its own deadweight. Add trolley deadweight to its associated hoist and distribute the resulting forces and bridge self-weight to the two ends by longitudinal moment balance. At each declared trolley waypoint the model evaluates every mass and centre corner. Under this model the reaction varies linearly between waypoints and is separately affine in mass and centre, so these endpoints bound static reactions along the path. The results report an individual governing witness for each compared limit. They supply end reactions, with no inference about wheel loads, runway strength or soil bearing.

The transporter check takes the declared minimum opening width and height along its route. The gantry checks the trolley travel window and declared vertical envelope below the hooks. The calculation assumes a level block, vertical load paths and transverse alignment. It leaves out actual path obstacles, lateral load sharing, hook imbalance criteria beyond the individual limits, swaying, sling angles, acceleration, structural deformation and grade. The synthetic comparison gives no equipment rating.

Konecranes publishes separate nominal, trolley and hook-imbalance characteristics for its shipyard gantries. The U.S. overhead and gantry regulation addresses crane and hoist ratings and load balance. A manufacturer lists SPMT configuration and axle-line capacity separately. DNV's weighing services illustrate multipoint measurement and centre estimation. References consulted 2026-12-18. Applicability depends on the equipment and jurisdiction. [Konecranes Goliath technical table](https://www.konecranes.com/sites/default/files/download/goliathgantrycranes.pdf#page=2) · [OSHA gantry crane requirements](https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.179) · [TII SCHEUERLE modular transporters](https://www.tii-group.com/tii-scheuerle/our-solutions/spmt/scheuerle-spmt) · [DNV multipoint weighing](https://www.dnv.com/energy/services/laboratories-test-facilities/technology-centre-west-singapore/weighing-of-structures-and-modules/)

## Custody and evidence

The case accepts exactly one handling record per listed block. Its digest binds the block ID, revision, rigging mass and allocation identities, masses and offsets. The digest is a consistency check on the planning files. Update weight and location inputs and review the handling case when an allocation changes. Each dock arrival, seated block and unloaded-clear record cites the yacht or cruise scenario, block and block revision, simulated equipment ID and handling-case revision. A matching receipt says `SIMULATED_PASS`. A rejected record remains a hold. Use null to omit a receipt. Repeated receipt IDs fail input validation. A record for a different block cannot clear the current handoff.

The next coated block can reserve the single berth only after the previous HULL job has both setdown and release confirmation. A known lift limit holds the initial transfer request. The scheduler books the existing transfer or erection duration before it checks the associated output receipt. A later receipt that already appears in an input file remains unreached if an earlier one fails. Setdown and unloading have the same modeled end time, with setdown checked first. An unconfirmed unloaded-clear event holds the berth even after the setdown has been credited. There is no automatic restart.

For equipment design, the comparison calls for axle-group and saddle limits with tare and support arrangements, a lift-point and rigging register, explicit combined and per-hoist limits for the proposed trolley configuration, and reviewed bridge-end and runway reactions across the whole placement route. Field evidence also needs clear transfer and release roles, load-cell calibration, positioning tolerances and independent protective systems. The [independent safety decision](decisions/ADR-0002-independent-safety-and-simulation.md) still applies.

A matched berth release for every block and successful listed seams feed the [float-out study](float-out.md). An unresolved berth still holds the modeled vessel before flooding.

[Handling model](../src/open_construction_equipment/dock_handling.py) · [Regression tests](../tests/test_dock_handling.py)

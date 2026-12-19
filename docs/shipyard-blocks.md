<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Shipyard block work, materials and equipment

[Open the hull block planner](build-plan.html#hull-blocks) · [Material-to-vessel route](build-plan.md)

**AI-assisted hobby study. Owner review pending.** The block replay covers a small example production run, with separate three-block yacht and six-block cruise examples. It traces material lots through plate planning, panels, inspection, pre-outfitting, coating, transport, dock erection and the listed seams. Vessel geometry, class and flag requirements, actual material certificates, lifting, testing, stability and launch remain unresolved.

## What the equipment does

| Work package | Equipment and sourcing | Required input to the next stage |
|---|---|---|
| PLATE | Stock rack and material handling crane, marking reader, nesting workstation, cutter and forming equipment. Source approved rolled plate from a mill or stockholder. | Part and panel identifiers tied to the plate lot, grade and certificate. Keep reservations, cut quantities and usable remnants traceable |
| PANEL | Profile handling, panel line, fixtures, alignment instruments and joining cell. Source rolled profiles and separately qualified consumables | Panel and stiffener identity, fit-up and dimensions, documented process and inspection plan |
| SURVEY | Dimensional survey instruments and qualified nondestructive examination equipment and services | Inspection record bound to the block revision, with positive disposition before further simulated work |
| BLOCK | Block assembly fixtures, tool and component kitting, shop lifting and packaged marine systems | Mass register, planned component positions, connection interfaces and outstanding outfit works |
| COAT | Enclosed preparation and coating cell, extract and coating inspection equipment. Source the specified coating system with lot and product records | Identity, coverage and inspection disposition. Leave closure area work for the approved yard process |
| TRANSFER | Specialist modular transporter and route survey equipment | Block-only mass, route and load-transfer review, ground capacity and verified support points |
| HULL | Building dock, supports, erection gantry, alignment survey and independent protective systems | Outfitted block and rigging mass, block order, dock geometry, reviewed handling envelope and position record |
| CLOSE | Separate joining and inspection capability, dimensional checks, watertight boundary testing equipment | Joint inspection and boundary tightness records for the affected seam. Stability and float-out have their own reviews |

Mill, stockholder and equipment records flow into the existing ore or scrap route. The synthetic lot codes stand in for those records. Future cut and joining automation needs controller-visible identities, revision and inspection interfaces, physical segregation and independent protection. This replay coordinates planned work and evidence without machine commands. Actual purchase and fabrication estimates would require grades, product forms, released drawings, process qualifications, supplier quotations, shop rates and verified utilization.

Modular panel and block production and pre-outfitting are documented by a shipyard. A superyacht yard case illustrates tracking nesting and cutting against plate inspection identity. An industry hull survey reference distinguishes material identification, cutting records and survey responsibilities. Applicability depends on the vessel and governing review. References consulted 2026-12-18. [MEYER WERFT modular production](https://www.meyerwerft.de/en/technologies/optimized_processes) · [Scheepswerf Slob and Cadmatic nesting case](https://cadmatic.com/en/reference/scheepswerf-slob/) · [IACS UR Z23, Table 1 item 2.1](https://www.classnk.or.jp/hp/pdf/info_service/iacs_ur_and_ui/ur_z23_rev.7_corr.2_may_2023ul.pdf#page=13)

The handling comparison uses fixture limits, independent of commercial crane ratings. An industrial weighing service illustrates why measured weight and center of gravity need separate evidence. A boundary tightness record covers a different concern from structural integrity. [DNV weighing and center-of-gravity service](https://www.dnv.com/energy/services/laboratories-test-facilities/technology-centre-west-singapore/weighing-of-structures-and-modules/) · [IACS watertight compartment test categories](https://www.classnk.or.jp/hp/pdf/info_service/iacs_ur_and_ui/ur_s14_rev.7_dec_2022ul.pdf#page=5)

## Run the examples

From the repository root, use the installed CLI or substitute `PYTHONPATH=src python3 -m open_construction_equipment` for `oce`.

```sh
oce build-plan --project cruise --block-plan examples/shipyard/synthetic-cruise-blocks.json \
  --output-dir builds/cruise-blocks --json
oce build-plan --project yacht --block-plan examples/shipyard/synthetic-yacht-blocks.json \
  --output-dir builds/yacht-blocks --json
```

The CLI accepts `--block-plan` for either vessel and rejects it for land projects. The browser includes cases with a second panel bay, stale inspection, insufficient gantry mass allowance, missing tightness and missing outfit stock. In the CLI, `--without NDT` holds inspection and closure work. In the base block schedule, `--without GANTRY` permits simulated shop work and transport and holds erection and closure. Adding the dock handling case also holds dispatch to the berth. The optional `--yard` comparison still checks net dock fit against the chosen scale reference. A declared dock-fit conflict also blocks modeled block transfer. Omitting `--yard` leaves dock fit unknown in the project plan.

Add `--steel-flow examples/supply/synthetic-steel-flow.json` to source the planned plate and profile lots in the replay. The [steel-flow model](steel-flow.md) uses the later of matched source receipt and local yard availability, and holds the corresponding shop stages when steel is incomplete.

Add `--dock-handling FILE` for a [longitudinal load and custody comparison](dock-handling.md). The optional model checks the support and hoist split before a block enters the single berth. It keeps setdown and equipment clearance records separate.

## Input and output

The [cruise fixture](../examples/shipyard/synthetic-cruise-blocks.json) and [yacht fixture](../examples/shipyard/synthetic-yacht-blocks.json) contain artificial masses, offsets, times and outcomes to exercise the scheduler.

| Input | Meaning |
|---|---|
| `synthetic` | Boolean true |
| `lots` | Up to 128 lots with distinct L-prefixed numeric IDs. Types are PLATE, PROFILE, OUTFIT and COATING. Each lot has an input mass in whole kg and an arrival time in whole minutes. A null arrival keeps that lot unavailable |
| `blocks` | 2 to 32 distinct B-prefixed numeric IDs. Each has a revision, allocations with lot ID, mass and block-relative x, y, z offsets in metres, rigging mass, durations by stage in minutes and a panel evidence record |
| `erectionOrder` | Every block ID once. This order controls the erection queue, while shop preparation can overlap |
| `seams` | 1 to 96 connections of two known block IDs in lexical order. Pairs are unique and together connect the listed block set. Each has a duration, joint evidence and tightness evidence |
| `bays` | Exact stage keys PLATE, PANEL, SURVEY, BLOCK, COAT, TRANSFER, HULL and CLOSE. Each capacity is 1 to 8, with a single HULL sequencer |
| `handling` | Independent comparison limits `transporter_kg` and `gantry_kg`, in whole kg |

Each evidence object contains `revisions` and `result`. A panel record cites one block revision. A seam record cites the two revisions in its pair order. Results are SIMULATED_PASS or REJECTED. Use null for a missing record. Update the revision when changing an affected block or outfit list. The parser checks cited revisions in the current file and has no cross-file revision registry. It rejects extra fields, location identifiers, duplicate allocations, overallocated lots and disconnected seams.

The `details.blockPlan` report gives the lot balance, block arrays, assumed capacity margins, queue and bay counts, work ledger and additional-bay projections. Planned input mass for each lot splits into material consumed in replay, reserved but unspent, and unassigned. Unassigned mass is only a planning quantity. The study has no cut yield, weld wire, corrosion waste, trim or procurement quantity model.

The center-of-mass estimate is the mass-weighted average of allocated offsets within one block. Transporter demand uses the block mass. Gantry demand adds the stated rigging mass. These are scalar comparisons with no load chart, radius, load distribution, rigging, clearance or support assessment. They supply neither a ship displacement nor a safe handling load.

## Scheduling decisions

The scheduler books the earliest ready job into one available bay for that stage. Readiness depends on previous stages and the required material arrival. Ready time and stable job ID break scheduling ties. Inspection work consumes its assigned time even if the record is stale or rejected. A held block can prevent later erection in the declared order, while unrelated blocks keep their shop bookings. A seam can begin after both blocks are erected. Either boundary hold leaves block-set completion unknown. The replay has one HULL sequencer and treats other stage bays as independent. Shift changes, crews, outages, moves between workstations, yard conflicts and protection setup remain unmodeled.

| Example block set | One bay per stage | Two panel bays | Modeled time difference |
|---|---:|---:|---:|
| Three-block yacht example | 518 min | 436 min | 82 min |
| Six-block cruise example | 857 min | 637 min | 220 min |

In the cruise example, an extra plate bay or block-assembly bay saves zero time under the input assumptions. Additional-bay projections change only the tested stage capacity, and report the queue wait and completion difference. A blocked run retains finished work and machine time, with a null completion and no computed time savings. Catalog estimates cover none of this specialist production equipment. A smaller modeled queue supplies a place to investigate actual throughput and cost.

[Shipyard scheduler source](../src/open_construction_equipment/shipyard.py) · [Regression tests](../tests/test_shipyard.py)

The optional [plate shop study](plate-shop.md) inserts one cut job per shared sheet before block preparation. Whole sheet stock is consumed at cutting, while the block and float-out models retain the net installed plate mass.

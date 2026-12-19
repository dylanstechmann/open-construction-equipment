<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# One excavator and a fleet of haulers

[Compare fleets offline](build-plan.html#earthworks) · [Project planner](build-plan.md) · [Excavator design](../hardware/exc01/README.md) · [Hauler sourcing and fabrication](../hardware/haul01/README.md)

**AI-assisted hobby study. Owner review pending.** This BUNKER-01 simulation asks how many haulers would keep a single excavator supplied with empty skips. The existing excavator concept falls short of the modeled depth and energy demand. Every human gate remains open. The simulation has no machine interface and supplies no excavation, material reuse or fabrication approval.

## What changes the equipment choice

For the modeled 136.875 m³ of loose spoil, three haulers remove all excavator wait in the levelled case. The fourth adds 137 synthetic shop hours and no throughput. A smaller number of faster trips can change that result. The final partial load in the first lot briefly starves the excavator in both heaped cases. A fourth hauler then saves just 28 seconds over the entire run.

| Haulers | Levelled skip, damp loam | Time waiting for a hauler | Extra catalog shop hours | Extra synthetic catalog USD |
|---:|---:|---:|---:|---:|
| 1 | 13.12 h | 29,400 s | 0 | 0 |
| 2 | 6.59 h | 5,880 s | 137 | 22,360 |
| 3 | 4.95 h | 0 s | 274 | 44,720 |
| 4 | 4.95 h | 0 s | 411 | 67,080 |

The last two columns compare with one OCE-HAUL-01. They use only fabrication, assembly and the existing unquoted unit subtotal in the [OCE catalog](../hardware/catalog/equipment-database.json). It counts track modules while RI-009 describes a wheeled hauler. The [hauler design study](../hardware/haul01/README.md) traces this conflict and missing parts. The comparison excludes external plant, site preparation, downtime, charging, labor and financing. There are no manufacturer prices or predicted savings.

The page updates the full catalog kit, parts, materials and fabrication totals as the selected fleet changes. The **Identical builds** setting spreads the kit subtotal across builds. It leaves physical unit counts and the extra fleet investment above unchanged.

## Reproduce the study

Open the [fleet comparison](build-plan.html#earthworks) locally. Select a bar to change the number of haulers. The timeline shows loading and shuttle intervals through the time receipt 5 is due. The bars always show uninterrupted operation, including when the replay is blocked or on hold.

From the repository root, use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce` if needed. Each run writes a separate `result.json` with these examples.

```sh
oce build-plan --earthworks --haulers 3 --output-dir builds/earthworks-levelled
oce build-plan --earthworks heaped --loose-density-kg-m3 2090 --haulers 3 --output-dir builds/earthworks-gravel
oce build-plan --earthworks --haulers 3 --shuttle-seconds 169 --output-dir builds/earthworks-slower
oce build-plan --earthworks --haulers 3 --missing-receipt 5 --output-dir builds/earthworks-hold
oce build-plan --earthworks --without SHORE --output-dir builds/earthworks-blocked
```

The opt-in study appears in `details.earthworks`. Its `inputs` distinguish the default density and catalog time proxy from user overrides. The original payload-only comparison in `details.excavation` still needs an explicit density. `--earthworks` alone uses the levelled comparison. The shuttle and receipt flags apply only to the bunker study.

The [reach and energy panel](build-plan.html#excavator) adds single-charge projections for excavation and hauling. Select a capacity for each machine type to see which one runs short first. The [excavator guide](excavator.md) explains the storage assumptions, working-range chart input and how the model handles simultaneous holds. The time bars use uninterrupted energy.

The [native machine handoff replay](earthwork-mission.md) uses the same schedule and exact energy cutoffs with revision-bound load identification, native authority and distinct deposit and empty-return checkpoints. Try `--mission-case examples/earthworks/synthetic-native-mission.json` alongside `--earthworks`.

## Where the reference figures come from

The following sources were consulted on 2026-12-18. Each describes its own configuration. The study assigns none of these machines to a work package.

| Reference | Values used | Scope |
|---|---|---|
| [Hitachi ZX85-6EB data sheet, pp. 1–2](https://www.hitachicm.com/content/dam/hitachicm/eu/en/docs/DATA_SHEET_ZX85-6EB.pdf#page=1) | 4.61 m maximum depth with 2.12 m arm, 100 kWh standard battery, 0.28 m³ ISO heaped bucket | Excludes the optional additional battery. The bucket volume sets a hypothetical pass size |
| [Volvo EC230 Electric product guide 20061489-B, pp. 4 and 7](https://www.volvoce.com/-/media/volvoce/global/products/electric-machines/electric-excavators/brochures/ec230-electric/product_guide_ec230_electric_stagev_en_21_20061489_b.pdf#page=7) | 6.73 m maximum depth, 264 kWh | Uses the 5.7 m mono boom and 2.9 m arm in this guide |
| [Wacker Neuson DW15e technical data](https://www.wackerneuson.com/cemea/products/dumpers/wheel-dumpers/dw15e/technical-data/tab) | 1,500 kg payload, 0.650 m³ levelled and 0.800 m³ heaped, 14 kWh | A skip and battery comparison only. The OCE hauler has its own 30 kWh concept pack and unknown body volume |
| [FHWA Earthwork Design, Exhibit 5.1 A](https://highways.fhwa.dot.gov/federal-lands/pddm/dpg/earthwork-design) | Loose damp loam at 1,400 kg/m³ and wet well-graded gravel at 2,090 kg/m³ | Two density sensitivities. No soil investigation or observed site data |

For EXC-D01 and EXC-D03, compare those depths and nominal capacities with a 3.65 m cut and an 80 kWh BF-002 allowance. The OCE placeholder gives differences of −1.15 m and −50 kWh. Positive differences for both reference excavators still leave working radius, dump clearance, forces, stability, ground support, usable charge, duty and thermal performance unknown. No pairing between an excavator and a receiving machine is verified.

## Two lots, one movement each

The [quantity model](bunker-planning.md) already accounts for expansion from 109.5 m³ in place to 136.875 m³ loose. The replay keeps 57.65625 m³ of excess separate from the remaining 79.21875 m³ of potential backfill. The latter has a different basis from the 57.0375 m³ nominal compacted volume. The lots represent accounting categories only. Characterization, reuse, destinations, on-site storage, rehandling and compaction remain unresolved.

Each transfer is bounded by the smaller of skip volume and payload divided by loose density. Capacity is rounded **down** to integer cm³. The study fills each lot separately and charges a whole pass for a partial bucket. The two tails never share a skip. With the heaped gravel case, 0.717703 m³ fits the arithmetic payload limit while 0.717704 m³ exceeds it.

| Reference case | Limiting input | Pooled minimum trips | Potential backfill + excess trips | Passes |
|---|---|---:|---:|---:|
| Levelled, damp loam | Volume | 211 | 122 + 89 | 632 |
| Heaped, damp loam | Volume | 172 | 100 + 73 | 515 |
| Heaped, wet gravel | Payload | 191 | 111 + 81 | 572 |

## Timing and power assumptions

The simulation borrows 28 seconds from APP-EXC-UTILITY-DIG for each bucket pass and 140 seconds from APP-HAUL-SPOIL for the entire interval from loading completion to return. This interpretation is a synthetic assumption. Neither time is an observed duty cycle. Every hauler starts free. The earliest available unit gets the next load, with ties resolved by unit number. Loading occupies both machines. Return and the receipt occur together. The final return counts in elapsed time. The study compares overlapping machine cycles separately from the [work register](../projects/bunker01/construction/work-breakdown.csv), where BW-009 depends on BW-008. It changes no project duration or dependency.

The shortest intervening loading time between uses of the same unit sets `maxShuttleWithoutWait_s`. Three haulers cover up to 168 seconds in the levelled case and 112 seconds in the heaped cases. `--shuttle-seconds` accepts 1 to 86,400 whole seconds. The search stops at enough haulers to cover the shuttle even with single-pass loads, or at 100 units. The selected fleet is always included. A null `fewestHaulersWithoutLoaderWait` means no tested count eliminates waiting. Inputs exceeding 4,096 transfers fail before the replay. These limits bound computation.

The fixed 36 kWh BF-003 allowance covers its original work packages. The study allocates it by trip count as a sensitivity check. Each unit's excess above its nominal pack is counted separately, so unused energy on one cannot cancel a deficit on another. Three haulers split 211 trips into 71, 70 and 70. The highest assignment is about 12.11 kWh. There is no traction, grade, charging or energy-per-trip prediction, and changing the shuttle time leaves the allowance fixed.

### One charge for the fleet

The combined replay applies the same 80% storage window and 96% discharge efficiency to both machine types. It divides the fixed hauling allowance evenly across all projected trips, including partial loads, because each trip includes the full shuttle. The 14 kWh comparison borrows the published DW15e nameplate. The same synthetic storage and efficiency assumptions apply to every capacity in the table. [DW15e electrical specifications](https://www.wackerneuson.com/cemea/products/dumpers/wheel-dumpers/dw15e/technical-data/tab)

| Hauler pack scale | Delivered per unit | Whole trips per unit in levelled case | Minimum fleet for hauling energy | Minimum fleet to avoid excavator waiting |
|---|---:|---:|---:|---:|
| OCE catalog, 30 kWh | 23.04 kWh | 135 | 2 | 3 |
| DW15e reference, 14 kWh | 10.752 kWh | 63 | 4 | 3 |

With the 133 kWh excavator comparison, two catalog haulers cover the modeled job with 193 kWh of installed nameplate and 6.59 hours of uninterrupted time. A third adds capacity and reduces the time to 4.95 hours. Four 14 kWh haulers cover it with a combined 189 kWh nameplate and the same 4.95 hours under identical cycle assumptions. The smaller nameplate counts two extra vehicles compared with the two-hauler catalog case. The catalog covers only its own concept costs, and prices for the referenced equipment are unknown.

A single catalog hauler illustrates why the budgets need to be checked by machine. Paired with the 133 kWh excavator scale, the sum of available energy is 125.184 kWh against a combined 116 kWh allowance. The hauler still runs 12.96 kWh short and holds before transfer 136. With three haulers at 14 kWh each, the hauler hold moves to transfer 190. At that instant 187 trips are confirmed, and two started loads await reconciliation.

Run `oce build-plan --earthworks --haulers 3 --json` and inspect `details.earthworks.fleetEnergy.haulerProfiles`. The combined replay uses the original assignment order. Equal shuttle times make hauler returns follow loading order. Each unit gets one trip per round, so its trip budget runs out in the same round as the other units. At each proposed start, the model reserves the whole load’s bucket-pass and shuttle allowances. `haulerReservedByUnit_kWh` and `excavatorReserved_kWh` include unfinished work at the cutoff. An energy hold identifies the depleted machine group or groups. Site rejection and upstream equipment exclusions take priority. An earlier or simultaneous missing receipt also wins, using the same material accounting as the original replay.

## Missing receipts and equipment outages

For EXC-D05 and EXC-D06, the replay records unit, lot, reserved volume, planned loading times and expected receipt for every started transfer. A missing receipt holds the ledger at its due time. Only earlier receipts get credit. The missing load and any started transfers remain reserved in full, including a partially loaded transfer. Future timestamps on these entries describe the original forecast. No new transfer starts at or after the hold.

In the three-hauler levelled example, losing receipt 5 stops the replay at 560 seconds. Four confirmed trips account for 2.6 m³. Transfers 5 through 7 reserve 1.95 m³. The remaining 132.325 m³ stays unassigned. The planner propagates `MISSING_TRANSFER_RECEIPT` from BW-009 to BW-016 and its dependants. No automatic restart or humanoid takeover exists.

Excluding any equipment needed by BW-009 or its predecessors, or selecting rejected site case C, blocks the replay before transfer 1. The CLI rejects an injected fault on a blocked replay. Unknown ground and cases A or B permit hypothetical calculations only. Even completed simulated receipts leave all 15 BG gates unresolved. The [BUNKER-01 safety record](../projects/bunker01/safety.md) and [release process](validation-and-release.md) govern physical work.

[Simulation source](../src/open_construction_equipment/earthworks.py) · [Regression tests](../tests/test_earthworks.py)

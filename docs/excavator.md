<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Can the excavator reach the cut and finish on one charge?

[Explore the comparison](build-plan.html#excavator) · [OCE-EXC-01 design questions](../hardware/exc01/README.md) · [Hauler queue](earthworks.md)

**AI-assisted hobby study, pending owner review.** These agent-run checks address parts of EXC-D01 and EXC-D03 for the non-habitable BUNKER-01 concept. The OCE-EXC-01 placeholder still falls 1.15 m short of the required depth. The other machines provide scale references. None has a verified working envelope, duty cycle or receiving-machine interface. Physical excavation, occupancy, equipment selection and autonomous operation remain blocked.

## Compare two frontages

Run `oce build-plan --earthworks --haulers 3` or open the interactive comparison. From the source checkout, use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce`. The CLI writes `builds/build-plan/bunker/result.json`. The calculations below appear in `details.earthworks`.

The [synthetic enclosure](../examples/bunker/synthetic-bunker01.json) has a rectangular excavation 6 m by 5 m and 3.65 m deep. Consider the demanding case of covering that rectangle from a single axis centered along one side. With frontage F, perpendicular span S and offset d between the axis and the near edge, the required horizontal radius at the far corner is

```text
R = sqrt((F / 2)² + (S + d)²)
```

| Frontage | Span | Optimistic minimum R | Depth at that radius |
|---:|---:|---:|---:|
| 6 m | 5 m | 5.831 m | 3.65 m |
| 5 m | 6 m | 6.500 m | 3.65 m |

The diagram uses d = 0 solely to bound the arithmetic from below. No machine location is proposed. The real offset needs support, surcharge, ground and temporary works review. The calculation excludes sloping sides, changes of position, obstacles, swing limits and support hardware. Reach at full depth can be much smaller than maximum horizontal reach. The software keeps `reachAtCutDepth_m` unknown for all manufacturer references.

## Check which limits are known

Values below are for the cited configurations, consulted 2026-12-18. Each maximum describes its own pose. A machine with a larger depth, reach and dump height than each individual requirement can still miss the far corner or collide during loading.

| Configuration | Max depth | Max reach | Ground reach | Max dump height |
|---|---:|---:|---:|---:|
| [OCE catalog placeholder](../hardware/catalog/equipment-database.json), APP-EXC-UTILITY-DIG | ~2.5 m | Unknown | Unknown | Unknown |
| [Hitachi ZX85-6EB, 2.12 m arm, p. 2](https://www.hitachicm.com/content/dam/hitachicm/eu/en/docs/DATA_SHEET_ZX85-6EB.pdf#page=2) | 4.61 m | 6.92 m | Unknown | 5.51 m |
| [Volvo EC230 Electric, 5.7 m mono boom and 2.9 m arm, pp. 4 and 7](https://www.volvoce.com/-/media/volvoce/global/products/electric-machines/electric-excavators/brochures/ec230-electric/product_guide_ec230_electric_stagev_en_21_20061489_b.pdf#page=7) | 6.73 m | 9.93 m | 9.77 m | 6.65 m |

Volvo also gives 6.54 m depth for a 2.44 m level bottom. This single figure cannot describe the 5 m or 6 m span. [Wacker Neuson’s DW15e dimension table, row H1](https://www.wackerneuson.com/cemea/products/dumpers/wheel-dumpers/dw15e/dimensions/tab) lists skip heights of 1.408 m for the high-tip variant and 1.340 m for the swivel variant. These remain context. A loading lip, tool orientation, material flow, machine separation and required clearance have yet to be established. The planner never uses H1 as the required dump height.

## Test a synthetic working-range chart

The optional `--excavator-case FILE` adds a separate hypothetical candidate. It also supplies the offset and dump height for comparing each reference against the same demands. It cannot attach a new chart to a published machine or change the equipment kit. The JSON object has exactly these fields.

| Field | Meaning |
|---|---|
| `synthetic` | Boolean true |
| `axisOffset_m` | Positive relative offset for both frontage comparisons |
| `dumpRadius_m` | Positive fixed horizontal radius for the lift comparison |
| `dumpHeight_m` | Positive elevation demand above the grade datum, including any caller assumptions |
| `nominalEnergy_kWh` | Positive nameplate amount for the separate INPUT energy comparison |
| `workingRange` | Array of 2 to 512 rows in strictly increasing elevation order. Each row contains exactly `elevation_m`, `inner_m` and `outer_m`. Radii satisfy 0 ≤ inner < outer |

All numbers must be finite. The software caps absolute input magnitudes at one million. The origin is a relative grade datum. Keep location identifiers and site data out of the file.

To reproduce the interpolation regression with artificial test numbers, run these commands from the repository root. The fixture exists solely to exercise numerical boundaries. It supplies no dimensions for a real machine or site.

```sh
mkdir -p builds/excavator
PYTHONPATH=src python3 -c 'import json; from tests.test_excavator import fixture; print(json.dumps(fixture()))' > builds/excavator/fixture.json
PYTHONPATH=src python3 -m open_construction_equipment build-plan --earthworks --haulers 3 \
  --excavator-case builds/excavator/fixture.json --output-dir builds/excavator/fixture-run
```

Inspect `workingRange.frontages.length.caseCoverage` and `workingRange.frontages.width.caseCoverage`. The same chart gives `REVIEW_REQUIRED` for the length frontage and `RANGE_CONFLICT` for the width frontage. The latter needs a larger radius than the artificial chart allows.

The model assumes a continuous annular band at each elevation and linear changes between adjacent rows. It checks the following intervals.

- **CUT** requires every radius from the near edge to the far corner throughout the height from the bottom to grade.
- **LIFT** requires the supplied dump radius from grade to the demanded height. Both stages include grade. An open radial path at grade is an assumption of this simplified model.

For each interval the software checks every interior chart row and both endpoints, interpolating only between supplied rows. This captures the extrema of each linear margin. Negative inner or outer margins record a conflict. Missing coverage records `INCOMPLETE_CHART` when no known conflict exists. If both occur, the report retains both lists. `REVIEW_REQUIRED` means the arithmetic found neither. The calculation cannot check joint trajectories, continuous tool orientation, loads, visibility, tipping, soil forces or clearance to the receiving skip. No pose or motion commands are produced.

The [arm-cycle check](excavator-cycle.md) tests a synthetic articulated path separately. Both example cycles reach all six endpoints. The extended lift still crosses the far wall during interpolation. The check includes receiver rims, release point and arm withdrawal in the modeled scene.

## How much usable energy changes the result

The existing 80 kWh BF-002 allowance is an unmeasured planning input. The sensitivity borrows only a storage window, efficiencies and an input power scale from the [AN-PWR-001 microgrid fixture](../examples/powertrain/synthetic-microgrid.json). It starts each comparison at the top of that window. These parameters do not describe an OEM battery or charger.

- The usable window is (108 − 12) / 120 = 80% of nominal storage.
- At 96% discharge efficiency, delivered energy is 76.8% of nominal. The 80 kWh allowance then needs at least **104.167 kWh nominal** at the displayed precision.
- For a deficit D, the minimum extra input equals D divided by the two efficiencies, 0.96 × 0.96. The lower-bound input time assumes continuous 40 kW and rounds up to a whole second. There is no charging or restart event in the simulation.

The following projections use the [three-hauler levelled case](earthworks.md) with 211 transfers and 632 passes. The [Hitachi data sheet](https://www.hitachicm.com/content/dam/hitachicm/eu/en/docs/DATA_SHEET_ZX85-6EB.pdf#page=2) distinguishes the 100 kWh standard pack and optional 33 kWh extra. `ZX85-6EB-PLUS` is the planner’s label for this [133 kWh combination](https://www.hitachicm.com/eu/en/machinery/excavators/medium-excavators/product.zx85-6eb/). `EC230-264` refers specifically to the Volvo guide above.

| Energy comparison | Nominal | Delivered under these assumptions | Full-run deficit | First transfer beyond budget | Confirmed receipts |
|---|---:|---:|---:|---:|---:|
| OCE-EXC-01 | 30 kWh | 23.040 kWh | 56.96 kWh | 61 | 58 |
| ZX85-6EB | 100 kWh | 76.800 kWh | 3.20 kWh | 203 | 200 |
| ZX85-6EB-PLUS | 133 kWh | 102.144 kWh | 0 | None | 211 |
| EC230-264 | 264 kWh | 202.752 kWh | 0 | None | 211 |

**Design consequence.** Even a nominal 20 kWh surplus can become a 3.2 kWh shortfall in this sensitivity. The larger options cover the assumed allowance but give no evidence about the physical duty. Before changing the open design, compare actual duty traces, auxiliary demand, reserve, temperature, peak power, added mass and support reactions. The planner leaves the original catalog deficit and all human gates intact.

## Reading the holds

`excavatorEnergy.cases` contains an independent `oneChargeReplay` per capacity. Each uses the same excavator workload and uninterrupted hauler energy. The fixed allowance is divided evenly across bucket passes, so changing the skip recalculates the pass allocation. The model funds entire transfers. An energy hold occurs at the proposed start of the first transfer that would exceed the available energy. The remaining energy cannot be used for part of that load.

Choose a hauler pack in the browser or inspect `fleetEnergy.haulerProfiles` to apply a separate per-vehicle haul budget at the same time. The [whole-fleet comparison](earthworks.md#one-charge-for-the-fleet) shows when energy calls for more haulers than loading throughput does.

At the OCE hold with three haulers, 58 receipts confirm 37.7 m³. Two loads already underway account for 1.3 m³ in doubt. The remaining 97.875 m³ is unassigned. A hauler returning exactly at a proposed start gets credit first, unless its receipt is lost. An earlier or simultaneous missing receipt takes priority over the energy check. A later requested loss remains unobserved. Upstream exclusions or site rejection block both replays before the first transfer. Neither replay restarts automatically.

The main `replay` still assumes uninterrupted energy, and its work-package gaps remain independent of the capacity comparisons. A complete projection cannot clear the [BUNKER-01 safety gates](../projects/bunker01/safety.md). This study uses Python standard-library arithmetic and the [existing earthworks scheduler](../src/open_construction_equipment/earthworks.py). See the [range and energy source](../src/open_construction_equipment/excavator.py) and [tests](../tests/test_excavator.py).

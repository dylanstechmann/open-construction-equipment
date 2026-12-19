<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Excavation fleet purchase and rental comparison

[Open the offline cost comparison](build-plan.html#earthwork-costs) · [Staged excavation and water control](temporary-works.md) · [Native machine handoffs](earthwork-mission.md)

**AI-assisted hobby study. Owner review pending.** This comparison prices the staged dig for the non-habitable utility enclosure. It replays excavation, haul, returns, support checks and pumping for each fleet using the same synthetic scope. It includes three separate staff allowances, machine acquisition or hire, mobilization, wear and electricity. Prices and equipment lifetimes are editable scenario inputs. Equipment suitability, legal supervision and physical operation remain subject to site and engineering review.

## What changes the result

The [reference case](../examples/earthworks/synthetic-earthwork-costs.json) compares one through six haulers. The four displayed fleets illustrate the availability and cash trade.

| Haulers | Last verified return in replay | Returns | Least cash for one cut |
|---:|---:|---:|---:|
| 1 | Held before fleet completion | 137 of 215 | Unpriced |
| 2 | 24,796 s | 215 of 215 | $5,387.81 |
| 3 | 18,888 s | 215 of 215 | $5,034.32 |
| 4 | 18,832 s | 215 of 215 | $5,312.91 |

At the input rates, the third hauler shortens the shift enough that savings on other equipment hire and staff time exceed its hire charge. The fourth saves 56 seconds and increases cash outlay by $278.59. The same example with a latest return of 18,850 s excludes the slower three-hauler fleet and ranks four first.

For 100 identical cuts, the least-cash scenario still uses three haulers. It rents the excavator and buys the haulers and temporary works kit. Modeled campaign cash is $479,543, or $4,795.43 per completed cut. For this fleet, temporary works purchase first matches or beats rent at 74 cuts. Haulers first meet that condition at 100. Each asset also has a maximum cumulative site reservation in the fixture. An owned option beyond that allowance drops out of the selected campaign.

## Use and reproduce

```sh
oce build-plan --earthworks levelled --haulers 3 --repeats 100 \
  --mission-case examples/earthworks/synthetic-native-mission.json \
  --temporary-works examples/earthworks/synthetic-temporary-works.json \
  --earthwork-costs examples/earthworks/synthetic-earthwork-costs.json \
  --output-dir builds/earthwork-costs --json
```

In a source checkout use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce`. Compare candidates under `details.earthworks.costStudy`. The worksheet's `haulerCounts` chooses the trial fleet sizes. The ordinary `--haulers` option still selects the mission shown in detail. Each candidate recomputes its own stage windows and pumping cutoff. Edit `latestReturn_s` to compare a required completion time. The worksheet identifies the mission revision and both energy cases so rates cannot silently follow a change in modeled equipment. In the offline planner, the staged mission, density, skip and repeat controls update the cash comparison.

## How cash and work are accounted for

- Every comparable run must confirm and return all scheduled loads, clear all stages and meet any deadline. A missing return, unresolved support inspection, shared power outage, energy shortfall or similar hold leaves the fleet unpriced. Completed work and in-doubt material remain visible in the mission ledger.
- The excavator's active time covers loading. A hauler's active time covers its loaded-through-return interval, while its assigned time also includes the loading bay. The quoted cash model keeps every unit onsite from stage setup to the final return. The temporary works kit includes shoring, the duty and standby pump, alternate supply and instruments.
- Rental uses whole billing blocks that round the full reservation up per unit. Purchase uses one upfront acquisition plus dispatch and active wear per cut. For temporary works, the example charges wear over the full reservation. Every ownership option must fit the declared useful reservation allowance for all repeats. Fleet supervision, competent excavation inspection and water monitoring each cover the entire shift in this fixture.
- Mobile charging pays to restore the scenario's 80 kWh excavator and 36 kWh fleet allowances through the declared charge and discharge efficiencies once. Battery nameplate capacity limits the run and does not set the electricity bill. Pump energy applies declared input watts to modeled effective pumping time, estimated from each pump's discharged volume and available flow. The pumping example gives 7.73 kWh for the three-hauler cut. Actual pump head, power and cycling require test evidence.
- Money is input in USD cents. Each hourly cost line rounds up to the cent, and cash is compared in whole cents. A purchase option costs acquisition plus the repeated dispatch and wear. A rental option costs repeated hire and dispatch. Shared staffing and energy are added once per cut, and equal campaign totals retain all tied fleets.

The comparison assumes the same scope, rate and starting energy for each cut. It uses undiscounted cash with zero recovery value, one acquisition per role if service allowance covers the campaign, and hourly hire that excludes staffing and electricity. Financing, taxes, storage between projects, recharging time between cuts, equipment overhaul or replacement, materials beyond the equipment package, and construction after excavation are outside the model. No market quotations or cost of building the enclosure enter the result.

The U.S. Army Corps of Engineers separates construction equipment ownership and operating expense and treats eligible standby separately. The GAO cost guide describes testing estimate sensitivity to specific inputs. The example uses its own cash and booking rules. References consulted 2026-12-19. [USACE equipment cost methodology](https://www.publications.usace.army.mil/Portals/76/Users/182/86/2486/EP%201110-1-8_RV1-12.pdf#page=12) · [GAO cost estimating guide, chapter 11](https://www.gao.gov/assets/gao-20-195g.pdf#page=146)

[Cost model](../src/open_construction_equipment/earthwork_costs.py) · [Regression tests](../tests/test_earthwork_costs.py)

<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Ground investigation and storey monitoring

[Open the mansion replay](build-plan.html#ground-monitor) · [Material and equipment planner](build-plan.md)

**AI-assisted hobby study. Owner review pending.** The mansion route traces equipment, observations and reviews from site investigation through staged loading. The example reads anonymous synthetic observations and holds on an unexplained ground indication or an uncertain monitoring result. Sinkhole risk, bearing, foundation selection and permission to load remain open.

## Equipment and evidence

| Work package | Equipment and sourcing | Evidence the next stage needs |
|---|---|---|
| SURVEY | Utility locator, survey levels or total station, targets and survey rover for positioning support. Source utility records and survey control through the responsible organizations. | Traceable site control, independent benchmarks outside the area of influence and documented utility conflicts |
| GEOPHYS | Specialist survey service with a method suited to the ground and investigation depth. Examples include resistivity arrays, GPR antennas, seismic geophones and microgravity instrumentation. | Mapped coverage, anomalies, depth sensitivity and blind areas. Conductive soils can limit radar penetration. Similar readings can come from different subsurface features |
| BORINGS | Specialist bore or core rig, sample and core handling, logging equipment and laboratory services. | Evidence tied to a specific zone and sampled profile. Borings observe local conditions. Lab records need sample identity and test scope |
| WATER-BASE | Observation wells, isolated piezometers and loggers sourced as calibrated instrument systems. An observation well and a piezometer assigned to a specific horizon answer different questions. | Water baseline and monitored horizon. Future review needs seasonal records and the effects of drainage, excavation and pumping |
| GROUND | Investigation reports, survey control and interpretation by the responsible engineers. A potential void indication needs independent evaluation even when a different channel is quiet. | Ground model and unresolved anomalies for foundation and temporary works design |
| MON-BASE and CHECK-n | Stable external reference, targets on designated points and level or total station with calibrated instrumentation. The rover can assist with target identity and traversal. | Repeated point identities, elevations, uncertainty, reference drift and groundwater trends, reviewed before adding the next storey |

Design the project-specific mounts, cable protection, labels and instrument enclosure interfaces after equipment selection. Existing shop capability can support enclosure and fixture fabrication when reviewed. Sensing assemblies, calibration, drilling and testing services remain outside the synthetic kit subtotal. Machines can collect and relay readings. Specialist interpretation, site authority and control over any future release remain with qualified people. Sources consulted 2026-12-18. [FHWA geophysical investigation in karst, pp. 12-7–12-13](https://www.fhwa.dot.gov/engineering/geotech/pubs/nhi16072.pdf#page=533) · [FHWA stable-reference example, p. 15-3](https://www.fhwa.dot.gov/bridge/tunnel/pubs/nhi09010/tunnel_manual.pdf#page=463) · [FHWA groundwater instrument distinctions, pp. 15-34–15-35](https://www.fhwa.dot.gov/bridge/tunnel/pubs/nhi09010/tunnel_manual.pdf#page=494)

Subsurface drilling and area geophysics are complementary. A geophysical anomaly can have several explanations, and a bore samples only the material it intersects. Surface movement monitoring shows displacement at observed points and times. Its readings supply no observation of a hidden cavity. Groundwater changes are an independent input because altered drainage or pumping can affect sinkhole-prone ground. [USGS sinkhole overview](https://www.usgs.gov/water-science-school/science/sinkholes) · [USGS publication record for a resistivity field comparison](https://www.usgs.gov/publications/challenges-using-electrical-resistivity-method-locate-karst-conduits-a-field-case)

## Run the example

From the repository root, use the installed CLI or substitute `PYTHONPATH=src python3 -m open_construction_equipment` for `oce`.

```sh
oce build-plan --project mansion --site-case A \
  --ground-case examples/mansion/synthetic-ground.json \
  --output-dir builds/mansion-ground --json
```

The first epoch needs human review. The second has a synthetic differential movement estimate of 2.8 mm. The conservative range of 2.2 to 3.4 mm crosses the fixture's 3 mm limit. The replay records `DIFFERENTIAL_UNCERTAIN` at CHECK-2, which propagates to LEVEL-3, roof and fit-out work, and handover. Later inputs remain available in the example but the replay credits no observations after the first hold. These values exercise the logic. Site-specific thresholds, sampling locations, test selection and observation timing require qualified design.

The offline HTML file includes additional cases for a geophysical anomaly, unstable reference, missing mark and readings within the supplied limits. Site cases B and C hold at GROUND. Excluding a machine required for the investigation also holds at GROUND. The independent foundation load comparison remains available with `--foundation`.

The [concrete replay](concrete-flow.md) accepts this investigation as a separate prerequisite when the CLI uses both inputs. A hold at GROUND prevents its first batch. A hold after foundation placement remains at its own monitoring stage.

## Input format

The [synthetic example JSON](../examples/mansion/synthetic-ground.json) is an arithmetic fixture. The CLI accepts only the fields below. It accepts no addresses, coordinates, permit evidence, reviewer details or release flags.

| Top-level field | Accepted values |
|---|---|
| `synthetic` | Boolean true |
| `zones` | 1 to 32 entries, identified in the report by position. Each has `geophysics` (MISSING, INCONCLUSIVE, NO_INDICATION, or ANOMALY), `boring` (MISSING, INCONCLUSIVE, PROFILE_LOGGED, or VOID_INDICATION) and `laboratory` (MISSING, INCONCLUSIVE, or RESULTS_LOGGED) |
| `limits` | Four positive comparison values named `reference_mm`, `water_m`, `movement_mm`, and `differential_mm` |
| `baseline` | One epoch containing exactly `reference`, `water` and `marks` |
| `levels` | A list of zero to the requested number of storeys. Entry positions start at storey 1. Use a null or omit trailing entries to represent missing epochs |

Each sensor reading contains `value` and nonnegative absolute `uncertainty`. Use mm for the relative survey elevations and m for water levels. Signed elevations are allowed. Input magnitudes are bounded at 1,000,000 in their respective units. A null reading indicates unavailable data. The baseline defines 2 to 16 marks using IDs P1 through P16. A later marks map can omit an expected reading. An unknown ID is an input error. Every supplied epoch is validated before calculation, including epochs that a hold would prevent replaying.

## Arithmetic and hold behavior

1. Review the simulated evidence by zone. An anomaly, void indication, missing or inconclusive result, or separate site rejection or review blocks the replay before design. A simulated profile and a quiet scan leave `voidsExcluded` false.
2. Establish the baseline after foundation installation and before the first modeled storey. Keep external reference control through all earlier site works. Missing baseline readings hold the replay at MON-BASE. This baseline measures the effect of subsequent loads. It supplies no pre-construction displacement history.
3. Compare each reference and water reading with its baseline. Use the sum of the two stated uncertainties as the maximum error of each difference. An unstable or missing reference makes the movement calculation unavailable. It is checked independently and never subtracted to hide movement shared by the observed points.
4. Subtract each current mark elevation from its own baseline. Positive movement is downward. Compare the absolute movement at each mark and the difference between each distinct pair. For an absolute change of magnitude d and combined uncertainty u, the bounds are max(0, d − u) and d + u. The differential uses the largest lower and upper bounds across the pairs. The report identifies the pair producing the upper bound. Distances, tilt and angular distortion require additional geometry and engineering interpretation. [USACE shallow foundations manual](https://publibrary.sec.usace.army.mil/api/download?filename=EM+1110-1-1905_Geotechincal+Design+of+Shallow+Foundations+on+Soils_2025+07+22+-+Final.pdf&id=54658636-77d2-48df-f26b-5295a01899a7&preview=true#page=27)
5. Hold if the lower bound exceeds the supplied limit, if only the upper bound exceeds it, or if a required reading is unavailable. Bounds at or below the limit go to review. A conflict in the optional foundation screen also holds the affected stage. The first hold freezes later simulated reviews. Resolving a real observation requires documented disposition and an accountable release. [FHWA example of instrumentation review and response, pp. 15-40–15-41](https://www.fhwa.dot.gov/bridge/tunnel/pubs/nhi09010/tunnel_manual.pdf#page=500)

The `details.groundMonitor` report includes the zone evidence, first hold, reason codes and evaluated stage metrics. It includes no timestamps or modeled delay, sensor motion, rate, angular distortion, instrument noise distribution, or foundation response. A reading can arrive physically late or with an unknown epoch in a future interface. This solver trusts the synthetic epoch ordering and explicitly treats absence as missing evidence. All physical loading flags remain false.

[Monitoring source](../src/open_construction_equipment/ground_monitor.py) · [Regression tests](../tests/test_ground_monitor.py) · [Site privacy and screening](geohazard-rural.md)

The [frame shop replay](frame-shop.md) consumes these staged monitoring results after each inspected steel kit is placed. An unresolved movement review keeps the next kit unplaced while preserving prior shop and site records.

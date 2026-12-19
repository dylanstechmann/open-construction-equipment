<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Excavator arm and receiver geometry

[Compare the cycles offline](build-plan.html#excavator-cycle) · [Native handoff replay](earthwork-mission.md) · [Range and energy comparison](excavator.md) · [OCE-EXC-01 design study](../hardware/exc01/README.md)

**AI-assisted hobby study, owner review pending.** This simulation exercises parts of EXC-D01 and EXC-D05 for the non-habitable BUNKER-01 concept. It traces a synthetic slewing boom, stick and bucket from one low corner of the modeled cut, through the load transfer to a stationary hauler, and back to the start. It produces geometry evidence for the simulator. Physical excavation, equipment pairing, fabrication and autonomy remain unresolved.

## A lift path can miss even when both poses reach

Both example files use the same synthetic arm, cut, receiver and work revision. The extended cycle interpolates joint angles toward a farther lift target. All six endpoint poses clear the declared geometry. At a quarter of the way from dig to lift, the stick crosses the far wall. The reverse leg also crosses the wall. The retracted cycle lifts toward a closer target and clears all six modeled sweeps.

| Selected case | Geometry result | Connected synthetic mission and concrete |
|---|---|---|
| Retracted lift | Full modeled cycle clears the declared solids | With the unchanged three-hauler energy and receipt assumptions, 211 loads are confirmed. The separate concrete replay places 17.6625 m³ |
| Extended lift | Far-wall interference during dig to lift and return to dig | No load is admitted. No concrete batch starts |
| Shorter linkage, offline variation | The wrist target at the low corner is outside the two-link reach | Work dependent on BW-008 holds |
| Raised receiver rim, offline variation | The release point falls outside the reduced opening | Work dependent on BW-008 holds |

The binding lower bound in the retracted fixture is approximately 1.75 mm **above** the synthetic 80 mm clearance input. Both are numerical results of this simplified scene. They supply no physical clearance requirement or support setback. The offline viewer shows stored endpoint and witness poses and the box outlines in an oblique projection. The underlying clearance test is three-dimensional.

The earlier radial-chart, manufacturer maximum and energy studies remain independent. Volvo's guide illustrates that maximum reach, maximum depth and dump height are different positions. Its separate arm-end lift charts specify the applicable linkage, range, elevation and orientation. HSE guidance explains why plant loading near an excavation changes collapse risk. These sources were consulted on 2026-12-18. They inform review questions. The fictional links, capsule radii, receiving box and angles do not come from an OEM specification. [Volvo EC230 Electric guide, pp. 6–9](https://www.volvoce.com/-/media/volvoce/global/products/electric-machines/electric-excavators/brochures/ec230-electric/product_guide_ec230_electric_stagev_en_21_20061489_b.pdf#page=7) · [HSE excavation guidance](https://www.hse.gov.uk/construction/safetytopics/excavations.htm)

## Reproduce and inspect

Run from the repository root. Use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce` in a source checkout.

```sh
oce build-plan --arm-cycle examples/earthworks/synthetic-arm-cycle.json \
  --output-dir builds/arm-cycle/retracted
oce build-plan --earthworks --haulers 3 \
  --arm-cycle examples/earthworks/synthetic-extended-arm-cycle.json \
  --mission-case examples/earthworks/synthetic-native-mission.json \
  --concrete-flow examples/concrete/synthetic-bunker.json \
  --output-dir builds/arm-cycle/extended
```

The report appears at `details.excavatorCycle`. Each motion row has a state, the closest sampled witness and a conservative lower margin when the full interval clears. Witness fractions describe interpolation between modeled joint positions. They have no relation to travel time. A negative sample margin indicates violation of the capsule clearance test. It does not measure penetration depth. Individual waypoint reasons distinguish unreachable or singular targets, joint limits reached, and proximity to declared solids. The wrist-distance comparison includes the minimum and maximum distance of the planar link pair before enforcing joint limits.

The input JSON uses anonymous relative coordinates. The excavator pivot is centered at x = y = 0, with z above the synthetic grade datum.

| Fields | Meaning |
|---|---|
| `schema`, `synthetic`, `revision` | Use the example schema and true. The anonymous work revision must match the optional mission case |
| `frontage`, `axisOffset_m` | Choose the length or width of the BUNKER-01 cut to face the arm. The near wall lies on positive x |
| `clearance_m`, `digPitch_deg` | Additional capsule clearance and global bucket pitch at the derived low corner target |
| `arm` | Pivot height and three lengths and capsule radii in boom, stick and bucket order. Limits specify slew and relative boom, stick and bucket angles. Choose one signed stick branch |
| `receiver` | Stationary box spans in x and y, bed and rim elevations, and wall thickness |
| `obstacles` | Up to 16 anonymous boxes with low and high bounds. The fixture represents carrier and cab envelopes separately |
| `waypoints` | Lift, approach, tip, clear and return tool tip positions and global bucket pitches. The software appends the leg from return to the derived dig pose |

The representative dig point is inset from the two far walls and the floor by the bucket capsule radius plus twice the additional clearance. One point and one connecting cycle are covered. A full excavation coverage and staged soil removal model would need many additional targets.

The virtual cut solids include the floor and vertical walls of an already-empty rectangular void. The standalone building geometry supplies the void dimensions. These surfaces supply no shoring, vehicle support or soil model. The receiver has a separate bed and four rims. The release-point check projects a vertical line to the bed from within the reduced opening and checks the boom, stick and declared extras along that line. The releasing bucket is excluded from the drop-line check. At the return waypoint the arm also clears the stationary receiver footprint in plan view. Material flight, pile growth, spillage, hauler maneuvers and load capacity require separate evidence.

## How the sweep is checked

The inverse geometry maps each tool tip and pitch through the same rigid bucket offset to a wrist, then solves the two-link boom and stick on one elbow branch. Positive pitch raises a link from the horizontal. The model interpolates the four chosen joint angles directly between waypoints. Link speeds, acceleration, actuator stroke and hydraulic coupling are outside the model. The arcs are defined solely by this interpolation. Capsule radii represent simple envelopes around the three link axes.

At any sampled pose the distance from a capsule axis to a box is the minimum Euclidean distance along the axis. Splitting the segment where it crosses the box's coordinate planes makes the squared distance quadratic within each interval. The checker also screens nonadjacent boom and bucket contact in the arm’s plane.

An endpoint contribution travels at most the link length times the sum of the absolute slew-angle change and that link's absolute pitch-angle change, in radians. Sum those bounds up the chain for each endpoint. Over half an interval, that bound limits how far any point on the capsule axis can deviate from its midpoint position. A midpoint gap exceeding the displacement bound and numerical allowance clears the whole interval under the model. Otherwise the checker subdivides it, records a conflicting sample, or reports unknown clearance at the subdivision limit. Unknown clearance holds the selected work. This software uses floating-point arithmetic and a small numerical guard.

The [loaded-arm study](excavator-load.md) uses the same solved joint path to evaluate gravity moments, ideal cylinder pressure and two-track contact. Changing spoil density can hold a path that still clears the geometry.

## What changes the equipment decision

A geometry hold attaches to BW-008 and follows the dependency graph into haulage and concrete. An optional mission case with a different work revision stops before the first reservation. A clear sweep leaves the independent control, energy, protection, load and receipt checks in place. The simulated mission still needs a separate tool-clear observation after loading.

| Evidence needed next | Supplier or design input |
|---|---|
| Reach and joint travel | Pivot locations, full actuator stroke limits, coupler and tool envelope, slew restrictions, configured mass and agreed pose datum |
| Loaded boom and chassis | Pose-specific load chart or reviewed load cases, tool plus payload mass, duty trace, structural and stability evidence and ground reactions |
| Receiver separation | Actual rim and cab envelopes, material release path and payload distribution, positioning tolerance, departure clearance and sensing |
| Excavation protection | Site surveys, ground support and surcharge review, temporary works, independent protective functions and verified exclusion |

The [BUNKER-01 quality gates](../projects/bunker01/construction/quality-gates.csv) keep utility clearance, ground and groundwater, temporary works, and spoil acceptance open. The path calculation supplies no movement or actuation interface. [Simulation source](../src/open_construction_equipment/excavator_cycle.py) · [Regression tests](../tests/test_excavator_cycle.py) · [Independent protection decision](decisions/ADR-0002-independent-safety-and-simulation.md)

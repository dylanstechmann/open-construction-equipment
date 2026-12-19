<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-HAUL-01 · Site hauler design study

**R0 fleet placeholder · AI-assisted hobby study · owner review pending.** The [fleet register](../../projects/bunker01/construction/fleet-register.csv) marks BF-003 as missing. Its work includes BW-009 spoil handling and BW-016 backfill support. No vehicle, route, payload, equipment pairing or manufacturing process has been approved.

## Resolve the running gear before costing a prototype

The [robot interface register](../../projects/bunker01/construction/robot-interface-register.csv) labels RI-009 a wheeled concept. The [equipment database](../catalog/equipment-database.json) leaves the general description open to tracks or wheels, but its part usages count two track modules. Its showroom uses tracks as well. The [fleet comparison](../../docs/earthworks.md) uses the tracked catalog subtotal and a separate published wheel-dumper skip volume for sensitivity. These inputs cannot establish a common design.

An engineering comparison needs loaded and empty mass distributions, turning and braking cases, surface bearing and disturbance, grade, rolling resistance, steering effort, maintainability and measured duty. The wheeled alternative needs its own steering, wheel, tire and driveline definitions. The tracked option needs track reactions, turning resistance, tensioning, drive sizing and wear evidence. Neither has a validated route. Keep the choice open when comparing timings.

## What the shop estimate covers

Run `oce build-plan --earthworks --haulers 3 --json`. In `kit.selections`, find OCE-HAUL-01 and read `parts_per_unit` before using the combined `kit.parts` totals. Several machines share part identifiers. The per-unit catalog arithmetic gives 51 fabrication hours and 86 assembly hours. A three-hauler fleet counts 153 and 258 respectively, before resolving omissions. These are effort assumptions, with no lead time, capacity or delivery commitment.

| Catalog input per vehicle | Sourcing hypothesis | Open design and fabrication questions |
|---|---|---|
| 2 × PART-STEEL-CHASSIS-DECK | Shop fabrication from plate and structural hollow-section stock | The two entries stand in for a chassis and a skip. Each needs its own geometry, load cases, joints, fixtures, distortion limits, inspection and material records |
| 2 × PART-TRACK-MODULE | Buy or fabricate | Supplier envelope and service information, track retention, drive interfaces, turning loads and inspection access |
| 2 × PART-ELC-MOTOR-15KW and 2 × PART-ELC-INV-96V | Buy motor assemblies and integrate drive electronics | Torque and speed demand, thermal duty, braking and isolation, environmental qualification and recovery |
| 1 × PART-BAT-LFP-PACK | Buy or integrate | Usable energy, peak current, charging, fault protection, retention and thermal limits |
| 2 × PART-HYD-CYL-HEAVY | Buy | Tipping geometry, load retention, synchronization, hydraulic power and controlled recovery |
| 1 × PART-CTL-PLC-OPEN and 1 × PART-SAF-ESTOP-CHAIN | Integrate sequencing controls and purchase independent protective components | Separate command authority, protective sensing, fault containment, diagnostics and independent verification |

The catalog assigns MAT-STEEL-A36 and MAT-STEEL-HSS-A500 to the generic deck. The upstream [ore or scrap route](../../docs/build-plan.md#material-and-fabrication-routes) ends in received stock. Future chassis and skip drawings would need separate mill records, stock allocations, cut and form definitions, joint qualification and dimensional inspection. The listed cutting, press-brake, welding and electrical inspection tools describe shop categories only.

The eight part families omit dedicated lines for a hydraulic power supply, load-holding circuit, pivot hardware, independent service and parking brakes, load measurement and route perception. An assembly purchased with integrated functions would still need supplier evidence. Sharing a pump identifier with another machine in the broader kit would not allocate a pump to this vehicle. The subtotal cannot price a complete machine.

## Material handoff and supervision

The [excavator study](../exc01/README.md) calls for a receiving-machine identity and material receipt under EXC-D05 and EXC-D06. The current ledger records the hauler number, material lot, transfer number, reserved volume and expected receipt time. The [native handoff replay](../../docs/earthwork-mission.md) distinguishes matched destination receipts from verified empty returns. An unconfirmed return keeps the hauler assigned. These additional inputs remain necessary for an automation review.

| Interface | Evidence still missing |
|---|---|
| Excavator to hauler | Positive identification of the receiving unit, allowable load, scale calibration, fill distribution, machine separation and an independently verified loading envelope |
| Hauler to receiving area | Material classification, accepted destination, route occupancy, surface condition, stability and containment throughout discharge |
| Supervisor to machine | Authority arbitration, operator priority, communications loss, protective response, controlled recovery and prevention of duplicate acknowledgements |
| Receiving area to BW-016 | Evidence of disposition or reuse, traceable quantities and specialist backfill acceptance |

The [excavator cycle study](../../docs/excavator-cycle.md) adds a stationary bed and four rims, an independent cab envelope and an arm withdrawal check. It gives a geometry input for the native handoff study. The real skip profile, loaded stability, travel route and receiving capacity remain open.

BG-006 and BG-007 in the [quality gates](../../projects/bunker01/construction/quality-gates.csv) remain unresolved. The planner proposes machine supervision. It provides no autonomous driving, tipping, humanoid fallback, acceptance or restart authority. [ADR-0002](../../docs/decisions/ADR-0002-independent-safety-and-simulation.md) keeps independent protection separate from simulation.

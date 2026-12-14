<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Service-bay engineering study

[Open the replay](acms-workcell.html#workcell) · [Open the dimensioned rack section](../projects/acms01/cad/service-bay-section.scad) · [Download the cutaway mesh](service-bay-cutaway.glb)

This ACMS-01 study asks whether a maintenance crawler can reach, withdraw, and replace an HVAC cartridge through a permanent service aisle. The model connects the access route, tool stroke, cartridge envelope, and rack opening to the decisions the controller makes. The cutaway also exposes the electrical, water, and air runs behind the rack. All inputs and outcomes are synthetic and AI-assisted.

![Blender cutaway of the crawler after withdrawing the cartridge from the service rack](service-bay-preview.jpg)

*The nominal replay after withdrawal. The green cartridge is carried on the fork head, the rack opening is clear, and service is isolated.*

## Construction and maintenance sequence

1. An OCE-CTL-01 carrier proxy delivers HVAC-001 from the depot. A receipt transfers custody to a fixture at the shared pad. After the carrier clears the zone, the overhead installer collects and seats the cartridge. A modeled connection check starts the service.
2. A simulated condition signal initiates a maintenance job. The controller isolates the service. The crawler checks the aisle approach, docking turn, lateral alignment, heading, and tool travel before reaching under the original.
3. The fork head and original cartridge withdraw together through the opening. The crawler turns with the cartridge, returns to the handoff pad, and exchanges the original for the staged replacement.
4. The crawler drives the loaded approach and turn, then seats the replacement through the same opening. Simulated seat and connection confirmations allow restoration after the tool retracts and the crawler clears the bay.

| Scenario | Result in the model |
|---|---|
| Nominal lifecycle | The fork passes the rack sill with a 30 mm clearance bound against a 20 mm requirement. The crawler replaces the cartridge and clears the bay before service resumes. |
| Blocked service aisle | The displaced crate intersects the straight approach. The crawler remains at the handoff pad with the original seated and service isolated. |
| Obstruction during turn | Both endpoint headings clear the crate. An intermediate heading clips it. The crawler stays at the straight approach pose with the original seated and service isolated. |
| Misaligned cartridge | The docking pose is offset 40 mm and 4° against limits of 20 mm and 3°. The original stays seated and service stays isolated. |
| Failed replacement verification | The replacement is seated and the simulated connection confirmation is missing. Service stays isolated. |
| Unconfirmed equipment handoff | Custody remains with the carrier, the rack is empty, and service stays offline. |
| Delayed handoff receipt | The installer waits outside. The first receipt is missing. A receipt for attempt 1 arrives during attempt 2 and is rejected. The matching receipt transfers custody to the fixture and the lifecycle completes. |
| Lease loss and recovery | The crawler holds its pose with HVAC-001 onboard. A matching observation, reset, and fresh reservation let it finish the swap. The carrier gets the zone only after the crawler exits. |
| Lease loss with conflicting observation | A new report omits the onboard cartridge. The zone stays quarantined, the original stays with the crawler, and service stays isolated with an empty rack. |

## Shared zone and recovery

At the planned pad poses, the carrier and crawler footprints overlap. The coordinator grants one reservation covering the pad, gallery, and installer handling envelope. The plan overlay marks the ground projection of that resource. The parked overhead trolley can sit above it. The project uses one zone and a fixed sequence of requests. Multiple zones, route arbitration, and simultaneous work in independent zones are open engineering questions.

Each reservation has an epoch and an expiry counted in logical ticks. A healthy simulated crawler renews its reservation before motion. Both lease-loss scenarios inject an expiry between moves immediately after withdrawal. The last recorded owner, pose, and custody are retained, and the zone denies the carrier’s request. A fresh observation of the same machine, pose, heading, and onboard serial is required before reset. Reset leaves dispatch disabled. Rearm grants the reconciled machine a new epoch and leaves its pose unchanged until a fresh clearance check succeeds.

The crawler turns toward the apron, drives south, then turns and reverses to its parking position. The clearance check includes the waiting carrier and the returned cartridge on each leg and turn. The coordinator observes the crawler at its outside parking pose before releasing the zone. HVAC-001 and HVAC-002 each have one recorded custodian throughout the replay. The recorded receipt binds the attempt, reservation epoch, serial, source, recipient, and named transfer location. The replay simulates messages and observations with logical ticks. Stopping dynamics, real position sensing, network timing, independent protective controls, and recovery from an unreconciled observation require separate studies.

## Geometry and model limits

The model uses oriented box envelopes for the crawler, running gear, tool mount, fork head, and the carried cartridge. It checks those envelopes against the gallery boundaries, rack, post, and active crate. The modeled opening is 630 mm wide by 460 mm high with a 510 mm wide by 280 mm high cartridge face. The fork head is sized and positioned under the part. The docking check represents the keyed interface with lateral, heading, and reach tolerances. All of these values are scenario assumptions independent of the historical P-1 targets.

A translation along a box axis sweeps out an enlarged box. During rotation, the model checks time intervals and bounds how far any corner can move from each interval midpoint, including off-center parts. Each result reports a conservative clearance lower bound, a sampled pose with its signed separation, and the limiting component and obstacle. A negative sampled separation indicates overlap. An unresolved bound holds the motion. The browser and Godot can show the limiting test pose separately from the actual held pose.

The study starts with a partial shell and routing. The seated envelope is checked during construction. Carrier arrivals and departures, installer moves, the crawler's initial pad entry, and the grounded exchange at the handoff pad are discrete transitions. The fork head represents tool motion and intentional support under the part. Actuator geometry, grasp forces, compliant connections, dynamics, sensor error, source replenishment, and physical verification are outside this model. See the [P-1/P0 plan](../projects/acms01/system/p0-demonstration-plan.md) for the separate T2 gallery and T3 metrology studies.

## Equipment interfaces

| Boundary | What the replay exercises | Research reference |
|---|---|---|
| Site carrier and installer | Exclusive pad access, fixture custody and current-attempt receipt | ACMS-IF-006 supplies the serialized kit handoff precedent. DD09-COORD-001/002 describe reservations and handoffs. OCE IF-MEC-003, IF-MEC-004, and IF-SRV-001 remain candidate interfaces. |
| Building and service equipment | Clearance, access, keyed docking, and removal through a permanent aisle | ACMS-IF-011, ACMS-IF-012, and ACMS-IF-015. P-1 T2 and T3 cover the corresponding gallery and metrology questions. |
| Controller and service | Commissioning, isolation, and verification before restoration | ACMS-IF-025 covers commissioning. P-1 T4 and T10 address faults and multi-machine recovery. |
| Coordinator and equipment | Expiring lease, quarantine, observation, reset and rearm | DD09-COORD-004 and DD09-SAFE-001 describe zone authority and expiry. The [OCE autonomy notes](autonomy.md) distinguish clear, reset and rearm. |
| Returned parts | Return to the handoff pad and modeled exchange | ACMS-IF-028 covers the returned part. |

The [ACMS interface register](../projects/acms01/system/interface-register.csv) owns the research interfaces. The [fleet coordination deep dive](../projects/acms01/deep-dives/09-fleet-autonomy-digital-twin-and-coordination.md) documents the broader design. The [OCE interface control document](../hardware/ctl01/interface-control.md) supplies equipment references, including IF-DAT-002 for the data boundary.

## Run and export

Open [acms-workcell.html#workcell](acms-workcell.html#workcell) directly in a browser. Use **Plan** to see the shared zone and turn footprint, **Bay detail** to see the tool and opening, and **Motion preview** to inspect nine poses on an accepted move. Use **Jump to event** to go straight to a reservation or receipt decision. A dashed outline marks the limiting test pose and a gold outline marks the limiting obstacle. The sidebar uses the selected event's state while the motion slider previews how the equipment arrived at that event.

Run these commands from the OCE repository root (source checkout required; `acms-workcell` exits `2` in wheels). The `--step` index is zero-based and defaults to the final event. Use `acms-workcell --help` for all scenario IDs, including `handoff-retry`, `lease-recovery`, and `lease-unresolved`.

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --study service-bay --scenario nominal \
  --step 10 --glb /tmp/service-bay.glb > /tmp/service-bay.json
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --study service-bay --scenario nominal \
  --step 9 --scad /tmp/service-bay.scad > /dev/null

godot --path projects/acms01/viewers/godot -- --trace /tmp/service-bay.json
godot --headless --path projects/acms01/viewers/godot -- --trace /tmp/service-bay.json --check

PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --study service-bay --scenario lease-recovery \
  > /tmp/service-bay-recovery.json
```

- **Trace and Godot.** The `material-to-mansion/service-bay/1` trace carries named parameters, Z-up orientations in degrees, per-event checks, and motion preview poses. Position units are metres. Each frame's `coordination` object carries the logical tick, reservation, previously observed occupant, custody, transfer receipts, and any recovery decision or observation. Godot 4 and the browser consume the same trace.
- **Blender.** Import the GLB as named, colored meshes. The image above is an orthographic render from the withdrawal snapshot. The export converts model `(x, y, z)` to glTF `(x, z, -y)` and model Z rotation to Y rotation.
- **OpenSCAD.** The sample model opens at the dimensioned rack section in millimetres. Set **View** to **Assembly** to see the same 3D envelopes as the replay at the exported step. The CLI defaults to the assembly view. The rack section shows the nominal seated face for the selected geometry.

Use `--geometry PATH` to run the checks with a path to a JSON file containing a geometry override object. The trace's `parameters` object lists the editable inputs and their current values. For example, edit the opening width to see a part that fits but falls short of the 20 mm margin on each side. The event sequence holds before withdrawal.

```sh
printf '%s\n' '{"opening_width_m": 0.5498}' > /tmp/narrow-opening.json
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --study service-bay --scenario nominal \
  --geometry /tmp/narrow-opening.json > /tmp/narrow-opening-trace.json
```

The render-independent approach borrows an idea from the owner's [living-settlement-sim project](https://github.com/dylanstechmann/living-settlement-sim). See [project notices](../NOTICE.md).

## Research sequence

| Next study | Engineering question |
|---|---|
| [Room assembly](acms-room-assembly.md) | Can the fleet assemble structure and electrical, plumbing, and HVAC in dependency order while preserving a route for future inspection and replacement? |
| Supply and lifecycle | Can the modeled fleet source materials, replenish spares, and return worn parts for refurbishment? Record machine time, material and energy use, interventions, and recovery as inputs to whole-life cost. |

Each study records assumptions, failure cases, interventions, and the corresponding requirement in the [fixed brief](../projects/acms01/BRIEF.md).

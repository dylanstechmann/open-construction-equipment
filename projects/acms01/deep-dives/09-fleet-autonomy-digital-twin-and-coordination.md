<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive 09 - Fleet autonomy, digital twin, and coordination

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

Core question: what software and control architecture keeps many construction and maintenance machines mutually correct, safe, and recoverable on one site, for decades, while ordinary autonomy stays outside the sole protective path?

In scope: site truth and metrology, versioned twin, planning, right-of-way, tolerance closure, error handling, human presence, safety layering, fleet health, data contracts, cybersecurity, simulated commissioning, handover, metrics, and topology. Out of scope: machine design, structural and MEP design, cost modelling (deep dive 08), legal pathway (deep dive 07).

## 2. Inherited constraints

| ID | Constraint | Label |
|---|---|---|
| DD09-C01 | Full autonomy is the target. | target |
| DD09-C02 | Maintenance is a fifth stage, machine-accessible and non-destructive. | target |
| DD09-C03 | Absorb variability; scale from houses to large structures. | target |
| DD09-C04 | Autonomy is ordinary software; the independent protective chain owns protective action. | assumption (OCE ADR-0002) |
| DD09-C05 | Autonomy cannot override e-stop or interlocks; reset does not restart motion. | target (OCE) |
| DD09-C06 | Commands carry units, limits, freshness, and source identity. | assumption (OCE) |
| DD09-C07 | No unprotected people share space with the fleet. | target (BUNKER BR-013) |
| DD09-C08 | No real site; all BUNKER gates unresolved. | TBD |
| DD09-C09 | Present code is simulation-only; a ROS 2 adapter is non-protective. | assumption |

Non-binding items deleted: occupancy, blast, and bunker confined-space rules except where they change maintenance access.

## 3. Labeled assumptions

- AS-01 `assumption`: a monumented control network with redundant stations sees 70% of each work volume.
- AS-02 `target`: pose uncertainty is at most 20 mm (1 sigma) in a released zone and 5 mm at contact after local closing.
- AS-03 `assumption`: every machine publishes a capability manifest and accepts dispatch, including third-party.
- AS-04 `target`: all software is signed and rollback-capable with a tested previous image.
- AS-05 `assumption`: the network is private, segmented, and edge-hosted; motion needs no cloud round trip.
- AS-06 `target`: work packages decompose into tasks with explicit tolerance classes.
- AS-07 `assumption`: maintenance fits machine reach and deep-dive-02/06 access routes.
- AS-08 `target`: one site authority owns frame, map epoch, and zone release.
- AS-09 `assumption`: weather limits are measured at the work face and enforced.
- AS-10 `target`: the twin is append-only, hash-chained, and is the acceptance record.
- AS-11 `assumption`: humans are exceptional in build and controlled in maintenance; rules differ.

## 4. Analysis

### 4.1 Site truth and metrology

The truth model is a frame hierarchy. Level 0 is a site-local metric frame tied to UTM by a similarity transform recording scale and convergence; control math is never done in UTM. UTM scale error is 400 ppm at the central meridian (0.4 m/km), enough to wreck a 5 mm interface (DD09-TRUTH-001).

Level 1 is deep monuments outside the excavation influence; level 2 is secondary stations and wall targets; level 3 is per-task local control with work-face fiducials. Re-observation against three control points precedes each shift and follows any impact (DD09-TRUTH-002). Instruments are checked per ISO 17123-5 (total stations) and ISO 17123-8 (RTK); acceptance follows ISO 4463-1 (DD09-TRUTH-003). Scanners are evaluated with ASTM E3125. Lidar carries the as-built precision claim; photogrammetry gives coverage only (DD09-TRUTH-004, `assumption`). Monuments are checked quarterly (DD09-TRUTH-005, `target`).

| Modality | 1 sigma (assumption) | Role |
|---|---|---|
| Total station, tracking | 1-2 mm + 1.5 ppm | Primary pose and check |
| Lidar, 10-30 m | 3-8 mm | As-built, clearance |
| GNSS RTK | 10-20 mm horizontal | Coarse global pose |
| Odometry, UWB | 1-5% distance; 100-300 mm | Dead reckoning, people |

The drift budget (DD09-TRUTH-006, `target`) allows 10 mm and 0.05 deg per task, with an independent check every 30 minutes or 50 m. Innovation beyond budget forces a hold, not a re-plan.

Commands carry a map epoch. A mismatch holds the machine at the next safe point; it never navigates a stale map (DD09-TRUTH-007). As-built reconciliation compares registered scans against the model and bands the result green, amber, or red by tolerance class.

### 4.2 Model, twin, and change control

The project and asset information models follow ISO 19650-1 and ISO 19650-3, exchanged as IFC 4.3 per ISO 16739-1, with depth set by ISO 7817-1. The twin has design, as-built, live state, and history layers; only the first two are truth.

Versions are content-addressed, signed commits with author and reason. A change moving a safety boundary, access route, or tolerance stack needs a second reviewer and a dependency query over task IDs (DD09-TWIN-001). Machines refuse work whose geometry hash they lack. Rollback to the last accepted commit is rehearsed. The twin claim is "as-maintained within stated survey uncertainty", never "as-designed", and an over-age twin blocks dispatch (DD09-TWIN-002).

### 4.3 Mission planning

Work breakdown items become a typed AND/OR task graph (DD09-PLAN-001): verb, object ID, tolerance class, resource class, prerequisites, hold points, evidence. Released nodes are immutable; re-planning versions the graph. Constraints include precedence, curing dwell, exclusive crane occupancy, energy, access width, and weather windows.

Scheduling runs offline; dispatch is online. Re-planning freezes up to two tasks, lets a loaded machine finish its handover, and never silently changes a tolerance class (DD09-PLAN-002). Each re-plan records trigger, delta, and approver.

### 4.4 Coordination, right-of-way, shared resources

Movement uses a directed lane graph with unit capacity and passing places. Capacity is reserved as a time window, not claimed on arrival, avoiding one-lane deadlock; a fixed global edge order removes hold-and-wait cycles (DD09-COORD-001). Loads transfer only at named handover points, with position, load identity, and custody acknowledged (DD09-COORD-002). Multi-contractor sites share the lane and custody model, with contractor authorities ranked by zone (DD09-COORD-003).

Cranes and hoists hold a token, bound lift plan, jib anemometer limit, and bearing check; no second lift shares the envelope.

Zones are CLOSED, RELEASED, OCCUPIED, or DEGRADED. Only the site authority releases a zone, naming epoch, admitted machines, and human exclusion status (DD09-COORD-004).

Collision defence has three layers: per-machine protective stop by speed reduction or inhibit per ISO 21815-1, supervisory deconfliction by reservation, and site all-stop per ISO 17757. Each layer covers a different failure.

### 4.5 Manipulation and tolerance closure

Manipulation is staged (DD09-MANIP-001): free-space move, guarded approach, contact, force-controlled insertion, torque-angle fastening, verification. Fiducials align coarse; edges and force align fine. Visual servoing predicts the target forward to the command timestamp to cancel latency.

Each interface carries a tolerance stack from datum to flange; if it exceeds machine capability, the design changes, not the fit force. Blind-mate connectors get a compliance budget, insertion-force signature, and continuity test. Fasteners record torque, angle, tool ID, and time (DD09-MANIP-002).

### 4.6 Error detection, stop, rework, recovery

Deviation bands are green accept, amber hold and re-measure independently once, red raise an NCR and quarantine the task (DD09-ERR-001). NDT layers geometry scan, tap or ultrasonic void check, thermography, leak, and electrical tests. Cross-modality disagreement is itself a fault; agreement, not one sensor, is the fusion product.

The recovery ladder is fixed: two retries, re-measure, local rework, re-plan, human escalation, quarantine. Safety events are kept even after later success. Concrete maintenance follows ISO 16311-1: assess before repair, and record as part of the work.

### 4.7 Human presence

Autonomous zones follow ISO 17757 clause 12. Release needs physical barriers and personal tags, barrier primary. A person inside a released zone cuts the zone to 0.3 m/s and stops the nearest machine in its protective envelope (DD09-HUM-001, `target`). In occupied maintenance, machines run slowly with local sensing and human-confirmed resume; tag absence is never proof. Visitors are escorted and counted.

### 4.8 Safety architecture and the OCE boundary

| Tier | Function | Class | Failure behavior |
|---|---|---|---|
| S0 | E-stop, zone limit, overspeed inhibit | Safety-rated, ISO 13849-1 / ISO 19014-1 | Inhibit power, latch |
| S1 | Command supervision, freshness, envelope | Ordinary, OCE supervisor pattern | Zero, latch fault |
| S2 | Reservation, lease, deconfliction | Ordinary service | Revoke lease, hold |
| S3 | Planning, optimization | Ordinary, offline | Re-plan |

Motion needs healthy S0, a valid unexpired lease, and local permissives. The lease expires into a controlled stop, so a partitioned machine degrades rather than continues (DD09-SAFE-001, `target`: 2 s). Speed and zone limits are enforced twice, in the map supervisor and an independent zone beacon; disagreement stops the machine.

This maps onto OCE: `safety.py` states, latching, zero-command reset, and freshness become the S1 reference per machine; the C++ gate stays a second non-safety reference; the independent chain stays S0. Site and remote stop are S0 demands.

Degraded modes: localized stop, limp to a safe bay at 0.3 m/s, remote manual at reduced limits, tow recovery with arm secured.

### 4.9 Fleet health and machine maintenance

Each machine has a mission-capable state machine and a health record: battery state of health, hydraulic contamination, track wear, sensor calibration, compute thermal margin. Instrument calibration currency is a hard dispatch gate, because drift silently corrupts truth (DD09-HEALTH-001).

Machine maintenance shares the production resource pool, with cannibalization rules and a spares floor. Fleet failure analysis includes maintenance robots: a failed inspector is a lost acceptance path.

### 4.10 Data, contracts, clocking

Identifiers are typed and immutable. Messages carry schema version, ID, source, epoch, pose with covariance, deadline, sequence, and signature (DD09-DATA-001). Dispatch is reliable; high-rate telemetry is best-effort with a deadline, the split that ROS 2 QoS policies express.

Clocks use IEEE 1588 PTP with NTP fallback; staleness is judged on the receiver's monotonic clock so a wall-clock jump cannot freshen data (DD09-DATA-002). Configuration is a hashed baseline; mismatch blocks dispatch.

### 4.11 Cybersecurity and updates

IEC 62443 zones and conduits separate safety devices, machine control, operations, enterprise, and vendor access. Identity is per device; vendor access is time-limited and logged. Updates use signed images, A/B partitions, and rollback in the spirit of ISO 24089, only in a safe state, never mid-task, with a canary in a test bay (DD09-CYBER-001).

### 4.12 Simulation-first commissioning and handover

Commissioning rehearses the graph on the twin: nominal, degraded, and fault-injected, with coverage recorded. Acceptance runs survey verification, empty crawl runs, geofence shrink, and shadow mode. A correlation plan precedes any simulated result used physically.

Handover transfers the AIM, as-built model, service interfaces, maintenance plan, calibration records, and open NCRs. The asset record persists for the building life (DD09-HAND-001).

### 4.13 Metrics

Values are AI-authored `target` values.

| Metric | Definition | Target |
|---|---|---|
| Placement accuracy | Error at accepted interface | 10 mm structure, 5 mm MEP |
| First-pass yield | Accepted without rework | over 95% |
| Rework rate | Rework hours / total | under 2% |
| Utilization | Productive / available hours | over 65% |
| Intervention rate | Interventions / 10 machine-hours | under 0.5 |
| Recovery time | Fault to safe or resumed | under 10 min |
| Twin freshness | Age of verified state | under 5 min |

### 4.14 Centralized versus edge

Central planning deconflicts globally with one update point but stalls on partition and enlarges the certified surface. Edge reactions survive partition but duplicate cost and coordinate poorly. Recommendation: central planning and truth, distributed authority and reflexes, bound by expiring leases.

## 5. Candidate design or process

The candidate is a four-tier Site Control Stack, ordinary software except the S0 shell.

Components (DD09-SCS-001..010): Site Truth Service, Twin Store, Task Planning Service, Traffic and Custody Service, Zone Controller, Cell Controller, Machine Autonomy Kit, Safety Shell, Fleet Health Service, Update Service.

Sequence: verify control, freeze model, release zone, release graph, grant lease, execute under S1, inspect, accept or raise NCR, commit twin, close or re-release. It replaces paper setting-out and radio dispatch.

Phasing (DD09-PHASE-001..004): P0 twin-only rehearsal; P1 one supervised machine in a closed zone; P2 two machines with a zone controller and handover point; P3 multi-machine with permanent metrology and human exclusion; P4 mixed build and maintenance fleet in an occupied building. Each phase is gated by measured proof, not schedule.

## 6. Interfaces and dependencies

| ID | Interface | Content | Rate | On failure |
|---|---|---|---|---|
| DD09-IF-001 | Truth -> machine | Frame, epoch, residuals | 1 Hz | Hold, localized stop |
| DD09-IF-002 | Planner -> zone | Graph, resource demand | Per release | No dispatch |
| DD09-IF-003 | Traffic -> machine | Lease, reservation | 5 Hz | Lease expires |
| DD09-IF-004 | Machine -> traffic | Pose, state, load | 10 Hz | Mark degraded |
| DD09-IF-005 | Machine -> S0 | Stop demand, zone limit | 10 Hz | Hardwired fallback |
| DD09-IF-006 | Inspection -> twin | Deviation, NDT | Per task | Quarantine |
| DD09-IF-007 | Health -> planner | Capability, calibration | 0.2 Hz | Remove from pool |
| DD09-IF-008 | Update -> machine | Signed image | Per campaign | Roll back |
| DD09-IF-009 | Multi-vendor gateway | Manifest, OPC UA or ISO 15143-4 | Per task | Exclude from zone |
| DD09-IF-010 | Human gate | Release, approval | Event | Zone stays closed |

Dependencies: OCE S0 boundary (TBD); deep dives 02, 04, 05, 06, 07; survey and metrology power (TBD).

## 7. Failure modes and mitigations

| ID | Failure | Detection | Mitigation | Residual |
|---|---|---|---|---|
| FM-01 | Comms loss | Missed deadline | Stop, retain locally | Stranded mid-lane |
| FM-02 | Localization drift | Innovation check | Hold, re-observe | Slow recovery |
| FM-03 | Stale map | Epoch mismatch | Refuse dispatch | Idle |
| FM-04 | Station moved | Residual jump | Second station | Coverage gap |
| FM-05 | Breakdown | Health state | Reassign, recover | Slip |
| FM-06 | Lane contest | Conflict | Edge ordering, backoff | Deadlock risk |
| FM-07 | Wind exceedance | Jib anemometer | Lower load | Load aloft |
| FM-08 | Person in zone | Barrier, tag | Zone stop | Tag misuse |
| FM-09 | Twin divergence | Scan difference | Rework, correct model | Latent defect |
| FM-10 | Fastener out of window | Torque-angle trace | Replace, redo | Hole damage |
| FM-11 | Bad update | Canary failure | Rollback | Lost shift |
| FM-12 | Cyber intrusion | Anomaly, signature | Isolate, manual | Lost coordination |
| FM-13 | Maintenance robot fails | Health state | Manual fallback, spare | Deferred maintenance |
| FM-14 | Flooding | Site sensors | Zone close, re-survey | Water damage |

## 8. Open questions and TBDs

- OQ-01: What pose uncertainty holds at 20 m under shimmer and dust without a tracker? Field metrology trial.
- OQ-02: Which functions must be S0-rated, at what PLr or MPL? Machine control system safety analysis per ISO 19014-1:2026.
- OQ-03: Can a vendor gateway be trusted for zone admission? Vendor interface trial.
- OQ-04: Lease duration versus stopping distance and jitter? Measured latency and braking data.
- OQ-05: Who audits the as-maintained claim? Records study.
- OQ-06: What does the maintenance fleet do when the building is occupied and the twin is stale? Scenario exercise.
- OQ-07: Which survey, zone, safety roles survive? Organizational design.
- OQ-08: How is a machine recovered from a released zone? Recovery trial.

## 9. Goal check

1. Complete buildings: **Partly.** The stack covers a whole site through handover; completeness needs dives 02, 04, 05.
2. Electrical, plumbing, HVAC integrated: **Partly.** Tolerance closure, blind-mate insertion, and electrical continuity testing are defined; systems design is deep dive 05.
3. Maintenance autonomous and non-destructive: **Partly.** Asset records, service interfaces, and fleet failures are covered; access and repair are dives 06/02.
4. Real-world variability: **Partly.** Comms loss, drift, stale maps, breakdown, weather, and vendor entry each have detection and mitigation, but none is field-proven and AS-01 to AS-11 are strong.
5. Cheap, mansion-like outcome: **Partly.** Utilization, rework, and intervention are cost levers, but metrology and compute add capital cost; no cost model exists here.

## 10. Sources

Accessed 2026-12-10. Standards are copyrighted; applicability needs qualified review; no compliance is claimed.

- ISO 10218-1:2025, Robotics safety - Part 1. https://www.iso.org/standard/73933.html
- ISO 10218-2:2025, Robotics safety - Part 2. https://www.iso.org/standard/73934.html
- ISO 17757:2019, Earth-moving machinery and mining - Autonomous and semi-autonomous machine system safety. https://www.iso.org/standard/76126.html
- ISO 21815-1:2022, Collision warning and avoidance - Part 1. https://www.iso.org/standard/77302.html
- ANSI/ITSDF B56.5-2024, Driverless automatic guided industrial vehicles. https://www.itsdf.org/cue/b56-standards.html
- ISO 3691-4:2023, Driverless industrial trucks and their systems. https://www.iso.org/standard/83545.html
- ISO 13849-1:2023, Safety-related parts of control systems. https://www.iso.org/standard/73481.html
- ISO 19014-1:2026, Earth-moving machinery - Functional safety - Part 1. https://www.iso.org/standard/87988.html
- ISO 4463-1:1989, Setting-out and measurement. https://www.iso.org/standard/10356.html
- ISO 17123-5:2018, Total stations. https://www.iso.org/standard/71689.html
- ISO 17123-8:2015, GNSS RTK. https://www.iso.org/standard/62961.html
- ASTM E3125-17(2025), 3D imaging point-to-point performance. https://store.astm.org/e3125-17r25.html
- ISO 19650-1:2018 and ISO 19650-3:2020, Information management using BIM. https://www.iso.org/standard/68078.html https://www.iso.org/standard/19650-3
- ISO 7817-1:2024, Level of information need. https://www.iso.org/standard/82914.html
- ISO 16739-1:2024, IFC data schema. https://www.iso.org/standard/84123.html
- ISO 23247-1:2021, Digital twin framework for manufacturing. https://www.iso.org/standard/75066.html
- ISO 15143-1/-2:2010 worksite data exchange; -3/-4 per AEM. https://www.aem.org/standards/iso15143
- ISO 16311-1:2024, Maintenance and repair of concrete structures. https://www.iso.org/standard/86446.html
- ISO 55000:2024, Asset management. https://www.iso.org/standard/83053.html
- IEC 62443-3-3:2013, Industrial automation security. https://www.isa.org/standard/isa-62443-3-3
- ISO 24089:2023, Software update engineering. https://www.iso.org/standard/77796.html
- IEEE 1588-2019, Precision clock synchronization. https://standards.ieee.org/ieee/1588/6825/
- ROS 2 QoS design. https://design.ros2.org/articles/qos.html
- ROS 2 QoS documentation. https://docs.ros.org/en/rolling/Concepts/Intermediate/About-Quality-of-Service-Settings.html
- ROS 2 REP-105, Coordinate frames. https://www.ros.org/reps/rep-0105.html

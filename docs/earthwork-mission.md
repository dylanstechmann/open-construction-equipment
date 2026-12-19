<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Autonomous excavation handoff replay

[Open the offline mission replay](build-plan.html#earthwork-mission) · [Compare fleets](earthworks.md) · [Excavator concept](../hardware/exc01/README.md) · [Hauler concept](../hardware/haul01/README.md)

**AI-assisted hobby study. Owner review pending.** EXC-D05 and EXC-D06 now have a deterministic supervisory replay for BUNKER-01. It uses the existing load schedule and one-charge comparison. Every machine observation, destination receipt and equipment identity is synthetic. The planner retains the depth shortfall, the original power deficits and all fifteen unresolved human gates. The application has no machine or motion interface.

## See where the fleet holds

The linked page opens the reference case with three haulers and the levelled skip. Change the fleet, skip or density in the fleet comparison. Its missing-receipt control also applies to the selected mission. When both a destination receipt and an empty return are missing on the same load, the replay observes the destination hold first. The new panel uses a 133 kWh excavator sensitivity and 30 kWh per hauler, with a scenario that restores the 30 kWh catalog excavator energy. These values refer to the existing energy studies. They establish no machine pairing, operating envelope, pack compatibility or capacity under load.

| Three-hauler levelled case | Hold checkpoint | Time in replay | Destination receipts | Empty returns |
|---|---|---:|---:|---:|
| Matching observations | Completed | 17,836 s | 211 | 211 |
| Missing destination receipt | Deposit for transfer 5 | 560 s | 4 | 4 |
| Empty return unconfirmed | Return for transfer 5 | 560 s | 5 | 4 |
| Excavator protective stop | Loader clear for transfer 7 | 588 s | 5 | 5 |
| 30 kWh excavator sensitivity | Before admitting transfer 61 | 5,040 s | 58 | 58 |

With a missing destination receipt, the fifth load and two other started loads keep 1.95 m³ in doubt. An unconfirmed return preserves the fifth destination receipt and 3.25 m³ total credit. Hauler 2 remains reserved for load 5, while 1.30 m³ from loads 6 and 7 stays in doubt. This distinction matters when ordering another hauler or reconciling stock. A destination receipt supplies no evidence of an empty hauler clear of the loading bay.

The first hold in a selected mission marks BW-008 for loading or authority problems and BW-009 for delivery or return problems. The existing dependency graph carries that marker forward. Combining the mission with the concrete study prevents a batch from starting if excavation or spoil handling held. A fully replayed mission leaves the concrete study available for simulation, with its own conditions and human reviews.

Add `--arm-cycle FILE` to check a synthetic boom, stick and bucket sequence before the mission. An unresolved sweep or mismatched work revision holds before the first transfer. A cleared geometry case leaves all local machine and receipt checks applicable. [Arm-cycle fixtures and method](excavator-cycle.md)

## Compare the records

Each transfer binds the work revision, excavator, hauler unit, lot, destination and integer cubic-centimetre volume. The only destination labels are `SIM-STOCKPILE` and `SIM-RECEIVING`. They separate potential backfill from excess for accounting. They supply no classification, disposal or reuse approval.

| Checkpoint | Synthetic evidence | What the replay changes |
|---|---|---|
| Admit load | Identified excavator reports bay ready. Assigned hauler reports parked and empty. Both report native authority and a clear protective indication. The modeled energy budget covers the transfer | Reserve the one loading bay and the receiving hauler. Reserve the entire load volume |
| Loader clear | Excavator reports the tool clear. Hauler acknowledges the load on the same ticket | Release the loading bay for another hauler. Preserve the first hauler's assignment |
| Deposit | Hauler reports the tip completed. Destination acknowledges the same lot, volume and ticket | Credit the lot once at the destination |
| Empty return | Hauler reports empty and outside the loading bay on the current ticket | Release the hauler for another assignment |

Deposit and empty return are ordered checkpoints at the same simulated timestamp because the source schedule supplies one shuttle interval. Completions precede admissions at a shared timestamp. The replay generates observations at each checkpoint; a mismatched timestamp holds. It supplies no field freshness timeout, communications assumption, route geometry, speed, motion envelope, discharge duration or stopping distance. Protective feedback is an input to the supervisor. The repository's proposed independent protective chain stays separate. A missing, stale or contradictory record freezes the trace, retains current reservations and leaves the fleet held. [Independent protection decision](decisions/ADR-0002-independent-safety-and-simulation.md)

Local manual authority cancels the autonomous replay. The legacy controls setting still assigns this pair to machine interfaces. HUM-01 remains outside the excavation and haulage cycle. A future recovery study needs independent machine and zone state reconciliation, an accountable reset and separate rearm decisions. A held score or an outstanding receipt conveys no permission to approach equipment.

## Reproduce from the repository root

```sh
oce build-plan --earthworks --haulers 3 \
  --mission-case examples/earthworks/synthetic-native-mission.json \
  --output-dir builds/earthwork-mission/native

oce build-plan --earthworks --haulers 3 --missing-receipt 5 \
  --mission-case examples/earthworks/synthetic-native-mission.json \
  --output-dir builds/earthwork-mission/missing

oce build-plan --earthworks --haulers 3 \
  --mission-case examples/earthworks/synthetic-return-hold.json \
  --concrete-flow examples/concrete/synthetic-bunker.json \
  --output-dir builds/earthwork-mission/held
```

Inspect `details.earthworks.mission` in `result.json`. The report has all scheduled tickets, a trace of reached checkpoints, expected and observed evidence at a hold, reservations, and a volume balance for each lot. Scheduled tickets include unstarted work. Only admitted work can become in doubt, and only matched destination receipts count as confirmed. The trace ends at the first failed checkpoint. An energy hold can prevent a later injected fault from occurring. `--missing-receipt` applies to both the mission and the earlier quantity replay when used with a mission case.

Copy a synthetic example to vary the energy case or fault. `excavatorEnergyCase` refers to `details.earthworks.excavatorEnergy.cases` and `haulerEnergyCase` to `details.earthworks.fleetEnergy.haulerProfiles`. For an alternate excavation range and pack from `--excavator-case`, use `INPUT` as the energy case. The fault list supports one fault per transfer and checkpoint. Checkpoint IDs are `admit`, `loaded`, `destination` and `returned`. The accepted fault and checkpoint pairs are in the [simulation source](../src/open_construction_equipment/earthwork_mission.py).

## Equipment evidence needed to carry this forward

| Equipment | Evidence a future interface would have to provide |
|---|---|
| Excavator | Unit and work revision, tool position and clearance, monitored work envelope, load event, local control ownership and independent protective status |
| Hauler | Unit and assigned ticket, positively observed stationary/empty/load state, payload measurement and uncertainty, clear acknowledgement, local control ownership and independent protective status |
| Receiving area | Accepted lot and destination identity, verified receiving-zone state, quantity and provenance of deposit receipt |
| Site and supervisor | Released work package, revision-bound boundary and temporary works, exclusion and traffic observations, unresolved custody, explicit reception of machine state and audit trail |
| Shop | Reviewed sensor installation and protection drawings, calibration references, environmental and fault analysis, local stop and hold behavior, traceable integration and inspection |

A future interface needs a reviewed definition of each state and which independent channel provides it. It also needs persistent execution identities and receipt reconciliation across restarts and repeated work on the same revision. The fixture compares observations within one replay. The replay uses exact volume agreement as a bookkeeping rule. Real payload and volume observations would require an uncertainty model and separate reconciliation. Start with EXC-D01 through EXC-D04 for a viable carrier, load and energy case. Use EXC-D05/D06 to specify the handoff evidence after those constraints are understood. [Excavator design inputs](../hardware/exc01/README.md)

The public scope of ISO 17757:2019 covers autonomous earth-moving machinery and associated systems in defined environments. WorkSafe Western Australia's mining guidance describes access, traffic and communications issues for autonomous work areas. Incident report 286 documents two stopped haul trucks resuming prior commands when a fleet hold cleared during recovery. These sources were consulted on 2026-12-18 as design inputs. All standards and site reviews remain open. [ISO 17757:2019](https://www.iso.org/standard/76126.html) · [WorkSafe WA code of practice, §§4–5](https://www.worksafe.wa.gov.au/system/files/documents/2025-02/MSH_COP_SafeMobileAutonomousMiningWA.pdf#page=18) · [WorkSafe WA incident report 286](https://www.worksafe.wa.gov.au/system/files/documents/2025-03/MSH_SIR_286.pdf)

[Regression tests](../tests/test_earthwork_mission.py) · [BUNKER-01 safety record](../projects/bunker01/safety.md) · [Release gates](validation-and-release.md)

The [temporary works study](temporary-works.md) adds depth-stage checks and a sump ledger to the same event queue. Where a water or support hold interrupts the mission, earlier destination receipts and existing reservations stay recorded.

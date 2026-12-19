<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Bunker excavation support and dewatering

[Open the staged excavation replay](build-plan.html#temporary-works) · [Handoff ledger](earthwork-mission.md) · [BUNKER-01 safety boundaries](../projects/bunker01/safety.md)

**AI-assisted hobby study. Owner review pending.** This fixture divides the existing 3.65 m synthetic cut for a non-habitable utility enclosure into three stages. It shows what water and support evidence has to reach the excavator and haulers before the next group of trips. Each stage carries its own setup time, cut depth, protected-work inspection and groundwater observation. Machine and pump outputs are simulated. Excavation protection, slope and ground stability, actual pumping, construction and entry remain subject to qualified design and site approval.

| Three haulers, levelled skips | Outcome in the example |
|---|---|
| Duty supply fails with a separate standby feed | Peak sump storage is 180 L in the 60 s transition. Storage returns to zero. All 215 transfers and empty returns are recorded. |
| Same loss with a shared feed | Both pumps become unavailable. The 300 L input limit is reached in stage 2 at 6,768 s. The bay stays reserved for transfer 75, and 73 destination receipts remain confirmed. |
| Stage 2 support inspection absent | All 71 stage 1 hauler returns are recorded. Stage 2 holds before its first load. The loading bay is clear. |
| Missing or mismatched discharge record | The affected stage holds when its setup would start, before simulated pumping or digging for that stage. |

The linked concrete replay starts no batches on a mission hold. Each replay retains the unresolved human gates in the work register.

## Equipment and evidence

| Work | Equipment needed in the planning route | Evidence still needed for selection and site work |
|---|---|---|
| Install or change protection for the stage | Engineered temporary support package and installation plant (`SHORE`), lifting and handling equipment, access and barriers | Released design, site survey, geotechnical inputs, inspected component condition, installation records, support and access clearance for the actual machine and task |
| Control incoming and discharged water | Duty and standby pumping set (`DEWATER`), intake, hose or header, isolation and discharge handling | Tested effective flow at expected total head, pump curves and solids limits, filter and erosion control, permitted receiving route and treatment capacity |
| Keep water controls available | Temporary pump supply and alternate feed (`PUMP-POWER`) with monitored power and pump state | Common-failure analysis, verified transfer time and capacity, run-time reserve and wet-site electrical protection |
| Confirm conditions for the next cut | Local survey and groundwater instruments, sump sensor and flow meter (`MONITOR`, `WATER-QC`), competent inspection | Calibrated and referenced readings, allowable head and movement by stage, surface runoff, neighboring impacts, worker protection and criteria for a fresh review |
| Dig and haul | Excavator and haulers with native status and task interfaces, edge and bay protection | Reviewed working range, stability and load limits, independently enforced stop and exclusion state, authorized supervision |

The mission can consume observations and request work in simulation. The competent excavation person and responsible engineers retain decisions on support, water, inspections and restart. A humanoid console does not substitute for these roles. The [independent safety boundary](decisions/ADR-0002-independent-safety-and-simulation.md) applies to the equipment interfaces.

U.S. OSHA rules address precautions around accumulating water, competent-person monitoring of water removal and inspections when employee exposure is anticipated. OSHA also addresses design and use of protective systems. Hong Kong's GEO publication describes monitoring for staged excavation and lateral support. The U.S. Bureau of Reclamation describes dewatering system performance tests, discharge flow and piezometer readings in its dam engineering guidance. These sources inform the evidence fields and equipment categories. The fixture draws its limits from synthetic inputs. References consulted 2026-12-18. [OSHA excavation requirements](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.651) · [OSHA protective systems](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.652) · [GEO publication, chapter 10](https://www.cedd.gov.hk/filemanager/eng/content_1024/ep1_2023.pdf#page=126) · [Reclamation dewatering guidance](https://www.usbr.gov/tsc/techreferences/designstandards-datacollectionguides/finalds-pdfs/DS13-21.pdf#page=145)

## Reproduce the replay

Use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce` in a source checkout.

```sh
oce build-plan --earthworks levelled --haulers 3 \
  --mission-case examples/earthworks/synthetic-native-mission.json \
  --temporary-works examples/earthworks/synthetic-temporary-works.json \
  --concrete-flow examples/concrete/synthetic-bunker.json \
  --output-dir builds/staged-excavation --json
```

Under `details.earthworks.temporaryWorks`, inspect the stage windows, actual simulated water balance at cutoff and the hold. The corresponding `mission` gives exact ticket and hauler custody. Use `--without DEWATER` or `--without SHORE` to replay missing equipment. In the browser, choose the staged mission examples and vary skips, density and the number of haulers. The separate uninterrupted fleet and energy comparison remains a useful baseline for the same total spoil.

## What the comparison calculates

- The synthetic excavation has a constant footprint through depth. The model allocates each existing loose spoil lot by cumulative depth with integer rounding and conserves both lot totals. It keeps backfill candidates and excess separate inside each stage. More distinct lot tails can add trips. The scheduler drains all prior-stage hauler returns before starting the next setup.
- The input binds the support, groundwater and discharge observations to a stage, depth and mission revision. The lower groundwater clearance bound equals the input clearance minus uncertainty. It must meet the fixture minimum. The support record covers the next modeled cut. It carries no component reactions, soil strength or shoring design.
- The sump ledger adds inflow and subtracts actual removals in integer millilitres. Removal is capped by available water, pump flow and the shared discharge allowance. A duty-pump fault affects that pump. A duty-power fault also affects standby on the same feed. A standby with available power contributes after the input delay. The model assumes one persistent fault and one active pumping train at a time.
- The first whole-second sump threshold stops new admissions and keeps any active resources reserved. At a tied timestamp, recorded load, destination and return checkpoints are processed before any new admission. Completed-pass volume is a projection from elapsed whole passes. Confirmed material is credited only by matched destination receipts, and the full ticket stays reserved when a load is in doubt.

This simplified water balance covers the open-cut mission interval only. Actual pump selection also requires flow and head, drawdown and recharge tests, ground response and discharge review. The model leaves pump energy separate from the excavator and hauler allowances and carries no water balance into curing, backfill or closeout. All site gates remain unresolved.

[Temporary works model](../src/open_construction_equipment/temporary_works.py) · [Regression tests](../tests/test_temporary_works.py)

The [equipment cash comparison](earthwork-costs.md) uses these staged pump and mission timelines to compare rental and purchase for completed runs.

The [backfill replay](backfill.md) uses confirmed loose spoil and verified empty returns as the start of stockpile reuse and lift acceptance.

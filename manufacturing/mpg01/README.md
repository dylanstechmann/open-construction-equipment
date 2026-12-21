<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-MPG-01 manufacturing and erection controls — unreleased templates

These documents describe a future quality and site-erection control system for the **OCE-MPG-01** miniature automated parking garage concept, not a released manufacturing package or authorization to fabricate, erect, or commission hardware. No steel has been procured, no weld made, no slab anchored, no hydraulic or electrical panel assembled, and no inspection performed.

## Control block for every manufacturing document

Before physical use, the responsible owner must populate: document ID/revision, garage configuration (`2L x 3B`, `2-car stacker`, `4L x 2B tower`, or `all-chain`), released drawing/BOM references, prepared-by/reviewed-by/approved-by named roles and signatures with dates, effective unit/serial range, site/AHJ approvals, evidence-retention rule, and change history. Current implied metadata is `revision: 0.0-concept`, `status: unreleased_template`, and `approvals: none`.

### Authority rules

- `R` review point: objective records require review before routine progression.
- `W` witness point: designated quality/engineering representative is offered the opportunity to witness; absence handling must be defined in the released plan.
- `H` hold point: work **must stop** until the specified authorized person signs acceptance. Editing or merging a document is not release.
- An AI agent cannot sign a gate, inspect or weld hardware, torque anchors, release a nonconformance, load a controller, or energize/commission a garage.

## Process prerequisites and four-source energy boundary

Only proceed after `../../docs/validation-and-release.md` G1/G2/G3 acceptance and local structural/AHJ permitting appropriate to the activity. Required foundation includes PE-signed structural drawings and slab/anchor design (`SR-MPG-008`); approved WPS/PQR and weld maps (`SR-MPG-009`); approved hydraulic, electrical, and hardwired safety-chain schematics (`IF-MPG-HYD-001`, `IF-MPG-ELC-001/002`, `IF-MPG-SAF-001/002`); calibrated tooling; rated mechanical under-pallet service props (`SR-MPG-013`); lockable four-source energy isolation (`SR-MPG-011`: electrical mains/VFD DC-bus bleed, trapped hydraulic pressure, gravitational suspended pallets, and stored spring/chain tension); and a serialized unit traveler (`SR-MPG-014`).

No numeric manufacturing parameter is released here. Dimensions, tolerances, weld sizes/currents, coatings, fastener/anchor torques, hydraulic relief/CBV settings, chain tensioner loads, breaker/overload trips, and light-curtain positions must come from the released engineering package. `TBD` means **stop**, never choose a typical shop value.

## Files

- `make-buy-plan.md`: sourcing and technical-review strategy across `hardware/mpg01/bom/mpg01-bom.csv`.
- `process-plan.csv`: 16 conceptual shop-fabrication, site-erection, and commissioning operations (`OP-MPG-000`..`OP-MPG-150`).
- `quality-control-plan.csv`: 20 quality gates (`QC-MPG-001`..`QC-MPG-020`) cross-linked to `SR-MPG-001`..`014` and `BOM-MPG-*`.
- `tooling-register.csv`: 14 shop, erection, metrology, and safety-test tooling capabilities (`TL-MPG-001`..`TL-MPG-014`).
- `incoming-inspection.md`: supplier, mill-cert, fastener, chain, hydraulic, and safety-device acceptance before kitting.
- `traceability.md`: serialized unit genealogy aligned with `SR-MPG-014` and `maintenance/mpg01/procedures/PR-MPG-008`.
- `nonconformance.md`: quarantine, disposition, and structural/safety NCR escalation.
- `work-instructions/`: 8 controlled templates (`WI-MPG-010`..`WI-MPG-080`) from frame welding through final interlock proof and genealogy review.

The maintenance directory has no authority to alter manufacturing or erection requirements. Any discovered process risk feeds `hardware/mpg01/safety/hazard-register.csv`, `AN-MPG-003A` FMEA, and signed change review.

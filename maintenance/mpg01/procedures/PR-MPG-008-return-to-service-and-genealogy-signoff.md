<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**OCE-MPG-01 CONTROLLED SERVICE TEMPLATE | Revision 0.0-concept | UNRELEASED - DO NOT EXECUTE | Approvals: none | Exact unit/configuration: TBD.**

# PR-MPG-008: Interlock restoration, serialized genealogy audit, and return-to-service signoff

## Applicability and safety links
Mandatory release gate after every maintenance intervention, safety-interlock fault, drop-latch arrest event, or structural/hydraulic repair (`SVC-MPG-014`; `SR-MPG-013`, `SR-MPG-014`).

## Return-to-service checklist (all items mandatory)
1. **Work & defect closure:** Confirm every open work entry and nonconformance ID is resolved with actual measured values (instrument IDs and valid calibration dates recorded); no `TBD` acceptance criterion remains open.
2. **Serialized genealogy & torque logs (`SR-MPG-014`):** Verify serialized unit ID, hardware/BOM/interlock schematic revisions, installed safety-critical part lot numbers (`PART-MPG-001`..`012`), `chainTenPitchMeasurements_mm`, and `boltTorqueLogIds` are archived in the controlled unit record.
3. **Guards, props & zero leftover jumpers (`SR-MPG-013`):** Confirm 100% of fixed chain mesh guards and enclosure panels are fastened (`TRQ-MPG-010`), all tools and temporary service props are removed from bay travel envelopes, and **zero bypass jumpers, taped sensors, or software overrides** remain.
4. **Controlled post-service functional verification:** After authorized LOTO removal with bays clear of personnel, verify:
   - Power restoration enters `DISABLED` with zero automatic restart (`SR-MPG-004`).
   - E-stop, entry light curtain, positive drop-latch switches, slack-chain switch, and lift-vs-shuttle mutual exclusion each latch `FAULT_LATCHED` and require zero-command manual reset (`DISABLED`) + explicit arm (`ARMED`).
   - One unloaded dry-cycle lift/shuttle check confirms smooth motion, positive latch lock, and zero hydraulic seepage.
5. **Named human authorization:** A qualified service reviewer and responsible engineer (where structurally/safety required) sign the exact unit, configuration, date, and limited authorized scope in `service-record-template.json`. **AI-authored text or scripts never count as inspection or return-to-service approval.**

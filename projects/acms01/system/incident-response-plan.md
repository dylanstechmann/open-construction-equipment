<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 incident response plan

**Status:** AI-authored normative design, concept-only, unvalidated, v1.1, 2026-12-11. No incident, drill, on-call rota, or notification has occurred. All roles and times are `target`. This file is the authority behind ACMS-IF-044 and the incident parts of [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md). [evidence-schema.md](evidence-schema.md) owns preservation records; [data-policy.md](data-policy.md) owns legal hold and deletion precedence.

**Rule:** contain before recover. A fast restore that destroys the cause is not a response. Safety of people outranks the house, the schedule, and the record.

## 1. Severity

| Severity | Criteria | Concrete examples |
|---|---|---|
| **S1** | Threat to life, uncontrolled machine, fleet-wide trust loss, or loss of the only evidence copy | Person struck or a near miss with unprotected entry; runaway drive in an occupied zone; update signing key compromised; fleet-wide malicious firmware; evidence chain truncated at the WORM archive; two or more houses without local control |
| **S2** | Single-house loss of control, confirmed intrusion, or material data exposure | Resident VLAN reaches build OT; stolen service credential used on one site; telemetry archive readable without keys; ransomware contained to the update server; NCR evidence corrupted for one house; grant used after IdP expiry without renewal; sensor spoof causes a wrong autonomous action without contact |
| **S3** | Degraded but safe, contained, single-asset or limited data event | One sensor spoof caught by plausibility; failed update rolled back by A/B; non-safety telemetry lost for under one hour; misconfigured redaction in a non-published export |

Any S1 or S2 is also a safety or security event under the evidence schema. A severity may rise on new facts; it falls only with the incident controller's written reason.

**Witness rule.** An automatic safety or security event may be witnessed by an independent attested machine or service witness outside the producer controller. The witness must attach within **5 minutes** and before the event is counted (completion SLA). Injury, near miss, containment and any event a human attended still require a human witness; the machine witness never replaces that.

## 2. Incident record

Every incident opens an `ACMS-INC-<YYYYMMDD>-<nnn>` record with:

- severity, detection source reference, detector role, and UTC detection time;
- affected task, session, release, house and resident reference;
- asset serials, firmware hash, configuration hash, and schema version;
- first and last known event time, and the exact exported window;
- what was contained, how, and by whom;
- chain-of-custody entries: collector, hash, storage location, transfer, and seal;
- `legal_hold_scope` (legal-hold scope) naming the classes, houses and window, set by the privacy lead or counsel role;
- resident, owner, authority and insurer notification state with timestamps;
- `close_verification`, the residual risk, and UTC close time on close.

Incident records use data class ACMS-DP-INC and retention ACMS-RET-INC. The security lead is custodian; access is incident controller, security lead, safety engineer, owner and AHJ scoped. Incident payload is never silently deleted and lives for the structure or legal hold, whichever is longer.

The record is itself hash-chained. No field is overwritten; corrections are new entries.

## 3. Pre-event rolling buffer

- At least **60 minutes of safety and control streams** and **24 hours of event logs** are held in a rolling buffer at every active site and occupied house.
- The buffer is outside the normal retention purge and is not evicted by non-safety volume.
- Safety and security classes are preserved in full for the window; lower classes may be bounded but never silently.
- The buffer is encrypted and access-logged.

## 4. First hour

1. Make safe: stop affected machines, latch the zone, confirm barriers, and keep people out.
2. Declare severity and open the incident record.
3. Preserve: freeze the rolling buffer, export the window with a manifest, hash every file, and copy to the independent archive. Export happens before recovery.
4. Contain: isolate the network segment, revoke the credential or key, block the update channel, and disable the affected account.
5. Notify the incident controller, security lead, safety engineer, and owner under section 6.
6. Recover only after the containment entry is complete. Restore from a known-good signed state and verify hash, version, and function.
7. Re-enter service with a witnessed check and a recorded residual risk; resume is a `runtime_state` record with authority and confirmation, never a silent restart.
8. A firmware update during an incident starts only at a task terminal with the zone latched and brake or energy safe state proven; an independent watchdog supervises the flash.

## 5. Forensic export

The export is content-addressed, manifest-listed, and signed. It carries the incident ID, window, record count, class counts, hashes, and a gap list. A copy goes to the independent append-only/WORM archive before any remediation deletes or rotates local data. The original remains sealed under chain of custody. A later analysis works on a verified copy.

## 6. Notification matrix

| Audience | Target | Content |
|---|---|---|
| Owner | At or before **24 hours** | Severity, affected house and task, containment, evidence location, next update |
| Resident | **Immediately** for S1 (oral or on-door), written follow-up at or before **72 hours** | Plain-language effect, safety instruction, data effect, contact route |
| Emergency services / AHJ | **Immediately**, target at or before **1 hour** for S1; per legal requirement otherwise | Location reference, hazard, access, isolation |
| Insurer | With the first written report for S1/S2 | Incident ID, scope, preservation, claim route |
| Privacy authority | Per the applicable regime, decided by the privacy lead | Data classes, count estimate, containment |

No identity, vendor, or authority is invented here. The on-call rota, contact table and a sealed offline site-location emergency pack are TBD before ACMS-G3 and belong in the G3 pack; the role names above are fixed.

## 7. Legal hold

A hold suspends deletion for the named classes, houses and window. It overrides a DSAR and baseline retention until released in writing. The hold is recorded in the incident and the data policy tombstone. Crypto-shredding waits for hold release. Archive deletion waits for the independent auditor's close.

## 8. Recovery and verification

- Restore only signed, known-good firmware and configuration; re-provision identity if compromise is possible.
- Verify chain continuity, hash, version and calibration before restart.
- A safety function that cannot be shown healthy stays latched and the zone stays closed.
- A failed update leaves the previous signed image active; the watchdog resets a hung flash, and recovery proves the task terminal, latched zone, brake and energy safe state before motion.
- The post-incident review is not a substitute for the verification record.

## 9. Post-incident review and drills

- A written post-incident review is due within **10 working days** for S1/S2 and 20 for S3. It names cause, detection gap, containment gap, evidence quality, and dated actions with owners.
- Actions enter the NCR and drift registers; they are not closed by prose.
- An annual tabletop exercise covers one S1 and one S2 scenario. The ACMS-G5A evidence audit checks the tabletop record, the contact table, a sample export, and one chain-of-custody trail.
- ACMS-G7 checks that 12 months of incidents, holds, and reviews survived retention and restore.
- ACMS-IF-044 carries the plan reference and the G5A verification gate. A plan without the drill record is not acceptance.

## 10. Gate binding

- **ACMS-G3:** on-call rota, contact table, sealed offline site-location emergency pack, buffer sized, and export path exercised on the bench.
- **ACMS-G4B:** on-call rota, notification table, first tabletop, forensic export manifest.
- **ACMS-G5A:** independent evidence audit, second tabletop, sample chain-of-custody, resident notification route.
- **ACMS-G7:** 12-month incident and hold retention audit.

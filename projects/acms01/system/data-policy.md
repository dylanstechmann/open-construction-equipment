<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 data and privacy policy

**Status:** AI-authored normative design, concept-only, unvalidated, v1.2, 2026-12-12. No archive contract, DPA, subprocessor list, region, or auditor exists. Every role and period is a `target` or `TBD`; no residence is occupied and no data exists. This file is the authority behind ACMS-IF-040, ACMS-IF-041, ACMS-IF-045, ACMS-IF-046, ACMS-IF-050, ACMS-IF-053 and ACMS-IF-054. [evidence-schema.md](evidence-schema.md) owns the record; [incident-response-plan.md](incident-response-plan.md) owns legal hold and preservation; [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) owns the tests.

**Principles.** Purpose limitation, data minimisation, local-first processing, owner control, pseudonymity by default, no cameras in habitable rooms for presence, and no cloud in the motion path. Presence is never identity unless the resident opts in. A safety function may use a non-identifying presence signal after opt-out. A resident may withdraw a non-safety feature.

## 1. Controller, processor and custodian roles

The finance model is chosen at ACMS-G0F and fixed for the project.

| Path | Controller | Processor | Custodian | Data subject |
|---|---|---|---|---|
| Owner path | Owner | Data custodian, plus named subprocessors under DPA | Data custodian | Resident and operator |
| Utility path | Utility operator | Owner for building data, data custodian, plus named subprocessors under DPA | Data custodian | Resident and operator |

The resident is the data subject and the controller for data from resident-supplied devices. The custodian never decides purpose. A subprocessor is named before use and appears in the DPA register. The security lead owns technical access; the privacy lead owns notice, grants, DSAR and deletion. No role may self-grant.

## 2. Data classes

| Class | Schema | Rate | Custodian | Controller / processor | Purpose and legal basis | Local buffer | Retention | Access | Export / deletion class |
|---|---|---|---|---|---|---|---|---|---|
| Presence | ACMS-DP-PRES | 1 Hz raw presence and zone occupancy | data-custodian | owner / operator, custodian processor | Comfort, occupancy, energy; contract or legitimate interest; safety subset vital interest | 30 days raw hot, then 15-minute rollup | Raw 30 days; rollups 3 years; non-identifying aggregates may remain | Resident, owner; AHJ scoped grant | D2 diagnostic; D3 aggregate; delete raw after rollup |
| Access (physical) | ACMS-DP-ACC | Event-driven, one record per door or dock open/close | data-custodian | owner / operator | Entry audit and maintenance dispatch; legitimate interest and safety | 45-day ring | ACMS-RET-ACC: 3 years | Resident, owner; insurer scoped grant | D1 raw; DSAR and deletion |
| Data-access audit | ACMS-DP-DAC | Event-driven, one record per grant, decrypt, export or scope read | security-lead | owner / security lead | Access accountability and incident defence; legal obligation | 45-day ring | ACMS-RET-SEC: life of structure or legal hold | Security lead, owner, AHJ scoped | D1 raw; retained |
| Energy | ACMS-DP-EN | 1 minute interval | data-custodian | owner or utility operator / custodian | Billing, K08, load and outage; contract and legal obligation | 90 days at 1 minute, then 15-minute rollup | 1-minute hot 90 days; 15-minute rollup 7 years; K02 extracts 60 years or life of structure | Resident, owner, utility operator under tariff; auditor scoped | D2 diagnostic; D3 aggregate; billing export |
| Maintenance | ACMS-DP-MNT | Event-driven work order and part lot | data-custodian | owner / operator | Repair history, warranty, K05; contract and legitimate interest | 45-day ring | ACMS-RET-LIFE: life of structure | Owner, LDP, insurer scoped; resident summary | D1 raw; DSAR where personal |
| As-built | ACMS-DP-ASB | One record per revision | data-custodian | owner / custodian | Handover and future work; contract and legal obligation | 45-day ring | ACMS-RET-LIFE: life of structure | Owner, AHJ, insurer, future maintainer | D1 raw; retained |
| NCR | ACMS-DP-NCR | Event-driven | data-custodian | owner / custodian | Quality and liability; contract and legal obligation | 45-day ring | ACMS-RET-LIFE: life of structure plus legal hold | Owner, AHJ, insurer, CAX | D1 raw; retained |
| Machine-health | ACMS-DP-HLT | 1 minute plus event faults | data-custodian | owner / operator | Availability, K07 and K10; contract and legitimate interest | 90 days at 1 minute, then 15-minute rollup | ACMS-RET-LIFE: machine log life of structure; raw 90 days | Owner, service role, insurer scoped | D2 diagnostic; retained aggregate |
| Task-trace | ACMS-DP-TSK | One record per required event | data-custodian | owner / custodian | K12, acceptance and audit; contract and legal obligation | 45-day ring | ACMS-RET-LIFE: life of structure | Owner, AHJ, auditor; authority scoped | D1 raw; retained |
| Safety-event | ACMS-DP-SAF | Event plus 60 s pre/post control stream | data-custodian | owner / safety engineer | Safety case and incident defence; vital interest and legal obligation | 60 minutes rolling plus 45-day ring | ACMS-RET-SAF: life of structure or legal hold, whichever is longer | Safety engineer, AHJ, insurer, owner, resident summary | D1 raw; never silently deleted |
| Security-event | ACMS-DP-SEC | Event with source and containment | security-lead | owner / security lead | Detection and incident response; legitimate interest and legal obligation | 60 minutes rolling plus 45-day ring | ACMS-RET-SEC: life of structure or legal hold, whichever is longer | Security lead, owner, AHJ scoped | D1 raw; never silently deleted |
| Build-imaging | ACMS-DP-IMG | Image, lidar or video clip per task | data-custodian | owner / contractor | Progress, NCR, as-built; contract and legitimate interest; worker notice | 45-day ring | ACMS-RET-LIFE for hashes and manifests; raw 90 days after acceptance unless incident or NCR hold | Owner, CAX, worker on request, AHJ scoped | D1 raw and D2 redacted; delete payload, keep hashes |
| Pseudonym map | ACMS-DP-PSM | One row per resident and operator reference | privacy-lead | owner / operator, custodian processor | Linking records to a person; contract and legitimate interest | Separate sealed store, not the record ring | Life of tenancy plus 6 years, or legal hold | Privacy lead, owner; custodian by escrow | D1 raw; DSAR export; crypto-shred after retention |
| Cost / KPI | ACMS-DP-KPI | One record per report, ledger snapshot and invoice index | data-custodian | owner or utility operator / independent auditor | K01, K02 and gate decisions; contract and legal obligation | 45-day ring | ACMS-RET-60: 60 years or life of structure; raw invoices ACMS-RET-INV 10 years with retained hash and index | Owner, lender, utility, auditor; insurer scoped | D3 aggregate; report retained |
| Incident | ACMS-DP-INC | One record per incident open, update and close | security-lead | owner / safety or security lead | Response, custody and legal defence; vital interest and legal obligation | 60 minutes rolling plus 45-day ring | ACMS-RET-INC: life of structure or legal hold, whichever is longer | Incident controller, security lead, safety engineer, owner, AHJ scoped | D1 raw; never silently deleted |

`D1` is raw or pseudonymous payload, `D2` diagnostic or redacted, `D3` aggregate or non-identifying. A redacted export masks faces and plates. A pre-sales or rating export uses D3 only.

**Aggregation rule.** A per-house 15-minute series is **D2**, not automatically D3. It becomes D3 only when coarsened to at least a 24-hour bucket **and** grouped across at least 5 dwellings; a single-house daily series stays D2. Any finer release is D2 and names the dwellings or pseudonyms it exposes.

**Pseudonym map.** The map between `house_ref` / `operator_ref` and a person is its own sensitive class, ACMS-DP-PSM, with the privacy lead as custodian, a separate envelope key, separate access, retention to tenancy plus 6 years and a direct DSAR and deletion path. Record classes reference the map; they never embed a name.

**Retention classes.** Retention classes are inventory, not prose:

| Class | Applies to | Period |
|---|---|---|
| ACMS-RET-60 | K01/K02 report, ledger snapshot and invoice index | 60 years or life of structure, whichever is longer |
| ACMS-RET-INV | Raw invoice payload behind a retained index and hash | 10 years |
| ACMS-RET-LIFE | As-built, NCR, machine log, safety and security windows | Life of structure or legal hold |
| ACMS-RET-SAF | Safety-event payload and pre/post stream | Life of structure or legal hold |
| ACMS-RET-SEC | Security-event payload, data-access audit and containment window | Life of structure or legal hold |
| ACMS-RET-ACC | Physical access audit | 3 years |
| ACMS-RET-INC | Incident records, custody and legal-hold scope | Life of structure or legal hold, whichever is longer |

**Service classes and object lock.** Every service record class maps to a retention class and a lock rule; there is no unmapped service record.

| Service class | Retention class | Object lock |
|---|---|---|
| `registry_frozen` | ACMS-RET-LIFE | WORM, object-locked |
| `head` | ACMS-RET-LIFE | WORM, object-locked |
| `receipt` | ACMS-RET-SEC | WORM, object-locked |
| `manifest` record and package seal | ACMS-RET-LIFE | WORM, object-locked |
| `fork_resolution` | ACMS-RET-LIFE | WORM, object-locked |
| `calibration` | ACMS-RET-LIFE | WORM, object-locked |
| `clock_change`, `gap_drop`, `heartbeat` | ACMS-RET-LIFE | object-locked |
| `zone_state`, `runtime_state`, `buffer_threshold`, `task_wait` | ACMS-RET-SAF / ACMS-RET-LIFE | object-locked |
| `witness_ack` | subject class retention | object-locked, WORM for safety, security and incident subjects |
| `access_log` physical | ACMS-RET-ACC | object-locked |
| `access_log` data | ACMS-RET-SEC | WORM, object-locked |
| `incident` | ACMS-RET-INC | WORM, object-locked |

## 3. Isolation and encryption

- **Segmentation:** build OT and each dwelling are segmented in both directions. Each dwelling has one VLAN, one VRF, one mTLS gateway identity, a telemetry partition and one envelope key per dwelling and data class; build OT has its own segment and cannot read a dwelling beyond declared ports. The guest VLAN is separate and cannot reach build OT, the update server or neighbour partitions.
- **P0 scope:** the V0 house gets the same resident, guest and build-OT segmentation, with a tenancy period and ID. The P0 ACMS-G5A run tests resident/guest to build OT, build OT to the dwelling, and telemetry partition to partition. The V4 apartment-pair, dwelling-to-dwelling revalidation runs in the ACMS-G5A re-run at P3 exit before V4 occupancy. One cross-tenant read is a fail.
- **Tenancy and turnover:** the tenancy ID and period are bound to every dwelling key and grant. Move-out produces a full export, then deletes tenant payload by class and revokes every device, key and grant. The next tenancy re-wraps keys with a new owner-held wrapping key; the prior key version stays recoverable for retained safety and as-built evidence.
- Telemetry is encrypted at rest and in transit. Decrypt access is logged with actor, purpose, record range and result.
- Keys split into four domains. **Persistent per-dwelling infrastructure keys** wrap energy, maintenance, machine-health, physical access and cost/KPI payload for that dwelling; they persist across tenancy and are escrowed. **Persistent class-evidence keys** wrap safety, security, incident, task-trace, as-built and NCR evidence; they persist for the structure life and are escrowed. **Destroyable per-tenancy keys** wrap only explicitly tenant-personal payloads: occupant presence and occupant-supplied payload. A separate **pseudonym-map key domain** wraps ACMS-DP-PSM and is neither a class-evidence nor a per-tenancy key.
- Keys are owner-controlled envelope keys, wrapped by an owner-held key the vendor never sees. Rotation is 12 months; revocation is immediate on loss, turnover or incident. Per-object key versions are recorded; re-wrap happens on rotation and tenancy change, never by rewriting the record.
- Signing keys and encryption keys have **separate custody**: the HSM signing identity is not a data key. Encryption key versions persist for the evidence lifetime, sit in independent escrow, and are restored in an annual restore and decrypt test from ACMS-G5A onward.
- **Crypto-shred rule:** destroying a per-tenancy key deletes only that tenancy's tenant-personal payload. It must not destroy long-retention infrastructure or cost/KPI evidence, nor safety, as-built, incident or NCR evidence. Those are wrapped under escrowed infrastructure or class-evidence keys that survive tenancy end; the tombstone identifies the destroyed per-tenancy key version and the surviving infrastructure and class-evidence key versions, and the retained evidence survives the shred.
- **Turnover rule.** A turnover test covers every retention class: it proves that only tenant-personal payload is destroyed, that escrowed infrastructure, class-evidence and pseudonym-map keys still decrypt their retained classes, and that ACMS-RET-LIFE, ACMS-RET-SAF, ACMS-RET-SEC, ACMS-RET-INC and ACMS-RET-60 evidence survives. A turnover that destroys energy, maintenance, machine-health, physical-access or KPI history is a fail.
- **Escrow gate:** ACMS-G3 establishes a named escrow agent and the release conditions, and proves a first restore of an escrowed infrastructure and class-evidence key. ACMS-G4B and ACMS-G5A revalidate escrow and restore; ACMS-G5A repeats the restore before occupancy and in the P3 re-run. A missing agent, release condition or restore proof holds the gate.
- The HSM signing identity is separate from data encryption keys; ACMS-IF-045 covers its ceremony and ACMS-IF-048..058 cover time, the machine attested-time path, evidence service, ingest and WORM.

## 4. Archive, region, DPA and egress

**Before the first imaging or capture (P0-S0, inside the ACMS-G3 pack):**

- privacy notice issued to workers, contractors and residents, with named privacy-lead contact and complaint route, plus an adjacent-occupier notice and the same complaint route in the privacy pack;
- signed DPA and complete subprocessor list;
- archive region and provider role, with a residency statement;
- archive availability, retention class support, and object-lock attestation;
- egress allowlist by destination, port and purpose;
- on-call rota and contact table, and a sealed offline site-location emergency pack for use when the network or archive is unavailable; both are exercised in the G3 tabletop.

**At ACMS-G3:** named escrow agent and written release conditions, plus a first restore proof for escrowed infrastructure and class-evidence keys. **Before ACMS-G4B:** restore and deletion evidence from the archive; named archive custodian and independent auditor acceptance; escrow and restore revalidated. Every owner and AHJ evidence replica is WORM or object-locked; a non-WORM replica is not the evidence copy.

All of these are TBD until they exist and cannot be asserted in a gate pack. None exists yet. The archive is encrypted with owner-held keys; the provider cannot read plaintext. The archive is a precondition, not a late fit-out item; imaging starts only after the notice and archive availability are in the G3 pack.

## 5. Local buffer and gaps

This section is the **data-storage** buffer, not the material or energy buffer behind K13. A K13 buffer record names `buffer_class` material or energy, its level or SoC, threshold state and task wait; it does not use the 45-day ring.

- The local buffer holds **45 days at the declared maximum channel rate plus 25 percent headroom**. Exact bytes are TBD from the channel inventory before ACMS-G3.
- Safety and security records stream continuously to off-host WORM with signed digests; local copies are append-only.
- **No local eviction before the per-class archive receipt.** The receipt names chain head, record count, byte count and WORM object lock. A missing receipt holds the class.
- A storage alarm sounds at **80 percent**, a replication-lag alarm at 15 minutes, and a missing-receipt alarm per class.
- Eviction is bounded and only for non-safety classes: oldest first inside the same class, never across a legal hold, never before its receipt.
- Every gap or drop writes an explicit record with class, count, first and last missing time, cause and disposition. Safety and security events are never silently discarded; a full buffer sheds lower classes first.
- A wipe that removes a local class before the WORM receipt or before detection is a finding. The archive fork and wipe drill is CY-25.
- A 30-day stale CRL blocks updates but local control continues. Safety is unaffected.

## 6. Deletion, legal hold and DSAR

Priority is **legal hold > DSAR > baseline retention**.

- Deletion writes a tombstone with record ID, class, hash, time and reason, then deletes the payload. Non-identifying chain anchors, hashes, manifests and aggregate evidence stay.
- Backups are crypto-shredded by destroying the per-tenancy key; the tombstone names that key version and the surviving infrastructure, class-evidence and pseudonym-map key versions. Escrowed infrastructure, safety, security, incident, as-built, NCR and KPI keys survive so a tenancy shred does not destroy long-retention evidence.
- A DSAR is acknowledged in 30 days; the same 30-day clock is not claimed for an offline archive until delivery is confirmed.
- Offline commands are queued with receipt, delivery and execution timestamps. A command without a delivery receipt is `pending`, not `done`; no 30-day confirmation is issued before delivery.
- Aggregate, non-identifying evidence may be retained after deletion.

## 7. Export rules

CSV export is UTF-8, RFC 4180 quoting, one header row, and CRLF or LF declared in the manifest. Any text field beginning with `=`, `+`, `-`, or `@` is prefixed with an apostrophe so a spreadsheet does not evaluate it. Exports carry a schema version, record count, hash manifest and tombstone list.

Exports are role-based: raw for owner, AHJ and auditor grants; diagnostic for service; redacted for resident sharing and public aggregates.

## 8. Access grants

- Data access and physical access are separate: data access names actor, purpose, record or export scope and result; physical access names subject, door or dock and result. A grant covers only data scope, never a door.
- The owner has standing access to owner-path data and may delegate.
- AHJ and insurer access is scoped by purpose, record class, date range and named holder; it expires at **90 days or earlier** and is renewable by a new grant. No permanent external account.
- A grant is revoked on role change, tenancy end, or incident containment.
- Grant expiry is enforced in the IdP, not by calendar review. Continued access after expiry without a new grant is a **security incident**, not a benign event: the attempt is logged and the grant is disabled.
- Every decrypt and export under a grant is logged.

## 9. Build-site worker and contractor notice

The notice is issued before the first imaging task (P0-S0) and repeated at site induction. It states:

- faces, plates, neighbouring property, adjacent occupiers and interior spaces may be captured;
- purpose is progress, NCR, as-built and safety, not marketing;
- retention is raw 90 days after acceptance unless an incident or NCR holds it; hashes and manifests stay;
- redaction is available for faces and plates on request;
- access is limited to owner, CAX, AHJ and the worker on request;
- the privacy lead and a contact route are named, with a complaint and adjacent-occupier route.

The ACMS-G3 pack carries the issued notice, DPA, subprocessor list, contacts and archive availability; ACMS-G4B and ACMS-G5A audits check them against actual practice.

## 10. Gate binding

- **ACMS-G3:** channel inventory and exact buffer bytes; encryption and identity provisioning; named escrow agent, release conditions and first infrastructure/class-evidence key restore proof; notice, DPA, subprocessor list, contacts and archive availability before first capture.
- **ACMS-G4B:** archive restore evidence, escrow and class-evidence key restore revalidation, egress allowlist, build-network privacy audit, per-class receipt and lag alarm.
- **ACMS-G5A:** V0 resident/guest and dwelling-segmentation test, turnover test across every retention class, grant-expiry enforcement and decrypt audit, export/deletion audit, resident notice and withdrawal route, escrowed infrastructure and class-evidence key restore test, first annual restore and decrypt test.
- **ACMS-G5A re-run at P3 exit:** V4 apartment-pair tenant isolation and class-evidence key restore test before V4 occupancy.
- **ACMS-G7:** retention and restore audit after 12 months.

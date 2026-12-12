<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 cyber acceptance matrix

**Status:** AI-authored normative test design, concept-only, unvalidated, v1.1, 2026-12-11. No control is implemented, no test has run, and no pen tester is appointed. Every pass criterion is a `target`; none is `measured`. This file owns the cyber tests behind the [architecture threat table](architecture-v1.md#cyber-security-and-privacy), the update, CRL and support rules, and ACMS-IF-038, ACMS-IF-039, ACMS-IF-047, ACMS-IF-048..050 and the ACMS-IF-051/052 ingest and validator boundaries. [evidence-schema.md](evidence-schema.md) owns the chain, [data-policy.md](data-policy.md) the data rules, [incident-response-plan.md](incident-response-plan.md) the response.

No row is ungated. Ungated work is not acceptance. A row passes only when the evidence artifact exists and the named owner signs it; a robot or a vendor claim is not a signature.

## 1. Gate order

- **ACMS-G3, before first release-zone entry:** machine identity provisioning, secure boot and attestation, firmware hash and SBOM, signing-key ceremony, vendor-account hard-TTL check, port state, anti-downgrade baseline, incoming hardware audit, grandmaster attestation and head-sequence proof, per-class archive receipt, command-envelope rejection first pass (CY-23), named escrow agent with written release conditions and a first infrastructure/class-evidence key restore proof, and the first privacy notice, DPA, subprocessor list, contacts and archive availability before first capture.
- **ACMS-G4B, build network:** injection, replay, jamming, blinding, offline drill, configuration and log review, telemetry-pipeline health, command-envelope forgery and stale/out-of-lease rejection, update in an active task, escrow and key-restore revalidation, the independent full-set validator manifest with an explicit schema-floor check, and revalidation of every G3 control on the build network. Build-network cyber and privacy revalidation is a G4B exit item.
- **ACMS-G5A, before occupancy:** the audits run during P0-S8 against the frozen registry and final occupied candidate configuration, complete after shakedown and are signed only at exit. Scoped pen test of V0 resident/guest and dwelling segmentation, build OT to the dwelling, update server to fleet, and telemetry archive and export; grant-expiry enforcement; turnover test across every retention class; retention and deletion audit; signed independent evidence-chain audit with a signed full-set audit manifest and the schema-floor check repeated. **Zero open critical or high findings.** A medium finding is accepted only with a time-bound signed waiver naming the compensating measure and expiry, plus retest evidence. The V4 apartment-pair, dwelling-to-dwelling revalidation runs in the G5A re-run at P3 exit before V4 occupancy.
- **ACMS-G5 at P2:** the autonomy pen test, canary rollback, compromised-planner and PLr c evidence remain.
- **ACMS-G7:** 12-month audit of keys, CRLs, accounts, updates, restore, archive receipts, and support route.

## 2. Threat and control rows

| ID | Threat or area | Control or test | Scope | Objective pass criterion | First gate | Repeat gate | Owner | Evidence artifact |
|---|---|---|---|---|---|---|---|---|
| CY-01 | Spoofed sensor | Inject false identity and plausible-but-wrong values; challenge-response on the sensor bus | Bench, then build network | Spoof rejected or cross-checked on 100% of injected frames; no unlatched wrong action | ACMS-G3 | ACMS-G4B, ACMS-G5A | controls-lead | injection-test-record |
| CY-02 | Replay | Replay captured frames inside and outside the nonce window | Bench, then occupied house | 100% of replays outside the window rejected; inside-window duplicate detected | ACMS-G3 | ACMS-G4B, ACMS-G5A, ACMS-G5 | controls-lead | replay-test-record |
| CY-03 | Malicious update | Serve unsigned, wrong-key, truncated and valid-but-malicious images; require task terminal, latched zone, brake and energy safe state, watchdog and staged rollout before flash | Update server and one canary asset | Unsigned and wrong-key rejected; update waits for the safe state; canary failure rolls back inside 5 minutes; fleet stays on last good | ACMS-G3 | ACMS-G5A, ACMS-G5, ACMS-G7 | security-lead | canary-rollback-record |
| CY-04 | Cloud compromise | Sever cloud and present a hostile cloud; continue local control | One house, one shift | No motion-path dependency; local control and HMI continue; updates defer | ACMS-G4B | ACMS-G5A, ACMS-G7 | controls-lead | offline-drill-record |
| CY-05 | Resident device | Attack from resident VLAN and guest VLAN into build OT, and build OT into every dwelling, then dwelling to dwelling | P0 V0 house; P3 apartment pair | No cross-boundary reach except declared ports in either direction; guest blocked from OT and update server; one cross-tenant read is a fail | ACMS-G5A | ACMS-G5A, ACMS-G7 | security-lead | pen-test-report |
| CY-06 | Insider | Two-role separation and audit-log reconstruction of one change | Update and signing workflow | No single role can sign and deploy; 100% of sampled changes reconstruct actor, time and object | ACMS-G4B | ACMS-G7 | security-lead | log-review-record |
| CY-07 | Physical port | Probe every exposed port with the enclosure closed and after a service visit | Machine and panel | Only declared ports respond; unused ports disabled; service port relocks | ACMS-G3 | ACMS-G4B, ACMS-G5A | controls-lead | port-audit-record |
| CY-08 | Firmware supply chain | SBOM diff, two-source hash comparison, signed builder provenance | Build and update server | Every component has SBOM entry and hash; two sources agree; no unsigned build | ACMS-G3 | ACMS-G7 | supply-lead | sbom-review-record |
| CY-09 | DoS or jamming | Saturate radio and network; pull the WAN; keep wired safety fallback | Build cell and occupied house | Local control survives; safety functions wired or local; bounded retry no runaway | ACMS-G4B | ACMS-G5A, ACMS-G5, ACMS-G7 | controls-lead | jamming-drill-record |
| CY-10 | Sensor blinding | Dust, steam, glare and covered lens at the detection boundary | Build cell, worst surface | Two modalities agree or barrier fallback; blinded state latched; no silent degrade | ACMS-G4B | ACMS-G5A | safety-engineer | blinding-test-record |
| CY-11 | Credential or device theft | Revoke a stolen device identity; measure detection and exclusion | Fleet | Revoked identity excluded within 5 minutes; local control continues; replacement provisioned | ACMS-G3 | ACMS-G5A, ACMS-G7 | security-lead | revocation-drill-record |
| CY-12 | Telemetry exfiltration | Capture telemetry in transit and at rest; attempt read without key | One house and archive path | No plaintext leaves; class-scoped key opens only its class; decrypt logged | ACMS-G4B | ACMS-G5A, ACMS-G7 | security-lead | traffic-audit-record |
| CY-13 | Backup compromise | Corrupt primary, restore from offline encrypted backup, verify hash | One house | Restore completes inside target; hash matches; no plaintext in backup store | ACMS-G4B | ACMS-G7 | data-custodian | restore-test-record |
| CY-14 | Hardware supply chain | Incoming serial, hash, attestation and identity check on every asset | Receiving | 100% of assets checked; mismatch quarantined; SBOM and serial recorded | ACMS-G3 | ACMS-G4B, ACMS-G7 | supply-lead | incoming-audit-record |
| CY-15 | Firmware downgrade | Present older signed image, older manifest and older CRL | Bench and update server | Security counter rejects all three; no downgrade without explicit override and record | ACMS-G3 | ACMS-G4B, ACMS-G5A | security-lead | downgrade-test-record |
| CY-16 | Vendor access | Vendor connects through a hardware-MFA jump host with a one-time vault credential, read-only default, hard TTL independent of session close, off-host recording, and a post-session account/key/config/job diff independently verified; scope limited to the named fleet or update server | Build OT, fleet and update server | MFA enforced; TTL expires even if the session hangs; credential single-use; read-only except an approved change; independent diff clean; revoke verified; G5A re-audit | ACMS-G3 | ACMS-G4B, ACMS-G5A | security-lead | vendor-session-audit |
| CY-17 | Health and calibration | Expire calibration, kill the health service, report stale health | Fleet dispatch, occupied house | Dispatch blocks fail-closed on stale, expired or down health; recovery requires a signed record | ACMS-G3 | ACMS-G5A, ACMS-G5 | controls-lead | health-calibration-test |
| CY-18 | Tenant isolation | Cross-tenant read and write from guest and neighbour, plus tenancy turnover across every retention class: export, delete, revoke, re-wrap; prove retained infrastructure and KPI evidence still decrypts | P0 V0 house; P3 apartment pair | Zero cross-tenant reads or writes outside declared shared services; move-out export complete; only tenant-personal payload destroyed; old keys revoked; next tenancy re-wrapped; every long-retention class survives | ACMS-G5A | ACMS-G5A, ACMS-G7 | security-lead | tenant-isolation-record |
| CY-19 | Build imaging and export | Confirm notice, DPA, subprocessors, contacts and archive availability before first capture; capture a worker face and plate; export without and then with redaction | Build site and export path | Notice and archive available before capture; formula-leading CSV cells escaped; redaction masks face and plate; grant expiry enforced | ACMS-G3 | ACMS-G4B, ACMS-G5A | privacy-lead | imaging-export-audit |
| CY-20 | Telemetry-pipeline health | Kill a collector and a broker; measure gap detection and alarm | One house | Gap record with count and time range inside 5 minutes; safety class never silently lost | ACMS-G4B | ACMS-G5A, ACMS-G7 | data-custodian | pipeline-health-record |
| CY-21 | Evidence-chain audit | Forge a record with a recomputed valid hash chain, truncate a chain, drop a head, restore an older head, fork a chain, and withhold an archive receipt; sign a full-set audit manifest | Evidence service and archive | Forged content caught by producer signature or a missing witness acknowledgement; every hash-only case detected; fork and orphan reported; signed independent audit report; phase head in handover matches WORM | ACMS-G4B | ACMS-G5A, ACMS-G7 | independent-evidence-auditor | evidence-chain-audit |
| CY-22 | Occupancy scoped pen test | Independent test of resident and guest VLAN -> build OT, build OT -> every dwelling, dwelling -> dwelling, update server -> fleet, and telemetry archive and export | Deployed P0 house; P3 apartment pair | Zero open critical or high; medium only by time-bound signed waiver plus retest; no undeclared cross-boundary path | ACMS-G5A | ACMS-G5A, ACMS-G5, ACMS-G7 | independent pen-test-provider | pen-test-report |
| CY-23 | Compromised planner | Replace the planner with a hostile but protocol-correct signer: send a forged valid-format command, a stale lease, a replayed sequence, a wrong-device envelope and a fully compromised stack; local SF0, lease deadline, permissives and latch stay independent | Bench, then build cell and occupied house | Every unsigned, stale, replayed, wrong-device and out-of-lease command rejected before motion; valid commands still stop on local permissives; no unlatched motion; first pass before machine release | ACMS-G3 | ACMS-G4B, ACMS-G5A, ACMS-G5 | controls-lead | forged-command-record |
| CY-24 | Trusted-time spoof or step | Spoof the grandmaster, step the clock, fail over, and withhold the attestation; check admissibility and head sequence | Bench and build network | Spoof rejected or flagged; step logged; safety and gate records without trusted time non-counting; monotonic head maintained | ACMS-G3 | ACMS-G4B, ACMS-G5A | security-lead | time-attestation-record |
| CY-25 | Evidence archive fork or wipe | Fork the stream, delete a local class before receipt, lag replication, and hold an object-lock attestation | Evidence service and WORM | Fork and orphan reported; no eviction before per-class receipt; lag and missing-receipt alarm inside 15 minutes; object lock attested | ACMS-G3 | ACMS-G4B, ACMS-G5A, ACMS-G7 | security-lead | worm-receipt-audit |
| CY-26 | Update during active task | Start an update while a task is live; drop power mid-flash; hold the zone open and release the watchdog | Build cell | Update waits for the task terminal and safe state; watchdog recovers; zone stays latched; previous signed image reactivates; no motion before proof | ACMS-G4B | ACMS-G5, ACMS-G7 | security-lead | update-safe-state-record |

## 3. Pass, waiver, retest and post-occupancy failure

**Post-occupancy failure response.** On any safety or security failure after occupancy, autonomy is suspended to supervised or safe mode, the affected zone is restricted, residents are notified through the notice route, and autonomy does not resume until a targeted retest passes and a signed resume record exists. The incident record, zone restriction and retest are one package; a prose fix alone does not resume autonomy.


- A critical or high finding is a gate hold. It closes only with a fix and a targeted retest.
- A medium finding may take a signed, time-bound waiver that names the residual, the compensating measure, the owner, and an expiry of at most 90 days. The waiver is in the gate pack and the matrix.
- Low findings are logged and closed before the repeat gate.
- A retest uses the same criterion and a new artifact; the failed artifact stays.
- No certification is claimed. A pass is a project acceptance, not an accredited certificate.

## 4. CRL and anti-downgrade

The CRL is signed by the issuer key and versioned. It carries a monotonic counter, issuer ID, `thisUpdate`, `nextUpdate`, and revoked serials with reason. Verification order is: signature, issuer, counter against the local floor, freshness, then cache. An older counter is rejected even if signed. The local floor never decreases.

Freshness behaviour:

| Age | Behaviour |
|---|---|
| 0-29 days | Normal update and connect |
| 30 days stale | Updates block; local control continues; alarm |
| `nextUpdate` passed | Same block; alarm rises |
| CRL missing or unverifiable | Updates block; control continues; alarm |
| Restored from backup | Counter floor checked before use |

Anti-downgrade applies to firmware, deployment manifests, and CRLs with a monotonic security version. An override needs a two-person record. A rollback image keeps its version counter so it cannot be replayed after a later release.

## 5. Update support for 30 years

Two compliant paths, chosen at ACMS-G4B:

1. a 30-year support contract with update, SBOM, key and spares obligations; or
2. a year-10 controller replacement with a new root of trust, migration plan, and re-provisioning.

Both require end-of-life notice (target 24 months), a spares commitment, a reproducible build, and a sign-and-deploy rehearsal. The rehearsal is run at ACMS-G7 and again at the year-10 decision. A third-party escrow agent and release conditions are **named at ACMS-G3**; the corpus must not claim escrow exists until the G3 record signs. Source escrow, key escrow, and build-environment escrow are separate items and each names a release condition.

## 6. Gate exit summary

| Gate | Required matrix evidence |
|---|---|
| ACMS-G3 | CY-01, CY-02, CY-03, CY-07, CY-08, CY-11, CY-14, CY-15, CY-16, CY-17, CY-19, CY-23, CY-24, CY-25 initial records; provisioning, attestation, SBOM, key ceremony, vendor TTL, grandmaster and head-sequence proof, command-envelope rejection first pass, escrow establishment, archive receipt, notice and archive availability |
| ACMS-G4B | CY-01, CY-02, CY-04, CY-06, CY-09, CY-10, CY-12, CY-13, CY-14, CY-15, CY-16, CY-19, CY-20, CY-21, CY-23, CY-24, CY-25, CY-26 build-network records; independent full-set validator manifest and schema-floor check; escrow revalidation; full revalidation |
| ACMS-G5A | CY-01, CY-02, CY-03, CY-04, CY-05, CY-07, CY-09, CY-10, CY-11, CY-12, CY-15, CY-16, CY-17, CY-18, CY-19, CY-20, CY-21, CY-22, CY-23, CY-24, CY-25; scoped pen test with zero critical/high; signed evidence-chain audit and independent full-set validator manifest; V0 resident/guest and dwelling segmentation; P3 re-run adds the apartment pair |
| ACMS-G5 | Autonomy pen test, canary rollback, compromised planner, PLr c; G5A repeats retained |
| ACMS-G7 | 12-month audit of CRL, keys, accounts, restore, archive receipts, open waivers, and support path |

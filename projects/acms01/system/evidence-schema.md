<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 evidence record schema

**Status:** AI-authored normative design, concept-only, unvalidated, version **ACMS-EV-3.0**, 2026-12-12. No record exists and no schema is human-frozen. Every value is a `target`, `assumption`, or `TBD`; none is `measured`. A robot record is evidence, never a release. This file is the record contract behind ACMS-IF-017, ACMS-IF-048..058 and K12. [data-policy.md](data-policy.md) owns retention, access, keys and deletion; [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) owns the acceptance tests; [incident-response-plan.md](incident-response-plan.md) owns preservation during an incident. [architecture-v1.md](architecture-v1.md) section 10 binds them.

**Version and floor rule:** a compatible addition is a minor version; a removed, renamed, or re-typed mandatory field is a major version. ACMS-EV-3.0 is major because witness acknowledgements moved from the base record into a separate signed record, `buffer_state` split into `buffer_threshold` and `task_wait`, `not_applicable` left the event-class list, and `attested_bench` joined `time_source`; the earlier EV-2.0 shift of applicability to the matrix, the signed envelope and the reader-held schema floor stays. A draft is issued at P-1 entry, exercised on P-1, and frozen at ACMS-G3 before the first release-zone entry. Every task registry and gate pack records the frozen version and SHA-256. Records carry `schema_version`. **`schema_floor` is a validator and gate-pack property, not a writer choice:** each reader and validator declares its floor in a signed validator manifest (section 7), and a record below the floor is rejected as `schema_below_floor`.

## 1. Record envelope, canonicalization and signing

A record is an envelope with three parts. Only the first is producer-authored.

1. **Producer payload.** The explicit producer field set in Table 1. The producer computes `payload_hash` over it and signs it.
2. **Service ingest receipt.** The evidence service, after validation, adds `ingest_sequence`, `chain_position`, `ingest_utc`, `clock_skew_ms`, `skew_uncertainty_ms`, signs them in `ingest_receipt` against the subject payload and producer hash, and computes `record_hash`. These fields are not producer-signed and cannot be chosen by the producer.
3. **Authorization set.** `producer_signature` and, on a head, `head_signature`. Witness acknowledgements are not in the base envelope; they are separate, later records (section 6).

**Canonicalization.** `payload_hash` is SHA-256 over the RFC 8785 canonical bytes of the producer payload; where a content manifest is required, `manifest_hash` is one of those payload fields. The excluded keys are exactly `payload_hash`, `producer_signature`, `ingest_receipt`, `head_signature` and `record_hash`; absent keys are omitted, never emitted as null. `producer_signature` signs the ASCII domain string `ACMS-EV-PRODUCER` plus `payload_hash`. `ingest_receipt` signs `ACMS-EV-INGEST` plus `payload_hash` plus the canonical receipt values plus the `producer_signature` value, under the evidence-service key. `record_hash` is SHA-256 over the fixed canonical producer-plus-ingest set: every producer payload key, `payload_hash`, `producer_signature`, and every `ingest_receipt` value including its signature. `head_signature` and `record_hash` are excluded. No witness acknowledgement is hashed into the base record, so there is no circularity and no later-record commitment. The full canonicalization profile is frozen with the schema.

**Witness acknowledgement order.** A required witness writes a separate signed `witness_ack` record after the subject record. It carries `subject_record_hash`, `subject_payload_hash`, the witness identity, device, role and key, `witnessed_utc` and the witness signature. The subject `record_hash` exists before the acknowledgement; the acknowledgement links into the subject chain, and later records and signed heads cover it. A gate-relevant subject stays `pending_witness` until its required acknowledgement is valid and is itself covered by a signed head. `witnessed_utc` is the evidence for the 5-minute completion SLA in section 6.

**Producer attestation.** Before the first record of a boot is accepted, a verifier checks a signed quote or signed reference over the measured firmware hash, measured configuration hash, boot counter and a fresh nonce, and records the measurement reference, boot counter and nonce in `producer_attestation`. The attestation signature uses a verifier key in a different custody domain from the producer. A producer whose quote fails, is stale, or is not bound to the nonce is `bad_signature`, and its records do not enter the chain until re-attested.

**Calibration.** A measured record names `instrument_id` and `instrument_calibration_id`. The calibration record binds a signed certificate hash, the laboratory identity and signing key, the standard used, a traceability reference and a required independent witness acknowledgement. An asset controller cannot self-certify its own calibration; the laboratory signs and an independent witness acknowledges. Expired, missing, unbound or self-certified calibration is `stale_calibration`.

**Field table.** `M` is mandatory on every record; `C` is conditionally mandatory per section 2; `S` is service-added; `K` is a signature. No mandatory field may be blank. A conditional field that does not apply is `not_applicable` with a reason.

| Field | Type | Rule |
|---|---|---|
| `schema_version` | semver | M; version the record was written under |
| `record_id` | UUIDv7 or ULID | M; unique, never reused; lexical order is not the order authority |
| `record_class` | enum | M; section 2 only, distinct from `event_class` |
| `event_class` | enum | M; section 4 only, constrained by the section 2 row |
| `task_id` | stable ID | C; released task instance, absent on service records |
| `task_registry_id` | stable ID | C; registry that released the task |
| `task_registry_version` | semver plus SHA-256 | C; frozen before the task can start |
| `registry_freeze_receipt` | `sha256://` URI | C; signed freeze receipt, required on every `released` record |
| `project_id` | stable ID | M; programme and project |
| `site_id` | pseudonymous ID | M; no address or coordinate required |
| `house_id` | pseudonymous ID | C; `not_applicable` on the P-1 bench |
| `fixture_id` | stable ID | C; P-1 bench fixture or pad, replaces `house_id` on P-1 |
| `phase` | enum | M; P-1, P0-P4, or P2M |
| `zone` | stable ID | C; release zone or cell |
| `asset_serial` | string | C; machine or tool serial, absent on service records |
| `run_id` | ULID | M; controller boot or evidence-service run |
| `attempt` | integer | M; starts at 1 and increments on retry |
| `session_id` | ULID | M; operator or autonomous session |
| `firmware_hash` | `sha256://` URI | C; exact controller and tool firmware |
| `configuration_hash` | `sha256://` URI | C; exact configuration bundle |
| `producer_attestation` | object | C; verifier-signed quote reference, firmware and configuration measurements, boot counter and nonce |
| `event_utc` | RFC 3339 UTC, millisecond | M; source event time, not ingest time |
| `time_source` | enum | M; `ptp`, `attested_bench`, `authenticated`, `ntp`, `local` |
| `time_authority_id` | string | C; grandmaster or time-service identity |
| `time_attestation` | object | C; signed GM nonce plus `event_utc`, or signed time token with validity window and payload binding |
| `pose` | object | C; frame, x, y, z, yaw, quaternion |
| `pose_covariance` | 6x6 | C; same frame as the pose |
| `instrument_id` | string | C; every measurement instrument |
| `instrument_calibration_id` | `sha256://` URI | C; binds the signed calibration certificate hash; expiry rides in the calibration record |
| `raw_content_uri` | `sha256://<hex>` | C; content-addressed raw payload |
| `media_type` | RFC 6838 | C; for example `application/json`, `image/jpeg` |
| `byte_size` | integer | C; exact raw payload bytes |
| `manifest_id` | stable ID | C; record content-manifest identity |
| `manifest_hash` | `sha256://` URI | C; content-manifest digest at signing |
| `manifest_uri` | `sha256://` URI | C; resolvable content-manifest location |
| `manifest_entry` | string | C; offset and entry ID in the content manifest |
| `operator_ref` | pseudonymous ID | C; never a personal name in the record |
| `house_ref` | pseudonymous ID | C; resident-facing reference |
| `robot_id` | stable ID | C; autonomous actor |
| `part_lot` | string | C; consumed lot or serial |
| `measured_value` | decimal | C; SI value with unit |
| `unit` | UCUM string | C; required with a measured value and with a buffer wait |
| `tolerance` | object | C; lower and upper bound |
| `verdict` | enum | C; `pass`, `fail`, `not_applicable` where the class decides |
| `ncr_link` | stable ID | C; required on every fail |
| `incident_id` | `ACMS-INC-<YYYYMMDD>-<nnn>` | C; required on safety, security, containment and incident records |
| `previous_hash` | `sha256://` URI or `genesis` | M; prior `record_hash` in the chain |
| `chain_id` | string | M; chain scope and identity, section 5 |
| `payload_hash` | `sha256://` URI | M; producer-computed hash over the canonical payload |
| `retention_class` | enum | C; section 2 row value, mandatory where the class defines one |
| `ingest_sequence` | integer | S; strictly increasing per evidence service, the ordering authority |
| `chain_position` | integer | S; starts at 0 at genesis, increments by one; unique with `chain_id` |
| `ingest_utc` | RFC 3339 UTC, millisecond | S; service receipt time |
| `clock_skew_ms` | integer | S; measured skew at ingest, signed value |
| `skew_uncertainty_ms` | integer | S; single combined measured uncertainty, at or below 50 ms for gate use |
| `ingest_receipt` | object | S; service key ID, version, algorithm and signature over the receipt |
| `record_hash` | `sha256://` URI | S; canonical envelope hash committed by the next record and the head |
| `producer_signature` | object | K; role, key ID, key version, algorithm, attestation identity, attestation nonce, canonicalization and signature |

`house_ref` and `operator_ref` are pseudonymous. The pseudonym map is its own class in [data-policy.md](data-policy.md); the record does not carry a name.

## 2. Applicability matrix

`record_class` is not `event_class`. A row below is the only permission for a class. `event_class` must be in the row's allowed set; `service` marks a service record with no task or state event and is the only non-event value. `chain scope` is the only chain the class may use, except `fork_resolution` and `witness_ack`, which use the chain they resolve or acknowledge. `required conditional fields` apply in addition to Table 1; a conditional Table 1 field the row does not trigger is absent, not `not_applicable`. `data class / retention` names the [data-policy.md](data-policy.md) class and its retention; every class maps to exactly one row set.

**Common profiles.** Every class also carries the applicable profile: `producer_attestation` on the first record of every boot; `time_authority_id` and `time_attestation` on every `ptp` record and on `attested_bench` P-1 records; `firmware_hash` and `configuration_hash` on controller, tool and firmware-bearing records; `asset_serial` on asset records; `house_id` and `house_ref` on dwelling records and `fixture_id` on P-1; `operator_ref` on human-attended records; `raw_content_uri`, `media_type`, `byte_size` and manifest fields on raw media and manifest-bearing records; `instrument_id`, `instrument_calibration_id`, `measured_value`, `unit` and `tolerance` on measured records. A profile field the subject does not have is absent.

**Witness column.** `none` means no acknowledgement; `machine-or-human` allows an independent attested machine or service witness outside the producer controller or the named human roles; `human` means human only; `required` names the only eligible human roles. Every required acknowledgement follows section 6.

| `record_class` | Allowed `event_class` | Chain scope | Required conditional fields | Witness | Data class / retention |
|---|---|---|---|---|---|
| `task_lifecycle` | `released`, `start`, `progress`, `heartbeat`, `fail`, `abort`, `complete`, `cancelled` | `task` | `task_id`, `task_registry_id`, `task_registry_version`; `registry_freeze_receipt` on `released`; on terminals `terminal_reason`, `terminal_authority`; `ncr_link` on `fail`; `abort_reason`, `abort_authority` on `abort`; `cancel_reason`, `cancel_authority`, `cancel_scope` on `cancelled` | `required` on `complete`/`fail`/`abort`: CAX or independent-reviewer; P-1 bench: independent-reviewer | Task-trace / ACMS-RET-LIFE |
| `command` | `update` | `task` | `lease_id`, `lease_expiry_utc`, `command_seq`, `command_epoch`, `device_identity`, `command_payload_hash`, `command_signature` with signer role and key, `lease_token_hash`, `command_utc`, controller-signed `command_verdict` (`accept` or `reject`), `reject_reason` on reject | none | Task-trace / ACMS-RET-LIFE |
| `safety_event` | `threshold`, `open`, `update`, `close` | `safety` | `incident_id`, `asset_state`, `zone_state`, `pre_stream_ref`, `post_stream_ref`, `severity`; on `close`, `close_cause`, `close_authority`, `verification_ref` | `machine-or-human`: safety-engineer or competent-person; `human` on injury, near miss or containment | Safety-event / ACMS-RET-SAF |
| `security_event` | `threshold`, `open`, `update`, `close` | `security` | `incident_id`, `source_ref`, `containment_state`; on `close`, `close_cause`, `close_authority`, `verification_ref` | `machine-or-human`: security-lead or duty-security; `human` on containment | Security-event / ACMS-RET-SEC |
| `calibration` | `service`, `update` | `service` | `instrument_id`, `lab_id`, `calibration_certificate_hash`, `calibration_standard`, `traceability_ref`, `calibration_expiry_utc`, `calibration_result`, `instrument_calibration_id` | `required`: independent laboratory witness | Machine-health / ACMS-RET-LIFE |
| `as_built` | `update`, `close` | `task` | `revision`, `pose`, `deviation`, `verdict` | `required`: CAX or independent-reviewer | As-built / ACMS-RET-LIFE |
| `ncr` | `open`, `update`, `close` | `task` | `ncr_id`, `finding`, `containment`, `disposition`, `closure_state` | `required` on `close`: CAX or independent-reviewer | NCR / ACMS-RET-LIFE |
| `access_log` | `open`, `close`, `update` | `access` | `access_type` (`physical` or `data`), `access_subject`, `access_result`; physical adds `door_id` or `dock_id` and `credential_id`; data adds `actor_id`, `purpose`, `record_scope` or `export_scope`, and `grant_id` plus `grant_expiry_utc` when grant-based | none | Access / ACMS-RET-ACC for physical; Data-access / ACMS-RET-SEC for data |
| `incident` | `open`, `update`, `close` | `safety` or `security` | `incident_id`, `severity`, `detector_role`, `detection_source_ref`, `detection_utc`, `affected_refs`, `window_start_utc`, `window_end_utc`, `containment`, `custody_ref`, `legal_hold_scope`, `notification_state`; `close_verification` and `closed_utc` on close | `human`: safety-engineer or security-lead | Incident / ACMS-RET-INC |
| `registry_frozen` | `service` | `service` | `task_registry_id`, `task_registry_version`, `freeze_hash`, `freeze_receipt`, `freeze_signers`, `source_documents` | `required`: owner or CAX authority and independent-reviewer | Task-trace / ACMS-RET-LIFE |
| `gap_drop` | `threshold`, `update` | `service` | `gap_class`, `gap_count`, `first_missing_utc`, `last_missing_utc`, `gap_cause`, `gap_disposition` | none | Machine-health / ACMS-RET-LIFE |
| `clock_change` | `transition` | `service` | `clock_source_from`, `clock_source_to`, `step_ms`, `time_authority_id`, `time_attestation` | none | Machine-health / ACMS-RET-LIFE |
| `zone_state` | `transition` | `safety` | `zone`, `zone_state_from`, `zone_state_to`, `lease_id`, `lease_expiry_utc`, `transition_authority` | `required` on release: safety-engineer or competent-person | Safety-event / ACMS-RET-SAF |
| `runtime_state` | `transition`, `open`, `close` | `safety` | `runtime_state_type` and its subtype subset in the table below: `state_from`, `state_to`, `state_cause`, `asset_state`, `degraded_reason`, `dispatch_block_reason`, `credential_id`, `revocation_reason`, `update_version_from`, `update_version_to`, `rollback_reason`, `containment_state`, `resume_authority`, `resume_confirmation` | `required` on `resume`: safety-engineer or competent-person | Safety-event / ACMS-RET-SAF |
| `buffer_threshold` | `threshold` | `task` | `task_id`, `buffer_class` (`material` or `energy`), `buffer_unit`, `buffer_level` or `energy_soc_percent`, `buffer_state` (`normal`, `low`, `reserve`, `empty`), `buffer_threshold`, `buffer_config_hash` | none | Task-trace / ACMS-RET-LIFE |
| `task_wait` | `open`, `close` | `task` | `task_wait_id`, `task_id`, `buffer_class`, `buffer_unit`, `buffer_config_hash`, `task_wait_cause`; `open` adds `task_wait_start_utc`, `buffer_state`; `close` adds `task_wait_end_utc`, `closes_wait_record_hash` | none | Task-trace / ACMS-RET-LIFE |
| `heartbeat` | `heartbeat` | `task` | `heartbeat_interval_s`, `expected_event_set`, `expected_count`, `asset_state`, `degraded_reason` | none | Machine-health / ACMS-RET-LIFE |
| `head` | `service` | `head` | `head_scope`, `prior_head_hash`, `head_hash`, `head_sequence`, `interval_start_utc`, `interval_end_utc`, `interval_record_count`, `head_signature` | none | Task-trace / ACMS-RET-LIFE |
| `manifest` | `service` | `service` | `manifest_id`, `manifest_hash`, `manifest_uri`, `manifest_total_bytes`, `manifest_type` (`record` or `package_seal`); record manifests add `manifest_entry`; package seals add `record_manifest_ids`, `record_hashes` and `signed_head_ids` | `required` on `package_seal`: security-lead or data-custodian | Task-trace / ACMS-RET-LIFE |
| `receipt` | `service` | `service` | `receipt_type` (`archive` or `restore`), `head_hash`, `head_scope`, `record_count`, `byte_count`, `object_lock_ref` | `required`: security-lead or data-custodian | Security-event / ACMS-RET-SEC |
| `fork_resolution` | `service` | the resolved chain | `fork_id`, `collision_position`, `resolution_chain_position`, `surviving_branch_head`, `losing_branch_head`, `resolver_id`, `resolver_role`, `disposition` | `required`: independent-reviewer or security-lead | Task-trace / ACMS-RET-LIFE |
| `witness_ack` | `service` | the acknowledged chain | `subject_record_hash`, `subject_payload_hash`, `subject_chain_id`, `witness_role`, `witness_identity`, `witness_device`, `witness_key_id`, `witness_key_version`, `witnessed_utc`, `witness_signature`; `supersedes_witness_ack_hash` on a substitute | none | Subject class retention; Task-trace / ACMS-RET-LIFE default |

**`runtime_state` subtype subsets.** `runtime_state_type` is mandatory and selects one row.

| Subtype | Additional required fields |
|---|---|
| `degraded_mode` | `degraded_reason`, `resume_authority` |
| `dispatch_block` | `dispatch_block_reason` |
| `credential_revocation` | `credential_id`, `revocation_reason` |
| `update_rollback` | `update_version_from`, `update_version_to`, `rollback_reason` |
| `containment` | `containment_state` |
| `resume` | `resume_authority`, `resume_confirmation` |

**Terminal reasons.** `fail` carries `ncr_link`. `abort` carries `abort_reason` and `abort_authority` (machine, operator, interlock or safety function). `cancelled` carries `cancel_reason`, `cancel_authority` and `cancel_scope` (task, release amendment or registry amendment). Cancellation is an event, never a deletion.

**State-event closes.** A `safety_event` or `security_event` closes with `close` carrying `close_cause`, `close_authority` and `verification_ref`. A state close is not a task terminal and never substitutes for a task lifecycle terminal; an incident closes only with `close_verification` and `closed_utc`. Safety and security completeness requires a close for every opened event and incident, plus its witness ack and stream.

**Attempts and retries.** A retry creates a new attempt sub-chain. Its first record carries `replaces_task_id`, `prior_terminal_hash` and `retry_reason`; the prior terminal is never edited. `attempt` increments by one. A retry with a different registry version names the new freeze receipt.

**P-1 bench.** Bench records use `fixture_id` and `not_applicable` for `house_id` and `house_ref`; a bench fixture ID is stable for the rig line. P0 onward uses `house_id`. The convention is declared in the task registry, not chosen per record.

**Buffer configuration and split.** A `buffer_threshold` sample carries only the threshold state and needs no wait time. A `task_wait` is an `open` record and a later `close` record keyed by `task_wait_id` and `task_id`; the `open` carries `task_wait_start_utc` and the buffer state, and the `close` carries the mandatory `task_wait_end_utc` and `closes_wait_record_hash` naming the opening record. An open wait may show an end TBD without editing the opening record, so immutability holds; the pair is never merged or rewritten. `buffer_threshold` and the sample interval come from the frozen registry or a hashed configuration named by `buffer_config_hash`, never from the writer's chosen value. Missing or changed configuration is `insufficient_data` for K13.

## 3. Valid task order

Task order constrains only `task_lifecycle` records. A task lifecycle chain is `released` -> `start` -> (`progress` | `heartbeat`)* -> exactly one of `complete`, `fail`, `abort` or `cancelled`. No other lifecycle order is valid. Exactly one lifecycle terminal exists. The four terminals are exact and exhaustive; `close` is not a task terminal.

The other task-scoped records (`command`, `buffer_threshold`, `task_wait`, `ncr`, `as_built`, plus `witness_ack` and `fork_resolution` on the chain they acknowledge or resolve) share the `task` chain but are not lifecycle steps: they may interleave anywhere after `released` and may follow the terminal without changing the terminal count or making the lifecycle out of order. A task with no lifecycle terminal does not count. The released record must carry a registry line and a freeze receipt; a release without a registry line is `release_without_registry_line`. A registry line with no release is `registry_line_without_release`. A retry creates a new attempt sub-chain; its first record carries `replaces_task_id`, `prior_terminal_hash` and `retry_reason`. The prior terminal is never edited. `fail` carries `ncr_link` and the retry link; `abort` carries `abort_reason` and `abort_authority`; `cancelled` carries `cancel_reason`, `cancel_authority` and `cancel_scope`.

The registry marks the task cancelled; the released task stays in the denominator unless a written, signed and separately versioned release amendment removes it before execution. The cancellation rate (cancelled / released per phase) is reported with every K12 report; above 10 percent triggers a written review of release quality.

## 4. Event classes

`event_class` is the task, state or service event: `released`, `start`, `progress`, `heartbeat`, `fail`, `abort`, `complete`, `cancelled`, `threshold`, `transition`, `open`, `update`, `close`, `service`. There is no `not_applicable` event class. Which events are expected for a task is declared in the frozen registry; a missing expected event is a finding.

## 5. Chains, heads, receipts and forks

- `chain_id` format is `<scope>/<asset-or-service-id>/<period>`, scope one of `task`, `safety`, `security`, `access`, `service`, `head`. It is stable and unique per writer.
- `(chain_id, chain_position)` is unique. Two records at the same position are a fork.
- An attempt sub-chain is `<task-chain>/a<n>` and links the prior terminal with `replaces_task_id` and `prior_terminal_hash`.
- Safety and security records stream continuously in their own chains and never wait for a task terminal.
- **Head cadence.** A chain is active in an interval when at least one record was committed since its prior head. An active chain requires a closing head at every task terminal and at every shift and day boundary. A quiet chain still emits an empty head at the shift and day boundary: `interval_record_count` is 0, `head_hash` repeats the prior tip, and a new `head_sequence` plus the new interval identify it, so a repeated tip is not a replay. A head has `head_scope` naming exactly one chain, `prior_head_hash`, `head_hash` (the last committed `record_hash` of the interval), `head_sequence`, and the interval start, end and record count. `head_signature` carries the HSM key ID, key version, algorithm and signature over exactly those fields plus the domain string; the later signed receipt binds `head_hash`. The HSM recomputes the chain from the prior head and rejects a skipped or lower `head_sequence`, or a repeated `head_hash` at the same or lower `head_sequence`, before signing. The HSM is the producer of a `head` record; `head_signature` is its producer signature. The day head over a chain is the last head of the day and is retained with the shift heads.
- **Orphans are defined against completed signed-head intervals.** A head closes the interval from its prior head position plus one to the last committed position. A record not reached by the signed head that closes its interval is an orphan; it is quarantined and reported, never deleted. A record after the last signed head is pending, not yet orphaned.
- A fork keeps both branches and a signed `fork_resolution` record naming `fork_id`, the collision position, `resolution_chain_position`, the surviving branch head, the losing branch head, the resolver, role and disposition. The resolution is the first new record on the surviving branch and sets `previous_hash` to the surviving head. The losing branch stays frozen at the collision position and is retained. `fork_resolution` uses the chain it resolves.
- **Archive receipts are separate signed records written after head signing.** A `receipt` carries `head_hash`, the data class, record and byte counts, the object-lock reference and a required witness acknowledgement. The head never embeds the receipt. A missing receipt raises a per-class alarm and holds eviction.
- Head and receipt verification runs on a scheduled interval (target 15 minutes) and at every day close. A missing head, missing receipt or replication lag above 15 minutes raises an alarm.

## 6. Signatures, producer attestation and witness acknowledgements

Every producer payload is signed as section 1. `producer_signature` carries `signer_role`, `key_id`, `key_version`, `algorithm`, `attestation_identity`, `attestation_nonce`, `canonicalization` and `signature`. The attestation identity binds the signer to the device or service and the nonce prevents replay. A producer key not attested for that asset or service is `bad_signature`.

**`witness_ack`.** A required acknowledgement is a separate signed record. It signs the domain string `ACMS-EV-WITNESS` plus `subject_record_hash` plus `subject_payload_hash` plus the canonical witness fields, with `witness_signature` carrying role, identity, device, key ID, key version, algorithm and signature. It uses a separate device or trust domain, links into the subject chain, and is covered by later records and heads. The subject base record is unchanged. A subject is `pending_witness` until its required acknowledgement is valid and head-covered; missing, same-key, unattested or late acknowledgement leaves it `incomplete`, and neither state counts for a gate or K12.

**SLA and substitution.** `witnessed_utc` must be within **5 minutes** of the subject `event_utc` and before the subject is counted. A late acknowledgement (`witnessed_utc` more than 5 minutes after `event_utc`) or an invalid one is `incomplete` and may be replaced by a later substitute naming `supersedes_witness_ack_hash`; the original stays. Late and substituted acknowledgements are required test cases. Two current acknowledgements for one subject are a finding, as is a substituted acknowledgement without that link.

**Eligibility.** The witness must use a different role and key from the producer, must not be the planner or the signing controller, and must have seen the raw payload or its `payload_hash`. The HSM head signature does not replace an acknowledgement. Eligible roles:

| Subject | Eligible acknowledgement |
|---|---|
| gate-relevant `complete`, `fail` or `abort` terminal | CAX or independent-reviewer; P-1 bench terminal: independent-reviewer |
| `safety_event` | automatic: independent attested machine or service witness outside the producer controller; when human: safety-engineer or competent-person |
| `security_event` | automatic: independent attested machine or service witness outside the producer controller; when human: security-lead or duty-security |
| injury, near miss or containment | human only: safety-engineer, competent-person or security-lead as applicable |
| `calibration` | independent laboratory witness |
| `registry_frozen` | owner or CAX authority and an independent-reviewer |
| `receipt` | security-lead or data-custodian |
| `fork_resolution` | independent-reviewer or security-lead |
| NCR `close` | CAX or independent-reviewer |
| `as_built` | CAX or independent-reviewer |
| package-seal `manifest` | security-lead or data-custodian |
| `runtime_state` resume and `zone_state` release | safety-engineer or competent-person |

An automatic safety or security event may not use the machine option for injury, near miss or containment, and any event a human attended takes a human acknowledgement.

## 7. Validation, validator manifests and K12

**Independence.** The validator is independent of the planner, the controller and the delivery team, and is appointed before the phase with recorded eligibility. The chain auditor is independent on the same terms and may not be the producer, the HSM operator or the validator. Independence, appointment role and eligibility are recorded in the signed manifest.

A validator runs over the **full set**, not a sample, and signs a validation manifest carrying `validator_id`, `validator_version`, `validator_hash`, `schema_floor`, the frozen registry hash, task counts and the full result set. The `schema_floor` lives here and in the gate pack; it is not writer-selected. The human sample of 1 percent or 30 tasks per house and phase, whichever is greater, is drawn independently and estimates validator error; it never substitutes for full-set validation. If sample error exceeds 2 percent, the report is `insufficient data` until the validator is corrected and rerun.

A validator returns one of `valid`, `pending_witness`, `incomplete`, `duplicate`, `out_of_order`, `bad_hash`, `bad_signature`, `stale_calibration`, `time_out_of_bound`, `untrusted_time`, `schema_below_floor`, `release_without_registry_line`, `registry_line_without_release`, `fork`, `orphan` or `insufficient_data`. `pending_witness` means the subject is otherwise valid but its required acknowledgement is not yet head-covered. Only `valid` counts toward K12. Quarantined records stay readable and are never deleted to improve a score.

**K12 report identity.** Every K12 report carries `report_id` in the form `ACMS-K12-<phase>-<nnn>`, `report_version`, `generated_utc` (RFC 3339 UTC), the signing validator or auditor identity, `retention_class` ACMS-RET-LIFE, and `validator_manifest_hash`. It prints the cancellation rate. A report without identity or manifest hash is `insufficient_data`. It is retained with the gate pack.

**Command verification.** A verifier recomputes `command_payload_hash`, the envelope signature, the lease token and the controller verdict against the envelope; a logged `accept` alone is not evidence. A recomputed mismatch is `bad_signature` or `out_of_order` as applicable.

**State completeness.** Safety and security completeness requires a `close` for every opened `safety_event`, `security_event` and `incident`, plus the required witness acknowledgement and 60-second stream for each. Task-terminal wording applies only to `task_lifecycle` records; a state close is never a task terminal.

**Dispositions.** A `release_without_registry_line` stays in the numerator only after the registry is amended and re-frozen; until then the report is `insufficient_data`. A `registry_line_without_release` is a missing released ID and fails coverage. Both are printed side by side in the two-way reconciliation. An `untrusted_time` record does not count for safety or gate evidence.

## 8. Frozen registry and independent reconciliation

**Denominator.** K12 denominator is the independently frozen, versioned task registry for each released graph. It is compiled from room, programme and BOM source documents, not authored solely by the planner, and is signed before execution by the owner or CAX authority and an independent reviewer. The registry declares each task's heartbeat interval, expected event set, expected count and buffer threshold sources; runtime records are compared with those declared values. The signed freeze carries a trusted timestamp, the HSM signature and a WORM receipt. `freeze_hash` is `sha256://` over the canonical registry plus source-document hashes. Every `released` record cites `registry_freeze_receipt`; every release without one is a finding.

**Freeze order.** The P-1 bench registry is distinct from the P0 task registry and is frozen with a signed receipt at P-1 entry before the T1 release; every P-1 amendment freezes before the affected T release. The initial P0 task registry is frozen with a signed receipt at P0-S0 before any release. Each amendment is frozen before an affected release. A release that cites an unfrozen amendment is `release_without_registry_line`.

**100% means every released task has a valid chain under section 3.** A hash count produced by the same planner without an inventory is not K12. The report prints, by task ID:

- missing released IDs with no record and registry lines with no release;
- releases without a registry line;
- duplicate records and duplicate terminals;
- out-of-order records, non-monotonic ingest, forks and orphans;
- chain gaps and records with no signed head;
- records rejected for calibration, time, hash, signature, schema floor or witness;
- tasks with no registry version, no freeze receipt or no matching registry ID;
- `insufficient data` where the registry, freeze receipt or reconciliation is absent.

**Independent reconciliation.** A party that did not run the planner compares the registry line-by-line, in both directions, with signed work orders, NCRs and zone logs. Missing registry, missing freeze receipt, missing reconciliation or an unreconciled count difference is `insufficient data` and holds the gate. The reconciliation artifact is signed and becomes part of the gate pack.

## 9. Raw files, content manifests and package sealing

A raw payload is accepted only with a `sha256://` content URI, media type, exact byte size, `manifest_id`, `manifest_hash`, `manifest_uri` and `manifest_entry`. Acceptance opens the file, recomputes SHA-256 and the content manifest, checks media type and size against the manifest, and verifies `payload_hash` and `record_hash` in the chain. Existence, hash, type or size mismatch is a fail and an NCR. A URI without a resolvable payload is not evidence. A **record content manifest** lists only file identities, byte sizes and content hashes, plus total bytes; it does **not** contain `record_hash`, which is computed after the manifest hash and would otherwise be circular. The manifest is signed with the record.

A **package-sealing manifest** is a later `manifest` record of type `package_seal`. It binds the record content manifests, the `record_hash` values and the signed heads of the package interval, and is signed when the package is sealed. A real-time record therefore never embeds a future package or head hash; it commits only its own content manifest. A seal that omits a record manifest, record hash or head is a finding.

## 10. Trusted time

- `time_source` is `ptp`, `attested_bench`, `authenticated`, `ntp` or `local`. A named **PTP grandmaster role** is the time authority for machines and services. The holder identity is TBD before ACMS-G3; the role, boundary-clock topology and traceability are fixed before then.
- **`attested_bench`** is a named bench time authority that signs a time token with a freshness window and a payload binding. It is admitted only for P-1 and ACMS-G2 and is non-counting from ACMS-G3 onward. P-1 safety evidence may therefore satisfy ACMS-G2 without claiming a P0 grandmaster that does not yet exist.
- The grandmaster signs a nonce plus `event_utc`, or issues a signed time token with a validity window and a binding to the record or payload. Production and ingest validate the signature, freshness, window, nonce and sequence before accepting time. A token reused outside its window or sequence is rejected.
- `time_authority_id` and `time_attestation` accompany PTP records.
- The evidence service measures skew and a **single combined uncertainty** and records `clock_skew_ms` and `skew_uncertainty_ms` in the ingest receipt. The gate boundary is **combined uncertainty at or below 50 ms**; a separate self-reported skew is not the test.
- **PTP with a valid attestation is admissible for safety and gate evidence. Authenticated time is diagnostic and other evidence only.** NTP is flagged and non-safety only. Local time is non-counting for safety or gate evidence.
- A record with missing source, missing attestation, missing uncertainty, unresolved jump or uncertainty above 50 ms is `time_out_of_bound` or `untrusted_time`; neither counts for safety or gate evidence.
- `ingest_sequence` orders records. Wall-clock order is never the sole ordering proof.
- Every clock-source change, step, jump, grandmaster failover or resynchronisation writes a `clock_change` record with before and after values, the step and the authority.

## 11. Hash integrity, signatures and archive

- Records are SHA-256 chained with `previous_hash`, `chain_id` and `chain_position`. Genesis has position 0 and `previous_hash=genesis`.
- Safety and security records are hash-chained and streamed to off-host WORM continuously, with signed frequent digests, not only at shift close. Local buffering is append-only.
- Every archive receipt is per class. No local eviction occurs before the class receipt; a wipe before detection or before receipt is a finding.
- The WORM store is object-locked for the retention class and attests lock state. Every owner and AHJ evidence replica is WORM or object-locked; a non-WORM replica is not the evidence copy. Replication lag above 15 minutes and a missing receipt raise alarms.
- The chain head of each shift and each day, per chain, is signed by an independently held HSM identity that is not the robot controller identity. The HSM ceremony and key custody are ACMS-IF-045; the archive is ACMS-IF-050.
- The phase pack and handover pack carry the head hash and the signed replication receipt.
- Audit recomputes the chain, verifies every producer signature, every witness acknowledgement, the head signature and the WORM receipt. A shorter valid chain, truncation, rollback to an earlier head, fork, orphan or missing day head is a finding.
- Key rotation is 12 months; revocation is by signed, versioned CRL. A signature records key ID and version so a rotated key still verifies. Signing keys and encryption keys have separate custody. Long-lived class-evidence and per-dwelling infrastructure keys are escrowed and survive tenancy shred; only explicitly tenant-personal payloads use destroyable per-tenancy keys, and the pseudonym map has its own key domain. [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) owns rotation, revocation and anti-downgrade tests.

## 12. Gate use

| Class | Minimum chain | Gate use |
|---|---|---|
| Task trace | Valid section 3 lifecycle, producer, and a head-covered witness ack on a gate terminal | K12, gate packs |
| Safety event | Full chain plus 60 s pre/post stream and head-covered witness ack | Incident and G4B/G5A evidence |
| Security event | Full chain plus source, containment and head-covered witness ack | Incident and G4B/G5A evidence |
| Calibration | Instrument, signed certificate hash, laboratory key, traceability, expiry, result, witness ack | Any measured record |
| As-built revision | Revision, pose, deviation, verdict | G4C handover, life of structure |
| NCR | Finding, containment, disposition, closure | K05, G4B/G4C, life of structure |
| Registry freeze | Source documents, signers, HSM/WORM receipt | K12 denominator, every release |
| Receipt | Signed head hash, class, counts, object lock, witness ack | Every eviction and archive transfer |
| Fork resolution | Surviving and losing heads, resolution position, resolver, witness ack | Any fork before a gate |

## 13. Gate binding

- **P-1 entry:** draft schema issued; the distinct P-1 bench registry is frozen and receipted before the T1 release; bench clocks use `attested_bench` and are signed before T4 and T10.
- **ACMS-G2:** draft schema and registry, chain, witness-acknowledgement and freeze rules exercised on P-1; P-1 attested-bench evidence is admissible here.
- **ACMS-G3:** schema frozen; distinct initial P0 task registry frozen with a signed receipt; PTP authority and HSM identity provisioned; producer attestation, signature, witness acknowledgement, head signing, WORM streaming and receipt proven before release-zone entry; `attested_bench` stops counting.
- **ACMS-G4B:** manifests, signatures, chain audit, command-envelope rejection and archive receipts on the build network; signed independent full-set validator manifest with an explicit schema-floor check, repeated at ACMS-G5A.
- **ACMS-G5A:** signed independent evidence-chain audit, signed full-set validator manifest and K12 report with zero unexplained gaps, forks or orphans before occupancy.
- **ACMS-G7:** 12-month chain survives retention, key rotation and restore.

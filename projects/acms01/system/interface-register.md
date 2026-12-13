<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 interface register dictionary

Concept-only, AI-authored, 2026-12-12. This dictionary governs [interface-register.csv](interface-register.csv). The CSV is the row data; this file is the field and vocabulary authority. A row and this dictionary must change together, or the register is invalid.

## Fixed 13-field header

`interface_id,from_actor,to_actor,medium,direction,key_parameter,authority,owner,verification,safety_security,status,verification_gate,evidence_artifact`

| Field | Type and rule |
|---|---|
| `interface_id` | Stable `ACMS-IF-NNN` with optional lowercase split suffix (`a`, `b`). Unique, no spaces, never renumbered after release. |
| `from_actor` | Lowercase actor slug from the actor vocabulary. Provider of the interface, never a role title. |
| `to_actor` | Lowercase actor slug; must differ from `from_actor`. |
| `medium` | Lowercase hyphenated medium from the vocabulary below. |
| `direction` | Exactly `one-way` or `bidirectional`. Export capable rows are `bidirectional`. |
| `key_parameter` | Lowercase hyphenated parameter with embedded SI value where one exists, e.g. `1.35m-pinch-2100mm`, `500kg-carrier-only-di-roc-001`. No spaces. |
| `authority` | Document, standard or source-ID group that governs the row; never a role. `.md` values must exist in `system/`. |
| `owner` | Accountable role from the owner vocabulary; never a document. |
| `verification` | Lowercase hyphenated verification method slug. Must name a check, not a result. |
| `safety_security` | Exactly `none`, `safety`, `security` or `both`. Rows ACMS-IF-036..047 may not be `none`. |
| `status` | `target`, `assumption`, `gate`, or `TBD-YYYY-MM-DD`; every TBD carries an ISO review date. |
| `verification_gate` | Mandatory. An ordered slash-separated list: the first gate is where the artifact is first produced, each later gate is an independent audit in ascending gate order. At least one gate; no other separators. |
| `evidence_artifact` | Lowercase hyphenated record slug naming the artifact that closes the row. It is not the artifact itself. |

## Vocabularies

**Actors** include: `adjacent-occupier`, `ahj`, `batch-plant`, `batcher-pump`, `building`, `bunker-envelope`, `cartridge`, `commissioning-agent`, `ctl-01`, `eor`, `evidence-service`, `fire-authority`, `fleet`, `grid`, `house-service`, `hub`, `hub-silo`, `independent-evidence-auditor`, `independent-validator`, `k12-report`, `machine`, `mine-face`, `module`, `orchestrator`, `outer-gallery`, `owner`, `owner-archive`, `prefab-hall`, `processing-plant`, `rail-siding`, `resident`, `resident-fleet`, `rig`, `site`, `site-authority`, `site-buffer`, `site-build-service`, `site-service`, `spare-parts-supplier`, `staging-yard`, `structure`, `survey-truth`, `time-authority`, `truth-service`, `twin`, `update-server`, `utility`, `vendor`, `water-sewer`, `worker`, `worm-archive`, `zone`.

**Owners** are roles: the 30 owner values in the CSV (`quarry-master` through `independent-evidence-auditor`), plus gate signers where the row is a decision. `EOR` and `AHJ` stay uppercase abbreviations; all other owners are lowercase slugs. Security boundaries (ACMS-IF-016, 038, 044, 047-050, 055-058) belong to `security-lead`; privacy-notice boundaries (ACMS-IF-041, 053, 054) belong to `privacy-lead`; the data custodian may countersign as acceptor. ACMS-IF-016 keeps controls implementation in the key parameter and evidence because the controller recomputes envelope, lease and verdict rather than trusting a logged accept. ACMS-IF-017 and ACMS-IF-052 are audit artifacts of the independent evidence auditor; evidence output leaves the evidence service, not the planner.

**Authorities** are documents, standards or source groups: the 46 values in the CSV (`access-standard` through `zone-procedure`), including the four in-system Markdown authorities, `ctl01-design-inputs` for inherited OCE values and `ctl01-interface-control` for inherited interface-control and test-port IDs.

**Mediums** are the 47 CSV values: `acceptance-record`, `access`, `archive-receipt`, `command-envelope`, `as-built`, `bulk-powder`, `bulk-solids`, `cassette-pod`, `charge-spares`, `container`, `delegated-design`, `electrical`, `energy`, `evidence`, `evidence-worm`, `fire-final`, `firmware`, `fluid-power-data`, `frame-epoch`, `geotechnical`, `grid-transformer`, `hold-down`, `isolation`, `key-material`, `kit`, `mechanical`, `metrology`, `metrology-record`, `network`, `permit-hold`, `potable-sewer`, `presence`, `print-mix`, `privacy-notice`, `records`, `returned-part`, `sealed-waste`, `security-event`, `service-covenant`, `spares`, `stormwater`, `structural-load`, `task-state`, `test`, `time-attestation`, `uplift-water`, `water-air`, `zone-release`.

**Status:** `target` is a desired interface; `assumption` is provisional; `gate` means evidence is a gate artifact; `TBD-YYYY-MM-DD` is unresolved with the review date.

**Verification gates, in programme order:** `ACMS-G0`, `ACMS-G0F`, `ACMS-G1`, `ACMS-G2`, `ACMS-G3`, `ACMS-G4A`, `ACMS-G4B`, `ACMS-G4C`, `ACMS-G5A`, `ACMS-G5`, `ACMS-G6`, `ACMS-G7`. A slash list is ordered first-evidence then independent audits (`ACMS-G3/ACMS-G4B/ACMS-G5A`). Every row needs a gate; no ungated TBD exists.

## `verification_gate` semantics

The gate is where the `evidence_artifact` is first produced, or where a later independent audit rechecks it. It does not mean the gate is passed. A gate may carry several rows; a row may not carry an irrelevant gate. Changing a row's gate requires the owner of the affected gate to agree in the disposition record.

## `evidence_artifact` requirement

Every row names the record that would close it. The name is stable, hyphenated and matched by the verification method. `ACMS-IF-030` for the OCE-CTL-01 carrier cites `payload-check-record-di-mass-001-di-roc-001-if-mec-003-if-mec-004-if-srv-001`, honouring the canonical `hardware/ctl01/design-inputs.json` and `hardware/ctl01/interface-control.md` IDs rather than inventing a new value.

## `key_parameter` units and syntax

Use SI symbols and lowercase compact forms: `m`, `mm`, `kg`, `t`, `kWh`, `kVA`, `A`, `V`, `MPa`, `m/s`, `m2`, `L`, `min`, `s`, `percent`. Embed a value only where the interface itself fixes it; otherwise name the parameter and leave the value to the design. A superseded value is replaced, not kept in the same cell.

## Change rules

1. Add a row only with a unique ID, all 13 fields, a valid gate and an evidence artifact.
2. Split a row with `a`/`b` only for genuinely different provider-consumer pairs; never reuse a base ID for a different meaning.
3. Changing `from_actor`, `to_actor`, `authority`, `owner`, `direction`, `safety_security` or `verification_gate` requires a resolution disposition.
4. `safety` or `security` rows require a safety engineer, security lead or named gate signer in the owner column and a safety-case or cyber-matrix reference where applicable.
5. Do not add a `TBD` status without a date; do not leave a gate blank; do not use a role as authority or a document as owner.
6. ACMS-IF-048..058 are the time-authority, evidence-service, WORM, producer-ingest, validator, worker/adjacent-occupier privacy and vendor fleet/update-server boundaries. They are security rows and carry first evidence plus later audits; they may not be re-owned by the planner. ACMS-IF-051 and ACMS-IF-058 are the machine and orchestrator attested ingest; ACMS-IF-052 is the independent validator manifest; ACMS-IF-057 is the machine attested-time path.
7. Update the count in [README.md](README.md), v1 section 15, the project README and the tests with any row-count change. The current count is 61.

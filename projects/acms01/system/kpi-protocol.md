<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 KPI measurement protocol

**Status:** AI-authored, concept-only, 2026-12-11. No KPI has been measured. Every number below is a `target`, an `assumption`, or an arithmetic pin, never `measured`. [architecture-v1.md](architecture-v1.md) section 12 owns the cost definitions; [cost-ledger-inputs.csv](cost-ledger-inputs.csv) owns the recomputable inputs; [cost-baseline-register.csv](cost-baseline-register.csv) owns the accepted baseline versions below. This file owns how K01-K13 are measured, checked and sampled. Nothing here is a certification or a released method. [evidence-schema.md](evidence-schema.md) owns the record and K12 chain; [data-policy.md](data-policy.md) owns retention, buffer and export; [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) owns the evidence-chain audit.

## 1. Rule

Construction and whole-life are reported together. A construction multiple without its whole-life pair is not a report. The floor is pinned at USD 59,905 (2026 USD; baseline BL-017) and moves only by an owner decision recorded in the baseline register. No column mixes owner finance with utility finance and property tax. Every derived percentage or multiple names its numerator, denominator and baseline version.

## 2. K01 Construction multiple over floor

**Formula:** K01 = construction phase numerator / USD 59,905.

**Scope:** one house, one phase, P0-P4. The phase numerator and hard definition are fixed in architecture v1 section 12; hard is USD 189,557 at 132 m2 net (baseline BL-016). The phase is USD 240,783 (baseline BL-001).

**Data sources:** audited BOM and invoices mapped to [cost-ledger-inputs.csv](cost-ledger-inputs.csv) rows `shared/hard.*`, `shared/overhead.*`, `shared/permits` and `shared/land`; machine and factory capital service from the same file. No estimate is accepted where an invoice exists.

**Measurement point:** phase handover, before occupancy, with the as-built quantity record.

**Independent auditor:** a cost auditor who did not build the phase and is named in the report. The CAX may witness but does not certify its own scope. No auditor identity is asserted here until appointment.

**Report and retention:** numerator, floor, multiple, and the hard memo (USD 189,557; 70.2% of conventional hard). Both finance columns are printed where both are run. Retention class ACMS-RET-60 (inventory in [data-policy.md](data-policy.md)): report, ledger snapshot and invoice index are retained 60 years or the life of the structure, whichever is longer. Raw invoices may use class ACMS-RET-INV (10 years), but each invoice is scanned, SHA-256 hashed and indexed before disposal; disposal cannot make the 60-year audit impossible.

## 3. K02 Whole-life multiple over floor

**Formula:** K02 = all-in whole-life ledger / USD 59,905, at 30 years and at 60 years.

**Scope:** P1-P4, one house class, owner and utility paths separately. The 60-year case is reported with the 30-year case, never alone. Owner and utility operating components are the `operating.*` rows in [cost-ledger-inputs.csv](cost-ledger-inputs.csv); the utility column excludes property tax.

**Data sources:** the whole-life ledger: phase, interest, operating base, refits, fleet capital service and major repairs. The finance rows are `finance.*` and the conventional rows are `conventional.*` in the same file. Architecture v1 section 12 carries the printed owner and utility ledgers; [cost-ledger.csv](cost-ledger.csv) is the machine-readable copy. A ledger row without a source document, invoice or input row is insufficient data.

**Measurement point:** annual review graph and every gate from ACMS-G3.

**Independent auditor:** the K01 rule, plus the insurer for the repair and fleet lines. No identity is asserted until appointment.

**Report and retention:** both horizons, percent of conventional, gap to floor, and per net m2. Retention is ACMS-RET-60 for the report, the annual review graph, the ledger snapshot and the invoice index; raw invoices are ACMS-RET-INV with a hash and index entry retained for the full 60 years. Both classes are mapped in [data-policy.md](data-policy.md). A 10-year raw-invoice class alone cannot satisfy the 60-year measure.

## 4. Report identity and audit trail

Every K01/K02 report carries:

- `report_id` in the form `ACMS-K01-<phase>-<nnn>` or `ACMS-K02-<phase>-<nnn>`, plus `report_version`;
- `report_date` in ISO 8601;
- `baseline_version` from the baseline register (for example `acms-cost-v1.1`), and the baseline IDs read;
- `source_ref` for each row: the input-row coordinate plus the source document path and SHA-256 hash, or the invoice ID and its archived hash;
- `auditor_id`: the appointed auditor's identifier or name, left pending until appointment;
- `disposition`: `pass`, `miss`, `insufficient data`, or `hold`;
- `retention_class`: ACMS-RET-60 for the report and ACMS-RET-INV for raw invoices.

**Restatement and errata rule.** A changed input creates a new report version; the prior version is kept, never overwritten. The report names the restated row, the reason, the effective date and the baseline-register restatement row. An arithmetic errata follows the same rule. A baseline change without an owner decision ID and independent cost-auditor sign-off is provisional and labelled so.

## 5. Baselines and pins

All values are baseline rows in [cost-baseline-register.csv](cost-baseline-register.csv), currently `synthetic-unaudited`, not owner-approved. Floor BL-017 59,905. Premium floor BL-018 66,349. Fuller floor BL-019 94,254. Conventional 30-year BL-014 1,307,707 and 60-year BL-015 1,764,847. Conventional hard 270,000. Hard BL-016 189,557. Phase BL-001 240,783. The household class is 132 m2 net. Prior values are retained as `restated` rows with a reason, not silently replaced. K08 BL-020 and K09 BL-021 carry the energy and carbon intensities.

## 6. Disposition

A miss up to and including 10% is corrective: written cause and a dated action. A miss greater than 10% holds the phase. A rise from the prior phase holds even inside 10%. Two consecutive misses at the same KPI stop the programme until the owner re-baselines. The stop is reported with the ledger, not with prose.

`insufficient data` is a hold, not a pass. If telemetry, ledger coverage, invoice coverage or the baseline version is missing, the disposition is `insufficient data`; the prior miss or pass stands until a complete report supersedes it. A miss never becomes a pass because telemetry is missing.

## 7. Completeness and data quality

Every KPI report carries a completeness table. A class below its threshold is `insufficient data`; the KPI holds even where the point value looks acceptable.

| Data class | Threshold | Check |
|---|---:|---|
| Safety, security and incident records | 100% | Every opened safety or security record has its `close`, a head-covered witness acknowledgement and its pre/post stream; every incident has `close_verification`, `closed_utc`, `custody_ref` and `notification_state`; a task terminal is required only on `task_lifecycle`; hash, signature and legal-hold flag where applicable |
| Released task chains (K12) | 100% of the frozen registry | Section 8; any missing released ID is a finding |
| As-built revisions and NCRs | 100% | Revision or NCR count against the work-order log |
| Machine-health | 98% of expected heartbeats per shift | Heartbeat interval and asset state |
| Energy and build meter intervals | 95% of scheduled intervals | Meter clock and gap list |
| Access | 95% of expected events | Door and dock log against work orders |
| Presence rollups | 90% after raw purge | Rollup coverage and bucket count |
| Build imaging | 90% of imaged tasks | Manifest count against task list |
| Cost and KPI ledger | 100% of invoices and input rows | Invoice index and baseline version |
| Buffer telemetry (K13) | 95% of scheduled samples | Buffer controller clock and state log |

Five checks apply to every measured class:

1. **Calibration:** the instrument record exists, is in date at event time, and names the standard. Expired or missing is `insufficient data`.
2. **Trusted time and Time skew:** from P0 and ACMS-G3 onward, safety and gate evidence requires PTP with a valid grandmaster attestation. `attested_bench`, signed before T4/T10, is admitted only for P-1 and ACMS-G2 and stops counting at ACMS-G3. Authenticated time is diagnostic and other evidence only. The single combined `skew_uncertainty_ms` is at or below 50 ms and no unresolved clock jump covers the window. Out-of-bound or untrusted-time records are flagged and excluded.
3. **Gap:** every missing interval has an explicit gap or drop record with count and time range. An undeclared gap fails the class.
4. **Duplicate:** duplicate record ID or duplicate terminal is counted and removed from the numerator; duplicates are reported, not hidden.
5. **Outlier:** a value outside the physical range or beyond three robust standard deviations is quarantined, then accepted or rejected with a written reason. A rejected outlier stays in the record set.

An independent data auditor who did not run the phase checks all five on a sample and signs the completeness table. A missing check is `insufficient data`. Every K07-K13 report names an independent auditor appointed before the phase and separate from the delivery team; no identity is asserted until appointment. The independent validator and chain auditor are appointed before the phase, are independent of the planner, controller and delivery team, and sign full-set manifests; eligibility and appointment role are recorded.

## 8. K12 frozen registry

K12 denominator is the independently frozen, versioned task registry for each released graph. It is compiled from room, programme and BOM source documents, not authored solely by the planner, and is signed before execution by the owner or CAX authority and an independent reviewer with a trusted timestamp, HSM signature and WORM receipt. `freeze_hash` is `sha256://` over the canonical registry and source hashes; every release cites the freeze receipt. The registry declares each task's heartbeat interval, expected event set and expected count, and the report checks them against runtime heartbeats. The numerator is released task IDs with a complete required chain under [evidence-schema.md](evidence-schema.md) section 3. The report names every missing released ID, duplicate, out-of-order record, chain gap, fork, orphan and rejected record. **100% means every released task has a valid chain.**

An independent validator runs the **full set** and records its identity, version, hash and `schema_floor`; the K12 report carries `report_id` (`ACMS-K12-<phase>-<nnn>`), `report_version`, `generated_utc`, signer, ACMS-RET-LIFE and `validator_manifest_hash`. The 1 percent or 30-task human sample is a validator-error estimate, not the coverage claim. A release without a registry line and a registry line without a release are both printed and reconciled in two directions. The cancellation rate (cancelled / released per phase) and its reasons are printed; above 10 percent triggers a written release-quality review. A hash count without an inventory is not K12. Missing registry, freeze receipt or independent reconciliation against signed work orders, NCRs and zone logs is `insufficient data` and holds the gate.

## 9. K07, K10 and K11 definitions

- **K07 utilization:** numerator is productive machine time on a released task with a valid chain, including the active tool cycle only; denominator is available scheduled machine time after planned maintenance, charging and declared breaks. Wait, repair, idle and repositioning are excluded from the numerator and stay in the denominator. Reported per asset and phase on the orchestrator log.
- **K10 unplanned downtime:** hours per asset-year where the asset is unavailable outside schedule. Exclusions: scheduled maintenance, planned swap, weather inside the ODD, owner-caused outage, commissioning and planned update. Inclusions: unplanned repair, failed update, security containment and sensor-blinding downtime. The exclusion list is printed with every result.
- **K11 swap p95:** start is the swap task `start` event and end is its terminal event. Report nearest-rank p95 per house and phase, plus the count of cancelled swaps excluded and reported. No interpolation and no mean-only result.

## 10. K08 build boundary

K08 uses a meter at the build boundary, separate from the house service meter. It includes print, batch, crane, drying, charging and site offices; it excludes house service and export. A shared meter makes K08 `insufficient data`. The meter identity, calibration and boundary diagram are in the report.

## 11. Sampling

- Task evidence: **1 percent or 30 tasks per house and phase, whichever is greater**; this estimates validator error and never replaces the full-set K12 machine validation.
- Safety, security and incident records: **100 percent**, never sampled.
- K12 registry: 100 percent full-set validation plus 100 percent two-way reconciliation, not a sample.
- Other classes: risk-stratified sample across asset class, shift, phase and NCR status. The deterministic seed and the strata weights are published before the draw and reused by the independent auditor.
- Raw 1 Hz presence is **not** sampled at 1 percent indiscriminately; the sample is drawn from 15-minute rollups and only drills into raw for flagged buckets.
- The auditor draws and holds the sample key until the report is signed.

## 12. K13 and stop instruments

K13 remains line-side task wait machine-minutes caused by an empty material or energy buffer divided by scheduled machine-minutes per shift. It reads the **material and energy buffer controllers**, not the 45-day data-storage ring: `task_id`, `buffer_class` (`material` or `energy`), `buffer_unit`, `buffer_level` or `energy_soc_percent`, `buffer_state` against low, reserve and empty thresholds, and `task_wait_start_utc` / `task_wait_end_utc`. Thresholds and the sample interval come from the frozen registry or a hashed configuration named by `buffer_config_hash`, never from a writer-chosen value. Each wait is attributed to the buffer class that starved it and names its unit and task; an unattributed wait is `insufficient_data`. The P2 stop at 5 percent, the buffer threshold alarms and the residual-stop instruments are printed in the report. Insufficient buffer or wait data is a hold.

## 13. Current state

No measurement exists. The only figures are the v1 section 12 arithmetic: K01 4.02 against target 4.0, and K02 19.21 over 30 years, falling. Both are arithmetic values, not measurements.

<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Human independent review template (pre-P-1)

Unsigned template. A completed copy is required before P-1 spend; an AI review does not satisfy it.

## Reviewer eligibility

- A named human who did not author architecture v1, the cost model, the P-1 plan, or any R1-R5 disposition.
- Competent in at least two of: construction automation, machine safety, cost estimating, commissioning, regulatory evidence.
- No delivery, ownership or financial interest in the P-1 suppliers; no current employer relationship with the authoring agents' operator.
- One reviewer is enough for the v1 review; specialist sub-reviews may be added but do not dilute the signer.

## Independence and conflicts

Record employer, role, prior involvement, any paid relationship and any conflicting project. Declare the review fee or state unpaid. A conflict does not disqualify but must be written and accepted by the owner before reading.

## Required inputs (current versions)

| Input | Revision / SHA-256 | Read? |
|---|---|---|
| Architecture v1 | current file hash | |
| Cost-ledger-inputs.csv and cost-ledger.csv | current file hashes | |
| Safety case v0 | current file hash | |
| Gate decision register | current file hash | |
| P-1/P0 plan and budget | current file hashes | |
| BRIEF.md and BRIEF.sha256 | pinned digest verified | |

## Findings

Use one row per finding. Severity is `critical`, `high`, `medium` or `low`. Every finding names a concrete file/line, a failure mode and its effect. A clean area says so.

| ID | Severity | Location | Finding and failure mode | Effect |
|---|---|---|---|---|

## Disposition

For each finding: `FIX`, `ACCEPT WITH GATE` (name signer, gate, missing evidence), or `ACCEPT TRADEOFF` (name the tradeoff). No finding may be dropped without a disposition.

| ID | Disposition | Rationale | Owner / gate / evidence |
|---|---|---|---|

## Signed sign-off

| Field | Entry |
|---|---|
| Reviewer name | |
| Role and competence | |
| Independence statement | |
| Inputs hashed and read | |
| Open findings remaining | |
| Recommendation | `proceed to P-1` / `proceed with gates` / `hold` |
| Signature | |
| Date (UTC) | |

## Storage

Store the signed copy under `projects/acms01/reviews/` with a stable name `HR-<YYYY-MM-DD>-<initials>.md`, keep the signed PDF or scan alongside if one exists, and pin its SHA-256 in the gate acceptance for ACMS-G0/ACMS-G2. The review is a pre-P-1 milestone, not owner gate acceptance and not evidence of a passed test.

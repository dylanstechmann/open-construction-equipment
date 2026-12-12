<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Gate acceptance template

**Status:** unsigned template. A gate is not passed until a named human signs this sheet for a named revision and gate. AI text is not a signature. The [gate decision register](../system/gate-decision-register.csv) status vocabulary is `unsigned`, `signed`, `superseded` or `withdrawn`; a signed row needs every required signer, an ISO date, a stored acceptance path and a 64-hex SHA-256. `superseded` and `withdrawn` are not current passes; a superseded gate needs a fresh signed reacceptance before it can be current again.

**Storage path (one canonical form):** a completed sheet is stored at repository-relative `projects/acms01/system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md`, where `<gate>` is the lowercase gate without the `ACMS-` prefix and slashes replaced by hyphens (for example `g3-2027-01-15-js.md`), `<YYYY-MM-DD>` is the signing date, and `<initials>` are the programme-lead initials. The register `evidence` cell carries that path token and the sheet's separate 64-hex SHA-256; no other path form is accepted. A sheet without both is not a signed record.

## Gate and revision

| Field | Value |
|---|---|
| ACMS gate | ACMS-G0 / ACMS-G0F / ACMS-G1 / ACMS-G2 / ACMS-G3 / ACMS-G4A / ACMS-G4B / ACMS-G4C / ACMS-G5A / ACMS-G5 / ACMS-G6 / ACMS-G7 |
| Acceptance path | `projects/acms01/system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md` |
| Acceptance SHA-256 | 64 lowercase hex, computed after all signatures |
| Configuration and document revisions | TBD |
| Decision | Pass / pass with exceptions / waiver / hold (TBD) |

## Evidence links

| Evidence | Location or artifact | Revision or hash | Status |
|---|---|---|---|
| Required exit evidence for this gate | link to artifact | TBD | TBD |
| Test or inspection record | link to raw record | TBD | TBD |
| Open NCR or deviation | link | TBD | TBD |
| Safety-case revision | link | TBD | TBD |
| Signed ODD where the gate requires it | link | TBD | TBD |
| Frozen registry and validator record where the gate requires it | link | TBD | TBD |

## Decision

State plainly whether the gate closes, closes with named exceptions, or holds. A pass closes only the named gate and only the named revision.

## Exceptions and waivers

| ID | Exception or waiver | Residual risk | Compensating measure | Expiry |
|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD |

## Signer and date

One row per required signer from the gate register. All must sign and date.

| Role | Name | Signature | Date |
|---|---|---|---|
| Required signer per gate register | TBD | TBD | TBD |

## Register update procedure

1. The evidence owner compiles the pack and fills this sheet with the gate, the revision and every evidence hash.
2. Every required signer signs and dates; a missing signer leaves the gate unsigned.
3. The programme lead stores the completed sheet at the storage path above, computes `sha256sum` over it, and updates the register row to `signed`, filling `signed_by`, `signed_date`, the canonical path token and the separate 64-hex SHA-256 in `evidence`. The verifier parses the `.md` token separately from the digest, resolves it under the repository root and re-hashes the bytes. No signer edits the register alone.
4. Run `python3 -m unittest tests.test_acms_documents -v`; then, because the explorer bundle carries register counts, regenerate with `PYTHONPATH=src python3 -B -m open_construction_equipment build-explorer` and `PYTHONPATH=src python3 -B -m open_construction_equipment portfolio-summary`, rerun both `--check` commands, and confirm byte-identical output. Run `python3 tools/check_all.py` before handoff.
5. `superseded` is used only after a replacement acceptance is signed. `withdrawn` keeps the evidence and names the reason. Both leave the gate non-current until a fresh acceptance is signed.
6. A later configuration change reopens the gate as `unsigned` with a note; the old acceptance is retained, never deleted.

## Conditions after signing

- Evidence is retained with the revision it covers.
- A later configuration change reopens the gate unless a named reviewer dispositions it.
- An expiry passes without renewal, and the gate returns to unsigned.

<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Gate acceptance store

Completed [gate acceptance sheets](../../templates/gate-acceptance.md) live here. No sheet exists yet; every gate stays `unsigned` in [gate-decision-register.csv](../gate-decision-register.csv).

**Name:** `<gate>-<YYYY-MM-DD>-<initials>.md`, lowercase gate without the `ACMS-` prefix, ISO signing date, programme-lead initials. Example: `g3-2027-01-15-js.md`.

**Register evidence:** the signed register row carries the canonical repository-relative path token `projects/acms01/system/gate-acceptances/<name>` and the sheet's separate 64-hex SHA-256. A missing signer, date, path or hash leaves the gate unsigned. `superseded` and `withdrawn` are not current passes; a superseded gate needs a fresh signed acceptance before it becomes current again.

**Workflow:** complete the sheet, collect every required signature and ISO date, store it here, hash it, update the register, run the focused tests, regenerate the explorer bundle and receipt, rerun both `--check` commands, then run `python3 tools/check_all.py`.

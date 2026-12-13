<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 goal checks

Historical originals. Purpose: each deep dive was tested against the five intent questions in the [fixed brief](../BRIEF.md) before integration. The check catches technically impressive work that no longer serves autonomous construction and maintenance of complete, cheap, high-quality buildings.

Read the [project reading order](../README.md#reading-order) first. Each file here is the single full five-question record for its dive; the dive's section 9 is only a link.

| Check | Paired deep dive | Verdict |
|---|---|---|
| [DD01](DD01.md) | [01 state of the art](../deep-dives/01-state-of-the-art-and-precedent.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD02](DD02.md) | [02 product architecture](../deep-dives/02-building-product-architecture.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD03](DD03.md) | [03 materials and logistics](../deep-dives/03-materials-processing-and-logistics.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD04](DD04.md) | [04 machine suite](../deep-dives/04-construction-machine-suite-and-site-process.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD05](DD05.md) | [05 systems integration](../deep-dives/05-systems-integration-and-commissioning.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD06](DD06.md) | [06 maintenance](../deep-dives/06-autonomous-maintenance-and-repair.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD07](DD07.md) | [07 regulation](../deep-dives/07-regulation-inspection-and-liability.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD08](DD08.md) | [08 economics](../deep-dives/08-economics-and-the-cost-floor.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD09](DD09.md) | [09 fleet autonomy](../deep-dives/09-fleet-autonomy-digital-twin-and-coordination.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [FINAL](FINAL.md) | whole corpus | `DOES NOT SERVE` |

## Rules

- One completed check per deep dive, using [templates/goal-check.md](../templates/goal-check.md).
- The check is completed after the dive draft and before integration.
- Any `Not met` or `Not met here` row is registered in [drift-register.csv](drift-register.csv) with a stable drift ID before integration.
- Integration is allowed only when every `Not met` row is registered. Registration does not promote evidence or status: a row stays unresolved until new provenance and a signed gate disposition exist.
- Evidence cells cite technical dive sections, never the removed dive section 9 table. The current dive section 9 points back here.
- A goal check is not a technical review; the [review rules](../reviews/README.md) apply separately.

## Verdict

The only integration verdict is `INTEGRATED WITH UNRESOLVED DRIFT`. Earlier `PASS WITH DRIFT` verdicts were replaced on 2026-12-11 and keep their original findings. The verdict is not owner acceptance and not evidence of a met requirement.

The open-unaccepted rows are [drift-register.csv](drift-register.csv). They stay `open-unaccepted` until the owner or a named gate signer accepts or closes each one. The final return-to-goal test is [FINAL.md](FINAL.md).

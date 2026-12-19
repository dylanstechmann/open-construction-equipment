<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# From excavated stockpile to compacted fill

[Open the offline backfill replay](build-plan.html#backfill) · [Staged excavation](temporary-works.md) · [Concrete flow](concrete-flow.md)

**AI-assisted hobby study. Owner review pending.** This fixture links the non-habitable utility enclosure's confirmed spoil stockpile to screening, supplemental fill, placement, compactor coverage and independent lift tests. Soil, machinery and inspection inputs are synthetic. Ground suitability, membrane protection, permissible surcharge and vibration, placement sequence and actual compaction requirements need qualified design and site acceptance.

## Example result

| Account | Quantity in matched replay |
|---|---:|
| Loose stockpile confirmed by destination | 79.21875 m³ |
| Source dry-solids estimate | 102,690.972 kg |
| Screen rejects | 10,269.098 kg |
| Usable reclaimed soil reviewed in fill | 92,421.874 kg |
| Supplemental dry fill reviewed | 9,104.876 kg |
| Compacted volume reviewed | 57.0375 m³ |

The 57.65625 m³ hauled to the excess destination remains separate. The narrow compactor fits the modeled 750 mm side strips. A wider compactor fits the cover only and reduces predicted coverage time for both cover lifts from 2,168 s to 778 s. The time comparison covers straight traverses and a reset allowance. It gives no site access or equipment rating.

The third-lift low-density example preserves 7.125 m³ reviewed from the first two lifts. It leaves the third lift placed and awaiting review. The missing supplemental lot holds the last lift before dispatch and preserves 49.5375 m³ previously reviewed. A missing or rejected drain or protection record keeps placement held even while the screened stock is available.

## Sourcing and equipment

| Work | Equipment and inputs | Evidence needed |
|---|---|---|
| Segregate and characterize | Stockpile bins, loader, sampled stockpile source and possible supplemental fill | Confirmed candidate stockpile tickets, screened dry mass basis, contamination disposition, suitability for intended use and matched supplemental lot |
| Process and transport | Screening and conditioning plant, segregated haul, spreader and grade control | Retained and rejected solids, released moisture range, conditioned delivery, lift and material identity, volume and wet payload limits |
| Protect the enclosure | Membrane and protection tools, drainage installation and verification | Concrete load/revision record, separate synthetic cure check, checked area, drainage and protection evidence |
| Compact each lift | Narrow plate or roller concept for side strips, wider compactor comparison for cover, independent travel and position records | Machine envelope, lift thickness input, planned traverses, clearance and vibration checks under an approved site design |
| Accept the lift | Survey equipment and qualified geotechnical field and laboratory testing | Matched lift and strip, calibration, field moisture and wet density, material-specific laboratory reference and separate qualified review |

The machine interface prepares simulated transfers and records traverses. Independent evidence governs suitability, cure, waterproofing, density and release. Qualified people retain these decisions and restart authority. [BUNKER-01 safety case](../projects/bunker01/safety.md) · [Independent protection decision](decisions/ADR-0002-independent-safety-and-simulation.md)

FHWA's federal lands specifications distinguish retained suitable excavation material from disposal or other approved uses. Its geotechnical manual describes field dry density and relative compaction with respect to a material-specific reference test. Its intelligent compaction review distinguishes coverage records from other acceptance measures. The fixture uses its own fictional limits and carries no highway acceptance criteria into the enclosure. References consulted 2026-12-19. [FHWA FP-24 §208.03](https://highways.fhwa.dot.gov/sites/fhwa.dot.gov/files/docs/federal-lands/specs/archives/37486/fp-24.pdf#page=145) · [FHWA geotechnical methods](https://www.fhwa.dot.gov/engineering/geotech/pubs/05037/05a.cfm) · [FHWA intelligent compaction review](https://rosap.ntl.bts.gov/view/dot/38339/dot_38339_DS1.pdf#page=3)

## Reproduce

```sh
oce build-plan --earthworks levelled --haulers 3 \
  --mission-case examples/earthworks/synthetic-native-mission.json \
  --temporary-works examples/earthworks/synthetic-temporary-works.json \
  --concrete-flow examples/concrete/synthetic-bunker.json \
  --backfill-case examples/earthworks/synthetic-backfill.json \
  --output-dir builds/backfill --json
```

Use `PYTHONPATH=src python3 -m open_construction_equipment` for a source checkout. The result is under `details.backfill`. The offline replay includes low field density, unconfirmed drainage, a wider machine assigned to the side strips, and missing supplemental supply. Changing the staged mission or concrete outcome also affects readiness. The fitted coverage and stock policies are scenario comparisons.

## Accounting and hold order

The source balance counts unique confirmed deposits at the candidate stockpile. It preserves delivered material when a later empty return fails and prevents processing or withdrawal while the staged mission remains unresolved. The source receipt binds the case revision, mission revision, confirmed loose volume and the selected wet density basis. An assessed moisture ratio converts wet mass into dry solids before applying the screen yield. Bookkeeping rounds the received dry mass down once to whole grams. Each lift's planned dry mass rounds up to whole grams.

The original excavation and enclosure footprints give four side strips and one cover area. The lift schedule accounts for the nominal side height and cover thickness independently. Reclaimed stock is allocated first and the approved synthetic supplemental supply fills any remaining requirement. The model derives dry payload from conditioned loose density, wet mass limit and declared moisture. It counts separate trips for reclaimed and supplemental material. A delivery mismatch leaves material in doubt, with no return to unused inventory and no placement credit.

The replay checks the concrete reviews and a separate cure record before it reaches waterproofing, drainage and protective-course evidence. The cure and barrier records cite the concrete load IDs and revisions. The declared wait time and membrane work duration are fictional schedule inputs. They leave actual strength and integrity unresolved. Material screening can finish while these checks are held.

Coverage uses the assigned machine footprint, lift thickness input, drum width and overlap to estimate lane traverses. A coverage record must match the lift, case, machine and traverse count. Each strip then needs its own field evidence. The replay derives dry density from field wet density divided by one plus the moisture mass fraction. It compares that result with the supplied laboratory maximum and checks the sampled moisture band. The next lift waits for acceptance. A held inspection leaves previously placed dry solids accounted for and gives that lift no reviewed-volume credit.

The study uses nominal geometry and single-stage operations for loading, hauling, spreading, compaction and tests. It leaves moisture-conditioning water demand, graded stockpile recovery, actual routes, turns, slopes, erosion, earth pressure, structure response, plant energy and field compaction design unresolved.

[Backfill model](../src/open_construction_equipment/backfill.py) · [Regression tests](../tests/test_backfill.py)

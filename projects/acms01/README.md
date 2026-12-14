<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 Concept Corpus (`projects/acms01/`)

This personal hobby and learning project explores how machines could build and maintain complete, high-quality buildings. ACMS-01 follows the system from raw materials, bulk storage, and transport through structural fabrication, integrated electrical, plumbing, and HVAC installation, and autonomous inspection, upkeep, and repair. The building has to give maintenance machines a way to reach and replace systems without opening walls.

**[Explore the room assembly replay](../../docs/acms-workcell.html#room-assembly)** · [Room engineering and CAD exports](../../docs/acms-room-assembly.md) · [Service-bay replay](../../docs/acms-workcell.html#workcell) · [OCE engineering simulation](../../docs/acms-engineering.html) · [Supply &amp; equipment studio](../../docs/acms-supply-equipment.html) · [Fixed brief](BRIEF.md)

[![Blender cutaway of a finished utility room beside a crawler carrying a withdrawn cartridge](../../docs/room-assembly-preview.jpg)](../../docs/acms-workcell.html#room-assembly)

## Start with the equipment and the building

The room replay follows staged kits through shell assembly, separate electrical, water, drain, and ventilation installation, inspections, and finish closure. It then replaces a water cartridge from a permanent service gallery while the finished room and the other branches stay in service. A misplaced cover flange shows how a finish that fits during construction can still block the loaded maintenance crawler.

The [service-bay study](../../docs/acms-service-bay.md) traces an HVAC cartridge from a carrier to an installer and through commissioning, fault isolation, removal, and replacement. Switch between the cutaway, plan, and bay detail. The model checks swept clearance, docking alignment, and verification before restoring service. A blocked turn, misaligned docking pose, or failed verification shows which check held the crawler.

The fleet replay also tests who can enter the shared zone and who has custody of each cartridge. Choose **Delayed handoff receipt** to step through an installer waiting for the carrier and a late receipt being rejected. In **Lease loss and recovery**, the crawler holds a withdrawn cartridge while the coordinator checks its pose and custody before rearming. **Lease loss with conflicting observation** keeps the zone quarantined.

**Open Construction Equipment is the machinery design source.** The workcell uses the live OCE-CTL-01 references for the candidate carrier role. It shows what happens at the boundary between the carrier, a separate installer, and a resident maintenance crawler. Future work can test additional equipment and tools against the same building interfaces. The replay is local and uses synthetic geometry. [OCE-CTL-01 engineering alignment](../../docs/acms-oce-engineering.md) · [Equipment interfaces and next studies](../../docs/acms-service-bay.md#equipment-interfaces)

Start with a deterministic simulation, replay it in the browser or Godot, and inspect the same geometry in Blender or OpenSCAD. Define each machine handoff, record how it can fail, and trace the model back to the fixed brief. The render-independent simulation approach is inspired by living-settlement-sim. ACMS-01 has its own model and scope.

Low whole-life cost remains a success metric for mansion-like space, durability, and service quality. The engineering work traces what machines must do and what resources or interventions they need before treating cost as an outcome.

## Research baseline and evidence

The fixed brief in BRIEF.md is transcribed verbatim; agents drafted the corpus, research reviews, and both simulations. The replay evaluates the specified sequence using synthetic geometry and conservative clearance bounds. Physical evidence and independent human engineering review are still pending.

**Consolidation:** this corpus lives at `projects/acms01/` inside the Open Construction Equipment (`open-construction-equipment`) repository, directly alongside `hardware/ctl01/`, `hardware/mpg01/`, `hardware/catalog/`, and `projects/bunker01/`. Live OCE targets are referenced directly without any vendored snapshot copy.

**Status:** AI-authored concept corpus; unreleased; see Git history for exact commit; no physical build/test or gate passed; publication does not authorize construction, sign gates, or update the default branch. The R5 documentation follow-up is AI self-assessed. No human has reviewed current architecture v1. BUNKER-01 stays non-habitable.

<details>
<summary>Economics assumptions and corpus metrics</summary>

Milestone **M1** models 50 percent of conventional cost. The construction KPI **K01** targets 4.0x the materials-plus-energy floor and falling each phase. The 60-year all-in is 101.88% on the owner path and 90.89% on the utility path. The M1 miss is 51.88 points at 60 years, 40.89 on utility at 60 and 27.26 on utility at 30. Utility finance is 77.26% at 30 years and 90.89% at 60.

| Current metric | Target or comparison | Current result | State |
|---|---:|---:|---|
| Owner 30-year all-in | M1 50% of conventional | 88.01% | Missed by 38.01 points |
| Whole-life multiple over floor | Falling | 19.21x | Unmeasured |
| Construction multiple, K01 | 4.0x and falling | 4.02x | Missed, unmeasured |
| Hard multiple over floor | Below K01 | 3.16x | Unmeasured |
| Compliance matrix | Serve the brief | 2 MET / 18 PARTLY / 8 NOT MET | **DOES NOT SERVE** |

</details>

The [fixed-brief compliance verdict](goal-checks/FINAL.md) is **DOES NOT SERVE**. The room and service-bay studies model portions of construction and maintenance.

The corpus records that all 12 ACMS gates are `unsigned`; no gate is passed. ACMS-G3 closes at the P0-S0 exit (week 17) before release-zone entry; the ACMS-G5A audits complete after the P0-S8 shakedown. The 61-row interface register is fully gated but unevidenced, and the 26-row cyber acceptance matrix is unsigned. V3-V4 acceptance is TBD research scope, not released scope.

## Fixed reference and pin

No paraphrase: the brief is fixed in [BRIEF.md](BRIEF.md), transcribed verbatim on 2026-12-10 and not editable to fit conclusions. The pin is [BRIEF.sha256](BRIEF.sha256) in standard `<digest>  BRIEF.md` form. Verify inside `projects/acms01/` with:

```sh
(cd projects/acms01 && sha256sum -c BRIEF.sha256)
```

Regeneration on owner approval: change BRIEF.md only by owner decision, then run `sha256sum BRIEF.md > BRIEF.sha256` inside `projects/acms01/` and update anything that depends on the changed line ranges. The ACMS-G0 signature externally anchors the pin; the register cites it as evidence still to be anchored, not as an already signed record.

## Viewing the generated concept studios

The offline studios under `docs/` are generated deterministically from the live OCE repository and `projects/acms01/` corpus:

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-check --json
PYTHONPATH=src python3 -m open_construction_equipment acms-engineering
PYTHONPATH=src python3 -m open_construction_equipment acms-engineering --check
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --check
PYTHONPATH=src python3 -m open_construction_equipment acms-supply
PYTHONPATH=src python3 -m open_construction_equipment acms-supply --check
```

Open [docs/acms-workcell.html](../../docs/acms-workcell.html), [docs/acms-engineering.html](../../docs/acms-engineering.html), or [docs/acms-supply-equipment.html](../../docs/acms-supply-equipment.html) directly in a browser, or serve the `docs/` directory over HTTP. The four corpus/studio commands (`acms-check`, `acms-engineering`, `acms-workcell`, `acms-supply`) are source-checkout-only and fail closed with exit `2` in installed wheels, whereas `oce acms-hardware` is wheel-runnable against bundled Tier A synthetic SI inputs.

[architecture-v1.md](system/architecture-v1.md) is the current integrated reference. [architecture-v0.md](system/architecture-v0.md) is superseded history. All nine deep dives are historical originals with paired goal checks whose verdict is `INTEGRATED WITH UNRESOLVED DRIFT`; the eight unresolved rows are registered `open-unaccepted`. Every review finding is dispositioned only in [review-resolution.md](system/review-resolution.md). The final return-to-goal test is [FINAL.md](goal-checks/FINAL.md).

## Reading order

1. [BRIEF.md](BRIEF.md) and [BRIEF.sha256](BRIEF.sha256), then this README.
2. [goal-checks/FINAL.md](goal-checks/FINAL.md) and [goal-checks/drift-register.csv](goal-checks/drift-register.csv).
3. [system/architecture-v1.md](system/architecture-v1.md), then [system/safety-case-v0.md](system/safety-case-v0.md).
4. [system/gate-decision-register.csv](system/gate-decision-register.csv) and the ACMS gate crosswalk in [docs/validation-and-release.md](../../docs/validation-and-release.md).
5. Cost owners: [system/cost-ledger.csv](system/cost-ledger.csv), [system/cost-ledger-inputs.csv](system/cost-ledger-inputs.csv), [system/cost-baseline-register.csv](system/cost-baseline-register.csv), then [system/kpi-protocol.md](system/kpi-protocol.md).
6. Evidence, data, incident and cyber designs: [system/evidence-schema.md](system/evidence-schema.md), [system/data-policy.md](system/data-policy.md), [system/incident-response-plan.md](system/incident-response-plan.md), [system/cyber-acceptance-matrix.md](system/cyber-acceptance-matrix.md).
7. Interface register and dictionary: [system/interface-register.csv](system/interface-register.csv), [system/interface-register.md](system/interface-register.md).
8. Demonstration: [system/p0-demonstration-plan.md](system/p0-demonstration-plan.md) and [system/p0-budget.csv](system/p0-budget.csv).
9. [system/reference-compliance-matrix.md](system/reference-compliance-matrix.md), [system/review-resolution.md](system/review-resolution.md), [system/synthesis-log.md](system/synthesis-log.md), [system/gap-audit-v0.md](system/gap-audit-v0.md).
10. Historical evidence: [reviews/](reviews/README.md), [deep-dives/](deep-dives/README.md), [goal-checks/](goal-checks/README.md).
11. Structures: [templates/](templates/deep-dive.md).
12. Live OCE machinery & enclosure baselines: [docs/engineering-status.md](../../docs/engineering-status.md), [docs/references.md](../../docs/references.md), and [projects/bunker01/README.md](../../projects/bunker01/README.md).

## Structured reading guide to the fixed brief

The brief is verbatim and its formatting is fixed, so these line ranges are the navigation aid. They are stable for the pinned digest.

| BRIEF lines | Content |
|---|---|
| 1-4 | SPDX header, title, no-paraphrase statement |
| 6-16 | Core goal: complete buildings; closed loop; integrated systems; non-destructive autonomous maintenance; quality not traded |
| 17-29 | Five-stage high-level architecture, including maintenance as the fifth stage |
| 30-35 | Key requirements, including variability, scale and cost as a success metric |
| 36-38 | Working method and the living-settlement-sim boundary |
| 39-42 | What changed relative to a build-only reading |

**R5-28 is an `ACCEPTED TRADEOFF`:** the brief text cannot be reformatted, so an external line-range guide is used rather than headings inside BRIEF.md. A future owner edit invalidates these ranges until regenerated.

## Boundary

ACMS-01 is separate from living-settlement-sim. DD07's rural Florida settlement-003 setting is an explicit fiction import for code exercises, not a site.

ACMS-01 is the umbrella intent. OCE-CTL-01 is one possible carrier/machine inside it; BUNKER-01 is one possible non-habitable enclosure baseline. Do not claim BUNKER-01 is habitable or that ACMS-01 is buildable. Live OCE values are carried in [`hardware/ctl01/design-inputs.json`](../../hardware/ctl01/design-inputs.json), [`hardware/ctl01/interface-control.md`](../../hardware/ctl01/interface-control.md), [ADR-0001](../../docs/decisions/ADR-0001-electric-compact-track-loader.md), and [ADR-0002](../../docs/decisions/ADR-0002-independent-safety-and-simulation.md) by source ID as unvalidated targets pending OCE design review, never restated as released values. Publication does not authorize construction, sign gates, or update the default branch.

## Index

| Artifact | Purpose / status |
|---|---|
| [BRIEF.md](BRIEF.md) | No-paraphrase verbatim fixed reference |
| [BRIEF.sha256](BRIEF.sha256) | Standard digest pin for BRIEF.md |
| [system/glossary.md](system/glossary.md) | Abbreviations, claim IDs versus cleaning standard, evidence labels and grades |
| [goal-checks/FINAL.md](goal-checks/FINAL.md) | Final return-to-goal test, evidence grades, DOES NOT SERVE verdict |
| [WAVE-1-SUMMARY.md](WAVE-1-SUMMARY.md) | Original corpus handoff, weaknesses, costs, next decision |
| [system/architecture-v1.md](system/architecture-v1.md) | Current integrated architecture, current values, ACMS-G2 boundary |
| [system/architecture-v0.md](system/architecture-v0.md) | Superseded first integration with historical banner and errata |
| [system/gap-audit-v0.md](system/gap-audit-v0.md) | Historical adversarial gap audit and S1/S2 register |
| [system/review-resolution.md](system/review-resolution.md) | Sole disposition owner for every R1-R4 raw ID and the R5 subset |
| [system/safety-case-v0.md](system/safety-case-v0.md) | Unsigned safety-case v0: hazards, barriers, PLr targets, ODD, signers |
| [system/evidence-schema.md](system/evidence-schema.md) | Normative record schema, event classes, K12 registry, time and chains |
| [system/data-policy.md](system/data-policy.md) | Data classes, retention, tenant isolation, deletion, export, notice |
| [system/cyber-acceptance-matrix.md](system/cyber-acceptance-matrix.md) | 26 gated threat controls, CRL, anti-downgrade, 30-year support |
| [system/incident-response-plan.md](system/incident-response-plan.md) | S1-S3 incident response, preservation, notification, drills |
| [system/gate-decision-register.csv](system/gate-decision-register.csv) | All 12 ACMS gates `unsigned`, with evidence, signers and the BRIEF pin to anchor |
| [goal-checks/drift-register.csv](goal-checks/drift-register.csv) | Eight open-unaccepted drifts with owner and next gate |
| [system/interface-register.csv](system/interface-register.csv) | 61 stable rows, 13 fields, every row gated with evidence artifact |
| [system/interface-register.md](system/interface-register.md) | 13-field dictionary, vocabularies, semantics and change rules |
| [system/cost-ledger.csv](system/cost-ledger.csv) | Sole owner and utility 30/60-year line-amount ledger |
| [system/cost-ledger-inputs.csv](system/cost-ledger-inputs.csv) | Sole recomputable cost inputs with units and basis |
| [system/cost-baseline-register.csv](system/cost-baseline-register.csv) | Baseline versions, restatements, audit status and effective dates |
| [system/p0-budget.csv](system/p0-budget.csv) | Sole detailed P-1/P0 budget; contains sums, not checksums |
| [system/p0-demonstration-plan.md](system/p0-demonstration-plan.md) | P-1 ten lines and P0 two-house sequence, costs, stops |
| [system/reference-compliance-matrix.md](system/reference-compliance-matrix.md) | 28-row brief test: 2 MET / 18 PARTLY / 8 NOT MET, DOES NOT SERVE |
| [system/kpi-protocol.md](system/kpi-protocol.md) | KPI report identity, sampling, completeness and insufficient-data rule |
| [system/synthesis-log.md](system/synthesis-log.md) | Conflict and provenance record |
| [reviews/](reviews/README.md) | Historical AI reviews R1-R4, all REVISE, raw IDs dispositioned in resolution |
| [deep-dives/](deep-dives/README.md) | Historical deep dives 01-09, each linked to its paired goal check |
| [goal-checks/](goal-checks/README.md) | Single full five-question record per dive plus FINAL |
| [templates/deep-dive.md](templates/deep-dive.md) | Deep-dive structure; section 9 links the goal check |
| [templates/goal-check.md](templates/goal-check.md) | Full five-question goal-check structure with verdict |
| [templates/gate-acceptance.md](templates/gate-acceptance.md) | Unsigned gate acceptance record with storage and hash procedure |
| [system/gate-acceptances/](system/gate-acceptances/README.md) | Signed acceptance store; empty until a gate is signed |
| [templates/finance-term-sheet.md](templates/finance-term-sheet.md) | Unsigned finance/offtake term sheet |
| [templates/human-independent-review.md](templates/human-independent-review.md) | Pre-P-1 human review record |
| [docs/acms-workcell.html](../../docs/acms-workcell.html) | Interactive Study 1-2 workcell & room-assembly replay with corpus summary |
| [docs/acms-engineering.html](../../docs/acms-engineering.html) | Interactive Pillar 1-3 OCE alignment, SF1/T4 safety gate & T10 pinch simulator |
| [docs/acms-supply-equipment.html](../../docs/acms-supply-equipment.html) | Interactive supply chain, USGS archetype map, site layout & equipment-bootstrap studio |
| [docs/acms-service-bay.md](../../docs/acms-service-bay.md) | Service-bay simulation, equipment interfaces, export commands, and research sequence |
| [docs/acms-room-assembly.md](../../docs/acms-room-assembly.md) | Room-assembly simulation, utility routing, CAD exports, and research sequence |
| [docs/acms-oce-engineering.md](../../docs/acms-oce-engineering.md) | OCE-CTL-01 <-> ACMS-01 alignment, SF1/T4 safety, and T10 pinch analysis |
| [docs/engineering-status.md](../../docs/engineering-status.md) | Consolidated concept-only status, current costs and gaps |
| [docs/validation-and-release.md](../../docs/validation-and-release.md) | OCE G0-G7 and ACMS 12-gate crosswalk, evidence and release rules |
| [docs/references.md](../../docs/references.md) | External, OCE, and ACMS source split |
| [docs/repository-validation.md](../../docs/repository-validation.md) | Offline check inventory and its limits |
| [cad/service-bay-section.scad](cad/service-bay-section.scad) | Study 1 dimensioned service-bay OpenSCAD section (never in wheel) |
| [cad/room-assembly.scad](cad/room-assembly.scad) | Study 2 dimensioned room-assembly OpenSCAD model (never in wheel) |
| [viewers/godot/project.godot](viewers/godot/project.godot) | Study 1-2 Godot 4 replay project |

### Deep dives and paired goal checks

| Dive | Goal check | Verdict |
|---|---|---|
| [DD01 state of the art](deep-dives/01-state-of-the-art-and-precedent.md) | [DD01 check](goal-checks/DD01.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD02 product architecture](deep-dives/02-building-product-architecture.md) | [DD02 check](goal-checks/DD02.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD03 materials and logistics](deep-dives/03-materials-processing-and-logistics.md) | [DD03 check](goal-checks/DD03.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD04 machine suite](deep-dives/04-construction-machine-suite-and-site-process.md) | [DD04 check](goal-checks/DD04.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD05 systems integration](deep-dives/05-systems-integration-and-commissioning.md) | [DD05 check](goal-checks/DD05.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD06 maintenance](deep-dives/06-autonomous-maintenance-and-repair.md) | [DD06 check](goal-checks/DD06.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD07 regulation](deep-dives/07-regulation-inspection-and-liability.md) | [DD07 check](goal-checks/DD07.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD08 economics](deep-dives/08-economics-and-the-cost-floor.md) | [DD08 check](goal-checks/DD08.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |
| [DD09 fleet autonomy](deep-dives/09-fleet-autonomy-digital-twin-and-coordination.md) | [DD09 check](goal-checks/DD09.md) | `INTEGRATED WITH UNRESOLVED DRIFT` |

## Evidence labels and grades

Canonical labels used corpus-wide: `target`, `assumption`, `TBD`, `arithmetic pin`, `simulated`, `measured`, `reviewed`, `released`. Canonical evidence grades: **A** measured, **B** tested, **C** cited, **D** asserted. No A or B row exists anywhere in ACMS-01; internal arithmetic is D even when called an arithmetic pin.

- `target`: desired value with no verification implied.
- `assumption`: provisional input whose consequence of error is examined.
- `TBD`: unresolved; do not infer a value.
- `arithmetic pin`: reproducible internal calculation, still not physical evidence.
- `simulated`: model result with recorded model/version and limits.
- `measured`: physical result with calibrated instruments, conditions and raw evidence.
- `reviewed`: named qualified reviewer signed a version and scope.
- `released`: responsible owner authorized a defined configuration for limited activity.
- Labels do not form an automatic ladder. AI text is not owner approval, and a merged pull request is not a signature.

## Repository layout under `projects/acms01/`

- Corpus root: `BRIEF.md`, `BRIEF.sha256`, this README, `WAVE-1-SUMMARY.md`, `deep-dives/`, `goal-checks/`, `reviews/`, `system/`, `templates/`.
- `cad/`: `service-bay-section.scad` and `room-assembly.scad` (counted in `tracked_openscad_source_count`, excluded from wheels).
- `viewers/godot/`: Godot 4 replay viewer consuming `material-to-mansion/service-bay/1` and `material-to-mansion/room-assembly/1` traces.
- Live OCE package modules: `src/open_construction_equipment/acms_*.py`; live OCE docs & studios under `docs/`.

## Repository checks

**Prerequisites:** Python >=3.11, the standard library only (there is no third-party runtime or test dependency), and an OCE source checkout. Every command below runs from the repository root.

All checks are offline. `oce acms-check` runs the same strict corpus loader used by `oce validate --json` in source-repository mode.

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-check --json
PYTHONPATH=src python3 -m open_construction_equipment acms-engineering
PYTHONPATH=src python3 -m open_construction_equipment acms-engineering --check
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --check
PYTHONPATH=src python3 -m open_construction_equipment acms-supply
PYTHONPATH=src python3 -m open_construction_equipment acms-supply --check
python3 tools/check_all.py
git diff --check
```

The CLI exits 0 on success, 1 on validation or byte mismatch, and 2 on usage/config error or when source-only `acms-*` commands are invoked from a wheel.

## Changing this corpus

- **BRIEF.md** is fixed text. Change it only on owner instruction; update the pin and the reading-guide line ranges, and never blend conclusions into the quotation.
- **Historical files** (v0, dives, goal checks, reviews R1-R4) keep their original content. Correct them with a dated errata line that names the superseding current section; do not silently rewrite history.
- **Current truth** is owned by architecture v1, the gate register, the cost owners, the interface register and the policy files. A change there must update the paired tests and the disposition record.
- **Resolution**: add or amend the affected R5 row in [system/review-resolution.md](system/review-resolution.md) with the exact artifact and status. Use `ACCEPTED TRADEOFF` only for the fixed BRIEF formatting; otherwise use `PARTIAL` while anything remains open. Do not invent human acceptance.
- **Gate acceptance**: store only completed sheets at `projects/acms01/system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md`, with every required signer, an ISO date, the canonical corpus-relative path token (`system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md`) and a separate 64-hex SHA-256 in the register. Regenerate all four offline HTML pages (`PYTHONPATH=src python3 -m open_construction_equipment acms-workcell`, `acms-engineering`, `acms-supply`, and `build-explorer`) before running `--check` and `python3 tools/check_all.py`; the pages still render an unsigned gate until a human signs. `superseded` and `withdrawn` are not current passes; reacceptance precedes a return to current.
- **Human review:** use [templates/human-independent-review.md](templates/human-independent-review.md) before P-1. R4 is an AI review and does not satisfy it.

## Working method

1. Independent deep dives, one agent per file.
2. A return-to-goal check per deep dive before integration.
3. Integration into the system reference.
4. Gap audit, then independent adversarial review.
5. Disposition every finding, revise the architecture, rerun consistency.
6. A final reference-compliance matrix against the brief.

## License

Original material is split by kind: Markdown documentation and HTML pages are CC-BY-SA-4.0; CSV data is CERN-OHL-S-2.0; Python, config and workflows are Apache-2.0.

- [LICENSE](../../LICENSE): split summary and the controlling terms.
- [NOTICE.md](../../NOTICE.md): attribution and inherited-source notice.
- [LICENSES/](../../LICENSES/): full license texts (Apache-2.0, CC-BY-SA-4.0, CERN-OHL-S-2.0).

License summaries are not the license text. Documentation derivatives stay CC-BY-SA-4.0 with attribution; hardware recipients inherit the CERN-OHL-S-2.0 duties.

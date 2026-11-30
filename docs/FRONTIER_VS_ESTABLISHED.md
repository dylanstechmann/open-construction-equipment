<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Frontier versus established — 2026-11-28

This note separates reproducible host-software evidence from unresolved engineering and physical-work questions. It records agent-run checks for an AI-assisted personal hobby/learning project; it is not an owner review, engineering release, or physical validation record.

## Established: reproducible software, schema, and accounting behavior

- `PYTHONDONTWRITEBYTECODE=1 /workspace/regen-workbench/.diagnosis-venv/bin/python3.12 -B tools/check_all.py` completed with `ALL CHECKS PASSED — SIMULATION ONLY`. Under **CPython 3.12.3 with jsonschema 4.25.1**, its Python suite reported **400 tests run, OK, 1 skipped**. All ten previously unavailable-jsonschema tests executed and passed; the sole remaining unit-test skip requires opt-in external tests and optional MuJoCo. Wheel smoke was explicitly skipped because preinstalled pip and setuptools 77+ were unavailable, and optional OpenSCAD rendering was not run.
- The strict C++17 host suite reported **45 checks passed**. These are non-safety-rated host checks, not MCU, deployment, or independent protective-function evidence.
- The current synthetic BUNKER-01 register produces a **246 kWh modeled-only construction-energy subtotal** from eight explicit assumptions. This is arithmetic coverage, not total construction energy.
- The construction-energy export retains **14 work-package entries with unknown energy** and **BF-006 as the one fleet entry with unknown energy**. Unknown values remain `null`, not zero.
- Repeated BUNKER-01 CLI runs produce byte-identical `result.json`, `schedule.svg`, `construction-energy.json`, `component-manifest.json`, and `construction-resources.json`. The strict export schemas and runtime checks retain stable source/work-package/fleet IDs, parsed-content revision fingerprints, modeled values, and explicit unknowns. The component manifest covers 30 identities and all 15 unknown-energy IDs. The construction-resource export recomputes and exactly reconciles its quantities and nested energy against existing synthetic inputs and a shared parsed-plan revision.

## Frontier and not established

- **Total construction energy and missing estimates:** the 246 kWh subtotal excludes unknown package and fleet energy. No total project energy, peak power, charger size, charging schedule, tariff, cost, or autonomous-readiness estimate is established.
- **Engineering adequacy:** structural, geotechnical, excavation-protection, electrical, fire, ventilation, waterproofing, drainage, lifting, confined-space, and other discipline adequacy remain unresolved specialist questions. OCE-CTL-01 remains an unvalidated concept with no real-machine actuation or field-autonomy release.
- **Fabrication readiness and permits:** no fabrication-ready design, procurement authority, site-specific release, permit, inspection, or authorization having jurisdiction acceptance is established.
- **Physical validation:** no physical inspection, construction, energization, controller flashing, machine test, or site validation has been performed. Software and accounting checks do not close any BUNKER-01 human gate.
- **Occupancy and protective use:** BUNKER-01 remains a synthetic, unoccupied, non-habitable utility-enclosure concept. No occupancy, habitation, entry, safe-room, shelter, or protective-use authorization is established.
- **Habitat sustainability:** one-time construction energy is separate from habitat daily operating demand. No habitat load balance, recurring resource sufficiency, life-support performance, or sustainability claim is established by this export.

## Update when evidence changes

Update this note whenever reproducible evidence changes: record the exact source revision, command, test counts and skips, deterministic export totals, and explicit unknowns. Move a frontier item only with durable, scope-appropriate evidence and the required named human review; never promote software consistency into engineering adequacy, fabrication readiness, permission, physical validation, occupancy, or habitat sustainability.

## Update — component manifest export (2026-11-27, agent-run)

Added a `BUNKER-01-COMPONENT-MANIFEST` export to the bunker module and CLI:
per-component identity (BW-/BF- IDs, names, r0 revisions, provenance blocks),
modeled one-time construction energy with explicit null unknowns, and
coverage counts. Focused BUNKER discovery reported 78 tests (3 optional skips)
and the full `tools/check_all.py` run reported 400 tests with 11 optional skips
and 45 firmware checks; dual CLI builds were byte-identical for all four
BUNKER-01 artifacts.
The manifest supplies no failure rates, repair times or spares quantities
and authorizes no physical work; generated `component-manifest.json` build
artifacts remain ignored rather than tracked source.


## Update — optional JSON Schema closure (2026-11-28, agent-run)

At HEAD `961e6d598c27c6a6e5b3364d493246cc449f9e48`, with the pre-existing working-tree changes preserved, the existing `/workspace/regen-workbench/.diagnosis-venv` environment supplied CPython 3.12.3 and jsonschema 4.25.1 without installation or network access. Focused BUNKER discovery ran **78 tests, OK, 0 skipped**; schema-filtered discovery ran **15 tests, OK, 0 skipped**, including all ten formerly skipped optional-jsonschema tests. Both generated component manifests validated as Draft 2020-12 against `schemas/bunker-component-manifest.schema.json`.

The dual-run BUNKER artifacts remained byte-identical to the prior bytes. Their SHA-256 values are `435dd3223942f464e2bb5118522d60145b71572f8f1afe4c48dad675150eab36` (`result.json`), `472f3b64259fe078a0d81968f202adcaf03f629ec050afdf5d3b56a540171f74` (`schedule.svg`), `ff2c4115ba7adb5146dc4126fcc92994bfe9d7e89b3a9c9523ed1c2ddc858bac` (`construction-energy.json`), and `e295a1fd6c7e1519a96bbef4bf86736b5f6d16b393f0f9151eaa8df93b44c736` (`component-manifest.json`). No external CAD, rendering, or physics application was executed.

## Update — construction-resource handoff (2026-11-28, agent-run)

At unchanged HEAD `961e6d598c27c6a6e5b3364d493246cc449f9e48`, with the
pre-existing BUNKER-01/component-manifest working-tree package preserved, the
new producer artifact is `builds/bunker01/construction-resources.json` and its
strict schema is `schemas/bunker-construction-resource.schema.json`. The
verified 19,407-byte export has SHA-256
`412a6bea0ca27b56fb70c8e7e6d8c8e621f544dac57de5fdcc4b2a25cf694c95`
and parsed-plan revision
`sha256:b60b2fff66a3a33058dfb475e4c63df46e0d4f01311834d955fffac93539fab9`.
Its quantities and nested construction energy are runtime-reconciled; it adds
no habitat load, site/location, water, price, or maintenance input.

Using CPython 3.12.3 and jsonschema 4.25.1 from the existing diagnosis
environment, focused BUNKER discovery ran **83 tests, OK, 0 skipped**. Full
`tools/check_all.py` ran **405 tests, OK, 1 optional-MuJoCo skip**, passed
repository validation (33 JSON and 19 CSV, no errors) and 45 firmware checks,
and finished with `ALL CHECKS PASSED — SIMULATION ONLY`. Wheel smoke skipped
because pip/setuptools 77+ were unavailable; OpenSCAD rendering and external
CAD/physics applications were not run. Fresh dual CLI runs were byte-identical
for all five artifacts. The previous four artifacts also matched their
pre-change bytes and SHA-256 values exactly: result
`435dd3223942f464e2bb5118522d60145b71572f8f1afe4c48dad675150eab36`, schedule
`472f3b64259fe078a0d81968f202adcaf03f629ec050afdf5d3b56a540171f74`,
construction energy
`ff2c4115ba7adb5146dc4126fcc92994bfe9d7e89b3a9c9523ed1c2ddc858bac`,
and component manifest
`e295a1fd6c7e1519a96bbef4bf86736b5f6d16b393f0f9151eaa8df93b44c736`.
All BG-001 through BG-015 remain unresolved; this is no physical validation,
construction authorization, occupancy approval, or habitat integration.

## Update — fail-closed recurring work-package linkage (2026-11-30, agent-run)

The recurring-work exports (`open-construction-equipment/operating-handoff/1` and
`open-construction-equipment/operating-cycles/1`) now fail closed when a task cycle
declares an optional `workPackageId` that is absent from the canonical
work-breakdown register (or that cannot be checked because no register was
supplied), and when a supplied `--manifest` SHA-256 differs from the canonical
manifest computed from the same register inputs. Export envelopes and the pinned
export schemas are unchanged: the existing example input still produces
byte-identical output (SHA-256 `cd786bfc00b591bac2b99f91e0ee49a9f045fa40496e003c9fe40da2fbb15dd7`
for the handoff export; `35c1ebd94d65db4d7e0795da1cea6a28d8a97e0977fe36ff08a9a3e7fc7d760f`,
`6bfcd1c3dde13955b273ebf784c1143532359e737e6be44e6da537038fde5144`,
`4925d70bdecb347d9079e073f4c6536a42a0629292e3c41821fb5fb01f0cc8cf` and
`c4b291329ff2d7076cc38d94eda5d83d2ef50e70fc8c24ccf50daf679a3662f8` for the
operating-cycles export at 1, 3, 7 and 30 days). The negative fixture
`examples/operations/synthetic-operating-handoff-missing-work-package.json`
(`BW-999`) is rejected with a clear error and writes no output. On the committed
repository tree, `PYTHONDONTWRITEBYTECODE=1 python3 -B tools/check_all.py`
reported **450 tests, OK, 17 optional skips**, `ALL CHECKS PASSED — SIMULATION ONLY`,
45 strict C++17 host checks, byte-identical dual runs for every command, and the
documented wheel-smoke skip because preinstalled pip and setuptools 77+ were
unavailable. OpenSCAD rendering and
external CAD/physics applications were not run. All BG-001 through BG-015 remain
unresolved; this is no physical validation, construction authorization or
operating release.

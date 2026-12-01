<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# BUNKER-01 synthetic planning arithmetic

> **SYNTHETIC PLAN — CONSTRUCTION BLOCKED.** This host-only calculator supports a civilian, non-habitable utility-enclosure concept. It is not an autonomous construction capability demonstration, structural or reinforcement design, excavation plan, safe shelter, procurement list, permit package, borrow/haul decision, or approval to enter, occupy, excavate, energize, procure, or construct. No real-machine control exists.

## Inputs and provenance

`examples/bunker/synthetic-bunker01.json` is entirely AI-authored, synthetic, and unreviewed. It contains no real site evidence, prices, supplier selections, structural/reinforcement choices, or excavation design values. The nine geometry values exactly match `projects/bunker01/cad/parameters.scad` after conversion from millimetres to metres. Soil bulking, compacted/in-situ ratio, waste fractions, durations, and energy values are explicit arithmetic assumptions, not measured properties or engineering selections.

The canonical work, human-gate, and fleet sources remain:

- `projects/bunker01/construction/work-breakdown.csv`
- `projects/bunker01/construction/quality-gates.csv`
- `projects/bunker01/construction/fleet-register.csv`
- `projects/bunker01/site-inputs.json`

The loader rejects duplicate JSON keys, unknown fields, missing provenance, empty/whitespace-only strings, nonstandard numeric constants, Booleans used as numbers, non-finite values, out-of-float-range integers, invalid IDs, missing references, unsafe statuses, nonblank gate evidence, and dependency cycles. Geometry dimensions and thicknesses must be positive. Working space, drainage thickness, roof cover, and waste fractions may be zero. Soil factors and modeled energy must be positive. Every arithmetic operation is checked for non-finite results; nonzero multiplication/division underflow to zero, wall-shell cancellation for positive wall geometry, and impossible negative backfill are rejected. Register and JSON free text reject XML-illegal controls and unpaired surrogates while preserving normal Unicode. Site input top-level and nested records have exact keys, mandatory privacy/provenance strings, and explicit null/`TBD` values.

## Quantity conventions and formulas

All lengths are metres (m), areas square metres (m²), volumes cubic metres (m³), schedule hours relative hours (h), and electric energy kilowatt-hours (kWh). Define:

- `Li`, `Wi`, `Hi`: internal length, width, and clear height;
- `tw`, `tf`, `tr`: wall, floor, and roof thickness;
- `ws`: working space on **each** side;
- `dd`: gross drainage-layer thickness;
- `cr`: roof cover;
- `fb`: loose excavated-soil bulking factor;
- `rc`: compacted-to-in-situ ratio;
- `wc`, `ww`: concrete and waterproofing waste fractions.

### Geometry and concrete

```text
Le = Li + 2 tw
We = Wi + 2 tw
H  = tf + Hi + tr

Lx = Le + 2 ws
Wx = We + 2 ws
Dx = dd + H + cr
Vx = Lx Wx Dx

Vfloor = Le We tf
Vroof  = Le We tr
Vwalls = Le We Hi - Li Wi Hi
Vgross = Vfloor + Vroof + Vwalls
Vconcrete_theoretical_adjusted = Vgross (1 + wc)
```

The wall-shell convention subtracts only the clear internal volume over `Hi`. Floor and roof use the full external footprint. There are **no deductions** for the entrance, vents, sleeves, or other openings, and **no reinforcement estimate**. The adjusted concrete value is a theoretical waste-adjusted arithmetic result, **never an order quantity**.

### Drainage, displacement, backfill, and spoil

```text
Vdrainage_gross = Lx Wx dd
Vdisplacement   = Le We H
Vbackfill_nominal_compacted = Vx - Vdisplacement - Vdrainage_gross

Vspoil_loose = Vx fb
Vin_situ_required = Vbackfill_nominal_compacted / rc
Vexcess_in_situ = Vx - Vin_situ_required
Vexcess_loose_haul_off = max(0, Vexcess_in_situ) fb
Vmathematical_deficit = max(0, -Vexcess_in_situ)
```

Backfill is a **geometric nominal compacted volume**, not a compaction specification, material selection, lift/pass plan, or acceptance criterion. A negative signed excess is retained and separately exposed as a mathematical in-situ deficit; loose haul-off then evaluates to zero. This bookkeeping makes **no borrow, stockpile, reuse, disposal, or haul decision**. Drainage is the gross excavation-footprint layer with no void or material deduction.

### Waterproofing

```text
Anet = Le We + 2 (Le + We) H
Aadjusted = Anet (1 + ww)
```

Net area is the roof footprint plus all full external vertical sides over total structure height `H`. The underside is excluded. Openings, joints, laps, penetrations, and details are not deducted or designed. Adjusted area is not a procurement quantity.

## Schedule convention

The work-breakdown CSV supplies package IDs, predecessor IDs, synthetic durations, autonomy classes, and required gate IDs. The planner validates all dependencies and gate references, rejects cycles, and computes a deterministic ID-ordered topological sort.

Earliest-start critical-path arithmetic assumes **unlimited parallel branches** and adds a zero-duration hypothetical evidence node for every quality gate. A gate node's predecessors are its `relatedWorkPackages`; every requiring package depends on both its ordinary predecessors and its required gate nodes:

```text
G(g) = max(EF(d) for d in relatedWorkPackages(g)), or 0 if none
ES(p) = max(
    max(EF(d) for d in dependencies(p)),
    max(G(g) for g in requiredGateIds(p))
), or 0 with no predecessors
EF(p) = ES(p) + durationHours(p)
project synthetic duration = max(EF and G over all nodes)
```

Consequently every package start is at least as late as all ordinary predecessor finishes and all required gate evidence-completion times. Package/gate cycles—including a package requiring its own output gate—are rejected. `gateEvidenceMilestones` exposes each `hypotheticalEvidenceCompleteHour` with `gateAcceptancePerformed:false`; package rows also map their required gate IDs to those times. These are synthetic evidence-timing constraints only: **no evidence completion or gate acceptance is asserted, and every actual start remains blocked**.

The public `topologicalOrder`, package rows, and `criticalPathPackageIds` remain package-only. The implementation does not sum independent predecessor branches. Zero-duration package gates participate normally. Slack and binding-edge comparisons use exact equality or one floating-point ULP rather than a fixed absolute tolerance, so small positive slack remains nonzero. The reported critical path is one deterministic zero-slack package chain; `allZeroSlackPackageIds` separately retains every zero-slack package. Hours are relative offsets only: there are no dates, resource limits, calendars, productivity claims, site logistics, or executable construction sequence. Concurrency still requires a separately reviewed site plan.

`autonomyClassCounts` is register accounting only. `future_supervised_autonomy` and `simulation_candidate` do not indicate present physical capability or percent autonomous readiness.

## Energy convention and coverage

Only eight explicitly listed package/fleet pairs carry synthetic electric-energy assumptions. Each assumption has a basis and provenance and must reference a fleet registered for that package. The default values are:

| Package | Fleet | Modeled energy (kWh) |
|---|---|---:|
| BW-007 | BF-001 | 12 |
| BW-008 | BF-002 | 80 |
| BW-009 | BF-003 | 36 |
| BW-014 | BF-005 | 28 |
| BW-016 | BF-004 | 44 |
| BW-018 | BF-007 | 18 |
| BW-019 | BF-008 | 22 |
| BW-020 | BF-008 | 6 |
| **Modeled-only sum** | | **246** |

The modeled subtotal uses the sum of the work-package subtotals. Each fleet row
also reconciles with its own assumptions. For fractional kWh, summing rounded
fleet subtotals can produce a different final binary digit because the fleet and
work-package views group the same assumptions differently.

Every package appears in `energy.byPackage`; an unmodeled package has `null`, **not zero**. `modeledPackageIds`, `unmodeledPackageIds`, `modeledFleetIds`, and `unmodeledFleetIds` make coverage explicit. The 246 kWh sum is not total project energy. No unmodeled task/fleet energy, peak power, charger size, charging schedule, cost, tariff, date, or autonomous-readiness percentage is inferred.

The versioned `constructionEnergy` object is also written standalone as `construction-energy.json`. Its eight assumptions retain their package/fleet IDs, values, basis and synthetic provenance. All 22 work packages and all eight fleet entries have `estimateStatus`; the 14 unmodeled packages and BF-006 have `electricEnergy_kWh:null`, never zero. Stable source IDs link each row to a source record with a SHA-256 revision fingerprint of canonical parsed content. These fingerprints provide change provenance, not Git revisions, releases or reviews. `energyScope:ONE_TIME_CONSTRUCTION_ONLY` and `habitatDailyOperatingDemandIncluded:false` keep the 246 kWh modeled-only subtotal out of habitat daily operating demand. The strict output envelope is `schemas/bunker-construction-energy.schema.json`; runtime serialization also rejects zeroed unknowns, inconsistent totals/coverage and malformed provenance.

## Commands and deterministic outputs

From a source checkout:

```sh
PYTHONPATH=src python3 -m open_construction_equipment bunker
PYTHONPATH=src python3 -m open_construction_equipment bunker   --input examples/bunker/synthetic-bunker01.json   --work-breakdown projects/bunker01/construction/work-breakdown.csv   --quality-gates projects/bunker01/construction/quality-gates.csv   --fleet-register projects/bunker01/construction/fleet-register.csv   --site-inputs projects/bunker01/site-inputs.json   --output-dir builds/bunker01 --json
```

After installation, use `oce bunker` with the same options and no checkout paths. Defaults resolve canonical installed resources. Controlled input/register failures print `ERROR: ...` and exit 2 without a traceback.

Outputs are ignored `builds/bunker01/result.json`, `builds/bunker01/construction-energy.json`, `builds/bunker01/component-manifest.json`, `builds/bunker01/construction-resources.json` and self-contained `builds/bunker01/schedule.svg`. The SVG shows package IDs, relative durations, autonomy classes, ordinary and dashed hypothetical gate-evidence connectors, zero-duration gates, and prominent blocking language. Deterministic measured label columns, wrapped names, variable row heights, compact hour formatting, a dynamic banner, and a bounded critical-path footer prevent fixed-column overlaps. All five artifacts are deterministic and contain no actual dates or locations.

The result's versioned `evidenceHandoff` is a synthetic reference manifest, not an evidence store or acceptance record. It carries canonical BW/BG IDs, package evidence statuses and gate statuses while naming the CSV registers as authoritative; it does not copy gate requirements or acceptance authority. `constructionAuthorized`, `physicalValidationPerformed`, and `humanAcceptancePerformed` remain `false`. Synthetic evidence references are separate from human acceptance and assert neither evidence completion nor gate acceptance.

Default result excerpt:

```json
{
  "constructionAuthorized": false,
  "physicalValidationPerformed": false,
  "readinessStatus": "BLOCKED_UNRESOLVED_HUMAN_GATES",
  "schedule": {
    "syntheticDurationHours": 472.0,
    "criticalPathPackageIds": ["BW-001", "BW-002", "BW-003", "BW-005", "BW-006", "BW-007", "BW-008", "BW-010", "BW-011", "BW-012", "BW-013", "BW-014", "BW-015", "BW-016", "BW-018", "BW-019", "BW-020", "BW-021", "BW-022"]
  },
  "energy": {"modeledOnlyElectricEnergy_kWh": 246.0},
  "constructionEnergy": {
    "energyScope": "ONE_TIME_CONSTRUCTION_ONLY",
    "modeledOnlySubtotal_kWh": 246.0,
    "unknownWorkPackageCount": 14,
    "unknownFleetIds": ["BF-006"],
    "habitatDailyOperatingDemandIncluded": false
  }
}
```

## Hard gates and exclusions

Every result unconditionally states `constructionAuthorized:false`, `physicalValidationPerformed:false`, `readinessStatus:BLOCKED_UNRESOLVED_HUMAN_GATES`, and all unresolved `BG-001`–`BG-015` IDs. No input flag can override this baseline. All gate decision, reviewer, signature, and evidence fields must remain blank while unresolved; site inputs remain null/`TBD`.

Passing calculations, tests, schemas, SVG generation, or wheel smoke is software consistency evidence only. It performs no physical validation, accepts no gate, designs no protective system, resolves no permit, and authorizes no actual construction or autonomous operation.


## Construction-resource handoff

`construction_resource_export` and the CLI's fifth artifact,
`construction-resources.json`, combine the exact `calculate_quantities()` result
with the exact standalone `constructionEnergy` export. The `quantityInputs`
object retains only the existing geometry, soil and waste inputs and their
synthetic provenance. `planRevision` repeats the parsed-plan SHA-256 fingerprint
from the ordered source records; runtime validation requires those records to
match the nested energy export exactly, recomputes every quantity from the
retained inputs, and rejects any quantity, energy, revision or provenance drift.

The portable envelope is
[schemas/bunker-construction-resource.schema.json](../schemas/bunker-construction-resource.schema.json),
a strict Draft 2020-12 schema with unknown-field rejection throughout its own
objects and the embedded construction-energy schema. Its fixed identity is
`BUNKER-01-CONSTRUCTION-RESOURCES`, with
`resourceScope:ONE_TIME_CONSTRUCTION_ONLY`, `status:SYNTHETIC_UNREVIEWED`, all
15 unresolved BG IDs, and false construction-authorization,
physical-validation and habitat-daily-demand flags. It adds no physical design
values, site/location fields, water or price data, maintenance scenario, or
habitat operating loads. Unknown construction energy remains `null`, not zero;
the 246 kWh value remains a modeled-only subtotal rather than total project
energy.

For a downstream consumer, copy `construction-resources.json` byte-for-byte and
record its SHA-256 digest and schema path. The producer performs no habitat
integration. Generating or validating this handoff is software consistency
evidence only and does not resolve a BG gate or authorize construction.

## Component manifest export

`component_manifest_export` — also written by the `bunker` CLI beside the
existing outputs — lists every work package and fleet entry as a component:
ID, name, `r0` revision, provenance block, and the one-time construction
energy with `null` where it is unknown, never zero. The register supplies no
failure rates, repair times or spares quantities, so this is component
identity for a future spares study, not a maintenance scenario and not a
parts list. Existing outputs are unchanged, and every export passes
`validate_component_manifest_export`. The
[component manifest schema](../schemas/bunker-component-manifest.schema.json)
describes the portable structure. The runtime validator also checks that
component IDs are unique and that the declared counts and unknown IDs match
the component rows.

For the Habitat Resource Sandbox site comparison, generate the manifest in
a scratch directory and record the digest of the exported bytes.

```sh
exchange_dir=$(mktemp -d)
PYTHONPATH=src python3 -B -m open_construction_equipment bunker \
  --output-dir "$exchange_dir"
sha256sum "$exchange_dir/component-manifest.json"
```

Transfer the manifest as an explicit input to the habitat comparison with
`--equipment-manifest` and use the recorded hex digest with
`--expect-equipment-sha256`. Copy the JSON file byte-for-byte between project
containers. The comparison records work-package and fleet coverage and
lists unknown-energy IDs with the manifest provenance. Its site operating
budgets and maintenance fixtures have their own sources.

## Multi-level synthetic variant

The opt-in multi-level variant is declared in
`examples/bunker/synthetic-bunker01-multilevel.json` and written by
`PYTHONPATH=src python3 -m open_construction_equipment bunker --multilevel`.
It is a synthetic stacked-level concept inspired by vertical-habitat fiction
(Silo). It is **not a habitable design and not construction-ready**; all
`BG-001`–`BG-015` gates remain unresolved, and site-specific geotechnical and
structural engineering, excavation protection, permits and qualified
inspections remain mandatory.

The declaration repeats the same synthetic base geometry, soil, waste and
package/fleet energy assumptions and adds only explicit synthetic circulation assumptions:
`levelCount`, a rectangular lift shaft, an egress stair, and a nullable
per-level vertical-transport energy. The shaft and stair are assumed to be
inside the external enclosure footprint. There are no opening deductions,
reinforcement estimates, stair-incline corrections, egress analysis or
structural design.

Define `N = levelCount`, `Hm = tf + Hi`, `H = N Hm + tr`, and the declared
shaft/stair values `Ls, Ws, ts` (internal length, width, wall thickness),
`wst, rfl, tst` (stair clear width, horizontal run per flight, waist thickness),
and `aland, tland` (landing area and thickness). The exported arithmetic is:

```text
Vfloor,total = N Le We tf
Vroof        = Le We tr
Vwalls,total = N (Le We Hi - Li Wi Hi)
Vshaft       = N ((Ls + 2ts)(Ws + 2ts) - Ls Ws) Hm
Vstair,flight  = N wst rfl tst
Vstair,landing = N aland tland
Vgross = Vfloor,total + Vroof + Vwalls,total + Vshaft + Vstair,flight + Vstair,landing
Vconcrete_theoretical_adjusted = Vgross (1 + wc)
```

Excavation, drainage, displacement, backfill, spoil and external waterproofing
use the same single-prism conventions as the single-level model with `H` as the
total stacked height. Per-level rows expose the floor slab, wall shell, shaft
segment, stair flight and landing volumes; only the top level carries the roof.

`verticalTransportEnergy` is a separate synthetic allowance. If
`electricEnergyPerLevel_kWh` is declared, the modeled total is
`N * electricEnergyPerLevel_kWh`; if it is `null`, both the per-level and total
values are `null` and `estimateStatus` is `UNKNOWN`, never zero. This allowance
is excluded from the `constructionEnergy` package/fleet subtotal and is not
total project energy.

The artifact is `builds/bunker01/construction-resources-multilevel.json` with
`exportId:BUNKER-01-CONSTRUCTION-RESOURCES-MULTILEVEL`, `habitable:false`,
`nonHabitable:true`, `constructionBlocked:true`, all 15 unresolved gate IDs, a fourth
`MULTILEVEL_DECLARATION` source fingerprint, and the same package/fleet
`constructionEnergy` payload bound to the multilevel plan source. The
multilevel export binds both its base plan and its
declaration to `synthetic-bunker01-multilevel.json`, so the nested energy
source path is that input; the single-level export remains bound to
`synthetic-bunker01.json`. The default single-level path is unchanged and its
five artifacts remain byte-identical.

`schemas/bunker-construction-resource.schema.json` is extended with
backward-compatible optional fields: `levelCount`, `habitable`,
`nonHabitable`, `constructionBlocked`, `quantityInputs.multilevel`, `quantities.multilevel`,
optional circulation concrete fields, and `verticalTransportEnergy`; its
`exportId`/`exportType` accept both variants and `sources` may carry the fourth
declaration record. Existing single-level exports still validate.

## Robot and humanoid task-interface register

`projects/bunker01/construction/robot-interface-register.csv` maps each work
package `BW-001`–`BW-022` to a candidate operator role (`human`,
`wheeled-concept`, `tracked-concept`, or `humanoid-concept`) and autonomy class
(`manual`, `teleop-concept`, or `supervised-sim-concept`). Every row remains
`concept` or `TBD`, and the referenced human gates remain `UNRESOLVED`. The
register contains no coordinates, addresses or site identifiers.

Humanoid rows are digital concepts for future research/construction operations
such as inspection carry, tool handoff and valve operation in confined spaces.
They make no capability, fabrication, safety or autonomy claims. The register is
a planning cross-reference, not a robot specification, task allocation,
procurement list or authorization.

Link-only cross-references: the sibling
[`uniStemCourseSimulators`](https://github.com/dylanstechmann/uniStemCourseSimulators)
robotics course (a later wave adds the lesson), and the sibling
[`machine-cad-agent` Pocket Pal](https://dylanstechmann.github.io/machine-cad-agent/)
digital humanoid concept. No text, CAD or data is copied.

## Comparing an archived package schedule

An aerial survey or equipment-handoff exercise may carry only a few packages.
Use the checkout's work breakdown to inspect which direct prerequisites the
excerpt covers. From the OCE checkout, run

```sh
PYTHONPATH=src python3 -m open_construction_equipment compare-bunker-schedule /path/to/result.json
```

The JSON report lists missing and extra packages. For packages present in both
inputs it lists each missing or extra prerequisite. The two SHA-256 digests
cover package IDs and sorted direct prerequisites using compact sorted-key JSON,
the same representation used in the aerial workload study. The exit code is 0
for identical graphs, 1 for differences, and 2 for malformed input. Gate
review and construction authorization remain separate from this comparison.

## Recurring outdoor operating-equipment handoff (`operating-handoff`)

The opt-in `oce operating-handoff` command exports a machine-readable JSON artifact
(`schema: "open-construction-equipment/operating-handoff/1"`,
`schemas/operating-handoff.schema.json`) modeling synthetic recurring outdoor dry-yard,
agricultural-support, and utility-corridor duty cycles for `OCE-CTL-01` (`BF-001`) from
`examples/operations/synthetic-operating-handoff.json` (`schemas/operating-handoff-input.schema.json`).

- **Strict ledger separation**: `operating_energy_ledger` tracks recurring operating
  kW/duration/kWh and charging-window assumptions separately from one-time `BUNKER-01`
  construction energy (`one_time_construction_energy_included: false`,
  `construction_energy_ledger_mutated: false`). Default `oce bunker` outputs and
  `component-manifest.json` bytes are untouched.
- **Manifest pin and mismatch rejection**: `component_manifest_pin.sha256` records the
  exact SHA-256 of canonical `component-manifest.json` (or a validated manifest passed with
  `--manifest`). When `--manifest` is supplied, its SHA-256 is cross-checked against the
  canonical manifest computed from the same `--bunker-input`/`--work-breakdown`/
  `--quality-gates`/`--fleet-register` revision; a mismatch rejects the command before any
  output is written instead of silently pinning a stale or mismatched revision.
- **Fail-closed work-package linkage**: a task cycle may optionally declare `workPackageId`,
  a `BW-###` identity from the canonical work-breakdown register. The linkage is an identity
  cross-reference only: it adds no one-time construction energy to the recurring ledger and
  never alters the component-manifest pin. A declared package absent from the register — or a
  declared package that cannot be checked because no register was supplied — rejects the
  whole build with a clear error instead of emitting a partial ledger or a silent
  zero-energy row.
- **Synthetic & non-operational boundaries**: every task cycle carries
  `data_classification: "synthetic_assumption"` and `measured_loader_performance: false`;
  `construction_authorized`, `physical_operation_authorized`, and
  `physical_validation_performed` remain `false`.
- **Fail-closed privacy boundary**: inputs and outputs accept only `anonymousSiteLabel` /
  `anonymous_site_label` and reuse recursive privacy validation rejecting GPS coordinates,
  latitude/longitude, geohashes, street addresses, and APN/assessor/parcel/deed/tax fields.

```sh
PYTHONPATH=src python3 -m open_construction_equipment operating-handoff --json
```

## Robot and humanoid work-package interface export (`robot-interfaces`)

The opt-in `oce robot-interfaces` command reads the canonical
`projects/bunker01/construction/robot-interface-register.csv`, `work-breakdown.csv`, and
`quality-gates.csv` registers without modifying them and exports a deterministic summary
(`schema: "open-construction-equipment/robot-interfaces/1"`,
`schemas/robot-interfaces.schema.json`).

- **Integrity pins**: `source_csv_pins` records exact SHA-256 digests and row counts for
  all three source CSVs.
- **Role grouping and humanoid extraction**: `by_role_class` groups all 22 work packages
  by `role_class`, and `humanoid_work_packages` explicitly extracts the three
  `humanoid-concept` entries (`RI-015`/`BW-015`, `RI-019`/`BW-019`, `RI-020`/`BW-020`)
  with work-package titles, prerequisite `BW-*` IDs, `autonomy_class`,
  `evidence_status: "concept"`, and linked `BG-*` human gates.
- **Non-release & gate boundaries**: `manufacturing_release: false`,
  `construction_authorized: false`, `physical_validation_performed: false`,
  `human_gates_resolved: 0`, and `all_human_gates_unresolved: true` are enforced fail-closed.

```sh
PYTHONPATH=src python3 -m open_construction_equipment robot-interfaces --json
```


## Gate-evidence ledger (`bunker --gate-evidence-ledger`)

The opt-in `oce bunker --gate-evidence-ledger` flag writes an additional
`builds/bunker01/gate-evidence-ledger.json`
(`schema: "open-construction-equipment/bunker-gate-evidence-ledger/1"`,
[schemas/bunker-gate-evidence-ledger.schema.json](../schemas/bunker-gate-evidence-ledger.schema.json))
beside the five default artifacts. It is a read-only projection of
`projects/bunker01/construction/quality-gates.csv`:

- **One row per BG-001–BG-015 gate** restating the gate name, required evidence,
  related `BW-*` work packages, and acceptance authority, plus
  `status: "UNRESOLVED"`, `acceptance_performed: false`,
  `construction_authorized: false`, and null decision/reviewer/signature/
  evidence-reference fields. `human_gates_resolved` remains `0` and
  `all_human_gates_unresolved` remains `true`.
- **Fail-closed**: a source gate that claims resolution, a gate with a non-blank
  decision field, or a related package absent from the work-breakdown register
  rejects the whole command before any output is written; the ledger records no
  evidence completion, human acceptance, or construction authorization.
- **Pinned and deterministic**: `source_csv_pin` records the exact SHA-256 digest
  and row count of the quality-gates CSV. The default five artifacts
  (`result.json`, `schedule.svg`, `construction-energy.json`,
  `component-manifest.json`, `construction-resources.json`) remain
  byte-identical whether or not the flag is passed, and `--multilevel` is
  unaffected.

```sh
PYTHONPATH=src python3 -m open_construction_equipment bunker --gate-evidence-ledger --json
```


## Multi-day recurring operating ledger (`operating-cycles`)

The opt-in `oce operating-cycles` command repeats the synthetic `operating-handoff`
day cycle over a bounded window of consecutive days (`--days`, 1-30; default 7) and
writes deterministic `builds/operating-cycles/result.json`
(`schema: "open-construction-equipment/operating-cycles/1"`,
`schemas/operating-cycles.schema.json`). It reuses the existing
`examples/operations/synthetic-operating-handoff.json` input
(`schemas/operating-handoff-input.schema.json`) without adding a new input document.

- **Bounded multi-day repetition**: `daily_operating_ledger` carries one row per modeled
  day with the recurring delivered kWh, operating hours, charger input, and running
  cumulative kWh; `work_package_recurring_totals` aggregates each synthetic task cycle
  across the whole window.
- **Strict ledger separation**: `cumulative_operating_energy` keeps recurring operating
  energy strictly separate from one-time `BUNKER-01` construction energy
  (`one_time_construction_energy_included: false`,
  `construction_energy_ledger_mutated: false`); default `oce bunker` outputs and
  `component-manifest.json` bytes are untouched.
- **Gate rollup**: `human_gate_rollup` shows all 15 `BG-*` human gates remain
  `UNRESOLVED` across every modeled day; a resolved gate in the supplied
  `quality-gates.csv` fails the command closed.
- **Manifest pin and mismatch rejection**: `component_manifest_pin.sha256` records the
  exact SHA-256 of canonical `component-manifest.json` (or a validated manifest passed with
  `--manifest`). When `--manifest` is supplied, its SHA-256 is cross-checked against the
  canonical manifest computed from the same `--bunker-input`/`--work-breakdown`/
  `--quality-gates`/`--fleet-register` revision; a mismatch rejects the command before any
  output is written instead of silently pinning a stale or mismatched revision.
- **Fail-closed work-package linkage**: a task cycle may optionally declare `workPackageId`,
  a `BW-###` identity from the canonical work-breakdown register. The linkage is an identity
  cross-reference only: it adds no one-time construction energy to the recurring ledger and
  never alters the component-manifest pin. A declared package absent from the register — or a
  declared package that cannot be checked because no register was supplied — rejects the
  whole build with a clear error instead of emitting a partial ledger or a silent
  zero-energy row.
- **Synthetic & non-operational boundaries**: all values remain `synthetic_assumption`;
  `construction_authorized`, `physical_operation_authorized`, and
  `physical_validation_performed` remain `false`; the fail-closed privacy boundary
  rejects GPS coordinates, latitude/longitude, geohashes, street addresses, and
  APN/assessor/parcel/deed/tax fields.

```sh
PYTHONPATH=src python3 -m open_construction_equipment operating-cycles --days 7 --json
```

### Cross-project vocabulary note (documentation only)

The `agriculture_support` cycle `raised_bed_supply_staging` in the synthetic
operating-handoff example shares its role vocabulary with the sibling
[rural-florida-agriculture](https://github.com/dylanstechmann/rural-florida-agriculture)
farm yard-task schedule: farm `yard-schedule` tasks tag the OCE-CTL-01 loader work as
`role_class: "tracked-concept"` with `component_id: "BF-001"` and the pocket-pal tote
handoff as `role_class: "humanoid-concept"` — the same role-class vocabulary used by
`projects/bunker01/construction/robot-interface-register.csv` (`human`,
`wheeled-concept`, `tracked-concept`, `humanoid-concept`). This note is documentation
only: there is no code dependency, no ledger join and no summed energy between the two
repositories; each project keeps its own synthetic, non-operational ledgers. The farm
repository's above-ground yard-energy documentation remains the authoritative
description of its own yard-task model; no text or data is copied.

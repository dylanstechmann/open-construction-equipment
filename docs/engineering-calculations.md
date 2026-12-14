<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Engineering calculations

## Current scope and evidence boundary

The repository contains ten executable engineering-arithmetic slices under `oce analyze --case` (nine for `OCE-CTL-01` — five Phase 2 baseline slices plus four analytical TBD sizing screens — and `--case mpg001` aliasing standalone `oce mpg-analyze` for `OCE-MPG-01`), plus five Tier A ACMS hardware package SI screens under `oce acms-hardware`:

- **`lc001` / `AN-LC-001A`** (default): static longitudinal load-moment calculation using three synthetic point masses and two ideal level supports ([AN-LC-001A](../hardware/ctl01/analysis/AN-LC-001A-static-longitudinal.md), partial unreviewed screen linked to `LC-001`).
- **`lc002` / `AN-LC-002A`**: forward braking and dynamic longitudinal load-transfer screen separating supplied deceleration kinematics from the adhesion-limited deceleration bound ([AN-LC-002A](../hardware/ctl01/analysis/AN-LC-002A-forward-braking.md), partial unreviewed screen linked to `LC-002`).
- **`lc003` / `AN-LC-003A`**: cross-slope combined tip-margin and single-drive asymmetric traction-fault screen with signed faulted-track force and explicit exclusion of skid-steer scrub resistance ([AN-LC-003A](../hardware/ctl01/analysis/AN-LC-003A-cross-slope-traction-fault.md), partial unreviewed screen linked to `LC-003`).
- **`hydraulic` / `AN-HYD-001A`**: hydraulic concept power, single-pass volumetric-efficiency flow, cylinder force/speed envelope, and separated electric-motor vs hydraulic-oil thermal screen ([AN-HYD-001A](../hardware/ctl01/analysis/AN-HYD-001A-hydraulic-power-thermal.md), partial unreviewed hydraulic screen linked to `LC-004`, with no lift-arm structural FEA).
- **`electrical-thermal` / `AN-ELC-001A`**: 96 V / 30 kWh LFP electrical-thermal screen using the lower stable physical quadratic root for pack current, exact finite-fraction precharge resistor energy, guarded bleed discharge time (`V_safe >= V_init -> 0.0 s`), and adiabatic $I^2R$ rise with `protectionSettingsStatus: "TBD"` ([AN-ELC-001A](../hardware/ctl01/analysis/AN-ELC-001A-electrical-thermal.md)).
- **`mpg001` / `AN-MPG-001A` v2** (also runnable as standalone `oce mpg-analyze`): `OCE-MPG-01` miniature automated parking garage structural, 5-way lift-drive comparison (2:1 chain-over-sheave hydraulic baseline, 1:1 direct-acting hydraulic, ANSI-80 roller-chain hoist, wire-rope winch, self-locking trapezoidal screw jack), AISC E3 inelastic column buckling, 3-bay shared-HPU interlock/thermal screen, horizontal shuttle & UHMWPE `PV` tribology, pallet/header `L/360` deflection, `LC-MPG-007` drop-latch arrest, `LC-MPG-008` foundation bearing/overturning, and 1/10/100-unit shop-floor amortization ([AN-MPG-001A](../hardware/mpg01/analysis/AN-MPG-001A-mechanics-hydraulics-chain.md)).
- **`brk001` / `AN-BRK-001A`**, **`str001` / `AN-STR-001A`**, **`hyd002` / `AN-HYD-002A`**, and **`thm001` / `AN-THM-001A`**: four deterministic `OCE-CTL-01` analytical TBD sizing screens closing the sizing gap for `DI-BRK-001`, `DI-STR-001` (+ `DI-FST-001`), `DI-HYD-002` + `DI-HYD-003`, and `DI-THM-001` (`candidateDesignInputStatus: PROPOSED_UNREVIEWED_CANDIDATE_TBD_UNRELEASED`) while keeping all 10 physical-release rows in `hardware/ctl01/design-inputs.json` `TBD`.
- **`oce acms-hardware` (`AN-APR-001A`, `AN-ABT-001A`, `AN-ACR-001A`, `AN-AM2-001A`, `AN-ARA-001A`)**: deterministic SI mechanics/kinematics/safety screens across the 5 Tier A ACMS 12-file hardware packages under `hardware/acms-*/` (`--machine {all,printer01,batcher01,carrier01,crawler-m2,rail-arm01}`).

Every slice is partial, agent-authored, and **UNREVIEWED**; acceptance is **NOT_ASSESSED**, no physical validation was performed, and all entries in [load-case-register.csv](../hardware/ctl01/mechanical/load-case-register.csv) remain **TBD**.

These calculations are not stability ratings, rated operating capacity calculations, operational pass/fail decisions, structural verifications, protection settings, or fabrication releases. They neither close a hazard nor promote the project out of Phase 0. Existing numeric design targets remain unvalidated concept inputs.

## Run and reproduce

From a source checkout:

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze \
  --input examples/analysis/synthetic-lc001.json \
  --output-dir builds/analysis/lc001 --json
```

The `--case`, `--input`, and `--output-dir` options have case-specific working defaults (`--case` defaults to `lc001` with unchanged byte-exact output):

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze
PYTHONPATH=src python3 -m open_construction_equipment analyze --case lc002 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case lc003 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case hydraulic --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case electrical-thermal --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case mpg001 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case brk001 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case str001 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case hyd002 --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case thm001 --json
PYTHONPATH=src python3 -m open_construction_equipment mpg-analyze --json
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine all --json
```

Passing an input file that does not match the selected `--case` fails closed with exit `2`. After a non-editable wheel installation, all ten `oce analyze --case` modes, `oce mpg-analyze`, and `oce acms-hardware` use bundled synthetic SI examples and work outside the source checkout. Outputs go under ignored `builds/analysis/<case>/result.json`, and `--json` stdout matches the written `result.json` byte-for-byte.

The result includes the full normalized input and its SHA-256 hash, `acceptanceStatus: NOT_ASSESSED`, `reviewStatus: UNREVIEWED`, `physicalValidationPerformed: false`, exclusions, and limitations. Deterministic JSON is emitted with sorted keys and no timestamps. The unified check runs it twice and compares output bytes.

Malformed input produces a controlled error and no traceback. Inputs use explicit SI values with no silent unit conversion; duplicate JSON keys, booleans as numbers, non-finite numbers, negative masses, non-positive bare-machine mass, unordered supports, missing provenance, and unknown trace IDs are rejected.

## Validation and optional schema tooling

[`schemas/engineering-analysis.schema.json`](../schemas/engineering-analysis.schema.json) plus the sixteen strict Draft 2020-12 CTL-01 input/result schemas (`schemas/analysis-{lc002,lc003,hyd001,elc001,brk001,str001,hyd002,thm001}-{input,result}.schema.json`), `schemas/mpg-mechanics-{input,result}.schema.json`, and `schemas/acms-hardware-analysis-{input,result}.schema.json` cover interchange for all ten `oce analyze --case` modes, `oce mpg-analyze`, and `oce acms-hardware`. They describe status fields, exact stable analysis/trace IDs, SI units, and per-value synthetic provenance. Runtime loading and all calculations use only the Python standard library; **a JSON Schema package is optional and is not a runtime or test dependency**. The loaders additionally enforce cross-field physical bounds (such as `frontX_m > rearX_m`, `overallEfficiency <= volumetricEfficiency`, `coolingAirDeltaT_K < min_approach`, and resistive power-transfer ceilings).

If `jsonschema` is already available, the example and schema can be checked without changing runtime dependencies:

```sh
python3 - <<'PY'
import json
from pathlib import Path
from jsonschema import Draft202012Validator
schema = json.loads(Path('schemas/engineering-analysis.schema.json').read_text())
data = json.loads(Path('examples/analysis/synthetic-lc001.json').read_text())
Draft202012Validator.check_schema(schema)
Draft202012Validator(schema).validate(data)
print('engineering-analysis schema and example: valid')
PY
```

`oce validate` strictly loads and evaluates all fifteen synthetic analysis inputs under `examples/analysis/` as part of generic JSON and semantic counts (`analysisInputsChecked` and `analysisTraceIdsChecked` remain isolated to `AN-LC-001A`; four isolated unit counters and `extendedAnalysisTraceIdsChecked` cover `AN-LC-002A`, `AN-LC-003A`, `AN-HYD-001A`, and `AN-ELC-001A`; `ctl01TbdSizingChecked: 4` covers `AN-BRK-001A`, `AN-STR-001A`, `AN-HYD-002A`, and `AN-THM-001A`; `mpgMechanicsChecked: 1` covers `AN-MPG-001A`; `acmsHardwareAnalysesChecked: 5` covers all five Tier A ACMS SI analyzers; and `acmsHardwarePackagesChecked: 5` verifies all five 12-file `hardware/acms-*/` packages in source checkouts). In a source checkout it additionally resolves every trace ID against the canonical design-input, load-case, hazard, safety-requirement, and interface records and confirms `LC-001`–`LC-010` statuses remain `TBD`. Package-resource validation checks the bundled inputs without claiming those absent source documents were reviewed.

For the default `AN-LC-001A` (`--case lc001`) synthetic example, the main numeric results are:

| Quantity | Result |
|---|---:|
| Total mass | 2020 kg |
| Combined CG / resultant x | 0.144059405940594 m |
| Signed load moment about front support | -12993.81125 N·m |
| Signed load moment about rear support | 20682.22485 N·m |
| Minimum signed static moment margin | 12993.81125 N·m |
| Forward zero-front-margin payload boundary at x = 1.55 m | 1946.66666666667 kg |

These are outputs of hypothetical input geometry. They are not actual OCE-CTL-01 mass properties or limits, and the boundary is not a capacity result. See the nine worked analysis documents under `hardware/ctl01/analysis/` (`AN-LC-001A`, `AN-LC-002A`, `AN-LC-003A`, `AN-HYD-001A`, `AN-ELC-001A`, `AN-BRK-001A`, `AN-STR-001A`, `AN-HYD-002A`, and `AN-THM-001A`), `hardware/mpg01/analysis/AN-MPG-001A-mechanics-hydraulics-chain.md`, and the five `hardware/acms-*/analysis/AN-*-001A-*.md` specifications for full equations, worked numeric results, boundary conditions, and all exclusions.

Software consistency checks do not establish physical correctness. Later calculations need independent hand review, source-controlled inputs with traceable provenance, documented uncertainty and acceptance criteria, and signed responsible engineering review before any physical use.

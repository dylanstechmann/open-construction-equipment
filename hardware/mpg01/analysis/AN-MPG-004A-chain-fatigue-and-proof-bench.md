<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-004A - OCE-MPG-01 ANSI #80 roller-chain fatigue (`DI-MPG-CHN-001`) & `LC-MPG-007` / `IF-MPG-HYD-001` proof bench

**Status:** agent-authored, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Fabrication release:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## 1. Scope and equations

`src/open_construction_equipment/mpg_bench.py` (`oce mpg-bench`) reads `examples/analysis/synthetic-mpg001.json` and a bench run-record JSON (defaulting to the synthetic analyzer self-test fixture `examples/mpg01/synthetic-bench-runs.json`, explicitly stamped `SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE`). It derives vehicle/pallet mass (`2,580 kg`), ANSI #80 UTS (`85,000 N`), shuttle peak pull (`3,681.14 N`), pawl shear-yield strength (`450 MPa`), passive-spring lock time (`41.25 ms`), CBV cracking pressure (`6.21 MPa`), and hose-burst descent ceiling (`0.028 m/s`) directly from `AN-MPG-001A` and `AN-MPG-003A`:

1. **ANSI #80 (`ISO 16A`) roller-chain cyclic fatigue, sprocket wear & tensioner screen (`DI-MPG-CHN-001`, `SR-MPG-012`):**
   - Pitch $p = 25.40\ \text{mm}$, roller diameter $d_r = 15.88\ \text{mm}$, pin diameter $d_p = 7.92\ \text{mm}$, bushing length $L_b = 23.80\ \text{mm}$ (projected bearing area $A_{\text{proj}} = 188.496\ \text{mm}^2$), nominal linear mass $m_{\text{lin}} = 2.60\ \text{kg/m}$.
   - **Sprocket chordal action:** $Z = 20$ nominal pitch radius $R_p = p / (2\sin(\pi/Z)) = 0.081184\ \text{m}$ gives $1.231\%$ chordal speed variation (vs. $2.185\%$ at $Z = 15$; minimum recommended $Z \ge 19$).
   - **Vertical 2:1 lift chain (`BOM-MPG-LFT-001`):** Static tension $12,650.58\ \text{N}$ (SF `6.72`), peak dynamic-eccentric tension $18,747.64\ \text{N}$ (SF `4.53`, pin-bushing bearing pressure `99.46 MPa`, `PV = 8.454 MPa*m/s`), idling preload `450.0 N`. Under the synthetic Goodman-adjusted Basquin link-plate screen ($F_{ae} = 0.14\,F_{\text{UTS}} = 11,900\ \text{N}$ at $N_{\text{ref}} = 10^7$, $b = 3.5$), $F_{\text{eq}} = 10,313.49\ \text{N}$ yields $1.65 \times 10^7$ cycles (`288.8x` above the `57,143`-cycle / `7.83 yr` 2.0% pitch-elongation wear limit) - **pitch-elongation wear governs retirement**.
   - **Horizontal shuttle loop (`BOM-MPG-SHT-001`):** Closed tensioned loop with slack-side screw-tensioner preload `1,200.0 N` + `AN-MPG-001A` UHMWPE pallet pull `3,681.14 N` = `4,881.14 N` tight-side tension (SF `17.41`). Catenary sag across the `2.60 m` span is `17.95 mm <= 39.00 mm` (`1.5%` ceiling); wear elongation governs by $> 10^5\times$.
   - **10-pitch GO/NO-GO wear gauge & slack-chain switch (`SR-MPG-012`):** Nominal 10-pitch span `254.00 mm`, `1.5%` planning warning `257.81 mm`, `2.0%` mandatory NO-GO retirement `259.08 mm` (`1.0%` margin below `3.0%` pitch-climb onset). Spring-loaded idler slack switch trips at `<= 150 N` tension or `>= 12.0 mm` travel with `<= 25.0 ms` total safety-relay latch latency.
2. **Instrumented `LC-MPG-007` drop-latch & `IF-MPG-HYD-001` CBV / hose-burst proof bench:**
   - **Test frame:** Twin `HSS 180 x 180 x 9.5 mm` columns ($H = 2.60\ \text{m}$, yield SF `23.64`, Euler SF `105.84` at `25 mm` over-drop arrest load `86,872.2 N/pawl`), `150 kN` arrest load cell (exceeding Gate 2's `129.8 kN` pawl shear-yield ceiling), `>= 1000 Hz` DAQ, `+/- 0.05 mm` LVDT, `40 MPa` pressure transducer, high-speed optical pawl gate, `<= 15 ms` hose-burst quick-dump solenoid, and `>= 60.5 L` (`110%`) secondary drip pan.
   - **3-Phase, 37-Run Matrix:**
     - **Phase 1 (`DROP_LATCH_L9`, 27 runs):** Orthogonal `L9(3^4)` x 3 replicates across payload `(380, 1480, 2580) kg`, drop air gap `(15.0, 20.0, 25.0) mm` ($t_{\text{drop}} = 55.31 / 63.87 / 71.40\ \text{ms}$), ambient grease temp `(-10, 20, 50) C` (quantifying cold-grease drag), and eccentricity `(1.00, 1.08, 1.15)`.
     - **Phase 2 (`HYD_CBV_BURST`, 6 runs):** 2 static zero-creep holds (`1.0x` at `20 C`, `1.25x` proof at `60 C`) + 4 simulated main-hose burst quick-dump runs at operational `15.0 mm` clearance.
     - **Phase 3 (`CHAIN_SLACK_GAUGE`, 4 runs):** Intentional slack-chain fault injection + 10-pitch gauge metrology at calibrated `0.0%`, `1.0%`, `1.5%`, and `2.05%` (NO-GO) chain samples.
   - **7 Deterministic Acceptance Gates (`PASS` / `FAIL` / `INSUFFICIENT`):**
     1. `pawlLockBeforeGravityDrop`: `pawlFullLockTime_ms < t_drop(gap)` and positive engaged switch confirmed across all 27 Phase-1 runs.
     2. `latchArrestLoadAndYieldMargin`: peak arrest load `<= 129,825.0 N/pawl` (`SF >= 2.0` on `450 MPa` 4140 shear yield derived from `AN-MPG-001A`) and permanent set `<= 0.10 mm`.
     3. `cbvZeroCreepHolding`: creep `<= 0.50 mm/h` and relief cracking within `+/- 5%` of `6.21 MPa`.
     4. `hoseBurstBoundedDescent`: descent `<= 0.028 m/s`, arrest drop `<= 15.0 mm`, spill `<= 50.0 mL`.
     5. `slackChainFaultLatchLatency`: switch + relay latch `<= 25.0 ms` and `safetyRelayLatched == true`.
     6. `chainPitchElongationGauge`: `<= 0.10 mm` gauge error vs. calibrated artifact and exact NO-GO flagging at `>= 2.0%`.
     7. `zeroUncommandedRestart`: `autoRestartBlocked == true` and `nonZeroResetBlocked == true` across all 35 fault-triggering runs (`SR-MPG-004`).
3. **Deterministic pure-ASCII SVG drawing (`CERN-OHL-S-2.0`):**
   - `DWG-MPG-04-proof-bench-and-chain-gauge.svg`

## 2. Reproduction

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-bench \
  --output-dir builds/analysis/mpg-bench --json
```

Open `builds/analysis/mpg-bench/report.html` in a browser. Each mark in a gate row represents one required run for that gate. Expand a gate to compare readings with the criteria, search for a run ID such as `HYD-H6`, or select **Issues only** to see missing runs and failed comparisons. The filters leave the original totals intact. The report includes the drawing and works offline. Reading tables and the drawing remain available with JavaScript disabled.

The default [synthetic fixture](../../../examples/mpg01/synthetic-bench-runs.json) exercises 37 runs and 210 comparisons. Its seven passing gates only describe the analyzer self-test. The mechanics and record digests identify the inputs. Reordering the runs changes the record digest but preserves diagnostic order.

### Interpreting partial results

For each gate, `result.json` contains `recordAnalysis.gateStatus` and `recordAnalysis.gateDiagnostics` keyed by gate name. Each diagnostic lists required and supplied counts, missing and failed run IDs, and each comparison with its observed value, operator, limit, unit and outcome. Boolean checks use a null unit. The `betweenInclusive` operator includes both endpoints. Gate 1 compares the unrounded lock time with the calculated free-drop time.

- `FAIL` means at least one supplied reading violated a criterion. The same gate can also have missing runs.
- `INSUFFICIENT` means the gate has no observed failure and at least one required run is missing.
- `PASS` requires complete coverage of that gate and no failed readings.

For example, omitting static hold `HYD-H1` affects only the holding gate. Omitting burst run `HYD-H5` also leaves a gap in the restart check. If another burst run fails a descent criterion, the descent gate shows `FAIL` and still lists `HYD-H5` as missing.

The seven gates assess the supplied records only. The separate `chainFatigueAndWear` screen compares fatigue and wear life for each chain and checks shuttle sag. Changing mechanics inputs can change these calculations without changing any gate outcome. The run matrix remains fixed.

Use `--records PATH` to analyze a file matching the [input schema](../../../schemas/mpg-bench-input.schema.json). The default command exits with 0 after writing a valid report, including partial results. With `--require-pass`, a failed or insufficient gate returns 1 **after** the reports are written. Invalid inputs and output errors return 2. With `--json`, standard output matches `result.json`. See the [result schema](../../../schemas/mpg-bench-result.schema.json).

## 3. Exclusions

Excludes certified ANSI/ASME B29.1 vendor chain fatigue curves, physical drop-arrest bench testing and NDT inspection, physical counterbalance-valve spool testing, functional-safety PL/SIL certification, and commercial distribution. `DI-MPG-CHN-001` remains `status: "TBD"` in `hardware/mpg01/design-inputs.json` pending qualified review and physical bench evidence.

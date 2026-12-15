<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# RIG2 test protocol (concept)

Concept-only campaign plan for the Rig 2 bench coupon die. It is not a qualified test procedure. Run it only on equipment and with personnel qualified for a `100 t` hydraulic press, and only after a local safety review of the hazard register.

## 0. Preparation

1. Characterize each soil: grading, Atterberg limits, true density, optimum moisture content by a recognized method. Record the OMC used as `omc_pct` in the matrix.
2. Fabricate the die per `design-inputs.json`. Measure the as-built cavity side with a calibrated gauge at four heights and record it as `cavity_side_mm` for every record.
3. Calibrate load cell, stroke transducer and scale. Record calibration dates; stale calibration voids the run.

## 1. Per-coupon cycle

1. Dry-mix soil and binder to the run's `stabilizer_pct`, then add water to `omc_pct + moisture_delta_pct`. Seal and rest the batch for a fixed time.
2. Weigh the charge to `7.425 kg` (+/-1.5%). Fill the die and level to `195 mm` (+/-2 mm). The sequencer refuses to start outside these tolerances.
3. Lubricate the walls identically every cycle.
4. Close the guard. Start the cycle: `2 MPa/s` ramp to the run pressure, hold the run dwell, unload.
5. Eject with the ejector stroke. Record peak ejection force and green strength (handheld penetrometer or a sacrificial coupon crushed immediately).
6. Measure mass, both side lengths and height within `10 min` of ejection; record `side_a_mm`, `side_b_mm`, `height_mm`.
7. Log `peak_force_kN` and `stroke_mm` from the press instrumentation.

## 2. Curing and testing

1. Cure `28` days under a fixed humidity and temperature schedule, covered, with identical conditions for every coupon.
2. Compression-test five replicates per run to failure at a standard loading rate, capping or grinding faces flat. Record `strength_28d_MPa`.
3. Reserve extra coupons per promising run for saturated strength and freeze-thaw retention. Those results are reported alongside the gates but are not yet a scripted gate.

## 3. Analysis

1. Fill `protocol/run-record-template.csv` (one row per coupon, exact header order).
2. Run `oce acms-v2 --rig2 --rig2-data <file> --json`.
3. Read, per soil: which runs pass all five gates, Heckel fit and yield pressure, main effects of each factor on strength, and the dimension scatter versus moisture offset.
4. Record the result as evidence of grade C or D only until independently reviewed.

## 4. Decisions the data should drive

- Whether a moisture window exists in which three-sigma side scatter falls under `0.04%`. If not, the dimension fix must be per-batch compensation or an adjustable wall rather than process control alone.
- Whether `20 MPa` is needed or a lower pressure with more binder meets the strength gate (lower pressure shrinks the full-scale press frame).
- Whether `15 s` dwell buys enough density or springback reduction to justify cycle time at full scale.

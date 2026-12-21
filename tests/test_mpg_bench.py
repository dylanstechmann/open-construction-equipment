# SPDX-License-Identifier: Apache-2.0
"""Deterministic tests for AN-MPG-004A roller-chain fatigue and LC-MPG-007/IF-MPG-HYD-001 proof bench."""

from __future__ import annotations

import base64
import copy
import dataclasses
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.engineering import STANDARD_GRAVITY_MPS2
from open_construction_equipment.mpg_bench import (
    MPG_BENCH_ANALYSIS_ID,
    MPG_BENCH_DRAWING_FILE,
    MPG_BENCH_GATE_NAMES,
    MPG_BENCH_RECORDS_REL,
    MPG_BENCH_SYNTHETIC_PROVENANCE,
    analyze_mpg_bench_records,
    build_mpg_bench_test_matrix,
    calculate_chain_fatigue_screen,
    calculate_mpg_bench,
    export_mpg_bench,
    load_mpg_bench_records,
    mpg_bench_result_json,
    parse_mpg_bench_records,
    render_mpg_bench_drawing,
    solve_mpg_bench_mechanics,
)
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input

REPO_ROOT = Path(__file__).resolve().parents[1]


def _raw_bench_runs() -> dict:
    return json.loads((REPO_ROOT / MPG_BENCH_RECORDS_REL).read_text(encoding="utf-8"))


class TestMpgBench(unittest.TestCase):
    def setUp(self) -> None:
        self.model = load_mpg_mechanics_input(REPO_ROOT / MPG_INPUT_REL)
        self.records = load_mpg_bench_records(REPO_ROOT / MPG_BENCH_RECORDS_REL)

    def test_chain_fatigue_and_wear_gauge_physics(self) -> None:
        chain = calculate_chain_fatigue_screen(self.model)
        self.assertEqual(chain["traceId"], "DI-MPG-CHN-001")
        self.assertEqual(chain["chainDesignation"], "ANSI #80 (ISO 16A) single-strand roller chain")

        vert = chain["verticalLiftChain"]
        self.assertAlmostEqual(vert["staticTensionPerChain_N"], 12650.58, places=1)
        self.assertAlmostEqual(vert["peakDynamicEccentricTension_N"], 18747.64, places=1)
        self.assertAlmostEqual(vert["staticSafetyFactor"], 6.72, places=2)
        self.assertAlmostEqual(vert["peakDynamicEccentricSafetyFactor"], 4.53, places=2)
        self.assertEqual(vert["governingRetirementMode"], "WEAR_ELONGATION_GOVERNS")
        self.assertGreater(vert["fatigueToWearLifeRatio"], 10.0)
        self.assertAlmostEqual(vert["wearRetirementLife_yr"], 7.83, places=2)

        # Horizontal shuttle uses AN-MPG-001A peakDriveForce_N (3681.14 N) + 1200 N loop preload
        shut = chain["horizontalShuttleChain"]
        self.assertAlmostEqual(shut["tensionerPreload_N"], 1200.0, places=1)
        self.assertAlmostEqual(shut["palletPullForce_N"], 3681.14, places=1)
        self.assertAlmostEqual(shut["tightSidePeakTension_N"], 4881.14, places=1)
        self.assertTrue(shut["withinCatenarySagLimit"])
        self.assertLess(shut["catenarySag_mm"], 39.0)
        self.assertEqual(shut["governingRetirementMode"], "WEAR_ELONGATION_GOVERNS")

        # Sprocket chordal variation Z=20 vs Z=15 sensitivity
        spr = chain["sprocketAndChordalAction"]
        self.assertEqual(spr["nominalToothCount"], 20)
        self.assertAlmostEqual(spr["nominalChordalSpeedVariation_pct"], 1.231, places=2)
        self.assertEqual(spr["comparisonToothCount"], 15)
        self.assertAlmostEqual(spr["comparisonChordalSpeedVariation_pct"], 2.185, places=2)
        self.assertLess(spr["nominalChordalSpeedVariation_pct"], spr["comparisonChordalSpeedVariation_pct"])

        # 10-pitch wear gauge and slack-chain switch criteria
        gauge = chain["wearGaugeAndSlackSwitch"]
        self.assertAlmostEqual(gauge["nominalTenPitchLength_mm"], 254.0, places=2)
        self.assertAlmostEqual(gauge["warningTenPitchLength_mm"], 257.81, places=2)
        self.assertAlmostEqual(gauge["retireTenPitchLength_mm"], 259.08, places=2)
        self.assertAlmostEqual(gauge["maxSlackFaultLatchLatency_ms"], 25.0, places=1)

    def test_bench_mechanics_derives_live_from_model_and_detail(self) -> None:
        bench = solve_mpg_bench_mechanics(self.model)
        # Canonical 450 MPa latch pawl yield -> SF>=2.0 ceiling = 0.5 * 0.577 * 450e6 * 0.001 = 129,825.0 N
        self.assertAlmostEqual(bench["pawlShearYieldCeilingSF2_N"], 129825.0, places=1)
        self.assertAlmostEqual(bench["nominalFullStrokeLockTime_ms"], 41.25, places=2)
        self.assertAlmostEqual(bench["operational15mmFreeDropTime_ms"], 55.31, places=2)
        self.assertAlmostEqual(bench["hoseBurstMaxDescentVelocity_mps"], 0.028, places=4)
        self.assertAlmostEqual(bench["secondaryDripPanMinimumVolume_L"], 60.5, places=1)

        # Custom --input latch pawl yield must propagate directly into Gate 2 ceiling
        custom_model = dataclasses.replace(self.model, latch_pawl_yield_pa=350.0e6)
        custom_bench = solve_mpg_bench_mechanics(custom_model)
        expected_custom = 0.5 * 0.577 * 350.0e6 * self.model.latch_pawl_shear_area_m2
        self.assertAlmostEqual(custom_bench["pawlShearYieldCeilingSF2_N"], expected_custom, places=1)

        matrix = build_mpg_bench_test_matrix()
        self.assertEqual(matrix["totalRequiredRuns"], 37)
        self.assertEqual(matrix["phase1DropLatchCount"], 27)
        self.assertEqual(matrix["phase2HydCbvBurstCount"], 6)
        self.assertEqual(matrix["phase3ChainSlackGaugeCount"], 4)
        gap_factor = next(f for f in matrix["phase1Factors"] if f["name"] == "freeDropAirGap_mm")
        self.assertEqual(gap_factor["levels"], [15.0, 20.0, 25.0])

    def test_bundled_synthetic_runs_pass_all_seven_gates_with_strict_epistemic_flags(self) -> None:
        result = calculate_mpg_bench(self.model, self.records)
        self.assertEqual(result["analysisId"], MPG_BENCH_ANALYSIS_ID)
        self.assertEqual(result["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(result["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(result["reviewStatus"], "UNREVIEWED")
        self.assertFalse(result["physicalValidationPerformed"])
        self.assertFalse(result["fabricationRelease"])
        self.assertFalse(result["commercialDistributionInScope"])
        self.assertFalse(result["externalToolExecutionPerformed"])

        ra = result["recordAnalysis"]
        self.assertEqual(ra["dataProvenance"], MPG_BENCH_SYNTHETIC_PROVENANCE)
        self.assertTrue(ra["allRequiredMatrixRunsPresent"])
        self.assertEqual(ra["missingRunIds"], [])
        self.assertTrue(ra["allGatesPass"])
        self.assertEqual(tuple(ra["gateStatus"].keys()), MPG_BENCH_GATE_NAMES)
        for gate_name in MPG_BENCH_GATE_NAMES:
            self.assertEqual(ra["gateStatus"][gate_name], "PASS", f"gate {gate_name} did not pass")

        # Pure ASCII JSON and deterministic regeneration
        text1 = mpg_bench_result_json(result)
        text2 = mpg_bench_result_json(calculate_mpg_bench(self.model, self.records))
        self.assertEqual(text1, text2)
        self.assertTrue(text1.isascii())

    def test_each_of_seven_gates_fails_cleanly_on_violation(self) -> None:
        mutations = (
            ("pawlLockBeforeGravityDrop", "DL-R1-1", {"pawlFullLockTime_ms": 56.0}),
            ("latchArrestLoadAndYieldMargin", "DL-R9-1", {"peakPawlArrestLoad_N": 135000.0}),
            ("cbvZeroCreepHolding", "HYD-H1", {"cbvCreep_mm_per_h": 0.65}),
            ("hoseBurstBoundedDescent", "HYD-H6", {"hoseBurstPeakDescent_mps": 0.031}),
            ("slackChainFaultLatchLatency", "CHN-C1", {"slackSwitchTrip_ms": 26.5}),
            ("chainPitchElongationGauge", "CHN-C4", {"retireFlagged": False}),
            ("zeroUncommandedRestart", "HYD-H3", {"autoRestartBlocked": False}),
        )
        base = _raw_bench_runs()
        for gate_name, target_run_id, patch in mutations:
            with self.subTest(gate=gate_name):
                doc = copy.deepcopy(base)
                row = next(r for r in doc["runs"] if r["runId"] == target_run_id)
                row.update(patch)
                parsed = parse_mpg_bench_records(doc)
                ra = analyze_mpg_bench_records(parsed, self.model)
                self.assertEqual(ra["gateStatus"][gate_name], "FAIL")
                self.assertFalse(ra["allGatesPass"])
                detail = ra["gateDiagnostics"][gate_name]
                self.assertEqual(detail["failedRunIds"], [target_run_id])
                self.assertEqual(detail["missingRunIds"], [])
                failed = [c for c in detail["checks"] if not c["passed"]]
                self.assertEqual({c["field"]: c["observed"] for c in failed}, patch)

    def test_partial_matrix_marks_affected_gates_insufficient(self) -> None:
        doc = _raw_bench_runs()
        # Keep only Phase 1 (27 runs); drop Phase 2 & 3
        doc["runs"] = [r for r in doc["runs"] if r["phase"] == "DROP_LATCH_L9"]
        parsed = parse_mpg_bench_records(doc)
        ra = analyze_mpg_bench_records(parsed, self.model)
        self.assertFalse(ra["allRequiredMatrixRunsPresent"])
        self.assertEqual(len(ra["missingRunIds"]), 10)
        self.assertEqual(ra["gateStatus"]["pawlLockBeforeGravityDrop"], "PASS")
        self.assertEqual(ra["gateStatus"]["latchArrestLoadAndYieldMargin"], "PASS")
        self.assertEqual(ra["gateStatus"]["cbvZeroCreepHolding"], "INSUFFICIENT")
        self.assertEqual(ra["gateStatus"]["hoseBurstBoundedDescent"], "INSUFFICIENT")
        self.assertEqual(ra["gateStatus"]["slackChainFaultLatchLatency"], "INSUFFICIENT")
        self.assertEqual(ra["gateStatus"]["chainPitchElongationGauge"], "INSUFFICIENT")
        self.assertEqual(ra["gateStatus"]["zeroUncommandedRestart"], "INSUFFICIENT")
        self.assertFalse(ra["allGatesPass"])

        # Observed safety failure in a partial matrix MUST report FAIL (never masked as INSUFFICIENT)
        bad_partial = _raw_bench_runs()
        one_row = next(copy.deepcopy(r) for r in bad_partial["runs"] if r["runId"] == "DL-R1-1")
        one_row["pawlFullLockTime_ms"] = 90.0
        one_row["peakPawlArrestLoad_N"] = 250000.0
        one_row["autoRestartBlocked"] = False
        bad_partial["runs"] = [one_row]
        ra_bad = analyze_mpg_bench_records(parse_mpg_bench_records(bad_partial), self.model)
        self.assertFalse(ra_bad["allRequiredMatrixRunsPresent"])
        self.assertEqual(ra_bad["gateStatus"]["pawlLockBeforeGravityDrop"], "FAIL")
        self.assertEqual(ra_bad["gateStatus"]["latchArrestLoadAndYieldMargin"], "FAIL")
        self.assertEqual(ra_bad["gateStatus"]["zeroUncommandedRestart"], "FAIL")
        self.assertEqual(ra_bad["gateStatus"]["cbvZeroCreepHolding"], "INSUFFICIENT")
        self.assertFalse(ra_bad["allGatesPass"])

    def test_secondary_gate_predicates_and_custom_input_svg_propagation(self) -> None:
        secondary_mutations = (
            ("pawlLockBeforeGravityDrop", "DL-R2-1", {"pawlEngagedSwitchConfirmed": False}),
            ("latchArrestLoadAndYieldMargin", "DL-R3-1", {"residualPermanentSet_mm": 0.15}),
            ("cbvZeroCreepHolding", "HYD-H2", {"cbvReliefPressure_MPa": 7.0}),
            ("hoseBurstBoundedDescent", "HYD-H5", {"arrestDrop_mm": 16.5}),
            ("hoseBurstBoundedDescent", "HYD-H4", {"spilledOil_mL": 55.0}),
            ("slackChainFaultLatchLatency", "CHN-C2", {"safetyRelayLatched": False}),
            ("chainPitchElongationGauge", "CHN-C1", {"measuredTenPitch_mm": 254.25}),
            ("zeroUncommandedRestart", "CHN-C3", {"nonZeroResetBlocked": False}),
        )
        base = _raw_bench_runs()
        for gate_name, run_id, patch in secondary_mutations:
            with self.subTest(gate=gate_name, patch=patch):
                doc = copy.deepcopy(base)
                next(r for r in doc["runs"] if r["runId"] == run_id).update(patch)
                ra = analyze_mpg_bench_records(parse_mpg_bench_records(doc), self.model)
                self.assertEqual(ra["gateStatus"][gate_name], "FAIL")
                self.assertFalse(ra["allGatesPass"])

        # Custom --input overrides must propagate cleanly into DWG-MPG-04 SVG without stale defaults
        custom_model = dataclasses.replace(
            self.model,
            latch_pawl_yield_pa=350.0e6,
            col_outer_width_m=0.20,
            bay_shift_m=3.0,
            chain_elongation_limit_pct=2.5,
            latch_free_drop_m=0.020,
        )
        custom_res = calculate_mpg_bench(custom_model, self.records)
        custom_svg = render_mpg_bench_drawing(custom_res, standalone=True)
        ET.fromstring(custom_svg)
        self.assertIn("350 MPa", custom_svg)
        self.assertNotIn("450 MPa", custom_svg)
        self.assertIn("HSS 200", custom_svg)
        self.assertNotIn("HSS 180", custom_svg)
        self.assertIn("NO-GO 2.5%", custom_svg)
        self.assertNotIn("NO-GO 2.0%", custom_svg)
        self.assertIn("of 3.0 m", custom_svg)
        self.assertNotIn("of 2.6 m", custom_svg)
        self.assertIn("20.0 mm free drop", custom_svg)

        # Static chain overload (f_max >= UTS while mean < UTS) must fail closed
        weak_chain = dataclasses.replace(self.model, chain_uts_n=18000.0)
        with self.assertRaises(ConfigError):
            calculate_chain_fatigue_screen(weak_chain)

    def test_drawing_uses_governing_life_and_actual_sag_comparison(self):
        model = dataclasses.replace(
            self.model, bay_shift_m=self.model.bay_shift_m * 3,
            chain_elongation_per_10k_pct=self.model.chain_elongation_per_10k_pct / 1000,
        )
        result = calculate_mpg_bench(model, self.records)
        vertical = result["chainFatigueAndWear"]["verticalLiftChain"]
        horizontal = result["chainFatigueAndWear"]["horizontalShuttleChain"]
        self.assertEqual(vertical["governingRetirementMode"], "LINK_PLATE_FATIGUE_GOVERNS")
        self.assertFalse(horizontal["withinCatenarySagLimit"])
        drawing = render_mpg_bench_drawing(result)
        self.assertIn(f'{vertical["fatigueLife_yr"]:.2f} yr', drawing)
        self.assertNotIn(f'{vertical["wearRetirementLife_yr"]:.2f} yr', drawing)
        self.assertIn(f'{horizontal["catenarySag_mm"]:.2f} mm &gt;', drawing)
        # The seven record gates describe the input data, independently of the model screen.
        self.assertTrue(result["recordAnalysis"]["allGatesPass"])

    def test_diagnostics_preserve_all_failures_and_missing_coverage_in_matrix_order(self):
        doc = _raw_bench_runs()
        doc["runs"] = [r for r in doc["runs"] if r["runId"] not in {"HYD-H1", "HYD-H5"}]
        row = next(r for r in doc["runs"] if r["runId"] == "HYD-H6")
        row.update(hoseBurstPeakDescent_mps=0.035, arrestDrop_mm=18.5, autoRestartBlocked=False)
        ra = analyze_mpg_bench_records(parse_mpg_bench_records(doc), self.model)
        details = ra["gateDiagnostics"]
        self.assertEqual(tuple(details), MPG_BENCH_GATE_NAMES)
        self.assertEqual([d["runsRequired"] for d in details.values()], [27, 27, 2, 4, 4, 4, 35])
        self.assertEqual([d["runsSupplied"] for d in details.values()], [27, 27, 1, 3, 4, 4, 34])
        self.assertEqual(list(ra["gateStatus"].values()),
                         ["PASS", "PASS", "INSUFFICIENT", "FAIL", "PASS", "PASS", "FAIL"])
        self.assertEqual(details["cbvZeroCreepHolding"]["missingRunIds"], ["HYD-H1"])
        self.assertEqual(details["zeroUncommandedRestart"]["missingRunIds"], ["HYD-H5"])
        burst = details["hoseBurstBoundedDescent"]
        self.assertEqual(burst["missingRunIds"], ["HYD-H5"])
        self.assertEqual(burst["failedRunIds"], ["HYD-H6"])
        self.assertEqual([c for c in burst["checks"] if not c["passed"]], [
            {"runId": "HYD-H6", "field": "hoseBurstPeakDescent_mps", "observed": 0.035,
             "operator": "<=", "limit": 0.028, "unit": "m/s", "passed": False},
            {"runId": "HYD-H6", "field": "arrestDrop_mm", "observed": 18.5,
             "operator": "<=", "limit": 15.0, "unit": "mm", "passed": False},
        ])
        doc["runs"].reverse()
        reordered = analyze_mpg_bench_records(parse_mpg_bench_records(doc), self.model)
        self.assertEqual(reordered["gateDiagnostics"], details)
        self.assertNotEqual(reordered["recordsSha256"], ra["recordsSha256"])

    def test_exact_inclusive_endpoints_and_adjacent_outside_readings(self):
        cases = (
            ("HYD-H2", "cbvZeroCreepHolding", "cbvReliefPressure_MPa", 5.8995, 6.5205),
            ("CHN-C3", "chainPitchElongationGauge", "measuredTenPitch_mm", 257.71, 257.91),
            ("CHN-C4", "chainPitchElongationGauge", "measuredTenPitch_mm", 259.107, 259.307),
        )
        for rid, gate, field, low, high in cases:
            doc = _raw_bench_runs()
            run = next(r for r in doc["runs"] if r["runId"] == rid)
            for value, expected in ((low, "PASS"), (high, "PASS"),
                                    (math.nextafter(low, -math.inf), "FAIL"),
                                    (math.nextafter(high, math.inf), "FAIL")):
                with self.subTest(rid=rid, value=value):
                    run[field] = value
                    ra = analyze_mpg_bench_records(parse_mpg_bench_records(doc), self.model)
                    self.assertEqual(ra["gateStatus"][gate], expected)
                    checks = ra["gateDiagnostics"][gate]["checks"]
                    check = next(c for c in checks if c["runId"] == rid and c["field"] == field)
                    self.assertEqual(check["limit"], [low, high])
                    self.assertEqual(check["operator"], "betweenInclusive")

    def test_gravity_drop_requires_strictly_earlier_lock_without_rounding(self):
        doc = _raw_bench_runs()
        run = next(r for r in doc["runs"] if r["runId"] == "DL-R1-1")
        limit = math.sqrt(2.0 * 0.015 / STANDARD_GRAVITY_MPS2) * 1000.0
        for value, expected in ((limit, "FAIL"), (math.nextafter(limit, 0), "PASS")):
            run["pawlFullLockTime_ms"] = value
            ra = analyze_mpg_bench_records(parse_mpg_bench_records(doc), self.model)
            gate = "pawlLockBeforeGravityDrop"
            self.assertEqual(ra["gateStatus"][gate], expected)
            self.assertEqual(ra["gateDiagnostics"][gate]["checks"][1]["limit"], limit)

    def test_offline_report_has_bound_assets_and_resists_untrusted_notices(self):
        doc = _raw_bench_runs()
        doc.update(dataProvenance="USER_SUPPLIED_UNREVIEWED", syntheticNotice="<script>inject()</script>")
        doc["runs"] = [r for r in doc["runs"] if r["runId"] != "HYD-H1"]
        doc["runs"][0]["autoRestartBlocked"] = False
        records = parse_mpg_bench_records(doc)
        with tempfile.TemporaryDirectory() as tmp:
            result, _, svg = export_mpg_bench(self.model, records, tmp)
            report = (Path(tmp) / "report.html").read_text("ascii")
            self.assertIn("USER SUPPLIED UNREVIEWED", report)
            self.assertNotIn("inject()", report)
            self.assertIn(records["recordsSha256"], report)
            self.assertIn(result["mechanicsInputSha256"], report)
            self.assertIn(svg.read_text("ascii").split("\n", 1)[1], report)
            self.assertIn('<tr data-run="HYD-H1" class="MISSING">', report)
            self.assertIn('<tr data-run="DL-R1-1" class="FAIL">', report)
            self.assertEqual(report.count('<details class="gate">'), 7)
            self.assertIn("default-src 'none'", report)
            for tag in ("style", "script"):
                body = report.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
                digest = base64.b64encode(hashlib.sha256(body.encode("ascii")).digest()).decode("ascii")
                self.assertIn(f"{tag}-src 'sha256-{digest}'", report)

    def test_export_checks_all_destinations_before_replacing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "result.json").write_text("keep")
            (root / "report.html").symlink_to(root / "result.json")
            with self.assertRaises(OSError):
                export_mpg_bench(self.model, self.records, root)
            self.assertEqual((root / "result.json").read_text(), "keep")
            self.assertFalse((root / MPG_BENCH_DRAWING_FILE).exists())
            (root / "alias").symlink_to(root, target_is_directory=True)
            with self.assertRaises(OSError):
                export_mpg_bench(self.model, self.records, root / "alias" / "nested")
            self.assertFalse((root / "nested").exists())

    def test_strict_parser_and_privacy_rejections(self) -> None:
        base = _raw_bench_runs()

        # Unknown key
        bad_key = copy.deepcopy(base)
        bad_key["unexpected"] = 1
        with self.assertRaises(ConfigError):
            parse_mpg_bench_records(bad_key)

        # Duplicate runId
        bad_dup = copy.deepcopy(base)
        bad_dup["runs"].append(copy.deepcopy(bad_dup["runs"][0]))
        with self.assertRaises(ConfigError):
            parse_mpg_bench_records(bad_dup)

        # Unknown runId
        bad_id = copy.deepcopy(base)
        bad_id["runs"][0]["runId"] = "DL-R99-1"
        with self.assertRaises(ConfigError):
            parse_mpg_bench_records(bad_id)

        # Factor mismatch vs canonical L9 matrix
        bad_fac = copy.deepcopy(base)
        bad_fac["runs"][0]["freeDropAirGap_mm"] = 25.0
        with self.assertRaises(ConfigError):
            parse_mpg_bench_records(bad_fac)

        # Static hold must have null fault-recovery booleans
        bad_hold = copy.deepcopy(base)
        hold_row = next(r for r in bad_hold["runs"] if r["runId"] == "HYD-H1")
        hold_row["autoRestartBlocked"] = True
        with self.assertRaises(ConfigError):
            parse_mpg_bench_records(bad_hold)

        # Privacy fail-closed
        bad_priv = copy.deepcopy(base)
        bad_priv["latitude"] = 37.77
        with self.assertRaises(ConfigError):
            parse_mpg_bench_records(bad_priv)

        # Non-finite value
        bad_nan = copy.deepcopy(base)
        bad_nan["runs"][0]["peakPawlArrestLoad_N"] = math.nan
        with self.assertRaises(ConfigError):
            parse_mpg_bench_records(bad_nan)

    def test_svg_drawing_export_and_optional_jsonschema(self) -> None:
        result = calculate_mpg_bench(self.model, self.records)
        svg = render_mpg_bench_drawing(result, standalone=True)
        self.assertTrue(svg.isascii())
        ET.fromstring(svg)
        for marker in (
            "CONCEPT ONLY - SIMULATED_UNREVIEWED",
            "LC-MPG-007",
            "IF-MPG-HYD-001",
            "254.00",
            "257.81",
            "259.08",
        ):
            self.assertIn(marker, svg)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "bench"
            res, json_path, svg_path = export_mpg_bench(self.model, self.records, out_dir)
            self.assertEqual(res, result)
            self.assertEqual(json_path.name, "result.json")
            self.assertEqual(svg_path.name, MPG_BENCH_DRAWING_FILE)
            self.assertEqual(json_path.read_text(encoding="utf-8"), mpg_bench_result_json(result))
            self.assertEqual(svg_path.read_text(encoding="utf-8"), svg)

        if importlib.util.find_spec("jsonschema") is not None:
            import jsonschema

            in_schema = json.loads((REPO_ROOT / "schemas/mpg-bench-input.schema.json").read_text(encoding="utf-8"))
            out_schema = json.loads((REPO_ROOT / "schemas/mpg-bench-result.schema.json").read_text(encoding="utf-8"))
            jsonschema.Draft202012Validator(in_schema).validate(_raw_bench_runs())
            jsonschema.Draft202012Validator(out_schema).validate(result)


if __name__ == "__main__":
    unittest.main()

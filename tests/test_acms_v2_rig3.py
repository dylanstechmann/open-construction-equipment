# SPDX-License-Identifier: Apache-2.0
"""Unit tests for ACMS-V2 Rig 3 (M-SET modular truss & zero-operator placement proof bench)."""

from __future__ import annotations

import contextlib
import io
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.acms_v2_rig3 import (
    ACMS_V2_RIG3_SCHEMA,
    RIG3_CONSECUTIVE_TRIALS,
    RIG3_L9_ARRAY,
    RIG3_RECORD_FIELDS,
    RIG3_SYNTHETIC_PROVENANCE,
    RIG3_USER_PROVENANCE,
    _simulate_single_placement_trial,
    analyze_rig3_records,
    build_rig3_test_matrix,
    parse_rig3_csv,
    rig3_acceptance_gates,
    rig3_records_to_csv,
    run_acms_v2_rig3_suite,
    solve_rig3_bench_mechanics,
    synthetic_rig3_records,
)
from open_construction_equipment.acms_v2_rig3_drawings import RIG3_DRAWING_FILES, render_rig3_drawings
from open_construction_equipment.bom import summarize_bom
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

ROOT = repository_root()
PKG = ROOT / "hardware/acms-v2-rig3-mset-truss"


class Rig3BenchMechanicsTests(unittest.TestCase):
    def test_truss_thermal_bow_gripper_glazing_and_centering_mechanics(self) -> None:
        mech = solve_rig3_bench_mechanics()
        self.assertEqual(mech["analysisId"], "AN-V2R3-001A")
        self.assertEqual(mech["proofBayEnvelope_m"], [7.5, 3.0, 4.2])
        self.assertTrue(mech["allSpanCasesPassBucklingAndSplice"])
        self.assertEqual(len(mech["spanCases"]), 3)

        c6, c15, c22 = mech["spanCases"]
        self.assertAlmostEqual(c6["totalLiveDeflection_m"] * 1000.0, 0.556, places=2)
        self.assertGreater(c6["shearLagDeflection_m"], c6["bendingDeflection_m"])
        self.assertGreater(c22["solar20KThermalBow_m"], c22["totalLiveDeflection_m"])
        self.assertLessEqual(c22["combinedOpenLoopZDisturbance_m"] * 1000.0, 20.0)
        for case in (c6, c15, c22):
            self.assertGreaterEqual(case["topChordBucklingSF"], 2.0)
            self.assertGreaterEqual(case["webDiagBucklingSF"], 2.0)
            self.assertGreaterEqual(case["splicePreloadSF"], 2.0)
            self.assertGreaterEqual(case["spliceSlipSF"], 1.5)
            self.assertTrue(case["withinDeflectionLimit"])
        self.assertGreater(c22["trussMassPerMeter_kg_m"], c6["trussMassPerMeter_kg_m"])

        grip = mech["nonSpallingBlockGripper"]
        self.assertLess(grip["padContactStress_MPa"], 0.10)
        self.assertTrue(grip["withinNonSpallingLimit"])
        self.assertGreater(grip["greenBlockSpallSF"], 15.0)
        self.assertTrue(grip["coreBoreMechanicalBackupFingers"])
        self.assertAlmostEqual(grip["trapezoidalShearKeyLeadIn_mm"], 8.660, places=2)

        glz = mech["envelopeGlazingFinishHead"]
        self.assertGreater(glz["vacuumNormalPeelSF"], 5.0)
        self.assertGreater(glz["vacuumVerticalFrictionSF"], 1.9)
        self.assertTrue(glz["mechanicalBottomSillLip"])
        self.assertTrue(glz["zeroWetCaulkZeroHumanGlazier"])
        self.assertAlmostEqual(glz["forcePerCamLatch_N"], 2200.0, places=1)

        vc = mech["reusableVaultCenteringAndClimbing"]
        self.assertGreater(vc["centeringScrewJackSF"], 3.0)
        self.assertTrue(vc["zeroConsumableTimberFalsework"])
        self.assertAlmostEqual(vc["twin4140PawlShearCapacity_N"] / 1000.0, 530.2, places=0)
        self.assertGreater(vc["v4PawlAntiDropSF"], 25.0)

    def test_invalid_inputs_fail_closed(self) -> None:
        for bad in (
            {"chord_od_m": float("nan")},
            {"chord_wall_m": 0.05},
            {"operating_wind_mps": 40.0, "stowed_wind_mps": 20.0},
            {"green_block_mass_kg": -1.0},
            {"pad_friction_mu": True},
        ):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                solve_rig3_bench_mechanics(**bad)


class Rig3MatrixSimulatorAndAnalyzerTests(unittest.TestCase):
    def test_l9_orthogonality_and_50_trial_schedule(self) -> None:
        for i, j in itertools.combinations(range(4), 2):
            self.assertEqual(len({(row[i], row[j]) for row in RIG3_L9_ARRAY}), 9)
        matrix = build_rig3_test_matrix()
        self.assertEqual(len(matrix["l9DisturbanceRuns"]), 9)
        self.assertEqual(len(matrix["consecutive50Trials"]), RIG3_CONSECUTIVE_TRIALS)
        self.assertEqual(matrix["phase1TotalTrials"], 27)
        self.assertEqual(matrix["phase2TotalTrials"], 50)
        self.assertEqual(matrix["faultCheckTrials"], 1)
        self.assertEqual(matrix["totalAuditedRecords"], 78)

    def test_dual_tracker_loss_wind_hold_and_out_of_funnel_fail_truthfully(self) -> None:
        loss = _simulate_single_placement_trial(
            init_xy_mm=20.0, init_z_mm=-15.0, wind_gust_n=300.0, sensor_mode="dual_tracker_loss", noise_seed=42
        )
        self.assertTrue(loss["safe_hold_triggered"])
        self.assertFalse(loss["placed"])
        self.assertEqual(loss["collision_count"], 0)

        # Extreme gust above 12 m/s must trip wind-hold without clamping wind speed
        hurricane = _simulate_single_placement_trial(
            init_xy_mm=5.0, init_z_mm=0.0, wind_gust_n=2000.0, sensor_mode="nominal_dual", noise_seed=42
        )
        self.assertTrue(hurricane["safe_hold_triggered"])
        self.assertFalse(hurricane["placed"])
        self.assertGreater(hurricane["wind_speed_mps"], 12.0)

        out_of_funnel = _simulate_single_placement_trial(
            init_xy_mm=20.0,
            init_z_mm=0.0,
            wind_gust_n=0.0,
            sensor_mode="nominal_dual",
            noise_seed=42,
            adjacent_lip_step_mm=12.0,  # exceeds 8.660 mm shear-key lead-in!
        )
        self.assertFalse(out_of_funnel["placed"])
        self.assertEqual(out_of_funnel["collision_count"], 1)

    def test_csv_round_trip_and_strict_parsing(self) -> None:
        records = synthetic_rig3_records()
        self.assertEqual(len(records), 78)
        self.assertEqual(parse_rig3_csv(rig3_records_to_csv(records)), records)
        one = rig3_records_to_csv(records[:1])
        hdr, row_line = one.strip().splitlines()
        cols = row_line.split(",")

        def _mut(idx: int, val: str) -> str:
            c = list(cols)
            c[idx] = val
            return hdr + "\n" + ",".join(c) + "\n"

        with self.assertRaises(ConfigError):
            parse_rig3_csv("")
        with self.assertRaises(ConfigError):
            parse_rig3_csv(one.replace("phase,", "phases,", 1))
        with self.assertRaises(ConfigError):
            parse_rig3_csv(one.rstrip("\n") + ",extra\n")
        with self.assertRaises(ConfigError):
            parse_rig3_csv(_mut(RIG3_RECORD_FIELDS.index("placed"), "maybe"))
        with self.assertRaises(ConfigError):
            parse_rig3_csv(_mut(RIG3_RECORD_FIELDS.index("seated_xy_error_mm"), "nan"))
        with self.assertRaises(ConfigError):
            parse_rig3_csv(_mut(RIG3_RECORD_FIELDS.index("trial_number"), "1.5"))
        with self.assertRaises(ConfigError):
            parse_rig3_csv(hdr + '\n"unclosed,quote\n')

    def test_analyzer_rejects_bad_records_prevents_synthetic_leakage_and_detects_failures(self) -> None:
        records = synthetic_rig3_records()
        with self.assertRaises(ConfigError):
            analyze_rig3_records([], provenance=RIG3_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig3_records(records, provenance="untrusted")
        with self.assertRaises(ConfigError):
            analyze_rig3_records(records + [dict(records[0])], provenance=RIG3_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig3_records([dict(records[0], phase="bad")], provenance=RIG3_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig3_records([dict(records[0], sensor_mode="radar")], provenance=RIG3_USER_PROVENANCE)

        # User CSV without dual_tracker_loss or full 50 consecutive trials must NOT pass those checks via synthetic leakage
        subset = analyze_rig3_records([records[0]], provenance=RIG3_USER_PROVENANCE)
        self.assertFalse(subset["dualTrackerLossFailClosedCheck"]["testedInRecords"])
        self.assertFalse(subset["dualTrackerLossFailClosedCheck"]["failsClosedAsRequired"])
        self.assertFalse(subset["consecutive50Summary"]["all50TrialsPass"])

        # Zeroed telemetry (cycle_time_s=0, sto_trip_ms=0, pad_contact_stress_MPa=0) must fail gates
        zeroed = analyze_rig3_records(
            [dict(records[0], cycle_time_s=0.0, sto_trip_ms=0.0, pad_contact_stress_MPa=0.0)],
            provenance=RIG3_USER_PROVENANCE,
        )
        zgs = zeroed["runs"][0]["gateStatus"]
        self.assertEqual(zgs["nonSpallingAndFtClamp"], "FAIL")
        self.assertEqual(zgs["cycleThroughput"], "FAIL")
        self.assertEqual(zgs["antiDropAndWindInterlock"], "FAIL")

        # Mixed sensor_mode across replicates of same run_id must be rejected
        with self.assertRaises(ConfigError):
            analyze_rig3_records(
                [records[0], dict(records[1], sensor_mode="dust_haze")],
                provenance=RIG3_USER_PROVENANCE,
            )

        # H-R2-01: dual_tracker_loss MUST be rejected outside phase='fault_check'
        t50_rec = next(r for r in records if r["phase"] == "consecutive_50")
        with self.assertRaises(ConfigError):
            analyze_rig3_records(
                [dict(t50_rec, sensor_mode="dual_tracker_loss", placed=False, safe_hold_triggered=True)],
                provenance=RIG3_USER_PROVENANCE,
            )
        with self.assertRaises(ConfigError):
            analyze_rig3_records(
                [dict(records[0], sensor_mode="dual_tracker_loss", placed=False, safe_hold_triggered=True)],
                provenance=RIG3_USER_PROVENANCE,
            )

        # L-R2-01: if any dual_tracker_loss record has sto_trip_ms == 0.0, failsClosedAsRequired must be False
        flt_rec = next(r for r in records if r["phase"] == "fault_check")
        mixed_flt = analyze_rig3_records(
            [flt_rec, dict(flt_rec, replicate=2, sto_trip_ms=0.0)],
            provenance=RIG3_USER_PROVENANCE,
        )
        self.assertFalse(mixed_flt["dualTrackerLossFailClosedCheck"]["failsClosedAsRequired"])

        failing = [
            dict(
                records[0],
                seated_xy_error_mm=0.35,
                pad_contact_stress_MPa=0.25,
                peak_lateral_ft_N=280.0,
                cycle_time_s=34.0,
                wind_speed_mps=14.5,
                collision_count=1,
            )
        ]
        res = analyze_rig3_records(failing, provenance=RIG3_USER_PROVENANCE)
        self.assertFalse(res["allRunsPassAllGates"])
        gs = res["runs"][0]["gateStatus"]
        self.assertEqual(gs["seatedAccuracy"], "FAIL")
        self.assertEqual(gs["occlusionAndFaultContinuity"], "FAIL")
        self.assertEqual(gs["nonSpallingAndFtClamp"], "FAIL")
        self.assertEqual(gs["cycleThroughput"], "FAIL")
        self.assertEqual(gs["antiDropAndWindInterlock"], "FAIL")

    def test_acceptance_gates_are_assumed_unreviewed(self) -> None:
        gates = rig3_acceptance_gates()
        self.assertEqual(len(gates), 6)
        self.assertTrue(all(g["status"] == "ASSUMED_TARGET_UNREVIEWED" for g in gates))


class Rig3SchemaArtifactsAndCliTests(unittest.TestCase):
    def test_suite_is_deterministic_epistemically_honest_and_schema_strict(self) -> None:
        a = run_acms_v2_rig3_suite()
        b = run_acms_v2_rig3_suite()
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(a["schema"], ACMS_V2_RIG3_SCHEMA)
        self.assertEqual(a["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
        self.assertEqual(a["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(a["reviewStatus"], "UNREVIEWED")
        self.assertIs(a["physicalValidationPerformed"], False)
        self.assertEqual(a["recordAnalysis"]["dataProvenance"], RIG3_SYNTHETIC_PROVENANCE)
        self.assertTrue(a["recordAnalysis"]["allRunsPassAllGates"])
        self.assertTrue(a["recordAnalysis"]["consecutive50Summary"]["all50TrialsPass"])
        self.assertTrue(a["recordAnalysis"]["dualTrackerLossFailClosedCheck"]["failsClosedAsRequired"])

        schema = load_json(ROOT / "schemas/acms-v2-rig3-result.schema.json")
        self.assertIs(schema["additionalProperties"], False)
        _assert_no_open_schema_objects(schema, "acms-v2-rig3-result.schema.json")
        self.assertEqual(set(schema["required"]), set(a))
        _validate_against_local_schema(a, schema, schema.get("$defs", {}), "rig3")
        user = run_acms_v2_rig3_suite(synthetic_rig3_records()[:3])
        _validate_against_local_schema(user, schema, schema.get("$defs", {}), "rig3-user")

    def test_committed_artifacts_bom_design_inputs_and_cli(self) -> None:
        for name, text in render_rig3_drawings().items():
            self.assertTrue(text.isascii())
            self.assertEqual((PKG / "drawings" / name).read_bytes(), text.encode("ascii"))
        self.assertEqual(set(RIG3_DRAWING_FILES), set(render_rig3_drawings()))
        example = ROOT / "examples/acms-v2-rig3/synthetic-self-test-records.csv"
        self.assertEqual(example.read_bytes(), rig3_records_to_csv(synthetic_rig3_records()).encode("ascii"))
        template = (PKG / "protocol/run-record-template.csv").read_text(encoding="ascii").strip()
        self.assertEqual(template, ",".join(RIG3_RECORD_FIELDS))
        bom_summary = summarize_bom(PKG / "bom/acms-v2-rig3-bom.csv")
        self.assertEqual(bom_summary["platform"], "ACMS-V2-RIG3-MSET-TRUSS")
        self.assertGreaterEqual(bom_summary["itemCount"], 12)
        design = load_json(PKG / "design-inputs.json")
        self.assertEqual(design["platform"], "ACMS-V2-RIG3-MSET-TRUSS")

        with tempfile.TemporaryDirectory(prefix="oce-rig3-cli-") as tmp:
            out_dir = Path(tmp) / "out"
            dwg_dir = Path(tmp) / "dwgs"
            csv_path = Path(tmp) / "user.csv"
            csv_path.write_text(rig3_records_to_csv(synthetic_rig3_records()[:3]), encoding="ascii")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main([
                    "acms-v2", "--rig3", "--rig3-data", str(csv_path),
                    "--drawings-out", str(dwg_dir), "--output-dir", str(out_dir), "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["recordAnalysis"]["dataProvenance"], RIG3_USER_PROVENANCE)
            self.assertEqual(payload["recordAnalysis"]["recordCount"], 3)
            for name in RIG3_DRAWING_FILES:
                self.assertTrue((dwg_dir / name).is_file())
            # Reject --rig3-data without --rig3
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(["acms-v2", "--rig3-data", str(csv_path)]), 2)

    def test_cpp17_rig3_host_tests_pass(self) -> None:
        if shutil.which("g++") is None:
            self.skipTest("g++ not available")
        proc = subprocess.run(
            [sys.executable, str(ROOT / "firmware/acms_v2/run_host_tests.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("acms_v2_rig3_truss_placement_tests", proc.stdout)


if __name__ == "__main__":
    unittest.main()

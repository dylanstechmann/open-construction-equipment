# SPDX-License-Identifier: Apache-2.0
"""Unit tests for ACMS-V2 Rig 1 (MANIFOLD-6S 1,000-cycle blind-mate endurance bench)."""

from __future__ import annotations

import contextlib
import io
import itertools
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.acms_v2_rig1 import (
    ACMS_V2_RIG1_SCHEMA,
    RIG1_ENDURANCE_CHECKPOINTS,
    RIG1_L9_ARRAY,
    RIG1_RECORD_FIELDS,
    RIG1_SYNTHETIC_PROVENANCE,
    RIG1_USER_PROVENANCE,
    analyze_rig1_records,
    build_rig1_test_matrix,
    parse_rig1_csv,
    rig1_acceptance_gates,
    rig1_records_to_csv,
    run_acms_v2_rig1_suite,
    solve_rig1_bench_mechanics,
    synthetic_rig1_records,
)
from open_construction_equipment.acms_v2_rig1_drawings import RIG1_DRAWING_FILES, render_rig1_drawings
from open_construction_equipment.bom import summarize_bom
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

ROOT = repository_root()
PKG = ROOT / "hardware/acms-v2-rig1-manifold-bench"


class Rig1BenchMechanicsTests(unittest.TestCase):
    def test_bench_mechanics_match_first_principles_screen(self) -> None:
        mech = solve_rig1_bench_mechanics()
        self.assertEqual(mech["analysisId"], "AN-V2R1-001A")
        self.assertEqual(mech["benchEnvelope_m"], [1.2, 0.9, 1.1])
        self.assertEqual(mech["manifoldEnvelope_m"], [0.4, 0.3, 0.14])
        self.assertEqual(mech["services"], ["F-PWR", "F-DATA", "F-SUP", "F-RET", "F-CON", "F-AIR"])
        self.assertIs(mech["indoorRefrigerantDropped"], True)

        cone = mech["alignmentConeCapture"]
        self.assertAlmostEqual(cone["radialCapture_m"], 0.011, places=6)
        self.assertAlmostEqual(cone["coneTaperHeight_m"], 0.022, places=6)
        self.assertAlmostEqual(cone["coneHalfAngle_deg"], 26.565, places=2)
        self.assertTrue(cone["capturesFull10mmEnvelope"])
        self.assertLessEqual(cone["worstCaseCornerConeError_m"], 0.011)
        self.assertGreater(cone["coneCaptureMargin_m"], 0.0)
        self.assertGreater(cone["nonSelfLockingUnmateMargin"], 3.0)
        self.assertAlmostEqual(cone["complianceCenteringForceAt10mm_N"], 40.0, places=2)

        cam = mech["camLeverActuator"]
        self.assertAlmostEqual(cam["camThrow_deg"], 85.0, places=2)
        self.assertAlmostEqual(cam["nominalHandleForce_N"], 63.22, places=2)
        self.assertAlmostEqual(cam["aged1000CycleHandleForce_N"], 113.80, places=2)
        self.assertLessEqual(cam["aged1000CycleHandleForce_N"], 120.0)
        self.assertTrue(cam["within120NForceCeiling"])
        self.assertGreater(cam["actuatorSafetyFactorAged"], 1.5)

        frame = mech["frameAndProofPressure"]
        self.assertAlmostEqual(frame["totalClampedPlateLoad_N"], 1566.44, places=1)
        self.assertLess(frame["benchFrameDeflection_m"], 0.00005)
        self.assertTrue(frame["frameWellBelow0p20mmMetrologyFloor"])
        self.assertLess(frame["plateYieldUtilization"], 0.05)

        spill = mech["dryBreakSpillBudget"]
        self.assertLess(spill["nominalCombinedSpill_mL"], 2.0)
        self.assertLess(spill["worn2p5xCombinedSpill_mL"], 5.0)
        self.assertTrue(spill["within5mLCeiling"])

        seq = mech["electricalSequenceTimeline_mm"]
        self.assertGreater(seq["coneCaptureEngage_mm"], seq["peGroundFirstMake_mm"])
        self.assertGreater(seq["peGroundFirstMake_mm"], seq["wetDryBreakFlush_mm"])
        self.assertGreater(seq["wetDryBreakFlush_mm"], seq["powerBladesEngage_mm"])
        self.assertGreater(seq["powerBladesEngage_mm"], seq["pilotLastMakeFirstBreak_mm"])

    def test_invalid_bench_inputs_fail_closed(self) -> None:
        for bad in (
            {"cone_base_dia_m": float("nan")},
            {"cone_tip_dia_m": 0.05, "cone_base_dia_m": 0.03},
            {"operating_pressure_pa": -100.0},
            {"cam_lever_len_m": True},
            {"cone_friction": 0.0},
        ):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                solve_rig1_bench_mechanics(**bad)


class Rig1MatrixAndAnalyzerTests(unittest.TestCase):
    def test_l9_orthogonality_and_endurance_schedule(self) -> None:
        for i, j in itertools.combinations(range(4), 2):
            self.assertEqual(len({(row[i], row[j]) for row in RIG1_L9_ARRAY}), 9)
        matrix = build_rig1_test_matrix()
        self.assertEqual(len(matrix["captureRuns"]), 9)
        self.assertEqual(matrix["captureCycleCount"], 45)
        self.assertEqual(matrix["phase2EnduranceTotalCycles"], 1000)
        self.assertEqual(tuple(matrix["enduranceCheckpoints"]), RIG1_ENDURANCE_CHECKPOINTS)
        self.assertEqual(matrix["auditedEnduranceRecordCount"], 40)
        self.assertEqual(matrix["totalAuditedRecordCount"], 85)

    def test_csv_round_trip_and_strict_parsing(self) -> None:
        records = synthetic_rig1_records()
        self.assertEqual(len(records), 85)
        self.assertEqual(parse_rig1_csv(rig1_records_to_csv(records)), records)
        one = rig1_records_to_csv(records[:1])
        hdr, row_line = one.strip().splitlines()
        cols = row_line.split(",")
        def _mut(idx: int, val: str) -> str:
            c = list(cols)
            c[idx] = val
            return hdr + "\n" + ",".join(c) + "\n"
        with self.assertRaises(ConfigError):
            parse_rig1_csv("")
        with self.assertRaises(ConfigError):
            parse_rig1_csv(one.replace("phase,", "phases,", 1))
        with self.assertRaises(ConfigError):
            parse_rig1_csv(one.rstrip("\n") + ",extra\n")
        with self.assertRaises(ConfigError):
            parse_rig1_csv(_mut(RIG1_RECORD_FIELDS.index("seated"), "maybe"))
        with self.assertRaises(ConfigError):
            parse_rig1_csv(_mut(RIG1_RECORD_FIELDS.index("phase"), "unknown_phase"))
        with self.assertRaises(ConfigError):
            parse_rig1_csv(_mut(RIG1_RECORD_FIELDS.index("replicate"), "1.5"))
        with self.assertRaises(ConfigError):
            parse_rig1_csv(_mut(RIG1_RECORD_FIELDS.index("spill_mL"), "nan"))

    def test_synthetic_analysis_wear_trend_and_gates(self) -> None:
        suite = run_acms_v2_rig1_suite()
        analysis = suite["recordAnalysis"]
        self.assertEqual(analysis["dataProvenance"], RIG1_SYNTHETIC_PROVENANCE)
        self.assertEqual(analysis["recordCount"], 85)
        self.assertEqual(analysis["runCount"], 17)
        self.assertTrue(analysis["allRunsPassAllGates"])
        trend = analysis["enduranceWearTrend"]
        self.assertEqual(len(trend), 8)
        self.assertEqual([t["cycleNumber"] for t in trend], list(RIG1_ENDURANCE_CHECKPOINTS))
        # Synthetic wear increases cam force & spill from cycle 1 to cycle 1000 while staying inside ceilings
        self.assertGreater(trend[-1]["maxCamLeverForce_N"], trend[0]["maxCamLeverForce_N"])
        self.assertLessEqual(trend[-1]["maxCamLeverForce_N"], 120.0)
        self.assertGreater(trend[-1]["maxSpill_mL"], trend[0]["maxSpill_mL"])
        self.assertLess(trend[-1]["maxSpill_mL"], 5.0)
        self.assertLessEqual(trend[-1]["radialError3Sigma_mm"], 0.20)

    def test_analyzer_rejects_bad_records_and_detects_failures(self) -> None:
        records = synthetic_rig1_records()
        with self.assertRaises(ConfigError):
            analyze_rig1_records([], provenance=RIG1_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig1_records(records, provenance="untrusted")
        with self.assertRaises(ConfigError):
            analyze_rig1_records(records + [dict(records[0])], provenance=RIG1_USER_PROVENANCE)
        bad_rep = dict(records[0], replicate=1.5)
        with self.assertRaises(ConfigError):
            analyze_rig1_records([bad_rep], provenance=RIG1_USER_PROVENANCE)
        bad_ins = dict(records[0], insulation_500V_MOhm=-1.0)
        with self.assertRaises(ConfigError):
            analyze_rig1_records([bad_ins], provenance=RIG1_USER_PROVENANCE)
        empty_id = dict(records[0], run_id="")
        with self.assertRaises(ConfigError):
            analyze_rig1_records([empty_id], provenance=RIG1_USER_PROVENANCE)
        mixed_cyc = [dict(records[0], cycle_number=1.0, replicate=1.0), dict(records[0], cycle_number=2.0, replicate=2.0)]
        with self.assertRaises(ConfigError):
            analyze_rig1_records(mixed_cyc, provenance=RIG1_USER_PROVENANCE)
        dup_rep_diff_cyc = [dict(records[0], cycle_number=1.0, replicate=1.0), dict(records[0], cycle_number=2.0, replicate=1.0)]
        with self.assertRaises(ConfigError):
            analyze_rig1_records(dup_rep_diff_cyc, provenance=RIG1_USER_PROVENANCE)

        # Single-record SSCB/spill violation must fail its gates honestly
        failing = [dict(records[0], spill_mL=6.2, sscb_trip_us=140.0, pe_first_make_ok=False)]
        res = analyze_rig1_records(failing, provenance=RIG1_USER_PROVENANCE)
        self.assertFalse(res["allRunsPassAllGates"])
        gs = res["runs"][0]["gateStatus"]
        self.assertEqual(gs["dryBreakSpill"], "FAIL")
        self.assertEqual(gs["electricalSequenceAndSscb"], "FAIL")
        self.assertEqual(gs["lockedRepeatability"], "INSUFFICIENT")

    def test_acceptance_gates_are_assumed_unreviewed(self) -> None:
        gates = rig1_acceptance_gates()
        self.assertEqual(len(gates), 7)
        self.assertTrue(all(g["basis"] == "ASSUMED_UNREVIEWED" for g in gates))


class Rig1SchemaArtifactsAndFirmwareTests(unittest.TestCase):
    def test_suite_is_deterministic_epistemically_honest_and_schema_strict(self) -> None:
        a = run_acms_v2_rig1_suite()
        b = run_acms_v2_rig1_suite()
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(a["schema"], ACMS_V2_RIG1_SCHEMA)
        self.assertEqual(a["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
        self.assertEqual(a["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(a["reviewStatus"], "UNREVIEWED")
        self.assertIs(a["physicalValidationPerformed"], False)

        schema = load_json(ROOT / "schemas/acms-v2-rig1-result.schema.json")
        self.assertIs(schema["additionalProperties"], False)
        _assert_no_open_schema_objects(schema, "acms-v2-rig1-result.schema.json")
        self.assertEqual(set(schema["required"]), set(a))
        _validate_against_local_schema(a, schema, schema.get("$defs", {}), "rig1")
        user = run_acms_v2_rig1_suite(synthetic_rig1_records()[:2])
        _validate_against_local_schema(user, schema, schema.get("$defs", {}), "rig1-user")

    def test_committed_artifacts_bom_and_design_inputs_match(self) -> None:
        for name, text in render_rig1_drawings().items():
            self.assertTrue(text.isascii())
            self.assertEqual((PKG / "drawings" / name).read_bytes(), text.encode("ascii"))
        self.assertEqual(set(RIG1_DRAWING_FILES), set(render_rig1_drawings()))
        example = ROOT / "examples/acms-v2-rig1/synthetic-self-test-records.csv"
        self.assertEqual(example.read_bytes(), rig1_records_to_csv(synthetic_rig1_records()).encode("ascii"))
        template = (PKG / "protocol/run-record-template.csv").read_text(encoding="ascii").strip()
        self.assertEqual(template, ",".join(RIG1_RECORD_FIELDS))
        bom_summary = summarize_bom(PKG / "bom/acms-v2-rig1-bom.csv")
        self.assertEqual(bom_summary["platform"], "ACMS-V2-RIG1-MANIFOLD-BENCH")
        self.assertGreaterEqual(bom_summary["itemCount"], 12)
        design = load_json(PKG / "design-inputs.json")
        self.assertEqual(design["platform"], "ACMS-V2-RIG1-MANIFOLD-BENCH")
        self.assertEqual(design["evidenceRecords"], [])
        for p in design["parameters"]:
            self.assertTrue(math.isfinite(float(p["value"])))

    def test_cpp17_blind_mate_bench_host_suite(self) -> None:
        if shutil.which("g++") is None:
            self.skipTest("g++ unavailable")
        proc = subprocess.run(
            [sys.executable, str(ROOT / "firmware/acms_v2/run_host_tests.py")],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("Rig 1 blind-mate bench host tests passed", proc.stdout)


class Rig1CliTests(unittest.TestCase):
    def _run(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_rig1_cli_modes_and_symlink_confinement(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-rig1-cli-") as tmp:
            tmp_path = Path(tmp)
            rc, out, err = self._run(["acms-v2", "--rig1", "--output-dir", str(tmp_path / "a"), "--json"])
            self.assertEqual(rc, 0, err)
            doc = json.loads(out)
            self.assertEqual(doc["schema"], ACMS_V2_RIG1_SCHEMA)
            self.assertEqual(doc["recordAnalysis"]["dataProvenance"], RIG1_SYNTHETIC_PROVENANCE)

            csv_path = tmp_path / "runs.csv"
            csv_path.write_text(rig1_records_to_csv(synthetic_rig1_records()[:10]), encoding="ascii")
            drawings = tmp_path / "dwg"
            rc, out, err = self._run(
                ["acms-v2", "--rig1", "--rig1-data", str(csv_path), "--drawings-out", str(drawings),
                 "--output-dir", str(tmp_path / "b"), "--json"]
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(json.loads(out)["recordAnalysis"]["dataProvenance"], RIG1_USER_PROVENANCE)
            for name in RIG1_DRAWING_FILES:
                self.assertEqual((drawings / name).read_bytes(), (PKG / "drawings" / name).read_bytes())

            # Leaf symlink & parent symlink confinement
            leaf_link = tmp_path / "leaf.csv"
            leaf_link.symlink_to(csv_path)
            real_sub = tmp_path / "real_sub"
            real_sub.mkdir()
            (real_sub / "in.csv").write_text(rig1_records_to_csv(synthetic_rig1_records()[:2]), encoding="ascii")
            sym_parent = tmp_path / "sym_parent"
            sym_parent.symlink_to(real_sub)
            for bad_args in (
                ["acms-v2", "--rig1-data", str(csv_path)],
                ["acms-v2", "--rig1", "--rig2"],
                ["acms-v2", "--rig1", "--physics"],
                ["acms-v2", "--rig1", "--studio"],
                ["acms-v2", "--rig1", "--check"],
                ["acms-v2", "--rig1", "--rig1-data", str(leaf_link)],
                ["acms-v2", "--rig1", "--rig1-data", str(sym_parent / "in.csv")],
                ["acms-v2", "--rig1", "--drawings-out", str(sym_parent / "out_dwg")],
                ["acms-v2", "--rig1", "--rig1-data", str(tmp_path / "missing.csv")],
            ):
                rc, _, _ = self._run(bad_args)
                self.assertEqual(rc, 2, f"expected fail-closed exit 2 for {bad_args}")


if __name__ == "__main__":
    unittest.main()

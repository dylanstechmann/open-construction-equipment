# SPDX-License-Identifier: Apache-2.0
"""Unit tests for ACMS-V2 Rig 4 (M-SERVE holonomic prototype & 2.70x1.50 m spine mock bay)."""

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
from open_construction_equipment.acms_v2_rig4 import (
    ACMS_V2_RIG4_SCHEMA,
    RIG4_L9_ARRAY,
    RIG4_RECORD_FIELDS,
    RIG4_SYNTHETIC_PROVENANCE,
    RIG4_USER_PROVENANCE,
    analyze_rig4_records,
    build_rig4_test_matrix,
    parse_rig4_csv,
    rig4_acceptance_gates,
    rig4_records_to_csv,
    run_acms_v2_rig4_suite,
    solve_rig4_bench_mechanics,
    synthetic_rig4_records,
)
from open_construction_equipment.acms_v2_rig4_drawings import RIG4_DRAWING_FILES, render_rig4_drawings
from open_construction_equipment.bom import summarize_bom
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

ROOT = repository_root()
PKG = ROOT / "hardware/acms-v2-rig4-mserve-spine"


class Rig4BenchMechanicsTests(unittest.TestCase):
    def test_spine_clearances_outrigger_jetter_and_t10_tow_mechanics(self) -> None:
        mech = solve_rig4_bench_mechanics()
        self.assertEqual(mech["analysisId"], "AN-V2R4-001A")
        self.assertEqual(mech["mockBayEnvelope_m"], [3.6, 2.2, 2.7])
        self.assertEqual(mech["mServeEnvelope_m"], [0.85, 0.6, 1.4])

        clr = mech["spineClearancesAndAnchors"]
        self.assertAlmostEqual(clr["mServePlanDiagonal_m"], 1.04043, places=4)
        self.assertGreater(clr["turnNode120PerSideClearance_m"], 0.075)
        self.assertAlmostEqual(clr["aisle150SideApproachMargin_m"], 0.30, places=3)
        self.assertAlmostEqual(clr["overheadClearance180Blade_m"], 0.405, places=3)
        self.assertGreater(clr["m12SpineAnchorSF"], 9.0)
        self.assertTrue(clr["meetsZeroClashAndAnchorGates"])

        st = mech["outriggerStabilityAndBearing"]
        self.assertEqual(st["approachOrientation"], "side_approach_0p60m_face_toward_bay")
        self.assertAlmostEqual(st["sideApproachWheelTrack_m"], 0.42, places=3)
        self.assertAlmostEqual(st["bayHeight_m"], 1.55, places=2)
        self.assertAlmostEqual(st["outriggerExtendAheadOfAxle_m"], 0.60, places=2)
        self.assertTrue(st["cartridgeInsideSupportPolygon"])
        self.assertGreater(st["dynamicTipSF"], 1.80)
        self.assertLess(st["floorPadBearing_MPa"], 0.25)
        self.assertTrue(st["meetsStabilityAndBearingGates"])

        # Zero-mass cartridge & short outrigger (outside polygon) keep non-negative moments & valid schema
        unloaded = solve_rig4_bench_mechanics(cartridge_mass_kg=0.0)
        self.assertGreater(unloaded["outriggerStabilityAndBearing"]["dynamicTipSF"], 2.0)
        short_out = solve_rig4_bench_mechanics(outrigger_extend_m=0.05)
        self.assertFalse(short_out["outriggerStabilityAndBearing"]["cartridgeInsideSupportPolygon"])
        self.assertGreaterEqual(short_out["outriggerStabilityAndBearing"]["restoringMoment_Nm"], 0.0)
        self.assertFalse(short_out["outriggerStabilityAndBearing"]["meetsStabilityAndBearingGates"])

        jet = mech["microJetterBranchDrain"]
        self.assertGreater(jet["bendClearanceRatio"], 1.7)
        self.assertLessEqual(jet["operatingPressure_MPa"], jet["pprPipeSafeCeiling_MPa"])
        self.assertGreater(jet["hoseDarcyPressureDrop_MPa"], 1.5)
        self.assertLess(jet["effectiveNozzlePressure_MPa"], jet["operatingPressure_MPa"])
        self.assertGreater(jet["capstanMultiplier2x90Deg"], 1.8)
        self.assertGreater(jet["propulsionThrustSF"], 1.9)
        self.assertTrue(jet["meetsDrainJetterGates"])

        tow = mech["t10StrandedTowRecovery"]
        self.assertAlmostEqual(tow["towedCombinedMass_kg"], 470.0, places=1)
        self.assertLess(tow["rescueNetDrawbarPull_N"], 1350.0)
        self.assertGreater(tow["towTractionSF"], 3.0)
        self.assertLessEqual(tow["totalRecoveryDuration_s"], 300.0)
        self.assertTrue(tow["meetsT10RecoveryGates"])

    def test_invalid_inputs_fail_closed(self) -> None:
        for bad in (
            {"cartridge_mass_kg": float("nan")},
            {"floor_slope_deg": 25.0},
            {"elbow_count_90deg": -1},
            {"elbow_count_90deg": True},
            {"jetter_pressure_pa": 0.0},
        ):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                solve_rig4_bench_mechanics(**bad)


class Rig4MatrixAndAnalyzerTests(unittest.TestCase):
    def test_l9_orthogonality_and_mission_schedule(self) -> None:
        for i, j in itertools.combinations(range(4), 2):
            self.assertEqual(len({(row[i], row[j]) for row in RIG4_L9_ARRAY}), 9)
        matrix = build_rig4_test_matrix()
        self.assertEqual(len(matrix["l9SwapRuns"]), 9)
        self.assertEqual(len(matrix["missionRuns"]), 15)
        self.assertEqual(matrix["phase1TotalRecords"], 18)
        self.assertEqual(matrix["phase2TotalRecords"], 15)
        self.assertEqual(matrix["totalAuditedRecords"], 33)

    def test_csv_round_trip_and_strict_parsing(self) -> None:
        records = synthetic_rig4_records()
        self.assertEqual(len(records), 33)
        self.assertEqual(parse_rig4_csv(rig4_records_to_csv(records)), records)
        one = rig4_records_to_csv(records[:1])
        hdr, row_line = one.strip().splitlines()
        cols = row_line.split(",")

        def _mut(idx: int, val: str) -> str:
            c = list(cols)
            c[idx] = val
            return hdr + "\n" + ",".join(c) + "\n"

        with self.assertRaises(ConfigError):
            parse_rig4_csv("")
        with self.assertRaises(ConfigError):
            parse_rig4_csv(one.replace("phase,", "phases,", 1))
        with self.assertRaises(ConfigError):
            parse_rig4_csv(one.rstrip("\n") + ",extra\n")
        with self.assertRaises(ConfigError):
            parse_rig4_csv(_mut(RIG4_RECORD_FIELDS.index("outrigger_preloaded"), "maybe"))
        with self.assertRaises(ConfigError):
            parse_rig4_csv(_mut(RIG4_RECORD_FIELDS.index("wall_contacts"), "0.5"))
        with self.assertRaises(ConfigError):
            parse_rig4_csv(_mut(RIG4_RECORD_FIELDS.index("dynamic_tip_sf"), "nan"))
        with self.assertRaises(ConfigError):
            parse_rig4_csv(hdr + '\n"unclosed,quote\n')

    def test_analyzer_rejects_bad_records_and_detects_failures(self) -> None:
        records = synthetic_rig4_records()
        with self.assertRaises(ConfigError):
            analyze_rig4_records([], provenance=RIG4_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig4_records(records, provenance="untrusted")
        with self.assertRaises(ConfigError):
            analyze_rig4_records(records + [dict(records[0])], provenance=RIG4_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig4_records([dict(records[0], mission_type="unknown")], provenance=RIG4_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig4_records([dict(records[0], drain_flow_restored_pct=105.0)], provenance=RIG4_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig4_records([dict(records[0], cartridge_mass_kg=300.0)], provenance=RIG4_USER_PROVENANCE)
        # Cross-mission replicate mixing under same run_id must be rejected
        drain_rec = next(r for r in records if r["mission_type"] == "drain_micro_jetter")
        with self.assertRaises(ConfigError):
            analyze_rig4_records(
                [drain_rec, dict(drain_rec, replicate=2, mission_type="t10_tow_recovery")],
                provenance=RIG4_USER_PROVENANCE,
            )

        # Heavy swap violation: un-preloaded outrigger, live voltage > 1 V, high spill, slow SSCB
        bad_swap = [
            dict(
                records[0],
                cartridge_mass_kg=250.0,
                outrigger_preloaded=False,
                wall_contacts=1,
                residual_bus_V=48.0,
                spill_mL=6.5,
                sscb_trip_us=85.0,
                insulation_500V_MOhm=20.0,
            )
        ]
        res = analyze_rig4_records(bad_swap, provenance=RIG4_USER_PROVENANCE)
        self.assertFalse(res["allRunsPassAllGates"])
        self.assertFalse(res["missionSummary"]["allThreeMissionTypesVerified"])
        gs = res["runs"][0]["gateStatus"]
        self.assertEqual(gs["zeroClashNavigation"], "FAIL")
        self.assertEqual(gs["outriggerStabilityAndBearing"], "FAIL")
        self.assertEqual(gs["swapTimeProveDeadAndSpill"], "FAIL")
        self.assertEqual(gs["postSwapSscbAndHydronic"], "FAIL")
        self.assertEqual(gs["microJetterDrainClear"], "NOT_APPLICABLE")
        self.assertEqual(gs["t10StrandedTowRecovery"], "NOT_APPLICABLE")

        # Zeroed telemetry (swap_duration_s=0, sscb_trip_us=0, pe_resistance_ohm=0) must fail
        zero_swap = analyze_rig4_records(
            [dict(records[0], swap_duration_s=0.0, sscb_trip_us=0.0, pe_resistance_ohm=0.0)],
            provenance=RIG4_USER_PROVENANCE,
        )
        self.assertEqual(zero_swap["runs"][0]["gateStatus"]["swapTimeProveDeadAndSpill"], "FAIL")
        self.assertEqual(zero_swap["runs"][0]["gateStatus"]["postSwapSscbAndHydronic"], "FAIL")

        # Drain & tow mission violations (including outrigger deployed during T10 tow!)
        bad_drain = analyze_rig4_records(
            [dict(drain_rec, jetter_pressure_MPa=20.0, drain_flow_restored_pct=80.0)],
            provenance=RIG4_USER_PROVENANCE,
        )
        self.assertEqual(bad_drain["runs"][0]["gateStatus"]["microJetterDrainClear"], "FAIL")
        self.assertEqual(bad_drain["runs"][0]["gateStatus"]["swapTimeProveDeadAndSpill"], "NOT_APPLICABLE")

        tow_rec = next(r for r in records if r["mission_type"] == "t10_tow_recovery")
        self.assertFalse(tow_rec["outrigger_preloaded"])
        bad_tow = analyze_rig4_records(
            [dict(tow_rec, tow_duration_s=720.0, outrigger_preloaded=True)],
            provenance=RIG4_USER_PROVENANCE,
        )
        self.assertEqual(bad_tow["runs"][0]["gateStatus"]["t10StrandedTowRecovery"], "FAIL")
        self.assertEqual(bad_tow["runs"][0]["gateStatus"]["outriggerStabilityAndBearing"], "FAIL")

    def test_acceptance_gates_are_assumed_unreviewed(self) -> None:
        gates = rig4_acceptance_gates()
        self.assertEqual(len(gates), 6)
        self.assertTrue(all(g["status"] == "ASSUMED_TARGET_UNREVIEWED" for g in gates))


class Rig4SchemaArtifactsAndCliTests(unittest.TestCase):
    def test_suite_is_deterministic_epistemically_honest_and_schema_strict(self) -> None:
        a = run_acms_v2_rig4_suite()
        b = run_acms_v2_rig4_suite()
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(a["schema"], ACMS_V2_RIG4_SCHEMA)
        self.assertEqual(a["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
        self.assertEqual(a["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(a["reviewStatus"], "UNREVIEWED")
        self.assertIs(a["physicalValidationPerformed"], False)
        self.assertEqual(a["recordAnalysis"]["dataProvenance"], RIG4_SYNTHETIC_PROVENANCE)
        self.assertTrue(a["recordAnalysis"]["allRunsPassAllGates"])

        schema = load_json(ROOT / "schemas/acms-v2-rig4-result.schema.json")
        self.assertIs(schema["additionalProperties"], False)
        _assert_no_open_schema_objects(schema, "acms-v2-rig4-result.schema.json")
        self.assertEqual(set(schema["required"]), set(a))
        _validate_against_local_schema(a, schema, schema.get("$defs", {}), "rig4")
        user = run_acms_v2_rig4_suite(synthetic_rig4_records()[:2])
        _validate_against_local_schema(user, schema, schema.get("$defs", {}), "rig4-user")

    def test_committed_artifacts_bom_design_inputs_and_cli(self) -> None:
        for name, text in render_rig4_drawings().items():
            self.assertTrue(text.isascii())
            self.assertEqual((PKG / "drawings" / name).read_bytes(), text.encode("ascii"))
        self.assertEqual(set(RIG4_DRAWING_FILES), set(render_rig4_drawings()))
        example = ROOT / "examples/acms-v2-rig4/synthetic-self-test-records.csv"
        self.assertEqual(example.read_bytes(), rig4_records_to_csv(synthetic_rig4_records()).encode("ascii"))
        template = (PKG / "protocol/run-record-template.csv").read_text(encoding="ascii").strip()
        self.assertEqual(template, ",".join(RIG4_RECORD_FIELDS))
        bom_summary = summarize_bom(PKG / "bom/acms-v2-rig4-bom.csv")
        self.assertEqual(bom_summary["platform"], "ACMS-V2-RIG4-MSERVE-SPINE")
        self.assertGreaterEqual(bom_summary["itemCount"], 12)
        design = load_json(PKG / "design-inputs.json")
        self.assertEqual(design["platform"], "ACMS-V2-RIG4-MSERVE-SPINE")

        with tempfile.TemporaryDirectory(prefix="oce-rig4-cli-") as tmp:
            out_dir = Path(tmp) / "out"
            dwg_dir = Path(tmp) / "dwgs"
            csv_path = Path(tmp) / "user.csv"
            csv_path.write_text(rig4_records_to_csv(synthetic_rig4_records()[:2]), encoding="ascii")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main([
                    "acms-v2", "--rig4", "--rig4-data", str(csv_path),
                    "--drawings-out", str(dwg_dir), "--output-dir", str(out_dir), "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["recordAnalysis"]["dataProvenance"], RIG4_USER_PROVENANCE)
            self.assertEqual(payload["recordAnalysis"]["recordCount"], 2)
            for name in RIG4_DRAWING_FILES:
                self.assertTrue((dwg_dir / name).is_file())
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(["acms-v2", "--rig4-data", str(csv_path)]), 2)

    def test_cpp17_rig4_host_tests_pass(self) -> None:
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
        self.assertIn("acms_v2_rig4_spine_maintenance_tests", proc.stdout)


if __name__ == "__main__":
    unittest.main()

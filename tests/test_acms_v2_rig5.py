# SPDX-License-Identifier: Apache-2.0
"""Unit tests for ACMS-V2 Rig 5 (1:1 closed-loop room & unbonded PT seismic/vault proof bay)."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.acms_v2_rig5 import (
    ACMS_V2_RIG5_SCHEMA,
    RIG5_RECORD_FIELDS,
    RIG5_SYNTHETIC_PROVENANCE,
    RIG5_USER_PROVENANCE,
    analyze_rig5_records,
    build_rig5_test_matrix,
    parse_rig5_csv,
    rig5_acceptance_gates,
    rig5_records_to_csv,
    run_acms_v2_rig5_suite,
    solve_rig5_room_mechanics,
    synthetic_rig5_records,
)
from open_construction_equipment.acms_v2_rig5_drawings import RIG5_DRAWING_FILES, render_rig5_drawings
from open_construction_equipment.bom import summarize_bom
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

ROOT = repository_root()
PKG = ROOT / "hardware/acms-v2-rig5-closed-loop-room"


class Rig5MechanicsTests(unittest.TestCase):
    def test_coupled_3pier_pt_rocking_and_vault_mechanics(self) -> None:
        mech = solve_rig5_room_mechanics()
        self.assertEqual(mech["analysisId"], "AN-V2R5-001A")
        self.assertEqual(mech["proofRoomEnvelope_m"], [6.0, 4.5, 3.8])
        self.assertEqual(mech["livingRoomClear_m"], [3.80, 3.80, 2.70])
        w = mech["coupledPtRockingWall"]
        self.assertEqual(w["coupledPierCount"], 3)
        self.assertAlmostEqual(w["wallHeight_m"], 2.70, places=2)
        self.assertAlmostEqual(w["unbondedTendonLength_m"], 2.90, places=2)
        self.assertAlmostEqual(w["initialPrestressRatio"], 0.28, places=2)
        self.assertAlmostEqual(w["pierLength_m"], 1.50, places=2)
        self.assertLessEqual(w["mcePeakTendonStress_MPa"], w["ptElasticLimit_MPa"])
        self.assertGreater(w["selfCenteringRatioLambdaC"], 2.0)
        self.assertLessEqual(w["estimatedResidualDrift_pct"], 0.15)
        self.assertLessEqual(w["mceToeShoeBearing_MPa"], 14.0)
        self.assertGreater(w["mceSlidingVsRockingSF"], 2.0)
        self.assertTrue(w["meetsSeismicRockingGates"])

        # C-2 regression: real physical toe-shoe bearing scales with N_tot and MUST fail on overload!
        overload = solve_rig5_room_mechanics(initial_prestress_ratio=0.70, strands_per_pier=8, max_mce_drift_pct=5.0)
        self.assertGreater(overload["coupledPtRockingWall"]["mceToeShoeBearing_MPa"], 14.0)
        self.assertFalse(overload["coupledPtRockingWall"]["meetsSeismicRockingGates"])

        # M-2 regression: extreme axial load clamps a_0 so Lambda_c stays positive; max_mce_drift_pct<2 is monotonic
        clamped = solve_rig5_room_mechanics(strands_per_pier=30, block_ucs_pa=5.0e6, initial_prestress_ratio=0.70)
        self.assertGreater(clamped["coupledPtRockingWall"]["selfCenteringRatioLambdaC"], 0.0)
        low_drift = solve_rig5_room_mechanics(max_mce_drift_pct=1.0)
        drifts = [row["drift_pct"] for row in low_drift["coupledPtRockingWall"]["driftSweep"]]
        self.assertEqual(drifts, sorted(set(drifts)))
        self.assertEqual(drifts[-1], 1.0)

        # M-1 regression: high downward seismic thrust exceeds ULS thrust on springing ties
        hi_seis = solve_rig5_room_mechanics(seismic_horiz_g=0.80, seismic_vert_uplift_g=0.30)
        self.assertGreater(
            hi_seis["funicularVaultAndTies"]["springingTiePeakDemand_kN_per_m"],
            hi_seis["funicularVaultAndTies"]["ulsHorizontalThrust_kN_per_m"],
        )

        # Monolithic single 4.50 m pier (coupled_pier_count=1) must truthfully yield PT strand at 2.5% drift!
        mono = solve_rig5_room_mechanics(coupled_pier_count=1)
        self.assertFalse(mono["coupledPtRockingWall"]["meetsSeismicRockingGates"])
        self.assertGreater(
            mono["coupledPtRockingWall"]["mcePeakTendonStress_MPa"],
            mono["coupledPtRockingWall"]["ptElasticLimit_MPa"],
        )

        v = mech["funicularVaultAndTies"]
        self.assertTrue(v["asymmetricWithinMiddleThird"])
        self.assertGreater(v["ulsVaultCompressionSF"], 40.0)
        self.assertGreater(v["seismicGeometricStabilitySF"], 1.50)
        self.assertGreater(v["springingTieSF"], 2.0)
        self.assertTrue(v["meetsVaultAndTieGates"])

    def test_invalid_inputs_fail_closed(self) -> None:
        for bad in (
            {"room_wall_length_m": float("nan")},
            {"coupled_pier_count": 0},
            {"coupled_pier_count": True},
            {"initial_prestress_ratio": 0.90},
            {"max_mce_drift_pct": 10.0},
            {"seismic_vert_uplift_g": 0.95},
        ):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                solve_rig5_room_mechanics(**bad)


class Rig5MatrixAndAnalyzerTests(unittest.TestCase):
    def test_matrix_csv_round_trip_and_strict_parsing(self) -> None:
        matrix = build_rig5_test_matrix()
        self.assertEqual(matrix["totalAuditedRecords"], 22)
        records = synthetic_rig5_records()
        self.assertEqual(len(records), 22)
        self.assertEqual(parse_rig5_csv(rig5_records_to_csv(records)), records)
        one = rig5_records_to_csv(records[:1])
        hdr, row_line = one.strip().splitlines()
        cols = row_line.split(",")

        def _mut(idx: int, val: str) -> str:
            c = list(cols)
            c[idx] = val
            return hdr + "\n" + ",".join(c) + "\n"

        with self.assertRaises(ConfigError):
            parse_rig5_csv("")
        with self.assertRaises(ConfigError):
            parse_rig5_csv(one.replace("phase,", "phases,", 1))
        with self.assertRaises(ConfigError):
            parse_rig5_csv(one.rstrip("\n") + ",extra\n")
        with self.assertRaises(ConfigError):
            parse_rig5_csv(_mut(RIG5_RECORD_FIELDS.index("safe_hold_triggered"), "maybe"))
        with self.assertRaises(ConfigError):
            parse_rig5_csv(_mut(RIG5_RECORD_FIELDS.index("peak_pt_stress_MPa"), "nan"))
        with self.assertRaises(ConfigError):
            parse_rig5_csv(_mut(RIG5_RECORD_FIELDS.index("replicate"), "1.5"))
        with self.assertRaises(ConfigError):
            parse_rig5_csv(hdr + '\n"unclosed,quote\n')
        with self.assertRaises(ConfigError):
            parse_rig5_csv(one.replace("R5-BLD-01", "R5-BLD-\u00e9"))

    def test_analyzer_anti_spoofing_and_failure_detection(self) -> None:
        records = synthetic_rig5_records()
        with self.assertRaises(ConfigError):
            analyze_rig5_records([], provenance=RIG5_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig5_records(records, provenance="untrusted")
        with self.assertRaises(ConfigError):
            analyze_rig5_records(records + [dict(records[0])], provenance=RIG5_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig5_records([dict(records[0], intact_block_recovery_pct=105.0)], provenance=RIG5_USER_PROVENANCE)
        # Reject fault_* scenario spoofing outside fault_check phase
        with self.assertRaises(ConfigError):
            analyze_rig5_records([dict(records[0], scenario_code="fault_spoof")], provenance=RIG5_USER_PROVENANCE)
        flt = next(r for r in records if r["phase"] == "fault_check")
        with self.assertRaises(ConfigError):
            analyze_rig5_records([dict(flt, scenario_code="normal_code")], provenance=RIG5_USER_PROVENANCE)

        # Subset without fault_check must NOT pass testedInRecords via synthetic leakage
        sub = analyze_rig5_records([records[0]], provenance=RIG5_USER_PROVENANCE)
        self.assertFalse(sub["ptAndZoneFaultFailClosedCheck"]["testedInRecords"])
        self.assertFalse(sub["closedLoopSummary"]["allThreeClosedLoopPhasesVerified"])

        # Seeded seismic & repair failures detected cleanly
        sei_mce = next(r for r in records if r["run_id"] == "R5-SEI-06")
        bad_sei = analyze_rig5_records(
            [dict(sei_mce, peak_pt_stress_MPa=1650.0, residual_drift_pct=0.40)],
            provenance=RIG5_USER_PROVENANCE,
        )
        self.assertEqual(bad_sei["runs"][0]["gateStatus"]["unbondedPtSeismicSelfCentering"], "FAIL")

        rep = next(r for r in records if r["run_id"] == "R5-REP-01")
        bad_rep = analyze_rig5_records(
            [dict(rep, wall_demolition_events=1, residual_bus_V=48.0, repair_duration_s=0.0)],
            provenance=RIG5_USER_PROVENANCE,
        )
        self.assertEqual(bad_rep["runs"][0]["gateStatus"]["liveRoomAutonomousRepair"], "FAIL")

        # M-4 regression: non-string run_id raises ConfigError (not AttributeError)
        with self.assertRaises(ConfigError):
            analyze_rig5_records([dict(records[0], run_id=123)], provenance=RIG5_USER_PROVENANCE)

        # H-2 regressions: (1) repeated minimal scenarios + zero-stimulus fault cannot spoof closed-loop verification;
        # (2) unrecognized seismic_vault scenario fails closed; (3) zero-first-replicate toe_bearing fails closed.
        b0 = records[0]
        dis = next(r for r in records if r["scenario_code"] == "full_dry_disassembly_restack")
        clog = next(r for r in records if r["scenario_code"] == "seeded_dn40_branch_drain_clog")
        spoof_rows = (
            [dict(b0, run_id=f"SB-{i}") for i in range(6)]
            + [dict(dis, run_id=f"SS-{i}") for i in range(9)]
            + [dict(clog, run_id=f"SR-{i}") for i in range(6)]
            + [dict(flt, run_id="SF-1", scenario_code="fault_dummy", peak_pt_stress_MPa=0.0, safe_hold_triggered=True)]
        )
        spoof = analyze_rig5_records(spoof_rows, provenance=RIG5_USER_PROVENANCE)
        self.assertFalse(spoof["ptAndZoneFaultFailClosedCheck"]["failsClosedAsRequired"])
        self.assertFalse(spoof["closedLoopSummary"]["allThreeClosedLoopPhasesVerified"])

        unk_sei = analyze_rig5_records(
            [dict(sei_mce, scenario_code="custom_seismic_bypass", wall_demolition_events=0)],
            provenance=RIG5_USER_PROVENANCE,
        )
        self.assertFalse(unk_sei["runs"][0]["allGatesPass"])

        zero_rep = analyze_rig5_records(
            [dict(sei_mce, replicate=1, toe_bearing_MPa=0.0), dict(sei_mce, replicate=2, toe_bearing_MPa=8.0)],
            provenance=RIG5_USER_PROVENANCE,
        )
        self.assertEqual(zero_rep["runs"][0]["gateStatus"]["unbondedPtSeismicSelfCentering"], "FAIL")

        # R2-M5 regression: spill >= 5.0 mL on DN40 drain clog repair MUST fail liveRoomAutonomousRepair
        bad_drain = analyze_rig5_records([dict(clog, spill_mL=50.0)], provenance=RIG5_USER_PROVENANCE)
        self.assertEqual(bad_drain["runs"][0]["gateStatus"]["liveRoomAutonomousRepair"], "FAIL")

        # R2-H1 regression: 2-replicate fault_check with zero stimulus on replicate 2 MUST fail closed
        flt_mix = analyze_rig5_records(
            [dict(flt, replicate=1), dict(flt, replicate=2, peak_pt_stress_MPa=0.0, safe_hold_triggered=True)],
            provenance=RIG5_USER_PROVENANCE,
        )
        self.assertFalse(flt_mix["ptAndZoneFaultFailClosedCheck"]["failsClosedAsRequired"])

    def test_acceptance_gates_are_assumed_unreviewed(self) -> None:
        gates = rig5_acceptance_gates()
        self.assertEqual(len(gates), 6)
        self.assertTrue(all(g["status"] == "ASSUMED_TARGET_UNREVIEWED" for g in gates))


class Rig5SchemaArtifactsAndCliTests(unittest.TestCase):
    def test_suite_deterministic_honest_and_schema_strict(self) -> None:
        a = run_acms_v2_rig5_suite()
        b = run_acms_v2_rig5_suite()
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(a["schema"], ACMS_V2_RIG5_SCHEMA)
        self.assertEqual(a["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
        self.assertEqual(a["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(a["reviewStatus"], "UNREVIEWED")
        self.assertIs(a["physicalValidationPerformed"], False)
        self.assertTrue(a["recordAnalysis"]["allRunsPassAllGates"])
        self.assertTrue(a["recordAnalysis"]["closedLoopSummary"]["allThreeClosedLoopPhasesVerified"])
        self.assertTrue(a["recordAnalysis"]["ptAndZoneFaultFailClosedCheck"]["failsClosedAsRequired"])

        schema = load_json(ROOT / "schemas/acms-v2-rig5-result.schema.json")
        self.assertIs(schema["additionalProperties"], False)
        _assert_no_open_schema_objects(schema, "acms-v2-rig5-result.schema.json")
        self.assertEqual(set(schema["required"]), set(a))
        _validate_against_local_schema(a, schema, schema.get("$defs", {}), "rig5")
        user = run_acms_v2_rig5_suite(synthetic_rig5_records()[:2])
        _validate_against_local_schema(user, schema, schema.get("$defs", {}), "rig5-user")

    def test_committed_artifacts_bom_design_inputs_and_cli(self) -> None:
        for name, text in render_rig5_drawings().items():
            self.assertTrue(text.isascii())
            self.assertEqual((PKG / "drawings" / name).read_bytes(), text.encode("ascii"))
        self.assertEqual(set(RIG5_DRAWING_FILES), set(render_rig5_drawings()))
        example = ROOT / "examples/acms-v2-rig5/synthetic-self-test-records.csv"
        self.assertEqual(example.read_bytes(), rig5_records_to_csv(synthetic_rig5_records()).encode("ascii"))
        template = (PKG / "protocol/run-record-template.csv").read_text(encoding="ascii").strip()
        self.assertEqual(template, ",".join(RIG5_RECORD_FIELDS))
        bom_summary = summarize_bom(PKG / "bom/acms-v2-rig5-bom.csv")
        self.assertEqual(bom_summary["platform"], "ACMS-V2-RIG5-CLOSED-LOOP-ROOM")
        self.assertGreaterEqual(bom_summary["itemCount"], 12)
        design = load_json(PKG / "design-inputs.json")
        self.assertEqual(design["platform"], "ACMS-V2-RIG5-CLOSED-LOOP-ROOM")

        with tempfile.TemporaryDirectory(prefix="oce-rig5-cli-") as tmp:
            out_dir = Path(tmp) / "out"
            dwg_dir = Path(tmp) / "dwgs"
            csv_path = Path(tmp) / "user.csv"
            csv_path.write_text(rig5_records_to_csv(synthetic_rig5_records()[:2]), encoding="ascii")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main([
                    "acms-v2", "--rig5", "--rig5-data", str(csv_path),
                    "--drawings-out", str(dwg_dir), "--output-dir", str(out_dir), "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["recordAnalysis"]["dataProvenance"], RIG5_USER_PROVENANCE)
            self.assertEqual(payload["recordAnalysis"]["recordCount"], 2)
            for name in RIG5_DRAWING_FILES:
                self.assertTrue((dwg_dir / name).is_file())
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(["acms-v2", "--rig5-data", str(csv_path)]), 2)

    def test_cpp17_rig5_host_tests_pass(self) -> None:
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
        self.assertIn("acms_v2_rig5_room_closed_loop_tests", proc.stdout)


if __name__ == "__main__":
    unittest.main()

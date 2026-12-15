# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the ACMS-V2 Rig 2 bench die mechanics, test matrix, analyzer, drawings and CLI."""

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
from open_construction_equipment.acms_v2_rig2 import (
    L9_ARRAY,
    RECORD_FIELDS,
    SYNTHETIC_PROVENANCE,
    USER_PROVENANCE,
    acceptance_gates,
    analyze_rig2_records,
    build_rig2_test_matrix,
    evaluate_rig2_press_classes,
    fit_heckel,
    heckel_relative_density,
    parse_rig2_csv,
    rig2_records_to_csv,
    run_acms_v2_rig2_suite,
    simulate_rig2b_ewma_trim,
    solve_rig2_die_mechanics,
    solve_rig2b_adjustable_wall_and_hollow_core,
    synthetic_rig2_records,
)
from open_construction_equipment.acms_v2_rig2_drawings import RIG2_DRAWING_FILES, render_rig2_drawings
from open_construction_equipment.bom import summarize_bom
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

ROOT = repository_root()
PKG = ROOT / "hardware/acms-v2-rig2-mpress-die"


class Rig2DieMechanicsTests(unittest.TestCase):
    def test_die_mechanics_match_documented_screen(self) -> None:
        die = solve_rig2_die_mechanics()
        self.assertAlmostEqual(die["pressForce_N"], 450000.0, places=1)
        self.assertAlmostEqual(die["fillDepth_m"], 0.195, places=6)
        self.assertAlmostEqual(die["pressStroke_m"], 0.045, places=6)
        self.assertAlmostEqual(die["coupon"]["mass_kg"], 7.425, places=4)
        self.assertAlmostEqual(die["idealSpecificEnergy_kWh_per_t"], 0.3788, places=4)
        self.assertAlmostEqual(
            die["idealSpecificEnergy_kWh_per_t"], die["fullScaleParityIdealSpecificEnergy_kWh_per_t"], places=3
        )
        self.assertTrue(die["wallDesignCaseK0"]["withinCyclicAllowable"])
        self.assertTrue(die["wallHydrostaticUpperBound"]["withinCyclicAllowable"])
        self.assertLess(die["wallDesignCaseK0"]["stripMidspanDeflection_m"], 0.00006)
        self.assertAlmostEqual(die["ejectionLubricated"]["fractionOfPressForce"], 0.0864, places=4)
        self.assertAlmostEqual(die["ejectionDry"]["fractionOfPressForce"], 0.18, places=4)
        budget = die["springbackBudget"]
        self.assertAlmostEqual(budget["compensatedCavitySide_m"], 0.149626, places=6)
        self.assertAlmostEqual(budget["scatterToToleranceRatio"], 3.75, places=2)
        self.assertFalse(budget["meetsDimensionTolerance"])
        self.assertEqual(budget["status"], "OPEN_REQUIRES_RIG2_MEASUREMENT")
        self.assertAlmostEqual(die["lowerPusherBolsterBearing_Pa"], 20.0e6, delta=100.0)
        self.assertAlmostEqual(die["dieRingEjectionBearingDry_Pa"], 2.664e6, delta=1e4)

    def test_rig2b_split_wedge_hollow_core_and_ewma_trim(self) -> None:
        r2b = solve_rig2b_adjustable_wall_and_hollow_core()
        w = r2b["splitWedgeAdjustableWall"]
        self.assertAlmostEqual(w["wedgeAngle_deg"], 5.0, places=3)
        self.assertGreater(w["selfLockingSafetyFactor"], 1.5)
        self.assertTrue(w["zeroBackdriveUnder20MPa"])
        rel = r2b["postUnloadWallReleaseEjection"]
        self.assertAlmostEqual(rel["ejectionForceReductionPct"], 85.0, places=1)
        self.assertAlmostEqual(rel["wedgePullForcePerWall_N"], 15542.0, delta=25.0)
        self.assertAlmostEqual(rel["wedgeBreakawayPull1p5xPerWall_N"], 23313.0, delta=40.0)
        self.assertAlmostEqual(rel["releaseActuatorCapacityPerWall_N"], 40000.0, delta=1.0)
        self.assertTrue(rel["actuatorAdequateForRelease"])
        self.assertGreater(rel["releaseActuatorSafetyFactor"], 1.7)
        hc = r2b["hollowCoreAndInterlockInsertModeB"]
        self.assertEqual(hc["corePinCount"], 1)
        self.assertAlmostEqual(hc["corePinMeanDiameter_m"], 0.100134, places=5)
        self.assertGreaterEqual(hc["minEarthWebThickness_m"], 0.024)
        self.assertTrue(hc["meetsMin20mmEarthWeb"])
        self.assertAlmostEqual(hc["voidFraction"], 0.35, places=4)
        self.assertAlmostEqual(hc["compactionForceAt20MPa_N"], 292500.0, delta=50.0)
        self.assertAlmostEqual(hc["interlockShearKeyHeight_m"], 0.015, places=6)
        with self.assertRaises(ConfigError):
            solve_rig2b_adjustable_wall_and_hollow_core(target_void_fraction=0.50)  # < 20 mm earth web rejected

        ewma = simulate_rig2b_ewma_trim()
        self.assertFalse(ewma["fixedDieMeets0p04PctGate"])
        self.assertTrue(ewma["adjustableWallMeets0p04PctGate"])
        self.assertLessEqual(ewma["adjustableWallEwmaThreeSigmaError_pct"], 0.04)
        self.assertGreater(ewma["scatterReductionFactor"], 5.0)
        self.assertEqual(ewma["status"], "CLOSED_IN_SIMULATION_REQUIRES_RIG2B_PHYSICAL_PROOF")

        noisy = simulate_rig2b_ewma_trim(within_batch_sigma_fraction=0.0005)
        self.assertFalse(noisy["adjustableWallMeets0p04PctGate"])
        self.assertEqual(noisy["status"], "OPEN_WITHIN_BATCH_NOISE_EXCEEDS_GATE")

        with self.assertRaises(ConfigError):
            solve_rig2b_adjustable_wall_and_hollow_core(wedge_angle_deg=0.0)
        with self.assertRaises(ConfigError):
            simulate_rig2b_ewma_trim(ewma_gain=0.0)

    def test_press_classes_and_invalid_inputs(self) -> None:
        classes = {row["pressClass"]: row for row in evaluate_rig2_press_classes()}
        self.assertFalse(classes["50 t shop press"]["supportsFullMatrixWithMargin"])
        self.assertLess(classes["50 t shop press"]["maxPressureAt90PctRating_MPa"], 20.0)
        self.assertTrue(classes["100 t shop press"]["supportsFullMatrixWithMargin"])
        for bad in (
            {"cavity_side_m": float("nan")},
            {"cavity_side_m": -0.1},
            {"fill_ratio": 1.0},
            {"lateral_ratio": 1.5},
            {"target_pressure_pa": float("inf")},
            {"wall_thickness_m": True},
        ):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                solve_rig2_die_mechanics(**bad)
        with self.assertRaises(ConfigError):
            evaluate_rig2_press_classes(target_pressure_pa=0.0)


class Rig2MatrixAndAnalyzerTests(unittest.TestCase):
    def test_l9_array_is_orthogonal_and_matrix_counts(self) -> None:
        for i, j in itertools.combinations(range(4), 2):
            self.assertEqual(len({(row[i], row[j]) for row in L9_ARRAY}), 9)
        matrix = build_rig2_test_matrix()
        self.assertEqual(matrix["runCount"], 27)
        self.assertEqual(matrix["couponCount"], 135)
        self.assertEqual(len(matrix["soils"]), 3)
        self.assertEqual(len(matrix["soils"][0]["runs"]), 9)

    def test_heckel_fit_recovers_generating_constants(self) -> None:
        k, a_const = 0.038, 1.0177
        points = [(p, heckel_relative_density(p, k, a_const)) for p in (8.0, 12.0, 16.0, 20.0)]
        fit = fit_heckel(points)
        self.assertIsNotNone(fit)
        assert fit is not None
        self.assertAlmostEqual(fit["K_per_MPa"], k, places=5)
        self.assertAlmostEqual(fit["A"], a_const, places=4)
        self.assertGreater(fit["r2"], 0.999999)
        self.assertIsNone(fit_heckel([(12.0, 0.8), (12.0, 0.81), (12.0, 0.79)]))
        with self.assertRaises(ConfigError):
            fit_heckel([(8.0, 0.8), (12.0, 1.0), (16.0, 0.9)])

    def test_csv_round_trip_and_strict_parsing(self) -> None:
        records = synthetic_rig2_records()
        self.assertEqual(len(records), 135)
        self.assertEqual(parse_rig2_csv(rig2_records_to_csv(records)), records)
        good = rig2_records_to_csv(records[:1])
        with self.assertRaises(ConfigError):
            parse_rig2_csv("")
        with self.assertRaises(ConfigError):
            parse_rig2_csv(good.replace("soil,", "soils,", 1))
        with self.assertRaises(ConfigError):
            parse_rig2_csv(good.replace("0.0,12.0", "abc,12.0", 1))
        with self.assertRaises(ConfigError):
            parse_rig2_csv(good.rstrip("\n") + ",1\n")
        with self.assertRaises(ConfigError):
            parse_rig2_csv(good.replace("149.9996", "nan", 1))

    def test_synthetic_analysis_gates_and_provenance(self) -> None:
        analysis = run_acms_v2_rig2_suite()["recordAnalysis"]
        self.assertEqual(analysis["dataProvenance"], SYNTHETIC_PROVENANCE)
        self.assertEqual(analysis["runCount"], 27)
        self.assertEqual(len(analysis["heckelFits"]), 3)
        for fit in analysis["heckelFits"]:
            self.assertGreater(fit["r2"], 0.98)
        by_run = {(r["soil"], r["runId"]): r for r in analysis["runs"]}
        # Moisture offset widens synthetic dimension scatter; centered runs stay inside the window.
        self.assertEqual(by_run[("sand_dominant", "R5")]["gateStatus"]["dimensionScatter"], "PASS")
        self.assertEqual(by_run[("sand_dominant", "R1")]["gateStatus"]["dimensionScatter"], "FAIL")
        self.assertEqual(by_run[("sand_dominant", "R1")]["gateStatus"]["strength"], "FAIL")
        self.assertTrue(by_run[("gravelly_laterite", "R5")]["allGatesPass"])
        self.assertIn("gravelly_laterite/R5", analysis["passingRuns"])
        self.assertEqual(analysis["passingRunCount"], len(analysis["passingRuns"]))

    def test_analyzer_rejects_bad_records_and_reports_insufficient_replicates(self) -> None:
        records = synthetic_rig2_records()
        with self.assertRaises(ConfigError):
            analyze_rig2_records([], provenance=USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_rig2_records(records, provenance="trust me")
        with self.assertRaises(ConfigError):
            analyze_rig2_records(records + [dict(records[0])], provenance=USER_PROVENANCE)
        bad_soil = dict(records[0], soil="moon_dust")
        with self.assertRaises(ConfigError):
            analyze_rig2_records([bad_soil], provenance=USER_PROVENANCE)
        inconsistent = [dict(records[0]), dict(records[1], pressure_MPa=99.0)]
        with self.assertRaises(ConfigError):
            analyze_rig2_records(inconsistent, provenance=USER_PROVENANCE)
        zero_eject = dict(records[0], eject_force_kN=0.0)
        with self.assertRaises(ConfigError):
            analyze_rig2_records([zero_eject], provenance=USER_PROVENANCE)
        bad_green = dict(records[0], green_strength_MPa=0.0)
        with self.assertRaises(ConfigError):
            analyze_rig2_records([bad_green], provenance=USER_PROVENANCE)
        bad_rep = dict(records[0], replicate=1.5)
        with self.assertRaises(ConfigError):
            analyze_rig2_records([bad_rep], provenance=USER_PROVENANCE)
        neg_stab = dict(records[0], stabilizer_pct=-1.0)
        with self.assertRaises(ConfigError):
            analyze_rig2_records([neg_stab], provenance=USER_PROVENANCE)
        empty_id = dict(records[0], run_id="")
        with self.assertRaises(ConfigError):
            analyze_rig2_records([empty_id], provenance=USER_PROVENANCE)
        # Verify side_b_mm participates in meanSpringback_pct (88bb71d fix)
        sb_shift = [dict(records[0], side_a_mm=150.0, side_b_mm=150.6, cavity_side_mm=150.0)]
        sb_res = analyze_rig2_records(sb_shift, provenance=USER_PROVENANCE)["runs"][0]
        self.assertAlmostEqual(sb_res["meanSpringback_pct"], 0.2, places=4)
        two = analyze_rig2_records(records[:2], provenance=USER_PROVENANCE)
        run = two["runs"][0]
        self.assertEqual(run["gateStatus"]["strength"], "INSUFFICIENT")
        self.assertEqual(run["gateStatus"]["dimensionScatter"], "INSUFFICIENT")
        self.assertIsNone(run["characteristicStrength_MPa"])
        self.assertIsNone(run["heightScatter3Sigma_pct"])
        self.assertFalse(run["allGatesPass"])
        self.assertEqual(two["dataProvenance"], USER_PROVENANCE)

    def test_gate_definitions_are_marked_assumed(self) -> None:
        gates = acceptance_gates()
        self.assertEqual(len(gates), 5)
        self.assertTrue(all(g["basis"] == "ASSUMED_UNREVIEWED" for g in gates))


class Rig2SuiteSchemaAndArtifactTests(unittest.TestCase):
    def test_suite_is_deterministic_epistemically_honest_and_schema_strict(self) -> None:
        a = run_acms_v2_rig2_suite()
        b = run_acms_v2_rig2_suite()
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(a["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
        self.assertEqual(a["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(a["reviewStatus"], "UNREVIEWED")
        self.assertIs(a["physicalValidationPerformed"], False)
        schema = load_json(ROOT / "schemas/acms-v2-rig2-result.schema.json")
        self.assertIs(schema["additionalProperties"], False)
        _assert_no_open_schema_objects(schema, "acms-v2-rig2-result.schema.json")
        self.assertEqual(set(schema["required"]), set(a))
        _validate_against_local_schema(a, schema, schema.get("$defs", {}), "rig2")
        user = run_acms_v2_rig2_suite(synthetic_rig2_records()[:2])
        _validate_against_local_schema(user, schema, schema.get("$defs", {}), "rig2-user")

    def test_committed_artifacts_match_generators(self) -> None:
        for name, text in render_rig2_drawings().items():
            self.assertTrue(text.isascii())
            self.assertEqual((PKG / "drawings" / name).read_bytes(), text.encode("ascii"))
        self.assertEqual(set(RIG2_DRAWING_FILES), set(render_rig2_drawings()))
        self.assertEqual(len(RIG2_DRAWING_FILES), 4)
        bom_summary = summarize_bom(PKG / "bom/acms-v2-rig2-bom.csv")
        self.assertEqual(bom_summary["platform"], "ACMS-V2-RIG2-MPRESS-DIE")
        self.assertGreaterEqual(bom_summary["itemCount"], 17)
        example = ROOT / "examples/acms-v2-rig2/synthetic-self-test-records.csv"
        self.assertEqual(example.read_bytes(), rig2_records_to_csv(synthetic_rig2_records()).encode("ascii"))
        template = (PKG / "protocol/run-record-template.csv").read_text(encoding="ascii").strip()
        self.assertEqual(template, ",".join(RECORD_FIELDS))
        design = load_json(PKG / "design-inputs.json")
        self.assertEqual(design["releaseStatus"], "concept-only-not-ready-to-build-or-operate")
        ids = [p["id"] for p in design["parameters"]]
        self.assertEqual(len(ids), len(set(ids)))
        for p in design["parameters"]:
            self.assertEqual(p["status"], "target")
            self.assertTrue(math.isfinite(float(p["value"])))

    def test_cpp17_press_cycle_host_suite(self) -> None:
        if shutil.which("g++") is None:
            self.skipTest("g++ unavailable")
        proc = subprocess.run(
            [sys.executable, str(ROOT / "firmware/acms_v2/run_host_tests.py")],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("Rig 2 press cycle host tests passed", proc.stdout)


class Rig2CliTests(unittest.TestCase):
    def _run(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_rig2_modes_and_guards(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-rig2-cli-") as tmp:
            tmp_path = Path(tmp)
            rc, out, err = self._run(["acms-v2", "--rig2", "--output-dir", str(tmp_path / "a"), "--json"])
            self.assertEqual(rc, 0, err)
            doc = json.loads(out)
            self.assertEqual(doc["schema"], "open-construction-equipment/acms-v2-rig2/1")
            self.assertEqual(doc["recordAnalysis"]["dataProvenance"], SYNTHETIC_PROVENANCE)

            csv_path = tmp_path / "runs.csv"
            csv_path.write_text(rig2_records_to_csv(synthetic_rig2_records()[:10]), encoding="ascii")
            drawings = tmp_path / "dwg"
            rc, out, err = self._run(
                ["acms-v2", "--rig2", "--rig2-data", str(csv_path), "--drawings-out", str(drawings),
                 "--output-dir", str(tmp_path / "b"), "--json"]
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(json.loads(out)["recordAnalysis"]["dataProvenance"], USER_PROVENANCE)
            for name in RIG2_DRAWING_FILES:
                self.assertEqual((drawings / name).read_bytes(), (PKG / "drawings" / name).read_bytes())

            link = tmp_path / "link.csv"
            link.symlink_to(csv_path)
            real_sub = tmp_path / "real_sub"
            real_sub.mkdir()
            (real_sub / "in.csv").write_text(rig2_records_to_csv(synthetic_rig2_records()[:2]), encoding="ascii")
            sym_parent = tmp_path / "sym_parent"
            sym_parent.symlink_to(real_sub)
            bad_csv = tmp_path / "bad.csv"
            bad_csv.write_text("soil,run_id\nx,y\n", encoding="ascii")
            for bad_args in (
                ["acms-v2", "--rig2-data", str(csv_path)],
                ["acms-v2", "--drawings-out", str(drawings)],
                ["acms-v2", "--rig2", "--physics"],
                ["acms-v2", "--rig2", "--studio"],
                ["acms-v2", "--rig2", "--check"],
                ["acms-v2", "--rig2", "--rig2-data", str(link)],
                ["acms-v2", "--rig2", "--rig2-data", str(sym_parent / "in.csv")],
                ["acms-v2", "--rig2", "--drawings-out", str(sym_parent / "out_dwg")],
                ["acms-v2", "--rig2", "--rig2-data", str(bad_csv)],
                ["acms-v2", "--rig2", "--rig2-data", str(tmp_path / "missing.csv")],
            ):
                rc, _, _ = self._run(bad_args)
                self.assertEqual(rc, 2, f"expected fail-closed exit 2 for {bad_args}")


if __name__ == "__main__":
    unittest.main()

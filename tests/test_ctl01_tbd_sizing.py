# SPDX-License-Identifier: Apache-2.0
"""Unit and CLI tests for OCE-CTL-01 TBD analytical sizing screens (AN-BRK/STR/HYD2/THM-001A)."""

from __future__ import annotations

import copy
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from open_construction_equipment import cli
from open_construction_equipment.config import ConfigError
from open_construction_equipment.ctl01_tbd_sizing import (
    CANDIDATE_DESIGN_INPUT_STATUS,
    CTL01_TBD_CASE_SPECS,
    calculate_brake_architecture_sizing,
    calculate_chassis_structure_weld_screen,
    calculate_cooling_package_envelope,
    calculate_hydraulic_relief_hose_sizing,
    load_brk001_input,
    load_hyd002_input,
    load_str001_input,
    load_thm001_input,
    parse_brk001_input,
    parse_hyd002_input,
    parse_str001_input,
    parse_thm001_input,
    run_all_ctl01_tbd_sizing_cases,
    run_ctl01_tbd_sizing_case,
    write_analysis_result,
)
from open_construction_equipment.validation import validate_repository

ROOT = Path(__file__).resolve().parents[1]


class Ctl01TbdSizingTests(unittest.TestCase):
    def test_design_inputs_phase0_tbd_wall_remains_intact(self) -> None:
        di = json.loads((ROOT / "hardware/ctl01/design-inputs.json").read_text(encoding="utf-8"))
        tbd_params = [p for p in di["parameters"] if p["status"] == "TBD"]
        self.assertEqual(len(tbd_params), 10)
        for p in tbd_params:
            self.assertIsNone(p["value"], f"{p['id']} must stay null/TBD")
        self.assertEqual(di["evidenceRecords"], [])

    def test_all_four_cases_epistemic_headers_and_physics(self) -> None:
        results = run_all_ctl01_tbd_sizing_cases(ROOT)
        self.assertEqual(set(results), {"brk001", "str001", "hyd002", "thm001"})
        for case, doc in results.items():
            self.assertEqual(doc["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
            self.assertEqual(doc["acceptanceStatus"], "NOT_ASSESSED")
            self.assertEqual(doc["reviewStatus"], "UNREVIEWED")
            self.assertIs(doc["physicalValidationPerformed"], False)
            cand = doc["results"]["proposedUnreviewedCandidate"]
            self.assertEqual(cand["candidateDesignInputStatus"], CANDIDATE_DESIGN_INPUT_STATUS)
            schema_in = json.loads((ROOT / CTL01_TBD_CASE_SPECS[case]["schema_input"]).read_text(encoding="utf-8"))
            schema_out = json.loads((ROOT / CTL01_TBD_CASE_SPECS[case]["schema_result"]).read_text(encoding="utf-8"))
            raw_in = json.loads((ROOT / CTL01_TBD_CASE_SPECS[case]["default_input"]).read_text(encoding="utf-8"))
            self.assertIs(schema_in["additionalProperties"], False)
            self.assertIs(schema_out["additionalProperties"], False)
            self.assertEqual(set(schema_in["required"]), set(raw_in))
            self.assertEqual(set(schema_in["properties"]), set(raw_in))
            self.assertEqual(set(schema_out["required"]), set(doc))
            self.assertEqual(set(schema_out["properties"]), set(doc))

        brk = results["brk001"]["results"]
        self.assertTrue(brk["staticHolding"]["regenExcludedFromHolding"])
        self.assertGreater(brk["staticHolding"]["dualBrakeHoldingSafetyFactor"], 3.0)
        self.assertGreater(brk["staticHolding"]["singleFaultHoldingSafetyFactor"], 1.5)
        self.assertTrue(brk["dynamicStopping"]["t4ClearanceMet"])
        self.assertLess(brk["dynamicStopping"]["downhillStoppingDistance_m"], 0.75)

        st = results["str001"]["results"]
        self.assertTrue(st["chassisRails"]["withinElasticYield"])
        self.assertTrue(st["liftBoom"]["withinElasticYield"])
        self.assertGreater(st["liftBoom"]["deflectionToLOver360Ratio"], 2.0)
        # Cantilever K=2.0 Euler buckling: ~392.6 kN (SF ~21.22, not pinned-pinned 84.9)
        self.assertAlmostEqual(st["liftBoom"]["eulerBucklingSafetyFactor"], 21.2204, places=3)
        self.assertEqual(st["filletWeldScreen"]["wpsPqrStatus"], "TBD")
        self.assertEqual(st["boltedJointScreen"]["fastenerTorqueStatus"], "TBD")
        self.assertIsInstance(results["str001"]["normalizedInput"]["chassisRail"]["railCount"]["value"], int)
        self.assertIsInstance(results["str001"]["normalizedInput"]["bolts"]["boltCountPerSide"]["value"], int)

        hy = results["hyd002"]["results"]
        self.assertTrue(hy["pressureAndBurst"]["meetsFourToOneBurstRatio"])
        self.assertTrue(hy["hoseLines"]["allLinesWithinVelocityLimits"])
        self.assertTrue(hy["loadHoldingAndFaultDescent"]["counterbalanceBelowReliefCrack"])
        self.assertGreater(hy["loadHoldingAndFaultDescent"]["boundedHoseBurstDescentVelocity_mps"], 0.0)
        self.assertIsInstance(results["hyd002"]["normalizedInput"]["loadHolding"]["cylinderCount"]["value"], int)

        th = results["thm001"]["results"]
        self.assertAlmostEqual(th["hotAmbientCooling"]["totalContinuousHeatRejection_W"], 6400.0, places=6)
        # Exact LMTD battery cooler UA for 40 degC ambient, 8 K air rise, 50 degC ceiling
        expected_bat_lmtd = 8.0 / math.log(10.0 / 2.0)
        self.assertAlmostEqual(th["hotAmbientCooling"]["requiredBatteryUA_W_per_K"], 1200.0 / expected_bat_lmtd, places=6)
        self.assertTrue(th["peakBurstMargin"]["withinDerateThreshold"])
        self.assertAlmostEqual(th["coldSoakPreheat"]["warmupDuration_s"], 4000.0, places=6)
        self.assertTrue(th["coldSoakPreheat"]["chargeInhibitedBelowZeroC"])
        self.assertIsInstance(results["brk001"]["normalizedInput"]["brakes"]["brakeCount"]["value"], int)

    def test_brk001_zero_grade_and_runaway_edge_cases(self) -> None:
        raw = json.loads((ROOT / "examples/analysis/synthetic-brk001.json").read_text(encoding="utf-8"))
        # Zero grade -> holding SFs are None, met is True
        zero_g = copy.deepcopy(raw)
        zero_g["inputs"]["vehicle"]["maxOddGradeFraction"]["value"] = 0.0
        z_res = calculate_brake_architecture_sizing(parse_brk001_input(zero_g))
        self.assertIsNone(z_res["results"]["staticHolding"]["dualBrakeHoldingSafetyFactor"])
        self.assertTrue(z_res["results"]["staticHolding"]["meetsDualHoldingTarget1p5"])

        # Runaway grade (weak dynamic brake on steep slope) -> downhillStoppingDistance_m is None, not negative
        weak = copy.deepcopy(raw)
        weak["inputs"]["brakes"]["perBrakeDynamicFrictionTorque_Nm"]["value"] = 5.0
        w_res = calculate_brake_architecture_sizing(parse_brk001_input(weak))
        self.assertFalse(w_res["results"]["dynamicStopping"]["downhillDecelerationPositive"])
        self.assertIsNone(w_res["results"]["dynamicStopping"]["downhillStoppingDistance_m"])
        self.assertFalse(w_res["results"]["dynamicStopping"]["t4ClearanceMet"])

        # Non-JSON CLI text formatting handles None gracefully
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "weak.json"
            p.write_text(json.dumps(weak), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cli.main(["analyze", "--case", "brk001", "--input", str(p), "--output-dir", str(Path(tmp) / "out")])
            self.assertEqual(rc, 0)
            self.assertIn("unachievable", out.getvalue())

        # Low-adhesion slope (mu=0.10 < grade=0.15): static holding capped by adhesion -> fails honestly
        icy = copy.deepcopy(raw)
        icy["inputs"]["brakes"]["trackGroundAdhesionCoeff"]["value"] = 0.10
        icy_res = calculate_brake_architecture_sizing(parse_brk001_input(icy))
        self.assertLess(icy_res["results"]["staticHolding"]["dualBrakeHoldingSafetyFactor"], 1.0)
        self.assertFalse(icy_res["results"]["staticHolding"]["meetsDualHoldingTarget1p5"])
        self.assertFalse(icy_res["results"]["staticHolding"]["meetsSingleFaultHoldingTarget1p0"])
        self.assertFalse(icy_res["results"]["dynamicStopping"]["downhillDecelerationPositive"])

        # High dynamic torque on 2-brake loader: single-fault braking capped by 0.5 * f_adhesion_max
        hi_t = copy.deepcopy(raw)
        hi_t["inputs"]["brakes"]["perBrakeDynamicFrictionTorque_Nm"]["value"] = 120.0
        hi_res = calculate_brake_architecture_sizing(parse_brk001_input(hi_t))
        f_adh_half = 0.5 * hi_res["results"]["maxAdhesionForceOnGrade_N"]
        f_grade = hi_res["results"]["downhillGradeForce_N"]
        expected_a_single = (f_adh_half - f_grade) / 2700.0
        self.assertAlmostEqual(
            hi_res["results"]["dynamicStopping"]["singleFaultDownhillNetDeceleration_mps2"],
            expected_a_single,
            places=6,
        )

    def test_singularity_and_invalid_input_guards(self) -> None:
        # STR-001: 2*t >= outerWidth rejected
        raw_str = json.loads((ROOT / "examples/analysis/synthetic-str001.json").read_text(encoding="utf-8"))
        bad_str = copy.deepcopy(raw_str)
        bad_str["inputs"]["chassisRail"]["wallThickness_m"]["value"] = 0.05
        with self.assertRaises(ConfigError):
            parse_str001_input(bad_str)

        # HYD-002: inverted pressure hierarchy, overall > volumetric, rod >= bore, burst <= working, turbulent branch
        raw_hyd = json.loads((ROOT / "examples/analysis/synthetic-hyd002.json").read_text(encoding="utf-8"))
        bad_hyd = copy.deepcopy(raw_hyd)
        bad_hyd["inputs"]["pressures"]["reliefCracking_Pa"]["value"] = 20000000.0
        with self.assertRaises(ConfigError):
            parse_hyd002_input(bad_hyd)

        bad_eff = copy.deepcopy(raw_hyd)
        bad_eff["inputs"]["pump"]["volumetricEfficiency"]["value"] = 0.80
        bad_eff["inputs"]["pump"]["overallEfficiency"]["value"] = 0.90
        with self.assertRaises(ConfigError):
            parse_hyd002_input(bad_eff)

        bad_rod = copy.deepcopy(raw_hyd)
        bad_rod["inputs"]["loadHolding"]["rodDiameter_m"]["value"] = 0.063
        with self.assertRaises(ConfigError):
            parse_hyd002_input(bad_rod)

        bad_burst = copy.deepcopy(raw_hyd)
        bad_burst["inputs"]["pressures"]["hoseMinBurst_Pa"]["value"] = 28000000.0
        with self.assertRaises(ConfigError):
            parse_hyd002_input(bad_burst)

        # Turbulent Blasius branch (low viscosity -> Re >= 2300) + dynamic burst summary when < 4:1
        turb = copy.deepcopy(raw_hyd)
        turb["inputs"]["fluid"]["kinematicViscosity_m2_s"]["value"] = 5.0e-6
        turb["inputs"]["pressures"]["hoseMinBurst_Pa"]["value"] = 56000000.0
        turb_res = calculate_hydraulic_relief_hose_sizing(parse_hyd002_input(turb))
        self.assertEqual(turb_res["results"]["hoseLines"]["pressure"]["flowRegime"], "turbulent_blasius")
        self.assertFalse(turb_res["results"]["pressureAndBurst"]["meetsFourToOneBurstRatio"])
        self.assertIn("BELOW 4:1", turb_res["results"]["proposedUnreviewedCandidate"]["architectureSummary"])

        # THM-001: battery ceiling <= ambient and coolingAirDeltaT_K >= min approach rejected
        raw_thm = json.loads((ROOT / "examples/analysis/synthetic-thm001.json").read_text(encoding="utf-8"))
        bad_thm = copy.deepcopy(raw_thm)
        bad_thm["inputs"]["limits"]["maxBatteryCellCont_degC"]["value"] = 40.0
        with self.assertRaises(ConfigError):
            parse_thm001_input(bad_thm)

        bad_dt = copy.deepcopy(raw_thm)
        bad_dt["inputs"]["coolingPackage"]["coolingAirDeltaT_K"]["value"] = 10.0
        with self.assertRaises(ConfigError):
            parse_thm001_input(bad_dt)

        # BRK-001: brakeCount = 1 and non-integer count 1.5 rejected
        raw_brk = json.loads((ROOT / "examples/analysis/synthetic-brk001.json").read_text(encoding="utf-8"))
        for bad_cnt in (1, 1.5):
            bad_c = copy.deepcopy(raw_brk)
            bad_c["inputs"]["brakes"]["brakeCount"]["value"] = bad_cnt
            with self.assertRaises(ConfigError):
                parse_brk001_input(bad_c)

        # Boolean as number rejected
        bad_bool = copy.deepcopy(raw_brk)
        bad_bool["inputs"]["vehicle"]["grossLoadedMass_kg"]["value"] = True
        with self.assertRaises(ConfigError):
            parse_brk001_input(bad_bool)

        # Duplicate JSON key and symlinked --input rejected via loader
        with tempfile.TemporaryDirectory() as tmp:
            dup = Path(tmp) / "dup.json"
            dup.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_brk001_input(dup)
            sym_in = Path(tmp) / "sym_in.json"
            sym_in.symlink_to(ROOT / "examples/analysis/synthetic-brk001.json")
            with self.assertRaises(ConfigError):
                load_brk001_input(sym_in)

    def test_cli_cases_mismatch_symlink_refusal_and_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for case, spec in CTL01_TBD_CASE_SPECS.items():
                out_dir = tmp_path / case
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = cli.main(["analyze", "--case", case, "--output-dir", str(out_dir), "--json"])
                self.assertEqual(rc, 0)
                emitted = buf.getvalue()
                written = (out_dir / "result.json").read_text(encoding="utf-8")
                self.assertEqual(emitted, written)
                self.assertEqual(json.loads(emitted)["analysisId"], spec["analysis_id"])

            # Case mismatch fails closed with exit 2
            err = io.StringIO()
            with redirect_stderr(err):
                rc_bad = cli.main([
                    "analyze", "--case", "brk001",
                    "--input", str(ROOT / "examples/analysis/synthetic-str001.json"),
                    "--output-dir", str(tmp_path / "bad"),
                ])
            self.assertEqual(rc_bad, 2)

            # Symlinked output directory fails closed with exit 2
            real_target = tmp_path / "real"
            real_target.mkdir()
            sym_dir = tmp_path / "sym"
            sym_dir.symlink_to(real_target, target_is_directory=True)
            err_sym = io.StringIO()
            with redirect_stderr(err_sym):
                rc_sym = cli.main(["analyze", "--case", "brk001", "--output-dir", str(sym_dir), "--json"])
            self.assertEqual(rc_sym, 2)

            # Non-JSON text mode for all 4 cases
            for case, spec in CTL01_TBD_CASE_SPECS.items():
                txt_dir = tmp_path / f"{case}_txt"
                buf_txt = io.StringIO()
                with redirect_stdout(buf_txt):
                    rc_txt = cli.main(["analyze", "--case", case, "--output-dir", str(txt_dir)])
                self.assertEqual(rc_txt, 0)
                self.assertIn(spec["analysis_id"], buf_txt.getvalue())
                self.assertTrue((txt_dir / "result.json").is_file())

            # Malformed empty JSON input fails closed with exit 2 and does not create output dir
            empty_in = tmp_path / "empty.json"
            empty_in.write_text("{}\n", encoding="utf-8")
            absent_out = tmp_path / "should_not_exist"
            err_empty = io.StringIO()
            with redirect_stderr(err_empty):
                rc_empty = cli.main(["analyze", "--case", "str001", "--input", str(empty_in), "--output-dir", str(absent_out)])
            self.assertEqual(rc_empty, 2)
            self.assertIn("ERROR:", err_empty.getvalue())
            self.assertNotIn("Traceback", err_empty.getvalue())
            self.assertFalse(absent_out.exists())

            # Symlinked result.json inside a real output dir must refuse overwrite and preserve victim
            victim = tmp_path / "victim.txt"
            victim.write_text("KEEP_INTACT\n", encoding="utf-8")
            real_out = tmp_path / "real_out"
            real_out.mkdir()
            (real_out / "result.json").symlink_to(victim)
            err_res_sym = io.StringIO()
            with redirect_stderr(err_res_sym):
                rc_res_sym = cli.main(["analyze", "--case", "brk001", "--output-dir", str(real_out), "--json"])
            self.assertEqual(rc_res_sym, 2)
            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP_INTACT\n")
            with self.assertRaises(OSError):
                write_analysis_result(run_ctl01_tbd_sizing_case("brk001", ROOT / "examples/analysis/synthetic-brk001.json"), real_out)
            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP_INTACT\n")

            # Dual PYTHONHASHSEED determinism
            outputs = []
            for seed in ("0", "42"):
                env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(ROOT / "src")}
                proc = subprocess.run(
                    [sys.executable, "-m", "open_construction_equipment", "analyze", "--case", "thm001", "--output-dir", str(tmp_path / f"seed_{seed}"), "--json"],
                    cwd=ROOT, env=env, capture_output=True, text=True, check=True,
                )
                outputs.append(proc.stdout)
            self.assertEqual(outputs[0], outputs[1])

    @unittest.skipUnless(importlib.util.find_spec("jsonschema") is not None, "optional jsonschema not installed")
    def test_optional_jsonschema_draft202012_positive_and_negative(self) -> None:
        import jsonschema

        for case, spec in CTL01_TBD_CASE_SPECS.items():
            s_in = json.loads((ROOT / spec["schema_input"]).read_text(encoding="utf-8"))
            s_out = json.loads((ROOT / spec["schema_result"]).read_text(encoding="utf-8"))
            jsonschema.Draft202012Validator.check_schema(s_in)
            jsonschema.Draft202012Validator.check_schema(s_out)
            d_in = json.loads((ROOT / spec["default_input"]).read_text(encoding="utf-8"))
            d_out = run_ctl01_tbd_sizing_case(case, ROOT / spec["default_input"])
            jsonschema.Draft202012Validator(s_in).validate(d_in)
            jsonschema.Draft202012Validator(s_out).validate(d_out)
        # Zero-grade brk001 valid; brakeCount=1 invalid
        brk_s_in = json.loads((ROOT / "schemas/analysis-brk001-input.schema.json").read_text(encoding="utf-8"))
        brk_s_out = json.loads((ROOT / "schemas/analysis-brk001-result.schema.json").read_text(encoding="utf-8"))
        z_in = json.loads((ROOT / "examples/analysis/synthetic-brk001.json").read_text(encoding="utf-8"))
        z_in["inputs"]["vehicle"]["maxOddGradeFraction"]["value"] = 0.0
        z_in["inputs"]["vehicle"]["nominalTravelSpeed_mps"]["value"] = 0.0
        z_in["inputs"]["brakes"]["protectiveResponseTime_s"]["value"] = 0.0
        jsonschema.Draft202012Validator(brk_s_in).validate(z_in)
        jsonschema.Draft202012Validator(brk_s_out).validate(calculate_brake_architecture_sizing(parse_brk001_input(z_in)))
        bad_b = copy.deepcopy(z_in)
        bad_b["inputs"]["brakes"]["brakeCount"]["value"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.Draft202012Validator(brk_s_in).validate(bad_b)

    def test_validate_repository_rejects_tampered_lc_tbd_status(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-tbd-tamper-") as tmp:
            copy_root = Path(tmp) / "repo"
            shutil.copytree(
                ROOT,
                copy_root,
                ignore=shutil.ignore_patterns(".git", "builds", "__pycache__", "*.egg-info", ".pytest_cache"),
            )
            lc_path = copy_root / "hardware/ctl01/mechanical/load-case-register.csv"
            lc_text = lc_path.read_text(encoding="utf-8").replace(",TBD,", ",VERIFIED,", 1)
            lc_path.write_text(lc_text, encoding="utf-8")
            report = validate_repository(copy_root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("TBD" in err for err in report["errors"]), report["errors"])


if __name__ == "__main__":
    unittest.main()

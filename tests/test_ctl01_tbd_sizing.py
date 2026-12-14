# SPDX-License-Identifier: Apache-2.0
"""Unit and CLI tests for OCE-CTL-01 TBD analytical sizing screens (AN-BRK/STR/HYD2/THM-001A)."""

from __future__ import annotations

import copy
import io
import json
import os
from pathlib import Path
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
)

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
        self.assertEqual(st["filletWeldScreen"]["wpsPqrStatus"], "TBD")
        self.assertEqual(st["boltedJointScreen"]["fastenerTorqueStatus"], "TBD")

        hy = results["hyd002"]["results"]
        self.assertTrue(hy["pressureAndBurst"]["meetsFourToOneBurstRatio"])
        self.assertTrue(hy["hoseLines"]["allLinesWithinVelocityLimits"])
        self.assertTrue(hy["loadHoldingAndFaultDescent"]["counterbalanceBelowReliefCrack"])
        self.assertGreater(hy["loadHoldingAndFaultDescent"]["boundedHoseBurstDescentVelocity_mps"], 0.0)

        th = results["thm001"]["results"]
        self.assertAlmostEqual(th["hotAmbientCooling"]["totalContinuousHeatRejection_W"], 6400.0, places=6)
        self.assertTrue(th["peakBurstMargin"]["withinDerateThreshold"])
        self.assertAlmostEqual(th["coldSoakPreheat"]["warmupDuration_s"], 4000.0, places=6)
        self.assertTrue(th["coldSoakPreheat"]["chargeInhibitedBelowZeroC"])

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

    def test_singularity_and_invalid_input_guards(self) -> None:
        # STR-001: 2*t >= outerWidth rejected
        raw_str = json.loads((ROOT / "examples/analysis/synthetic-str001.json").read_text(encoding="utf-8"))
        bad_str = copy.deepcopy(raw_str)
        bad_str["inputs"]["chassisRail"]["wallThickness_m"]["value"] = 0.05
        with self.assertRaises(ConfigError):
            parse_str001_input(bad_str)

        # HYD-002: inverted pressure hierarchy rejected
        raw_hyd = json.loads((ROOT / "examples/analysis/synthetic-hyd002.json").read_text(encoding="utf-8"))
        bad_hyd = copy.deepcopy(raw_hyd)
        bad_hyd["inputs"]["pressures"]["reliefCracking_Pa"]["value"] = 20000000.0
        with self.assertRaises(ConfigError):
            parse_hyd002_input(bad_hyd)

        # THM-001: battery ceiling <= ambient rejected
        raw_thm = json.loads((ROOT / "examples/analysis/synthetic-thm001.json").read_text(encoding="utf-8"))
        bad_thm = copy.deepcopy(raw_thm)
        bad_thm["inputs"]["limits"]["maxBatteryCellCont_degC"]["value"] = 40.0
        with self.assertRaises(ConfigError):
            parse_thm001_input(bad_thm)

        # Boolean as number rejected
        raw_brk = json.loads((ROOT / "examples/analysis/synthetic-brk001.json").read_text(encoding="utf-8"))
        bad_bool = copy.deepcopy(raw_brk)
        bad_bool["inputs"]["vehicle"]["grossLoadedMass_kg"]["value"] = True
        with self.assertRaises(ConfigError):
            parse_brk001_input(bad_bool)

        # Duplicate JSON key rejected via loader
        with tempfile.TemporaryDirectory() as tmp:
            dup = Path(tmp) / "dup.json"
            dup.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_brk001_input(dup)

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


if __name__ == "__main__":
    unittest.main()

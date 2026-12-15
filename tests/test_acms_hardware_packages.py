# SPDX-License-Identifier: Apache-2.0
"""Tests for the 5 Tier A ACMS hardware packages, parametric OpenSCAD CAD, and SI analyzers."""

from __future__ import annotations

import copy
import csv
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from open_construction_equipment import cli
from open_construction_equipment.acms_alignment import run_pillar1_analysis
from open_construction_equipment.acms_hardware import (
    ACMS_HARDWARE_PACKAGES,
    ACMS_HW_SCHEMA_INPUT,
    ACMS_HW_SCHEMA_RESULT,
    build_acms_hardware_suite_envelope,
    calculate_acms_hardware_analysis,
    has_screen_budget_exceedance,
    load_acms_hardware_input,
    parse_acms_hardware_input,
    run_all_acms_hardware_analyses,
    write_acms_hardware_result,
)
from open_construction_equipment.bom import summarize_bom
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.fabrication_readiness import _audit_scad_asset
from open_construction_equipment.validation import _false_owner_attribution, _validate_design_inputs, validate_repository

ROOT = Path(__file__).resolve().parents[1]


class AcmsHardwarePackagesTests(unittest.TestCase):
    def test_five_packages_have_12_files_registers_bom_and_zero_false_attribution(self) -> None:
        db = {
            e["equipment_id"]: e
            for e in load_json(ROOT / "hardware/catalog/equipment-database.json")["equipment"]
        }
        self.assertEqual(len(ACMS_HARDWARE_PACKAGES), 5)
        for spec in ACMS_HARDWARE_PACKAGES:
            with self.subTest(equipment_id=spec.equipment_id):
                pkg_dir = ROOT / spec.hardware_dir
                files = sorted(p for p in pkg_dir.rglob("*") if p.is_file())
                self.assertEqual(len(files), 12, f"{spec.slug} expected 12 files")
                for path in files:
                    self.assertFalse(
                        _false_owner_attribution(path.read_text(encoding="utf-8")),
                        f"false owner attribution in {path.relative_to(ROOT)}",
                    )

                di = load_json(ROOT / spec.design_inputs_rel)
                _validate_design_inputs(di)
                self.assertEqual(di["platform"], spec.equipment_id)
                self.assertEqual(di["evidenceRecords"], [])
                di_ids = {p["id"] for p in di["parameters"]}

                ic_text = (ROOT / spec.icd_rel).read_text(encoding="utf-8")
                defined_ifs = set(re.findall(rf"\|\s*(IF-{spec.code}-[A-Z]+-\d{{3}})\s*\|", ic_text))
                self.assertGreaterEqual(len(defined_ifs), spec.min_interfaces)

                with (ROOT / spec.system_breakdown_rel).open(newline="", encoding="utf-8") as fh:
                    sb_rows = list(csv.DictReader(fh, strict=True))
                ref_ifs: set[str] = set()
                for row in sb_rows:
                    ref_ifs.update(re.findall(rf"IF-{spec.code}-[A-Z]+-\d{{3}}", row["key_interfaces"]))
                self.assertEqual(ref_ifs, defined_ifs)

                with (ROOT / spec.hazard_rel).open(newline="", encoding="utf-8") as fh:
                    hz_rows = list(csv.DictReader(fh, strict=True))
                with (ROOT / spec.safety_rel).open(newline="", encoding="utf-8") as fh:
                    sr_rows = list(csv.DictReader(fh, strict=True))
                with (ROOT / spec.load_case_rel).open(newline="", encoding="utf-8") as fh:
                    lc_rows = list(csv.DictReader(fh, strict=True))
                hz_ids = {r["hazard_id"] for r in hz_rows}
                sr_ids = {r["requirement_id"] for r in sr_rows}
                lc_ids = {r["load_case_id"] for r in lc_rows}
                self.assertGreaterEqual(len(hz_ids), 8)
                self.assertGreaterEqual(len(sr_ids), 10)
                self.assertGreaterEqual(len(lc_ids), 6)
                for row in lc_rows:
                    self.assertEqual(row["status"], "TBD")
                for row in hz_rows:
                    for sr in re.findall(rf"SR-{spec.code}-\d{{3}}", row["linked_requirements"]):
                        self.assertIn(sr, sr_ids)
                for row in sr_rows:
                    for hz in re.findall(rf"HZ-{spec.code}-\d{{3}}", row["linked_hazards"]):
                        self.assertIn(hz, hz_ids)

                bom_summary = summarize_bom(ROOT / spec.bom_rel)
                self.assertEqual(bom_summary["platform"], spec.equipment_id)
                cat_parts = db[spec.equipment_id]["part_usages"]
                self.assertGreaterEqual(bom_summary["itemCount"], len(cat_parts))
                cat_subs = {p["subsystem"] for p in cat_parts}
                self.assertTrue(cat_subs.issubset(set(bom_summary["bySubsystem"])))

                _, _, _, _, params = _audit_scad_asset(
                    ROOT,
                    spec.scad_concept_rel,
                    spec.scad_params_rel,
                    ("NOT fabrication CAD",),
                    ("NOT fabrication dimensions",),
                    spec.required_scad_scalars,
                )
                self.assertAlmostEqual(params["overall_length_mm"], spec.envelope_m[0] * 1000.0, places=6)
                self.assertAlmostEqual(params["overall_width_mm"], spec.envelope_m[1] * 1000.0, places=6)
                self.assertAlmostEqual(params["overall_height_mm"], spec.envelope_m[2] * 1000.0, places=6)
                for kf in spec.kinematic_scad_fracs:
                    self.assertIn(kf, params)
                    self.assertEqual(params[kf], 0.0)

                model = load_acms_hardware_input(ROOT / spec.input_rel, expected_machine=spec.machine_key)
                available = di_ids | defined_ifs | hz_ids | sr_ids | lc_ids
                self.assertEqual(set(model.trace_ids) - available, set())

    @unittest.skipUnless(shutil.which("openscad"), "openscad binary not available")
    def test_all_five_concept_scad_compile_default_and_kinematic_with_openscad(self) -> None:
        openscad = shutil.which("openscad")
        assert openscad is not None
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for spec in ACMS_HARDWARE_PACKAGES:
                scad_path = ROOT / spec.scad_concept_rel
                for label, extra in (
                    ("default", []),
                    ("kinematic", [f"-D{kf}=0.5" for kf in spec.kinematic_scad_fracs]),
                ):
                    out_csg = tmp_path / f"{spec.slug}_{label}.csg"
                    proc = subprocess.run(
                        [openscad, "-o", str(out_csg), *extra, str(scad_path)],
                        cwd=ROOT,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, f"{spec.slug} ({label}) failed: {proc.stderr}")
                    self.assertEqual(proc.stderr.strip(), "", f"{spec.slug} ({label}) emitted warnings: {proc.stderr}")
                    self.assertGreater(out_csg.stat().st_size, 100)
                # Real STL export verifies 2-manifold geometry and exact home bounding box
                out_stl = tmp_path / f"{spec.slug}_home.stl"
                stl_proc = subprocess.run(
                    [openscad, "-o", str(out_stl), "-D", "visual_detail=16", str(scad_path)],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(stl_proc.returncode, 0, f"{spec.slug} STL failed: {stl_proc.stderr}")
                self.assertNotIn("WARNING", stl_proc.stdout + stl_proc.stderr, f"{spec.slug} STL warning: {stl_proc.stderr}")
                xs, ys, zs = [], [], []
                for line in out_stl.read_text(encoding="ascii", errors="ignore").splitlines():
                    s = line.strip()
                    if s.startswith("vertex "):
                        _, vx, vy, vz = s.split()
                        xs.append(float(vx))
                        ys.append(float(vy))
                        zs.append(float(vz))
                self.assertAlmostEqual(max(xs) - min(xs), spec.envelope_m[0] * 1000.0, delta=1.0)
                self.assertAlmostEqual(max(ys) - min(ys), spec.envelope_m[1] * 1000.0, delta=1.0)
                self.assertAlmostEqual(max(zs) - min(zs), spec.envelope_m[2] * 1000.0, delta=1.0)

    def test_si_analyzers_schemas_contradictions_and_eng_c07_parity(self) -> None:
        schema_in = load_json(ROOT / ACMS_HW_SCHEMA_INPUT)
        schema_out = load_json(ROOT / ACMS_HW_SCHEMA_RESULT)
        self.assertIs(schema_in["additionalProperties"], False)
        self.assertIs(schema_out["additionalProperties"], False)
        single_def = schema_out["$defs"]["singleMachineResult"]
        suite_def = schema_out["$defs"]["suiteResult"]
        self.assertIs(single_def["additionalProperties"], False)
        self.assertIs(suite_def["additionalProperties"], False)

        results = run_all_acms_hardware_analyses(ROOT)
        self.assertEqual(len(results), 5)
        suite_doc = build_acms_hardware_suite_envelope(results)
        self.assertEqual(set(suite_def["required"]), set(suite_doc))
        self.assertEqual(set(suite_def["properties"]), set(suite_doc))
        for spec in ACMS_HARDWARE_PACKAGES:
            raw_in = load_json(ROOT / spec.input_rel)
            doc = results[spec.machine_key]
            self.assertEqual(set(schema_in["required"]), set(raw_in))
            self.assertEqual(set(schema_in["properties"]), set(raw_in))
            self.assertEqual(set(single_def["required"]), set(doc))
            self.assertEqual(set(single_def["properties"]), set(doc))
            self.assertEqual(doc["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
            self.assertEqual(doc["acceptanceStatus"], "NOT_ASSESSED")
            self.assertEqual(doc["reviewStatus"], "UNREVIEWED")
            self.assertIs(doc["physicalValidationPerformed"], False)
            # Doc-to-code parity: worked AN-*-001A-*.md reproduces exact headlineMetric
            an_doc_text = (ROOT / spec.analysis_doc_rel).read_text(encoding="utf-8")
            self.assertIn(doc["results"]["headlineMetric"], an_doc_text, spec.analysis_doc_rel)

        # Verify budget exceedance flags and surfaced contradictions match physics reality
        self.assertTrue(has_screen_budget_exceedance(results["printer01"]))
        self.assertEqual(results["printer01"]["surfacedContradictions"], ["DI-APR-DEFLECTION-EXCEEDED"])
        self.assertTrue(has_screen_budget_exceedance(results["batcher01"]))
        self.assertEqual(
            results["batcher01"]["surfacedContradictions"],
            ["DI-ABT-POWER-EXCEEDED", "DI-ABT-BINGHAM-HOSE-EXCEEDED"],
        )
        self.assertTrue(has_screen_budget_exceedance(results["carrier01"]))
        self.assertFalse(results["carrier01"]["results"]["mobilityAndEnergy"]["meetsT4Clearance"])
        self.assertEqual(results["carrier01"]["surfacedContradictions"], ["ENG-C02"])
        self.assertTrue(has_screen_budget_exceedance(results["crawler-m2"]))
        self.assertTrue(has_screen_budget_exceedance(results["rail-arm01"]))

        # Verify Buckingham-Reiner 8/3 Bingham yield drop on batcher01 (~8.643 MPa) and 1.42 m CAD column clear height
        self.assertAlmostEqual(
            results["batcher01"]["results"]["pumpAndPower"]["binghamDeliveryPressureDrop_Pa"],
            8643220.831733482,
            places=2,
        )
        self.assertAlmostEqual(
            results["batcher01"]["normalizedInput"]["siloStructure"]["columnClearHeight_m"]["value"],
            1.42,
            places=6,
        )

        # Verify exact ENG-C07 (-210.7 mm) algebraic parity with acms_alignment.py
        p1 = run_pillar1_analysis(ROOT)
        c07 = next(c for c in p1["contradictions"] if c["id"] == "ENG-C07")
        c07_corner_margin = c07["quantitative_checks"][3]["margin"]
        m2_res = results["crawler-m2"]
        self.assertEqual(m2_res["surfacedContradictions"], ["ENG-C03", "ENG-C07"])
        self.assertAlmostEqual(
            round(m2_res["results"]["galleryClearance"]["orthogonalInnerCornerClearance_m"], 4),
            c07_corner_margin,
            places=4,
        )
        self.assertAlmostEqual(m2_res["results"]["galleryClearance"]["planDiagonal_m"], math.hypot(1.10, 0.70), places=9)
        self.assertTrue(m2_res["results"]["galleryClearance"]["orthogonalCornerClash"])

        # Verify ENG-C04 (-345 mm) and ACC-014 surfaced on rail-arm01
        ara_res = results["rail-arm01"]
        self.assertEqual(ara_res["surfacedContradictions"], ["ENG-C04", "ACC-014"])
        self.assertTrue(ara_res["results"]["ceilingStackClearance"]["ceilingStackClash"])
        self.assertAlmostEqual(ara_res["results"]["ceilingStackClearance"]["verticalClearanceMargin_m"], -0.345, places=6)
        self.assertFalse(ara_res["results"]["wallAnchorsAndArrest"]["meetsAnchorPulloutSF2p0"])

    def test_cli_acms_hardware_mismatch_symlink_and_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # --machine all --json and text mode
            out_all = io.StringIO()
            with redirect_stdout(out_all):
                rc = cli.main(["acms-hardware", "--machine", "all", "--output-dir", str(tmp_path / "all"), "--json"])
            self.assertEqual(rc, 0)
            parsed = json.loads(out_all.getvalue())
            self.assertEqual(parsed["schemaVersion"], "1.0.0")
            self.assertEqual(parsed["machineCount"], 5)
            self.assertEqual(out_all.getvalue(), (tmp_path / "all/result.json").read_text(encoding="ascii"))

            out_all_txt = io.StringIO()
            with redirect_stdout(out_all_txt):
                rc_all_txt = cli.main(["acms-hardware", "--machine", "all", "--output-dir", str(tmp_path / "all_txt")])
            self.assertEqual(rc_all_txt, 0)
            self.assertIn("AN-APR-001A", out_all_txt.getvalue())

            # All 5 single-machine CLI calls in both JSON and text modes + write_acms_hardware_result
            for spec in ACMS_HARDWARE_PACKAGES:
                out_m = io.StringIO()
                with redirect_stdout(out_m):
                    rc_m = cli.main(["acms-hardware", "--machine", spec.machine_key, "--output-dir", str(tmp_path / spec.machine_key), "--json"])
                self.assertEqual(rc_m, 0)
                doc_m = json.loads(out_m.getvalue())
                self.assertEqual(doc_m["analysisId"], spec.analysis_id)
                self.assertEqual(out_m.getvalue(), (tmp_path / spec.machine_key / "result.json").read_text(encoding="ascii"))
                written_helper = write_acms_hardware_result(doc_m, tmp_path / f"{spec.machine_key}_helper")
                self.assertEqual(written_helper.read_text(encoding="ascii"), out_m.getvalue())

                out_m_txt = io.StringIO()
                with redirect_stdout(out_m_txt):
                    rc_mt = cli.main(["acms-hardware", "--machine", spec.machine_key, "--output-dir", str(tmp_path / f"{spec.machine_key}_txt")])
                self.assertEqual(rc_mt, 0)
                self.assertIn(spec.equipment_id, out_m_txt.getvalue())

            # Malformed empty JSON, physicalValidationPerformed=true, duplicate traceIds, unknown machineKey -> exit 2, no output dir
            for bad_name, bad_payload in (
                ("empty.json", "{}\n"),
                ("phys_true.json", json.dumps({**load_json(ROOT / "examples/analysis/synthetic-acms-printer01.json"), "physicalValidationPerformed": True})),
                ("dup_trace.json", json.dumps({**load_json(ROOT / "examples/analysis/synthetic-acms-printer01.json"), "traceIds": ["LC-APR-001", "LC-APR-001"]})),
            ):
                bp = tmp_path / bad_name
                bp.write_text(bad_payload, encoding="utf-8")
                no_dir = tmp_path / f"no_out_{bad_name}"
                err_b = io.StringIO()
                with redirect_stderr(err_b):
                    rc_b = cli.main(["acms-hardware", "--machine", "printer01", "--input", str(bp), "--output-dir", str(no_dir)])
                self.assertEqual(rc_b, 2)
                self.assertIn("ERROR:", err_b.getvalue())
                self.assertNotIn("Traceback", err_b.getvalue())
                self.assertFalse(no_dir.exists())

            # Symlinked result.json victim-file refusal
            victim = tmp_path / "victim_hw.txt"
            victim.write_text("KEEP_HW\n", encoding="utf-8")
            real_out = tmp_path / "real_hw_out"
            real_out.mkdir()
            (real_out / "result.json").symlink_to(victim)
            err_rs = io.StringIO()
            with redirect_stderr(err_rs):
                rc_rs = cli.main(["acms-hardware", "--machine", "printer01", "--output-dir", str(real_out), "--json"])
            self.assertEqual(rc_rs, 2)
            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP_HW\n")

            # Edge branches across all 5 machines:
            # 1) batcher01 empty-silo uplift & bad HSS wall
            raw_bt = load_json(ROOT / "examples/analysis/synthetic-acms-batcher01.json")
            bad_bt = copy.deepcopy(raw_bt)
            bad_bt["inputs"]["siloStructure"]["columnWallThickness_m"]["value"] = 0.08
            with self.assertRaises(ConfigError):
                parse_acms_hardware_input(bad_bt)
            gale_bt = copy.deepcopy(raw_bt)
            gale_bt["inputs"]["windOverturning"]["windGustSpeed_mps"]["value"] = 100.0
            gale_res = calculate_acms_hardware_analysis(parse_acms_hardware_input(gale_bt))
            self.assertTrue(gale_res["results"]["windStability"]["anchorUpliftRequiredOnEmptySilo"])
            self.assertGreater(gale_res["results"]["windStability"]["estimatedWindwardUplift_N"], 0.0)

            # 2) carrier01 runaway downhill branch & bad spine wall
            raw_cr = load_json(ROOT / "examples/analysis/synthetic-acms-carrier01.json")
            bad_cr = copy.deepcopy(raw_cr)
            bad_cr["inputs"]["chassis"]["spineWallThickness_m"]["value"] = 0.09
            with self.assertRaises(ConfigError):
                parse_acms_hardware_input(bad_cr)
            runaway_cr = copy.deepcopy(raw_cr)
            runaway_cr["inputs"]["mobility"]["brakingDecel_mps2"]["value"] = 0.5
            runaway_res = calculate_acms_hardware_analysis(parse_acms_hardware_input(runaway_cr))
            self.assertIsNone(runaway_res["results"]["mobilityAndEnergy"]["downhillStoppingDistance_m"])
            self.assertTrue(has_screen_budget_exceedance(runaway_res))

            # 3) crawler-m2 remediated non-clash & unified mass removes ENG-C03/ENG-C07 and emits OK
            raw_m2 = load_json(ROOT / "examples/analysis/synthetic-acms-crawler-m2.json")
            rem_m2 = copy.deepcopy(raw_m2)
            rem_m2["inputs"]["geometry"]["markedCorridorWidth_m"]["value"] = 1.8
            rem_m2["inputs"]["stabilityAndConflict"]["dd06BaseMass_kg"]["value"] = 80.0
            rem_m2["inputs"]["stabilityAndConflict"]["dd02ClimberPayload_kg"]["value"] = 8.0
            rem_m2_res = calculate_acms_hardware_analysis(parse_acms_hardware_input(rem_m2))
            self.assertEqual(rem_m2_res["surfacedContradictions"], [])
            self.assertIn("orthogonal corner OK", rem_m2_res["results"]["headlineMetric"])

            # 4) rail-arm01 remediated tall gallery & strong anchor removes ENG-C04/ACC-014
            raw_ra = load_json(ROOT / "examples/analysis/synthetic-acms-rail-arm01.json")
            bad_ra = copy.deepcopy(raw_ra)
            bad_ra["inputs"]["railStructure"]["railWallThickness_m"]["value"] = 0.045
            with self.assertRaises(ConfigError):
                parse_acms_hardware_input(bad_ra)
            rem_ra = copy.deepcopy(raw_ra)
            rem_ra["inputs"]["ceilingStack"]["galleryClearHeight_m"]["value"] = 2.6
            rem_ra["inputs"]["anchorsAndArrest"]["m8PrintedWallPulloutCapacity_N"]["value"] = 5000.0
            rem_ra_res = calculate_acms_hardware_analysis(parse_acms_hardware_input(rem_ra))
            self.assertEqual(rem_ra_res["surfacedContradictions"], [])
            self.assertIn("OK", rem_ra_res["results"]["headlineMetric"])

            # --input with --machine all fails closed with exit 2
            err = io.StringIO()
            with redirect_stderr(err):
                rc_bad = cli.main([
                    "acms-hardware", "--machine", "all",
                    "--input", str(ROOT / "examples/analysis/synthetic-acms-printer01.json"),
                ])
            self.assertEqual(rc_bad, 2)

            # Machine mismatch fails closed with exit 2
            err_mis = io.StringIO()
            with redirect_stderr(err_mis):
                rc_mis = cli.main([
                    "acms-hardware", "--machine", "batcher01",
                    "--input", str(ROOT / "examples/analysis/synthetic-acms-printer01.json"),
                ])
            self.assertEqual(rc_mis, 2)

            # Symlinked output directory refused with exit 2
            real_dir = tmp_path / "real"
            real_dir.mkdir()
            sym_dir = tmp_path / "sym"
            sym_dir.symlink_to(real_dir, target_is_directory=True)
            err_sym = io.StringIO()
            with redirect_stderr(err_sym):
                rc_sym = cli.main(["acms-hardware", "--machine", "printer01", "--output-dir", str(sym_dir), "--json"])
            self.assertEqual(rc_sym, 2)

            # Bad HSS geometry rejected
            raw = load_json(ROOT / "examples/analysis/synthetic-acms-printer01.json")
            bad = copy.deepcopy(raw)
            bad["inputs"]["gantry"]["railWallThickness_m"]["value"] = 0.08
            with self.assertRaises(ConfigError):
                parse_acms_hardware_input(bad)

            # Dual PYTHONHASHSEED determinism
            runs = []
            for seed in ("0", "42"):
                env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(ROOT / "src")}
                proc = subprocess.run(
                    [sys.executable, "-m", "open_construction_equipment", "acms-hardware", "--machine", "all", "--output-dir", str(tmp_path / f"seed_{seed}"), "--json"],
                    cwd=ROOT, env=env, capture_output=True, text=True, check=True,
                )
                runs.append(proc.stdout)
            self.assertEqual(runs[0], runs[1])

    @unittest.skipUnless(importlib.util.find_spec("jsonschema") is not None, "optional jsonschema not installed")
    def test_optional_jsonschema_draft202012_positive_and_negative(self) -> None:
        import jsonschema

        s_in = load_json(ROOT / ACMS_HW_SCHEMA_INPUT)
        s_out = load_json(ROOT / ACMS_HW_SCHEMA_RESULT)
        jsonschema.Draft202012Validator.check_schema(s_in)
        jsonschema.Draft202012Validator.check_schema(s_out)
        v_in = jsonschema.Draft202012Validator(s_in)
        v_out = jsonschema.Draft202012Validator(s_out)
        results = run_all_acms_hardware_analyses(ROOT)
        for spec in ACMS_HARDWARE_PACKAGES:
            v_in.validate(load_json(ROOT / spec.input_rel))
            v_out.validate(results[spec.machine_key])
        v_out.validate(build_acms_hardware_suite_envelope(results))

        # Cross-wired machine identity and non-SI unit rejected
        bad_id = copy.deepcopy(load_json(ROOT / "examples/analysis/synthetic-acms-printer01.json"))
        bad_id["equipmentId"] = "ACMS-BATCHER-01"
        with self.assertRaises(jsonschema.ValidationError):
            v_in.validate(bad_id)
        bad_unit = copy.deepcopy(load_json(ROOT / "examples/analysis/synthetic-acms-printer01.json"))
        bad_unit["inputs"]["gantry"]["railSpan_m"]["unit"] = "ft"
        with self.assertRaises(jsonschema.ValidationError):
            v_in.validate(bad_unit)

    def test_validate_repository_rejects_tampered_acms_package_register(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-acms-pkg-tamper-") as tmp:
            copy_root = Path(tmp) / "repo"
            shutil.copytree(
                ROOT,
                copy_root,
                ignore=shutil.ignore_patterns(".git", "builds", "__pycache__", "*.egg-info", ".pytest_cache"),
            )
            lc_path = copy_root / "hardware/acms-printer01/mechanical/load-case-register.csv"
            orig_lc = lc_path.read_text(encoding="utf-8")
            tampered_lc = orig_lc.replace(",TBD,", ",PASSED,", 1)
            self.assertNotEqual(tampered_lc, orig_lc)
            lc_path.write_text(tampered_lc, encoding="utf-8")
            report = validate_repository(copy_root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("load-case-register.csv" in err for err in report["errors"]), report["errors"])


if __name__ == "__main__":
    unittest.main()

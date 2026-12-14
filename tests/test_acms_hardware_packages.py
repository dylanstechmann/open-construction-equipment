# SPDX-License-Identifier: Apache-2.0
"""Tests for the 5 Tier A ACMS hardware packages, parametric OpenSCAD CAD, and SI analyzers."""

from __future__ import annotations

import copy
import csv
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
    calculate_acms_hardware_analysis,
    load_acms_hardware_input,
    parse_acms_hardware_input,
    run_all_acms_hardware_analyses,
)
from open_construction_equipment.bom import summarize_bom
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.fabrication_readiness import _audit_scad_asset
from open_construction_equipment.validation import _false_owner_attribution, _validate_design_inputs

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

    def test_si_analyzers_schemas_contradictions_and_eng_c07_parity(self) -> None:
        schema_in = load_json(ROOT / ACMS_HW_SCHEMA_INPUT)
        schema_out = load_json(ROOT / ACMS_HW_SCHEMA_RESULT)
        self.assertIs(schema_in["additionalProperties"], False)
        self.assertIs(schema_out["additionalProperties"], False)

        results = run_all_acms_hardware_analyses(ROOT)
        self.assertEqual(len(results), 5)
        for spec in ACMS_HARDWARE_PACKAGES:
            raw_in = load_json(ROOT / spec.input_rel)
            doc = results[spec.machine_key]
            self.assertEqual(set(schema_in["required"]), set(raw_in))
            self.assertEqual(set(schema_in["properties"]), set(raw_in))
            self.assertEqual(set(schema_out["required"]), set(doc))
            self.assertEqual(set(schema_out["properties"]), set(doc))
            self.assertEqual(doc["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
            self.assertEqual(doc["acceptanceStatus"], "NOT_ASSESSED")
            self.assertEqual(doc["reviewStatus"], "UNREVIEWED")
            self.assertIs(doc["physicalValidationPerformed"], False)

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
            # --machine all --json
            out_all = io.StringIO()
            with redirect_stdout(out_all):
                rc = cli.main(["acms-hardware", "--machine", "all", "--output-dir", str(tmp_path / "all"), "--json"])
            self.assertEqual(rc, 0)
            parsed = json.loads(out_all.getvalue())
            self.assertEqual(parsed["machineCount"], 5)
            self.assertEqual(out_all.getvalue(), (tmp_path / "all/result.json").read_text(encoding="ascii"))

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


if __name__ == "__main__":
    unittest.main()

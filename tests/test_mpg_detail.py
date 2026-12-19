# SPDX-License-Identifier: Apache-2.0
"""Deterministic tests for OCE-MPG-01 mechanical/hydraulic detail, FMEA & SVG drawings (AN-MPG-003A)."""

from __future__ import annotations

import copy
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.mpg_detail import (
    MPG_DRAWING_FILES,
    calculate_mpg_detail,
    export_mpg_detail,
    mpg_detail_result_json,
    render_mpg_drawings,
)
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUIRE_OPTIONAL = os.environ.get("OCE_RUN_OPTIONAL_EXTERNAL_TESTS") == "1"


class TestMpgDetailCore(unittest.TestCase):
    def test_detail_mechanics_pawl_timing_manifold_and_fmea(self) -> None:
        model = load_mpg_mechanics_input(REPO_ROOT / MPG_INPUT_REL)
        res = calculate_mpg_detail(model)

        self.assertEqual(res["analysisId"], "AN-MPG-003A")
        self.assertEqual(res["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(res["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(res["reviewStatus"], "UNREVIEWED")
        self.assertFalse(res["physicalValidationPerformed"])
        self.assertFalse(res["fabricationRelease"])
        self.assertFalse(res["commercialDistributionInScope"])
        self.assertFalse(res["externalToolExecutionPerformed"])

        sc = res["structuralConnections"]
        self.assertGreater(sc["columnBaseFilletWeld"]["twoLevelWeldSafetyRatio"], 5.0)
        self.assertGreater(sc["columnBaseFilletWeld"]["fourLevelTowerWeldSafetyRatio"], 2.0)
        self.assertGreater(sc["baseplateBending"]["twoLevelBendingSafetyRatio"], 5.0)
        self.assertTrue(sc["anchorBoltInteraction"]["withinUnitInteractionScreen"])
        self.assertGreater(sc["headerEndPlateBolts"]["shearSafetyRatio"], 5.0)

        dl = res["dropLatchDetail"]
        self.assertEqual(dl["loadCaseId"], "LC-MPG-007")
        self.assertTrue(dl["springLocksBeforeGravityDrop"])
        self.assertLess(dl["edgeCaptureEngagementTime_ms"], dl["fullStrokeLockTime_ms"])
        self.assertLess(dl["fullStrokeLockTime_ms"], dl["gravityFreeDropTime_ms"])
        self.assertGreater(dl["pivotPinShearSafetyRatio"], 1.5)
        self.assertGreater(dl["clevisBearingSafetyRatio"], 1.5)
        self.assertTrue(dl["zeroPowerFailSafeEngaged"])

        hm = res["hydraulicManifold"]
        self.assertGreater(hm["primaryReliefSetting_MPa"], hm["operatingPressureEccentric_MPa"])
        self.assertLess(hm["primaryReliefSetting_MPa"], hm["hoseMinWorkingPressureRating_MPa"])
        self.assertGreater(hm["counterbalanceCrackingSetting_MPa"], hm["operatingPressureEccentric_MPa"])
        self.assertAlmostEqual(hm["secondaryDripPanMinimumVolume_L"], 60.5, places=1)
        self.assertTrue(hm["sequentialBaySolenoidInterlockRequired"])

        fmea = res["componentFmea"]
        self.assertEqual(len(fmea), 10)
        self.assertTrue(all(row["reviewStatus"] == "OPEN_UNASSESSED" for row in fmea))

    def test_all_traces_and_fmea_links_exist_in_hardware_mpg01_registers(self) -> None:
        di = json.loads((REPO_ROOT / "hardware/mpg01/design-inputs.json").read_text(encoding="utf-8"))
        available = {p["id"] for p in di["parameters"]}
        ic_text = (REPO_ROOT / "hardware/mpg01/interface-control.md").read_text(encoding="utf-8")
        available.update(re.findall(r"\|\s*(IF-MPG-[A-Z]+-\d{3})\s*\|", ic_text))
        for rel, col in (
            ("hardware/mpg01/safety/hazard-register.csv", "hazard_id"),
            ("hardware/mpg01/safety/safety-requirements.csv", "requirement_id"),
            ("hardware/mpg01/mechanical/load-case-register.csv", "load_case_id"),
        ):
            with (REPO_ROOT / rel).open(newline="", encoding="utf-8") as fh:
                available.update(row[col] for row in csv.DictReader(fh, strict=True))

        res = calculate_mpg_detail(load_mpg_mechanics_input(REPO_ROOT / MPG_INPUT_REL))
        self.assertFalse(set(res["traceIds"]) - available)
        for row in res["componentFmea"]:
            for key in ("linkedHazards", "linkedRequirements", "linkedInterfaces"):
                missing = set(row[key]) - available
                self.assertFalse(missing, f"{row['fmeaId']}.{key} missing IDs: {sorted(missing)}")

    def test_drawings_determinism_ascii_xml_symlink_rejection_and_module_cli(self) -> None:
        inp = REPO_ROOT / MPG_INPUT_REL
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            b1 = export_mpg_detail(inp, tmp1)
            b2 = export_mpg_detail(inp, tmp2)
            self.assertEqual(b1["artifacts"], b2["artifacts"])
            self.assertEqual(len(b1["artifacts"]), 4)
            for fname in ("result.json", *MPG_DRAWING_FILES):
                raw1 = (Path(tmp1) / fname).read_bytes()
                raw2 = (Path(tmp2) / fname).read_bytes()
                self.assertEqual(raw1, raw2, f"{fname} not byte-identical")
                txt = raw1.decode("ascii")
                self.assertTrue(txt.isascii())
                self.assertNotIn("/home/vscode", txt)
                self.assertNotIn("/workspace", txt)
                if fname.endswith(".svg"):
                    ET.fromstring(txt)
                    self.assertIn("CONCEPT ONLY", txt)

            # Inline SVG variant omits xmlns http:// so docs/index.html keeps zero external URLs
            inline_svgs = render_mpg_drawings(b1["result"], standalone=False)
            for fname, svg in inline_svgs.items():
                ET.fromstring(svg)
                self.assertNotIn("http://", svg)
                self.assertNotIn("https://", svg)

            # Symlink directory & file rejection
            sym_dir = Path(tmp1) / "sym_out"
            sym_dir.symlink_to(Path(tmp2))
            with self.assertRaises(OSError):
                export_mpg_detail(inp, sym_dir)

            sym_file_dir = Path(tmp1) / "sym_file_dir"
            sym_file_dir.mkdir()
            (sym_file_dir / MPG_DRAWING_FILES[0]).symlink_to(Path(tmp2) / MPG_DRAWING_FILES[0])
            with self.assertRaises(OSError):
                export_mpg_detail(inp, sym_file_dir)

            # Standalone module CLI check
            cli_out = Path(tmp1) / "cli_run"
            env = dict(os.environ)
            env["PYTHONPATH"] = str(REPO_ROOT / "src")
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "open_construction_equipment.mpg_detail", "--input", str(inp), "--output-dir", str(cli_out), "--json"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["analysisId"], "AN-MPG-003A")

    def test_jsonschema_draft202012_positive_and_negative(self) -> None:
        try:
            import jsonschema
        except ImportError:
            if REQUIRE_OPTIONAL:
                self.fail("jsonschema required when OCE_RUN_OPTIONAL_EXTERNAL_TESTS=1")
            self.skipTest("optional jsonschema package not installed")

        schema = json.loads((REPO_ROOT / "schemas/mpg-detail-result.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        doc = json.loads(mpg_detail_result_json(calculate_mpg_detail(load_mpg_mechanics_input(REPO_ROOT / MPG_INPUT_REL))))
        jsonschema.validate(doc, schema)

        bad = copy.deepcopy(doc)
        bad["dropLatchDetail"]["unexpectedField"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(bad, schema)


if __name__ == "__main__":
    unittest.main()

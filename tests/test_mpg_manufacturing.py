# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import csv
from pathlib import Path
import shutil
import tempfile
import unittest

from open_construction_equipment.validation import validate_repository

ROOT = Path(__file__).resolve().parents[1]


def _copy_repo_for_mfg(destination: Path) -> Path:
    repo = destination / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    for name in ("configs", "docs", "examples", "hardware", "maintenance", "manufacturing", "projects", "schemas"):
        shutil.copytree(ROOT / name, repo / name)
    shutil.copytree(ROOT / "src", repo / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for rel in ("LICENSE", "NOTICE.md", "pyproject.toml", "README.md"):
        shutil.copy2(ROOT / rel, repo / rel)
    return repo


class MpgManufacturingTests(unittest.TestCase):
    def test_manufacturing_mpg01_registers_and_cross_references(self) -> None:
        mfg_dir = ROOT / "manufacturing/mpg01"
        for req_doc in (
            "README.md",
            "make-buy-plan.md",
            "incoming-inspection.md",
            "traceability.md",
            "nonconformance.md",
            "process-plan.csv",
            "quality-control-plan.csv",
            "tooling-register.csv",
        ):
            self.assertTrue((mfg_dir / req_doc).is_file(), f"missing {req_doc}")

        with (ROOT / "hardware/mpg01/safety/safety-requirements.csv").open(newline="", encoding="utf-8") as handle:
            sr_ids = {row["requirement_id"] for row in csv.DictReader(handle, strict=True)}
        with (ROOT / "hardware/mpg01/bom/mpg01-bom.csv").open(newline="", encoding="utf-8") as handle:
            bom_ids = {row["item_id"] for row in csv.DictReader(handle, strict=True)}

        with (mfg_dir / "process-plan.csv").open(newline="", encoding="utf-8") as handle:
            ops = list(csv.DictReader(handle, strict=True))
        self.assertEqual(len(ops), 16)
        self.assertEqual({r["operation_id"] for r in ops}, {f"OP-MPG-{i * 10:03d}" for i in range(16)})
        for row in ops:
            self.assertEqual(row["status"], "unreleased_template")
            self.assertNotIn(None, row)

        with (mfg_dir / "quality-control-plan.csv").open(newline="", encoding="utf-8") as handle:
            qcs = list(csv.DictReader(handle, strict=True))
        self.assertEqual(len(qcs), 20)
        self.assertEqual({r["qc_id"] for r in qcs}, {f"QC-MPG-{i:03d}" for i in range(1, 21)})
        covered_srs: set[str] = set()
        for row in qcs:
            self.assertEqual(row["status"], "unreleased_template")
            self.assertNotIn(None, row)
            for sr in row["linked_requirements"].split(";"):
                self.assertIn(sr, sr_ids)
                covered_srs.add(sr)
            for bm in row["linked_bom"].split(";"):
                self.assertIn(bm, bom_ids)
        # All 14 OCE-MPG-01 safety requirements must be covered across QC-MPG-001..020
        self.assertEqual(covered_srs, sr_ids)

        with (mfg_dir / "tooling-register.csv").open(newline="", encoding="utf-8") as handle:
            tools = list(csv.DictReader(handle, strict=True))
        self.assertEqual(len(tools), 14)
        for row in tools:
            self.assertTrue(row["status"].startswith("TBD_"))

        wis = sorted((mfg_dir / "work-instructions").glob("WI-MPG-*.md"))
        self.assertEqual(len(wis), 8)
        for wi in wis:
            text = wi.read_text(encoding="utf-8")
            self.assertIn("UNRELEASED", text)
            self.assertIn("SPDX-License-Identifier: CC-BY-SA-4.0", text)

    def test_validation_rejects_tampered_manufacturing_mpg01_gate_status(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-mpg-mfg-") as tmp:
            repo_copy = _copy_repo_for_mfg(Path(tmp))
            qc_path = repo_copy / "manufacturing/mpg01/quality-control-plan.csv"
            tampered = qc_path.read_text(encoding="utf-8").replace(",unreleased_template", ",released", 1)
            qc_path.write_text(tampered, encoding="utf-8")
            report = validate_repository(repo_copy)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["mpgManufacturingGatesChecked"], 0)
            self.assertTrue(
                any("MPG-01 unreleased manufacturing controls" in err for err in report["errors"]),
                report["errors"],
            )

    def test_validation_rejects_unknown_bom_reference_in_manufacturing_mpg01(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-mpg-mfg-bom-") as tmp:
            repo_copy = _copy_repo_for_mfg(Path(tmp))
            qc_path = repo_copy / "manufacturing/mpg01/quality-control-plan.csv"
            tampered = qc_path.read_text(encoding="utf-8").replace("BOM-MPG-STR-001", "BOM-MPG-FAKE-999", 1)
            qc_path.write_text(tampered, encoding="utf-8")
            report = validate_repository(repo_copy)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(
                any("BOM-MPG-FAKE-999" in err for err in report["errors"]),
                report["errors"],
            )


if __name__ == "__main__":
    unittest.main()

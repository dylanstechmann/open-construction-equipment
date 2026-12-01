# SPDX-License-Identifier: Apache-2.0
import copy
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment.bunker import (
    BunkerRegisters,
    QualityGate,
    gate_evidence_ledger_export,
    gate_evidence_ledger_json,
    load_bunker_registers,
    validate_gate_evidence_ledger_export,
)
from open_construction_equipment.config import ConfigError
from open_construction_equipment.validation import repository_root, validate_repository

ROOT = repository_root()
CONSTRUCTION = ROOT / "projects/bunker01/construction"
WORK_PATH = CONSTRUCTION / "work-breakdown.csv"
GATES_PATH = CONSTRUCTION / "quality-gates.csv"
FLEET_PATH = CONSTRUCTION / "fleet-register.csv"
GATE_IDS = [f"BG-{number:03d}" for number in range(1, 16)]
PINNED_DEFAULT_ARTIFACTS = {
    "result.json": "435dd3223942f464e2bb5118522d60145b71572f8f1afe4c48dad675150eab36",
    "schedule.svg": "472f3b64259fe078a0d81968f202adcaf03f629ec050afdf5d3b56a540171f74",
    "construction-energy.json": "ff2c4115ba7adb5146dc4126fcc92994bfe9d7e89b3a9c9523ed1c2ddc858bac",
    "component-manifest.json": "e295a1fd6c7e1519a96bbef4bf86736b5f6d16b393f0f9151eaa8df93b44c736",
    "construction-resources.json": "412a6bea0ca27b56fb70c8e7e6d8c8e621f544dac57de5fdcc4b2a25cf694c95",
}
PINNED_MULTILEVEL = "22771174f8ef9579cba1342fef72c12320a517ddf0de2d28fc430d0bf0eaacfc"


def _run_cli(*args: str | Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "open_construction_equipment", *map(str, args)],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


class BunkerGateLedgerTests(unittest.TestCase):
    def setUp(self):
        self.registers = load_bunker_registers(WORK_PATH, GATES_PATH, FLEET_PATH)
        self.export = gate_evidence_ledger_export(self.registers, GATES_PATH)

    def test_ledger_rows_cover_all_fifteen_gates_without_resolution(self):
        first = gate_evidence_ledger_export(self.registers, GATES_PATH)
        second = gate_evidence_ledger_export(self.registers, GATES_PATH)
        self.assertEqual(gate_evidence_ledger_json(first), gate_evidence_ledger_json(second))
        export = first
        self.assertEqual(export["schema"], "open-construction-equipment/bunker-gate-evidence-ledger/1")
        self.assertEqual(export["export_id"], "BUNKER-01-GATE-EVIDENCE-LEDGER")
        self.assertEqual(export["project_id"], "BUNKER-01")
        self.assertEqual(export["status"], "SYNTHETIC_UNREVIEWED")
        self.assertFalse(export["construction_authorized"])
        self.assertFalse(export["physical_validation_performed"])
        self.assertFalse(export["acceptance_performed"])
        self.assertEqual(export["human_gates_total"], 15)
        self.assertEqual(export["human_gates_resolved"], 0)
        self.assertTrue(export["all_human_gates_unresolved"])
        self.assertEqual(export["unresolved_human_gate_ids"], GATE_IDS)
        self.assertEqual(
            export["source_csv_pin"]["sha256"], hashlib.sha256(GATES_PATH.read_bytes()).hexdigest(),
        )
        self.assertEqual(export["source_csv_pin"]["row_count"], 15)

        with GATES_PATH.open(newline="", encoding="utf-8") as handle:
            csv_rows = {row["gateId"]: row for row in csv.DictReader(handle, strict=True)}
        self.assertEqual([row["gate_id"] for row in export["gates"]], GATE_IDS)
        for row in export["gates"]:
            source = csv_rows[row["gate_id"]]
            self.assertEqual(row["name"], source["name"])
            self.assertEqual(row["required_evidence"], source["requiredEvidence"])
            self.assertEqual(row["acceptance_authority"], source["acceptanceAuthority"])
            self.assertEqual(row["related_work_package_ids"], source["relatedWorkPackages"].split(";"))
            self.assertEqual(row["status"], "UNRESOLVED")
            self.assertFalse(row["acceptance_performed"])
            self.assertFalse(row["construction_authorized"])
            for key in ("decision_date", "reviewer", "signature", "evidence_reference"):
                self.assertIsNone(row[key], key)

    def test_resolved_gate_fails_closed_everywhere(self):
        with tempfile.TemporaryDirectory() as directory:
            gates_copy = Path(directory) / "quality-gates.csv"
            with GATES_PATH.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            rows[8]["status"] = "APPROVED"
            with gates_copy.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ConfigError, "must remain UNRESOLVED"):
                load_bunker_registers(WORK_PATH, gates_copy, FLEET_PATH)

        resolved = QualityGate(
            "BG-001", "Requirements and non-habitable use classification", ("BW-001",),
            "Owner-approved scope evidence", "Owner", "APPROVED",
        )
        fake = BunkerRegisters(
            packages=self.registers.packages,
            gates=(resolved,) + self.registers.gates[1:],
            fleet=self.registers.fleet,
        )
        with self.assertRaisesRegex(ConfigError, "refuses to record a claimed resolution"):
            gate_evidence_ledger_export(fake, GATES_PATH)

        for field, bad_value in (
            ("construction_authorized", True),
            ("physical_validation_performed", True),
            ("acceptance_performed", True),
            ("human_gates_resolved", 1),
            ("all_human_gates_unresolved", False),
            ("human_gates_total", 14),
        ):
            with self.subTest(field=field):
                tampered = copy.deepcopy(self.export)
                tampered[field] = bad_value
                with self.assertRaises(ConfigError):
                    validate_gate_evidence_ledger_export(tampered)
        for mutate in (
            lambda data: data["gates"][0].update({"status": "APPROVED"}),
            lambda data: data["gates"][3].update({"acceptance_performed": True}),
            lambda data: data["gates"][2].update({"construction_authorized": True}),
            lambda data: data["gates"][0].update({"reviewer": "Signed Reviewer"}),
            lambda data: data["source_csv_pin"].update({"sha256": "not-a-digest"}),
            lambda data: data["gates"].pop(),
        ):
            with self.subTest(mutate=mutate):
                tampered = copy.deepcopy(self.export)
                mutate(tampered)
                with self.assertRaises(ConfigError):
                    validate_gate_evidence_ledger_export(tampered)

    def test_cli_gate_ledger_writes_ledger_and_preserves_default_pins(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_a = tmp / "ledger-a"
            out_b = tmp / "ledger-b"
            proc_a = _run_cli("bunker", "--gate-evidence-ledger", "--output-dir", out_a, "--json")
            proc_b = _run_cli("bunker", "--gate-evidence-ledger", "--output-dir", out_b, "--json")
            self.assertEqual(proc_a.returncode, 0, proc_a.stderr)
            self.assertEqual(proc_b.returncode, 0, proc_b.stderr)
            self.assertEqual(proc_a.stdout, proc_b.stdout)
            self.assertEqual((out_a / "result.json").read_text(encoding="utf-8"), proc_a.stdout)
            self.assertEqual(
                (out_a / "gate-evidence-ledger.json").read_bytes(),
                (out_b / "gate-evidence-ledger.json").read_bytes(),
            )
            for name, digest in PINNED_DEFAULT_ARTIFACTS.items():
                with self.subTest(artifact=name):
                    self.assertEqual(hashlib.sha256((out_a / name).read_bytes()).hexdigest(), digest)
            ledger = json.loads((out_a / "gate-evidence-ledger.json").read_text(encoding="utf-8"))
            self.assertEqual(ledger["human_gates_total"], 15)
            self.assertEqual(ledger["human_gates_resolved"], 0)
            self.assertTrue(all(row["status"] == "UNRESOLVED" for row in ledger["gates"]))

            default_out = tmp / "default"
            default_proc = _run_cli("bunker", "--output-dir", default_out, "--json")
            self.assertEqual(default_proc.returncode, 0, default_proc.stderr)
            self.assertFalse((default_out / "gate-evidence-ledger.json").exists())

            multilevel_out = tmp / "multilevel"
            multilevel_proc = _run_cli("bunker", "--multilevel", "--output-dir", multilevel_out, "--json")
            self.assertEqual(multilevel_proc.returncode, 0, multilevel_proc.stderr)
            self.assertEqual(
                hashlib.sha256(
                    (multilevel_out / "construction-resources-multilevel.json").read_bytes()
                ).hexdigest(),
                PINNED_MULTILEVEL,
            )

    def test_cli_resolved_gate_fails_closed_without_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            gates_copy = tmp / "quality-gates.csv"
            with GATES_PATH.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            rows[0]["status"] = "APPROVED"
            with gates_copy.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            out = tmp / "should-not-exist"
            proc = _run_cli(
                "bunker", "--gate-evidence-ledger", "--quality-gates", gates_copy,
                "--output-dir", out, "--json",
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("ERROR:", proc.stderr)
            self.assertIn("UNRESOLVED", proc.stderr)
            self.assertFalse(out.exists())

    def test_repository_validation_reports_gate_ledger_counter(self):
        report = validate_repository(ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["gateEvidenceLedgerChecked"], 1)
        self.assertEqual(report["bunkerGatesChecked"], 15)

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema package unavailable")
    def test_optional_jsonschema_validation_for_gate_ledger(self):
        import jsonschema

        schema = json.loads(
            (ROOT / "schemas/bunker-gate-evidence-ledger.schema.json").read_text(encoding="utf-8")
        )
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema).validate(self.export)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
import ast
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

from open_construction_equipment.agriculture_support import (
    AGRICULTURE_SUPPORT_SCHEMA,
    _ALLOWED_ROLE_CLASSES,
    _FARM_YARD_SCHEDULE_ROLE_CLASSES,
    agriculture_support_json,
    export_agriculture_support,
    load_agriculture_support_input,
    parse_agriculture_support_input,
    validate_agriculture_support_export,
)
from open_construction_equipment.config import ConfigError
from open_construction_equipment.validation import repository_root, validate_repository

ROOT = repository_root()
TASKS_PATH = ROOT / "examples/operations/synthetic-agriculture-support-tasks.json"
GATES_PATH = ROOT / "projects/bunker01/construction/quality-gates.csv"
ROLE_CLASSES = ("human", "wheeled-concept", "tracked-concept", "humanoid-concept")
GATE_IDS = [f"BG-{number:03d}" for number in range(1, 16)]

SCHEMA_PATH = ROOT / "schemas/agriculture-support.schema.json"
SIBLING_WORKSPACE_ROOT = ROOT.parent / "rural-florida-agriculture"
SIBLING_MACHINERY_PATH = SIBLING_WORKSPACE_ROOT / "src/floridafarm/machinery.py"
SIBLING_YARD_SCHEDULE_PATH = SIBLING_WORKSPACE_ROOT / "config/yard-schedule-example.json"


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


def _module_tuple_literal(path: Path, name: str) -> tuple[str, ...]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return tuple(ast.literal_eval(node.value))
    raise AssertionError(f"{name} literal not found in {path}")


class AgricultureSupportTests(unittest.TestCase):
    def setUp(self):
        self.raw_input = json.loads(TASKS_PATH.read_text(encoding="utf-8"))
        self.export = export_agriculture_support(TASKS_PATH, GATES_PATH)

    def test_export_maps_all_four_role_classes_without_energy_or_authorization(self):
        first = export_agriculture_support(TASKS_PATH, GATES_PATH)
        second = export_agriculture_support(TASKS_PATH, GATES_PATH)
        self.assertEqual(agriculture_support_json(first), agriculture_support_json(second))
        self.assertEqual(first["schema"], AGRICULTURE_SUPPORT_SCHEMA)
        self.assertEqual(first["platform_id"], "OCE-CTL-01")
        self.assertEqual(first["component_id"], "BF-001")
        self.assertEqual(first["project_id"], "BUNKER-01")
        self.assertEqual(first["status"], "SYNTHETIC_UNREVIEWED")
        self.assertTrue(first["simulation_only"])
        for flag in (
            "physical_operation_authorized",
            "agronomic_claim_allowed",
            "construction_authorized",
            "physical_validation_performed",
            "one_time_construction_energy_included",
        ):
            self.assertFalse(first[flag], flag)
        for flag in ("joined", "farm_energy_values_imported", "curtailed_solar_allocation_performed"):
            self.assertFalse(first["farm_energy_ledger"][flag], flag)
        for flag in ("one_time_construction_energy_added", "construction_energy_ledger_mutated"):
            self.assertFalse(first["construction_energy_separation"][flag], flag)

        self.assertEqual(first["role_class_vocabulary"]["classes"], list(ROLE_CLASSES))
        self.assertEqual(
            first["role_class_vocabulary"]["farm_yard_schedule_role_classes_observed"],
            ["tracked-concept", "humanoid-concept"],
        )
        self.assertEqual(
            first["role_class_counts"],
            {"human": 1, "wheeled-concept": 1, "tracked-concept": 2, "humanoid-concept": 1},
        )
        self.assertEqual(first["task_windows_total"], 5)
        self.assertEqual(first["task_window_minutes_total"], 300)
        grouped = first["role_class_task_windows"]
        self.assertEqual(set(grouped), set(ROLE_CLASSES))
        seen = set()
        for role, rows in grouped.items():
            for row in rows:
                self.assertEqual(row["role_class"], role)
                self.assertEqual(row["data_classification"], "synthetic_assumption")
                self.assertEqual(row["window_minutes"], row["end_minute"] - row["start_minute"])
                self.assertGreater(row["window_minutes"], 0)
                self.assertNotIn(row["window_id"], seen)
                seen.add(row["window_id"])
        self.assertEqual(len(seen), 5)

        rollup = first["human_gate_rollup"]
        self.assertEqual(rollup["human_gates_total"], 15)
        self.assertEqual(rollup["human_gates_resolved"], 0)
        self.assertTrue(rollup["all_human_gates_unresolved"])
        self.assertFalse(rollup["acceptance_performed"])
        self.assertEqual(rollup["unresolved_human_gate_ids"], GATE_IDS)

        pins = first["source_pins"]
        self.assertEqual(
            pins["agriculture_support_tasks"]["sha256"],
            hashlib.sha256(TASKS_PATH.read_bytes()).hexdigest(),
        )
        self.assertEqual(pins["agriculture_support_tasks"]["row_count"], 5)
        self.assertEqual(
            pins["quality_gates"]["sha256"], hashlib.sha256(GATES_PATH.read_bytes()).hexdigest(),
        )
        self.assertEqual(pins["quality_gates"]["row_count"], 15)
        self.assertNotIn("kwh", agriculture_support_json(first).lower())

    def test_privacy_boundary_rejects_coordinates_addresses_and_parcel_identifiers(self):
        forbidden_key_cases = (
            ("latitude", 29.6516),
            ("longitude", -82.3248),
            ("gps", "29.6516, -82.3248"),
            ("streetAddress", "123 Farm Road"),
            ("parcelId", "PARCEL-999"),
            ("apn", "12-34-56"),
            ("geohash", "djmv52"),
        )
        for key, value in forbidden_key_cases:
            with self.subTest(forbidden_key=key):
                mutated = copy.deepcopy(self.raw_input)
                mutated[key] = value
                with self.assertRaisesRegex(ConfigError, "private location"):
                    parse_agriculture_support_input(mutated)

        forbidden_text_cases = (
            ("syntheticNotice", "GPS 29.6516 -82.3248"),
            ("syntheticNotice", "Located at 123 Main Street"),
            ("syntheticNotice", "Assessor parcel number 45-678"),
            ("syntheticNotice", "APN 123-456-789"),
        )
        for field_name, value in forbidden_text_cases:
            with self.subTest(field=field_name, value=value):
                mutated = copy.deepcopy(self.raw_input)
                mutated[field_name] = value
                with self.assertRaises(ConfigError):
                    parse_agriculture_support_input(mutated)
        mutated = copy.deepcopy(self.raw_input)
        mutated["taskWindows"][0]["basis"] = "Geohash djmv52 marks the staging pad"
        with self.assertRaises(ConfigError):
            parse_agriculture_support_input(mutated)

    def test_authorization_and_energy_flags_cannot_be_enabled(self):
        for flag in (
            "simulationOnly",
            "physicalOperationAuthorized",
            "agronomicClaimAllowed",
            "constructionAuthorized",
            "physicalValidationPerformed",
            "oneTimeConstructionEnergyIncluded",
            "farmEnergyLedgerJoined",
        ):
            with self.subTest(flag=flag):
                mutated = copy.deepcopy(self.raw_input)
                mutated[flag] = True if flag != "simulationOnly" else False
                with self.assertRaises(ConfigError):
                    parse_agriculture_support_input(mutated)

        tamper_cases = (
            ("simulation_only", False),
            ("physical_operation_authorized", True),
            ("agronomic_claim_allowed", True),
            ("construction_authorized", True),
            ("one_time_construction_energy_included", True),
        )
        for field, bad_value in tamper_cases:
            with self.subTest(field=field):
                tampered = copy.deepcopy(self.export)
                tampered[field] = bad_value
                with self.assertRaises(ConfigError):
                    validate_agriculture_support_export(tampered)
        tampered = copy.deepcopy(self.export)
        tampered["farm_energy_ledger"]["joined"] = True
        with self.assertRaises(ConfigError):
            validate_agriculture_support_export(tampered)
        tampered = copy.deepcopy(self.export)
        tampered["construction_energy_separation"]["one_time_construction_energy_added"] = True
        with self.assertRaises(ConfigError):
            validate_agriculture_support_export(tampered)
        tampered = copy.deepcopy(self.export)
        tampered["human_gate_rollup"]["human_gates_resolved"] = 1
        with self.assertRaises(ConfigError):
            validate_agriculture_support_export(tampered)

    def test_window_and_vocabulary_strictness_fails_closed(self):
        mutations = (
            ("unknown role class", lambda data: data["taskWindows"][0].update({"roleClass": "drone-concept"})),
            ("unknown task family", lambda data: data["taskWindows"][0].update({"taskFamily": "harvest"})),
            ("float start minute", lambda data: data["taskWindows"][0].update({"startMinute": 600.5})),
            ("end past midnight", lambda data: data["taskWindows"][0].update({"endMinute": 1441})),
            ("inverted window", lambda data: data["taskWindows"][0].update({"startMinute": 720, "endMinute": 660})),
            ("duplicate window id", lambda data: data["taskWindows"][1].update(
                {"windowId": data["taskWindows"][0]["windowId"]})),
            ("unknown window field", lambda data: data["taskWindows"][0].update({"authorize": True})),
            ("empty basis", lambda data: data["taskWindows"][0].update({"basis": "  "})),
        )
        for label, mutate in mutations:
            with self.subTest(label=label):
                mutated = copy.deepcopy(self.raw_input)
                mutate(mutated)
                with self.assertRaises(ConfigError):
                    parse_agriculture_support_input(mutated)

        tampered = copy.deepcopy(self.export)
        tampered["role_class_counts"]["humanoid-concept"] = 5
        with self.assertRaises(ConfigError):
            validate_agriculture_support_export(tampered)
        tampered = copy.deepcopy(self.export)
        tampered["role_class_task_windows"]["humanoid-concept"][0]["window_minutes"] = 999
        with self.assertRaises(ConfigError):
            validate_agriculture_support_export(tampered)
        tampered = copy.deepcopy(self.export)
        tampered["role_class_task_windows"]["humanoid-concept"][0]["role_class"] = "human"
        with self.assertRaises(ConfigError):
            validate_agriculture_support_export(tampered)

    def test_resolved_gate_fails_closed(self):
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
            with self.assertRaisesRegex(ConfigError, "UNRESOLVED"):
                export_agriculture_support(TASKS_PATH, gates_copy)

    def test_cli_agriculture_support_deterministic_and_private_input_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_a = tmp / "ag-a"
            out_b = tmp / "ag-b"
            proc_a = _run_cli("agriculture-support", "--output-dir", out_a, "--json")
            proc_b = _run_cli("agriculture-support", "--output-dir", out_b, "--json")
            self.assertEqual(proc_a.returncode, 0, proc_a.stderr)
            self.assertEqual(proc_b.returncode, 0, proc_b.stderr)
            self.assertEqual(proc_a.stdout, proc_b.stdout)
            self.assertEqual((out_a / "result.json").read_bytes(), (out_b / "result.json").read_bytes())
            self.assertEqual((out_a / "result.json").read_text(encoding="utf-8"), proc_a.stdout)
            self.assertNotIn("kwh", proc_a.stdout.lower())

            bad_input = copy.deepcopy(self.raw_input)
            bad_input["latitude"] = 29.65
            bad_path = tmp / "private.json"
            bad_path.write_text(json.dumps(bad_input), encoding="utf-8")
            bad_out = tmp / "should-not-exist"
            bad_proc = _run_cli(
                "agriculture-support", "--input", bad_path, "--output-dir", bad_out, "--json",
            )
            self.assertEqual(bad_proc.returncode, 2)
            self.assertIn("ERROR:", bad_proc.stderr)
            self.assertIn("private location", bad_proc.stderr)
            self.assertFalse(bad_out.exists())

            empty_path = tmp / "empty.json"
            empty_path.write_text("{}", encoding="utf-8")
            empty_out = tmp / "empty-out"
            empty_proc = _run_cli(
                "agriculture-support", "--input", empty_path, "--output-dir", empty_out, "--json",
            )
            self.assertEqual(empty_proc.returncode, 2)
            self.assertIn("ERROR:", empty_proc.stderr)
            self.assertFalse(empty_out.exists())

    def test_repository_validation_reports_agriculture_and_gate_ledger_counters(self):
        report = validate_repository(ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["agricultureSupportChecked"], 1)
        self.assertEqual(report["gateEvidenceLedgerChecked"], 1)

    def test_loaded_model_matches_export_counts(self):
        model = load_agriculture_support_input(TASKS_PATH)
        self.assertEqual(len(model.task_windows), self.export["task_windows_total"])
        self.assertEqual(
            sum(window.end_minute - window.start_minute for window in model.task_windows),
            self.export["task_window_minutes_total"],
        )

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema package unavailable")
    def test_optional_jsonschema_validation_for_agriculture_support(self):
        import jsonschema

        schema = json.loads((ROOT / "schemas/agriculture-support.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema).validate(self.export)


class AgricultureSupportSchemaVocabularyTests(unittest.TestCase):
    def test_schema_role_class_enums_match_module_vocabulary(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        classes = list(_ALLOWED_ROLE_CLASSES)
        observed = list(_FARM_YARD_SCHEDULE_ROLE_CLASSES)

        self.assertEqual(schema["$defs"]["taskWindow"]["properties"]["role_class"]["enum"], classes)
        vocabulary = schema["$defs"]["roleClassVocabulary"]["properties"]
        self.assertEqual(vocabulary["classes"]["const"], classes)
        self.assertEqual(vocabulary["farm_yard_schedule_role_classes_observed"]["const"], observed)
        counts = schema["$defs"]["roleClassCounts"]
        self.assertEqual(counts["required"], classes)
        self.assertEqual(list(counts["properties"]), classes)
        windows = schema["properties"]["role_class_task_windows"]
        self.assertEqual(windows["required"], classes)
        self.assertEqual(list(windows["properties"]), classes)


class WorkspaceRoleClassVocabularyConsistencyTests(unittest.TestCase):
    """Opt-in cross-repo vocabulary checks; skipped when the sibling workspace is absent."""

    @unittest.skipUnless(
        SIBLING_MACHINERY_PATH.is_file(),
        f"sibling rural-florida-agriculture machinery.py absent at {SIBLING_MACHINERY_PATH}",
    )
    def test_optional_sibling_role_classes_match_oce_vocabulary(self):
        sibling_classes = _module_tuple_literal(SIBLING_MACHINERY_PATH, "ROLE_CLASSES")
        self.assertEqual(sibling_classes, _ALLOWED_ROLE_CLASSES)

    @unittest.skipUnless(
        SIBLING_YARD_SCHEDULE_PATH.is_file(),
        f"sibling rural-florida-agriculture yard schedule example absent at {SIBLING_YARD_SCHEDULE_PATH}",
    )
    def test_optional_sibling_yard_schedule_role_classes_match_observed_claim(self):
        document = json.loads(SIBLING_YARD_SCHEDULE_PATH.read_text(encoding="utf-8"))
        observed: set[str] = set()
        for task in document["tasks"]:
            role = task["role_class"]
            self.assertIn(role, _ALLOWED_ROLE_CLASSES)
            observed.add(role)
        self.assertEqual(observed, set(_FARM_YARD_SCHEDULE_ROLE_CLASSES))


if __name__ == "__main__":
    unittest.main()

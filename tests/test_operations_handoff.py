# SPDX-License-Identifier: Apache-2.0
import copy
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment.bunker import (
    component_manifest_export,
    component_manifest_json,
    construction_energy_export,
    load_bunker_input,
    load_bunker_registers,
)
from open_construction_equipment.config import ConfigError
from open_construction_equipment.operations_handoff import (
    COMPONENT_ID,
    OPERATING_HANDOFF_SCHEMA,
    PLATFORM_ID,
    ROBOT_INTERFACES_SCHEMA,
    build_operating_handoff,
    canonical_component_manifest_sha256,
    component_manifest_sha256_from_file,
    export_robot_interfaces,
    load_operating_handoff_input,
    operating_handoff_json,
    parse_operating_handoff_input,
    robot_interfaces_json,
    sha256_file_hex,
    validate_operating_handoff_export,
    validate_robot_interfaces_export,
)
from open_construction_equipment.validation import repository_root, validate_repository

ROOT = repository_root()
PINNED_COMPONENT_MANIFEST_SHA256 = (
    "e295a1fd6c7e1519a96bbef4bf86736b5f6d16b393f0f9151eaa8df93b44c736"
)
OPERATING_INPUT_PATH = ROOT / "examples/operations/synthetic-operating-handoff.json"
MISSING_WORK_PACKAGE_INPUT_PATH = (
    ROOT / "examples/operations/synthetic-operating-handoff-missing-work-package.json"
)
BUNKER_INPUT_PATH = ROOT / "examples/bunker/synthetic-bunker01.json"
CONSTRUCTION_DIR = ROOT / "projects/bunker01/construction"
WORK_PATH = CONSTRUCTION_DIR / "work-breakdown.csv"
GATES_PATH = CONSTRUCTION_DIR / "quality-gates.csv"
FLEET_PATH = CONSTRUCTION_DIR / "fleet-register.csv"
ROBOT_REGISTER_PATH = CONSTRUCTION_DIR / "robot-interface-register.csv"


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


class OperatingHandoffTests(unittest.TestCase):
    def setUp(self):
        self.raw_input = json.loads(OPERATING_INPUT_PATH.read_text(encoding="utf-8"))
        self.model = load_operating_handoff_input(OPERATING_INPUT_PATH)
        self.manifest_sha = canonical_component_manifest_sha256(
            BUNKER_INPUT_PATH, WORK_PATH, GATES_PATH, FLEET_PATH,
        )

    def test_component_manifest_pin_remains_exact(self):
        self.assertEqual(self.manifest_sha, PINNED_COMPONENT_MANIFEST_SHA256)
        bunker_model = load_bunker_input(BUNKER_INPUT_PATH)
        registers = load_bunker_registers(WORK_PATH, GATES_PATH, FLEET_PATH)
        manifest_bytes = component_manifest_json(
            component_manifest_export(bunker_model, registers)
        ).encode("utf-8")
        self.assertEqual(hashlib.sha256(manifest_bytes).hexdigest(), PINNED_COMPONENT_MANIFEST_SHA256)

    def test_operating_handoff_is_deterministic_and_separates_energy_ledgers(self):
        first = build_operating_handoff(self.model, component_manifest_sha256=self.manifest_sha)
        second = build_operating_handoff(self.model, component_manifest_sha256=self.manifest_sha)
        self.assertEqual(operating_handoff_json(first), operating_handoff_json(second))
        self.assertEqual(first["schema"], OPERATING_HANDOFF_SCHEMA)
        self.assertEqual(first["platform_id"], PLATFORM_ID)
        self.assertEqual(first["component_id"], COMPONENT_ID)
        self.assertEqual(first["component_manifest_pin"]["sha256"], PINNED_COMPONENT_MANIFEST_SHA256)
        self.assertFalse(first["construction_authorized"])
        self.assertFalse(first["physical_operation_authorized"])
        self.assertFalse(first["physical_validation_performed"])
        self.assertFalse(first["one_time_construction_energy_included"])

        ledger = first["operating_energy_ledger"]
        self.assertEqual(ledger["ledger_scope"], "RECURRING_OUTDOOR_OPERATING_ONLY")
        self.assertEqual(ledger["data_classification"], "synthetic_assumption")
        self.assertFalse(ledger["measured_loader_performance"])
        self.assertFalse(ledger["one_time_construction_energy_included"])
        self.assertFalse(ledger["construction_energy_ledger_mutated"])

        # Independent hand arithmetic:
        # outdoor_tagged_tote_move: 4.2 kW * 0.25 h = 1.05 kWh/cycle * 4/day = 4.2 kWh/day, 29.4 kWh/wk
        # raised_bed_supply_staging: 4.8 kW * 0.5 h = 2.4 kWh/cycle * 1/day = 2.4 kWh/day, 16.8 kWh/wk
        # corridor_snow_debris_sweep: 5.5 kW * 0.6 h = 3.3 kWh/cycle * 2/week = 6.6 kWh/wk, 0.942857 kWh/day
        self.assertAlmostEqual(ledger["modeled_daily_delivered_kwh"], 7.542857, places=6)
        self.assertAlmostEqual(ledger["modeled_weekly_delivered_kwh"], 52.8, places=6)
        self.assertAlmostEqual(ledger["modeled_daily_charger_input_kwh"], round(7.542857 / 0.9, 6), places=6)
        self.assertAlmostEqual(ledger["modeled_weekly_charger_input_kwh"], round(52.8 / 0.9, 6), places=6)

        # Verify one-time BUNKER-01 construction energy ledger is completely untouched (246 kWh).
        bunker_model = load_bunker_input(BUNKER_INPUT_PATH)
        registers = load_bunker_registers(WORK_PATH, GATES_PATH, FLEET_PATH)
        construction_energy = construction_energy_export(bunker_model, registers)
        self.assertEqual(construction_energy["modeledOnlySubtotal_kWh"], 246.0)
        self.assertFalse(construction_energy["habitatDailyOperatingDemandIncluded"])
        self.assertNotAlmostEqual(
            ledger["modeled_weekly_delivered_kwh"], construction_energy["modeledOnlySubtotal_kWh"],
        )

        # Every task cycle is explicitly labeled synthetic_assumption and non-measured.
        cycle_ids = [row["cycle_id"] for row in first["task_cycles"]]
        self.assertEqual(
            cycle_ids,
            ["outdoor_tagged_tote_move", "raised_bed_supply_staging", "corridor_snow_debris_sweep"],
        )
        for row in first["task_cycles"]:
            self.assertEqual(row["data_classification"], "synthetic_assumption")
            self.assertFalse(row["measured_loader_performance"])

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
                    parse_operating_handoff_input(mutated)

        forbidden_text_cases = (
            ("anonymousSiteLabel", "29.6516, -82.3248"),
            ("syntheticNotice", "GPS 29.6516 -82.3248"),
            ("syntheticNotice", "Located at 123 Main Street"),
            ("syntheticNotice", "Assessor parcel number 45-678"),
            ("syntheticNotice", "APN 123-456-789"),
            ("syntheticNotice", "See https://example.invalid/map?lat=29.6&lon=-82.3"),
        )
        for field_name, value in forbidden_text_cases:
            with self.subTest(field=field_name, value=value):
                mutated = copy.deepcopy(self.raw_input)
                mutated[field_name] = value
                with self.assertRaises(ConfigError):
                    parse_operating_handoff_input(mutated)

    def test_authorization_and_separation_flags_cannot_be_enabled(self):
        for flag in (
            "siteKnown",
            "constructionAuthorized",
            "physicalOperationAuthorized",
            "physicalValidationPerformed",
            "oneTimeConstructionEnergyIncluded",
        ):
            with self.subTest(flag=flag):
                mutated = copy.deepcopy(self.raw_input)
                mutated[flag] = True
                with self.assertRaises(ConfigError):
                    parse_operating_handoff_input(mutated)

        export = build_operating_handoff(self.model, component_manifest_sha256=self.manifest_sha)
        for field in (
            "construction_authorized",
            "physical_operation_authorized",
            "one_time_construction_energy_included",
        ):
            tampered = copy.deepcopy(export)
            tampered[field] = True
            with self.assertRaises(ConfigError):
                validate_operating_handoff_export(tampered)

        tampered_ledger = copy.deepcopy(export)
        tampered_ledger["operating_energy_ledger"]["modeled_daily_delivered_kwh"] = 999.0
        with self.assertRaises(ConfigError):
            validate_operating_handoff_export(tampered_ledger)

    def test_cli_operating_handoff_deterministic_and_accepts_supplied_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            bunker_dir = tmp / "bunker"
            bunker_proc = _run_cli("bunker", "--output-dir", bunker_dir)
            self.assertEqual(bunker_proc.returncode, 0, bunker_proc.stderr)
            manifest_path = bunker_dir / "component-manifest.json"
            self.assertEqual(
                hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                PINNED_COMPONENT_MANIFEST_SHA256,
            )
            self.assertEqual(
                component_manifest_sha256_from_file(manifest_path),
                PINNED_COMPONENT_MANIFEST_SHA256,
            )

            out_a = tmp / "handoff-a"
            out_b = tmp / "handoff-b"
            proc_a = _run_cli("operating-handoff", "--output-dir", out_a, "--json")
            proc_b = _run_cli("operating-handoff", "--output-dir", out_b, "--json")
            self.assertEqual(proc_a.returncode, 0, proc_a.stderr)
            self.assertEqual(proc_b.returncode, 0, proc_b.stderr)
            self.assertEqual(proc_a.stdout, proc_b.stdout)
            self.assertEqual((out_a / "result.json").read_bytes(), (out_b / "result.json").read_bytes())
            self.assertEqual((out_a / "result.json").read_text(encoding="utf-8"), proc_a.stdout)

            out_supplied = tmp / "handoff-supplied"
            proc_supplied = _run_cli(
                "operating-handoff", "--manifest", manifest_path, "--output-dir", out_supplied, "--json",
            )
            self.assertEqual(proc_supplied.returncode, 0, proc_supplied.stderr)
            supplied_payload = json.loads(proc_supplied.stdout)
            self.assertEqual(
                supplied_payload["component_manifest_pin"]["sha256"],
                PINNED_COMPONENT_MANIFEST_SHA256,
            )
            self.assertEqual(
                supplied_payload["component_manifest_pin"]["source"],
                "supplied_component_manifest",
            )

            # Fail-closed CLI check when input contains GPS coordinates.
            bad_input = copy.deepcopy(self.raw_input)
            bad_input["latitude"] = 29.65
            bad_path = tmp / "private.json"
            bad_path.write_text(json.dumps(bad_input), encoding="utf-8")
            bad_out = tmp / "should-not-exist"
            bad_proc = _run_cli("operating-handoff", "--input", bad_path, "--output-dir", bad_out, "--json")
            self.assertEqual(bad_proc.returncode, 2)
            self.assertIn("ERROR:", bad_proc.stderr)
            self.assertIn("private location", bad_proc.stderr)
            self.assertFalse(bad_out.exists())

    def test_existing_example_handoff_bytes_unchanged(self):
        # SHA-256 pinned before the fail-closed work-package change; the canonical example
        # declares no workPackageId and must keep producing byte-identical output.
        payload = operating_handoff_json(
            build_operating_handoff(self.model, component_manifest_sha256=self.manifest_sha)
        )
        self.assertEqual(
            hashlib.sha256(payload.encode("utf-8")).hexdigest(),
            "cd786bfc00b591bac2b99f91e0ee49a9f045fa40496e003c9fe40da2fbb15dd7",
        )

    def test_work_package_linkage_fails_closed_when_absent_or_unverifiable(self):
        mutated = copy.deepcopy(self.raw_input)
        mutated["taskCycles"][1]["workPackageId"] = "BW-999"
        declared = parse_operating_handoff_input(mutated)
        with self.assertRaisesRegex(ConfigError, "BW-999 absent from the work-breakdown register"):
            build_operating_handoff(
                declared, component_manifest_sha256=self.manifest_sha, work_breakdown=WORK_PATH,
            )
        with self.assertRaisesRegex(ConfigError, "no work-breakdown register was supplied"):
            build_operating_handoff(declared, component_manifest_sha256=self.manifest_sha)

        malformed = copy.deepcopy(self.raw_input)
        malformed["taskCycles"][0]["workPackageId"] = "bw-7"
        with self.assertRaisesRegex(ConfigError, "workPackageId"):
            parse_operating_handoff_input(malformed)

    def test_declared_valid_work_package_adds_no_energy_and_keeps_bytes(self):
        mutated = copy.deepcopy(self.raw_input)
        mutated["taskCycles"][0]["workPackageId"] = "BW-007"
        declared = parse_operating_handoff_input(mutated)
        export = build_operating_handoff(
            declared, component_manifest_sha256=self.manifest_sha, work_breakdown=WORK_PATH,
        )
        payload = operating_handoff_json(export)
        self.assertEqual(
            hashlib.sha256(payload.encode("utf-8")).hexdigest(),
            "cd786bfc00b591bac2b99f91e0ee49a9f045fa40496e003c9fe40da2fbb15dd7",
        )
        self.assertFalse(export["one_time_construction_energy_included"])
        self.assertFalse(export["operating_energy_ledger"]["one_time_construction_energy_included"])
        self.assertFalse(export["operating_energy_ledger"]["construction_energy_ledger_mutated"])
        self.assertEqual(export["component_manifest_pin"]["sha256"], PINNED_COMPONENT_MANIFEST_SHA256)

    def test_manifest_pin_mismatch_rejected(self):
        with self.assertRaisesRegex(ConfigError, "component-manifest pin mismatch"):
            build_operating_handoff(
                self.model,
                component_manifest_sha256="0" * 64,
                expected_component_manifest_sha256=self.manifest_sha,
            )

    def test_missing_work_package_fixture_cli_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "missing-wp-out"
            proc = _run_cli(
                "operating-handoff", "--input", MISSING_WORK_PACKAGE_INPUT_PATH,
                "--output-dir", out, "--json",
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("ERROR:", proc.stderr)
            self.assertIn("BW-999", proc.stderr)
            self.assertIn("absent from the work-breakdown register", proc.stderr)
            self.assertFalse(out.exists())

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema package unavailable")
    def test_optional_jsonschema_validation_for_operating_handoff(self):
        import jsonschema

        in_schema = json.loads((ROOT / "schemas/operating-handoff-input.schema.json").read_text(encoding="utf-8"))
        out_schema = json.loads((ROOT / "schemas/operating-handoff.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(in_schema)
        jsonschema.Draft202012Validator.check_schema(out_schema)
        jsonschema.Draft202012Validator(in_schema).validate(self.raw_input)
        missing_work_package_input = json.loads(MISSING_WORK_PACKAGE_INPUT_PATH.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(in_schema).validate(missing_work_package_input)
        export = build_operating_handoff(self.model, component_manifest_sha256=self.manifest_sha)
        jsonschema.Draft202012Validator(out_schema).validate(export)


class RobotInterfacesTests(unittest.TestCase):
    def test_robot_interfaces_export_extracts_humanoid_rows_and_csv_pins(self):
        first = export_robot_interfaces(ROBOT_REGISTER_PATH, WORK_PATH, GATES_PATH)
        second = export_robot_interfaces(ROBOT_REGISTER_PATH, WORK_PATH, GATES_PATH)
        self.assertEqual(robot_interfaces_json(first), robot_interfaces_json(second))
        self.assertEqual(first["schema"], ROBOT_INTERFACES_SCHEMA)
        self.assertEqual(first["work_packages_total"], 22)
        self.assertFalse(first["manufacturing_release"])
        self.assertFalse(first["construction_authorized"])
        self.assertFalse(first["physical_validation_performed"])
        self.assertEqual(first["human_gates_total"], 15)
        self.assertEqual(first["human_gates_resolved"], 0)
        self.assertTrue(first["all_human_gates_unresolved"])

        pins = first["source_csv_pins"]
        self.assertEqual(pins["robot_interface_register"]["sha256"], sha256_file_hex(ROBOT_REGISTER_PATH))
        self.assertEqual(pins["work_breakdown"]["sha256"], sha256_file_hex(WORK_PATH))
        self.assertEqual(pins["quality_gates"]["sha256"], sha256_file_hex(GATES_PATH))

        self.assertEqual(
            first["role_class_counts"],
            {
                "human": 15,
                "wheeled-concept": 2,
                "tracked-concept": 2,
                "humanoid-concept": 3,
            },
        )
        humanoids = first["humanoid_work_packages"]
        self.assertEqual(len(humanoids), 3)
        self.assertEqual(
            [(row["task_id"], row["work_package_id"]) for row in humanoids],
            [("RI-015", "BW-015"), ("RI-019", "BW-019"), ("RI-020", "BW-020")],
        )
        expected_details = {
            "RI-015": {
                "work_package_id": "BW-015",
                "title": "Waterproofing drainage completion and verification",
                "prerequisites": ["BW-014"],
                "gates": ["BG-009", "BG-010"],
                "autonomy_class": "teleop-concept",
            },
            "RI-019": {
                "work_package_id": "BW-019",
                "title": "Ventilation lighting network sensors and fire systems fit-out",
                "prerequisites": ["BW-018"],
                "gates": ["BG-010", "BG-012"],
                "autonomy_class": "teleop-concept",
            },
            "RI-020": {
                "work_package_id": "BW-020",
                "title": "Integrated systems inspection commissioning and emergency review",
                "prerequisites": ["BW-018", "BW-019"],
                "gates": ["BG-010", "BG-012"],
                "autonomy_class": "supervised-sim-concept",
            },
        }
        for row in humanoids:
            spec = expected_details[row["task_id"]]
            self.assertEqual(row["work_package_id"], spec["work_package_id"])
            self.assertEqual(row["work_package_title"], spec["title"])
            self.assertEqual(row["prerequisite_work_package_ids"], spec["prerequisites"])
            self.assertEqual(row["human_gate_ids"], spec["gates"])
            self.assertEqual(row["autonomy_class"], spec["autonomy_class"])
            self.assertEqual(row["evidence_status"], "concept")
            self.assertTrue(row["all_linked_gates_unresolved"])
            self.assertEqual(len(row["linked_human_gates"]), len(spec["gates"]))
            for gate in row["linked_human_gates"]:
                self.assertEqual(gate["status"], "UNRESOLVED")

    def test_robot_interfaces_rejects_resolved_gate_or_tampered_release_flag(self):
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
            with self.assertRaises(ConfigError):
                export_robot_interfaces(ROBOT_REGISTER_PATH, WORK_PATH, gates_copy)

        export = export_robot_interfaces(ROBOT_REGISTER_PATH, WORK_PATH, GATES_PATH)
        for field, bad_value in (
            ("manufacturing_release", True),
            ("construction_authorized", True),
            ("human_gates_resolved", 1),
            ("all_human_gates_unresolved", False),
        ):
            tampered = copy.deepcopy(export)
            tampered[field] = bad_value
            with self.assertRaises(ConfigError):
                validate_robot_interfaces_export(tampered)

    def test_cli_robot_interfaces_deterministic_and_preserves_bunker_manifest_pin(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_a = tmp / "ri-a"
            out_b = tmp / "ri-b"
            proc_a = _run_cli("robot-interfaces", "--output-dir", out_a, "--json")
            proc_b = _run_cli("robot-interfaces", "--output-dir", out_b, "--json")
            self.assertEqual(proc_a.returncode, 0, proc_a.stderr)
            self.assertEqual(proc_b.returncode, 0, proc_b.stderr)
            self.assertEqual(proc_a.stdout, proc_b.stdout)
            self.assertEqual((out_a / "result.json").read_bytes(), (out_b / "result.json").read_bytes())
            self.assertEqual((out_a / "result.json").read_text(encoding="utf-8"), proc_a.stdout)

            # Verify oce bunker component-manifest.json SHA-256 is unchanged.
            bunker_dir = tmp / "bunker"
            bunker_proc = _run_cli("bunker", "--output-dir", bunker_dir)
            self.assertEqual(bunker_proc.returncode, 0, bunker_proc.stderr)
            manifest_sha = hashlib.sha256((bunker_dir / "component-manifest.json").read_bytes()).hexdigest()
            self.assertEqual(manifest_sha, PINNED_COMPONENT_MANIFEST_SHA256)

    def test_repository_validation_reports_new_counters(self):
        report = validate_repository(ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["operatingHandoffInputsChecked"], 1)
        self.assertEqual(report["robotInterfacesChecked"], 1)

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema package unavailable")
    def test_optional_jsonschema_validation_for_robot_interfaces(self):
        import jsonschema

        schema = json.loads((ROOT / "schemas/robot-interfaces.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        export = export_robot_interfaces(ROBOT_REGISTER_PATH, WORK_PATH, GATES_PATH)
        jsonschema.Draft202012Validator(schema).validate(export)


if __name__ == "__main__":
    unittest.main()

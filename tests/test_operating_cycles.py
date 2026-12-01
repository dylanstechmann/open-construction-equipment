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
    component_manifest_export,
    component_manifest_json,
    construction_energy_export,
    load_bunker_input,
    load_bunker_registers,
)
from open_construction_equipment.config import ConfigError
from open_construction_equipment.operations_handoff import (
    COMPONENT_ID,
    DEFAULT_OPERATING_CYCLE_DAYS,
    MAX_OPERATING_CYCLE_DAYS,
    OPERATING_CYCLES_SCHEMA,
    PLATFORM_ID,
    build_operating_cycles,
    canonical_component_manifest_sha256,
    component_manifest_sha256_from_file,
    load_operating_handoff_input,
    operating_cycles_json,
    parse_operating_handoff_input,
    validate_operating_cycles_export,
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


class OperatingCyclesTests(unittest.TestCase):
    def setUp(self):
        self.raw_input = json.loads(OPERATING_INPUT_PATH.read_text(encoding="utf-8"))
        self.model = load_operating_handoff_input(OPERATING_INPUT_PATH)
        self.manifest_sha = canonical_component_manifest_sha256(
            BUNKER_INPUT_PATH, WORK_PATH, GATES_PATH, FLEET_PATH,
        )

    def _build(self, days: int) -> dict:
        return build_operating_cycles(
            self.model,
            days=days,
            component_manifest_sha256=self.manifest_sha,
            quality_gates=GATES_PATH,
        )

    def test_component_manifest_pin_remains_exact(self):
        self.assertEqual(self.manifest_sha, PINNED_COMPONENT_MANIFEST_SHA256)
        bunker_model = load_bunker_input(BUNKER_INPUT_PATH)
        registers = load_bunker_registers(WORK_PATH, GATES_PATH, FLEET_PATH)
        manifest_bytes = component_manifest_json(
            component_manifest_export(bunker_model, registers)
        ).encode("utf-8")
        self.assertEqual(hashlib.sha256(manifest_bytes).hexdigest(), PINNED_COMPONENT_MANIFEST_SHA256)

    def test_day_count_arithmetic_determinism_and_separation(self):
        # Independent hand arithmetic for the default synthetic day:
        # 4.2 + 2.4 + 6.6/7 = 7.542857 kWh/day delivered, 1.671429 h/day.
        for days in (1, 3, DEFAULT_OPERATING_CYCLE_DAYS, MAX_OPERATING_CYCLE_DAYS):
            with self.subTest(days=days):
                first = self._build(days)
                second = self._build(days)
                self.assertEqual(operating_cycles_json(first), operating_cycles_json(second))
                self.assertEqual(first["schema"], OPERATING_CYCLES_SCHEMA)
                self.assertEqual(first["platform_id"], PLATFORM_ID)
                self.assertEqual(first["component_id"], COMPONENT_ID)
                self.assertEqual(first["days"], days)
                self.assertEqual(first["component_manifest_pin"]["sha256"], PINNED_COMPONENT_MANIFEST_SHA256)
                self.assertFalse(first["construction_authorized"])
                self.assertFalse(first["physical_operation_authorized"])
                self.assertFalse(first["physical_validation_performed"])
                self.assertFalse(first["one_time_construction_energy_included"])

                ledger = first["cumulative_operating_energy"]
                self.assertEqual(ledger["ledger_scope"], "RECURRING_OUTDOOR_OPERATING_ONLY")
                self.assertEqual(ledger["day_count"], days)
                self.assertEqual(ledger["data_classification"], "synthetic_assumption")
                self.assertFalse(ledger["measured_loader_performance"])
                self.assertFalse(ledger["construction_energy_ledger_mutated"])
                self.assertAlmostEqual(
                    ledger["modeled_cumulative_delivered_kwh"], round(7.542857 * days, 6), places=6,
                )
                self.assertAlmostEqual(
                    ledger["modeled_cumulative_operating_hours"], round(1.671429 * days, 6), places=6,
                )

                rows = first["daily_operating_ledger"]
                self.assertEqual(len(rows), days)
                for index, row in enumerate(rows, 1):
                    self.assertEqual(row["day_index"], index)
                    self.assertAlmostEqual(row["modeled_delivered_kwh"], 7.542857, places=6)
                    self.assertAlmostEqual(
                        row["cumulative_delivered_kwh"], round(7.542857 * index, 6), places=6,
                    )
                self.assertAlmostEqual(rows[-1]["cumulative_delivered_kwh"], ledger["modeled_cumulative_delivered_kwh"], places=6)

                packages = first["work_package_recurring_totals"]
                self.assertEqual(
                    [row["cycle_id"] for row in packages],
                    ["outdoor_tagged_tote_move", "raised_bed_supply_staging", "corridor_snow_debris_sweep"],
                )
                for row, (daily, hours) in zip(packages, ((4.2, 1.0), (2.4, 0.5), (0.942857, 0.171429))):
                    self.assertAlmostEqual(row["modeled_daily_energy_kwh"], daily, places=6)
                    self.assertAlmostEqual(row["modeled_cumulative_energy_kwh"], round(daily * days, 6), places=6)
                    self.assertAlmostEqual(row["modeled_cumulative_operating_hours"], round(hours * days, 6), places=6)

        # One-time BUNKER-01 construction energy stays at 246 kWh and is never mixed in.
        bunker_model = load_bunker_input(BUNKER_INPUT_PATH)
        registers = load_bunker_registers(WORK_PATH, GATES_PATH, FLEET_PATH)
        construction_energy = construction_energy_export(bunker_model, registers)
        self.assertEqual(construction_energy["modeledOnlySubtotal_kWh"], 246.0)
        seven_days = self._build(7)
        self.assertAlmostEqual(
            seven_days["cumulative_operating_energy"]["modeled_cumulative_delivered_kwh"], 52.799999, places=6,
        )
        self.assertNotAlmostEqual(
            seven_days["cumulative_operating_energy"]["modeled_cumulative_delivered_kwh"],
            construction_energy["modeledOnlySubtotal_kWh"],
        )

    def test_days_bounds_fail_closed(self):
        for bad_days in (0, -1, MAX_OPERATING_CYCLE_DAYS + 1, True, 2.5):
            with self.subTest(days=bad_days):
                with self.assertRaisesRegex(ConfigError, "between 1 and"):
                    self._build(bad_days)

    def test_privacy_boundary_rejects_coordinates_and_parcel_identifiers(self):
        for key, value in (
            ("latitude", 29.6516),
            ("longitude", -82.3248),
            ("geohash", "djmv52"),
            ("parcelId", "PARCEL-999"),
        ):
            with self.subTest(forbidden_key=key):
                mutated = copy.deepcopy(self.raw_input)
                mutated[key] = value
                with self.assertRaisesRegex(ConfigError, "private location"):
                    parse_operating_handoff_input(mutated)

        export = self._build(3)
        tampered = copy.deepcopy(export)
        tampered["notice"] = "See https://example.invalid/map?lat=29.6&lon=-82.3"
        with self.assertRaises(ConfigError):
            validate_operating_cycles_export(tampered)

    def test_gate_rollup_stays_unresolved_and_resolved_gate_fails_closed(self):
        export = self._build(3)
        rollup = export["human_gate_rollup"]
        self.assertEqual(rollup["human_gates_total"], 15)
        self.assertEqual(rollup["human_gates_resolved"], 0)
        self.assertTrue(rollup["all_human_gates_unresolved"])
        self.assertEqual(rollup["days_reviewed"], 3)
        self.assertEqual(
            rollup["unresolved_human_gate_ids"], [f"BG-{number:03d}" for number in range(1, 16)],
        )

        for mutate in (
            lambda item: item["human_gate_rollup"].update(human_gates_resolved=1),
            lambda item: item["human_gate_rollup"].update(all_human_gates_unresolved=False),
            lambda item: item["human_gate_rollup"].update(days_reviewed=4),
            lambda item: item["human_gate_rollup"].update(unresolved_human_gate_ids=["BG-001"]),
            lambda item: item["human_gate_rollup"]["unresolved_human_gate_ids"].reverse(),
        ):
            tampered = copy.deepcopy(export)
            mutate(tampered)
            with self.assertRaises(ConfigError):
                validate_operating_cycles_export(tampered)

        with tempfile.TemporaryDirectory() as directory:
            gates_copy = Path(directory) / "quality-gates.csv"
            with GATES_PATH.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            rows[0]["status"] = "APPROVED"
            with gates_copy.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ConfigError, "must remain UNRESOLVED"):
                build_operating_cycles(
                    self.model,
                    days=3,
                    component_manifest_sha256=self.manifest_sha,
                    quality_gates=gates_copy,
                )

    def test_cli_operating_cycles_deterministic_and_accepts_days_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_a = tmp / "cycles-a"
            out_b = tmp / "cycles-b"
            proc_a = _run_cli("operating-cycles", "--days", "3", "--output-dir", out_a, "--json")
            proc_b = _run_cli("operating-cycles", "--days", "3", "--output-dir", out_b, "--json")
            self.assertEqual(proc_a.returncode, 0, proc_a.stderr)
            self.assertEqual(proc_b.returncode, 0, proc_b.stderr)
            self.assertEqual(proc_a.stdout, proc_b.stdout)
            self.assertEqual((out_a / "result.json").read_bytes(), (out_b / "result.json").read_bytes())
            self.assertEqual((out_a / "result.json").read_text(encoding="utf-8"), proc_a.stdout)
            payload = json.loads(proc_a.stdout)
            self.assertEqual(payload["days"], 3)
            self.assertEqual(len(payload["daily_operating_ledger"]), 3)
            self.assertEqual(
                payload["component_manifest_pin"]["sha256"], PINNED_COMPONENT_MANIFEST_SHA256,
            )

            bunker_dir = tmp / "bunker"
            bunker_proc = _run_cli("bunker", "--output-dir", bunker_dir)
            self.assertEqual(bunker_proc.returncode, 0, bunker_proc.stderr)
            manifest_path = bunker_dir / "component-manifest.json"
            self.assertEqual(
                hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                PINNED_COMPONENT_MANIFEST_SHA256,
            )
            out_supplied = tmp / "cycles-supplied"
            proc_supplied = _run_cli(
                "operating-cycles", "--manifest", manifest_path, "--output-dir", out_supplied, "--json",
            )
            self.assertEqual(proc_supplied.returncode, 0, proc_supplied.stderr)
            supplied_payload = json.loads(proc_supplied.stdout)
            self.assertEqual(
                supplied_payload["component_manifest_pin"]["sha256"], PINNED_COMPONENT_MANIFEST_SHA256,
            )
            self.assertEqual(
                supplied_payload["component_manifest_pin"]["source"], "supplied_component_manifest",
            )
            self.assertEqual(component_manifest_sha256_from_file(manifest_path), PINNED_COMPONENT_MANIFEST_SHA256)

            bad_out = tmp / "should-not-exist"
            bad_days = _run_cli("operating-cycles", "--days", "31", "--output-dir", bad_out, "--json")
            self.assertEqual(bad_days.returncode, 2)
            self.assertIn("ERROR:", bad_days.stderr)
            self.assertFalse(bad_out.exists())

            bad_input = copy.deepcopy(self.raw_input)
            bad_input["latitude"] = 29.65
            bad_path = tmp / "private.json"
            bad_path.write_text(json.dumps(bad_input), encoding="utf-8")
            bad_proc = _run_cli("operating-cycles", "--input", bad_path, "--output-dir", bad_out, "--json")
            self.assertEqual(bad_proc.returncode, 2)
            self.assertIn("private location", bad_proc.stderr)
            self.assertFalse(bad_out.exists())

    def test_repository_validation_reports_new_counters_without_altering_existing(self):
        report = validate_repository(ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["operatingCyclesChecked"], 1)
        self.assertEqual(report["operatingHandoffInputsChecked"], 1)
        self.assertEqual(report["robotInterfacesChecked"], 1)

    def test_existing_example_cycles_bytes_unchanged(self):
        # SHA-256 values pinned before the fail-closed work-package change; the canonical
        # example declares no workPackageId and must keep producing byte-identical output.
        expected = {
            1: "35c1ebd94d65db4d7e0795da1cea6a28d8a97e0977fe36ff08a9a3e7fc7d760f",
            3: "6bfcd1c3dde13955b273ebf784c1143532359e737e6be44e6da537038fde5144",
            7: "4925d70bdecb347d9079e073f4c6536a42a0629292e3c41821fb5fb01f0cc8cf",
            30: "c4b291329ff2d7076cc38d94eda5d83d2ef50e70fc8c24ccf50daf679a3662f8",
        }
        for days, digest in expected.items():
            with self.subTest(days=days):
                payload = operating_cycles_json(self._build(days))
                self.assertEqual(hashlib.sha256(payload.encode("utf-8")).hexdigest(), digest)

    def test_work_package_linkage_rejects_absent_package_and_keeps_valid_bytes(self):
        fixture = load_operating_handoff_input(MISSING_WORK_PACKAGE_INPUT_PATH)
        with self.assertRaisesRegex(ConfigError, "BW-999 absent from the work-breakdown register"):
            build_operating_cycles(
                fixture, days=3, component_manifest_sha256=self.manifest_sha,
                quality_gates=GATES_PATH, work_breakdown=WORK_PATH,
            )

        # Declaring a valid register work package is an identity cross-reference only:
        # no one-time construction energy is added and the canonical bytes are unchanged.
        mutated = copy.deepcopy(self.raw_input)
        mutated["taskCycles"][0]["workPackageId"] = "BW-016"
        declared = parse_operating_handoff_input(mutated)
        export = build_operating_cycles(
            declared, days=7, component_manifest_sha256=self.manifest_sha,
            quality_gates=GATES_PATH, work_breakdown=WORK_PATH,
        )
        payload = operating_cycles_json(export)
        self.assertEqual(
            hashlib.sha256(payload.encode("utf-8")).hexdigest(),
            "4925d70bdecb347d9079e073f4c6536a42a0629292e3c41821fb5fb01f0cc8cf",
        )
        cumulative = export["cumulative_operating_energy"]
        self.assertFalse(cumulative["one_time_construction_energy_included"])
        self.assertFalse(cumulative["construction_energy_ledger_mutated"])
        rollup = export["human_gate_rollup"]
        self.assertEqual(rollup["human_gates_total"], 15)
        self.assertEqual(rollup["human_gates_resolved"], 0)
        self.assertTrue(rollup["all_human_gates_unresolved"])
        self.assertEqual(rollup["days_reviewed"], 7)
        self.assertEqual(
            rollup["unresolved_human_gate_ids"], [f"BG-{number:03d}" for number in range(1, 16)],
        )

    def test_work_package_linkage_and_pin_mismatch_fail_closed(self):
        with self.assertRaisesRegex(ConfigError, "no work-breakdown register was supplied"):
            build_operating_cycles(
                load_operating_handoff_input(MISSING_WORK_PACKAGE_INPUT_PATH),
                days=3, component_manifest_sha256=self.manifest_sha, quality_gates=GATES_PATH,
            )
        with self.assertRaisesRegex(ConfigError, "component-manifest pin mismatch"):
            build_operating_cycles(
                self.model, days=3, component_manifest_sha256="0" * 64,
                quality_gates=GATES_PATH, expected_component_manifest_sha256=self.manifest_sha,
            )

    def test_missing_work_package_fixture_cli_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "missing-wp-out"
            proc = _run_cli(
                "operating-cycles", "--input", MISSING_WORK_PACKAGE_INPUT_PATH,
                "--output-dir", out, "--json",
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("ERROR:", proc.stderr)
            self.assertIn("BW-999", proc.stderr)
            self.assertIn("absent from the work-breakdown register", proc.stderr)
            self.assertFalse(out.exists())

    def test_manifest_pin_mismatch_cli_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            modified_work = tmp / "work-breakdown-modified.csv"
            with WORK_PATH.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            rows[0]["name"] = rows[0]["name"] + " (synthetic fixture rename)"
            with modified_work.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

            bunker_dir = tmp / "bunker-modified"
            bunker_proc = _run_cli("bunker", "--work-breakdown", modified_work, "--output-dir", bunker_dir)
            self.assertEqual(bunker_proc.returncode, 0, bunker_proc.stderr)
            modified_manifest = bunker_dir / "component-manifest.json"
            self.assertNotEqual(
                hashlib.sha256(modified_manifest.read_bytes()).hexdigest(),
                PINNED_COMPONENT_MANIFEST_SHA256,
            )

            out = tmp / "should-not-exist"
            proc = _run_cli("operating-cycles", "--manifest", modified_manifest, "--output-dir", out, "--json")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("component-manifest pin mismatch", proc.stderr)
            self.assertFalse(out.exists())

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema package unavailable")
    def test_optional_jsonschema_validation_for_operating_cycles(self):
        import jsonschema

        schema = json.loads((ROOT / "schemas/operating-cycles.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        export = self._build(3)
        jsonschema.Draft202012Validator(schema).validate(export)


if __name__ == "__main__":
    unittest.main()

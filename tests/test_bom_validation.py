# SPDX-License-Identifier: Apache-2.0
import csv
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from open_construction_equipment.bom import read_bom, summarize_bom
from open_construction_equipment.validation import repository_root, validate_repository

ROOT = repository_root()


class BomTests(unittest.TestCase):
    def test_bom_totals_and_groups(self):
        report = summarize_bom(ROOT / "hardware/ctl01/bom/ctl01-bom.csv")
        self.assertEqual(report["itemCount"], 63)
        self.assertEqual(report["totalQuantity"], 70)
        self.assertIn("Structure", report["bySubsystem"])
        self.assertIn("yes", report["bySafetyCriticality"])
        self.assertEqual(report["bySafetyCriticality"]["yes"]["items"] + report["bySafetyCriticality"]["no"]["items"], 63)
        self.assertNotEqual(report["status"], "RELEASED")

    def test_duplicate_and_bad_quantity_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bom.csv"
            shutil.copyfile(ROOT / "hardware/ctl01/bom/ctl01-bom.csv", path)
            rows = list(csv.reader(path.read_text(encoding="utf-8").splitlines()))
            rows[1][3] = "0"
            path.write_text("\n".join(",".join(row) for row in rows), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "positive"):
                read_bom(path)


class RepositoryValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._template_dir = tempfile.TemporaryDirectory(prefix="oce-validation-template-")
        cls._template_root = Path(cls._template_dir.name)
        for name in ("configs", "docs", "examples", "hardware", "maintenance", "manufacturing", "projects", "schemas"):
            shutil.copytree(ROOT / name, cls._template_root / name)
        shutil.copytree(ROOT / "src", cls._template_root / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copyfile(ROOT / "LICENSE", cls._template_root / "LICENSE")
        shutil.copyfile(ROOT / "pyproject.toml", cls._template_root / "pyproject.toml")

    @classmethod
    def tearDownClass(cls):
        cls._template_dir.cleanup()

    def test_current_repository_passes(self):
        report = validate_repository(ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertFalse(report["physicalValidationPerformed"])
        self.assertGreaterEqual(report["jsonFilesChecked"], 10)
        for counter in (
            "analysisInputsChecked",
            "analysisLc002InputsChecked",
            "analysisLc003InputsChecked",
            "analysisHydraulicInputsChecked",
            "analysisElectricalThermalInputsChecked",
            "physicsInputsChecked", "cadScenesChecked", "powertrainInputsChecked",
            "geohazardScreenInputsChecked", "geohazardAdaptInputsChecked", "economicsInputsChecked",
        ):
            self.assertEqual(report[counter], 1)
        self.assertEqual(report["analysisTraceIdsChecked"], 9)
        self.assertEqual(report["extendedAnalysisTraceIdsChecked"], 69)
        self.assertEqual(report["explorerArtifactsChecked"], 1)
        self.assertEqual(report["portfolioSummaryChecked"], 1)

    def make_copy(self, directory):
        target = Path(directory)
        shutil.copytree(self._template_root, target, dirs_exist_ok=True)
        return target

    def test_csv_width_and_procedure_cross_reference_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            schedule = root / "maintenance/ctl01/service-schedule.csv"
            with schedule.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            rows[0]["linked_procedure"] = "PR-999"
            with schedule.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("PR-999" in error for error in report["errors"]))

    def test_csv_row_width_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            schedule = root / "maintenance/ctl01/service-schedule.csv"
            lines = schedule.read_text(encoding="utf-8").splitlines()
            lines[1] += ",extra"
            schedule.write_text("\n".join(lines) + "\n", encoding="utf-8")
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("columns" in error for error in report["errors"]))

    def test_duplicate_json_keys_and_nonstandard_constants_fail(self):
        for name, content in (
            ("duplicate", '{"recordType": "first", "recordType": "second"}'),
            ("nan", '{"value": NaN}'),
            ("infinity", '{"value": Infinity}'),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                root = self.make_copy(directory)
                (root / "configs/ctl01.simulation.json").write_text(content, encoding="utf-8")
                report = validate_repository(root)
                self.assertEqual(report["status"], "failed")
                expected = "duplicate JSON key" if name == "duplicate" else "non-standard JSON"
                self.assertTrue(any(expected in error for error in report["errors"]), report["errors"])

    def test_nonfinite_design_input_number_fails_semantic_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            path = root / "hardware/ctl01/design-inputs.json"
            path.write_text(path.read_text(encoding="utf-8").replace('"value": 2200', '"value": 1e999', 1), encoding="utf-8")
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("value must be finite" in error for error in report["errors"]), report["errors"])

    def test_unterminated_csv_fails_strict_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            path = root / "hardware/ctl01/bom/ctl01-bom.csv"
            path.write_text(path.read_text(encoding="utf-8") + '"unterminated,row\n', encoding="utf-8")
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("unexpected end of data" in error for error in report["errors"]), report["errors"])

    def test_stale_provenance_and_license_phrases_fail(self):
        mutations = (
            ("hardware/ctl01/cad/parameters.scad", "machine_width = 1500; // Owner concept target\n"),
            ("hardware/ctl01/interface-control.md", "These are owner-provided targets.\n"),
            ("LICENSE", "No software package is included in this phase.\n"),
            ("projects/bunker01/requirements.md", "These synthetic values are owner-supplied targets.\n"),
            ("docs/engineering-status.md", "These metrics are owner-provided targets.\n"),
            ("docs/index.html", "\n<!-- These metrics are owner-provided targets. -->\n"),
            ("manufacturing/ctl01/README.md", "These tolerances are owner-supplied targets.\n"),
        )
        for relative, content in mutations:
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as directory:
                root = self.make_copy(directory)
                path = root / relative
                path.write_text(path.read_text(encoding="utf-8") + content, encoding="utf-8")
                report = validate_repository(root)
                self.assertEqual(report["status"], "failed")
                self.assertTrue(any(relative in error for error in report["errors"]), report["errors"])

    def test_analysis_provenance_and_unknown_trace_fail_semantic_validation(self):
        for mutation in ("missing_provenance", "unknown_trace"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = self.make_copy(directory)
                path = root / "examples/analysis/synthetic-lc001.json"
                data = json.loads(path.read_text(encoding="utf-8"))
                if mutation == "missing_provenance":
                    del data["inputs"]["supports"]["frontX_m"]["provenance"]
                else:
                    data["inputs"]["machine"]["mass_kg"]["provenance"]["traceIds"] = ["DI-NOT-A-TRACE"]
                path.write_text(json.dumps(data), encoding="utf-8")
                report = validate_repository(root)
                self.assertEqual(report["status"], "failed")
                self.assertTrue(any("analysis input" in error for error in report["errors"]), report["errors"])

    def test_huge_analysis_integer_returns_failed_validation_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            path = root / "examples/analysis/synthetic-lc001.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["inputs"]["machine"]["mass_kg"]["value"] = 10**400
            path.write_text(json.dumps(data), encoding="utf-8")
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["analysisInputsChecked"], 0)
            self.assertTrue(
                any("analysis input" in error and "finite number" in error for error in report["errors"]),
                report["errors"],
            )

    def test_analysis_trace_must_exist_in_actual_source_registers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            path = root / "hardware/ctl01/safety/safety-requirements.csv"
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle, strict=True))
            for row in rows:
                if row["requirement_id"] == "SR-006":
                    row["requirement_id"] = "SR-RENAMED"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("SR-006" in error and "source registers" in error for error in report["errors"]), report["errors"])

    def test_lc001_reference_remains_partial_unreviewed_and_tbd(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            path = root / "hardware/ctl01/mechanical/load-case-register.csv"
            content = path.read_text(encoding="utf-8").replace(
                "AN-LC-001A partial unreviewed synthetic static longitudinal only", "AN-LC-001A RELEASED"
            ).replace("Rigid body then multibody structural analysis,TBD,AN-LC-001A", "Rigid body then multibody structural analysis,CALCULATED,AN-LC-001A")
            path.write_text(content, encoding="utf-8")
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("analysis source traces" in error for error in report["errors"]), report["errors"])

    def test_new_example_mutations_fail_with_categorized_errors_and_zero_counters(self):
        cases = (
            ("examples/physics/synthetic-physics.json", ("unexpected",), True,
             "physics input/evaluator", "physicsInputsChecked"),
            ("examples/cad/synthetic-scene.json", ("physics", "timestep_s"), float("inf"),
             "CAD scene/generators", "cadScenesChecked"),
            ("examples/powertrain/synthetic-microgrid.json", ("unexpected",), True,
             "powertrain input/evaluator", "powertrainInputsChecked"),
            ("examples/geohazard/synthetic-screen.json", ("latitude",), 51.5,
             "geohazard screen input/evaluator", "geohazardScreenInputsChecked"),
            ("examples/geohazard/synthetic-adapt.json", ("site", "costCurrency"), "usd",
             "geohazard adapt input/evaluator", "geohazardAdaptInputsChecked"),
            ("examples/economics/synthetic-pathways.json", ("provenance", "physicalValidationPerformed"), True,
             "economics input/evaluator", "economicsInputsChecked"),
        )
        for relative, field_path, value, category, counter in cases:
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as directory:
                root = self.make_copy(directory)
                path = root / relative
                data = json.loads(path.read_text(encoding="utf-8"))
                target = data
                for key in field_path[:-1]:
                    target = target[key]
                target[field_path[-1]] = value
                path.write_text(json.dumps(data), encoding="utf-8")
                report = validate_repository(root)
                self.assertEqual(report["status"], "failed")
                self.assertEqual(report[counter], 0)
                self.assertTrue(any(category in error for error in report["errors"]), report["errors"])

    def test_new_schema_envelope_mutation_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            path = root / "schemas/physics-input.schema.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["required"].remove("analysisId")
            path.write_text(json.dumps(data), encoding="utf-8")
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("top-level envelope" in error for error in report["errors"]), report["errors"])

    def test_malformed_json_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            (root / "configs/ctl01.simulation.json").write_text("{bad", encoding="utf-8")
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(report["errors"])

    def test_non_utf8_provenance_file_reports_error_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            (root / "docs/corrupt-utf8.md").write_bytes(b"\xff\xfe\x00invalid")
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(
                any("docs/corrupt-utf8.md" in error for error in report["errors"]),
                report["errors"],
            )

    def test_fab_schedule_counter_remains_isolated_from_multisite_yard_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_copy(directory)
            (root / "examples/missions/synthetic-yard.json").write_text(
                '{"broken": true}\n', encoding="utf-8"
            )
            report = validate_repository(root)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["fabScheduleChecked"], 1)
            self.assertEqual(report["settlementMultisiteChecked"], 0)


if __name__ == "__main__":
    unittest.main()

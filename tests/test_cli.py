# SPDX-License-Identifier: Apache-2.0
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment import cli
from open_construction_equipment.validation import repository_root

ROOT = repository_root()


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        return subprocess.run([sys.executable, "-m", "open_construction_equipment", *map(str, args)],
                              cwd=ROOT, env=env, text=True, capture_output=True, timeout=90, check=False)

    def test_help_names_host_only_commands(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        expected_commands = (
            "validate", "simulate", "maintenance", "bom", "analyze", "bunker", "build-plan",
            "compare-bunker-schedule", "physics", "export-cad", "powertrain", "site",
            "economics", "operating-handoff", "robot-interfaces", "operating-cycles",
            "agriculture-support", "settlement", "fab-schedule", "settlement-multisite",
            "fab-readiness", "implement-matrix", "emit-settlement-003", "cap-inc-fab-plan",
            "emit-settlement-004", "emit-settlement-005", "cap-inc-fab-plan-v2",
            "emit-settlement-006", "workshop-gantt-v1", "emit-settlement-007",
            "workshop-campaign-bom-v1", "catalog", "showroom-export", "mpg-analyze", "mpg-sim", "mpg-detail", "mpg-bench",
            "mpg-electrical", "mpg-frame", "mpg-lift-sync", "mpg-safety-case", "mpg-foundation", "mpg-erection-climate", "mpg-dynamics-fatigue", "mpg-hydraulics-acoustics", "mpg-space-frame", "mpg-dispatch-queue", "mpg-fire-corrosion-carbon", "mpg-vehicle-ergonomics", "mpg-power-blackout-ev", "mpg-interlock-v2", "mpg-interlock-reliability", "build-explorer", "portfolio-summary",
            "acms-check", "acms-engineering", "acms-workcell", "acms-supply", "acms-hardware", "acms-v2", "bunker-mining",
        )
        self.assertEqual(len(expected_commands), 61)
        for command in expected_commands:
            self.assertIn(command, result.stdout)
        self.assertIn("SIMULATION-ONLY", result.stdout)

    def test_compare_bunker_schedule_with_full_result_and_excerpt(self):
        with tempfile.TemporaryDirectory() as directory:
            produced = self.run_cli("bunker", "--output-dir", directory, "--json")
            self.assertEqual(produced.returncode, 0, produced.stderr)
            path = Path(directory) / "archive.json"
            archive = json.loads(produced.stdout)
            archive["schedule"]["packages"].reverse()
            for package in archive["schedule"]["packages"]:
                package["dependencies"].reverse()
            path.write_text(json.dumps(archive))
            full = self.run_cli("compare-bunker-schedule", path)
            self.assertEqual(full.returncode, 0, full.stderr)
            report = json.loads(full.stdout)
            self.assertTrue(report["graphMatches"])
            self.assertEqual(report["suppliedGraphSha256"], report["referenceGraphSha256"])

            archive["schedule"]["packages"] = [
                {"packageId": "BW-005", "dependencies": ["BW-001", "BW-003"]},
                {"packageId": "BW-099", "dependencies": []},
            ]
            path.write_text(json.dumps(archive))
            clipped = self.run_cli("compare-bunker-schedule", path)
            self.assertEqual(clipped.returncode, 1, clipped.stderr)
            report = json.loads(clipped.stdout)
            self.assertFalse(report["graphMatches"])
            self.assertEqual(report["extraPackageIds"], ["BW-099"])
            self.assertEqual(len(report["missingPackageIds"]), 21)
            self.assertEqual(report["sharedPackageDifferences"], [{
                "packageId": "BW-005", "missingPrerequisites": ["BW-004"], "extraPrerequisites": ["BW-001"],
            }])
            archive["schedule"]["packages"] *= 2
            path.write_text(json.dumps(archive))
            self.assertEqual(self.run_cli("compare-bunker-schedule", path).returncode, 2)

    def test_validate_json_success(self):
        result = self.run_cli("validate", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "passed")

    def test_simulate_json_and_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_cli("simulate", "--json", "--output-dir", directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "succeeded")
            self.assertTrue((Path(directory) / "result.json").is_file())
            self.assertTrue((Path(directory) / "trajectory.svg").is_file())

    def test_maintenance_and_bom_json(self):
        maintenance = self.run_cli("maintenance", "--json")
        self.assertEqual(maintenance.returncode, 0, maintenance.stderr)
        ctl_maint = json.loads(maintenance.stdout)
        self.assertEqual(ctl_maint["platform"], "OCE-CTL-01")
        self.assertEqual(ctl_maint["summary"]["total"], 20)
        mpg_maint_res = self.run_cli("maintenance", "--platform", "mpg01", "--json")
        self.assertEqual(mpg_maint_res.returncode, 0, mpg_maint_res.stderr)
        mpg_maint = json.loads(mpg_maint_res.stdout)
        self.assertEqual(mpg_maint["platform"], "OCE-MPG-01")
        self.assertEqual(mpg_maint["summary"]["total"], 14)
        bom = self.run_cli("bom", "--json")
        self.assertEqual(bom.returncode, 0, bom.stderr)
        self.assertEqual(json.loads(bom.stdout)["itemCount"], 63)

    def test_analyze_json_and_deterministic_report(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_cli("analyze", "--json", "--output-dir", directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["analysisId"], "AN-LC-001A")
            self.assertEqual(report["acceptanceStatus"], "NOT_ASSESSED")
            self.assertEqual(report["reviewStatus"], "UNREVIEWED")
            self.assertFalse(report["physicalValidationPerformed"])
            result_path = Path(directory) / "result.json"
            self.assertTrue(result_path.is_file())
            self.assertEqual(result_path.read_text(encoding="utf-8"), result.stdout)

    def test_version_is_v050(self):
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "oce 0.5.0 (simulation/calculation-only)")

    def test_physics_powertrain_and_economics_write_matching_results(self):
        cases = (
            ("physics", "AN-PHYS-001"),
            ("powertrain", "AN-PWR-001"),
            ("economics", "AN-ECON-001"),
        )
        with tempfile.TemporaryDirectory() as directory:
            for command, analysis_id in cases:
                with self.subTest(command=command):
                    output = Path(directory) / command
                    result = self.run_cli(command, "--output-dir", output, "--json")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["analysisId"], analysis_id)
                    self.assertEqual(report["status"], "SIMULATED_UNREVIEWED")
                    self.assertFalse(report["physicalValidationPerformed"])
                    self.assertEqual((output / "result.json").read_text(encoding="utf-8"), result.stdout)

    def test_export_cad_writes_six_artifacts_and_matching_manifest(self):
        names = (
            "scene.obj", "scene.mtl", "blender_scene.py", "ctl01_bunker_physics.xml",
            "scene.scad", "scene_freecad.py",
        )
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            result = self.run_cli("export-cad", "--output-dir", output, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads(result.stdout)
            self.assertEqual((output / "result.json").read_text(encoding="utf-8"), result.stdout)
            self.assertEqual(tuple(item["filename"] for item in manifest["artifacts"]), names)
            for artifact in manifest["artifacts"]:
                payload = (output / artifact["filename"]).read_bytes()
                self.assertEqual(len(payload), artifact["sizeBytes"])
                self.assertEqual(hashlib.sha256(payload).hexdigest(), artifact["sha256"])
            self.assertIn("mtllib scene.mtl\n", (output / "scene.obj").read_text(encoding="utf-8"))
            ET.fromstring((output / "ctl01_bunker_physics.xml").read_text(encoding="utf-8"))
            for name in ("blender_scene.py", "scene_freecad.py"):
                compile((output / name).read_text(encoding="utf-8"), name, "exec")
            self.assertFalse(manifest["externalToolExecutionPerformed"])
            self.assertFalse(manifest["fabricationRelease"])

    def test_site_screen_and_adapt_defaults_and_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            for mode in ("screen", "adapt"):
                with self.subTest(mode=mode):
                    output = Path(directory) / mode
                    result = self.run_cli("site", "--mode", mode, "--output-dir", output, "--json")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["mode"], mode)
                    self.assertFalse(report["locationDataRetained"])
                    self.assertNotIn("verticesLocal", result.stdout)
                    self.assertTrue(all(gate["status"] == "UNRESOLVED" for gate in report["humanGates"]))
                    self.assertEqual((output / "result.json").read_text(encoding="utf-8"), result.stdout)

    def test_new_commands_reject_empty_input_without_output(self):
        commands = (
            ("physics",), ("export-cad",), ("powertrain",),
            ("site", "--mode", "screen"), ("site", "--mode", "adapt"), ("economics",),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.json"
            path.write_text("{}", encoding="utf-8")
            for index, command in enumerate(commands):
                with self.subTest(command=command):
                    output = Path(directory) / f"out-{index}"
                    result = self.run_cli(*command, "--input", path, "--output-dir", output, "--json")
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("ERROR:", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(output.exists())

    def test_site_privacy_violations_fail_closed_without_output(self):
        for mode in ("screen", "adapt"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                source = ROOT / f"examples/geohazard/synthetic-{mode}.json"
                data = json.loads(source.read_text(encoding="utf-8"))
                data["latitude"] = 51.5
                path = Path(directory) / "private.json"
                path.write_text(json.dumps(data), encoding="utf-8")
                output = Path(directory) / "out"
                result = self.run_cli("site", "--mode", mode, "--input", path, "--output-dir", output, "--json")
                self.assertEqual(result.returncode, 2)
                self.assertIn("ERROR:", result.stderr)
                self.assertIn("private location", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(output.exists())

    def test_new_commands_reject_huge_integers_without_output(self):
        cases = (
            (("physics",), "physics/synthetic-physics.json", ("bearing", "verticalServiceLoad_N")),
            (("export-cad",), "cad/synthetic-scene.json", ("physics", "timestep_s")),
            (("powertrain",), "powertrain/synthetic-microgrid.json", ("pv", "nameplate_kW")),
            (("site", "--mode", "screen"), "geohazard/synthetic-screen.json",
             ("candidates", 0, "factors", "karst", "closedDepressionDistance_m")),
            (("site", "--mode", "adapt"), "geohazard/synthetic-adapt.json", ("site", "baselineCost")),
            (("economics",), "economics/synthetic-pathways.json", ("annualFixedOwnershipCost",)),
        )
        with tempfile.TemporaryDirectory() as directory:
            for index, (command, relative, field_path) in enumerate(cases):
                with self.subTest(command=command):
                    data = json.loads((ROOT / "examples" / relative).read_text(encoding="utf-8"))
                    target = data
                    for key in field_path[:-1]:
                        target = target[key]
                    target[field_path[-1]] = 10**400
                    path = Path(directory) / f"huge-{index}.json"
                    path.write_text(json.dumps(data), encoding="utf-8")
                    output = Path(directory) / f"out-{index}"
                    result = self.run_cli(*command, "--input", path, "--output-dir", output, "--json")
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("ERROR:", result.stderr)
                    self.assertIn("finite number", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(output.exists())

    def test_site_mode_mismatch_is_controlled_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            result = self.run_cli("site", "--mode", "adapt", "--input",
                                  ROOT / "examples/geohazard/synthetic-screen.json",
                                  "--output-dir", output, "--json")
            self.assertEqual(result.returncode, 2)
            self.assertIn("ERROR:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(output.exists())

    def test_invalid_analysis_returns_controlled_error_without_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad-analysis.json"
            path.write_text("{}", encoding="utf-8")
            output = Path(directory) / "out"
            result = self.run_cli("analyze", "--input", path, "--output-dir", output, "--json")
            self.assertEqual(result.returncode, 2)
            self.assertIn("ERROR:", result.stderr)
            self.assertIn("missing fields", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(output.exists())

    def test_huge_analysis_integer_exits_two_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            data = json.loads((ROOT / "examples/analysis/synthetic-lc001.json").read_text(encoding="utf-8"))
            data["inputs"]["machine"]["mass_kg"]["value"] = 10**400
            path = Path(directory) / "huge-analysis.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            output = Path(directory) / "out"
            result = self.run_cli("analyze", "--input", path, "--output-dir", output, "--json")
            self.assertEqual(result.returncode, 2)
            self.assertIn("finite number", result.stderr)
            self.assertIn("ERROR:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(output.exists())

    def test_malformed_config_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("{}", encoding="utf-8")
            result = self.run_cli("simulate", "--config", path, "--output-dir", Path(directory) / "out")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ERROR:", result.stderr)

    def test_no_path_returns_specific_failure_exit(self):
        mission = json.loads((ROOT / "examples/missions/synthetic-yard.json").read_text(encoding="utf-8"))
        mission["obstacles"] = [{"id": "BLOCK-GOAL", "center": [14, 10], "radius_m": 1.0}]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "blocked.json"
            path.write_text(json.dumps(mission), encoding="utf-8")
            result = self.run_cli("simulate", "--mission", path, "--output-dir", Path(directory) / "out", "--json")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["status"], "no_path")

    def test_maintenance_overflow_is_controlled_input_error(self):
        plan = json.loads((ROOT / "maintenance/ctl01/service-intervals.json").read_text(encoding="utf-8"))
        plan["items"][0]["intervalDays"] = 1e308
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "overflow.json"
            path.write_text(json.dumps(plan), encoding="utf-8")
            result = self.run_cli("maintenance", "--plan", path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("ERROR:", result.stderr)
            self.assertIn("supported UTC", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_unterminated_bom_csv_is_controlled_input_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            path.write_text((ROOT / "hardware/ctl01/bom/ctl01-bom.csv").read_text(encoding="utf-8") + '"unterminated,row\n',
                            encoding="utf-8")
            result = self.run_cli("bom", "--bom", path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("ERROR:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_invalid_bom_returns_nonzero(self):
        result = self.run_cli("bom", "--bom", "does-not-exist.csv")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ERROR:", result.stderr)

    def test_bunker_gate_evidence_ledger_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            result = self.run_cli("bunker", "--gate-evidence-ledger", "--output-dir", output, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            ledger_path = output / "gate-evidence-ledger.json"
            self.assertTrue(ledger_path.is_file())
            ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
            self.assertEqual(ledger["schema"], "open-construction-equipment/bunker-gate-evidence-ledger/1")
            self.assertEqual(ledger["human_gates_total"], 15)
            self.assertEqual(ledger["human_gates_resolved"], 0)
            self.assertFalse(ledger["construction_authorized"])
            self.assertFalse(ledger["acceptance_performed"])

    def test_operations_readiness_and_settlement_cli_commands(self):
        cases = (
            (("operating-handoff",), "open-construction-equipment/operating-handoff/1", None),
            (("robot-interfaces",), "open-construction-equipment/robot-interfaces/1", None),
            (("operating-cycles",), "open-construction-equipment/operating-cycles/1", None),
            (("agriculture-support",), "open-construction-equipment/agriculture-support/1", None),
            (("settlement",), "open-construction-equipment/fabrication-yard-rollup/1", None),
            (("fab-schedule",), "open-construction-equipment/fabrication-bay-schedule/1",
             "examples/settlement-002/fab-schedule.json"),
            (("settlement-multisite",), "open-construction-equipment/settlement-multisite-rollup/1", None),
            (("implement-matrix",), "open-construction-equipment/implement-matrix/1",
             "examples/settlement-003/implement-matrix.json"),
            (("emit-settlement-003",), "operations-contribution/1",
             "examples/settlement-003/operations-contribution.json"),
            (("cap-inc-fab-plan",), "open-construction-equipment/cap-inc-fab-plan/1",
             "examples/settlement-004/cap-inc-fab-plan.json"),
            (("emit-settlement-004",), "operations-contribution/2",
             "examples/settlement-004/operations-contribution.json"),
            (("emit-settlement-005",), "operations-contribution/3",
             "examples/settlement-005/operations-contribution.json"),
            (("cap-inc-fab-plan-v2",), "open-construction-equipment/cap-inc-fab-plan/2",
             "examples/settlement-005/cap-inc-fab-plan-v2.json"),
            (("emit-settlement-006",), "operations-contribution/4",
             "examples/settlement-006/operations-contribution.json"),
            (("workshop-gantt-v1",), "open-construction-equipment/workshop-gantt-and-power-profile/1",
             "examples/settlement-006/workshop-gantt-and-power-profile.json"),
            (("emit-settlement-007",), "operations-contribution/5",
             "examples/settlement-007/operations-contribution.json"),
            (("workshop-campaign-bom-v1",), "open-construction-equipment/workshop-campaign-energy-and-bom-rollup/1",
             "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json"),
        )
        with tempfile.TemporaryDirectory() as directory:
            for command, expected_schema, committed_rel in cases:
                with self.subTest(command=command):
                    output = Path(directory) / command[0]
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                        rc = cli.main([*command, "--output-dir", str(output), "--json"])
                    self.assertEqual(rc, 0, stderr.getvalue())
                    out_text = stdout.getvalue()
                    payload = json.loads(out_text)
                    self.assertEqual(payload["schema"], expected_schema)
                    self.assertEqual((output / "result.json").read_text(encoding="utf-8"), out_text)
                    if committed_rel is not None:
                        self.assertEqual(
                            (output / "result.json").read_bytes(),
                            (ROOT / committed_rel).read_bytes(),
                        )
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                rc = cli.main(["fab-readiness", "--check", "--json"])
            self.assertEqual(rc, 0, stderr.getvalue())
            readiness_out = stdout.getvalue()
            readiness_doc = json.loads(readiness_out)
            self.assertEqual(readiness_doc["schema"], "open-construction-equipment/fabrication-readiness/1")
            self.assertEqual(
                readiness_out.encode("utf-8"),
                (ROOT / "examples/fabrication-readiness/readiness.json").read_bytes(),
            )

    def test_analyze_supports_all_five_cases_and_fails_closed_on_case_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            expected_ids = (
                ("lc001", "AN-LC-001A"),
                ("lc002", "AN-LC-002A"),
                ("lc003", "AN-LC-003A"),
                ("hydraulic", "AN-HYD-001A"),
                ("electrical-thermal", "AN-ELC-001A"),
            )
            default_out = base / "default-lc001"
            stdout_def, stderr_def = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout_def), contextlib.redirect_stderr(stderr_def):
                rc_def = cli.main(["analyze", "--output-dir", str(default_out), "--json"])
            self.assertEqual(rc_def, 0, stderr_def.getvalue())
            self.assertEqual((default_out / "result.json").read_text(encoding="utf-8"), stdout_def.getvalue())

            for case_name, expected_id in expected_ids:
                with self.subTest(case=case_name):
                    out_dir = base / case_name
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                        rc = cli.main(["analyze", "--case", case_name, "--output-dir", str(out_dir), "--json"])
                    self.assertEqual(rc, 0, stderr.getvalue())
                    text = stdout.getvalue()
                    self.assertTrue(text.isascii())
                    self.assertEqual((out_dir / "result.json").read_text(encoding="utf-8"), text)
                    payload = json.loads(text)
                    self.assertEqual(payload["analysisId"], expected_id)
                    self.assertEqual(payload["acceptanceStatus"], "NOT_ASSESSED")
                    self.assertEqual(payload["reviewStatus"], "UNREVIEWED")
                    self.assertIs(payload["physicalValidationPerformed"], False)
                    if case_name == "lc001":
                        self.assertEqual(text, stdout_def.getvalue())

            # Case/input mismatch must fail closed with exit 2.
            stdout_bad, stderr_bad = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout_bad), contextlib.redirect_stderr(stderr_bad):
                rc_bad = cli.main([
                    "analyze", "--case", "lc002",
                    "--input", str(ROOT / "examples/analysis/synthetic-lc001.json"),
                    "--output-dir", str(base / "mismatch"),
                    "--json",
                ])
            self.assertEqual(rc_bad, 2)
            self.assertIn("ERROR:", stderr_bad.getvalue())

            # UTF-8 notice parity between stdout and result.json.
            utf8_input = json.loads((ROOT / "examples/analysis/synthetic-lc001.json").read_text(encoding="utf-8"))
            utf8_input["syntheticNotice"] = "Synthetic UTF-8 check — em dash."
            utf8_path = base / "utf8-lc001.json"
            utf8_path.write_text(json.dumps(utf8_input, ensure_ascii=False), encoding="utf-8")
            utf8_out = base / "utf8-out"
            stdout_u, stderr_u = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout_u), contextlib.redirect_stderr(stderr_u):
                rc_u = cli.main(["analyze", "--case", "lc001", "--input", str(utf8_path), "--output-dir", str(utf8_out), "--json"])
            self.assertEqual(rc_u, 0, stderr_u.getvalue())
            self.assertEqual((utf8_out / "result.json").read_bytes(), stdout_u.getvalue().encode("utf-8"))

    def test_build_explorer_and_portfolio_summary_cli_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "docs-out"
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                rc = cli.main(["build-explorer", "--out", str(out_dir), "--json"])
            self.assertEqual(rc, 0, stderr.getvalue())
            self.assertEqual(
                (out_dir / "data/explorer-bundle.json").read_bytes(),
                (ROOT / "docs/data/explorer-bundle.json").read_bytes(),
            )
            self.assertEqual(
                (out_dir / "index.html").read_bytes(),
                (ROOT / "docs/index.html").read_bytes(),
            )
            self.assertEqual((out_dir / ".nojekyll").read_bytes(), b"")
            self.assertEqual(
                (out_dir / "data/portfolio-summary.json").read_bytes(),
                (ROOT / "docs/data/portfolio-summary.json").read_bytes(),
            )
            self.assertEqual(stdout.getvalue().encode("ascii"), (ROOT / "docs/data/explorer-bundle.json").read_bytes())

            stdout_chk, stderr_chk = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout_chk), contextlib.redirect_stderr(stderr_chk):
                rc_chk = cli.main(["build-explorer", "--check", "--json"])
            self.assertEqual(rc_chk, 0, stderr_chk.getvalue())
            self.assertEqual(stdout_chk.getvalue().encode("ascii"), (ROOT / "docs/data/explorer-bundle.json").read_bytes())

            receipt_out = Path(directory) / "receipt.json"
            stdout_ps, stderr_ps = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout_ps), contextlib.redirect_stderr(stderr_ps):
                rc_ps = cli.main(["portfolio-summary", "--out", str(receipt_out), "--json"])
            self.assertEqual(rc_ps, 0, stderr_ps.getvalue())
            self.assertEqual(receipt_out.read_bytes(), (ROOT / "docs/data/portfolio-summary.json").read_bytes())
            self.assertEqual(stdout_ps.getvalue().encode("ascii"), (ROOT / "docs/data/portfolio-summary.json").read_bytes())

            stdout_ps_chk, stderr_ps_chk = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout_ps_chk), contextlib.redirect_stderr(stderr_ps_chk):
                rc_ps_chk = cli.main(["portfolio-summary", "--check", "--json"])
            self.assertEqual(rc_ps_chk, 0, stderr_ps_chk.getvalue())

            # --check and --out cannot be combined (exit 2).
            for cmd in ("build-explorer", "portfolio-summary"):
                stdout_bad, stderr_bad = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout_bad), contextlib.redirect_stderr(stderr_bad):
                    rc_bad = cli.main([cmd, "--check", "--out", str(receipt_out)])
                self.assertEqual(rc_bad, 2)
                self.assertIn("ERROR:", stderr_bad.getvalue())

    def test_mpg_analyze_alias_catalog_kit_and_showroom_export_15_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            out_mpg = Path(directory) / "mpg"
            out_alias = Path(directory) / "alias"
            res_mpg = self.run_cli("mpg-analyze", "--output-dir", out_mpg, "--json")
            res_alias = self.run_cli("analyze", "--case", "mpg001", "--output-dir", out_alias, "--json")
            self.assertEqual(res_mpg.returncode, 0, res_mpg.stderr)
            self.assertEqual(res_alias.returncode, 0, res_alias.stderr)
            self.assertEqual(res_mpg.stdout, res_alias.stdout)
            self.assertEqual(json.loads(res_mpg.stdout)["analysisId"], "AN-MPG-001A")

            # Verify human-readable text output parity between mpg-analyze and analyze --case mpg001.
            out_mpg_txt = Path(directory) / "mpg-txt"
            out_alias_txt = Path(directory) / "alias-txt"
            txt_mpg = self.run_cli("mpg-analyze", "--output-dir", out_mpg_txt)
            txt_alias = self.run_cli("analyze", "--case", "mpg001", "--output-dir", out_alias_txt)
            self.assertEqual(txt_mpg.returncode, 0, txt_mpg.stderr)
            self.assertEqual(txt_alias.returncode, 0, txt_alias.stderr)
            self.assertEqual(
                txt_mpg.stdout.replace(str(out_mpg_txt), "<OUT>"),
                txt_alias.stdout.replace(str(out_alias_txt), "<OUT>"),
            )
            self.assertIn("AISC col SF=", txt_mpg.stdout)
            self.assertIn("LC-MPG-007", txt_mpg.stdout)
            self.assertIn("LC-MPG-008", txt_mpg.stdout)

            # Verify dynamic platform detection for OCE-MPG-01 BOM.
            mpg_bom = self.run_cli("bom", "--bom", ROOT / "hardware/mpg01/bom/mpg01-bom.csv", "--json")
            self.assertEqual(mpg_bom.returncode, 0, mpg_bom.stderr)
            self.assertEqual(json.loads(mpg_bom.stdout)["platform"], "OCE-MPG-01")

            out_kit = Path(directory) / "kit"
            res_kit = self.run_cli(
                "catalog", "--kit", "OCE-CTL-01*1", "OCE-MPG-01:APP-MPG-COMPACT-2L3B*2",
                "--output-dir", out_kit, "--json",
            )
            self.assertEqual(res_kit.returncode, 0, res_kit.stderr)
            kit_doc = json.loads(res_kit.stdout)
            self.assertGreater(kit_doc["kit_consolidation_plan"]["summary"]["sku_reuse_reduction_count"], 0)
            self.assertIn("fabrication_cut_list", kit_doc["kit_consolidation_plan"])

            out_sr = Path(directory) / "showroom"
            res_sr = self.run_cli("showroom-export", "--output-dir", out_sr, "--json")
            self.assertEqual(res_sr.returncode, 0, res_sr.stderr)
            sr_doc = json.loads(res_sr.stdout)
            self.assertEqual(len(sr_doc["artifacts"]), 15)
            for art in sr_doc["artifacts"]:
                self.assertTrue((out_sr / art["filename"]).is_file(), art["filename"])

            out_sim = Path(directory) / "mpg-sim-dining"
            res_sim = self.run_cli("mpg-sim", "--scenario", "dining-rush", "--output-dir", out_sim, "--json")
            self.assertEqual(res_sim.returncode, 0, res_sim.stderr)
            sim_doc = json.loads(res_sim.stdout)
            self.assertEqual(sim_doc["analysisId"], "AN-MPG-002A")
            self.assertEqual(sim_doc["safetyInterlockSummary"]["mutualExclusionViolations"], 0)
            for fname in ("result.json", "timeline.svg", "mpg01_puzzle_physics.xml"):
                self.assertTrue((out_sim / fname).is_file(), fname)

            out_sim_txt = Path(directory) / "mpg-sim-tower"
            res_sim_txt = self.run_cli("mpg-sim", "--scenario", "tower-4l2b", "--output-dir", out_sim_txt)
            self.assertEqual(res_sim_txt.returncode, 0, res_sim_txt.stderr)
            self.assertIn("AN-MPG-002A", res_sim_txt.stdout)
            self.assertIn("mpg01_puzzle_physics.xml", res_sim_txt.stdout)

            out_det = Path(directory) / "mpg-detail"
            res_det = self.run_cli("mpg-detail", "--output-dir", out_det, "--json")
            self.assertEqual(res_det.returncode, 0, res_det.stderr)
            det_doc = json.loads(res_det.stdout)
            self.assertEqual(det_doc["analysisId"], "AN-MPG-003A")
            self.assertEqual(len(det_doc["componentFmea"]), 10)
            for fname in ("result.json", *det_doc["drawingFiles"]):
                self.assertTrue((out_det / fname).is_file(), fname)

            out_det_txt = Path(directory) / "mpg-detail-txt"
            res_det_txt = self.run_cli("mpg-detail", "--output-dir", out_det_txt)
            self.assertEqual(res_det_txt.returncode, 0, res_det_txt.stderr)
            self.assertIn("AN-MPG-003A", res_det_txt.stdout)
            self.assertIn("DWG-MPG-01-drop-latch-pawl-detail.svg", res_det_txt.stdout)

    def test_symlink_output_rejected_for_catalog_mpg_and_portfolio_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            victim = base / "victim.txt"
            victim.write_text("DO_NOT_OVERWRITE", encoding="ascii")

            sym_dir = base / "sym_out"
            sym_dir.mkdir()
            (sym_dir / "result.json").symlink_to(victim)

            for args in (
                ("catalog", "--output-dir", sym_dir),
                ("mpg-analyze", "--output-dir", sym_dir),
                ("mpg-sim", "--output-dir", sym_dir),
                ("mpg-detail", "--output-dir", sym_dir),
                ("mpg-bench", "--output-dir", sym_dir),
                ("mpg-electrical", "--output-dir", sym_dir),
                ("mpg-frame", "--output-dir", sym_dir),
                ("mpg-lift-sync", "--output-dir", sym_dir),
                ("mpg-safety-case", "--output-dir", sym_dir),
                ("mpg-foundation", "--output-dir", sym_dir),
                ("mpg-erection-climate", "--output-dir", sym_dir),
                ("mpg-dynamics-fatigue", "--output-dir", sym_dir),
                ("mpg-hydraulics-acoustics", "--output-dir", sym_dir),
                ("mpg-space-frame", "--output-dir", sym_dir),
                ("mpg-dispatch-queue", "--output-dir", sym_dir),
                ("mpg-fire-corrosion-carbon", "--output-dir", sym_dir),
                ("mpg-vehicle-ergonomics", "--output-dir", sym_dir),
                ("mpg-power-blackout-ev", "--output-dir", sym_dir),
                ("mpg-interlock-v2", "--output-dir", sym_dir),
                ("mpg-interlock-reliability", "--output-dir", sym_dir),
                ("analyze", "--case", "mpg001", "--output-dir", sym_dir),
            ):
                res = self.run_cli(*args)
                self.assertEqual(res.returncode, 2, f"expected symlink rejection for {args}")
                self.assertIn("ERROR:", res.stderr)
                self.assertEqual(victim.read_text(encoding="ascii"), "DO_NOT_OVERWRITE")

            sym_receipt = base / "receipt-link.json"
            sym_receipt.symlink_to(victim)
            res_ps = self.run_cli("portfolio-summary", "--out", sym_receipt)
            self.assertEqual(res_ps.returncode, 2)
            self.assertIn("ERROR:", res_ps.stderr)
            self.assertEqual(victim.read_text(encoding="ascii"), "DO_NOT_OVERWRITE")

    def test_build_plan_quay_outfit_cli_and_fail_closed_prerequisites(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "quay-outfit"
            result = self.run_cli(
                "build-plan", "--project", "cruise",
                "--block-plan", ROOT / "examples/shipyard/synthetic-cruise-blocks.json",
                "--dock-handling", ROOT / "examples/shipyard/synthetic-cruise-handling.json",
                "--float-out-case", ROOT / "examples/shipyard/synthetic-cruise-float-out.json",
                "--steel-flow", ROOT / "examples/supply/synthetic-steel-flow.json",
                "--quay-outfit", ROOT / "examples/shipyard/synthetic-cruise-quay-outfit.json",
                "--output-dir", out_dir, "--json",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            report_path = out_dir / "result.json"
            self.assertEqual(report_path.read_text(encoding="utf-8"), result.stdout)
            payload = json.loads(result.stdout)
            outfit = payload["details"]["quayOutfit"]
            self.assertEqual(outfit["baseline"]["state"], "SIMULATED_OUTFIT_CHECKS_COMPLETE")
            self.assertEqual(outfit["baseline"]["serviceReviewed"], 6)
            self.assertEqual(outfit["baseline"]["cargoSeated_kg"], 20550)
            self.assertFalse(outfit["trialAuthorized"] or payload["launchAuthorized"])

            missing_float_dir = Path(directory) / "missing-float"
            bad = self.run_cli(
                "build-plan", "--project", "cruise",
                "--block-plan", ROOT / "examples/shipyard/synthetic-cruise-blocks.json",
                "--dock-handling", ROOT / "examples/shipyard/synthetic-cruise-handling.json",
                "--quay-outfit", ROOT / "examples/shipyard/synthetic-cruise-quay-outfit.json",
                "--output-dir", missing_float_dir,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertFalse(missing_float_dir.exists())

    def test_mpg_bench_cli_outputs_fail_closed_and_gate_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "bench"
            res = self.run_cli("mpg-bench", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-004A")
            self.assertFalse(payload["physicalValidationPerformed"])
            self.assertTrue(payload["recordAnalysis"]["allGatesPass"])
            self.assertEqual((out_dir / "result.json").read_text(encoding="utf-8"), res.stdout)
            svg_path = out_dir / "DWG-MPG-04-proof-bench-and-chain-gauge.svg"
            self.assertTrue(svg_path.is_file())
            ET.fromstring(svg_path.read_text(encoding="ascii"))

            # Fail closed on malformed records without creating output directory
            bad_rec = Path(directory) / "empty.json"
            bad_rec.write_text("{}", encoding="utf-8")
            bad_dir = Path(directory) / "bad-out"
            bad_res = self.run_cli("mpg-bench", "--records", bad_rec, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertIn("ERROR:", bad_res.stderr)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

            # Valid JSON with a failing gate exits 0 and reports allGatesPass=False
            failing = json.loads((ROOT / "examples/mpg01/synthetic-bench-runs.json").read_text(encoding="utf-8"))
            next(r for r in failing["runs"] if r["runId"] == "HYD-H6")["hoseBurstPeakDescent_mps"] = 0.035
            fail_path = Path(directory) / "failing-runs.json"
            fail_path.write_text(json.dumps(failing), encoding="utf-8")
            fail_dir = Path(directory) / "fail-out"
            fail_res = self.run_cli("mpg-bench", "--records", fail_path, "--output-dir", fail_dir, "--json")
            self.assertEqual(fail_res.returncode, 0, fail_res.stderr)
            fail_payload = json.loads(fail_res.stdout)
            self.assertFalse(fail_payload["recordAnalysis"]["allGatesPass"])
            self.assertEqual(fail_payload["recordAnalysis"]["gateStatus"]["hoseBurstBoundedDescent"], "FAIL")

    def test_mpg_bench_require_pass_and_readable_failure_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "runs.json"
            out = Path(directory) / "report"
            base_args = ("mpg-bench", "--records", path, "--output-dir", out)
            args = (*base_args, "--require-pass")
            records = json.loads((ROOT / "examples/mpg01/synthetic-bench-runs.json").read_text())
            path.write_text(json.dumps(records))
            passed = self.run_cli(*args, "--json")
            self.assertEqual(passed.returncode, 0, passed.stderr)
            self.assertTrue(json.loads(passed.stdout)["recordAnalysis"]["allGatesPass"])

            records["runs"] = [r for r in records["runs"] if r["runId"] != "HYD-H5"]
            path.write_text(json.dumps(records))
            incomplete = self.run_cli(*args, "--json")
            self.assertEqual(incomplete.returncode, 1, incomplete.stderr)
            self.assertEqual(incomplete.stdout, (out / "result.json").read_text())
            self.assertIn("INSUFFICIENT", (out / "report.html").read_text())
            self.assertEqual(self.run_cli(*base_args).returncode, 0)

            next(r for r in records["runs"] if r["runId"] == "HYD-H6")["hoseBurstPeakDescent_mps"] = 0.035
            path.write_text(json.dumps(records))
            failure = self.run_cli(*args)
            self.assertEqual(failure.returncode, 1, failure.stderr)
            self.assertIn("FAIL hoseBurstBoundedDescent (3/4)", failure.stdout)
            self.assertIn("Missing runs: HYD-H5", failure.stdout)
            self.assertIn("HYD-H6 hoseBurstPeakDescent_mps=0.035 (expected <= 0.028 m/s)", failure.stdout)
            self.assertIn("report.html", failure.stdout)
            self.assertIn('data-run="HYD-H6" class="FAIL"', (out / "report.html").read_text())

            path.write_text("{}")
            invalid = self.run_cli(*args)
            self.assertEqual(invalid.returncode, 2, invalid.stderr)
            self.assertNotIn("Traceback", invalid.stderr)

    def test_mpg_electrical_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-electrical"
            res = self.run_cli("mpg-electrical", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-005A")
            self.assertEqual(payload["protectionSettingsStatus"], "TBD")
            self.assertEqual(payload["sensorValidityMatrix"]["bomSensorTotalCount"], 24)
            self.assertTrue(payload["lightCurtainAndEnvelopeSafety"]["meetsSetbackScreen"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg").is_file())

            out_txt = Path(directory) / "mpg-electrical-txt"
            res_txt = self.run_cli("mpg-electrical", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-005A", res_txt.stdout)
            self.assertIn("DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-elec.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-out"
            bad_res = self.run_cli("mpg-electrical", "--electrical-input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_frame_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-frame"
            res = self.run_cli("mpg-frame", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-006A")
            self.assertEqual(payload["structuralDesignStatus"], "TBD")
            self.assertTrue(payload["portalFrameSummary"]["allEquilibriumResidualsVerified"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg").is_file())

            out_txt = Path(directory) / "mpg-frame-txt"
            res_txt = self.run_cli("mpg-frame", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-006A", res_txt.stdout)
            self.assertIn("DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-frame.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-frame-out"
            bad_res = self.run_cli("mpg-frame", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_lift_sync_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-lift-sync"
            res = self.run_cli("mpg-lift-sync", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-007A")
            self.assertEqual(payload["hydraulicSyncDesignStatus"], "TBD")
            self.assertEqual(payload["palletStructuralStatus"], "TBD")
            self.assertTrue(payload["palletGrillageScreen"]["summary"]["allEquilibriumResidualsVerified"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg").is_file())

            out_txt = Path(directory) / "mpg-lift-sync-txt"
            res_txt = self.run_cli("mpg-lift-sync", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-007A", res_txt.stdout)
            self.assertIn("DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-lift-sync.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-lift-sync-out"
            bad_res = self.run_cli("mpg-lift-sync", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_safety_case_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-safety-case"
            res = self.run_cli("mpg-safety-case", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-008A")
            self.assertEqual(payload["functionalSafetyCertificationStatus"], "NOT_CERTIFIED_PL_SIL_TBD")
            self.assertIs(payload["safetyCaseReleaseAuthorized"], False)
            self.assertTrue(payload["faultTreeAnalysis"]["summary"]["allTopEventsTruthTableVerified"])
            self.assertTrue(payload["interlockStateMachineModelCheck"]["allInvariantsVerified"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-08-fault-tree-and-safety-traceability.svg").is_file())

            out_txt = Path(directory) / "mpg-safety-case-txt"
            res_txt = self.run_cli("mpg-safety-case", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-008A", res_txt.stdout)
            self.assertIn("DWG-MPG-08-fault-tree-and-safety-traceability.svg", res_txt.stdout)

            empty_root = Path(directory) / "empty-root"
            empty_root.mkdir()
            bad_dir = Path(directory) / "bad-safety-case-out"
            bad_res = self.run_cli("mpg-safety-case", "--root", empty_root, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertIn("ERROR:", bad_res.stderr)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_foundation_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-foundation"
            res = self.run_cli("mpg-foundation", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-009A")
            self.assertEqual(payload["foundationDesignStatus"], "TBD")
            self.assertTrue(payload["foundationSummary"]["allBaseplateEquilibriumResidualsVerified"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg").is_file())

            out_txt = Path(directory) / "mpg-foundation-txt"
            res_txt = self.run_cli("mpg-foundation", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-009A", res_txt.stdout)
            self.assertIn("DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-foundation.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-foundation-out"
            bad_res = self.run_cli("mpg-foundation", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_erection_climate_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-erection-climate"
            res = self.run_cli("mpg-erection-climate", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-010A")
            self.assertEqual(payload["erectionAndClimateDesignStatus"], "TBD")
            self.assertTrue(payload["summary"]["shimmedSlottedRailMaintainsClearance"])
            self.assertTrue(payload["summary"]["servicePropsPassAllCasesIncluding2xProof"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-10-erection-tolerance-climate-and-service-props.svg").is_file())

            out_txt = Path(directory) / "mpg-erection-climate-txt"
            res_txt = self.run_cli("mpg-erection-climate", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-010A", res_txt.stdout)
            self.assertIn("DWG-MPG-10-erection-tolerance-climate-and-service-props.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-ec.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-ec-out"
            bad_res = self.run_cli("mpg-erection-climate", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_dynamics_fatigue_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-dynamics-fatigue"
            res = self.run_cli("mpg-dynamics-fatigue", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-011A")
            self.assertEqual(payload["dynamicsAndFatigueDesignStatus"], "TBD")
            self.assertTrue(payload["summary"]["allModalEigenResidualsVerified"])
            self.assertTrue(payload["summary"]["fourLevelBracedBaseWeldInfiniteLife"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg").is_file())

            out_txt = Path(directory) / "mpg-dynamics-fatigue-txt"
            res_txt = self.run_cli("mpg-dynamics-fatigue", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-011A", res_txt.stdout)
            self.assertIn("DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-df.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-df-out"
            bad_res = self.run_cli("mpg-dynamics-fatigue", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_hydraulics_acoustics_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-hydraulics-acoustics"
            res = self.run_cli("mpg-hydraulics-acoustics", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-012A")
            self.assertEqual(payload["hydraulicsAndAcousticsDesignStatus"], "TBD")
            self.assertTrue(payload["summary"]["allTransientsWithin25MPaHoseRating"])
            self.assertTrue(payload["summary"]["allPressuresExceedSkinInjectionThreshold"])
            self.assertTrue(payload["summary"]["shroud50mmPassesNighttime50dBAAt15m"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg").is_file())

            out_txt = Path(directory) / "mpg-hydraulics-acoustics-txt"
            res_txt = self.run_cli("mpg-hydraulics-acoustics", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-012A", res_txt.stdout)
            self.assertIn("DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-ha.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-ha-out"
            bad_res = self.run_cli("mpg-hydraulics-acoustics", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_space_frame_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-space-frame"
            res = self.run_cli("mpg-space-frame", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-013A")
            self.assertEqual(payload["spaceFrameDesignStatus"], "TBD")
            self.assertTrue(payload["summary"]["allEquilibriumResidualsVerified"])
            self.assertTrue(payload["summary"]["parity2dTo3dVerified"])
            self.assertTrue(payload["summary"]["cBox4l2bPassesHOver400AndAisc"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg").is_file())

            out_txt = Path(directory) / "mpg-space-frame-txt"
            res_txt = self.run_cli("mpg-space-frame", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-013A", res_txt.stdout)
            self.assertIn("DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-sf.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-sf-out"
            bad_res = self.run_cli("mpg-space-frame", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_dispatch_queue_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-dispatch-queue"
            res = self.run_cli("mpg-dispatch-queue", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-014A")
            self.assertEqual(payload["dispatchQueueDesignStatus"], "TBD")
            self.assertTrue(payload["summary"]["mg1PollaczekKhinchineParityVerified"])
            self.assertTrue(payload["summary"]["twoLevelHigherThroughputThanFourLevel"])
            self.assertTrue(payload["summary"]["summer45cPassiveFifoTriggersThermalLockouts"])
            self.assertTrue(payload["summary"]["summer45cActiveCoolerPreposZeroLockouts"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg").is_file())

            out_txt = Path(directory) / "mpg-dispatch-queue-txt"
            res_txt = self.run_cli("mpg-dispatch-queue", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-014A", res_txt.stdout)
            self.assertIn("DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-dq.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-dq-out"
            bad_res = self.run_cli("mpg-dispatch-queue", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_fire_corrosion_carbon_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-fire-corrosion-carbon"
            res = self.run_cli("mpg-fire-corrosion-carbon", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-015A")
            self.assertEqual(payload["fireCorrosionCarbonDesignStatus"], "TBD")
            self.assertTrue(payload["summary"]["rk4ConvectiveAnalyticalParityVerified"])
            self.assertTrue(payload["summary"]["bareSteelFailsR30AllGoverningChecks"])
            self.assertTrue(payload["summary"]["board25mmAchievesR60BothColumns"])
            self.assertTrue(payload["summary"]["eafStrictlyLowerThanBofAndRcDeck"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg").is_file())

            out_txt = Path(directory) / "mpg-fire-corrosion-carbon-txt"
            res_txt = self.run_cli("mpg-fire-corrosion-carbon", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-015A", res_txt.stdout)
            self.assertIn("DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-fcc.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-fcc-out"
            bad_res = self.run_cli("mpg-fire-corrosion-carbon", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_vehicle_ergonomics_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-vehicle-ergonomics"
            res = self.run_cli("mpg-vehicle-ergonomics", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-016A")
            self.assertEqual(payload["vehicleErgonomicsDesignStatus"], "TBD")
            self.assertTrue(payload["summary"]["rampAnalyticalParityVerified"])
            self.assertTrue(payload["summary"]["ackermannRadiusParityVerified"])
            self.assertEqual(payload["summary"]["baseline2LUnfoldedMirrorPinchCount"], 3)
            self.assertTrue(payload["summary"]["bay0ForwardCboxTrapsAllVehiclesUnder500mm"])
            self.assertTrue(payload["summary"]["reverseStrictlyTighterThanForwardAllCases"])
            self.assertTrue(payload["summary"]["rearStructuralBumperRecommended"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg").is_file())

            out_txt = Path(directory) / "mpg-vehicle-ergonomics-txt"
            res_txt = self.run_cli("mpg-vehicle-ergonomics", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-016A", res_txt.stdout)
            self.assertIn("DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-ve.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-ve-out"
            bad_res = self.run_cli("mpg-vehicle-ergonomics", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_power_blackout_ev_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-power-blackout-ev"
            res = self.run_cli("mpg-power-blackout-ev", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-017A")
            self.assertEqual(payload["powerBlackoutEvDesignStatus"], "TBD")
            self.assertTrue(payload["summary"]["evacuationEnergyParityVerified"])
            self.assertTrue(payload["summary"]["lfpQuadraticParityVerified"])
            self.assertEqual(payload["summary"]["twoLevelEvacTotalMoves"], 7)
            self.assertEqual(payload["summary"]["fourLevelEvacTotalMoves"], 36)
            self.assertTrue(payload["summary"]["residential230v16aWithLfpPasses"])
            self.assertTrue(payload["summary"]["dynamicIec61851Passes32AAnd63A"])
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg").is_file())

            out_txt = Path(directory) / "mpg-power-blackout-ev-txt"
            res_txt = self.run_cli("mpg-power-blackout-ev", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-017A", res_txt.stdout)
            self.assertIn("DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-pbe.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-pbe-out"
            bad_res = self.run_cli("mpg-power-blackout-ev", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_interlock_v2_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-interlock-v2"
            res = self.run_cli("mpg-interlock-v2", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-018A")
            self.assertEqual(payload["v2SetpointStatus"], "TBD")
            self.assertIs(payload["safetyRated"], False)
            self.assertEqual(payload["certificationStatus"], "NOT_CERTIFIED_PL_SIL_TBD")
            self.assertTrue(payload["summary"]["allThresholdsMatchUpstream"])
            self.assertEqual(payload["summary"]["totalInvariantsPassed"], 14)
            self.assertEqual(payload["summary"]["totalCounterexamplesFound"], 0)
            self.assertTrue(payload["summary"]["allHilScenariosMatched"])
            self.assertEqual(payload["summary"]["hilScenariosPassed"], 13)
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue((out_dir / "DWG-MPG-18-interlock-v2-dual-channel-hil-and-model-check.svg").is_file())

            out_txt = Path(directory) / "mpg-interlock-v2-txt"
            res_txt = self.run_cli("mpg-interlock-v2", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-018A", res_txt.stdout)
            self.assertIn("DWG-MPG-18-interlock-v2-dual-channel-hil-and-model-check.svg", res_txt.stdout)

            bad_in = Path(directory) / "bad-iv2.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-iv2-out"
            bad_res = self.run_cli("mpg-interlock-v2", "--input", bad_in, "--output-dir", bad_dir, "--json")
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())

    def test_mpg_interlock_reliability_cli_outputs_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory) / "mpg-interlock-reliability"
            res = self.run_cli("mpg-interlock-reliability", "--output-dir", out_dir, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["analysisId"], "AN-MPG-019A")
            self.assertEqual(payload["reliabilityDataStatus"], "TBD")
            self.assertEqual(payload["bandLabelNotice"], "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM")
            self.assertIs(payload["safetyRated"], False)
            self.assertEqual(payload["certificationStatus"], "NOT_CERTIFIED_PL_SIL_TBD")
            self.assertTrue(payload["summary"]["allUpstreamSyncMatched"])
            self.assertEqual(payload["summary"]["safetyFunctionsEvaluated"], 8)
            self.assertAlmostEqual(payload["summary"]["spuriousRatio1oo2To1oo1"], 2.0, places=9)
            self.assertEqual(res.stdout, (out_dir / "result.json").read_text(encoding="ascii"))
            self.assertTrue(
                (out_dir / "DWG-MPG-19-interlock-reliability-pfh-spurious-trip-and-proof-test.svg").is_file()
            )

            out_txt = Path(directory) / "mpg-interlock-reliability-txt"
            res_txt = self.run_cli("mpg-interlock-reliability", "--output-dir", out_txt)
            self.assertEqual(res_txt.returncode, 0, res_txt.stderr)
            self.assertIn("AN-MPG-019A", res_txt.stdout)
            self.assertIn(
                "DWG-MPG-19-interlock-reliability-pfh-spurious-trip-and-proof-test.svg",
                res_txt.stdout,
            )

            bad_in = Path(directory) / "bad-ir.json"
            bad_in.write_text("{}", encoding="ascii")
            bad_dir = Path(directory) / "bad-ir-out"
            bad_res = self.run_cli(
                "mpg-interlock-reliability", "--input", bad_in, "--output-dir", bad_dir, "--json"
            )
            self.assertEqual(bad_res.returncode, 2)
            self.assertNotIn("Traceback", bad_res.stderr)
            self.assertFalse(bad_dir.exists())


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib
import unittest
import zipfile

from open_construction_equipment import __version__, cli, resources
from open_construction_equipment.resources import default_data_root
from open_construction_equipment.validation import repository_root, validate_repository

ROOT = repository_root()


def _load_wheel_smoke():
    spec = importlib.util.spec_from_file_location("oce_wheel_smoke", ROOT / "tools/wheel_smoke.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PackagingTests(unittest.TestCase):
    def test_source_checkout_uses_canonical_runtime_data(self):
        self.assertEqual(default_data_root(), ROOT)
        self.assertTrue((ROOT / "configs/ctl01.simulation.json").is_file())

    def test_modern_license_and_offline_shared_data_metadata(self):
        with (ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)
        self.assertIsInstance(project["project"]["license"], str)
        self.assertEqual(project["project"]["license"], "Apache-2.0")
        self.assertIn("NOTICE.md", project["project"]["license-files"])
        self.assertIn("LICENSES/*.txt", project["project"]["license-files"])
        data_files = project["tool"]["setuptools"]["data-files"]
        expected_sections = (
            "share/open-construction-equipment/configs",
            "share/open-construction-equipment/examples/missions",
            "share/open-construction-equipment/examples/maintenance",
            "share/open-construction-equipment/examples/analysis",
            "share/open-construction-equipment/examples/bunker",
            "share/open-construction-equipment/examples/mpg01",
            "share/open-construction-equipment/examples/physics",
            "share/open-construction-equipment/examples/cad",
            "share/open-construction-equipment/examples/powertrain",
            "share/open-construction-equipment/examples/geohazard",
            "share/open-construction-equipment/examples/economics",
            "share/open-construction-equipment/examples/operations",
            "share/open-construction-equipment/examples/settlement-001",
            "share/open-construction-equipment/examples/settlement-002",
            "share/open-construction-equipment/examples/settlement-003",
            "share/open-construction-equipment/examples/settlement-004",
            "share/open-construction-equipment/examples/settlement-005",
            "share/open-construction-equipment/examples/settlement-005/allocation",
            "share/open-construction-equipment/examples/settlement-006",
            "share/open-construction-equipment/examples/settlement-006/hub",
            "share/open-construction-equipment/examples/settlement-007",
            "share/open-construction-equipment/examples/settlement-007/hub",
            "share/open-construction-equipment/projects/bunker01/construction",
            "share/open-construction-equipment/projects/bunker01",
            "share/open-construction-equipment/maintenance/ctl01",
            "share/open-construction-equipment/maintenance/ctl01/procedures",
            "share/open-construction-equipment/maintenance/mpg01",
            "share/open-construction-equipment/maintenance/mpg01/procedures",
            "share/open-construction-equipment/hardware/ctl01/bom",
            "share/open-construction-equipment/hardware/mpg01/bom",
            "share/open-construction-equipment/hardware/acms-printer01/bom",
            "share/open-construction-equipment/hardware/acms-batcher01/bom",
            "share/open-construction-equipment/hardware/acms-carrier01/bom",
            "share/open-construction-equipment/hardware/acms-crawler-m2/bom",
            "share/open-construction-equipment/hardware/acms-rail-arm01/bom",
            "share/open-construction-equipment/hardware/acms-v2-m-earth/bom",
            "share/open-construction-equipment/hardware/acms-v2-m-press/bom",
            "share/open-construction-equipment/hardware/acms-v2-m-set/bom",
            "share/open-construction-equipment/hardware/acms-v2-m-serve/bom",
            "share/open-construction-equipment/hardware/acms-v2-manifold-6s/bom",
            "share/open-construction-equipment/hardware/acms-v2-spine-2700/bom",
            "share/open-construction-equipment/hardware/acms-v2-rig1-manifold-bench/bom",
            "share/open-construction-equipment/hardware/acms-v2-rig2-mpress-die/bom",
            "share/open-construction-equipment/hardware/acms-v2-rig3-mset-truss/bom",
            "share/open-construction-equipment/hardware/acms-v2-rig4-mserve-spine/bom",
            "share/open-construction-equipment/hardware/acms-v2-rig5-closed-loop-room/bom",
            "share/open-construction-equipment/hardware/acms-v2-feedstock-cells/bom",
            "share/open-construction-equipment/hardware/acms-v2-rig0-mearth-site/bom",
            "share/open-construction-equipment/hardware/acms-v2-fleet-bootstrap/bom",
            "share/open-construction-equipment/hardware/oce-exc-deep01/bom",
            "share/open-construction-equipment/hardware/oce-quarry-plant01/bom",
            "share/open-construction-equipment/hardware/oce-mine-underground01/bom",
            "share/open-construction-equipment/hardware/catalog",
        )
        self.assertEqual(set(data_files), set(expected_sections))
        resolved_count = 0
        for destination, patterns in data_files.items():
            self.assertTrue(patterns, f"empty data-files entry: {destination}")
            for pattern in patterns:
                matches = sorted(path for path in ROOT.glob(pattern) if path.is_file())
                self.assertTrue(matches, f"data-files pattern matched nothing: {pattern}")
                for match in matches:
                    self.assertTrue(match.is_file(), f"data-files target is not a file: {match}")
                    self.assertNotEqual(match.suffix.lower(), ".scad", f".scad must not be packaged: {match}")
                    resolved_count += 1
        self.assertGreaterEqual(resolved_count, 50)
        self.assertEqual(list((ROOT / "src").rglob("*.scad")), [])
        self.assertEqual(project["project"]["version"], "0.5.0")
        self.assertEqual(__version__, "0.5.0")
        self.assertEqual(project["project"]["dependencies"], [])
        self.assertEqual(project["project"]["optional-dependencies"], {
            "cad": ["cadquery>=2.5,<3"],
            "physics": ["mujoco>=3.2,<4"],
            "schema": ["jsonschema>=4.23,<5"],
        })
        self.assertEqual(project["build-system"]["requires"], ["setuptools>=77"])

    def test_license_references_have_complete_local_targets(self):
        for relative in ("LICENSES/Apache-2.0.txt", "LICENSES/CERN-OHL-S-2.0.txt", "LICENSES/CC-BY-SA-4.0.txt"):
            path = ROOT / relative
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 1000)
        self.assertNotIn("No software package is included", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_wheel_archive_checker_enforces_zero_scad_and_complete_data(self):
        smoke = _load_wheel_smoke()
        with tempfile.TemporaryDirectory(prefix="oce-whl-check-") as directory:
            wheel_path = Path(directory) / "open_construction_equipment-0.5.0-py3-none-any.whl"
            dist_info = "open_construction_equipment-0.5.0.dist-info"
            data_root = "open_construction_equipment-0.5.0.data/data"
            with zipfile.ZipFile(wheel_path, "w") as archive:
                for relative in (
                    "LICENSE", "NOTICE.md", "LICENSES/Apache-2.0.txt",
                    "LICENSES/CERN-OHL-S-2.0.txt", "LICENSES/CC-BY-SA-4.0.txt",
                ):
                    archive.write(ROOT / relative, f"{dist_info}/licenses/{relative}")
                for rel_dest, src_path in smoke.expected_wheel_data_files(ROOT):
                    archive.write(src_path, f"{data_root}/{rel_dest}")
            smoke.check_wheel_archive(wheel_path, ROOT)
            poisoned = Path(directory) / "poisoned.whl"
            shutil.copyfile(wheel_path, poisoned)
            with zipfile.ZipFile(poisoned, "a") as archive:
                archive.writestr(f"{data_root}/share/open-construction-equipment/extra.scad", "cube(1);\n")
            with self.assertRaisesRegex(RuntimeError, r"0 \.scad"):
                smoke.check_wheel_archive(poisoned, ROOT)
            poisoned_docs = Path(directory) / "poisoned-docs.whl"
            shutil.copyfile(wheel_path, poisoned_docs)
            with zipfile.ZipFile(poisoned_docs, "a") as archive:
                archive.writestr(f"{data_root}/share/open-construction-equipment/docs/index.html", "<!DOCTYPE html>\n")
            with self.assertRaisesRegex(RuntimeError, r"0 docs/"):
                smoke.check_wheel_archive(poisoned_docs, ROOT)
            poisoned_acms = Path(directory) / "poisoned-acms.whl"
            shutil.copyfile(wheel_path, poisoned_acms)
            with zipfile.ZipFile(poisoned_acms, "a") as archive:
                archive.writestr(f"{data_root}/share/open-construction-equipment/projects/acms01/BRIEF.md", "# acms\n")
            with self.assertRaisesRegex(RuntimeError, r"0 projects/acms01/"):
                smoke.check_wheel_archive(poisoned_acms, ROOT)

    def test_simulated_wheel_package_runs_all_33_commands_and_fails_closed_on_fab_readiness(self):
        smoke = _load_wheel_smoke()
        with tempfile.TemporaryDirectory(prefix="oce-sim-wheel-") as directory:
            base = Path(directory)
            for rel_dest, src_path in smoke.expected_wheel_data_files(ROOT):
                target = base / rel_dest
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src_path, target)
            pkg_share = base / "share/open-construction-equipment"
            self.assertEqual(list(pkg_share.rglob("*.scad")), [])
            run_dir = base / "clean-run"
            run_dir.mkdir()
            orig_source = resources._SOURCE_ROOT
            orig_prefix = sys.prefix
            orig_cwd = Path.cwd()
            try:
                resources._SOURCE_ROOT = base / "no-source-checkout"
                sys.prefix = str(base)
                os.chdir(run_dir)
                validation = validate_repository()
                smoke.check_package_validation(validation)
                wheel_commands = (
                    ["validate", "--json"],
                    ["simulate", "--json"],
                    ["maintenance", "--json"],
                    ["bom", "--json"],
                    ["analyze", "--json"],
                    ["analyze", "--case", "lc001", "--json"],
                    ["analyze", "--case", "lc002", "--json"],
                    ["analyze", "--case", "lc003", "--json"],
                    ["analyze", "--case", "hydraulic", "--json"],
                    ["analyze", "--case", "electrical-thermal", "--json"],
                    ["analyze", "--case", "mpg001", "--json"],
                    ["analyze", "--case", "brk001", "--json"],
                    ["analyze", "--case", "str001", "--json"],
                    ["analyze", "--case", "hyd002", "--json"],
                    ["analyze", "--case", "thm001", "--json"],
                    ["acms-hardware", "--machine", "all", "--json"],
                    ["acms-v2", "--physics", "--json"],
                    ["acms-v2", "--compile", "V2", "--json"],
                    ["acms-v2", "--simulate", "--json"],
                    ["acms-v2", "--all", "--json"],
                    ["acms-v2", "--rig0", "--json"],
                    ["acms-v2", "--rig1", "--json"],
                    ["acms-v2", "--rig2", "--json"],
                    ["acms-v2", "--rig3", "--json"],
                    ["acms-v2", "--rig4", "--json"],
                    ["acms-v2", "--rig5", "--json"],
                    ["acms-v2", "--cells", "--json"],
                    ["acms-v2", "--fleet", "--json"],
                    ["bunker-mining", "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/mpg01/bom/mpg01-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-printer01/bom/acms-printer01-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-batcher01/bom/acms-batcher01-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-carrier01/bom/acms-carrier01-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-crawler-m2/bom/acms-crawler-m2-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-rail-arm01/bom/acms-rail-arm01-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-m-earth/bom/acms-v2-m-earth-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-m-press/bom/acms-v2-m-press-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-m-set/bom/acms-v2-m-set-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-m-serve/bom/acms-v2-m-serve-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-manifold-6s/bom/acms-v2-manifold-6s-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-spine-2700/bom/acms-v2-spine-2700-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-rig1-manifold-bench/bom/acms-v2-rig1-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-rig2-mpress-die/bom/acms-v2-rig2-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-rig3-mset-truss/bom/acms-v2-rig3-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-rig4-mserve-spine/bom/acms-v2-rig4-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-rig5-closed-loop-room/bom/acms-v2-rig5-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-feedstock-cells/bom/acms-v2-feedstock-cells-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-rig0-mearth-site/bom/acms-v2-rig0-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/acms-v2-fleet-bootstrap/bom/acms-v2-fleet-bootstrap-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/oce-exc-deep01/bom/oce-exc-deep01-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/oce-quarry-plant01/bom/oce-quarry-plant01-bom.csv"), "--json"],
                    ["bom", "--bom", str(pkg_share / "hardware/oce-mine-underground01/bom/oce-mine-underground01-bom.csv"), "--json"],
                    ["bunker", "--json"],
                    ["bunker", "--multilevel", "--json"],
                    ["bunker", "--gate-evidence-ledger", "--json"],
                    ["compare-bunker-schedule", "builds/bunker01/result.json"],
                    ["physics", "--json"],
                    ["export-cad", "--json"],
                    ["powertrain", "--json"],
                    ["site", "--mode", "screen", "--json"],
                    ["site", "--mode", "adapt", "--json"],
                    ["economics", "--json"],
                    ["operating-handoff", "--json"],
                    ["robot-interfaces", "--json"],
                    ["operating-cycles", "--json"],
                    ["agriculture-support", "--json"],
                    ["settlement", "--json"],
                    ["fab-schedule", "--json"],
                    ["settlement-multisite", "--json"],
                    ["implement-matrix", "--json"],
                    ["emit-settlement-003", "--json"],
                    ["cap-inc-fab-plan", "--json"],
                    ["emit-settlement-004", "--json"],
                    ["emit-settlement-005", "--json"],
                    ["cap-inc-fab-plan-v2", "--json"],
                    ["emit-settlement-006", "--json"],
                    ["workshop-gantt-v1", "--json"],
                    ["emit-settlement-007", "--json"],
                    ["workshop-campaign-bom-v1", "--json"],
                    ["catalog", "--json"],
                    ["catalog", "--kit", "OCE-CTL-01*1", "OCE-MPG-01:APP-MPG-COMPACT-2L3B*2", "--json"],
                    ["showroom-export", "--json"],
                    ["mpg-analyze", "--json"],
                    ["mpg-sim", "--scenario", "dining-rush", "--json"],
                    ["mpg-sim", "--scenario", "tower-4l2b", "--json"],
                    ["mpg-detail", "--json"],
                    ["mpg-bench", "--json"],
                    ["mpg-electrical", "--json"],
                    ["mpg-frame", "--json"],
                    ["mpg-lift-sync", "--json"],
                    ["mpg-foundation", "--json"],
                    ["mpg-erection-climate", "--json"],
                    ["mpg-dynamics-fatigue", "--json"],
                    ["mpg-hydraulics-acoustics", "--json"],
                    ["mpg-space-frame", "--json"],
                    ["mpg-dispatch-queue", "--json"],
                    ["mpg-fire-corrosion-carbon", "--json"],
                    ["mpg-vehicle-ergonomics", "--json"],
                    ["mpg-power-blackout-ev", "--json"],
                    ["mpg-interlock-v2", "--json"],
                    ["mpg-interlock-reliability", "--json"],
                    ["maintenance", "--platform", "mpg01", "--json"],
                )
                for args in wheel_commands:
                    with self.subTest(command=args):
                        stdout, stderr = io.StringIO(), io.StringIO()
                        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                            rc = cli.main(args)
                        self.assertEqual(rc, 0, stderr.getvalue())
                        payload = json.loads(stdout.getvalue())
                        if args == ["powertrain", "--json"]:
                            smoke._check_powertrain_closures(payload)
                        if args[:2] == ["analyze", "--case"] and args[2] in {"brk001", "str001", "hyd002", "thm001"}:
                            self.assertEqual(payload["acceptanceStatus"], "NOT_ASSESSED")
                            self.assertEqual(payload["reviewStatus"], "UNREVIEWED")
                            self.assertIs(payload["physicalValidationPerformed"], False)
                        if args == ["acms-hardware", "--machine", "all", "--json"]:
                            self.assertEqual(payload["schemaVersion"], "1.0.0")
                            self.assertEqual(payload["machineCount"], 5)
                            self.assertEqual(payload["acceptanceStatus"], "NOT_ASSESSED")
                            self.assertEqual(payload["reviewStatus"], "UNREVIEWED")
                            self.assertIs(payload["physicalValidationPerformed"], False)
                        if args[0] == "bom":
                            self.assertGreaterEqual(payload["itemCount"], 11)
                            self.assertTrue(payload.get("platform"))
                            if "--bom" in args:
                                bom_name = Path(args[2]).name
                                expected_plat = {
                                    "mpg01-bom.csv": "OCE-MPG-01",
                                    "acms-printer01-bom.csv": "ACMS-PRINTER-01",
                                    "acms-batcher01-bom.csv": "ACMS-BATCHER-01",
                                    "acms-carrier01-bom.csv": "ACMS-CARRIER-01",
                                    "acms-crawler-m2-bom.csv": "ACMS-CRAWLER-M2",
                                    "acms-rail-arm01-bom.csv": "ACMS-RAIL-ARM-01",
                                    "acms-v2-m-earth-bom.csv": "ACMS-V2-M-EARTH",
                                    "acms-v2-m-press-bom.csv": "ACMS-V2-M-PRESS",
                                    "acms-v2-m-set-bom.csv": "ACMS-V2-M-SET",
                                    "acms-v2-m-serve-bom.csv": "ACMS-V2-M-SERVE",
                                    "acms-v2-manifold-6s-bom.csv": "ACMS-V2-MANIFOLD-6S",
                                    "acms-v2-spine-2700-bom.csv": "ACMS-V2-SPINE-2700",
                                    "acms-v2-rig1-bom.csv": "ACMS-V2-RIG1-MANIFOLD-BENCH",
                                    "acms-v2-rig2-bom.csv": "ACMS-V2-RIG2-MPRESS-DIE",
                                    "acms-v2-rig3-bom.csv": "ACMS-V2-RIG3-MSET-TRUSS",
                                    "acms-v2-rig4-bom.csv": "ACMS-V2-RIG4-MSERVE-SPINE",
                                    "acms-v2-rig5-bom.csv": "ACMS-V2-RIG5-CLOSED-LOOP-ROOM",
                                    "acms-v2-feedstock-cells-bom.csv": "ACMS-V2-FEEDSTOCK-CELLS",
                                    "acms-v2-rig0-bom.csv": "ACMS-V2-RIG0-MEARTH-SITE",
                                    "acms-v2-fleet-bootstrap-bom.csv": "ACMS-V2-FLEET-BOOTSTRAP",
                                    "oce-exc-deep01-bom.csv": "OCE-EXC-DEEP-01",
                                    "oce-quarry-plant01-bom.csv": "OCE-QUARRY-PLANT-01",
                                    "oce-mine-underground01-bom.csv": "OCE-MINE-UNDERGROUND-01",
                                }[bom_name]
                                self.assertEqual(payload["platform"], expected_plat)
                for source_only_args in (
                    ["fab-readiness", "--json"],
                    ["fab-readiness", "--check"],
                    ["mpg-safety-case", "--json"],
                    ["build-explorer", "--json"],
                    ["build-explorer", "--check"],
                    ["portfolio-summary", "--json"],
                    ["portfolio-summary", "--check"],
                    ["acms-check", "--json"],
                    ["acms-engineering", "--json"],
                    ["acms-engineering", "--check"],
                    ["acms-workcell", "--json"],
                    ["acms-workcell", "--check"],
                    ["acms-supply", "--json"],
                    ["acms-supply", "--check"],
                    ["acms-v2", "--check"],
                    ["acms-v2", "--studio"],
                    ["bunker-mining", "--check"],
                    ["bunker-mining", "--studio"],
                ):
                    with self.subTest(command=source_only_args):
                        stdout, stderr = io.StringIO(), io.StringIO()
                        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                            rc = cli.main(source_only_args)
                        self.assertEqual(rc, 2)
                        self.assertIn("ERROR:", stderr.getvalue())
                        if source_only_args[0] == "fab-readiness":
                            self.assertIn(".scad", stderr.getvalue())
                        self.assertNotIn("Traceback", stderr.getvalue())
            finally:
                os.chdir(orig_cwd)
                resources._SOURCE_ROOT = orig_source
                sys.prefix = orig_prefix


if __name__ == "__main__":
    unittest.main()

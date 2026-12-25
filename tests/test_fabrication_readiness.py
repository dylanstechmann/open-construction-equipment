# SPDX-License-Identifier: Apache-2.0
import contextlib
import copy
import csv
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

from open_construction_equipment import cli
from open_construction_equipment.config import ConfigError
from open_construction_equipment.fabrication_readiness import (
    FABRICATION_READINESS_SCHEMA,
    _parse_scad_parameters,
    build_fabrication_readiness,
    canonical_readiness_json,
    validate_fabrication_readiness,
)
from open_construction_equipment.validation import (
    _false_owner_attribution,
    repository_root,
    validate_repository,
)

REPO_ROOT = repository_root()
COMMITTED_READINESS_PATH = REPO_ROOT / "examples/fabrication-readiness/readiness.json"


def _copy_source_checkout(destination: Path) -> Path:
    for name in ("configs", "docs", "examples", "hardware", "maintenance", "manufacturing", "projects", "schemas"):
        shutil.copytree(REPO_ROOT / name, destination / name)
    shutil.copytree(REPO_ROOT / "src", destination / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for filename in ("LICENSE", "NOTICE.md", "README.md", "pyproject.toml"):
        shutil.copyfile(REPO_ROOT / filename, destination / filename)
    return destination


def _copy_package_resources(destination: Path) -> Path:
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)
    data_files = project["tool"]["setuptools"]["data-files"]
    for patterns in data_files.values():
        for pattern in patterns:
            for src in REPO_ROOT.glob(pattern):
                if not src.is_file():
                    continue
                rel = src.relative_to(REPO_ROOT)
                dst = destination / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
    return destination


class FabricationReadinessTests(unittest.TestCase):
    def test_build_fabrication_readiness_audits_all_ten_concept_assets(self):
        report = build_fabrication_readiness(REPO_ROOT)
        self.assertEqual(report["schema"], FABRICATION_READINESS_SCHEMA)
        self.assertEqual(FABRICATION_READINESS_SCHEMA, "open-construction-equipment/fabrication-readiness/1")
        self.assertEqual(report["status"], "CONCEPT_ONLY_NOT_FOR_FABRICATION")
        self.assertIs(report["simulation_only"], True)
        self.assertIs(report["synthetic"], True)
        self.assertIs(report["external_tool_execution_performed"], False)
        self.assertIs(report["physical_validation_performed"], False)
        self.assertIs(report["fabrication_release"], False)
        self.assertIs(report["construction_authorized"], False)
        self.assertIs(report["construction_blocked"], True)
        self.assertIs(report["non_habitable"], True)
        self.assertEqual(report["highest_concept_readiness_level"], "R1")

        assets = report["assets"]
        self.assertEqual(
            set(assets),
            {
                "ctl01_concept", "bunker01_concept", "mpg01_concept",
                "acms_printer01_concept", "acms_batcher01_concept", "acms_carrier01_concept",
                "acms_crawler_m2_concept", "acms_rail_arm01_concept",
                "acms_v2_m_earth_concept", "acms_v2_m_press_concept", "acms_v2_m_set_concept",
                "acms_v2_m_serve_concept", "acms_v2_manifold_6s_concept", "acms_v2_spine_2700_concept",
                "acms_v2_rig1_bench_concept", "acms_v2_rig2_die_concept",
                "acms_v2_rig3_truss_concept", "acms_v2_rig4_spine_concept",
                "acms_v2_rig5_room_concept", "acms_v2_feedstock_cells_concept",
                "acms_v2_rig0_mearth_concept", "acms_v2_fleet_bootstrap_concept",
                "oce_exc_deep01_concept", "oce_quarry_plant01_concept",
                "oce_mine_underground01_concept", "bunker_multiscale_concept",
                "cad_scene_obj", "showroom_obj",
            },
        )
        for acms_aid in (
            "acms_printer01_concept", "acms_batcher01_concept", "acms_carrier01_concept",
            "acms_crawler_m2_concept", "acms_rail_arm01_concept",
            "acms_v2_m_earth_concept", "acms_v2_m_press_concept", "acms_v2_m_set_concept",
            "acms_v2_m_serve_concept", "acms_v2_manifold_6s_concept", "acms_v2_spine_2700_concept",
            "acms_v2_rig1_bench_concept", "acms_v2_rig2_die_concept",
            "acms_v2_rig3_truss_concept", "acms_v2_rig4_spine_concept",
            "acms_v2_rig5_room_concept", "acms_v2_feedstock_cells_concept",
            "acms_v2_rig0_mearth_concept", "acms_v2_fleet_bootstrap_concept",
            "oce_exc_deep01_concept", "oce_quarry_plant01_concept",
            "oce_mine_underground01_concept", "bunker_multiscale_concept",
        ):
            self.assertEqual(assets[acms_aid]["readiness_level"], "R0")
            self.assertEqual(assets[acms_aid]["max_allowed_readiness_level"], "R0")
            self.assertEqual(assets[acms_aid]["printability"], "non_printable_full_scale_concept")
            self.assertIs(assets[acms_aid]["slicing_applicable"], False)
            self.assertIs(assets[acms_aid]["envelope_mm"]["exceeds_reference_bed_mm"], True)

        ctl01 = assets["ctl01_concept"]
        self.assertEqual(ctl01["readiness_level"], "R0")
        self.assertEqual(ctl01["parameters_mm"]["machine_width"], 1500.0)
        self.assertEqual(ctl01["printability"], "non_printable_full_scale_concept")
        self.assertIs(ctl01["slicing_applicable"], False)
        self.assertIs(ctl01["static_checks"]["delimiters_balanced"], True)
        self.assertIs(ctl01["static_checks"]["spdx_cern_ohl_s_2_0"], True)
        self.assertIs(ctl01["envelope_mm"]["exceeds_reference_bed_mm"], True)

        bunker01 = assets["bunker01_concept"]
        self.assertEqual(bunker01["readiness_level"], "R0")
        self.assertEqual(
            bunker01["internal_dimensions_mm"],
            {
                "internal_length": 4000.0,
                "internal_width": 3000.0,
                "internal_height": 2400.0,
            },
        )
        self.assertEqual(bunker01["printability"], "non_printable_full_scale_concept")
        self.assertIs(bunker01["slicing_applicable"], False)
        self.assertIs(bunker01["static_checks"]["delimiters_balanced"], True)
        self.assertIs(bunker01["static_checks"]["spdx_cern_ohl_s_2_0"], True)
        self.assertIs(bunker01["envelope_mm"]["exceeds_reference_bed_mm"], True)

        cad_obj = assets["cad_scene_obj"]
        self.assertEqual(cad_obj["readiness_level"], "R1")
        self.assertEqual(cad_obj["printability"], "non_printable_full_scale_concept")
        self.assertIs(cad_obj["slicing_applicable"], False)
        self.assertIs(cad_obj["mesh_verified"], True)
        metrics = cad_obj["mesh_metrics"]
        self.assertIs(metrics["watertight"], True)
        self.assertIs(metrics["manifold"], True)
        self.assertIs(metrics["outward_wound"], True)
        self.assertEqual(metrics["boundary_edge_count"], 0)
        self.assertEqual(metrics["non_manifold_edge_count"], 0)
        self.assertEqual(metrics["degenerate_face_count"], 0)
        self.assertGreater(metrics["signed_volume_m3"], 0.0)
        self.assertAlmostEqual(metrics["signed_volume_m3"], 156.352, places=6)
        self.assertEqual(metrics["reference_bed_mm"], {"x_mm": 220.0, "y_mm": 220.0, "z_mm": 250.0})
        self.assertGreater(metrics["bbox_mm"]["length_mm"], 220.0)
        self.assertGreater(metrics["bbox_mm"]["width_mm"], 220.0)
        self.assertGreater(metrics["bbox_mm"]["height_mm"], 250.0)
        self.assertIs(metrics["exceeds_reference_bed_mm"], True)

        mpg01 = assets["mpg01_concept"]
        self.assertEqual(mpg01["readiness_level"], "R0")
        self.assertEqual(mpg01["printability"], "non_printable_full_scale_concept")
        self.assertIs(mpg01["slicing_applicable"], False)
        self.assertIs(mpg01["static_checks"]["delimiters_balanced"], True)
        self.assertIs(mpg01["static_checks"]["spdx_cern_ohl_s_2_0"], True)
        self.assertIs(mpg01["static_checks"]["includes_subassemblies_scad"], True)
        self.assertIn("hardware/mpg01/cad/subassemblies.scad", mpg01["source_files"])
        self.assertIn("hardware/mpg01/cad/subassemblies.scad", mpg01["source_sha256"])
        self.assertAlmostEqual(mpg01["envelope_mm"]["length_mm"], 8930.0, places=3)
        self.assertAlmostEqual(mpg01["envelope_mm"]["width_mm"], 5500.0, places=3)
        self.assertAlmostEqual(mpg01["envelope_mm"]["height_mm"], 4400.0, places=3)
        self.assertIs(mpg01["envelope_mm"]["exceeds_reference_bed_mm"], True)
        self.assertAlmostEqual(mpg01["parameters_mm"]["brace_tube_size"], 75.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["chock_height_mm"], 90.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["guide_shoe_h"], 900.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["slab_thickness_mm"], 200.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["anchor_embedment_mm"], 150.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["service_prop_outer_w"], 80.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["service_prop_inner_w"], 60.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["service_prop_pin_d"], 20.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["guide_slot_travel_mm"], 28.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["hpu_isolator_height_mm"], 40.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["hpu_shroud_wall_mm"], 50.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["hpu_shroud_height_mm"], 1520.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["c_box_brace_size"], 80.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["hpu_cooler_w"], 520.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["hpu_cooler_h"], 240.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["fire_board_thick_mm"], 25.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["fire_collar_height_mm"], 200.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["entry_ramp_length_mm"], 1500.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["rear_bumper_stroke_mm"], 80.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["lfp_bess_w"], 680.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["lfp_bess_h"], 1100.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["pv_canopy_panel_thick_mm"], 45.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["ev_dock_pad_w"], 220.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["iv2_relay_w"], 360.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["iv2_relay_h"], 120.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["iv2_drawwire_housing"], 80.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["iv2_bumper_switch_w"], 120.0, places=3)
        self.assertAlmostEqual(mpg01["parameters_mm"]["iv2_tach_d"], 30.0, places=3)

        showroom = assets["showroom_obj"]
        self.assertEqual(showroom["readiness_level"], "R1")
        self.assertEqual(showroom["printability"], "non_printable_full_scale_concept")
        self.assertIs(showroom["slicing_applicable"], False)
        self.assertIs(showroom["mesh_verified"], True)
        smetrics = showroom["mesh_metrics"]
        self.assertIs(smetrics["watertight"], True)
        self.assertIs(smetrics["manifold"], True)
        self.assertIs(smetrics["outward_wound"], True)
        self.assertEqual(smetrics["boundary_edge_count"], 0)
        self.assertEqual(smetrics["non_manifold_edge_count"], 0)
        self.assertEqual(smetrics["degenerate_face_count"], 0)
        self.assertEqual(smetrics["body_count"], 27)
        self.assertGreater(smetrics["signed_volume_m3"], 50.0)
        self.assertIs(smetrics["exceeds_reference_bed_mm"], True)

        lifecycle_gates = report["lifecycle_gates"]
        self.assertEqual(list(lifecycle_gates.keys()), [f"G{n}" for n in range(8)])
        for gate_id, gate in lifecycle_gates.items():
            self.assertEqual(gate["status"], "not_met", gate_id)
            self.assertIs(gate["human_signoff_present"], False, gate_id)

        bunker_gates = report["bunker_human_gates"]
        expected_bg = [f"BG-{n:03d}" for n in range(1, 16)]
        self.assertEqual(bunker_gates["human_gates_total"], 15)
        self.assertEqual(bunker_gates["human_gates_resolved"], 0)
        self.assertIs(bunker_gates["all_human_gates_unresolved"], True)
        self.assertEqual(bunker_gates["unresolved_human_gate_ids"], expected_bg)
        self.assertEqual([row["gate_id"] for row in bunker_gates["gates"]], expected_bg)
        for row in bunker_gates["gates"]:
            self.assertEqual(row["status"], "UNRESOLVED")
            self.assertIs(row["acceptance_performed"], False)
            self.assertIs(row["construction_authorized"], False)

        self.assertEqual(validate_fabrication_readiness(report, REPO_ROOT), [])

    def test_validator_rejects_r2_on_full_scale_concept_and_forbids_r5(self):
        baseline = build_fabrication_readiness(REPO_ROOT)

        for level in ("R2", "R3", "R4"):
            mutated = copy.deepcopy(baseline)
            mutated["assets"]["cad_scene_obj"]["readiness_level"] = level
            errors = validate_fabrication_readiness(mutated, REPO_ROOT)
            self.assertTrue(errors, f"expected error for cad_scene_obj at {level}")

        mutated_ctl_r2 = copy.deepcopy(baseline)
        mutated_ctl_r2["assets"]["ctl01_concept"]["readiness_level"] = "R2"
        self.assertTrue(validate_fabrication_readiness(mutated_ctl_r2, REPO_ROOT))

        mutated_r5 = copy.deepcopy(baseline)
        mutated_r5["assets"]["cad_scene_obj"]["readiness_level"] = "R5"
        r5_errors = validate_fabrication_readiness(mutated_r5, REPO_ROOT)
        self.assertTrue(any("R5" in err for err in r5_errors), r5_errors)

        mutated_top_r5 = copy.deepcopy(baseline)
        mutated_top_r5["highest_concept_readiness_level"] = "R5"
        top_r5_errors = validate_fabrication_readiness(mutated_top_r5, REPO_ROOT)
        self.assertTrue(any("R5" in err for err in top_r5_errors), top_r5_errors)

        mutated_bg = copy.deepcopy(baseline)
        mutated_bg["bunker_human_gates"]["gates"][0]["status"] = "RESOLVED"
        mutated_bg["bunker_human_gates"]["human_gates_resolved"] = 1
        mutated_bg["bunker_human_gates"]["all_human_gates_unresolved"] = False
        bg_errors = validate_fabrication_readiness(mutated_bg, REPO_ROOT)
        self.assertTrue(any("BG-001" in err for err in bg_errors), bg_errors)

        mutated_gate = copy.deepcopy(baseline)
        mutated_gate["lifecycle_gates"]["G0"]["status"] = "met"
        gate_errors = validate_fabrication_readiness(mutated_gate, REPO_ROOT)
        self.assertTrue(any("G0" in err for err in gate_errors), gate_errors)

        mutated_sha = copy.deepcopy(baseline)
        mutated_sha["assets"]["cad_scene_obj"]["generated_artifact"]["sha256"] = "0" * 64
        sha_errors = validate_fabrication_readiness(mutated_sha, REPO_ROOT)
        self.assertTrue(any("sha256" in err.lower() for err in sha_errors), sha_errors)

        mutated_sr_r2 = copy.deepcopy(baseline)
        mutated_sr_r2["assets"]["showroom_obj"]["readiness_level"] = "R2"
        self.assertTrue(validate_fabrication_readiness(mutated_sr_r2, REPO_ROOT))

        mutated_mpg_r1 = copy.deepcopy(baseline)
        mutated_mpg_r1["assets"]["mpg01_concept"]["readiness_level"] = "R1"
        self.assertTrue(validate_fabrication_readiness(mutated_mpg_r1, REPO_ROOT))

        for acms_aid in (
            "acms_printer01_concept",
            "acms_batcher01_concept",
            "acms_carrier01_concept",
            "acms_crawler_m2_concept",
            "acms_rail_arm01_concept",
            "acms_v2_rig1_bench_concept",
            "acms_v2_rig2_die_concept",
            "acms_v2_rig3_truss_concept",
            "acms_v2_rig4_spine_concept",
            "acms_v2_rig5_room_concept",
            "acms_v2_feedstock_cells_concept",
            "acms_v2_rig0_mearth_concept",
            "acms_v2_fleet_bootstrap_concept",
        ):
            mutated_acms_r1 = copy.deepcopy(baseline)
            mutated_acms_r1["assets"][acms_aid]["readiness_level"] = "R1"
            self.assertTrue(validate_fabrication_readiness(mutated_acms_r1, REPO_ROOT), acms_aid)

    def test_scad_parser_rejects_excessive_ast_depth_and_overflow(self):
        deep_expr = "x = " + ("-" * 80) + "1;\n"
        with self.assertRaises(ConfigError):
            _parse_scad_parameters(deep_expr, "deep_test.scad")
        huge_expr = "x = " + ("9" * 400) + ";\n"
        with self.assertRaises(ConfigError):
            _parse_scad_parameters(huge_expr, "overflow_test.scad")

    def test_scad_parser_supports_booleans_and_rejects_boolean_arithmetic(self):
        parsed = _parse_scad_parameters(
            "show_vehicle = true;\nuse_chain = false;\nbay_pitch = 2600;\n",
            "boolean_test.scad",
        )
        self.assertIs(parsed["show_vehicle"], True)
        self.assertIs(parsed["use_chain"], False)
        self.assertEqual(parsed["bay_pitch"], 2600.0)
        with self.assertRaises(ConfigError):
            _parse_scad_parameters("bad = true + 1;", "bad_bool_arith.scad")
        with self.assertRaises(ConfigError):
            _parse_scad_parameters("bad = -false;", "bad_bool_unary.scad")

    def test_fab_readiness_fails_closed_without_source_checkout(self):
        with tempfile.TemporaryDirectory() as empty_dir, tempfile.TemporaryDirectory() as pkg_dir:
            empty_tmp = Path(empty_dir)
            pkg_tmp = _copy_package_resources(Path(pkg_dir))
            self.assertEqual(list(pkg_tmp.rglob("*.scad")), [])

            for label, target in (("empty", empty_tmp), ("package-resources", pkg_tmp)):
                with self.subTest(label=label):
                    with self.assertRaises(ConfigError) as ctx:
                        build_fabrication_readiness(target)
                    self.assertIn(".scad", str(ctx.exception))

                    stderr = io.StringIO()
                    with contextlib.redirect_stderr(stderr):
                        code = cli.main(["fab-readiness", "--root", str(target)])
                    self.assertEqual(code, 2)
                    self.assertIn("ERROR:", stderr.getvalue())
                    self.assertIn(".scad", stderr.getvalue())

    def test_committed_readiness_json_byte_matches_generator(self):
        self.assertTrue(COMMITTED_READINESS_PATH.is_file())
        report = build_fabrication_readiness(REPO_ROOT)
        expected_text = canonical_readiness_json(report)
        self.assertEqual(COMMITTED_READINESS_PATH.read_bytes(), expected_text.encode("utf-8"))

        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(["fab-readiness", "--check"])
        self.assertEqual(code, 0, stderr.getvalue())

        env = os.environ.copy()
        env["PYTHONPATH"] = str(REPO_ROOT / "src")
        proc = subprocess.run(
            [sys.executable, "-m", "open_construction_equipment", "fab-readiness", "--check", "--json"],
            cwd=REPO_ROOT,
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.encode("utf-8"), COMMITTED_READINESS_PATH.read_bytes())

    def test_validation_package_scope_skips_source_only_readiness_while_source_scope_checks_it(self):
        source_report = validate_repository(REPO_ROOT)
        self.assertEqual(source_report["status"], "passed", source_report["errors"])
        self.assertEqual(source_report["validationScope"], "source-repository")
        self.assertEqual(source_report["fabricationReadinessChecked"], 1)

        with tempfile.TemporaryDirectory() as pkg_dir, tempfile.TemporaryDirectory() as copy_dir:
            pkg_tmp = _copy_package_resources(Path(pkg_dir))
            self.assertEqual(list(pkg_tmp.rglob("*.scad")), [])
            with (
                mock.patch("open_construction_equipment.validation.default_data_root", return_value=pkg_tmp),
                mock.patch("open_construction_equipment.validation.is_source_repository", return_value=False),
            ):
                pkg_report = validate_repository()
            self.assertEqual(pkg_report["status"], "passed", pkg_report["errors"])
            self.assertEqual(pkg_report["validationScope"], "package-resources")
            self.assertFalse(pkg_report["fullRepositoryValidation"])
            self.assertEqual(pkg_report["fabricationReadinessChecked"], 0)

            repo_copy = _copy_source_checkout(Path(copy_dir))
            (repo_copy / "examples/fabrication-readiness/readiness.json").write_text(
                json.dumps({"schema": "tampered"}), encoding="utf-8"
            )
            tampered_report = validate_repository(repo_copy)
            self.assertEqual(tampered_report["status"], "failed")
            self.assertEqual(tampered_report["fabricationReadinessChecked"], 0)
            self.assertTrue(
                any("fabrication readiness" in err for err in tampered_report["errors"]),
                tampered_report["errors"],
            )

    def test_resolved_bg_gate_in_source_csv_fails_closed(self):
        with tempfile.TemporaryDirectory() as copy_dir:
            repo_copy = _copy_source_checkout(Path(copy_dir))
            gates_path = repo_copy / "projects/bunker01/construction/quality-gates.csv"
            with gates_path.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            rows[0]["status"] = "APPROVED"
            with gates_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaises(ConfigError):
                build_fabrication_readiness(repo_copy)

    def test_cli_out_check_help_and_symlink_safety(self):
        help_out = io.StringIO()
        with contextlib.redirect_stdout(help_out), self.assertRaises(SystemExit) as help_ctx:
            cli.main(["--help"])
        self.assertEqual(help_ctx.exception.code, 0)
        self.assertIn("fab-readiness", help_out.getvalue())

        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_path = tmp / "out/readiness.json"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = cli.main(["fab-readiness", "--out", str(out_path)])
            self.assertEqual(code, 0)
            self.assertEqual(out_path.read_bytes(), COMMITTED_READINESS_PATH.read_bytes())

            link_path = tmp / "link.json"
            os.symlink(out_path, link_path)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                link_code = cli.main(["fab-readiness", "--out", str(link_path)])
            self.assertEqual(link_code, 2)
            self.assertIn("symlink", stderr.getvalue())

            conflict_err = io.StringIO()
            with contextlib.redirect_stderr(conflict_err):
                conflict_code = cli.main(["fab-readiness", "--check", "--out", str(out_path)])
            self.assertEqual(conflict_code, 2)

            repo_copy = _copy_source_checkout(tmp / "repo-copy")
            (repo_copy / "examples/fabrication-readiness/readiness.json").unlink()
            missing_err = io.StringIO()
            with contextlib.redirect_stderr(missing_err):
                missing_code = cli.main(["fab-readiness", "--root", str(repo_copy), "--check"])
            self.assertEqual(missing_code, 2)
            self.assertIn("missing", missing_err.getvalue())

    def test_docs_and_readiness_json_have_no_false_owner_attribution(self):
        for rel in (
            "README.md",
            "docs/fabrication-readiness.md",
            "examples/fabrication-readiness/readiness.json",
        ):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            self.assertFalse(_false_owner_attribution(path.read_text(encoding="utf-8")), rel)


if __name__ == "__main__":
    unittest.main()

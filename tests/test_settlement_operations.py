# SPDX-License-Identifier: Apache-2.0
import copy
import csv
from decimal import Decimal
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

from open_construction_equipment import settlement_operations
from open_construction_equipment.bunker import load_work_breakdown
from open_construction_equipment.config import ConfigError
from open_construction_equipment.settlement_003 import (
    CONSTRUCTION_EQUIPMENT_SKILLS,
    CTL01_ATTACHMENTS,
    EARTH_OPERATIONAL_SITES,
    EXPECTED_FAB_SCHEDULE_ACTIVE_SITES,
    FABRICATION_BAY_SKILLS,
    IMPLEMENT_MATRIX_GENERATED_BY,
    IMPLEMENT_MATRIX_SCHEMA,
    OPERATIONS_CONTRIBUTION_GENERATED_BY,
    PINNED_SCENARIO_V3_BYTES,
    PINNED_SCENARIO_V3_SHA256,
    PINNED_VENDORED_VALIDATOR_SHA256,
    REQUIRED_BUNKER_CATEGORIES,
    RURAL_FLORIDA_FARM_TASKS,
    build_implement_matrix,
    build_settlement_003_contribution,
    validate_implement_matrix,
    write_implement_matrix,
    write_operations_contribution,
)
from open_construction_equipment.settlement_operations import (
    CONTRIBUTION_SCHEMA,
    canonical_json_bytes,
    fmt_decimal,
    load_scenario,
    parse_nonneg_decimal_str,
    sha256_bytes,
    validate_contribution,
)
from open_construction_equipment.validation import (
    _false_owner_attribution,
    repository_root,
    validate_repository,
)

REPO_ROOT = repository_root()
SCENARIO_V3_PATH = REPO_ROOT / "examples/settlement-003/scenario.json"
IMPLEMENT_MATRIX_PATH = REPO_ROOT / "examples/settlement-003/implement-matrix.json"
OPERATIONS_CONTRIBUTION_PATH = REPO_ROOT / "examples/settlement-003/operations-contribution.json"
FAB_SCHEDULE_PATH = REPO_ROOT / "examples/settlement-002/fab-schedule.json"
WBS_CSV_PATH = REPO_ROOT / "projects/bunker01/construction/work-breakdown.csv"
HUB_VALIDATOR_PATH = REPO_ROOT.parent / "habitat-resource-sandbox/settlement_operations.py"

PINNED_IMPLEMENT_MATRIX_BYTES = 23784
PINNED_IMPLEMENT_MATRIX_SHA256 = "86448e2cfa7bc9416226ab2d250af4ea3178d2a084b51a44dfb7ec0409190cc0"
PINNED_OPERATIONS_CONTRIBUTION_BYTES = 8954
PINNED_OPERATIONS_CONTRIBUTION_SHA256 = "b3a30ab65a4e02d1e13f657e3318bba80b70414e99f7babb560fb0f9188a59b1"


def _run_cli(*args: str | Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return subprocess.run(
        [sys.executable, "-B", "-m", "open_construction_equipment", *map(str, args)],
        cwd=REPO_ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


class SettlementOperationsTests(unittest.TestCase):
    def test_vendored_scenario_and_validator_sha256_pins(self):
        raw_scenario = SCENARIO_V3_PATH.read_bytes()
        self.assertEqual(len(raw_scenario), PINNED_SCENARIO_V3_BYTES)
        self.assertEqual(sha256_bytes(raw_scenario), PINNED_SCENARIO_V3_SHA256)

        scenario, digest = load_scenario(SCENARIO_V3_PATH)
        self.assertEqual(digest, PINNED_SCENARIO_V3_SHA256)
        self.assertEqual(scenario["schema"], "settlement-operations-scenario/1")
        self.assertEqual(scenario["scenario_id"], "settlement-003")
        self.assertEqual(len(scenario["sites"]), 9)
        self.assertIn("open-construction-equipment", scenario["contributing_repos"])

        vendored_validator_path = Path(settlement_operations.__file__).resolve()
        self.assertEqual(
            sha256_bytes(vendored_validator_path.read_bytes()),
            PINNED_VENDORED_VALIDATOR_SHA256,
        )

    def test_implement_matrix_reemit_byte_equality_and_sha256_pin(self):
        matrix_a = build_implement_matrix(REPO_ROOT, scenario_path=SCENARIO_V3_PATH)
        matrix_b = build_implement_matrix(REPO_ROOT, scenario_path=SCENARIO_V3_PATH)
        bytes_a = canonical_json_bytes(matrix_a)
        self.assertEqual(bytes_a, canonical_json_bytes(matrix_b))

        committed = IMPLEMENT_MATRIX_PATH.read_bytes()
        self.assertEqual(committed, bytes_a)
        self.assertEqual(len(committed), PINNED_IMPLEMENT_MATRIX_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_IMPLEMENT_MATRIX_SHA256)

    def test_emit_settlement_003_reemit_byte_equality_and_sha256_pin(self):
        matrix_a, contrib_a = build_settlement_003_contribution(REPO_ROOT, scenario_path=SCENARIO_V3_PATH)
        matrix_b, contrib_b = build_settlement_003_contribution(REPO_ROOT, scenario_path=SCENARIO_V3_PATH)
        self.assertEqual(canonical_json_bytes(matrix_a), canonical_json_bytes(matrix_b))
        self.assertEqual(canonical_json_bytes(contrib_a), canonical_json_bytes(contrib_b))

        committed = OPERATIONS_CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(committed, canonical_json_bytes(contrib_a))
        self.assertEqual(len(committed), PINNED_OPERATIONS_CONTRIBUTION_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_OPERATIONS_CONTRIBUTION_SHA256)

    def test_validate_contribution_with_repo_root_and_mutation_rejection(self):
        scenario, scenario_sha = load_scenario(SCENARIO_V3_PATH)
        committed = json.loads(OPERATIONS_CONTRIBUTION_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            validate_contribution(committed, scenario, scenario_sha, repo_root=REPO_ROOT),
            [],
        )

        # Missing source_ref must fail when repo_root is provided
        bad_ref = copy.deepcopy(committed)
        bad_ref["tasks"][0]["source_ref"] = "examples/settlement-003/does-not-exist.json"
        ref_errors = validate_contribution(bad_ref, scenario, scenario_sha, repo_root=REPO_ROOT)
        self.assertTrue(any("does not exist" in err for err in ref_errors), ref_errors)

        # Empty longevity_note with empty longevity_links must fail
        empty_note = copy.deepcopy(committed)
        empty_note["longevity_note"] = ""
        note_errors = validate_contribution(empty_note, scenario, scenario_sha, repo_root=REPO_ROOT)
        self.assertTrue(any("longevity_note" in err for err in note_errors), note_errors)

        # Scenario SHA mismatch must fail
        bad_sha = copy.deepcopy(committed)
        bad_sha["scenario_sha256"] = "0" * 64
        sha_errors = validate_contribution(bad_sha, scenario, scenario_sha, repo_root=REPO_ROOT)
        self.assertTrue(any("scenario_sha256 mismatch" in err for err in sha_errors), sha_errors)

    def test_implement_matrix_mapping_coverage_wbs_links_and_r0_invariants(self):
        scenario, scenario_sha = load_scenario(SCENARIO_V3_PATH)
        matrix = json.loads(IMPLEMENT_MATRIX_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            validate_implement_matrix(matrix, scenario, scenario_sha, repo_root=REPO_ROOT),
            [],
        )
        self.assertEqual(matrix["schema"], IMPLEMENT_MATRIX_SCHEMA)
        self.assertEqual(matrix["generated_by"], IMPLEMENT_MATRIX_GENERATED_BY)
        self.assertEqual(matrix["readiness"], "R0")
        self.assertEqual(matrix["sustainability"], "not_assessed")
        self.assertEqual(matrix["lifecycle_gates_status"], "G0-G7 not_met")
        self.assertIs(matrix["simulation_only"], True)
        self.assertIs(matrix["fabricationRelease"], False)
        self.assertIs(matrix["constructionAuthorized"], False)
        self.assertIs(matrix["constructionBlocked"], True)
        self.assertIs(matrix["nonHabitable"], True)

        # All 7 CTL-01 concept attachments defined at R0
        attachment_ids = {item["attachment_id"] for item in matrix["attachments"]}
        self.assertEqual(attachment_ids, set(CTL01_ATTACHMENTS))
        for item in matrix["attachments"]:
            self.assertEqual(item["readiness"], "R0")

        # Farm task mappings cover all 7 attachments and all 6 rural-Florida farm tasks
        farm_rows = matrix["farm_task_mappings"]
        self.assertEqual({r["attachment_id"] for r in farm_rows}, set(CTL01_ATTACHMENTS))
        self.assertEqual({r["farm_task_id"] for r in farm_rows}, set(RURAL_FLORIDA_FARM_TASKS))
        farm_hours = Decimal("0")
        for row in farm_rows:
            self.assertEqual(row["site_id"], "earth-surface-rural-florida")
            self.assertEqual(row["readiness"], "R0")
            duty = parse_nonneg_decimal_str(row["duty_hours_per_week"])
            power = parse_nonneg_decimal_str(row["assumed_power_draw_kw"])
            energy = parse_nonneg_decimal_str(row["modeled_energy_kwh_per_week"])
            self.assertGreater(duty, 0)
            self.assertGreater(power, 0)
            self.assertEqual(fmt_decimal(duty * power), fmt_decimal(energy))
            self.assertTrue((REPO_ROOT / row["source_ref"]).exists())
            farm_hours += duty
        self.assertEqual(fmt_decimal(farm_hours), matrix["summary"]["total_farm_duty_hours_per_week"])
        self.assertEqual(matrix["summary"]["total_farm_duty_hours_per_week"], "24")

        # BUNKER-01 WBS mappings cite real WBS IDs from work-breakdown.csv and cover excavation, backfill, grading
        wbs_by_id = {pkg.package_id: pkg for pkg in load_work_breakdown(WBS_CSV_PATH)}
        bunker_rows = matrix["bunker_wbs_mappings"]
        self.assertEqual({r["attachment_id"] for r in bunker_rows}, set(CTL01_ATTACHMENTS))
        self.assertTrue(REQUIRED_BUNKER_CATEGORIES.issubset({r["wbs_activity_category"] for r in bunker_rows}))
        bunker_hours = Decimal("0")
        for row in bunker_rows:
            self.assertEqual(row["site_id"], "earth-subsurface")
            self.assertEqual(row["readiness"], "R0")
            self.assertIn(row["wbs_id"], wbs_by_id)
            pkg = wbs_by_id[row["wbs_id"]]
            self.assertEqual(row["wbs_name"], pkg.name)
            self.assertEqual(row["wbs_duration_hours"], fmt_decimal(pkg.duration_hours))
            self.assertEqual(row["required_gate_ids"], sorted(pkg.required_gate_ids))
            duty = parse_nonneg_decimal_str(row["duty_hours_per_week"])
            power = parse_nonneg_decimal_str(row["assumed_power_draw_kw"])
            energy = parse_nonneg_decimal_str(row["modeled_energy_kwh_per_week"])
            self.assertGreater(duty, 0)
            self.assertGreater(power, 0)
            self.assertEqual(fmt_decimal(duty * power), fmt_decimal(energy))
            self.assertTrue((REPO_ROOT / row["source_ref"]).exists())
            bunker_hours += duty
        self.assertEqual(fmt_decimal(bunker_hours), matrix["summary"]["total_bunker_wbs_duty_hours_per_week"])
        self.assertEqual(matrix["summary"]["total_bunker_wbs_duty_hours_per_week"], "24")

    def test_operations_contribution_capabilities_tasks_and_sites_invariants(self):
        contrib = json.loads(OPERATIONS_CONTRIBUTION_PATH.read_text(encoding="utf-8"))
        fab_sched = json.loads(FAB_SCHEDULE_PATH.read_text(encoding="utf-8"))
        fab_by_site = {s["site_id"]: s for s in fab_sched["site_schedules"]}

        self.assertEqual(contrib["schema"], CONTRIBUTION_SCHEMA)
        self.assertEqual(contrib["scenario_id"], "settlement-003")
        self.assertEqual(contrib["scenario_sha256"], PINNED_SCENARIO_V3_SHA256)
        self.assertEqual(contrib["repo"], "open-construction-equipment")
        self.assertEqual(contrib["zone_id"], "fabrication-yard")
        self.assertEqual(contrib["generated_by"], OPERATIONS_CONTRIBUTION_GENERATED_BY)
        self.assertEqual(contrib["longevity_links"], [])
        self.assertTrue(contrib["longevity_note"].strip())

        caps_by_class: dict[str, list[dict]] = {}
        for cap in contrib["capabilities"]:
            self.assertTrue(cap["capability_id"].startswith("open-construction-equipment:"))
            self.assertEqual(cap["readiness"], "R0")
            self.assertEqual(cap["max_safety_class"], "S2_human_in_loop")
            self.assertTrue((REPO_ROOT / cap["source_ref"]).exists())
            caps_by_class.setdefault(cap["performer_class"], []).append(cap)

        # construction_equipment strictly Earth/Florida operational sites only (no Moon/Mars)
        self.assertEqual(len(caps_by_class["construction_equipment"]), 1)
        eq = caps_by_class["construction_equipment"][0]
        self.assertEqual(eq["skills"], list(CONSTRUCTION_EQUIPMENT_SKILLS))
        self.assertEqual(eq["site_ids"], list(EARTH_OPERATIONAL_SITES))
        self.assertNotIn("moon-subsurface", eq["site_ids"])
        self.assertNotIn("mars-subsurface", eq["site_ids"])
        self.assertNotIn("deep-space-ship", eq["site_ids"])
        self.assertEqual(eq["hours_per_week"], "24")
        self.assertEqual(eq["source_ref"], "examples/settlement-003/implement-matrix.json")

        # fabrication_bay derived from settlement-002/fab-schedule.json across active sites + rural-Florida
        fab_caps = caps_by_class["fabrication_bay"]
        fab_site_hours: dict[str, str] = {}
        for cap in fab_caps:
            self.assertEqual(cap["skills"], list(FABRICATION_BAY_SKILLS))
            self.assertEqual(cap["status"], "derived")
            self.assertEqual(cap["source_ref"], "examples/settlement-002/fab-schedule.json")
            for sid in cap["site_ids"]:
                self.assertNotIn(sid, fab_site_hours, f"duplicate fabrication_bay site {sid}")
                fab_site_hours[sid] = cap["hours_per_week"]

        expected_fab_sites = set(EXPECTED_FAB_SCHEDULE_ACTIVE_SITES) | {"earth-surface-rural-florida"}
        self.assertEqual(set(fab_site_hours.keys()), expected_fab_sites)
        self.assertNotIn("satellite-platform", fab_site_hours)
        self.assertNotIn("deep-space-ship", fab_site_hours)
        for sid in EXPECTED_FAB_SCHEDULE_ACTIVE_SITES:
            expected_weekly = fmt_decimal(
                Decimal(str(fab_by_site[sid]["totals"]["total_workshop_hours_per_day"])) * Decimal(7)
            )
            self.assertEqual(fab_site_hours[sid], expected_weekly, sid)
        self.assertEqual(fab_site_hours["earth-surface-rural-florida"], fab_site_hours["earth-subsurface"])

        # Maintenance tasks: machine_maintenance, S2_human_in_loop, Earth/Florida, empty longevity_hallmarks
        self.assertEqual(len(contrib["tasks"]), 3)
        for task in contrib["tasks"]:
            self.assertTrue(task["task_id"].startswith("open-construction-equipment:"))
            self.assertEqual(task["zone_id"], "fabrication-yard")
            self.assertEqual(task["required_skills"], ["machine_maintenance"])
            self.assertEqual(task["safety_class"], "S2_human_in_loop")
            self.assertEqual(task["site_ids"], list(EARTH_OPERATIONAL_SITES))
            self.assertEqual(task["longevity_hallmarks"], [])
            self.assertTrue((REPO_ROOT / task["source_ref"]).exists())

        gates_joined = " ".join(contrib["gates"])
        for token in ("BG-001..015", "UNRESOLVED", "G0-G7", "not_met", "R0", "not_assessed", "deep-space-ship"):
            self.assertIn(token, gates_joined)

    def test_resolved_bg_gate_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root_copy = Path(directory)
            for name in ("configs", "examples", "hardware", "maintenance", "projects", "schemas"):
                shutil.copytree(REPO_ROOT / name, root_copy / name)
            gates_path = root_copy / "projects/bunker01/construction/quality-gates.csv"
            with gates_path.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            rows[0]["status"] = "APPROVED"
            with gates_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            scen = root_copy / "examples/settlement-003/scenario.json"
            with self.assertRaises(ConfigError):
                build_implement_matrix(root_copy, scenario_path=scen)
            with self.assertRaises(ConfigError):
                build_settlement_003_contribution(root_copy, scenario_path=scen)

    def test_symlink_output_paths_rejected(self):
        matrix, contrib = build_settlement_003_contribution(REPO_ROOT, scenario_path=SCENARIO_V3_PATH)
        with tempfile.TemporaryDirectory() as directory:
            real_target = Path(directory) / "real.json"
            real_target.write_text("{}", encoding="utf-8")
            link_path = Path(directory) / "link.json"
            os.symlink(real_target, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_implement_matrix(matrix, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_operations_contribution(contrib, link_path)

    def test_cli_implement_matrix_and_emit_settlement_003_deterministic(self):
        help_proc = _run_cli("--help")
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertIn("implement-matrix", help_proc.stdout)
        self.assertIn("emit-settlement-003", help_proc.stdout)

        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            matrix_out = tmp / "implement-matrix.json"
            proc_m = _run_cli("implement-matrix", "--scenario", SCENARIO_V3_PATH, "--out", matrix_out, "--json")
            self.assertEqual(proc_m.returncode, 0, proc_m.stderr)
            self.assertEqual(matrix_out.read_bytes(), IMPLEMENT_MATRIX_PATH.read_bytes())
            self.assertEqual(proc_m.stdout.encode("utf-8"), IMPLEMENT_MATRIX_PATH.read_bytes())

            contrib_out = tmp / "operations-contribution.json"
            matrix_side = tmp / "matrix-side.json"
            proc_c = _run_cli(
                "emit-settlement-003",
                "--scenario", SCENARIO_V3_PATH,
                "--out", contrib_out,
                "--implement-matrix-out", matrix_side,
                "--json",
            )
            self.assertEqual(proc_c.returncode, 0, proc_c.stderr)
            self.assertEqual(contrib_out.read_bytes(), OPERATIONS_CONTRIBUTION_PATH.read_bytes())
            self.assertEqual(matrix_side.read_bytes(), IMPLEMENT_MATRIX_PATH.read_bytes())
            self.assertEqual(proc_c.stdout.encode("utf-8"), OPERATIONS_CONTRIBUTION_PATH.read_bytes())

            out_dir = tmp / "dir-run"
            proc_d = _run_cli("emit-settlement-003", "--output-dir", out_dir, "--json")
            self.assertEqual(proc_d.returncode, 0, proc_d.stderr)
            self.assertEqual((out_dir / "result.json").read_bytes(), OPERATIONS_CONTRIBUTION_PATH.read_bytes())
            self.assertEqual((out_dir / "implement-matrix.json").read_bytes(), IMPLEMENT_MATRIX_PATH.read_bytes())

    def test_docs_provenance_validation_and_packaging_boundary(self):
        for rel in (
            "README.md",
            "docs/settlement-003.md",
            "examples/settlement-003/implement-matrix.json",
            "examples/settlement-003/operations-contribution.json",
        ):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            self.assertFalse(_false_owner_attribution(path.read_text(encoding="utf-8")), rel)

        report = validate_repository(REPO_ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["implementMatrixChecked"], 1)
        self.assertEqual(report["settlementOperationsChecked"], 1)

        with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)
        data_files = project["tool"]["setuptools"]["data-files"]
        self.assertEqual(
            data_files["share/open-construction-equipment/examples/settlement-003"],
            [
                "examples/settlement-003/scenario.json",
                "examples/settlement-003/implement-matrix.json",
                "examples/settlement-003/operations-contribution.json",
            ],
        )
        for patterns in data_files.values():
            for pattern in patterns:
                self.assertFalse(pattern.endswith(".scad"), f".scad must stay out of wheel: {pattern}")

    @unittest.skipUnless(HUB_VALIDATOR_PATH.is_file(), f"sibling hub validator absent at {HUB_VALIDATOR_PATH}")
    def test_hub_validator_accepts_committed_contribution(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(HUB_VALIDATOR_PATH),
                "validate-contribution",
                str(OPERATIONS_CONTRIBUTION_PATH),
                "--scenario",
                str(SCENARIO_V3_PATH),
                "--repo-root",
                str(REPO_ROOT),
            ],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("OK:", result.stdout)


if __name__ == "__main__":
    unittest.main()

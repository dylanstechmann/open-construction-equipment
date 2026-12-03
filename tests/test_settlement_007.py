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

from open_construction_equipment import settlement_007_contract
from open_construction_equipment.config import ConfigError
from open_construction_equipment.settlement_003 import (
    CONSTRUCTION_EQUIPMENT_SKILLS,
    EARTH_OPERATIONAL_SITES,
    EXPECTED_FAB_SCHEDULE_ACTIVE_SITES,
    FABRICATION_BAY_SKILLS,
)
from open_construction_equipment.settlement_004 import DEEP_SPACE_WORKSHOP_SKILLS, ENCLOSED_SITES
from open_construction_equipment.settlement_007 import (
    ACTIVE_DEPENDENCY_REPOS,
    PINNED_SCENARIO_V7_BYTES,
    PINNED_SCENARIO_V7_SHA256,
    PINNED_VENDORED_CONTRACT_V7_BYTES,
    PINNED_VENDORED_CONTRACT_V7_SHA256,
    SETTLEMENT_007_CONTRIBUTION_GENERATED_BY,
    WO_LS_001_RESTORED_WEEKLY_HOURS,
    build_settlement_007_contribution,
    write_settlement_007_contribution,
    write_settlement_007_outputs,
)
from open_construction_equipment.settlement_007_contract import (
    CONTRIBUTION_SCHEMA,
    PRIMARY_TIE_BREAK_MODE,
    RETIRED_REPOS,
    SCENARIO_ID,
    SCENARIO_SCHEMA,
    canonical_json_bytes,
    fmt_decimal,
    load_scenario,
    sha256_bytes,
    validate_contribution,
)
from open_construction_equipment.validation import (
    _false_owner_attribution,
    repository_root,
    validate_repository,
)

REPO_ROOT = repository_root()
SCENARIO_V7_PATH = REPO_ROOT / "examples/settlement-007/scenario.json"
OPERATIONS_V7_CONTRIBUTION_PATH = REPO_ROOT / "examples/settlement-007/operations-contribution.json"
FAB_SCHEDULE_PATH = REPO_ROOT / "examples/settlement-002/fab-schedule.json"

HUB_VALIDATOR_V7_PATH = REPO_ROOT.parent / "habitat-resource-sandbox/settlement_007_contract.py"
HUB_SCENARIO_V7_PATH = REPO_ROOT.parent / "habitat-resource-sandbox/examples/settlement-007/scenario.json"

PINNED_OPERATIONS_V7_BYTES = 12745
PINNED_OPERATIONS_V7_SHA256 = "5bcb5791207367aaf151ea15a8ef72f1a685d26785a655018c4363a63f0821d9"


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


class Settlement007Tests(unittest.TestCase):
    def test_vendored_scenario_and_contract_sha256_pins(self):
        raw_scenario = SCENARIO_V7_PATH.read_bytes()
        self.assertEqual(len(raw_scenario), PINNED_SCENARIO_V7_BYTES)
        self.assertEqual(sha256_bytes(raw_scenario), PINNED_SCENARIO_V7_SHA256)

        scenario, digest = load_scenario(SCENARIO_V7_PATH)
        self.assertEqual(digest, PINNED_SCENARIO_V7_SHA256)
        self.assertEqual(scenario["schema"], SCENARIO_SCHEMA)
        self.assertEqual(scenario["scenario_id"], SCENARIO_ID)
        self.assertEqual(scenario["primary_tie_break_mode"], PRIMARY_TIE_BREAK_MODE)
        self.assertEqual(len(scenario["sites"]), 9)
        self.assertEqual(len(scenario["zones"]), 10)
        self.assertEqual(len(scenario["contributing_repos"]), 14)
        self.assertEqual(len(scenario["retired_repos"]), 6)
        self.assertIn("open-construction-equipment", scenario["contributing_repos"])
        self.assertNotIn("open-perfusion-rig", scenario["contributing_repos"])
        self.assertIn("open-perfusion-rig", {r["repo"] for r in scenario["retired_repos"]})

        ds_site = next(s for s in scenario["sites"] if s["site_id"] == "deep-space-ship")
        self.assertEqual(ds_site["tier"], "comparative_transit_ledger")

        vendored_contract_path = Path(settlement_007_contract.__file__).resolve()
        raw_contract = vendored_contract_path.read_bytes()
        self.assertEqual(len(raw_contract), PINNED_VENDORED_CONTRACT_V7_BYTES)
        self.assertEqual(sha256_bytes(raw_contract), PINNED_VENDORED_CONTRACT_V7_SHA256)

    def test_emit_settlement_007_reemit_byte_equality_and_sha256_pin(self):
        contrib_a = build_settlement_007_contribution(REPO_ROOT, scenario_path=SCENARIO_V7_PATH)
        contrib_b = build_settlement_007_contribution(REPO_ROOT, scenario_path=SCENARIO_V7_PATH)
        bytes_a = canonical_json_bytes(contrib_a)
        self.assertEqual(bytes_a, canonical_json_bytes(contrib_b))

        committed = OPERATIONS_V7_CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(committed, bytes_a)
        self.assertEqual(len(committed), PINNED_OPERATIONS_V7_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_OPERATIONS_V7_SHA256)

    def test_validate_contribution_with_repo_root_and_mutation_rejection(self):
        scenario, scenario_sha = load_scenario(SCENARIO_V7_PATH)
        committed = json.loads(OPERATIONS_V7_CONTRIBUTION_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            validate_contribution(
                committed, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
            ),
            [],
        )

        # Missing source_ref must fail when repo_root is provided.
        bad_ref = copy.deepcopy(committed)
        bad_ref["tasks"][0]["source_ref"] = "examples/settlement-007/missing-file.json"
        ref_errors = validate_contribution(
            bad_ref, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(any("does not exist" in err for err in ref_errors), ref_errors)

        # Empty longevity_note with empty longevity_links must fail.
        empty_note = copy.deepcopy(committed)
        empty_note["longevity_note"] = ""
        note_errors = validate_contribution(
            empty_note, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(any("longevity_note" in err for err in note_errors), note_errors)

        # Scenario SHA mismatch must fail.
        bad_sha = copy.deepcopy(committed)
        bad_sha["scenario_sha256"] = "0" * 64
        sha_errors = validate_contribution(
            bad_sha, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(any("scenario_sha256 mismatch" in err for err in sha_errors), sha_errors)

        # Retired repo dependency injection must fail strictly under settlement-007 contract.
        bad_dep = copy.deepcopy(committed)
        bad_dep["dependencies"].append(
            {"on_repo": "open-perfusion-rig", "reason": "Retired perfusion rig should be rejected."}
        )
        dep_errors = validate_contribution(
            bad_dep, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(
            any("retired" in err and "open-perfusion-rig" in err for err in dep_errors),
            dep_errors,
        )

        # Host /workspace/ path leakage must fail strictly under settlement-007 contract.
        bad_ws = copy.deepcopy(committed)
        bad_ws["longevity_note"] = "leaked /" + "workspace/ path"
        ws_errors = validate_contribution(
            bad_ws, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(any("host '/workspace/' path" in err for err in ws_errors), ws_errors)

    def test_capabilities_tasks_active_dependencies_and_retired_repo_exclusion(self):
        raw_text = OPERATIONS_V7_CONTRIBUTION_PATH.read_text(encoding="utf-8")
        contrib = json.loads(raw_text)
        fab_sched = json.loads(FAB_SCHEDULE_PATH.read_text(encoding="utf-8"))
        fab_by_site = {s["site_id"]: s for s in fab_sched["site_schedules"]}

        self.assertEqual(contrib["schema"], CONTRIBUTION_SCHEMA)
        self.assertEqual(contrib["scenario_id"], SCENARIO_ID)
        self.assertEqual(contrib["scenario_sha256"], PINNED_SCENARIO_V7_SHA256)
        self.assertEqual(contrib["repo"], "open-construction-equipment")
        self.assertEqual(contrib["zone_id"], "fabrication-yard")
        self.assertEqual(contrib["generated_by"], SETTLEMENT_007_CONTRIBUTION_GENERATED_BY)
        self.assertEqual(contrib["longevity_links"], [])
        self.assertTrue(contrib["longevity_note"].strip())

        dep_repos = [dep["on_repo"] for dep in contrib["dependencies"]]
        self.assertEqual(dep_repos, list(ACTIVE_DEPENDENCY_REPOS))
        for retired_repo in RETIRED_REPOS:
            self.assertNotIn(retired_repo, dep_repos)
            self.assertNotIn(retired_repo, raw_text)

        for sid in ENCLOSED_SITES:
            wo_ls_weekly = sum(
                (
                    Decimal(str(slot["duration_hours"])) * Decimal(7)
                    for slot in fab_by_site[sid]["scheduled_slots"]
                    if slot["work_order_id"] == "WO-LS-001"
                ),
                Decimal("0"),
            )
            self.assertEqual(wo_ls_weekly, WO_LS_001_RESTORED_WEEKLY_HOURS, sid)

        caps_by_class: dict[str, list[dict]] = {}
        for cap in contrib["capabilities"]:
            self.assertTrue(cap["capability_id"].startswith("open-construction-equipment:"))
            self.assertEqual(cap["readiness"], "R0")
            self.assertEqual(cap["max_safety_class"], "S2_human_in_loop")
            self.assertTrue((REPO_ROOT / cap["source_ref"]).exists())
            caps_by_class.setdefault(cap["performer_class"], []).append(cap)

        self.assertEqual(len(caps_by_class["construction_equipment"]), 1)
        eq = caps_by_class["construction_equipment"][0]
        self.assertEqual(eq["skills"], list(CONSTRUCTION_EQUIPMENT_SKILLS))
        self.assertEqual(eq["site_ids"], list(EARTH_OPERATIONAL_SITES))
        for excluded in ("moon-subsurface", "mars-subsurface", "deep-space-ship"):
            self.assertNotIn(excluded, eq["site_ids"])
        self.assertEqual(eq["hours_per_week"], "24")

        fab_caps = caps_by_class["fabrication_bay"]
        self.assertEqual(len(fab_caps), 5)
        fab_site_hours: dict[str, str] = {}
        for cap in fab_caps:
            if cap["capability_id"] == "open-construction-equipment:fabrication-bay-deep-space-ship":
                self.assertEqual(cap["site_ids"], ["deep-space-ship"])
                self.assertEqual(cap["skills"], list(DEEP_SPACE_WORKSHOP_SKILLS))
                self.assertNotIn("machining_welding", cap["skills"])
                self.assertEqual(cap["hours_per_week"], "14")
                self.assertEqual(cap["status"], "declared_assumption")
            else:
                self.assertEqual(cap["skills"], list(FABRICATION_BAY_SKILLS))
                self.assertEqual(cap["status"], "derived")
            for sid in cap["site_ids"]:
                self.assertNotIn(sid, fab_site_hours)
                fab_site_hours[sid] = cap["hours_per_week"]

        expected_fab_sites = set(EXPECTED_FAB_SCHEDULE_ACTIVE_SITES) | {
            "earth-surface-rural-florida",
            "deep-space-ship",
        }
        self.assertEqual(set(fab_site_hours.keys()), expected_fab_sites)
        self.assertNotIn("satellite-platform", fab_site_hours)
        for sid in EXPECTED_FAB_SCHEDULE_ACTIVE_SITES:
            expected_weekly = fmt_decimal(
                Decimal(str(fab_by_site[sid]["totals"]["total_workshop_hours_per_day"])) * Decimal(7)
            )
            self.assertEqual(fab_site_hours[sid], expected_weekly, sid)

        self.assertEqual(len(contrib["tasks"]), 4)
        for task in contrib["tasks"]:
            self.assertTrue(task["task_id"].startswith("open-construction-equipment:"))
            self.assertEqual(task["zone_id"], "fabrication-yard")
            self.assertEqual(task["required_skills"], ["machine_maintenance"])
            self.assertEqual(task["safety_class"], "S2_human_in_loop")
            self.assertEqual(task["longevity_hallmarks"], [])
            self.assertTrue((REPO_ROOT / task["source_ref"]).exists())

        gates_joined = " ".join(contrib["gates"])
        for token in (
            "BG-001..015",
            "UNRESOLVED",
            "G0-G7",
            "not_met",
            "R0",
            "not_assessed",
            "deep-space-ship",
            "physical_flight_ready=false",
            "habitability_assessed=false",
            PRIMARY_TIE_BREAK_MODE,
        ):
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
            scen = root_copy / "examples/settlement-007/scenario.json"
            with self.assertRaises(ConfigError):
                build_settlement_007_contribution(root_copy, scenario_path=scen)

    def test_symlink_output_paths_rejected(self):
        contrib = build_settlement_007_contribution(REPO_ROOT, scenario_path=SCENARIO_V7_PATH)
        with tempfile.TemporaryDirectory() as directory:
            real_target = Path(directory) / "real.json"
            real_target.write_text("{}", encoding="utf-8")
            link_path = Path(directory) / "link.json"
            os.symlink(real_target, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_settlement_007_contribution(contrib, link_path)
            link_dir = Path(directory) / "link-dir"
            real_dir = Path(directory) / "real-dir"
            real_dir.mkdir()
            os.symlink(real_dir, link_dir)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_settlement_007_outputs(contrib, link_dir)

    def test_cli_emit_settlement_007_deterministic_and_module_check(self):
        help_proc = _run_cli("--help")
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertIn("emit-settlement-007", help_proc.stdout)

        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            contrib_out = tmp / "operations-contribution.json"
            proc_c = _run_cli(
                "emit-settlement-007",
                "--scenario", SCENARIO_V7_PATH,
                "--out", contrib_out,
                "--json",
            )
            self.assertEqual(proc_c.returncode, 0, proc_c.stderr)
            self.assertEqual(contrib_out.read_bytes(), OPERATIONS_V7_CONTRIBUTION_PATH.read_bytes())
            self.assertEqual(proc_c.stdout.encode("utf-8"), OPERATIONS_V7_CONTRIBUTION_PATH.read_bytes())

            out_dir = tmp / "dir-run"
            proc_d = _run_cli("emit-settlement-007", "--output-dir", out_dir, "--json")
            self.assertEqual(proc_d.returncode, 0, proc_d.stderr)
            self.assertEqual((out_dir / "result.json").read_bytes(), OPERATIONS_V7_CONTRIBUTION_PATH.read_bytes())

        env = os.environ.copy()
        env["PYTHONPATH"] = str(REPO_ROOT / "src")
        chk = subprocess.run(
            [sys.executable, "-B", "-m", "open_construction_equipment.settlement_007", "check"],
            cwd=REPO_ROOT,
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)
        self.assertIn("OK:", chk.stdout)

    def test_docs_provenance_validation_no_host_paths_and_wheel_scad_exclusion(self):
        for rel in (
            "docs/settlement-007.md",
            "examples/settlement-007/scenario.json",
            "examples/settlement-007/operations-contribution.json",
            "src/open_construction_equipment/settlement_007.py",
        ):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            text = path.read_text(encoding="utf-8")
            self.assertFalse(_false_owner_attribution(text), rel)
            self.assertNotIn("/" + "workspace/", text, rel)

        report = validate_repository(REPO_ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["settlement007Checked"], 1)

        with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)
        data_files = project["tool"]["setuptools"]["data-files"]
        self.assertEqual(
            data_files["share/open-construction-equipment/examples/settlement-007"],
            [
                "examples/settlement-007/scenario.json",
                "examples/settlement-007/operations-contribution.json",
                "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json",
            ],
        )
        self.assertEqual(
            data_files["share/open-construction-equipment/examples/settlement-007/hub"],
            [
                "examples/settlement-007/hub/task-assignments.csv",
                "examples/settlement-007/hub/site-summary.csv",
                "examples/settlement-007/hub/counterfactual-cap-inc.csv",
                "examples/settlement-007/hub/energy-thermal-overlay.csv",
            ],
        )
        for patterns in data_files.values():
            for pattern in patterns:
                self.assertFalse(pattern.endswith(".scad"), f".scad must stay out of wheel: {pattern}")
        self.assertEqual(list((REPO_ROOT / "src").rglob("*.scad")), [])

    @unittest.skipUnless(HUB_VALIDATOR_V7_PATH.is_file(), f"sibling hub validator absent at {HUB_VALIDATOR_V7_PATH}")
    def test_hub_validator_accepts_committed_contribution_and_vendored_files_match(self):
        self.assertEqual(SCENARIO_V7_PATH.read_bytes(), HUB_SCENARIO_V7_PATH.read_bytes())
        vendored_contract_path = Path(settlement_007_contract.__file__).resolve()
        self.assertEqual(vendored_contract_path.read_bytes(), HUB_VALIDATOR_V7_PATH.read_bytes())

        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(HUB_VALIDATOR_V7_PATH),
                "validate-contribution",
                str(OPERATIONS_V7_CONTRIBUTION_PATH),
                "--scenario",
                str(SCENARIO_V7_PATH),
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

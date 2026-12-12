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
from unittest import mock

from open_construction_equipment.cap_inc_fab_plan_v2 import (
    ACTIVE_CAP_INC_IDS,
    CAP_INC_FAB_PLAN_V2_GENERATED_BY,
    CAP_INC_FAB_PLAN_V2_SCHEMA,
    CAP_INC_FAB_PLAN_V2_SCHEMA_VERSION,
    PINNED_DRONE_SPARES_COUPLING_V2_BYTES,
    PINNED_DRONE_SPARES_COUPLING_V2_SHA256,
    PINNED_PHASE3_ALLOCATION_JSON_BYTES,
    PINNED_PHASE3_ALLOCATION_JSON_SHA256,
    PINNED_PHASE3_TASK_ASSIGNMENTS_BYTES,
    PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256,
    PINNED_SCENARIO_V5_SHA256,
    RETIRED_CAP_INC_IDS,
    build_cap_inc_fab_plan_v2,
    canonical_json_bytes,
    validate_cap_inc_fab_plan_v2,
    write_cap_inc_fab_plan_v2,
    write_cap_inc_fab_plan_v2_outputs,
)
from open_construction_equipment.config import ConfigError
from open_construction_equipment.settlement_004 import ATMOSPHERIC_DRONE_SITES, ENCLOSED_SITES
from open_construction_equipment.settlement_005_contract import load_scenario, sha256_bytes
from open_construction_equipment.validation import (
    _false_owner_attribution,
    repository_root,
    validate_repository,
)

REPO_ROOT = repository_root()
SCENARIO_V5_PATH = REPO_ROOT / "examples/settlement-005/scenario.json"
TASK_ASSIGNMENTS_V5_PATH = REPO_ROOT / "examples/settlement-005/allocation/task-assignments.csv"
CAP_INC_V2_PATH = REPO_ROOT / "examples/settlement-005/cap-inc-fab-plan-v2.json"
OPERATIONS_V5_PATH = REPO_ROOT / "examples/settlement-005/operations-contribution.json"

PINNED_CAP_INC_V2_BYTES = 122939
PINNED_CAP_INC_V2_SHA256 = "b2561472eb2fd47e2829f6bef8c8aa00ecee66b0cc97339808e85969bbc0f1d7"
PINNED_OPERATIONS_V5_SHA256 = "c82f918acd44a53269b1984d81b39c0f51bf2ed0caa3143355cedfc03fb8b689"

HUB_TASK_ASSIGNMENTS_PATH = REPO_ROOT.parent / "habitat-resource-sandbox/examples/settlement-005/allocation/task-assignments.csv"
HUB_ALLOCATION_JSON_PATH = REPO_ROOT.parent / "habitat-resource-sandbox/examples/settlement-005/allocation/allocation.json"
DRONE_COUPLING_V2_PATH = REPO_ROOT.parent / "follow-me-drone-agent/examples/settlement-005/spares-fab-coupling-v2.json"

EXPECTED_PHASE3_FAB_BAY_BY_SITE: dict[str, tuple[str, str, str]] = {
    # site_id: (capacity, allocated, remaining)
    "deep-space-ship": ("14", "1.2", "12.8"),
    "earth-subsurface": ("35", "8.948568", "26.051432"),
    "earth-surface-rural-florida": ("35", "15.019618", "19.980382"),
    "earth-underwater": ("29.75", "2.2512", "27.4988"),
    "mars-subsurface": ("40.25", "5.799548", "34.450452"),
    "moon-subsurface": ("42", "5.986927", "36.013073"),
    "orbital-station": ("29.75", "3.814275", "25.935725"),
    "satellite-platform": ("0", "0", "0"),
    "sky-island": ("29.75", "5.132218", "24.617782"),
}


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


class CapIncFabPlanV2Tests(unittest.TestCase):
    def test_vendored_phase3_csv_and_committed_plan_sha256_pins(self):
        raw_csv = TASK_ASSIGNMENTS_V5_PATH.read_bytes()
        self.assertEqual(len(raw_csv), PINNED_PHASE3_TASK_ASSIGNMENTS_BYTES)
        self.assertEqual(sha256_bytes(raw_csv), PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256)

        plan_a = build_cap_inc_fab_plan_v2(
            REPO_ROOT,
            scenario_path=SCENARIO_V5_PATH,
            task_assignments_path=TASK_ASSIGNMENTS_V5_PATH,
        )
        plan_b = build_cap_inc_fab_plan_v2(
            REPO_ROOT,
            scenario_path=SCENARIO_V5_PATH,
            task_assignments_path=TASK_ASSIGNMENTS_V5_PATH,
        )
        bytes_a = canonical_json_bytes(plan_a)
        self.assertEqual(bytes_a, canonical_json_bytes(plan_b))

        committed = CAP_INC_V2_PATH.read_bytes()
        self.assertEqual(committed, bytes_a)
        self.assertEqual(len(committed), PINNED_CAP_INC_V2_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_CAP_INC_V2_SHA256)

        # Phase-2 operations-contribution.json must remain byte-frozen.
        self.assertEqual(sha256_bytes(OPERATIONS_V5_PATH.read_bytes()), PINNED_OPERATIONS_V5_SHA256)

    def test_phase3_fab_bay_baselines_match_all_9_sites_and_respond_dynamically_to_csv(self):
        plan = json.loads(CAP_INC_V2_PATH.read_text(encoding="utf-8"))
        self.assertEqual(plan["schema"], CAP_INC_FAB_PLAN_V2_SCHEMA)
        self.assertEqual(plan["schema_version"], CAP_INC_FAB_PLAN_V2_SCHEMA_VERSION)
        self.assertEqual(plan["scenario_id"], "settlement-005")
        self.assertEqual(plan["scenario_sha256"], PINNED_SCENARIO_V5_SHA256)
        self.assertEqual(plan["generated_by"], CAP_INC_FAB_PLAN_V2_GENERATED_BY)

        p3_tot = plan["portfolio_summary"]["phase3_recurring_fab_bay_study_totals"]
        self.assertEqual(p3_tot["total_allocated_fab_bay_hours_per_week"], "48.152354")
        self.assertEqual(p3_tot["total_capacity_fab_bay_hours_per_week"], "255.5")
        self.assertEqual(p3_tot["total_remaining_fab_bay_hours_per_week"], "207.347646")
        self.assertEqual(p3_tot["source_sha256"], PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256)

        by_site = {row["site_id"]: row for row in plan["site_queues"]}
        self.assertEqual(sorted(by_site.keys()), sorted(EXPECTED_PHASE3_FAB_BAY_BY_SITE.keys()))
        for sid, (exp_cap, exp_alloc, exp_rem) in EXPECTED_PHASE3_FAB_BAY_BY_SITE.items():
            row = by_site[sid]
            self.assertEqual(row["capacity_hours_per_week"]["total_fab_bay_hours"], exp_cap, sid)
            self.assertEqual(row["recurring_weekly_demand_hours"]["total_recurring_fab_bay_hours"], exp_alloc, sid)
            self.assertEqual(row["headroom_hours_per_week"]["remaining_full_site_fab_bay_headroom"], exp_rem, sid)
            self.assertEqual(p3_tot["by_site_allocated_hours_per_week"][sid], exp_alloc, sid)
            self.assertEqual(p3_tot["by_site_remaining_hours_per_week"][sid], exp_rem, sid)

        # Prove recurring demand is genuinely parsed from task-assignments.csv (not hardcoded):
        # perturb one fabrication_bay maintenance row on earth-subsurface by +1 h/wk and confirm propagation.
        with tempfile.TemporaryDirectory() as directory:
            mod_csv = Path(directory) / "task-assignments.csv"
            with TASK_ASSIGNMENTS_V5_PATH.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            mutated = False
            for r in rows:
                if (
                    r["site_id"] == "earth-subsurface"
                    and r["task_id"] == "open-construction-equipment:fabrication-bay-tooling-maintenance"
                ):
                    r["demand_hours"] = "4.5"
                    r["automated_hours"] = "4.5"
                    r["assigned_capabilities"] = "open-construction-equipment:fabrication-bay-earth-terrestrial=4.5"
                    mutated = True
            self.assertTrue(mutated)
            with mod_csv.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

            mod_plan = build_cap_inc_fab_plan_v2(
                REPO_ROOT,
                scenario_path=SCENARIO_V5_PATH,
                task_assignments_path=mod_csv,
            )
            mod_earth = next(q for q in mod_plan["site_queues"] if q["site_id"] == "earth-subsurface")
            self.assertEqual(mod_earth["recurring_weekly_demand_hours"]["total_recurring_fab_bay_hours"], "9.948568")
            self.assertEqual(mod_earth["headroom_hours_per_week"]["remaining_full_site_fab_bay_headroom"], "25.051432")
            self.assertEqual(
                mod_plan["portfolio_summary"]["phase3_recurring_fab_bay_study_totals"][
                    "total_allocated_fab_bay_hours_per_week"
                ],
                "49.152354",
            )

    def test_wo_drn_001_unification_and_commissioning_separation(self):
        plan = json.loads(CAP_INC_V2_PATH.read_text(encoding="utf-8"))
        drone = plan["demand_catalog"]["follow_me_drone_agent_wo_drn_001_unified"]
        self.assertEqual(drone["oce_work_order_id"], "WO-DRN-001")
        self.assertEqual(drone["wo_drn_001_weekly_slot_hours"], "3.5")
        self.assertTrue(drone["double_counting_prevented"])
        self.assertTrue(drone["streams_are_mutually_exclusive_phases"])
        self.assertEqual(drone["cad_readiness"], "R2")
        self.assertEqual(drone["bom_readiness"], "R0")
        self.assertFalse(drone["measured"])
        self.assertTrue(drone["none_is_flight_part"])
        self.assertFalse(drone["r3_printed"])
        self.assertFalse(drone["r4_tested"])
        self.assertFalse(drone["r5_released"])

        rec = drone["recurring_steady_state_schedule"]
        self.assertEqual(rec["combined_weekly_bay_hours_baseline_per_site"], "3.019618")
        self.assertEqual(rec["envelope_headroom_within_wo_drn_001_hours_per_week"], "0.480382")
        self.assertEqual(rec["cad_weekly_bay_hours_baseline"], "0.613368")
        self.assertEqual(rec["bom_weekly_bay_hours_baseline"], "2.40625")
        self.assertEqual(rec["three_site_comparative_sums"]["envelope_hours_per_week"], "9.058854")
        self.assertEqual(rec["three_site_comparative_sums"]["duty_scaled_hours_per_week"], "7.117671")

        duty_by_site = {r["site_id"]: r for r in rec["per_site_duty_scaled_breakdown"]}
        expected_duty = {
            "earth-subsurface": ("3.019618", "0.480382"),
            "earth-surface-rural-florida": ("2.588244", "0.911756"),
            "sky-island": ("1.509809", "1.990191"),
        }
        for sid, (exp_h, exp_hdr) in expected_duty.items():
            self.assertEqual(duty_by_site[sid]["duty_scaled_hours_per_week"], exp_h, sid)
            self.assertEqual(duty_by_site[sid]["duty_scaled_headroom_hours_per_week"], exp_hdr, sid)
            self.assertEqual(duty_by_site[sid]["envelope_hours_per_week"], "3.019618", sid)
            self.assertEqual(duty_by_site[sid]["envelope_headroom_hours_per_week"], "0.480382", sid)

        kit = drone["one_time_cad_commissioning_kit"]
        self.assertEqual(kit["part_count"], 4)
        self.assertEqual(kit["print_only_seconds_per_kit"], 20051)
        self.assertEqual(kit["print_only_hours_per_kit"], "5.569722")
        self.assertEqual(kit["setup_hours_per_job"], "0.25")
        self.assertEqual(kit["setup_jobs_per_kit"], 4)
        self.assertEqual(kit["setup_hours_per_kit"], "1")
        self.assertEqual(kit["setup_inclusive_bay_hours_per_kit"], "6.569722")
        self.assertEqual(kit["dedicated_wo_drn_001_weeks_print_only"], "1.591349")
        self.assertEqual(kit["dedicated_wo_drn_001_weeks_setup_inclusive"], "1.877063")
        self.assertEqual(kit["three_site_comparative_study_sums"]["print_only_hours"], "16.709167")
        self.assertEqual(kit["three_site_comparative_study_sums"]["setup_hours"], "3")
        self.assertEqual(kit["three_site_comparative_study_sums"]["setup_inclusive_bay_hours"], "19.709167")

        # Verify atmospheric vs non-atmospheric site queue treatment
        by_site = {q["site_id"]: q for q in plan["site_queues"]}
        for sid, q in by_site.items():
            if sid in ATMOSPHERIC_DRONE_SITES:
                self.assertEqual(q["recurring_weekly_demand_hours"]["drone_printable_spares_recurring_envelope"], "3.019618")
                self.assertEqual(q["headroom_hours_per_week"]["remaining_wo_drn_001_headroom_envelope"], "0.480382")
                self.assertEqual(q["headroom_hours_per_week"]["remaining_wo_drn_001_headroom_duty_scaled"], expected_duty[sid][1])
                self.assertEqual(q["one_time_build_demand_hours"]["drone_commissioning_kit_print_only_hours"], "5.569722")
                self.assertEqual(q["one_time_build_demand_hours"]["drone_commissioning_kit_setup_hours"], "1")
                self.assertEqual(q["one_time_build_demand_hours"]["drone_commissioning_kit_setup_inclusive_hours"], "6.569722")
                self.assertIsNotNone(q["pre_ops_drone_commissioning_dispatch"])
                self.assertTrue(q["pre_ops_drone_commissioning_dispatch"]["mutually_exclusive_with_steady_state_recurring"])
            else:
                self.assertEqual(q["recurring_weekly_demand_hours"]["drone_printable_spares_recurring_envelope"], "0")
                self.assertEqual(q["one_time_build_demand_hours"]["drone_commissioning_kit_setup_inclusive_hours"], "0")
                self.assertIsNone(q["pre_ops_drone_commissioning_dispatch"])

    def test_retired_perfusion_removed_and_active_4_cap_inc_totals_exact(self):
        plan = json.loads(CAP_INC_V2_PATH.read_text(encoding="utf-8"))

        # Retired open-perfusion-rig removed from active demand_catalog; WO-LS-001 restored to 5.25 h/wk.
        self.assertNotIn("open_perfusion_rig_recurring_slot", plan["demand_catalog"])
        wo_ls_sum = plan["portfolio_summary"]["wo_ls_001_restoration_summary"]
        self.assertEqual(wo_ls_sum["retired_repo"], "open-perfusion-rig")
        self.assertEqual(wo_ls_sum["retired_hours_per_enclosed_site_per_week"], "0.82")
        self.assertEqual(wo_ls_sum["restored_wo_ls_001_hours_per_enclosed_site_per_week"], "5.25")

        by_site = {q["site_id"]: q for q in plan["site_queues"]}
        for sid in ENCLOSED_SITES:
            self.assertEqual(by_site[sid]["headroom_hours_per_week"]["remaining_wo_ls_001_headroom"], "5.25", sid)
            self.assertEqual(by_site[sid]["one_time_build_demand_hours"]["cap_inc_total_hours"], "45", sid)
            self.assertEqual(by_site[sid]["one_time_build_demand_hours"]["cap_inc_additive_hours"], "24", sid)
            self.assertEqual(by_site[sid]["one_time_build_demand_hours"]["cap_inc_machining_hours"], "21", sid)

        self.assertEqual(by_site["earth-surface-rural-florida"]["one_time_build_demand_hours"]["cap_inc_total_hours"], "31")
        self.assertEqual(by_site["deep-space-ship"]["one_time_build_demand_hours"]["cap_inc_total_hours"], "0")
        self.assertEqual(by_site["deep-space-ship"]["one_time_build_demand_hours"]["optional_deep_space_cap_inc_hours"], "45")
        self.assertEqual(by_site["deep-space-ship"]["one_time_build_demand_hours"]["optional_deep_space_cap_inc_additive_hours"], "24")
        self.assertEqual(
            by_site["deep-space-ship"]["one_time_build_demand_hours"]["optional_deep_space_cap_inc_machining_prelaunch_required_hours"],
            "21",
        )
        self.assertEqual(by_site["satellite-platform"]["one_time_build_demand_hours"]["cap_inc_total_hours"], "0")

        # Active 4 CAP-INC increments only; retired CAP-INC-04 and CAP-INC-06 excluded.
        incs = plan["demand_catalog"]["humanoid_cap_inc_increments"]
        self.assertEqual(len(incs), 4)
        self.assertEqual(sorted(i["increment_id"] for i in incs), list(ACTIVE_CAP_INC_IDS))
        self.assertEqual([i["increment_id"] for i in incs], ["CAP-INC-01", "CAP-INC-03", "CAP-INC-02", "CAP-INC-05"])
        for retired_id in RETIRED_CAP_INC_IDS:
            self.assertNotIn(retired_id, [i["increment_id"] for i in incs])

        cap_tot = plan["portfolio_summary"]["cap_inc_one_time_study_totals"]
        self.assertEqual(cap_tot["roadmap_7_site_total_hours"], "301")
        self.assertEqual(cap_tot["roadmap_7_site_additive_hours"], "161")
        self.assertEqual(cap_tot["roadmap_7_site_machining_hours"], "140")
        self.assertEqual(cap_tot["optional_deep_space_ship_hours"], "45")
        self.assertEqual(cap_tot["total_hours_including_optional_deep_space_ship"], "346")
        self.assertEqual(cap_tot["total_additive_hours_including_optional_deep_space_ship"], "185")
        self.assertEqual(cap_tot["total_machining_hours_including_optional_deep_space_ship"], "161")

        # Standing gates explicit
        self.assertEqual(plan["readiness"], "R0")
        self.assertEqual(plan["lifecycle_gates_status"], "G0-G7 not_met")
        self.assertEqual(plan["sustainability"], "not_assessed")
        self.assertTrue(plan["simulation_only"])
        self.assertFalse(plan["fabricationRelease"])
        self.assertFalse(plan["constructionAuthorized"])
        self.assertTrue(plan["constructionBlocked"])
        self.assertTrue(plan["nonHabitable"])
        self.assertFalse(plan["physical_flight_ready"])
        self.assertFalse(plan["habitability_assessed"])
        self.assertIsNone(plan["consumable_mass_kg"])
        self.assertEqual(plan["bunker_human_gates"]["human_gates_total"], 15)
        self.assertEqual(plan["bunker_human_gates"]["human_gates_resolved"], 0)
        self.assertTrue(plan["bunker_human_gates"]["all_human_gates_unresolved"])

    def test_validator_rejects_mutations_and_retired_repo_csv_fails_closed(self):
        scenario, scenario_sha = load_scenario(SCENARIO_V5_PATH)
        plan = json.loads(CAP_INC_V2_PATH.read_text(encoding="utf-8"))
        self.assertEqual(validate_cap_inc_fab_plan_v2(plan, scenario, scenario_sha), [])

        # Injecting retired open-perfusion-rig slot into demand_catalog must fail.
        bad_perf = copy.deepcopy(plan)
        bad_perf["demand_catalog"]["open_perfusion_rig_recurring_slot"] = {"hours_per_site_per_week": "0.82"}
        errs = validate_cap_inc_fab_plan_v2(bad_perf, scenario, scenario_sha)
        self.assertTrue(any("open_perfusion_rig_recurring_slot" in e for e in errs), errs)

        # Flipping G0-G7 or BG gates must fail.
        bad_gate = copy.deepcopy(plan)
        bad_gate["lifecycle_gates_status"] = "G0 met"
        bad_gate["bunker_human_gates"]["human_gates_resolved"] = 1
        gate_errs = validate_cap_inc_fab_plan_v2(bad_gate, scenario, scenario_sha)
        self.assertTrue(any("G0-G7 not_met" in e for e in gate_errs), gate_errs)
        self.assertTrue(any("bunker_human_gates" in e for e in gate_errs), gate_errs)

        # Injecting a retired repo row into task-assignments.csv must fail closed.
        with tempfile.TemporaryDirectory() as directory:
            bad_csv = Path(directory) / "task-assignments.csv"
            with TASK_ASSIGNMENTS_V5_PATH.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            rows.append(
                {
                    "site_id": "earth-subsurface",
                    "task_id": "open-perfusion-rig:syringe-carriage-print",
                    "repo": "open-perfusion-rig",
                    "zone_id": "bio-lab",
                    "safety_class": "S1_supervised_low_risk",
                    "required_skills": "additive_fabrication",
                    "longevity_hallmarks": "",
                    "demand_hours": "0.82",
                    "automated_hours": "0.82",
                    "crew_hours": "0",
                    "unallocated_hours": "0",
                    "assigned_capabilities": "open-construction-equipment:fabrication-bay-earth-terrestrial=0.82",
                    "assigned_performer_classes": "fabrication_bay",
                }
            )
            with bad_csv.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ConfigError, "retired repository"):
                build_cap_inc_fab_plan_v2(
                    REPO_ROOT,
                    scenario_path=SCENARIO_V5_PATH,
                    task_assignments_path=bad_csv,
                )

    def test_resolved_bg_gate_and_symlink_outputs_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root_copy = Path(directory) / "repo"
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
            with self.assertRaises(ConfigError):
                build_cap_inc_fab_plan_v2(root_copy)

            plan = json.loads(CAP_INC_V2_PATH.read_text(encoding="utf-8"))
            real_file = Path(directory) / "real.json"
            real_file.write_text("{}", encoding="utf-8")
            link_file = Path(directory) / "link.json"
            os.symlink(real_file, link_file)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_cap_inc_fab_plan_v2(plan, link_file)

            real_dir = Path(directory) / "real-dir"
            real_dir.mkdir()
            link_dir = Path(directory) / "link-dir"
            os.symlink(real_dir, link_dir)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_cap_inc_fab_plan_v2_outputs(plan, link_dir)

    def test_cli_cap_inc_fab_plan_v2_deterministic(self):
        help_proc = _run_cli("--help")
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertIn("cap-inc-fab-plan-v2", help_proc.stdout)

        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_file = tmp / "cap-inc-fab-plan-v2.json"
            proc_a = _run_cli(
                "cap-inc-fab-plan-v2",
                "--scenario", SCENARIO_V5_PATH,
                "--task-assignments", TASK_ASSIGNMENTS_V5_PATH,
                "--out", out_file,
                "--json",
            )
            self.assertEqual(proc_a.returncode, 0, proc_a.stderr)
            self.assertEqual(out_file.read_bytes(), CAP_INC_V2_PATH.read_bytes())
            self.assertEqual(proc_a.stdout.encode("utf-8"), CAP_INC_V2_PATH.read_bytes())

            out_dir = tmp / "dir-run"
            proc_b = _run_cli("cap-inc-fab-plan-v2", "--output-dir", out_dir, "--json")
            self.assertEqual(proc_b.returncode, 0, proc_b.stderr)
            self.assertEqual((out_dir / "result.json").read_bytes(), CAP_INC_V2_PATH.read_bytes())

    def test_docs_provenance_wheel_data_files_and_simulated_package_resources_mode(self):
        for rel in (
            "README.md",
            "docs/settlement-005.md",
            "docs/settlement-005-cap-inc-fab-plan.md",
            "examples/settlement-005/cap-inc-fab-plan-v2.json",
            "examples/settlement-005/allocation/task-assignments.csv",
            "src/open_construction_equipment/cap_inc_fab_plan_v2.py",
        ):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            text = path.read_text(encoding="utf-8")
            self.assertFalse(_false_owner_attribution(text), rel)
            self.assertNotIn("/" + "workspace/", text, rel)

        # Verify source-repository validation passes and checks v2 plan.
        source_report = validate_repository(REPO_ROOT)
        self.assertEqual(source_report["status"], "passed", source_report["errors"])
        self.assertEqual(source_report["validationScope"], "source-repository")
        self.assertEqual(source_report["capIncFabPlanV2Checked"], 1)
        self.assertEqual(source_report["settlement005Checked"], 1)

        # Verify pyproject.toml data-files includes v2 plan & CSV and ZERO .scad files.
        with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)
        data_files = project["tool"]["setuptools"]["data-files"]
        self.assertIn(
            "examples/settlement-005/cap-inc-fab-plan-v2.json",
            data_files["share/open-construction-equipment/examples/settlement-005"],
        )
        self.assertEqual(
            data_files["share/open-construction-equipment/examples/settlement-005/allocation"],
            ["examples/settlement-005/allocation/task-assignments.csv"],
        )
        for patterns in data_files.values():
            for pattern in patterns:
                self.assertFalse(pattern.endswith(".scad"), f".scad must stay out of wheel: {pattern}")

        # Simulate an isolated installed wheel package-resources directory containing ONLY
        # pyproject.toml [tool.setuptools.data-files] (zero .scad, zero sibling repos).
        with tempfile.TemporaryDirectory() as directory:
            pkg_root = Path(directory) / "share/open-construction-equipment"
            prefix = "share/open-construction-equipment/"
            for target_dir, patterns in data_files.items():
                self.assertTrue(target_dir.startswith(prefix), target_dir)
                rel_dir = target_dir[len(prefix):]
                dest_dir = pkg_root / rel_dir
                dest_dir.mkdir(parents=True, exist_ok=True)
                for pattern in patterns:
                    matched = sorted(REPO_ROOT.glob(pattern))
                    self.assertTrue(matched, f"no files matched data-files pattern {pattern}")
                    for src_file in matched:
                        if not src_file.is_file():
                            continue
                        self.assertFalse(src_file.name.endswith(".scad"))
                        shutil.copy2(src_file, dest_dir / src_file.name)

            self.assertEqual(list(pkg_root.rglob("*.scad")), [])
            with mock.patch("open_construction_equipment.validation.default_data_root", return_value=pkg_root):
                pkg_report = validate_repository(None)
            self.assertEqual(pkg_report["status"], "passed", pkg_report["errors"])
            self.assertEqual(pkg_report["validationScope"], "package-resources")
            self.assertFalse(pkg_report["fullRepositoryValidation"])
            self.assertEqual(pkg_report["capIncFabPlanV2Checked"], 1)
            self.assertEqual(pkg_report["settlement005Checked"], 1)

            # Confirm emitter itself works offline against pkg_root alone.
            pkg_plan = build_cap_inc_fab_plan_v2(pkg_root)
            self.assertEqual(canonical_json_bytes(pkg_plan), CAP_INC_V2_PATH.read_bytes())

    @unittest.skipUnless(
        HUB_TASK_ASSIGNMENTS_PATH.is_file() and HUB_ALLOCATION_JSON_PATH.is_file(),
        "sibling habitat-resource-sandbox Phase-3 allocation artifacts absent",
    )
    def test_sibling_hub_phase3_allocation_verbatim_parity(self):
        self.assertEqual(TASK_ASSIGNMENTS_V5_PATH.read_bytes(), HUB_TASK_ASSIGNMENTS_PATH.read_bytes())
        alloc_raw = HUB_ALLOCATION_JSON_PATH.read_bytes()
        self.assertEqual(len(alloc_raw), PINNED_PHASE3_ALLOCATION_JSON_BYTES)
        self.assertEqual(sha256_bytes(alloc_raw), PINNED_PHASE3_ALLOCATION_JSON_SHA256)

        alloc = json.loads(alloc_raw.decode("utf-8"))
        plan = json.loads(CAP_INC_V2_PATH.read_text(encoding="utf-8"))
        alloc_fab = {
            c["site_id"]: c for c in alloc["capability_utilization"] if c["performer_class"] == "fabrication_bay"
        }
        alloc_sum = {s["site_id"]: s for s in alloc["site_summaries"]}

        for row in plan["site_queues"]:
            sid = row["site_id"]
            rec = row["recurring_weekly_demand_hours"]["total_recurring_fab_bay_hours"]
            rem = row["headroom_hours_per_week"]["remaining_full_site_fab_bay_headroom"]
            cap = row["capacity_hours_per_week"]["total_fab_bay_hours"]
            self.assertEqual(rec, alloc_sum[sid]["hours_by_performer_class"]["fabrication_bay"], sid)
            if sid in alloc_fab:
                self.assertEqual(cap, alloc_fab[sid]["initial_hours_per_week"], sid)
                self.assertEqual(rec, alloc_fab[sid]["allocated_hours_per_week"], sid)
                self.assertEqual(rem, alloc_fab[sid]["remaining_hours_per_week"], sid)

    @unittest.skipUnless(
        DRONE_COUPLING_V2_PATH.is_file(),
        "sibling follow-me-drone-agent spares-fab-coupling-v2.json absent",
    )
    def test_sibling_drone_spares_coupling_v2_verbatim_parity(self):
        drone_raw = DRONE_COUPLING_V2_PATH.read_bytes()
        self.assertEqual(len(drone_raw), PINNED_DRONE_SPARES_COUPLING_V2_BYTES)
        self.assertEqual(sha256_bytes(drone_raw), PINNED_DRONE_SPARES_COUPLING_V2_SHA256)

        drone_ref = json.loads(drone_raw.decode("utf-8"))
        plan = json.loads(CAP_INC_V2_PATH.read_text(encoding="utf-8"))
        d_uni = plan["demand_catalog"]["follow_me_drone_agent_wo_drn_001_unified"]
        ref_rec = drone_ref["wo_drn_001_reconciliation"]["recurring_steady_state_schedule"]
        ref_kit = drone_ref["wo_drn_001_reconciliation"]["one_time_cad_commissioning_kit"]

        self.assertEqual(
            d_uni["recurring_steady_state_schedule"]["combined_weekly_bay_hours_baseline_per_site"],
            ref_rec["envelope_hours_per_week_per_site"],
        )
        self.assertEqual(
            d_uni["recurring_steady_state_schedule"]["envelope_headroom_within_wo_drn_001_hours_per_week"],
            ref_rec["envelope_headroom_within_wo_drn_001_hours_per_week"],
        )
        self.assertEqual(
            d_uni["one_time_cad_commissioning_kit"]["print_only_hours_per_kit"],
            ref_kit["print_only_hours_per_kit"],
        )
        self.assertEqual(
            d_uni["one_time_cad_commissioning_kit"]["setup_hours_per_kit"],
            ref_kit["setup_hours_per_kit"],
        )
        self.assertEqual(
            d_uni["one_time_cad_commissioning_kit"]["setup_inclusive_bay_hours_per_kit"],
            ref_kit["setup_inclusive_bay_hours_per_kit"],
        )


if __name__ == "__main__":
    unittest.main()

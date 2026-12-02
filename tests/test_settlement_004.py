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

from open_construction_equipment import settlement_004_contract
from open_construction_equipment.config import ConfigError
from open_construction_equipment.settlement_003 import (
    CONSTRUCTION_EQUIPMENT_SKILLS,
    EARTH_OPERATIONAL_SITES,
    EXPECTED_FAB_SCHEDULE_ACTIVE_SITES,
    FABRICATION_BAY_SKILLS,
)
from open_construction_equipment.settlement_004 import (
    ATMOSPHERIC_DRONE_SITES,
    CAP_INC_FAB_PLAN_GENERATED_BY,
    CAP_INC_FAB_PLAN_SCHEMA,
    DEEP_SPACE_WORKSHOP_SKILLS,
    ENCLOSED_SITES,
    PINNED_DRONE_PARTS_BYTES,
    PINNED_DRONE_PARTS_SHA256,
    PINNED_DRONE_READINESS_BYTES,
    PINNED_DRONE_READINESS_SHA256,
    PINNED_HUMANOID_ROADMAP_BYTES,
    PINNED_HUMANOID_ROADMAP_SHA256,
    PINNED_PERFUSION_READINESS_BYTES,
    PINNED_PERFUSION_READINESS_SHA256,
    PINNED_SCENARIO_V4_BYTES,
    PINNED_SCENARIO_V4_SHA256,
    PINNED_VENDORED_CONTRACT_V4_BYTES,
    PINNED_VENDORED_CONTRACT_V4_SHA256,
    SETTLEMENT_004_CONTRIBUTION_GENERATED_BY,
    build_cap_inc_fab_plan,
    build_settlement_004_contribution,
    validate_cap_inc_fab_plan,
    write_cap_inc_fab_plan,
    write_settlement_004_contribution,
)
from open_construction_equipment.settlement_004_contract import (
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
SCENARIO_V4_PATH = REPO_ROOT / "examples/settlement-004/scenario.json"
CAP_INC_FAB_PLAN_PATH = REPO_ROOT / "examples/settlement-004/cap-inc-fab-plan.json"
OPERATIONS_V4_CONTRIBUTION_PATH = REPO_ROOT / "examples/settlement-004/operations-contribution.json"
FAB_SCHEDULE_PATH = REPO_ROOT / "examples/settlement-002/fab-schedule.json"

HUB_VALIDATOR_V4_PATH = REPO_ROOT.parent / "habitat-resource-sandbox/settlement_004_contract.py"
HUB_SCENARIO_V4_PATH = REPO_ROOT.parent / "habitat-resource-sandbox/examples/settlement-004/scenario.json"
HUMANOID_ROADMAP_PATH = REPO_ROOT.parent / "humanoid-robotics/examples/settlement-003/capability-roadmap.json"
PERFUSION_READINESS_PATH = REPO_ROOT.parent / "open-perfusion-rig/fabrication/readiness.json"
DRONE_PARTS_PATH = REPO_ROOT.parent / "follow-me-drone-agent/cad/parts.json"
DRONE_READINESS_PATH = REPO_ROOT.parent / "follow-me-drone-agent/fabrication/readiness.json"

PINNED_CAP_INC_FAB_PLAN_BYTES = 86145
PINNED_CAP_INC_FAB_PLAN_SHA256 = "6704c05aefff4eec239be8771012f593d3ed0c5de483bbde6d7ca71a32af0a40"
PINNED_OPERATIONS_V4_BYTES = 11571
PINNED_OPERATIONS_V4_SHA256 = "44e4be47af7af404096d5ab482e88a8923afd36e6df74f9d6af064a2d1d18388"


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


class Settlement004Tests(unittest.TestCase):
    def test_vendored_scenario_and_contract_sha256_pins(self):
        raw_scenario = SCENARIO_V4_PATH.read_bytes()
        self.assertEqual(len(raw_scenario), PINNED_SCENARIO_V4_BYTES)
        self.assertEqual(sha256_bytes(raw_scenario), PINNED_SCENARIO_V4_SHA256)

        scenario, digest = load_scenario(SCENARIO_V4_PATH)
        self.assertEqual(digest, PINNED_SCENARIO_V4_SHA256)
        self.assertEqual(scenario["schema"], "settlement-operations-scenario/2")
        self.assertEqual(scenario["scenario_id"], "settlement-004")
        self.assertEqual(len(scenario["sites"]), 9)
        self.assertEqual(len(scenario["contributing_repos"]), 20)
        self.assertIn("open-construction-equipment", scenario["contributing_repos"])

        ds_site = next(s for s in scenario["sites"] if s["site_id"] == "deep-space-ship")
        self.assertEqual(ds_site["tier"], "comparative_transit_ledger")

        vendored_contract_path = Path(settlement_004_contract.__file__).resolve()
        raw_contract = vendored_contract_path.read_bytes()
        self.assertEqual(len(raw_contract), PINNED_VENDORED_CONTRACT_V4_BYTES)
        self.assertEqual(sha256_bytes(raw_contract), PINNED_VENDORED_CONTRACT_V4_SHA256)

    def test_cap_inc_fab_plan_reemit_byte_equality_and_sha256_pin(self):
        plan_a = build_cap_inc_fab_plan(REPO_ROOT, scenario_path=SCENARIO_V4_PATH)
        plan_b = build_cap_inc_fab_plan(REPO_ROOT, scenario_path=SCENARIO_V4_PATH)
        bytes_a = canonical_json_bytes(plan_a)
        self.assertEqual(bytes_a, canonical_json_bytes(plan_b))

        committed = CAP_INC_FAB_PLAN_PATH.read_bytes()
        self.assertEqual(committed, bytes_a)
        self.assertEqual(len(committed), PINNED_CAP_INC_FAB_PLAN_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_CAP_INC_FAB_PLAN_SHA256)

    def test_emit_settlement_004_reemit_byte_equality_and_sha256_pin(self):
        plan_a, contrib_a = build_settlement_004_contribution(REPO_ROOT, scenario_path=SCENARIO_V4_PATH)
        plan_b, contrib_b = build_settlement_004_contribution(REPO_ROOT, scenario_path=SCENARIO_V4_PATH)
        self.assertEqual(canonical_json_bytes(plan_a), canonical_json_bytes(plan_b))
        self.assertEqual(canonical_json_bytes(contrib_a), canonical_json_bytes(contrib_b))

        committed = OPERATIONS_V4_CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(committed, canonical_json_bytes(contrib_a))
        self.assertEqual(len(committed), PINNED_OPERATIONS_V4_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_OPERATIONS_V4_SHA256)

    def test_validate_contribution_with_repo_root_and_mutation_rejection(self):
        scenario, scenario_sha = load_scenario(SCENARIO_V4_PATH)
        committed = json.loads(OPERATIONS_V4_CONTRIBUTION_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            validate_contribution(committed, scenario, scenario_sha, repo_root=REPO_ROOT),
            [],
        )

        # Missing source_ref must fail when repo_root is provided
        bad_ref = copy.deepcopy(committed)
        bad_ref["tasks"][0]["source_ref"] = "examples/settlement-004/missing-file.json"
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

    def test_cap_inc_fab_plan_queue_math_conservation_and_boundaries(self):
        scenario, scenario_sha = load_scenario(SCENARIO_V4_PATH)
        plan = json.loads(CAP_INC_FAB_PLAN_PATH.read_text(encoding="utf-8"))
        self.assertEqual(validate_cap_inc_fab_plan(plan, scenario, scenario_sha), [])

        self.assertEqual(plan["schema"], CAP_INC_FAB_PLAN_SCHEMA)
        self.assertEqual(plan["generated_by"], CAP_INC_FAB_PLAN_GENERATED_BY)
        self.assertEqual(plan["readiness"], "R0")
        self.assertEqual(plan["sustainability"], "not_assessed")
        self.assertEqual(plan["lifecycle_gates_status"], "G0-G7 not_met")
        self.assertIs(plan["simulation_only"], True)
        self.assertIs(plan["fabricationRelease"], False)
        self.assertIs(plan["constructionAuthorized"], False)
        self.assertIs(plan["constructionBlocked"], True)
        self.assertIs(plan["nonHabitable"], True)
        self.assertIs(plan["physical_flight_ready"], False)
        self.assertIs(plan["habitability_assessed"], False)
        self.assertIsNone(plan["consumable_mass_kg"])

        # Deep-space compact zero-g workshop allowance invariants
        ds = plan["deep_space_workshop_allowance"]
        self.assertEqual(ds["site_id"], "deep-space-ship")
        self.assertEqual(ds["hours_per_week"], "14")
        self.assertEqual(ds["additive_printing_slot_hours_per_week"], "10.5")
        self.assertEqual(ds["small_bench_maintenance_slot_hours_per_week"], "3.5")
        self.assertEqual(ds["recurring_maintenance_hours_per_week"], "2")
        self.assertEqual(ds["remaining_weekly_headroom_hours"], "12")
        self.assertEqual(ds["allowed_skills"], list(DEEP_SPACE_WORKSHOP_SKILLS))
        self.assertNotIn("machining_welding", ds["allowed_skills"])
        self.assertIn("machining_welding", ds["excluded_skills"])
        self.assertIs(ds["heavy_welding_allowed"], False)
        self.assertIs(ds["earthmoving_allowed"], False)
        self.assertEqual(ds["readiness"], "R0")
        self.assertEqual(ds["status"], "declared_assumption")
        self.assertIs(ds["physical_flight_ready"], False)
        self.assertIs(ds["habitability_assessed"], False)

        # Demand catalog conservation: CAP-INC-01..06 (373 h = 185 additive + 188 machining)
        cap_totals = plan["portfolio_summary"]["cap_inc_one_time_study_totals"]
        self.assertEqual(cap_totals["total_hours"], "373")
        self.assertEqual(cap_totals["additive_fabrication_hours"], "185")
        self.assertEqual(cap_totals["machining_welding_hours"], "188")
        self.assertEqual(cap_totals["software_only_hours"], "0")
        self.assertEqual(cap_totals["enclosed_site_hours_per_site"], "57")
        self.assertEqual(cap_totals["rural_florida_hours"], "31")
        self.assertEqual(
            cap_totals["by_oce_slot_category_hours"],
            {
                "drone_airframe_and_mount_spares": "21",
                "humanoid_wear_parts_and_brackets": "185",
                "hydroponic_and_irrigation_fixtures": "77",
                "none_software_boundary": "0",
                "scrubber_and_pump_brackets": "90",
            },
        )

        # open-perfusion-rig recurring print slot (0.82 h/wk x 6 enclosed sites)
        perf = plan["demand_catalog"]["open_perfusion_rig_recurring_slot"]
        self.assertEqual(perf["part_id"], "syringe_carriage")
        self.assertEqual(perf["hours_per_site_per_week"], "0.82")
        self.assertEqual(perf["study_sum_hours_per_week"], "4.92")
        self.assertEqual(perf["enclosed_site_ids"], list(ENCLOSED_SITES))
        self.assertEqual(perf["readiness"], "R2")
        self.assertIs(perf["measured"], False)
        self.assertIs(perf["sterile_fluid_path"], False)

        # follow-me-drone-agent printable bench/mount kit (4 parts on 3 atmospheric sites)
        drone = plan["demand_catalog"]["follow_me_drone_agent_printable_spares"]
        self.assertEqual(drone["atmospheric_site_ids"], list(ATMOSPHERIC_DRONE_SITES))
        self.assertEqual(drone["oce_slot_category"], "drone_airframe_and_mount_spares")
        self.assertEqual(drone["kit_estimated_seconds"], 20051)
        self.assertEqual(drone["kit_hours_per_atmospheric_site"], "5.569722")
        self.assertEqual(drone["total_kit_hours_across_atmospheric_sites"], "16.709167")
        self.assertEqual(drone["readiness"], "R2")
        self.assertIs(drone["measured"], False)
        self.assertIs(drone["none_is_flight_part"], True)

        # Per-site queue division & dispatch queue continuity verification across all 9 sites
        queues_by_site = {q["site_id"]: q for q in plan["site_queues"]}
        self.assertEqual(len(queues_by_site), 9)
        for site_id, row in queues_by_site.items():
            cap = row["capacity_hours_per_week"]
            rec = row["recurring_weekly_demand_hours"]
            hdr = row["headroom_hours_per_week"]
            ot = row["one_time_build_demand_hours"]
            tl = row["queue_timelines"]

            total_cap = parse_nonneg_decimal_str(cap["total_fab_bay_hours"])
            fab_cap = parse_nonneg_decimal_str(cap["bay_fab_01_hours"])
            maint_cap = parse_nonneg_decimal_str(cap["bay_maint_01_hours"])
            self.assertEqual(fab_cap + maint_cap, total_cap, site_id)

            rem_full = parse_nonneg_decimal_str(hdr["remaining_full_site_fab_bay_headroom"])
            rem_fab = parse_nonneg_decimal_str(hdr["remaining_bay_fab_01_headroom"])
            rem_rob = parse_nonneg_decimal_str(hdr["remaining_wo_rob_001_headroom"])
            cap_inc_h = parse_nonneg_decimal_str(ot["cap_inc_total_hours"])
            drone_h = parse_nonneg_decimal_str(ot["drone_initial_kit_hours"])
            combined_h = parse_nonneg_decimal_str(ot["combined_one_time_hours"])

            self.assertEqual(
                parse_nonneg_decimal_str(ot["cap_inc_additive_hours"])
                + parse_nonneg_decimal_str(ot["cap_inc_machining_hours"]),
                cap_inc_h,
                site_id,
            )
            self.assertEqual(fmt_decimal(cap_inc_h + drone_h), fmt_decimal(combined_h), site_id)

            if cap_inc_h > 0:
                self.assertEqual(tl["cap_inc_weeks_at_full_site_headroom"], fmt_decimal(cap_inc_h / rem_full), site_id)
                self.assertEqual(tl["cap_inc_weeks_at_bay_fab_01_headroom"], fmt_decimal(cap_inc_h / rem_fab), site_id)
                self.assertEqual(tl["cap_inc_weeks_within_wo_rob_001_only"], fmt_decimal(cap_inc_h / rem_rob), site_id)
                # Dedicated parallel makespan is <= serialized WO-ROB-001 bound
                self.assertLessEqual(
                    parse_nonneg_decimal_str(tl["dedicated_slot_parallel_makespan_weeks"]),
                    parse_nonneg_decimal_str(tl["cap_inc_weeks_within_wo_rob_001_only"]),
                    site_id,
                )
                # Dispatch queue end_week matches combined BAY-FAB-01 weeks
                queue = row["ranked_dispatch_queue_bay_fab_01"]
                self.assertTrue(queue, site_id)
                self.assertEqual(queue[0]["start_week_exact"], "0", site_id)
                self.assertEqual(queue[-1]["end_week_exact"], tl["combined_weeks_at_bay_fab_01_headroom"], site_id)
                for idx in range(1, len(queue)):
                    self.assertEqual(queue[idx]["start_week_exact"], queue[idx - 1]["end_week_exact"], site_id)
            else:
                self.assertIsNone(tl["cap_inc_weeks_at_full_site_headroom"], site_id)
                self.assertEqual(row["ranked_dispatch_queue_bay_fab_01"], [], site_id)

        # Spot-check key headline site timelines
        self.assertEqual(queues_by_site["moon-subsurface"]["queue_timelines"]["cap_inc_weeks_within_wo_rob_001_only"], "25.186991")
        self.assertEqual(queues_by_site["moon-subsurface"]["queue_timelines"]["dedicated_slot_parallel_makespan_weeks"], "12.372557")
        self.assertEqual(queues_by_site["earth-subsurface"]["queue_timelines"]["cap_inc_weeks_at_full_site_headroom"], "1.948648")
        self.assertEqual(queues_by_site["earth-surface-rural-florida"]["queue_timelines"]["cap_inc_weeks_at_full_site_headroom"], "1.305263")
        self.assertEqual(queues_by_site["deep-space-ship"]["headroom_hours_per_week"]["remaining_full_site_fab_bay_headroom"], "12")

    def test_operations_contribution_capabilities_tasks_and_deep_space_boundary(self):
        contrib = json.loads(OPERATIONS_V4_CONTRIBUTION_PATH.read_text(encoding="utf-8"))
        fab_sched = json.loads(FAB_SCHEDULE_PATH.read_text(encoding="utf-8"))
        fab_by_site = {s["site_id"]: s for s in fab_sched["site_schedules"]}

        self.assertEqual(contrib["schema"], CONTRIBUTION_SCHEMA)
        self.assertEqual(contrib["scenario_id"], "settlement-004")
        self.assertEqual(contrib["scenario_sha256"], PINNED_SCENARIO_V4_SHA256)
        self.assertEqual(contrib["repo"], "open-construction-equipment")
        self.assertEqual(contrib["zone_id"], "fabrication-yard")
        self.assertEqual(contrib["generated_by"], SETTLEMENT_004_CONTRIBUTION_GENERATED_BY)
        self.assertEqual(contrib["longevity_links"], [])
        self.assertTrue(contrib["longevity_note"].strip())

        caps_by_class: dict[str, list[dict]] = {}
        for cap in contrib["capabilities"]:
            self.assertTrue(cap["capability_id"].startswith("open-construction-equipment:"))
            self.assertEqual(cap["readiness"], "R0")
            self.assertEqual(cap["max_safety_class"], "S2_human_in_loop")
            self.assertTrue((REPO_ROOT / cap["source_ref"]).exists())
            caps_by_class.setdefault(cap["performer_class"], []).append(cap)

        # construction_equipment strictly Earth/Florida operational sites only (no Moon/Mars/deep-space)
        self.assertEqual(len(caps_by_class["construction_equipment"]), 1)
        eq = caps_by_class["construction_equipment"][0]
        self.assertEqual(eq["skills"], list(CONSTRUCTION_EQUIPMENT_SKILLS))
        self.assertEqual(eq["site_ids"], list(EARTH_OPERATIONAL_SITES))
        for excluded in ("moon-subsurface", "mars-subsurface", "deep-space-ship"):
            self.assertNotIn(excluded, eq["site_ids"])
        self.assertEqual(eq["hours_per_week"], "24")

        # fabrication_bay: 4 derived profiles (7 active sites) + 1 compact deep-space-ship allowance
        fab_caps = caps_by_class["fabrication_bay"]
        self.assertEqual(len(fab_caps), 5)
        fab_site_hours: dict[str, str] = {}
        ds_cap = None
        for cap in fab_caps:
            if cap["capability_id"] == "open-construction-equipment:fabrication-bay-deep-space-ship":
                ds_cap = cap
                self.assertEqual(cap["site_ids"], ["deep-space-ship"])
                self.assertEqual(cap["skills"], list(DEEP_SPACE_WORKSHOP_SKILLS))
                self.assertNotIn("machining_welding", cap["skills"])
                self.assertEqual(cap["hours_per_week"], "14")
                self.assertEqual(cap["status"], "declared_assumption")
                self.assertEqual(cap["source_ref"], "examples/settlement-004/cap-inc-fab-plan.json")
            else:
                self.assertEqual(cap["skills"], list(FABRICATION_BAY_SKILLS))
                self.assertEqual(cap["status"], "derived")
                self.assertEqual(cap["source_ref"], "examples/settlement-002/fab-schedule.json")
            for sid in cap["site_ids"]:
                self.assertNotIn(sid, fab_site_hours, f"duplicate fabrication_bay site {sid}")
                fab_site_hours[sid] = cap["hours_per_week"]

        self.assertIsNotNone(ds_cap)
        expected_fab_sites = set(EXPECTED_FAB_SCHEDULE_ACTIVE_SITES) | {"earth-surface-rural-florida", "deep-space-ship"}
        self.assertEqual(set(fab_site_hours.keys()), expected_fab_sites)
        self.assertNotIn("satellite-platform", fab_site_hours)
        for sid in EXPECTED_FAB_SCHEDULE_ACTIVE_SITES:
            expected_weekly = fmt_decimal(
                Decimal(str(fab_by_site[sid]["totals"]["total_workshop_hours_per_day"])) * Decimal(7)
            )
            self.assertEqual(fab_site_hours[sid], expected_weekly, sid)
        self.assertEqual(fab_site_hours["earth-surface-rural-florida"], fab_site_hours["earth-subsurface"])
        self.assertEqual(fab_site_hours["deep-space-ship"], "14")

        # 4 maintenance tasks (3 Earth/Florida + 1 deep-space-ship zero-g printer/spares-bay maintenance)
        self.assertEqual(len(contrib["tasks"]), 4)
        tasks_by_id = {t["task_id"]: t for t in contrib["tasks"]}
        for task in contrib["tasks"]:
            self.assertTrue(task["task_id"].startswith("open-construction-equipment:"))
            self.assertEqual(task["zone_id"], "fabrication-yard")
            self.assertEqual(task["required_skills"], ["machine_maintenance"])
            self.assertEqual(task["safety_class"], "S2_human_in_loop")
            self.assertEqual(task["longevity_hallmarks"], [])
            self.assertTrue((REPO_ROOT / task["source_ref"]).exists())

        ds_task = tasks_by_id["open-construction-equipment:deep-space-workshop-printer-maintenance"]
        self.assertEqual(ds_task["hours_per_week"], "2")
        self.assertEqual(ds_task["site_ids"], ["deep-space-ship"])
        self.assertEqual(ds_task["status"], "declared_assumption")
        self.assertEqual(ds_task["source_ref"], "examples/settlement-004/cap-inc-fab-plan.json")

        gates_joined = " ".join(contrib["gates"])
        for token in (
            "BG-001..015", "UNRESOLVED", "G0-G7", "not_met", "R0",
            "not_assessed", "deep-space-ship", "physical_flight_ready=false", "habitability_assessed=false",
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
            scen = root_copy / "examples/settlement-004/scenario.json"
            with self.assertRaises(ConfigError):
                build_cap_inc_fab_plan(root_copy, scenario_path=scen)
            with self.assertRaises(ConfigError):
                build_settlement_004_contribution(root_copy, scenario_path=scen)

    def test_symlink_output_paths_rejected(self):
        plan, contrib = build_settlement_004_contribution(REPO_ROOT, scenario_path=SCENARIO_V4_PATH)
        with tempfile.TemporaryDirectory() as directory:
            real_target = Path(directory) / "real.json"
            real_target.write_text("{}", encoding="utf-8")
            link_path = Path(directory) / "link.json"
            os.symlink(real_target, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_cap_inc_fab_plan(plan, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_settlement_004_contribution(contrib, link_path)

    def test_cli_cap_inc_fab_plan_and_emit_settlement_004_deterministic(self):
        help_proc = _run_cli("--help")
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertIn("cap-inc-fab-plan", help_proc.stdout)
        self.assertIn("emit-settlement-004", help_proc.stdout)

        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            plan_out = tmp / "cap-inc-fab-plan.json"
            proc_p = _run_cli("cap-inc-fab-plan", "--scenario", SCENARIO_V4_PATH, "--out", plan_out, "--json")
            self.assertEqual(proc_p.returncode, 0, proc_p.stderr)
            self.assertEqual(plan_out.read_bytes(), CAP_INC_FAB_PLAN_PATH.read_bytes())
            self.assertEqual(proc_p.stdout.encode("utf-8"), CAP_INC_FAB_PLAN_PATH.read_bytes())

            contrib_out = tmp / "operations-contribution.json"
            plan_side = tmp / "plan-side.json"
            proc_c = _run_cli(
                "emit-settlement-004",
                "--scenario", SCENARIO_V4_PATH,
                "--out", contrib_out,
                "--cap-inc-fab-plan-out", plan_side,
                "--json",
            )
            self.assertEqual(proc_c.returncode, 0, proc_c.stderr)
            self.assertEqual(contrib_out.read_bytes(), OPERATIONS_V4_CONTRIBUTION_PATH.read_bytes())
            self.assertEqual(plan_side.read_bytes(), CAP_INC_FAB_PLAN_PATH.read_bytes())
            self.assertEqual(proc_c.stdout.encode("utf-8"), OPERATIONS_V4_CONTRIBUTION_PATH.read_bytes())

            out_dir = tmp / "dir-run"
            proc_d = _run_cli("emit-settlement-004", "--output-dir", out_dir, "--json")
            self.assertEqual(proc_d.returncode, 0, proc_d.stderr)
            self.assertEqual((out_dir / "result.json").read_bytes(), OPERATIONS_V4_CONTRIBUTION_PATH.read_bytes())
            self.assertEqual((out_dir / "cap-inc-fab-plan.json").read_bytes(), CAP_INC_FAB_PLAN_PATH.read_bytes())

    def test_docs_provenance_validation_and_wheel_scad_exclusion(self):
        for rel in (
            "README.md",
            "docs/settlement-004.md",
            "examples/settlement-004/cap-inc-fab-plan.json",
            "examples/settlement-004/operations-contribution.json",
        ):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            self.assertFalse(_false_owner_attribution(path.read_text(encoding="utf-8")), rel)

        report = validate_repository(REPO_ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["capIncFabPlanChecked"], 1)
        self.assertEqual(report["settlement004Checked"], 1)

        with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)
        data_files = project["tool"]["setuptools"]["data-files"]
        self.assertEqual(
            data_files["share/open-construction-equipment/examples/settlement-004"],
            [
                "examples/settlement-004/scenario.json",
                "examples/settlement-004/cap-inc-fab-plan.json",
                "examples/settlement-004/operations-contribution.json",
            ],
        )
        for patterns in data_files.values():
            for pattern in patterns:
                self.assertFalse(pattern.endswith(".scad"), f".scad must stay out of wheel: {pattern}")

    @unittest.skipUnless(HUB_VALIDATOR_V4_PATH.is_file(), f"sibling hub validator absent at {HUB_VALIDATOR_V4_PATH}")
    def test_hub_validator_accepts_committed_contribution_and_vendored_files_match(self):
        self.assertEqual(SCENARIO_V4_PATH.read_bytes(), HUB_SCENARIO_V4_PATH.read_bytes())
        vendored_contract_path = Path(settlement_004_contract.__file__).resolve()
        self.assertEqual(vendored_contract_path.read_bytes(), HUB_VALIDATOR_V4_PATH.read_bytes())

        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(HUB_VALIDATOR_V4_PATH),
                "validate-contribution",
                str(OPERATIONS_V4_CONTRIBUTION_PATH),
                "--scenario",
                str(SCENARIO_V4_PATH),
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

    @unittest.skipUnless(
        HUMANOID_ROADMAP_PATH.is_file()
        and PERFUSION_READINESS_PATH.is_file()
        and DRONE_PARTS_PATH.is_file()
        and DRONE_READINESS_PATH.is_file(),
        "sibling cross-repo references absent",
    )
    def test_cross_repo_reference_pins_and_numbers_match_live_siblings(self):
        self.assertEqual(len(HUMANOID_ROADMAP_PATH.read_bytes()), PINNED_HUMANOID_ROADMAP_BYTES)
        self.assertEqual(sha256_bytes(HUMANOID_ROADMAP_PATH.read_bytes()), PINNED_HUMANOID_ROADMAP_SHA256)
        self.assertEqual(len(PERFUSION_READINESS_PATH.read_bytes()), PINNED_PERFUSION_READINESS_BYTES)
        self.assertEqual(sha256_bytes(PERFUSION_READINESS_PATH.read_bytes()), PINNED_PERFUSION_READINESS_SHA256)
        self.assertEqual(len(DRONE_PARTS_PATH.read_bytes()), PINNED_DRONE_PARTS_BYTES)
        self.assertEqual(sha256_bytes(DRONE_PARTS_PATH.read_bytes()), PINNED_DRONE_PARTS_SHA256)
        self.assertEqual(len(DRONE_READINESS_PATH.read_bytes()), PINNED_DRONE_READINESS_BYTES)
        self.assertEqual(sha256_bytes(DRONE_READINESS_PATH.read_bytes()), PINNED_DRONE_READINESS_SHA256)

        roadmap = json.loads(HUMANOID_ROADMAP_PATH.read_text(encoding="utf-8"))
        plan = json.loads(CAP_INC_FAB_PLAN_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            plan["portfolio_summary"]["cap_inc_one_time_study_totals"]["total_hours"],
            roadmap["fab_bay_coupling_summary"]["totals"]["total_roadmap_fabrication_bay_hours_across_sites"],
        )
        plan_by_site = {row["site_id"]: row for row in plan["site_queues"]}
        for rm_site in roadmap["fab_bay_coupling_summary"]["by_site"]:
            sid = rm_site["site_id"]
            if sid == "deep-space-ship":
                continue
            self.assertEqual(
                plan_by_site[sid]["queue_timelines"]["cap_inc_weeks_at_full_site_headroom"],
                rm_site["weeks_to_fabricate_at_full_site_headroom"],
                sid,
            )
            self.assertEqual(
                plan_by_site[sid]["queue_timelines"]["cap_inc_weeks_within_wo_rob_001_only"],
                rm_site["weeks_to_fabricate_within_wo_rob_001_headroom"],
                sid,
            )


if __name__ == "__main__":
    unittest.main()

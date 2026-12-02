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

from open_construction_equipment.config import ConfigError
from open_construction_equipment.settlement_004 import (
    ATMOSPHERIC_DRONE_SITES,
    ENCLOSED_SITES,
    SEVEN_ACTIVE_WORKSHOP_SITES,
)
from open_construction_equipment.settlement_006_contract import (
    PRIMARY_TIE_BREAK_MODE,
    load_scenario,
    sha256_bytes,
)
from open_construction_equipment.validation import (
    _false_owner_attribution,
    repository_root,
    validate_repository,
)
from open_construction_equipment.workshop_gantt_v1 import (
    GANTT_FABRICATION_WEEK_IDS,
    GANTT_PRE_BUILD_WEEK_IDS,
    PINNED_OPERATIONS_CONTRIBUTION_V6_BYTES,
    PINNED_OPERATIONS_CONTRIBUTION_V6_SHA256,
    PINNED_PHASE3_S6_COUNTERFACTUAL_BYTES,
    PINNED_PHASE3_S6_COUNTERFACTUAL_SHA256,
    PINNED_PHASE3_S6_SITE_SUMMARY_BYTES,
    PINNED_PHASE3_S6_SITE_SUMMARY_SHA256,
    PINNED_PHASE3_S6_TASK_ASSIGNMENTS_BYTES,
    PINNED_PHASE3_S6_TASK_ASSIGNMENTS_SHA256,
    PINNED_RFA_STORM_RESILIENCE_BYTES,
    PINNED_RFA_STORM_RESILIENCE_SHA256,
    WORKSHOP_GANTT_V1_GENERATED_BY,
    WORKSHOP_GANTT_V1_SCHEMA,
    WORKSHOP_GANTT_V1_SCHEMA_VERSION,
    build_workshop_gantt_v1,
    canonical_json_bytes,
    validate_workshop_gantt_v1,
    write_workshop_gantt_v1,
    write_workshop_gantt_v1_outputs,
)

REPO_ROOT = repository_root()
SCENARIO_V6_PATH = REPO_ROOT / "examples/settlement-006/scenario.json"
OPERATIONS_V6_PATH = REPO_ROOT / "examples/settlement-006/operations-contribution.json"
HUB_DIR = REPO_ROOT / "examples/settlement-006/hub"
TA_PATH = HUB_DIR / "task-assignments.csv"
SS_PATH = HUB_DIR / "site-summary.csv"
CF_PATH = HUB_DIR / "counterfactual-cap-inc.csv"
GANTT_V1_PATH = REPO_ROOT / "examples/settlement-006/workshop-gantt-and-power-profile.json"

PINNED_GANTT_V1_BYTES = 535814
PINNED_GANTT_V1_SHA256 = "d88b48e9228af6e095e99f5bd6c143f1242e275e191f99b00663692cf6cb4670"

EXPECTED_S6_FAB_BAY_BY_SITE: dict[str, tuple[str, str, str]] = {
    # site_id: (capacity, allocated, remaining_full)
    "deep-space-ship": ("14", "5.7", "8.3"),
    "earth-subsurface": ("35", "22.698568", "12.301432"),
    "earth-surface-rural-florida": ("35", "20.269618", "14.730382"),
    "earth-underwater": ("29.75", "5.2512", "24.4988"),
    "mars-subsurface": ("40.25", "5.799548", "34.450452"),
    "moon-subsurface": ("42", "5.986927", "36.013073"),
    "orbital-station": ("29.75", "3.814275", "25.935725"),
    "satellite-platform": ("0", "0", "0"),
    "sky-island": ("29.75", "11.132218", "18.617782"),
}

EXPECTED_DAILY_KWH_BY_SITE: dict[str, str] = {
    "deep-space-ship": "2.1",
    "earth-subsurface": "5.65",
    "earth-surface-rural-florida": "5.65",
    "earth-underwater": "4.9",
    "mars-subsurface": "7.04",
    "moon-subsurface": "7.535",
    "orbital-station": "3.675",
    "satellite-platform": "0",
    "sky-island": "3.92",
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


class WorkshopGanttV1Tests(unittest.TestCase):
    def test_vendored_hub_csv_pins_frozen_phase2_and_determinism(self):
        for path, exp_bytes, exp_sha in (
            (TA_PATH, PINNED_PHASE3_S6_TASK_ASSIGNMENTS_BYTES, PINNED_PHASE3_S6_TASK_ASSIGNMENTS_SHA256),
            (SS_PATH, PINNED_PHASE3_S6_SITE_SUMMARY_BYTES, PINNED_PHASE3_S6_SITE_SUMMARY_SHA256),
            (CF_PATH, PINNED_PHASE3_S6_COUNTERFACTUAL_BYTES, PINNED_PHASE3_S6_COUNTERFACTUAL_SHA256),
            (OPERATIONS_V6_PATH, PINNED_OPERATIONS_CONTRIBUTION_V6_BYTES, PINNED_OPERATIONS_CONTRIBUTION_V6_SHA256),
        ):
            raw = path.read_bytes()
            self.assertEqual(len(raw), exp_bytes, str(path))
            self.assertEqual(sha256_bytes(raw), exp_sha, str(path))

        doc_a = build_workshop_gantt_v1(REPO_ROOT)
        doc_b = build_workshop_gantt_v1(REPO_ROOT)
        bytes_a = canonical_json_bytes(doc_a)
        self.assertEqual(bytes_a, canonical_json_bytes(doc_b))

        committed = GANTT_V1_PATH.read_bytes()
        self.assertEqual(committed, bytes_a)
        self.assertEqual(len(committed), PINNED_GANTT_V1_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_GANTT_V1_SHA256)

    def test_least_displacement_80_652354_invariant_and_dynamic_csv_parsing(self):
        doc = json.loads(GANTT_V1_PATH.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], WORKSHOP_GANTT_V1_SCHEMA)
        self.assertEqual(doc["schema_version"], WORKSHOP_GANTT_V1_SCHEMA_VERSION)
        self.assertEqual(doc["scenario_id"], "settlement-006")
        self.assertEqual(doc["generated_by"], WORKSHOP_GANTT_V1_GENERATED_BY)

        p3 = doc["phase3_hub_reconciliation"]
        self.assertEqual(p3["primary_tie_break_mode"], PRIMARY_TIE_BREAK_MODE)
        self.assertEqual(p3["parsed_task_assignment_rows"], 283)
        self.assertEqual(p3["phase3_construction_equipment_rural_florida_hours_per_week"], "23")

        totals = p3["phase3_recurring_fab_bay_study_totals"]
        self.assertEqual(totals["total_allocated_fab_bay_hours_per_week"], "80.652354")
        self.assertEqual(totals["total_allocated_additive_hours_per_week"], "23.652354")
        self.assertEqual(totals["total_allocated_maintenance_hours_per_week"], "57")
        self.assertEqual(totals["total_capacity_fab_bay_hours_per_week"], "255.5")
        self.assertEqual(totals["total_remaining_fab_bay_hours_per_week"], "174.847646")

        cf = p3["counterfactual_invariance"]
        self.assertTrue(cf["all_four_scenarios_fab_bay_invariant"])
        self.assertTrue(cf["zero_fabrication_bay_to_humanoid_displacement"])
        self.assertTrue(cf["all_sites_zero_crew_delta_vs_legacy_standard"])
        self.assertEqual(cf["max_primary_fab_to_humanoid_displacement_hours"], "0")
        self.assertEqual(cf["baseline_primary_fab_bay_hours_per_week"], "80.652354")
        self.assertEqual(cf["baseline_legacy_standard_fab_bay_hours_per_week"], "48.152354")
        self.assertEqual(cf["baseline_retained_fab_bay_vs_legacy_standard_hours_per_week"], "32.5")
        self.assertEqual(
            [s["primary_fab_bay_allocated_hours_per_week"] for s in cf["scenarios"]],
            ["80.652354", "80.652354", "80.652354", "80.652354"],
        )
        self.assertEqual(
            [s["charging_saved_vs_legacy_standard_kwh_per_week"] for s in cf["scenarios"]],
            ["65", "0", "6", "102"],
        )

        by_site = {r["site_id"]: r for r in doc["site_gantts"]}
        for sid, (exp_cap, exp_alloc, exp_rem) in EXPECTED_S6_FAB_BAY_BY_SITE.items():
            row = by_site[sid]
            self.assertEqual(row["capacity_hours_per_week"]["total_fab_bay_hours"], exp_cap, sid)
            self.assertEqual(row["recurring_weekly_demand_hours"]["total_recurring_fab_bay_hours"], exp_alloc, sid)
            self.assertEqual(row["headroom_hours_per_week"]["remaining_full_site_fab_bay_headroom"], exp_rem, sid)

        # Prove programmatic CSV parsing: mutating task-assignments.csv fails strict crosscheck
        # AND dynamically propagates when strict_hub_crosscheck=False.
        with tempfile.TemporaryDirectory() as directory:
            mod_ta = Path(directory) / "task-assignments.csv"
            with TA_PATH.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            mutated = False
            for r in rows:
                if (
                    r["site_id"] == "moon-subsurface"
                    and r["task_id"] == "humanoid-robotics:actuator-seal-maintenance"
                ):
                    r["demand_hours"] = "4"
                    r["automated_hours"] = "4"
                    r["assigned_capabilities"] = "open-construction-equipment:fabrication-bay-moon-subsurface=4"
                    mutated = True
            self.assertTrue(mutated)
            with mod_ta.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

            with self.assertRaisesRegex(ConfigError, "fabrication_bay mismatch"):
                build_workshop_gantt_v1(REPO_ROOT, task_assignments_path=mod_ta)

            mod_doc = build_workshop_gantt_v1(
                REPO_ROOT, task_assignments_path=mod_ta, strict_hub_crosscheck=False
            )
            self.assertEqual(
                mod_doc["phase3_hub_reconciliation"]["phase3_recurring_fab_bay_study_totals"][
                    "total_allocated_fab_bay_hours_per_week"
                ],
                "81.652354",
            )

    def test_integer_week_gantt_p1_p2_and_w1_w11_pooled_vs_dedicated(self):
        doc = json.loads(GANTT_V1_PATH.read_text(encoding="utf-8"))
        self.assertEqual(doc["gantt_horizon"]["pre_build_week_ids"], list(GANTT_PRE_BUILD_WEEK_IDS))
        self.assertEqual(doc["gantt_horizon"]["fabrication_week_ids"], list(GANTT_FABRICATION_WEEK_IDS))
        self.assertEqual(doc["demand_catalog"]["active_cap_inc_increment_count"], 4)
        self.assertEqual(doc["demand_catalog"]["active_cap_inc_part_count"], 10)

        gantt_sum = doc["portfolio_summary"]["gantt_makespan_summary_across_7_roadmap_sites"]
        self.assertEqual(gantt_sum["pooled_min_integer_weeks"], 3)
        self.assertEqual(gantt_sum["pooled_max_integer_weeks"], 4)
        self.assertEqual(gantt_sum["dedicated_min_integer_weeks"], 6)
        self.assertEqual(gantt_sum["dedicated_max_integer_weeks"], 11)
        self.assertEqual(gantt_sum["governing_dedicated_site_id"], "moon-subsurface")
        self.assertEqual(gantt_sum["governing_dedicated_work_order"], "WO-ROB-001")

        expected_makespans = {
            "earth-subsurface": (4, 9, "WO-ROB-001", 5),
            "earth-surface-rural-florida": (3, 7, "WO-DRN-001", 4),
            "earth-underwater": (3, 9, "WO-ROB-001", 6),
            "mars-subsurface": (4, 10, "WO-ROB-001", 6),
            "moon-subsurface": (4, 11, "WO-ROB-001", 7),
            "orbital-station": (3, 6, "WO-ROB-001", 3),
            "sky-island": (4, 8, "WO-ROB-001", 4),
        }
        by_site = {r["site_id"]: r for r in doc["site_gantts"]}

        for sid in SEVEN_ACTIVE_WORKSHOP_SITES:
            row = by_site[sid]
            cmp_blk = row["pooled_vs_dedicated_comparison"]
            exp_pool, exp_ded, exp_bn, exp_saved = expected_makespans[sid]
            self.assertEqual(cmp_blk["pooled_makespan_integer_weeks"], exp_pool, sid)
            self.assertEqual(cmp_blk["dedicated_makespan_integer_weeks"], exp_ded, sid)
            self.assertEqual(cmp_blk["dedicated_bottleneck_work_order"], exp_bn, sid)
            self.assertEqual(cmp_blk["weeks_saved_by_pooling_integer"], exp_saved, sid)

            expected_parts = 10 if sid in ENCLOSED_SITES else 7
            expected_hours = Decimal("45") if sid in ENCLOSED_SITES else Decimal("31")
            for mode_key in ("pooled_bay_fab_01_gantt", "dedicated_work_order_slots_gantt"):
                g = row[mode_key]
                self.assertEqual(len(g["part_schedule_summary"]), expected_parts, f"{sid} {mode_key}")
                tot_sched = sum((Decimal(w["one_time_cap_inc_hours"]) for w in g["weeks"]), Decimal("0"))
                self.assertEqual(tot_sched, expected_hours, f"{sid} {mode_key}")

            if sid in ATMOSPHERIC_DRONE_SITES:
                p1, p2 = row["pre_build_phase_p1_p2"]
                self.assertEqual(p1["drone_commissioning_kit_hours"], "3.5", sid)
                self.assertEqual(p2["drone_commissioning_kit_hours"], "3.069722", sid)
                self.assertEqual(Decimal(p1["drone_commissioning_kit_hours"]) + Decimal(p2["drone_commissioning_kit_hours"]), Decimal("6.569722"))
            else:
                self.assertEqual(
                    sum((Decimal(w["drone_commissioning_kit_hours"]) for w in row["pre_build_phase_p1_p2"]), Decimal("0")),
                    Decimal("0"),
                    sid,
                )

        # Deep-space zero-g exclusions and stationary-first maintenance retention.
        ds = doc["deep_space_workshop_allowance"]
        self.assertEqual(ds["hours_per_week"], "14")
        self.assertEqual(ds["phase3_allocated_fab_bay_hours_per_week"], "5.7")
        self.assertEqual(ds["remaining_net_full_headroom_hours_per_week"], "8.3")
        self.assertEqual(ds["maint_overflow_into_pooled_workshop_hours_per_week"], "1")
        self.assertFalse(ds["heavy_welding_allowed"])
        self.assertFalse(ds["earthmoving_allowed"])
        self.assertNotIn("machining_welding", ds["allowed_skills"])

    def test_slot_resolved_daily_power_thermal_and_florida_storm_avoidance(self):
        doc = json.loads(GANTT_V1_PATH.read_text(encoding="utf-8"))
        prof_blk = doc["daily_electrical_and_thermal_profiles"]
        self.assertEqual(prof_blk["schedule_envelope_kwh_per_day_by_site"], EXPECTED_DAILY_KWH_BY_SITE)

        storm = prof_blk["florida_storm_window_verification"]
        self.assertTrue(storm["avoids_1500_1900_storm_window"])
        self.assertTrue(storm["cap_inc_build_weeks_preserve_1410_completion"])
        self.assertEqual(storm["workshop_first_slot_start_clock"], "08:00")
        self.assertEqual(storm["workshop_last_slot_end_clock"], "14:10")
        self.assertEqual(storm["buffer_before_storm_onset_minutes"], 50)
        self.assertEqual(storm["daily_workshop_electricity_kwh"], "5.65")
        self.assertEqual(storm["energy_inside_storm_window_1500_1900_kwh"], "0")
        self.assertEqual(storm["workshop_storm_shed_kwh"], "0")
        self.assertEqual(
            Decimal(storm["energy_before_solar_envelope_0800_0900_kwh"])
            + Decimal(storm["energy_inside_solar_envelope_0900_1400_kwh"])
            + Decimal(storm["energy_post_solar_pre_storm_1400_1500_kwh"])
            + Decimal(storm["energy_inside_storm_window_1500_1900_kwh"]),
            Decimal("5.65"),
        )

        for sp in prof_blk["site_profiles"]:
            sid = sp["site_id"]
            self.assertEqual(len(sp["hourly_load_profile_24h"]), 24, sid)
            decl = Decimal(sp["daily_totals"]["workshop_electricity_kwh_per_day"])
            hr_sum = sum((Decimal(h["electricity_kwh"]) for h in sp["hourly_load_profile_24h"]), Decimal("0"))
            self.assertEqual(hr_sum, decl, sid)
            if sid == "earth-surface-rural-florida":
                for hour in range(15, 19):
                    self.assertEqual(sp["hourly_load_profile_24h"][hour]["electricity_kwh"], "0")

    def test_florida_ctl01_energy_reconciliation_exact(self):
        doc = json.loads(GANTT_V1_PATH.read_text(encoding="utf-8"))
        ctl = doc["florida_ctl01_energy_reconciliation"]
        self.assertFalse(ctl["farm_energy_ledger_modified"])
        self.assertFalse(ctl["one_time_construction_energy_included"])

        base = ctl["oce_light_yard_baseline"]
        self.assertEqual(base["ac_charger_input_kwh_per_day"], "8.380952")
        self.assertEqual(base["ac_charger_input_kwh_per_day_2dp_shorthand"], "8.38")
        self.assertEqual(base["single_phase_charger_rating_kw"], "3.3")

        full = ctl["oce_full_attachment_rural_florida_duty"]
        self.assertEqual(full["farm_duty_hours_per_week"], "24")
        self.assertEqual(full["phase3_allocated_construction_equipment_hours_per_week"], "23")
        self.assertEqual(full["machine_level_energy_kwh_per_week"], "189.45")
        self.assertEqual(full["ac_charger_input_kwh_per_week"], "210.5")
        self.assertEqual(full["ac_charger_input_kwh_per_op_day"], "35.083333")

        rfa = ctl["rfa_midday_solar_and_overnight_split"]
        self.assertEqual(rfa["midday_solar_block"]["ac_charger_input_kwh_per_op_day"], "12")
        self.assertEqual(rfa["overnight_split_topup"]["energy_kwh_per_op_day"], "23.083333")
        self.assertEqual(rfa["overnight_split_topup"]["average_power_kw"], "3.297619")
        self.assertTrue(rfa["overnight_split_topup"]["within_oce_3_3kw_single_phase_charger"])
        self.assertEqual(rfa["pinned_rfa_artifact"]["bytes"], PINNED_RFA_STORM_RESILIENCE_BYTES)
        self.assertEqual(rfa["pinned_rfa_artifact"]["sha256"], PINNED_RFA_STORM_RESILIENCE_SHA256)
        self.assertEqual(
            Decimal(rfa["midday_solar_block"]["ac_charger_input_kwh_per_op_day"])
            + Decimal(rfa["overnight_split_topup"]["energy_kwh_per_op_day"]),
            Decimal(full["ac_charger_input_kwh_per_op_day"]),
        )
        self.assertEqual(ctl["combined_florida_oce_op_day_electrical_summary"]["storm_window_1500_1900_combined_oce_kwh"], "0")

    def test_standing_boundaries_fail_closed_and_symlink_rejection(self):
        doc = json.loads(GANTT_V1_PATH.read_text(encoding="utf-8"))
        self.assertEqual(doc["readiness"], "R0")
        self.assertFalse(doc["physical_fabrication_completed"])
        self.assertTrue(doc["synthetic_illustrative_only"])
        self.assertTrue(doc["simulation_only"])
        self.assertEqual(doc["bunker_gates_status"], "BG-001..015 UNRESOLVED")
        self.assertEqual(doc["lifecycle_gates_status"], "G0-G7 not_met")
        self.assertEqual(doc["sustainability"], "not_assessed")
        self.assertFalse(doc["fabricationRelease"])
        self.assertFalse(doc["constructionAuthorized"])
        self.assertTrue(doc["constructionBlocked"])
        self.assertTrue(doc["nonHabitable"])
        self.assertFalse(doc["physical_flight_ready"])
        self.assertFalse(doc["habitability_assessed"])
        self.assertIsNone(doc["consumable_mass_kg"])

        scenario, scenario_sha = load_scenario(SCENARIO_V6_PATH)
        self.assertEqual(validate_workshop_gantt_v1(doc, scenario, scenario_sha), [])

        bad_fab = copy.deepcopy(doc)
        bad_fab["physical_fabrication_completed"] = True
        self.assertTrue(validate_workshop_gantt_v1(bad_fab, scenario, scenario_sha))

        bad_ws = copy.deepcopy(doc)
        bad_ws["disclaimer"] = "leaked /" + "workspace/ path"
        self.assertTrue(
            any("host '/workspace/' path" in e for e in validate_workshop_gantt_v1(bad_ws, scenario, scenario_sha))
        )

        # Resolved BG gate must fail closed.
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
            with self.assertRaises(ConfigError):
                build_workshop_gantt_v1(root_copy)

        # Symlink outputs must be rejected.
        with tempfile.TemporaryDirectory() as directory:
            real_target = Path(directory) / "real.json"
            real_target.write_text("{}", encoding="utf-8")
            link_path = Path(directory) / "link.json"
            os.symlink(real_target, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_workshop_gantt_v1(doc, link_path)
            real_dir = Path(directory) / "real-dir"
            real_dir.mkdir()
            link_dir = Path(directory) / "link-dir"
            os.symlink(real_dir, link_dir)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_workshop_gantt_v1_outputs(doc, link_dir)

    def test_cli_module_validation_zero_workspace_paths_and_zero_scad_in_package(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_file = tmp / "workshop-gantt-and-power-profile.json"
            proc = _run_cli("workshop-gantt-v1", "--out", out_file, "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(out_file.read_bytes(), GANTT_V1_PATH.read_bytes())
            self.assertEqual(proc.stdout.encode("utf-8"), GANTT_V1_PATH.read_bytes())

            out_dir = tmp / "dir-run"
            proc_d = _run_cli("workshop-gantt-v1", "--output-dir", out_dir, "--json")
            self.assertEqual(proc_d.returncode, 0, proc_d.stderr)
            self.assertEqual((out_dir / "result.json").read_bytes(), GANTT_V1_PATH.read_bytes())

        env = os.environ.copy()
        env["PYTHONPATH"] = str(REPO_ROOT / "src")
        chk = subprocess.run(
            [sys.executable, "-B", "-m", "open_construction_equipment.workshop_gantt_v1", "check"],
            cwd=REPO_ROOT,
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)
        self.assertIn("OK:", chk.stdout)

        for rel in (
            "docs/settlement-006-workshop-gantt.md",
            "docs/settlement-006.md",
            "examples/settlement-006/workshop-gantt-and-power-profile.json",
            "examples/settlement-006/hub/task-assignments.csv",
            "examples/settlement-006/hub/site-summary.csv",
            "examples/settlement-006/hub/counterfactual-cap-inc.csv",
            "src/open_construction_equipment/workshop_gantt_v1.py",
        ):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            text = path.read_text(encoding="utf-8")
            self.assertFalse(_false_owner_attribution(text), rel)
            self.assertNotIn("/" + "workspace/", text, rel)

        # Confirm 0 .scad files in pyproject.toml data-files or src/.
        with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)
        data_files = project["tool"]["setuptools"]["data-files"]
        for patterns in data_files.values():
            for pattern in patterns:
                self.assertFalse(pattern.endswith(".scad"), f".scad must stay out of wheel: {pattern}")
        self.assertEqual(list((REPO_ROOT / "src").rglob("*.scad")), [])

        report = validate_repository(REPO_ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["workshopGanttV1Checked"], 1)
        self.assertEqual(report["settlement006Checked"], 1)


if __name__ == "__main__":
    unittest.main()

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
import unittest

from open_construction_equipment.config import ConfigError
from open_construction_equipment.fab_schedule import (
    EXPECTED_SITE_IDS,
    FAB_SCHEDULE_GENERATED_BY,
    FAB_SCHEDULE_SCHEMA,
    PINNED_SCENARIO_V2_BYTES,
    PINNED_SCENARIO_V2_SHA256,
    REQUESTING_CLIENT_ZONES,
    SITE_WORKSHOP_POLICIES,
    SiteWorkshopPolicy,
    build_fabrication_bay_schedule,
    load_settlement_scenario_v2,
    schedule_site_work_orders,
    validate_fabrication_bay_schedule,
    write_fabrication_bay_schedule,
)
from open_construction_equipment.settlement import (
    CANONICAL_RESOURCES,
    PINNED_SCENARIO_SHA256 as PINNED_S1_SCENARIO_SHA256,
    REPO_NAME,
    ZONE_ID,
    canonical_json_bytes,
    sha256_bytes,
)
from open_construction_equipment.settlement_multisite import (
    CONTRIBUTION_V2_SCHEMA,
    GENERATED_BY_V2_COMMAND,
    MULTISITE_ROLLUP_SCHEMA,
    REQUIRED_CONTRIBUTION_V2_KEYS,
    REQUIRED_SITE_PROFILE_KEYS,
    build_settlement_multisite,
    validate_settlement_contribution_v2,
    write_settlement_contribution_v2,
)
from open_construction_equipment.validation import repository_root, validate_repository

ROOT = repository_root()
SCENARIO_V2_PATH = ROOT / "examples/settlement-002/scenario.json"
FAB_SCHEDULE_PATH = ROOT / "examples/settlement-002/fab-schedule.json"
CONTRIBUTION_V2_PATH = ROOT / "examples/settlement-002/contribution.json"
HUB_V2_VALIDATOR_PATH = ROOT.parent / "habitat-resource-sandbox/settlement_multisite.py"

PINNED_FAB_SCHEDULE_BYTES = 113438
PINNED_FAB_SCHEDULE_SHA256 = "154a30339c26320c7b6b5c350d41e51c75ad6d8dbe804d360677f72a126d973a"
PINNED_CONTRIBUTION_V2_BYTES = 44573
PINNED_CONTRIBUTION_V2_SHA256 = "0dced13845bb2ab6e3d73a5121e2389b63f18b218d29b7f632e909803867dbec"

# Pinned settlement-001 files that must remain completely untouched
S1_SCENARIO_PATH = ROOT / "examples/settlement-001/scenario.json"
S1_CONTRIBUTION_PATH = ROOT / "examples/settlement-001/contribution.json"
PINNED_S1_SCENARIO_BYTES = 6432
PINNED_S1_CONTRIBUTION_BYTES = 10197
PINNED_S1_CONTRIBUTION_SHA256 = "12ecab632b3105eb03a3e8ae3d1952c0a1f88811522ba7bb356bd9d53c7c939d"


def _run_cli(*args: str | Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-B", "-m", "open_construction_equipment", *map(str, args)],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


class SettlementMultisiteTests(unittest.TestCase):
    def test_vendored_scenario_v2_byte_size_and_sha256_pin(self):
        raw = SCENARIO_V2_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_SCENARIO_V2_BYTES)
        self.assertEqual(sha256_bytes(raw), PINNED_SCENARIO_V2_SHA256)
        scenario, digest = load_settlement_scenario_v2(SCENARIO_V2_PATH)
        self.assertEqual(digest, PINNED_SCENARIO_V2_SHA256)
        self.assertEqual(scenario["scenario_id"], "settlement-002")
        self.assertEqual(scenario["schema"], "settlement-scenario/2")
        self.assertTrue(scenario["synthetic"])
        self.assertEqual(sorted(s["site_id"] for s in scenario["sites"]), list(EXPECTED_SITE_IDS))

    def test_fab_schedule_deterministic_bytes_and_sha256_pin(self):
        sched_a = build_fabrication_bay_schedule(ROOT, scenario_path=SCENARIO_V2_PATH)
        sched_b = build_fabrication_bay_schedule(ROOT, scenario_path=SCENARIO_V2_PATH)
        bytes_a = canonical_json_bytes(sched_a)
        bytes_b = canonical_json_bytes(sched_b)
        self.assertEqual(bytes_a, bytes_b)

        committed = FAB_SCHEDULE_PATH.read_bytes()
        self.assertEqual(committed, bytes_a)
        self.assertEqual(len(committed), PINNED_FAB_SCHEDULE_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_FAB_SCHEDULE_SHA256)

    def test_fab_schedule_work_order_allocations_and_invariants(self):
        scenario, scenario_sha = load_settlement_scenario_v2(SCENARIO_V2_PATH)
        sched = json.loads(FAB_SCHEDULE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(validate_fabrication_bay_schedule(sched, scenario, scenario_sha), [])

        self.assertEqual(sched["schema"], FAB_SCHEDULE_SCHEMA)
        self.assertEqual(sched["generated_by"], FAB_SCHEDULE_GENERATED_BY)
        self.assertIs(sched["simulation_only"], True)
        self.assertIs(sched["synthetic"], True)
        self.assertIs(sched["fabricationRelease"], False)
        self.assertIs(sched["constructionAuthorized"], False)
        self.assertIs(sched["constructionBlocked"], True)
        self.assertIs(sched["nonHabitable"], True)
        self.assertIs(sched["habitable"], False)
        self.assertEqual(sched["sustainability"], "not_assessed")

        gates = sched["bunker_human_gates"]
        self.assertEqual(gates["human_gates_total"], 15)
        self.assertEqual(gates["human_gates_resolved"], 0)
        self.assertTrue(gates["all_human_gates_unresolved"])
        self.assertEqual(gates["unresolved_human_gate_ids"], [f"BG-{n:03d}" for n in range(1, 16)])

        by_site = {s["site_id"]: s for s in sched["site_schedules"]}
        self.assertEqual(list(by_site.keys()), list(EXPECTED_SITE_IDS))

        earth = by_site["earth-subsurface"]
        self.assertEqual(earth["totals"]["scheduled_work_orders"], 8)
        self.assertEqual(earth["totals"]["deferred_work_orders"], 0)
        self.assertEqual(earth["totals"]["fabrication_bay_hours_per_day"], 2.5)
        self.assertEqual(earth["totals"]["equipment_maintenance_hours_per_day"], 2.5)
        self.assertEqual(earth["totals"]["total_workshop_hours_per_day"], 5.0)
        self.assertEqual(earth["totals"]["workshop_electricity_kwh_per_day"], 5.65)
        self.assertIsNone(earth["totals"]["consumables_kg_per_day"])
        self.assertIsNone(earth["totals"]["water_l_per_day"])
        for client_zone in REQUESTING_CLIENT_ZONES:
            self.assertGreater(earth["by_requesting_zone"][client_zone]["work_order_count"], 0)

        # Dust mitigation work order present on Moon & Mars
        moon = by_site["moon-subsurface"]
        mars = by_site["mars-subsurface"]
        self.assertEqual(moon["totals"]["scheduled_work_orders"], 9)
        self.assertEqual(mars["totals"]["scheduled_work_orders"], 9)
        self.assertIn("WO-DUST-001", [s["work_order_id"] for s in moon["scheduled_slots"]])
        self.assertIn("WO-DUST-001", [s["work_order_id"] for s in mars["scheduled_slots"]])
        self.assertEqual(moon["totals"]["total_workshop_hours_per_day"], 6.0)
        self.assertEqual(moon["totals"]["workshop_electricity_kwh_per_day"], 7.535)
        self.assertEqual(mars["totals"]["total_workshop_hours_per_day"], 5.75)
        self.assertEqual(mars["totals"]["workshop_electricity_kwh_per_day"], 7.04)

        # Compact indoor bays exclude earthmoving fleet WO-OCE-001
        for compact_id, expected_kwh, expected_area in (
            ("earth-underwater", 4.9, 18.0),
            ("orbital-station", 3.675, 12.0),
            ("sky-island", 3.92, 16.0),
        ):
            compact = by_site[compact_id]
            self.assertEqual(compact["totals"]["scheduled_work_orders"], 7)
            self.assertEqual(compact["totals"]["total_workshop_hours_per_day"], 4.25)
            self.assertEqual(compact["totals"]["workshop_electricity_kwh_per_day"], expected_kwh)
            self.assertEqual(compact["totals"]["bay_floor_area_m2"], expected_area)
            self.assertNotIn("WO-OCE-001", [s["work_order_id"] for s in compact["scheduled_slots"]])

        # Uncrewed satellite platform has zero active workshop slots
        sat = by_site["satellite-platform"]
        self.assertFalse(sat["active"])
        self.assertEqual(sat["totals"]["scheduled_work_orders"], 0)
        self.assertEqual(sat["totals"]["deferred_work_orders"], 8)
        self.assertEqual(sat["totals"]["workshop_electricity_kwh_per_day"], 0.0)
        self.assertEqual(sat["totals"]["bay_floor_area_m2"], 0.0)

    def test_fab_scheduler_defers_lower_priority_orders_when_shift_window_tight(self):
        scenario, _ = load_settlement_scenario_v2(SCENARIO_V2_PATH)
        earth_meta = next(s for s in scenario["sites"] if s["site_id"] == "earth-subsurface")
        tight_policy = SiteWorkshopPolicy(
            site_id="earth-subsurface",
            applicability="applicable",
            workshop_mode="tight_shift_test",
            active=True,
            include_earthmoving_fleet_wo=True,
            dust_mitigation_wo_minutes=0,
            dust_mitigation_power_kw=Decimal("0"),
            dust_mitigation_title="",
            dust_mitigation_note="",
            power_multiplier=Decimal("1.0"),
            bay_floor_area_m2=Decimal("24.0"),
            shift_start_minute=480,
            shift_end_minute=600,  # Only 120 minutes -> fits priority-1 WO-LS-001 (45m) + 10m gap + WO-LS-002 (45m) = 100m
            changeover_gap_minutes=10,
            mode_note="Tight shift window regression test.",
        )
        scheduled = schedule_site_work_orders(tight_policy, site_meta=earth_meta)
        self.assertEqual(
            [s["work_order_id"] for s in scheduled["scheduled_slots"]],
            ["WO-LS-001", "WO-LS-002"],
        )
        self.assertEqual(scheduled["totals"]["deferred_work_orders"], 6)
        self.assertTrue(
            all(item["reason"] == "exceeds_daily_shift_window" for item in scheduled["deferred_work_orders"])
        )

    def test_multisite_emitter_matches_committed_contribution_v2_bytes_and_sha256(self):
        rollup_a, fab_a, contrib_a = build_settlement_multisite(ROOT, scenario_path=SCENARIO_V2_PATH)
        rollup_b, fab_b, contrib_b = build_settlement_multisite(ROOT, scenario_path=SCENARIO_V2_PATH)
        self.assertEqual(canonical_json_bytes(rollup_a), canonical_json_bytes(rollup_b))
        self.assertEqual(canonical_json_bytes(fab_a), canonical_json_bytes(fab_b))
        self.assertEqual(canonical_json_bytes(contrib_a), canonical_json_bytes(contrib_b))

        committed = CONTRIBUTION_V2_PATH.read_bytes()
        self.assertEqual(committed, canonical_json_bytes(contrib_a))
        self.assertEqual(len(committed), PINNED_CONTRIBUTION_V2_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_CONTRIBUTION_V2_SHA256)
        self.assertEqual(rollup_a["schema"], MULTISITE_ROLLUP_SCHEMA)
        self.assertEqual(rollup_a["contribution_pin"]["sha256"], PINNED_CONTRIBUTION_V2_SHA256)
        self.assertEqual(rollup_a["contribution_pin"]["bytes"], PINNED_CONTRIBUTION_V2_BYTES)
        self.assertEqual(rollup_a["fab_schedule_pin"]["sha256"], PINNED_FAB_SCHEDULE_SHA256)
        self.assertEqual(rollup_a["fab_schedule_pin"]["bytes"], PINNED_FAB_SCHEDULE_BYTES)

    def test_contribution_v2_schema_7_sites_services_and_gates_invariants(self):
        scenario, scenario_sha = load_settlement_scenario_v2(SCENARIO_V2_PATH)
        committed = json.loads(CONTRIBUTION_V2_PATH.read_text(encoding="utf-8"))
        self.assertEqual(validate_settlement_contribution_v2(committed, scenario, scenario_sha), [])

        self.assertEqual(set(committed.keys()), REQUIRED_CONTRIBUTION_V2_KEYS)
        self.assertEqual(committed["schema"], CONTRIBUTION_V2_SCHEMA)
        self.assertEqual(committed["scenario_id"], "settlement-002")
        self.assertEqual(committed["scenario_sha256"], PINNED_SCENARIO_V2_SHA256)
        self.assertEqual(committed["repo"], REPO_NAME)
        self.assertEqual(committed["zone_id"], ZONE_ID)
        self.assertIs(committed["synthetic"], True)
        self.assertEqual(committed["generated_by"], GENERATED_BY_V2_COMMAND)

        profiles = committed["site_profiles"]
        self.assertEqual(len(profiles), 7)
        self.assertEqual([p["site_id"] for p in profiles], list(EXPECTED_SITE_IDS))

        expected_matrix = {
            "earth-subsurface": ("applicable", 14.030952, 216.0, 7.171429, 1.0, "derived"),
            "earth-underwater": ("limited_envelope", 4.9, 18.0, 4.25, 0.5, "declared_assumption"),
            "mars-subsurface": ("limited_envelope", 16.468571, 144.0, 7.921429, 1.25, "declared_assumption"),
            "moon-subsurface": ("limited_envelope", 18.01119, 120.0, 8.171429, 1.5, "declared_assumption"),
            "orbital-station": ("limited_envelope", 3.675, 12.0, 4.25, 0.0, "declared_assumption"),
            "satellite-platform": ("not_applicable", 0.0, 0.0, 0.0, 0.0, "declared_assumption"),
            "sky-island": ("limited_envelope", 3.92, 16.0, 4.25, 0.5, "declared_assumption"),
        }
        not_assessed_names = {
            "water_l_per_day",
            "drone_flight_minutes_per_day",
            "oxygen_kg_per_day",
            "consumables_kg_per_day",
            "food_kcal_per_day",
        }
        for profile in profiles:
            self.assertEqual(set(profile.keys()), REQUIRED_SITE_PROFILE_KEYS)
            sid = profile["site_id"]
            app, elec, area, crew, robot, robot_status = expected_matrix[sid]
            self.assertEqual(profile["applicability"], app)
            self.assertEqual([r["resource"] for r in profile["resources"]], list(CANONICAL_RESOURCES))
            by_res = {r["resource"]: r for r in profile["resources"]}
            self.assertEqual(by_res["electricity_kwh_per_day"]["value"], elec)
            self.assertEqual(by_res["electricity_kwh_per_day"]["status"], "declared_assumption")
            self.assertEqual(by_res["floor_area_m2"]["value"], area)
            self.assertEqual(by_res["floor_area_m2"]["status"], "declared_assumption")
            self.assertEqual(by_res["crew_hours_per_day"]["value"], crew)
            self.assertEqual(by_res["crew_hours_per_day"]["status"], "declared_assumption")
            self.assertEqual(by_res["robot_hours_per_day"]["value"], robot)
            self.assertEqual(by_res["robot_hours_per_day"]["status"], robot_status)
            for name in not_assessed_names:
                self.assertEqual(by_res[name]["status"], "not_assessed")
                self.assertIsNone(by_res[name]["value"])

        svc_index = {(s["service_id"], s["direction"]): s for s in committed["services"]}
        self.assertEqual(
            set(svc_index.keys()),
            {
                ("excavation_and_earthworks", "provides"),
                ("equipment_maintenance", "provides"),
                ("fabrication_bay_time", "provides"),
                ("power_and_water_utilities", "needs"),
                ("robot_labor", "needs"),
                ("aerial_inspection", "needs"),
                ("crew_training", "needs"),
            },
        )
        self.assertEqual(svc_index[("excavation_and_earthworks", "provides")]["counterpart_zone"], "life-support")
        self.assertEqual(svc_index[("excavation_and_earthworks", "provides")]["status"], "planned")
        self.assertIsNone(svc_index[("equipment_maintenance", "provides")]["counterpart_zone"])
        self.assertEqual(svc_index[("equipment_maintenance", "provides")]["status"], "derived")

        fab_svc = svc_index[("fabrication_bay_time", "provides")]
        self.assertIsNone(fab_svc["counterpart_zone"])
        self.assertEqual(fab_svc["status"], "derived")
        fab_desc = fab_svc["description"].lower()
        for phrase in ("fab-schedule.json", "humanoid robot", "drone", "hydroponic", "scrubber"):
            self.assertIn(phrase, fab_desc)

        self.assertEqual(svc_index[("power_and_water_utilities", "needs")]["counterpart_zone"], "life-support")
        self.assertEqual(svc_index[("robot_labor", "needs")]["counterpart_zone"], "robotics-bay")
        self.assertEqual(svc_index[("aerial_inspection", "needs")]["counterpart_zone"], "drone-ops")
        self.assertEqual(svc_index[("crew_training", "needs")]["counterpart_zone"], "training-center")

        gates_joined = " ".join(committed["gates"])
        for token in ("BG-001..015", "UNRESOLVED", "not_assessed", "SIMULATION ONLY", "fabricationRelease=false", "deep-space-ship"):
            self.assertIn(token, gates_joined)

    def test_validation_rejects_v2_mutations_and_privacy_leaks(self):
        scenario, scenario_sha = load_settlement_scenario_v2(SCENARIO_V2_PATH)
        _, _, contrib = build_settlement_multisite(ROOT, scenario_path=SCENARIO_V2_PATH)

        bad_sha = copy.deepcopy(contrib)
        bad_sha["scenario_sha256"] = "0" * 64
        self.assertTrue(any("mismatch" in e for e in validate_settlement_contribution_v2(bad_sha, scenario, scenario_sha)))

        missing_site = copy.deepcopy(contrib)
        missing_site["site_profiles"] = [p for p in missing_site["site_profiles"] if p["site_id"] != "sky-island"]
        self.assertTrue(any("missing: sky-island" in e for e in validate_settlement_contribution_v2(missing_site, scenario, scenario_sha)))

        unsorted_sites = copy.deepcopy(contrib)
        unsorted_sites["site_profiles"].reverse()
        self.assertTrue(any("sorted" in e for e in validate_settlement_contribution_v2(unsorted_sites, scenario, scenario_sha)))

        imputed = copy.deepcopy(contrib)
        for entry in imputed["site_profiles"][0]["resources"]:
            if entry["resource"] == "consumables_kg_per_day":
                entry["value"] = 1.25
        self.assertTrue(any("must be null" in e for e in validate_settlement_contribution_v2(imputed, scenario, scenario_sha)))

        private_leak = copy.deepcopy(contrib)
        private_leak["gates"].append("Located at GPS 29.6516 -82.3248")
        self.assertTrue(any("prohibited location" in e for e in validate_settlement_contribution_v2(private_leak, scenario, scenario_sha)))

    def test_resolved_bg_gate_fails_closed_for_fab_schedule_and_multisite(self):
        with tempfile.TemporaryDirectory() as directory:
            root_copy = Path(directory)
            for name in ("configs", "examples", "hardware", "maintenance", "projects", "schemas"):
                shutil.copytree(ROOT / name, root_copy / name)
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
            v2_scen = root_copy / "examples/settlement-002/scenario.json"
            with self.assertRaises(ConfigError):
                build_fabrication_bay_schedule(root_copy, scenario_path=v2_scen)
            with self.assertRaises(ConfigError):
                build_settlement_multisite(root_copy, scenario_path=v2_scen)

    def test_symlink_output_paths_rejected(self):
        _, fab_sched, contrib = build_settlement_multisite(ROOT, scenario_path=SCENARIO_V2_PATH)
        with tempfile.TemporaryDirectory() as directory:
            real_target = Path(directory) / "real.json"
            real_target.write_text("{}", encoding="utf-8")
            link_path = Path(directory) / "link.json"
            os.symlink(real_target, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_fabrication_bay_schedule(fab_sched, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_settlement_contribution_v2(contrib, link_path)

    def test_cli_fab_schedule_and_settlement_multisite_deterministic(self):
        help_proc = _run_cli("--help")
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertIn("fab-schedule", help_proc.stdout)
        self.assertIn("settlement-multisite", help_proc.stdout)

        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            fab_out = tmp / "fab-schedule.json"
            proc_fab = _run_cli("fab-schedule", "--scenario", SCENARIO_V2_PATH, "--out", fab_out, "--json")
            self.assertEqual(proc_fab.returncode, 0, proc_fab.stderr)
            self.assertEqual(fab_out.read_bytes(), FAB_SCHEDULE_PATH.read_bytes())
            self.assertEqual(proc_fab.stdout.encode("utf-8"), FAB_SCHEDULE_PATH.read_bytes())

            contrib_out = tmp / "contribution.json"
            fab_side = tmp / "fab-side.json"
            proc_ms = _run_cli(
                "settlement-multisite",
                "--scenario", SCENARIO_V2_PATH,
                "--out", contrib_out,
                "--fab-schedule-out", fab_side,
                "--json",
            )
            self.assertEqual(proc_ms.returncode, 0, proc_ms.stderr)
            self.assertEqual(contrib_out.read_bytes(), CONTRIBUTION_V2_PATH.read_bytes())
            self.assertEqual(fab_side.read_bytes(), FAB_SCHEDULE_PATH.read_bytes())
            self.assertEqual(proc_ms.stdout.encode("utf-8"), CONTRIBUTION_V2_PATH.read_bytes())

            dir_a = tmp / "run-a"
            dir_b = tmp / "run-b"
            proc_a = _run_cli("settlement-multisite", "--output-dir", dir_a, "--json")
            proc_b = _run_cli("settlement-multisite", "--output-dir", dir_b, "--json")
            self.assertEqual(proc_a.returncode, 0, proc_a.stderr)
            self.assertEqual(proc_b.returncode, 0, proc_b.stderr)
            self.assertEqual((dir_a / "result.json").read_bytes(), (dir_b / "result.json").read_bytes())
            self.assertEqual((dir_a / "fab-schedule.json").read_bytes(), FAB_SCHEDULE_PATH.read_bytes())
            self.assertEqual((dir_a / "contribution.json").read_bytes(), CONTRIBUTION_V2_PATH.read_bytes())
            self.assertEqual((dir_a / "result.json").read_text(encoding="utf-8"), proc_a.stdout)

    def test_settlement_001_pins_remain_unchanged(self):
        s1_scen = S1_SCENARIO_PATH.read_bytes()
        s1_contrib = S1_CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(len(s1_scen), PINNED_S1_SCENARIO_BYTES)
        self.assertEqual(sha256_bytes(s1_scen), PINNED_S1_SCENARIO_SHA256)
        self.assertEqual(len(s1_contrib), PINNED_S1_CONTRIBUTION_BYTES)
        self.assertEqual(sha256_bytes(s1_contrib), PINNED_S1_CONTRIBUTION_SHA256)

    def test_repository_validation_reports_multisite_and_fab_schedule_counters(self):
        report = validate_repository(ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["settlementContributionChecked"], 1)
        self.assertEqual(report["fabScheduleChecked"], 1)
        self.assertEqual(report["settlementMultisiteChecked"], 1)

    @unittest.skipUnless(HUB_V2_VALIDATOR_PATH.is_file(), f"sibling hub validator absent at {HUB_V2_VALIDATOR_PATH}")
    def test_optional_hub_v2_validator_accepts_committed_contribution(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(HUB_V2_VALIDATOR_PATH),
                "validate-contribution",
                str(CONTRIBUTION_V2_PATH),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("OK:", result.stdout)


if __name__ == "__main__":
    unittest.main()

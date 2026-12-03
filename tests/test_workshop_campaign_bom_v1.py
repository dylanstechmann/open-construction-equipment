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
from open_construction_equipment.settlement_004 import ATMOSPHERIC_DRONE_SITES
from open_construction_equipment.settlement_007_contract import (
    PRIMARY_TIE_BREAK_MODE,
    load_scenario,
    sha256_bytes,
)
from open_construction_equipment.validation import (
    _false_owner_attribution,
    repository_root,
    validate_repository,
)
from open_construction_equipment.workshop_campaign_bom_v1 import (
    CAMPAIGN_ALL_WEEK_IDS,
    CAMPAIGN_TOTAL_DAYS,
    CAMPAIGN_TOTAL_WEEKS,
    PINNED_DRONE_READINESS_BYTES,
    PINNED_DRONE_READINESS_SHA256,
    PINNED_DRONE_S7_SPC_LIP_TRADE_BYTES,
    PINNED_DRONE_S7_SPC_LIP_TRADE_SHA256,
    PINNED_OPERATIONS_CONTRIBUTION_V7_BYTES,
    PINNED_OPERATIONS_CONTRIBUTION_V7_SHA256,
    PINNED_PHASE3_S7_ALLOCATION_JSON_BYTES,
    PINNED_PHASE3_S7_ALLOCATION_JSON_SHA256,
    PINNED_PHASE3_S7_COUNTERFACTUAL_BYTES,
    PINNED_PHASE3_S7_COUNTERFACTUAL_SHA256,
    PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_BYTES,
    PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256,
    PINNED_PHASE3_S7_SITE_SUMMARY_BYTES,
    PINNED_PHASE3_S7_SITE_SUMMARY_SHA256,
    PINNED_PHASE3_S7_TASK_ASSIGNMENTS_BYTES,
    PINNED_PHASE3_S7_TASK_ASSIGNMENTS_SHA256,
    THERMAL_REJECTION_ELECTRICAL_COUPLING,
    TIER2_MASS_STATUS,
    WORKSHOP_CAMPAIGN_BOM_V1_GENERATED_BY,
    WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA,
    WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA_VERSION,
    build_workshop_campaign_bom_v1,
    canonical_json_bytes,
    validate_workshop_campaign_bom_v1,
    write_workshop_campaign_bom_v1,
    write_workshop_campaign_bom_v1_outputs,
)

REPO_ROOT = repository_root()
SCENARIO_V7_PATH = REPO_ROOT / "examples/settlement-007/scenario.json"
OPERATIONS_V7_PATH = REPO_ROOT / "examples/settlement-007/operations-contribution.json"
HUB_DIR = REPO_ROOT / "examples/settlement-007/hub"
TA_PATH = HUB_DIR / "task-assignments.csv"
SS_PATH = HUB_DIR / "site-summary.csv"
CF_PATH = HUB_DIR / "counterfactual-cap-inc.csv"
OV_PATH = HUB_DIR / "energy-thermal-overlay.csv"
ROLLUP_PATH = REPO_ROOT / "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json"

PINNED_ROLLUP_BYTES = 353870
PINNED_ROLLUP_SHA256 = "4b2221b61e673bebd2f29013f2be60845dbfebfa30656db1bb9b64c164360832"

SIBLING_HUB_ALLOC_DIR = REPO_ROOT.parent / "habitat-resource-sandbox/examples/settlement-007/allocation"
SIBLING_DRONE_REPO = REPO_ROOT.parent / "follow-me-drone-agent"

EXPECTED_13WK_BY_SITE: dict[str, tuple[str, str, str, str]] = {
    # site_id: (activity_elec_kwh, activity_coupling_kwh, activity_coupled_kwh, envelope_coupled_kwh)
    "deep-space-ship": ("53.82", "4.3056", "58.1256", "206.388"),
    "earth-subsurface": ("351.446093", "28.115687", "379.56178", "555.282"),
    "earth-surface-rural-florida": ("285.816149", "0", "285.816149", "514.15"),
    "earth-underwater": ("135.913893", "10.873111", "146.787004", "481.572"),
    "mars-subsurface": ("165.888292", "13.271063", "179.159355", "691.8912"),
    "moon-subsurface": ("172.622515", "13.809801", "186.432316", "740.5398"),
    "orbital-station": ("81.760992", "6.540879", "88.301871", "361.179"),
    "satellite-platform": ("0", "0", "0", "0"),
    "sky-island": ("175.665502", "14.05324", "189.718742", "385.2576"),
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


class WorkshopCampaignBomV1Tests(unittest.TestCase):
    def test_vendored_hub_pins_frozen_phase2_and_determinism(self):
        for path, exp_bytes, exp_sha in (
            (TA_PATH, PINNED_PHASE3_S7_TASK_ASSIGNMENTS_BYTES, PINNED_PHASE3_S7_TASK_ASSIGNMENTS_SHA256),
            (SS_PATH, PINNED_PHASE3_S7_SITE_SUMMARY_BYTES, PINNED_PHASE3_S7_SITE_SUMMARY_SHA256),
            (CF_PATH, PINNED_PHASE3_S7_COUNTERFACTUAL_BYTES, PINNED_PHASE3_S7_COUNTERFACTUAL_SHA256),
            (OV_PATH, PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_BYTES, PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256),
            (OPERATIONS_V7_PATH, PINNED_OPERATIONS_CONTRIBUTION_V7_BYTES, PINNED_OPERATIONS_CONTRIBUTION_V7_SHA256),
        ):
            raw = path.read_bytes()
            self.assertEqual(len(raw), exp_bytes, str(path))
            self.assertEqual(sha256_bytes(raw), exp_sha, str(path))

        doc_a = build_workshop_campaign_bom_v1(REPO_ROOT)
        doc_b = build_workshop_campaign_bom_v1(REPO_ROOT)
        bytes_a = canonical_json_bytes(doc_a)
        self.assertEqual(bytes_a, canonical_json_bytes(doc_b))

        committed = ROLLUP_PATH.read_bytes()
        self.assertEqual(committed, bytes_a)
        self.assertEqual(len(committed), PINNED_ROLLUP_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_ROLLUP_SHA256)

    def test_13_week_energy_thermal_8pct_coupling_and_hub_bus_reconciliation(self):
        doc = json.loads(ROLLUP_PATH.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA)
        self.assertEqual(doc["schema_version"], WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA_VERSION)
        self.assertEqual(doc["scenario_id"], "settlement-007")
        self.assertEqual(doc["generated_by"], WORKSHOP_CAMPAIGN_BOM_V1_GENERATED_BY)

        horizon = doc["campaign_horizon"]
        self.assertEqual(horizon["total_campaign_weeks"], CAMPAIGN_TOTAL_WEEKS)
        self.assertEqual(horizon["total_campaign_days"], CAMPAIGN_TOTAL_DAYS)
        self.assertEqual(horizon["all_week_ids"], list(CAMPAIGN_ALL_WEEK_IDS))
        self.assertEqual(horizon["thermal_rejection_electrical_coupling_factor"], "0.08")

        p3 = doc["phase3_hub_reconciliation"]
        self.assertEqual(p3["primary_tie_break_mode"], PRIMARY_TIE_BREAK_MODE)
        self.assertEqual(
            p3["phase3_recurring_fab_bay_study_totals"]["total_allocated_fab_bay_hours_per_week"],
            "80.652354",
        )
        self.assertTrue(p3["counterfactual_invariance"]["all_four_scenarios_fab_bay_invariant"])
        self.assertTrue(p3["counterfactual_invariance"]["zero_fabrication_bay_to_humanoid_displacement"])
        self.assertEqual(p3["counterfactual_invariance"]["max_primary_fab_to_humanoid_displacement_hours"], "0")
        self.assertEqual(
            p3["energy_thermal_overlay_summary"]["source_sha256"],
            PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256,
        )

        by_site = {r["site_id"]: r for r in doc["site_campaign_energy_and_thermal_ledgers"]}
        self.assertEqual(set(by_site), set(EXPECTED_13WK_BY_SITE))

        for sid, (exp_e, exp_ovh, exp_cpl, exp_env_cpl) in EXPECTED_13WK_BY_SITE.items():
            row = by_site[sid]
            pool = row["pooled_bay_fab_01_13wk"]
            ded = row["dedicated_work_order_slots_13wk"]
            pt = pool["cumulative_13_week_totals"]
            dt = ded["cumulative_13_week_totals"]
            env = row["schedule_envelope_13wk_upper_bound"]

            self.assertEqual(len(pool["weeks"]), 13, sid)
            self.assertEqual(len(ded["weeks"]), 13, sid)
            self.assertEqual([w["week_id"] for w in pool["weeks"]], list(CAMPAIGN_ALL_WEEK_IDS), sid)
            self.assertEqual(pt["electricity_kwh"], exp_e, sid)
            self.assertEqual(pt["thermal_rejection_kwh_th"], exp_e, sid)
            self.assertEqual(pt["thermal_coupling_overhead_kwh"], exp_ovh, sid)
            self.assertEqual(pt["coupled_electrical_kwh"], exp_cpl, sid)
            self.assertEqual(env["coupled_electrical_kwh"], exp_env_cpl, sid)

            # Pooled vs dedicated exact 13-week cumulative conservation.
            self.assertEqual(pt["electricity_kwh"], dt["electricity_kwh"], sid)
            self.assertEqual(pt["coupled_electrical_kwh"], dt["coupled_electrical_kwh"], sid)
            self.assertEqual(Decimal(pt["electricity_kwh"]) + Decimal(pt["thermal_coupling_overhead_kwh"]), Decimal(pt["coupled_electrical_kwh"]), sid)
            self.assertEqual(pool["weeks"][-1]["cumulative_coupled_electrical_kwh"], exp_cpl, sid)
            self.assertEqual(ded["weeks"][-1]["cumulative_coupled_electrical_kwh"], exp_cpl, sid)

            factor = Decimal(row["applied_thermal_rejection_coupling_factor"])
            if sid in ("earth-surface-rural-florida", "satellite-platform"):
                self.assertEqual(factor, Decimal("0"), sid)
            else:
                self.assertEqual(factor, THERMAL_REJECTION_ELECTRICAL_COUPLING, sid)

        # Verify dynamic parsing: mutating overlay CSV trips strict check or propagates.
        with tempfile.TemporaryDirectory() as directory:
            mod_ov = Path(directory) / "energy-thermal-overlay.csv"
            with OV_PATH.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                fieldnames = reader.fieldnames
                rows = list(reader)
            for r in rows:
                if r["site_id"] == "earth-underwater":
                    r["oce_workshop_ref_kwh_d"] = "5.5"
            with mod_ov.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ConfigError, "oce_workshop_ref_kwh_d"):
                build_workshop_campaign_bom_v1(REPO_ROOT, energy_thermal_overlay_path=mod_ov)

    def test_honest_two_tier_bom_tier1_quantified_vs_tier2_null_mass_enforcement(self):
        doc = json.loads(ROLLUP_PATH.read_text(encoding="utf-8"))
        bom = doc["honest_two_tier_bom"]
        policy = bom["tier_boundary_policy"]
        self.assertIsNone(policy["combined_tier1_plus_tier2_mass_kg"])
        self.assertTrue(policy["tier1_and_tier2_never_blended"])
        self.assertFalse(policy["tier1_r3_printed"])
        self.assertTrue(policy["tier2_all_part_mass_kg_null"])
        self.assertTrue(policy["tier2_all_print_authorized_false"])
        self.assertTrue(policy["tier2_all_sterile_fluid_path_false"])
        self.assertTrue(policy["zero_invented_r0_masses"])

        # Tier 1: 4 quantified R2 drone CAD parts.
        t1 = bom["tier_1_quantified_r2_drone_filament_bom"]
        self.assertEqual(t1["readiness_tier"], "R2")
        self.assertFalse(t1["r3_printed"])
        self.assertFalse(t1["measured_hardware_mass"])
        self.assertFalse(t1["print_authorized"])
        self.assertEqual(t1["part_count"], 4)
        self.assertEqual(t1["scrap_purge_allowance_fraction"], "0.2")
        self.assertEqual(t1["standard_spool_mass_grams"], "1000")

        kit = t1["p1_p2_commissioning_kit_per_atmospheric_site"]
        self.assertEqual(kit["pla_nominal_grams"], "25.48")
        self.assertEqual(kit["petg_nominal_grams"], "36.16")
        self.assertEqual(kit["combined_nominal_grams"], "61.64")
        self.assertEqual(kit["combined_gross_with_20pct_scrap_purge_grams"], "73.968")

        s13 = t1["per_atmospheric_site_13wk_baseline_summary"]
        self.assertEqual(s13["pla_nominal_grams"], "54.94625")
        self.assertEqual(s13["pla_gross_with_20pct_scrap_purge_grams"], "65.9355")
        self.assertEqual(s13["petg_nominal_grams"], "69.306667")
        self.assertEqual(s13["petg_gross_with_20pct_scrap_purge_grams"], "83.168")
        self.assertEqual(s13["combined_nominal_grams"], "124.252917")
        self.assertEqual(s13["combined_gross_with_20pct_scrap_purge_grams"], "149.1035")
        self.assertEqual(s13["integer_1kg_spools_to_stock_pla"], 1)
        self.assertEqual(s13["integer_1kg_spools_to_stock_petg"], 1)
        self.assertEqual(s13["integer_1kg_spools_to_stock_total"], 2)

        lip = t1["tag_enclosure_settlement_007_lip_trade_bounds"]
        self.assertFalse(lip["auto_applied"])
        self.assertFalse(lip["cad_file_modified"])
        self.assertFalse(lip["r3_printed"])
        self.assertEqual(lip["pinned_source_artifact"]["sha256"], PINNED_DRONE_S7_SPC_LIP_TRADE_SHA256)
        lip_by_id = {opt["case_id"]: opt for opt in lip["options"]}
        self.assertEqual(lip_by_id["baseline_1p20mm_0p40w"]["per_print_pla_mass_delta_grams"], "0")
        self.assertEqual(lip_by_id["min_clearing_1p30mm_0p42w"]["per_print_pla_mass_delta_grams"], "0.041405")
        self.assertEqual(lip_by_id["min_clearing_1p35mm_0p45w"]["per_print_pla_mass_delta_grams"], "0.062014")
        self.assertEqual(lip_by_id["upper_bound_1p40mm_0p45w"]["per_print_pla_mass_delta_grams"], "0.082562")
        self.assertEqual(lip_by_id["upper_bound_1p40mm_0p45w"]["campaign_13wk_total_r2_gross_grams_per_site"], "149.338802")

        # Non-atmospheric sites receive 0 Tier-1 filament & 0 spools.
        for site_row in t1["per_site_13wk_breakdown"]:
            if site_row["site_id"] in ATMOSPHERIC_DRONE_SITES:
                self.assertEqual(site_row["integer_1kg_spools_to_stock_total"], 2)
            else:
                self.assertEqual(site_row["integer_1kg_spools_to_stock_total"], 0)
                self.assertEqual(site_row["envelope_13wk_total_gross_grams"], "0")

        # Unmodeled R0 drone BOM placeholders are explicitly excluded from Tier-1 R2 totals.
        unmod = t1["unmodeled_r0_drone_bom_placeholders_excluded_from_tier1"]
        self.assertFalse(unmod["included_in_tier1_quantified_r2_totals"])
        self.assertEqual(unmod["part_count"], 3)

        # Tier 2: 10 active R0 CAP-INC concept parts MUST ALL have null mass & print_authorized=False.
        t2 = bom["tier_2_unquantified_r0_cap_inc_concept_bom"]
        self.assertEqual(t2["readiness_tier"], "R0")
        self.assertEqual(t2["mass_status"], TIER2_MASS_STATUS)
        self.assertIsNone(t2["tier_2_total_mass_kg"])
        self.assertIsNone(t2["tier_2_spool_count"])
        self.assertFalse(t2["print_authorized"])
        self.assertFalse(t2["sterile_fluid_path"])
        self.assertEqual(t2["active_part_count"], 10)
        for part in t2["parts"]:
            self.assertEqual(part["readiness"], "R0")
            self.assertIsNone(part["part_mass_kg"])
            self.assertIsNone(part["part_mass_g"])
            self.assertIsNone(part["scrap_allowance_kg"])
            self.assertIsNone(part["spool_count"])
            self.assertEqual(part["mass_status"], "unquantified_r0_concept_only")
            self.assertFalse(part["print_authorized"])
            self.assertFalse(part["sterile_fluid_path"])
            self.assertFalse(part["cad_model_exists"])

        # Validator MUST reject invented mass or print_authorized=True or sterile_fluid_path=True on Tier 2!
        scenario, scenario_sha = load_scenario(SCENARIO_V7_PATH)
        self.assertEqual(validate_workshop_campaign_bom_v1(doc, scenario, scenario_sha), [])

        bad_mass = copy.deepcopy(doc)
        bad_mass["honest_two_tier_bom"]["tier_2_unquantified_r0_cap_inc_concept_bom"]["parts"][0]["part_mass_kg"] = "0.25"
        self.assertTrue(validate_workshop_campaign_bom_v1(bad_mass, scenario, scenario_sha))

        bad_auth = copy.deepcopy(doc)
        bad_auth["honest_two_tier_bom"]["tier_2_unquantified_r0_cap_inc_concept_bom"]["parts"][0]["print_authorized"] = True
        self.assertTrue(validate_workshop_campaign_bom_v1(bad_auth, scenario, scenario_sha))

        bad_sterile = copy.deepcopy(doc)
        bad_sterile["honest_two_tier_bom"]["tier_2_unquantified_r0_cap_inc_concept_bom"]["parts"][0]["sterile_fluid_path"] = True
        self.assertTrue(validate_workshop_campaign_bom_v1(bad_sterile, scenario, scenario_sha))

        bad_blend = copy.deepcopy(doc)
        bad_blend["honest_two_tier_bom"]["tier_boundary_policy"]["combined_tier1_plus_tier2_mass_kg"] = "0.149104"
        self.assertTrue(validate_workshop_campaign_bom_v1(bad_blend, scenario, scenario_sha))

    def test_standing_boundaries_host_path_rejection_and_symlink_safety(self):
        doc = json.loads(ROLLUP_PATH.read_text(encoding="utf-8"))
        scenario, scenario_sha = load_scenario(SCENARIO_V7_PATH)

        for leaked_prefix in ("/" + "workspace/", "/" + "home/vscode/"):
            bad = copy.deepcopy(doc)
            bad["disclaimer"] = f"leaked {leaked_prefix}path"
            errs = validate_workshop_campaign_bom_v1(bad, scenario, scenario_sha)
            self.assertTrue(any(leaked_prefix in e for e in errs), leaked_prefix)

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
                build_workshop_campaign_bom_v1(root_copy)

        # Symlink outputs must be rejected.
        with tempfile.TemporaryDirectory() as directory:
            real_target = Path(directory) / "real.json"
            real_target.write_text("{}", encoding="utf-8")
            link_path = Path(directory) / "link.json"
            os.symlink(real_target, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_workshop_campaign_bom_v1(doc, link_path)
            real_dir = Path(directory) / "real-dir"
            real_dir.mkdir()
            link_dir = Path(directory) / "link-dir"
            os.symlink(real_dir, link_dir)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_workshop_campaign_bom_v1_outputs(doc, link_dir)

    def test_cli_check_validation_zero_host_paths_and_zero_scad_in_package(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_file = tmp / "workshop-campaign-energy-and-bom-rollup.json"
            proc = _run_cli("workshop-campaign-bom-v1", "--out", out_file, "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(out_file.read_bytes(), ROLLUP_PATH.read_bytes())
            self.assertEqual(proc.stdout.encode("utf-8"), ROLLUP_PATH.read_bytes())

            out_dir = tmp / "dir-run"
            proc_d = _run_cli("workshop-campaign-bom-v1", "--output-dir", out_dir, "--json")
            self.assertEqual(proc_d.returncode, 0, proc_d.stderr)
            self.assertEqual((out_dir / "result.json").read_bytes(), ROLLUP_PATH.read_bytes())

        env = os.environ.copy()
        env["PYTHONPATH"] = str(REPO_ROOT / "src")
        chk = subprocess.run(
            [sys.executable, "-B", "-m", "open_construction_equipment.workshop_campaign_bom_v1", "check"],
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
            "docs/settlement-007-campaign-bom.md",
            "docs/settlement-007.md",
            "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json",
            "examples/settlement-007/hub/task-assignments.csv",
            "examples/settlement-007/hub/site-summary.csv",
            "examples/settlement-007/hub/counterfactual-cap-inc.csv",
            "examples/settlement-007/hub/energy-thermal-overlay.csv",
            "src/open_construction_equipment/workshop_campaign_bom_v1.py",
        ):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            text = path.read_text(encoding="utf-8")
            self.assertFalse(_false_owner_attribution(text), rel)
            self.assertNotIn("/" + "workspace/", text, rel)
            self.assertNotIn("/" + "home/vscode/", text, rel)

        # Confirm strictly 0 .scad files in pyproject.toml data-files or src/.
        with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)
        data_files = project["tool"]["setuptools"]["data-files"]
        scad_entries = [
            pattern
            for patterns in data_files.values()
            for pattern in patterns
            if pattern.endswith(".scad")
        ]
        self.assertEqual(scad_entries, [])
        self.assertEqual(list((REPO_ROOT / "src").rglob("*.scad")), [])

        report = validate_repository(REPO_ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["workshopCampaignBomV1Checked"], 1)
        self.assertEqual(report["settlement007Checked"], 1)

    @unittest.skipUnless(
        (SIBLING_HUB_ALLOC_DIR / "allocation.json").is_file(),
        "sibling habitat-resource-sandbox settlement-007 allocation absent",
    )
    def test_sibling_hub_and_drone_pin_parity(self):
        hub_alloc = (SIBLING_HUB_ALLOC_DIR / "allocation.json").read_bytes()
        self.assertEqual(len(hub_alloc), PINNED_PHASE3_S7_ALLOCATION_JSON_BYTES)
        self.assertEqual(sha256_bytes(hub_alloc), PINNED_PHASE3_S7_ALLOCATION_JSON_SHA256)

        for local_path, name in (
            (TA_PATH, "task-assignments.csv"),
            (SS_PATH, "site-summary.csv"),
            (CF_PATH, "counterfactual-cap-inc.csv"),
            (OV_PATH, "energy-thermal-overlay.csv"),
        ):
            self.assertEqual(local_path.read_bytes(), (SIBLING_HUB_ALLOC_DIR / name).read_bytes(), name)

        if (SIBLING_DRONE_REPO / "examples/settlement-007/r3-spc-batch-and-lip-trade.json").is_file():
            drone_s7 = (SIBLING_DRONE_REPO / "examples/settlement-007/r3-spc-batch-and-lip-trade.json").read_bytes()
            self.assertEqual(len(drone_s7), PINNED_DRONE_S7_SPC_LIP_TRADE_BYTES)
            self.assertEqual(sha256_bytes(drone_s7), PINNED_DRONE_S7_SPC_LIP_TRADE_SHA256)
            drone_r = (SIBLING_DRONE_REPO / "fabrication/readiness.json").read_bytes()
            self.assertEqual(len(drone_r), PINNED_DRONE_READINESS_BYTES)
            self.assertEqual(sha256_bytes(drone_r), PINNED_DRONE_READINESS_SHA256)


if __name__ == "__main__":
    unittest.main()

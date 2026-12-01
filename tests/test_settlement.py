# SPDX-License-Identifier: Apache-2.0
import copy
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment.agriculture_support import (
    agriculture_support_json,
    export_agriculture_support,
)
from open_construction_equipment.bunker import (
    component_manifest_export,
    component_manifest_json,
    construction_energy_json,
    gate_evidence_ledger_export,
    gate_evidence_ledger_json,
    load_bunker_input,
    load_bunker_registers,
    load_bunker_site,
    plan_bunker,
)
from open_construction_equipment.config import ConfigError
from open_construction_equipment.operations_handoff import (
    build_operating_handoff,
    canonical_component_manifest_sha256,
    load_operating_handoff_input,
    operating_handoff_json,
)
from open_construction_equipment.settlement import (
    CANONICAL_RESOURCES,
    CONTRIBUTION_SCHEMA,
    FABRICATION_YARD_ROLLUP_SCHEMA,
    GENERATED_BY_COMMAND,
    PINNED_SCENARIO_SHA256,
    REPO_NAME,
    REQUIRED_CONTRIBUTION_KEYS,
    ZONE_ID,
    build_fabrication_yard_rollup,
    build_settlement_contribution,
    canonical_json_bytes,
    load_settlement_scenario,
    sha256_bytes,
    validate_settlement_contribution,
    write_settlement_contribution,
)
from open_construction_equipment.validation import repository_root, validate_repository

ROOT = repository_root()
SCENARIO_PATH = ROOT / "examples/settlement-001/scenario.json"
CONTRIBUTION_PATH = ROOT / "examples/settlement-001/contribution.json"
HUB_VALIDATOR_PATH = ROOT.parent / "habitat-resource-sandbox/settlement.py"

PINNED_SCENARIO_BYTES = 6432
PINNED_CONTRIBUTION_BYTES = 10197
PINNED_CONTRIBUTION_SHA256 = "12ecab632b3105eb03a3e8ae3d1952c0a1f88811522ba7bb356bd9d53c7c939d"

# Existing pinned outputs that must remain byte-identical
PINNED_AGRICULTURE_SUPPORT_SHA256 = "362ae091f82de71cf81473ea8954ed34df038efd8d9fe9fe6449bef4c33f4c71"
PINNED_OPERATING_HANDOFF_SHA256 = "cd786bfc00b591bac2b99f91e0ee49a9f045fa40496e003c9fe40da2fbb15dd7"
PINNED_COMPONENT_MANIFEST_SHA256 = "e295a1fd6c7e1519a96bbef4bf86736b5f6d16b393f0f9151eaa8df93b44c736"
PINNED_CONSTRUCTION_ENERGY_SHA256 = "ff2c4115ba7adb5146dc4126fcc92994bfe9d7e89b3a9c9523ed1c2ddc858bac"
PINNED_GATE_LEDGER_SHA256 = "a8d1800b4ff605923e5f2cfe3a70ff8ff64374f57fd1633fe45ee5bb6025f958"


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


class SettlementContributionTests(unittest.TestCase):
    def test_vendored_scenario_byte_size_and_sha256_pin(self):
        raw = SCENARIO_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_SCENARIO_BYTES)
        self.assertEqual(sha256_bytes(raw), PINNED_SCENARIO_SHA256)
        scenario, digest = load_settlement_scenario(SCENARIO_PATH)
        self.assertEqual(digest, PINNED_SCENARIO_SHA256)
        self.assertEqual(scenario["scenario_id"], "settlement-001")
        self.assertTrue(scenario["synthetic"])

    def test_deterministic_emitter_matches_committed_contribution_bytes_and_sha256(self):
        rollup_a, contrib_a = build_settlement_contribution(ROOT, scenario_path=SCENARIO_PATH)
        rollup_b, contrib_b = build_settlement_contribution(ROOT, scenario_path=SCENARIO_PATH)
        bytes_a = canonical_json_bytes(contrib_a)
        bytes_b = canonical_json_bytes(contrib_b)
        self.assertEqual(bytes_a, bytes_b)
        self.assertEqual(canonical_json_bytes(rollup_a), canonical_json_bytes(rollup_b))

        committed = CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(committed, bytes_a)
        self.assertEqual(len(committed), PINNED_CONTRIBUTION_BYTES)
        self.assertEqual(sha256_bytes(committed), PINNED_CONTRIBUTION_SHA256)
        self.assertEqual(rollup_a["contribution_pin"]["sha256"], PINNED_CONTRIBUTION_SHA256)
        self.assertEqual(rollup_a["contribution_pin"]["bytes"], PINNED_CONTRIBUTION_BYTES)

    def test_contribution_schema_resources_services_and_gates_invariants(self):
        scenario, scenario_sha = load_settlement_scenario(SCENARIO_PATH)
        committed = json.loads(CONTRIBUTION_PATH.read_text(encoding="utf-8"))
        self.assertEqual(validate_settlement_contribution(committed, scenario, scenario_sha), [])

        self.assertEqual(set(committed.keys()), REQUIRED_CONTRIBUTION_KEYS)
        self.assertEqual(committed["schema"], CONTRIBUTION_SCHEMA)
        self.assertEqual(committed["scenario_id"], "settlement-001")
        self.assertEqual(committed["scenario_sha256"], PINNED_SCENARIO_SHA256)
        self.assertEqual(committed["repo"], REPO_NAME)
        self.assertEqual(committed["zone_id"], ZONE_ID)
        self.assertEqual(committed["site"], "earth-subsurface")
        self.assertIs(committed["synthetic"], True)
        self.assertEqual(committed["generated_by"], GENERATED_BY_COMMAND)

        resources = committed["resources"]
        self.assertEqual([r["resource"] for r in resources], list(CANONICAL_RESOURCES))
        by_res = {r["resource"]: r for r in resources}

        expected_derived = {
            "electricity_kwh_per_day": 8.380952,
            "floor_area_m2": 192.0,
            "crew_hours_per_day": 2.171429,
            "robot_hours_per_day": 1.0,
        }
        expected_not_assessed = {
            "water_l_per_day",
            "drone_flight_minutes_per_day",
            "oxygen_kg_per_day",
            "consumables_kg_per_day",
            "food_kcal_per_day",
        }
        for name, expected_val in expected_derived.items():
            entry = by_res[name]
            self.assertEqual(entry["direction"], "demand")
            self.assertEqual(entry["status"], "derived")
            self.assertEqual(entry["value"], expected_val)
        for name in expected_not_assessed:
            entry = by_res[name]
            self.assertEqual(entry["direction"], "demand")
            self.assertEqual(entry["status"], "not_assessed")
            self.assertIsNone(entry["value"])

        services = committed["services"]
        svc_index = {(s["service_id"], s["direction"]): s for s in services}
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
        self.assertIsNone(svc_index[("equipment_maintenance", "provides")]["counterpart_zone"])
        fab_svc = svc_index[("fabrication_bay_time", "provides")]
        self.assertIsNone(fab_svc["counterpart_zone"])
        self.assertIn("humanoid robot", fab_svc["description"].lower())
        self.assertIn("drone", fab_svc["description"].lower())
        self.assertIn("machinery", fab_svc["description"].lower())
        self.assertEqual(svc_index[("power_and_water_utilities", "needs")]["counterpart_zone"], "life-support")
        self.assertEqual(svc_index[("robot_labor", "needs")]["counterpart_zone"], "robotics-bay")
        self.assertEqual(svc_index[("aerial_inspection", "needs")]["counterpart_zone"], "drone-ops")
        self.assertEqual(svc_index[("crew_training", "needs")]["counterpart_zone"], "training-center")

        gates_joined = " ".join(committed["gates"])
        self.assertIn("BG-001..015", gates_joined)
        self.assertIn("UNRESOLVED", gates_joined)
        self.assertIn("not_assessed", gates_joined)
        self.assertIn("SIMULATION ONLY", gates_joined)

    def test_fabrication_yard_rollup_links_gates_agriculture_and_bay_declarations(self):
        rollup = build_fabrication_yard_rollup(ROOT, scenario_path=SCENARIO_PATH)
        self.assertEqual(rollup["schema"], FABRICATION_YARD_ROLLUP_SCHEMA)
        self.assertIs(rollup["simulation_only"], True)
        self.assertIs(rollup["synthetic"], True)
        self.assertIs(rollup["constructionAuthorized"], False)
        self.assertIs(rollup["constructionBlocked"], True)
        self.assertIs(rollup["nonHabitable"], True)
        self.assertIs(rollup["habitable"], False)
        self.assertIs(rollup["physical_operation_authorized"], False)
        self.assertIs(rollup["physicalValidationPerformed"], False)
        self.assertIs(rollup["fabricationRelease"], False)
        self.assertIs(rollup["agronomic_claim_allowed"], False)
        self.assertIs(rollup["one_time_construction_energy_included"], False)
        self.assertEqual(rollup["sustainability"], "not_assessed")

        gates = rollup["bunker_construction_gates"]
        self.assertEqual(gates["human_gates_total"], 15)
        self.assertEqual(gates["human_gates_resolved"], 0)
        self.assertTrue(gates["all_human_gates_unresolved"])
        self.assertEqual(gates["unresolved_human_gate_ids"], [f"BG-{n:03d}" for n in range(1, 16)])
        self.assertEqual(gates["gate_evidence_ledger_sha256"], PINNED_GATE_LEDGER_SHA256)
        self.assertEqual(gates["component_manifest_sha256"], PINNED_COMPONENT_MANIFEST_SHA256)

        ag_link = rollup["agriculture_support_link"]
        self.assertEqual(ag_link["result_sha256"], PINNED_AGRICULTURE_SUPPORT_SHA256)
        self.assertFalse(ag_link["farm_energy_ledger_joined"])
        self.assertEqual(ag_link["task_windows_total"], 5)

        decls = {d["capability_id"]: d for d in rollup["fabrication_bay_capacity_declarations"]}
        self.assertEqual(
            set(decls.keys()),
            {"oce_machinery_parts", "humanoid_robot_parts", "drone_airframe_and_mount_parts"},
        )
        for decl in decls.values():
            self.assertEqual(decl["service_id"], "fabrication_bay_time")
            self.assertTrue(decl["synthetic"])
            self.assertTrue(decl["simulation_only"])
            self.assertFalse(decl["construction_authorized"])
            self.assertFalse(decl["fabrication_release"])
            self.assertIsNone(decl["daily_allocated_bay_hours"])
            self.assertIsNone(decl["daily_consumables_kg"])
        self.assertEqual(decls["humanoid_robot_parts"]["linked_interface_ids"], ["RI-015", "RI-019", "RI-020"])

    def test_validation_rejects_mutations_and_privacy_violations(self):
        scenario, scenario_sha = load_settlement_scenario(SCENARIO_PATH)
        _, contrib = build_settlement_contribution(ROOT, scenario_path=SCENARIO_PATH)

        bad_sha = copy.deepcopy(contrib)
        bad_sha["scenario_sha256"] = "0" * 64
        self.assertTrue(any("mismatch" in e for e in validate_settlement_contribution(bad_sha, scenario, scenario_sha)))

        imputed = copy.deepcopy(contrib)
        for item in imputed["resources"]:
            if item["resource"] == "water_l_per_day":
                item["value"] = 5.0
        self.assertTrue(any("must be null" in e for e in validate_settlement_contribution(imputed, scenario, scenario_sha)))

        missing_res = copy.deepcopy(contrib)
        missing_res["resources"] = [r for r in missing_res["resources"] if r["resource"] != "food_kcal_per_day"]
        self.assertTrue(any("missing: food_kcal_per_day" in e for e in validate_settlement_contribution(missing_res, scenario, scenario_sha)))

        private_leak = copy.deepcopy(contrib)
        private_leak["gates"].append("Located at GPS 29.6516 -82.3248")
        self.assertTrue(
            any("prohibited location" in e for e in validate_settlement_contribution(private_leak, scenario, scenario_sha))
        )

        private_key = copy.deepcopy(contrib)
        private_key["latitude"] = 29.6516
        self.assertTrue(
            any("private location" in e for e in validate_settlement_contribution(private_key, scenario, scenario_sha))
        )

        with self.assertRaises(ConfigError):
            build_fabrication_yard_rollup(ROOT, scenario_path=SCENARIO_PATH, site="unknown-site")

    def test_resolved_bg_gate_fails_closed(self):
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
            with self.assertRaises(ConfigError):
                build_settlement_contribution(root_copy, scenario_path=root_copy / "examples/settlement-001/scenario.json")

    def test_symlink_output_path_rejected(self):
        _, contrib = build_settlement_contribution(ROOT, scenario_path=SCENARIO_PATH)
        with tempfile.TemporaryDirectory() as directory:
            real_target = Path(directory) / "real.json"
            real_target.write_text("{}", encoding="utf-8")
            link_path = Path(directory) / "link.json"
            os.symlink(real_target, link_path)
            with self.assertRaisesRegex(ConfigError, "symlink"):
                write_settlement_contribution(contrib, link_path)

    def test_cli_settlement_out_and_output_dir_are_deterministic(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_file = tmp / "contrib.json"
            proc_out = _run_cli("settlement", "--scenario", SCENARIO_PATH, "--out", out_file, "--json")
            self.assertEqual(proc_out.returncode, 0, proc_out.stderr)
            self.assertEqual(out_file.read_bytes(), CONTRIBUTION_PATH.read_bytes())
            self.assertEqual(proc_out.stdout.encode("utf-8"), CONTRIBUTION_PATH.read_bytes())

            dir_a = tmp / "run-a"
            dir_b = tmp / "run-b"
            proc_a = _run_cli("settlement", "--output-dir", dir_a, "--json")
            proc_b = _run_cli("settlement", "--output-dir", dir_b, "--json")
            self.assertEqual(proc_a.returncode, 0, proc_a.stderr)
            self.assertEqual(proc_b.returncode, 0, proc_b.stderr)
            self.assertEqual((dir_a / "result.json").read_bytes(), (dir_b / "result.json").read_bytes())
            self.assertEqual((dir_a / "contribution.json").read_bytes(), CONTRIBUTION_PATH.read_bytes())
            self.assertEqual((dir_a / "result.json").read_text(encoding="utf-8"), proc_a.stdout)

    def test_existing_pinned_outputs_remain_byte_identical(self):
        ag = export_agriculture_support(
            ROOT / "examples/operations/synthetic-agriculture-support-tasks.json",
            ROOT / "projects/bunker01/construction/quality-gates.csv",
        )
        ag_bytes = agriculture_support_json(ag).encode("utf-8")
        self.assertEqual(sha256_bytes(ag_bytes), PINNED_AGRICULTURE_SUPPORT_SHA256)

        bunker_model = load_bunker_input(ROOT / "examples/bunker/synthetic-bunker01.json")
        registers = load_bunker_registers(
            ROOT / "projects/bunker01/construction/work-breakdown.csv",
            ROOT / "projects/bunker01/construction/quality-gates.csv",
            ROOT / "projects/bunker01/construction/fleet-register.csv",
        )
        site = load_bunker_site(ROOT / "projects/bunker01/site-inputs.json")
        bunker_plan = plan_bunker(bunker_model, registers, site)
        manifest_bytes = component_manifest_json(component_manifest_export(bunker_model, registers)).encode("utf-8")
        energy_bytes = construction_energy_json(bunker_plan["constructionEnergy"]).encode("utf-8")
        ledger_bytes = gate_evidence_ledger_json(
            gate_evidence_ledger_export(registers, ROOT / "projects/bunker01/construction/quality-gates.csv")
        ).encode("utf-8")
        self.assertEqual(sha256_bytes(manifest_bytes), PINNED_COMPONENT_MANIFEST_SHA256)
        self.assertEqual(sha256_bytes(energy_bytes), PINNED_CONSTRUCTION_ENERGY_SHA256)
        self.assertEqual(sha256_bytes(ledger_bytes), PINNED_GATE_LEDGER_SHA256)

        manifest_sha = canonical_component_manifest_sha256(
            ROOT / "examples/bunker/synthetic-bunker01.json",
            ROOT / "projects/bunker01/construction/work-breakdown.csv",
            ROOT / "projects/bunker01/construction/quality-gates.csv",
            ROOT / "projects/bunker01/construction/fleet-register.csv",
        )
        oh = build_operating_handoff(
            load_operating_handoff_input(ROOT / "examples/operations/synthetic-operating-handoff.json"),
            component_manifest_sha256=manifest_sha,
            work_breakdown=ROOT / "projects/bunker01/construction/work-breakdown.csv",
        )
        self.assertEqual(sha256_bytes(operating_handoff_json(oh).encode("utf-8")), PINNED_OPERATING_HANDOFF_SHA256)

    def test_repository_validation_reports_settlement_counter(self):
        report = validate_repository(ROOT)
        self.assertEqual(report["status"], "passed", report["errors"])
        self.assertEqual(report["settlementContributionChecked"], 1)

    @unittest.skipUnless(HUB_VALIDATOR_PATH.is_file(), f"sibling hub validator absent at {HUB_VALIDATOR_PATH}")
    def test_optional_hub_validator_accepts_committed_contribution(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(HUB_VALIDATOR_PATH),
                "validate-contribution",
                str(CONTRIBUTION_PATH),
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

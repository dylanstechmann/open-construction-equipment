# SPDX-License-Identifier: Apache-2.0
"""Single offline verification entry point for a clean checkout."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def run(command: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(command), flush=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT / "src"), env.get("PYTHONPATH"))))
    return subprocess.run(command, cwd=ROOT, env=env, text=True, capture_output=capture, check=False)


def require(result: subprocess.CompletedProcess[str], label: str) -> str:
    if result.returncode != 0:
        if result.stdout:
            print(result.stdout, file=sys.stderr)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"{label} failed with exit {result.returncode}")
    return result.stdout


def static_openscad_check() -> str:
    sources = sorted((ROOT / "hardware/ctl01/cad").glob("*.scad")) + sorted((ROOT / "projects/bunker01/cad").glob("*.scad"))
    for source in sources:
        text = source.read_text(encoding="utf-8")
        for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")):
            if text.count(opening) != text.count(closing):
                raise RuntimeError(f"static OpenSCAD delimiter check failed: {source}")
    if shutil.which("openscad") is None:
        return f"OpenSCAD unavailable; {len(sources)} sources passed static delimiter checks; rendering not run (optional)."
    return f"OpenSCAD is installed but rendering is not required by the offline gate; {len(sources)} sources passed static delimiter checks."


def run_twice_and_compare(
    command: list[str], artifact_names: tuple[str, ...], label: str
) -> tuple[bytes, ...]:
    """Run one JSON command in isolated directories and compare every artifact."""

    runs: list[tuple[bytes, ...]] = []
    for suffix in ("a", "b"):
        directory = ROOT / "builds/check" / f"{label}-{suffix}"
        expanded = [part.replace("{output}", str(directory)) for part in command]
        stdout = require(run(expanded, capture=True), f"{label} {suffix}")
        result_path = directory / "result.json"
        if not result_path.is_file() or result_path.read_bytes() != stdout.encode("utf-8"):
            raise RuntimeError(f"{label} {suffix} result.json does not match JSON stdout")
        payloads = tuple((directory / name).read_bytes() for name in artifact_names)
        runs.append(payloads)
    if runs[0] != runs[1]:
        raise RuntimeError(f"deterministic {label} outputs differ")
    print(f"Deterministic {label}: {', '.join(artifact_names)} byte-identical")
    return runs[0]


def run_json_twice(command: list[str], label: str) -> str:
    """Run a stdout-only JSON command twice and compare exact encoded bytes."""
    outputs = []
    for suffix in ("a", "b"):
        stdout = require(run(command, capture=True), f"{label} {suffix}")
        json.loads(stdout)
        outputs.append(stdout.encode("utf-8"))
    if outputs[0] != outputs[1]:
        raise RuntimeError(f"deterministic {label} stdout JSON differs")
    print(f"Deterministic {label} stdout JSON: byte-identical")
    return outputs[0].decode("utf-8")


def validate_generated_cad_sources(scene, output_dir: Path | None = None) -> None:
    """Check pure/emitted CAD text without importing or executing external tools."""

    from open_construction_equipment.cad_blender import (
        export_wavefront,
        generate_blender_python,
        generate_freecad_python,
        generate_mujoco_mjcf,
        generate_openscad,
    )

    obj, mtl = export_wavefront(scene)
    generated = {
        "scene.obj": obj,
        "scene.mtl": mtl,
        "blender_scene.py": generate_blender_python(scene),
        "ctl01_bunker_physics.xml": generate_mujoco_mjcf(scene),
        "scene.scad": generate_openscad(scene),
        "scene_freecad.py": generate_freecad_python(scene),
    }
    if output_dir is not None:
        for name, expected in generated.items():
            if (output_dir / name).read_text(encoding="utf-8") != expected:
                raise RuntimeError(f"emitted CAD content differs from pure generator: {name}")
    if "mtllib scene.mtl\n" not in generated["scene.obj"]:
        raise RuntimeError("generated OBJ lacks mtllib scene.mtl")
    ET.fromstring(generated["ctl01_bunker_physics.xml"])
    compile(generated["blender_scene.py"], "blender_scene.py", "exec")
    compile(generated["scene_freecad.py"], "scene_freecad.py", "exec")
    openscad = generated["scene.scad"]
    for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")):
        if openscad.count(opening) != openscad.count(closing):
            raise RuntimeError("generated scene.scad has unbalanced delimiters")


def main() -> int:
    require(run([sys.executable, "-m", "compileall", "-q", "src", "tests", "tools", "firmware/ctl01"]), "Python compile")
    require(run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]), "Python tests")
    validation = run_json_twice(
        [sys.executable, "-m", "open_construction_equipment", "validate", "--json"], "validate",
    )
    print(json.dumps(json.loads(validation), indent=2, sort_keys=True))
    for command_name in ("maintenance", "bom"):
        run_json_twice(
            [sys.executable, "-m", "open_construction_equipment", command_name, "--json"], command_name,
        )
    outputs = []
    for name in ("demo-a", "demo-b"):
        directory = ROOT / "builds/check" / name
        result = require(run([sys.executable, "-m", "open_construction_equipment", "simulate", "--output-dir", str(directory), "--json"], capture=True), f"demo {name}")
        report = json.loads(result)
        if report["status"] != "succeeded":
            raise RuntimeError(f"demo {name} did not succeed: {report['finalReasons']}")
        outputs.append(((directory / "result.json").read_bytes(), (directory / "trajectory.svg").read_bytes()))
        print(f"Demo {name}: {report['status']}; {report['metrics']['duration_s']:.1f} s; goal error {report['metrics']['finalGoalError_m']:.3f} m")
    if outputs[0] != outputs[1]:
        raise RuntimeError("deterministic demo outputs differ")
    print("Deterministic demo JSON and SVG: byte-identical")
    analysis_outputs = []
    for name in ("analysis-a", "analysis-b"):
        directory = ROOT / "builds/check" / name
        result = require(run([sys.executable, "-m", "open_construction_equipment", "analyze",
                              "--output-dir", str(directory), "--json"], capture=True), f"analysis {name}")
        report = json.loads(result)
        if (report["analysisId"] != "AN-LC-001A" or report["acceptanceStatus"] != "NOT_ASSESSED"
                or report["reviewStatus"] != "UNREVIEWED" or report["physicalValidationPerformed"]):
            raise RuntimeError(f"analysis {name} has an invalid identity/status")
        analysis_outputs.append((directory / "result.json").read_bytes())
    if analysis_outputs[0] != analysis_outputs[1]:
        raise RuntimeError("deterministic analysis outputs differ")
    print("Deterministic AN-LC-001A result JSON: byte-identical; UNREVIEWED; acceptance NOT_ASSESSED")
    bunker_outputs = []
    for name in ("bunker-a", "bunker-b"):
        directory = ROOT / "builds/check" / name
        result = require(run([sys.executable, "-m", "open_construction_equipment", "bunker",
                              "--output-dir", str(directory), "--json"], capture=True), f"bunker {name}")
        report = json.loads(result)
        if (report["projectId"] != "BUNKER-01" or report["constructionAuthorized"]
                or report["physicalValidationPerformed"]
                or report["readinessStatus"] != "BLOCKED_UNRESOLVED_HUMAN_GATES"
                or len(report["unresolvedGateIds"]) != 15):
            raise RuntimeError(f"bunker {name} has an invalid identity/status")
        energy_path = directory / "construction-energy.json"
        if not energy_path.is_file():
            raise RuntimeError(f"bunker {name} did not write construction-energy.json")
        energy_report = json.loads(energy_path.read_text(encoding="utf-8"))
        unknown_packages = [row for row in energy_report["workPackages"] if row["estimateStatus"] == "UNKNOWN"]
        unknown_fleet = [row for row in energy_report["fleet"] if row["estimateStatus"] == "UNKNOWN"]
        if (energy_report != report["constructionEnergy"]
                or energy_report["modeledOnlySubtotal_kWh"] != 246
                or len(energy_report["assumptions"]) != 8 or len(unknown_packages) != 14
                or len(unknown_fleet) != 1 or unknown_fleet[0]["fleetId"] != "BF-006"
                or any(row["electricEnergy_kWh"] is not None for row in unknown_packages + unknown_fleet)
                or energy_report["habitatDailyOperatingDemandIncluded"]):
            raise RuntimeError(f"bunker {name} has invalid construction-energy coverage or scope")
        manifest_bytes = (directory / "component-manifest.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        unknown_ids = sorted(row["packageId"] for row in unknown_packages) + [
            row["fleetId"] for row in unknown_fleet
        ]
        if (manifest["constructionAuthorized"] or manifest["physicalValidationPerformed"]
                or manifest["habitatDailyOperatingDemandIncluded"]
                or manifest["unknownEnergyIds"] != sorted(unknown_ids)):
            raise RuntimeError(f"bunker {name} has invalid component manifest coverage or scope")
        resource_path = directory / "construction-resources.json"
        resource_bytes = resource_path.read_bytes()
        resources = json.loads(resource_bytes)
        if (resources["constructionAuthorized"] or resources["physicalValidationPerformed"]
                or resources["habitatDailyOperatingDemandIncluded"]
                or resources["status"] != "SYNTHETIC_UNREVIEWED"
                or resources["resourceScope"] != "ONE_TIME_CONSTRUCTION_ONLY"
                or resources["readinessStatus"] != "BLOCKED_UNRESOLVED_HUMAN_GATES"
                or resources["unresolvedGateIds"] != report["unresolvedGateIds"]
                or resources["quantities"] != report["quantities"]
                or resources["constructionEnergy"] != energy_report
                or resources["constructionEnergy"] != report["constructionEnergy"]
                or resources["planRevision"] != energy_report["sources"][0]["revision"]):
            raise RuntimeError(f"bunker {name} has invalid construction-resource reconciliation or scope")
        bunker_outputs.append((
            (directory / "result.json").read_bytes(), (directory / "schedule.svg").read_bytes(),
            energy_path.read_bytes(), manifest_bytes, resource_bytes,
        ))
    if bunker_outputs[0] != bunker_outputs[1]:
        raise RuntimeError("deterministic bunker outputs differ")
    print("Deterministic BUNKER-01 result, schedule, energy, manifest and resource outputs: byte-identical; "
          "246 kWh modeled subtotal; 14 package and one fleet unknowns; construction BLOCKED")
    multilevel_outputs = []
    for name in ("bunker-multilevel-a", "bunker-multilevel-b"):
        directory = ROOT / "builds/check" / name
        result = require(run([sys.executable, "-m", "open_construction_equipment", "bunker",
                              "--multilevel", "--output-dir", str(directory), "--json"], capture=True),
                         f"bunker multilevel {name}")
        report = json.loads(result)
        if (report["constructionAuthorized"] or report["physicalValidationPerformed"]
                or report["readinessStatus"] != "BLOCKED_UNRESOLVED_HUMAN_GATES"
                or len(report["unresolvedGateIds"]) != 15):
            raise RuntimeError(f"bunker multilevel {name} has an invalid identity/status")
        multilevel_path = directory / "construction-resources-multilevel.json"
        if not multilevel_path.is_file():
            raise RuntimeError(f"bunker multilevel {name} did not write construction-resources-multilevel.json")
        multilevel = json.loads(multilevel_path.read_text(encoding="utf-8"))
        if (multilevel["exportId"] != "BUNKER-01-CONSTRUCTION-RESOURCES-MULTILEVEL"
                or multilevel["levelCount"] != 3
                or len(multilevel["quantities"]["multilevel"]["levels"]) != 3
                or multilevel["quantities"]["multilevel"]["liftShaft"]["servedLevelCount"] != 3
                or multilevel["quantities"]["multilevel"]["egressStair"]["flightCount"] != 3
                or multilevel["verticalTransportEnergy"]["estimateStatus"] != "MODELED_SYNTHETIC"
                or multilevel["verticalTransportEnergy"]["modeledOnlyTotal_kWh"] != 12
                or multilevel["constructionEnergy"]["unknownWorkPackageCount"] != 14
                or multilevel["constructionEnergy"]["unknownFleetIds"] != ["BF-006"]
                or multilevel["constructionAuthorized"] or multilevel["physicalValidationPerformed"]
                or multilevel["habitable"] or not multilevel["nonHabitable"]
                or not multilevel["constructionBlocked"]):
            raise RuntimeError(f"bunker multilevel {name} has invalid multilevel coverage or scope")
        multilevel_outputs.append(multilevel_path.read_bytes())
    if multilevel_outputs[0] != multilevel_outputs[1]:
        raise RuntimeError("deterministic bunker multilevel outputs differ")
    print("Deterministic BUNKER-01 multilevel resource output: byte-identical; 3 levels; "
          "12 kWh separate vertical-transport allowance; construction BLOCKED")
    gate_ledger_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "bunker", "--gate-evidence-ledger",
         "--output-dir", "{output}", "--json"],
        ("result.json", "schedule.svg", "construction-energy.json", "component-manifest.json",
         "construction-resources.json", "gate-evidence-ledger.json"),
        "bunker-gate-ledger",
    )
    if gate_ledger_payloads[:5] != bunker_outputs[0]:
        raise RuntimeError("bunker --gate-evidence-ledger altered the default five artifacts")
    gate_ledger = json.loads(gate_ledger_payloads[5])
    expected_gate_ids = [f"BG-{number:03d}" for number in range(1, 16)]
    if (gate_ledger["schema"] != "open-construction-equipment/bunker-gate-evidence-ledger/1"
            or gate_ledger["construction_authorized"] or gate_ledger["physical_validation_performed"]
            or gate_ledger["acceptance_performed"] or gate_ledger["human_gates_total"] != 15
            or gate_ledger["human_gates_resolved"] != 0
            or not gate_ledger["all_human_gates_unresolved"]
            or gate_ledger["unresolved_human_gate_ids"] != expected_gate_ids
            or [row["gate_id"] for row in gate_ledger["gates"]] != expected_gate_ids
            or any(row["status"] != "UNRESOLVED" or row["acceptance_performed"]
                   or row["construction_authorized"] for row in gate_ledger["gates"])):
        raise RuntimeError("bunker gate-evidence ledger has invalid rows or a claimed resolution")
    print("Deterministic BUNKER-01 gate-evidence ledger: byte-identical; 15 unresolved BG gates; "
          "acceptance_performed=false; default five artifacts byte-identical")
    physics_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "physics", "--output-dir", "{output}", "--json"],
        ("result.json",), "physics",
    )
    physics = json.loads(physics_payloads[0])
    if (physics["status"] != "SIMULATED_UNREVIEWED" or physics["physicalValidationPerformed"]
            or physics["constructionAuthorized"] or physics["operationalRelease"]
            or not physics["unresolvedHumanGateIds"]):
        raise RuntimeError("physics result has invalid simulated/unresolved status")
    cad_names = (
        "scene.obj", "scene.mtl", "blender_scene.py", "ctl01_bunker_physics.xml",
        "scene.scad", "scene_freecad.py", "result.json",
    )
    cad_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "export-cad", "--output-dir", "{output}", "--json"],
        cad_names, "export-cad",
    )
    cad_manifest = json.loads(cad_payloads[-1])
    if (cad_manifest["status"] != "SIMULATED_UNREVIEWED" or cad_manifest["physicalValidationPerformed"]
            or cad_manifest["fabricationRelease"] or cad_manifest["externalToolExecutionPerformed"]):
        raise RuntimeError("CAD manifest has invalid simulated/unreleased status")
    cad_dir = ROOT / "builds/check/export-cad-a"
    for index, artifact in enumerate(cad_manifest["artifacts"]):
        payload = cad_payloads[index]
        if (artifact["filename"] != cad_names[index] or artifact["sizeBytes"] != len(payload)
                or artifact["sha256"] != hashlib.sha256(payload).hexdigest()):
            raise RuntimeError(f"CAD manifest hash/size mismatch: {artifact['filename']}")
    from open_construction_equipment.cad_blender import external_tool_report, load_cad_scene
    validate_generated_cad_sources(load_cad_scene(ROOT / "examples/cad/synthetic-scene.json"), cad_dir)
    powertrain_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "powertrain", "--output-dir", "{output}", "--json"],
        ("result.json",), "powertrain",
    )
    powertrain = json.loads(powertrain_payloads[0])
    if (powertrain["status"] != "SIMULATED_UNREVIEWED" or powertrain["physicalValidationPerformed"]
            or powertrain["operationalRelease"] or not powertrain["unresolvedHumanGateIds"]):
        raise RuntimeError("powertrain result has invalid simulated/unresolved status")
    for task in powertrain["taskResults"]:
        if abs(task["servedEnergy_kWh"] + task["unservedEnergy_kWh"] - task["requiredElectricalEnergy_kWh"]) > 1e-9:
            raise RuntimeError(f"powertrain energy closure failed: {task['taskId']} {task['path']}")
    for mode in ("screen", "adapt"):
        payloads = run_twice_and_compare(
            [sys.executable, "-m", "open_construction_equipment", "site", "--mode", mode,
             "--output-dir", "{output}", "--json"],
            ("result.json",), f"geohazard-{mode}",
        )
        report_text = payloads[0].decode("utf-8")
        report = json.loads(report_text)
        if (report["mode"] != mode or report["locationDataRetained"] or report["physicalValidationPerformed"]
                or "verticesLocal" in report_text or any(gate["status"] != "UNRESOLVED" for gate in report["humanGates"])):
            raise RuntimeError(f"site {mode} privacy/unresolved-gate invariant failed")
        if mode == "screen" and report["purchaseRecommendationMade"]:
            raise RuntimeError("site screen made a purchase recommendation")
        if mode == "adapt" and (report["constructionAuthorized"] or report["siteEngineeringComplete"]):
            raise RuntimeError("site adapt made an authorization/completion claim")
    economics_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "economics", "--output-dir", "{output}", "--json"],
        ("result.json",), "economics",
    )
    economics = json.loads(economics_payloads[0])
    if (economics["status"] != "SIMULATED_UNREVIEWED" or economics["quotesObtained"]
            or economics["procurementAuthorized"] or economics["physicalValidationPerformed"]):
        raise RuntimeError("economics result has invalid unquoted/unauthorized status")
    for cost in economics["pathwayCosts"]:
        line_total = sum(line["fixedCost"] + line["variableCostPer_h"] * cost["operatingHours"] for line in cost["lines"])
        if abs(line_total - cost["totalCost"]) > 1e-6:
            raise RuntimeError(f"economics line-item closure failed: {cost['pathway']} {cost['operatingHours']}")
    operating_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "operating-handoff",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "operating-handoff",
    )
    operating = json.loads(operating_payloads[0])
    if (operating["schema"] != "open-construction-equipment/operating-handoff/1"
            or operating["platform_id"] != "OCE-CTL-01"
            or operating["component_id"] != "BF-001"
            or operating["construction_authorized"]
            or operating["physical_operation_authorized"]
            or operating["one_time_construction_energy_included"]
            or operating["component_manifest_pin"]["sha256"] != hashlib.sha256(bunker_outputs[0][3]).hexdigest()):
        raise RuntimeError("operating-handoff result has invalid schema, pin, or authorization flags")
    robot_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "robot-interfaces",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "robot-interfaces",
    )
    robot_interfaces = json.loads(robot_payloads[0])
    if (robot_interfaces["schema"] != "open-construction-equipment/robot-interfaces/1"
            or robot_interfaces["manufacturing_release"]
            or robot_interfaces["construction_authorized"]
            or robot_interfaces["human_gates_resolved"] != 0
            or not robot_interfaces["all_human_gates_unresolved"]
            or [row["task_id"] for row in robot_interfaces["humanoid_work_packages"]] != ["RI-015", "RI-019", "RI-020"]):
        raise RuntimeError("robot-interfaces result has invalid schema, humanoid entries, or gate flags")
    agriculture_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "agriculture-support",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "agriculture-support",
    )
    agriculture = json.loads(agriculture_payloads[0])
    if (agriculture["schema"] != "open-construction-equipment/agriculture-support/1"
            or agriculture["platform_id"] != "OCE-CTL-01"
            or agriculture["simulation_only"] is not True
            or agriculture["physical_operation_authorized"]
            or agriculture["agronomic_claim_allowed"]
            or agriculture["construction_authorized"]
            or agriculture["one_time_construction_energy_included"]
            or agriculture["farm_energy_ledger"]["joined"]
            or agriculture["farm_energy_ledger"]["farm_energy_values_imported"]
            or agriculture["farm_energy_ledger"]["curtailed_solar_allocation_performed"]
            or agriculture["construction_energy_separation"]["one_time_construction_energy_added"]
            or agriculture["human_gate_rollup"]["human_gates_total"] != 15
            or agriculture["human_gate_rollup"]["human_gates_resolved"] != 0
            or not agriculture["human_gate_rollup"]["all_human_gates_unresolved"]
            or agriculture["role_class_vocabulary"]["classes"]
            != ["human", "wheeled-concept", "tracked-concept", "humanoid-concept"]
            or agriculture["task_windows_total"] != 5):
        raise RuntimeError("agriculture-support result has invalid schema, vocabulary, gate, or separation flags")
    operating_cycles_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "operating-cycles",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "operating-cycles",
    )
    operating_cycles = json.loads(operating_cycles_payloads[0])
    if (operating_cycles["schema"] != "open-construction-equipment/operating-cycles/1"
            or operating_cycles["platform_id"] != "OCE-CTL-01"
            or operating_cycles["component_id"] != "BF-001"
            or operating_cycles["construction_authorized"]
            or operating_cycles["physical_operation_authorized"]
            or operating_cycles["one_time_construction_energy_included"]
            or operating_cycles["days"] != 7
            or len(operating_cycles["daily_operating_ledger"]) != 7
            or operating_cycles["human_gate_rollup"]["human_gates_total"] != 15
            or operating_cycles["human_gate_rollup"]["human_gates_resolved"] != 0
            or not operating_cycles["human_gate_rollup"]["all_human_gates_unresolved"]
            or operating_cycles["component_manifest_pin"]["sha256"] != hashlib.sha256(bunker_outputs[0][3]).hexdigest()):
        raise RuntimeError("operating-cycles result has invalid schema, pin, days, gate rollup, or authorization flags")
    settlement_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "settlement",
         "--output-dir", "{output}", "--json"],
        ("result.json", "contribution.json"), "settlement",
    )
    settlement_rollup = json.loads(settlement_payloads[0])
    committed_contrib = (ROOT / "examples/settlement-001/contribution.json").read_bytes()
    if (settlement_rollup["schema"] != "open-construction-equipment/fabrication-yard-rollup/1"
            or settlement_rollup["simulation_only"] is not True
            or settlement_rollup["constructionAuthorized"]
            or not settlement_rollup["constructionBlocked"]
            or not settlement_rollup["nonHabitable"]
            or settlement_rollup["habitable"]
            or settlement_rollup["physical_operation_authorized"]
            or settlement_rollup["physicalValidationPerformed"]
            or settlement_rollup["fabricationRelease"]
            or settlement_rollup["sustainability"] != "not_assessed"
            or settlement_rollup["bunker_construction_gates"]["human_gates_total"] != 15
            or settlement_rollup["bunker_construction_gates"]["human_gates_resolved"] != 0
            or not settlement_rollup["bunker_construction_gates"]["all_human_gates_unresolved"]
            or settlement_rollup["agriculture_support_link"]["result_sha256"]
            != hashlib.sha256(agriculture_payloads[0]).hexdigest()
            or settlement_payloads[1] != committed_contrib):
        raise RuntimeError("settlement rollup/contribution has invalid schema, gates, pin, or committed-file drift")
    fab_sched_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "fab-schedule",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "fab-schedule",
    )
    fab_sched_doc = json.loads(fab_sched_payloads[0])
    committed_fab_sched = (ROOT / "examples/settlement-002/fab-schedule.json").read_bytes()
    if (fab_sched_doc["schema"] != "open-construction-equipment/fabrication-bay-schedule/1"
            or fab_sched_doc["simulation_only"] is not True
            or fab_sched_doc["fabricationRelease"]
            or fab_sched_doc["constructionAuthorized"]
            or not fab_sched_doc["constructionBlocked"]
            or not fab_sched_doc["nonHabitable"]
            or fab_sched_doc["sustainability"] != "not_assessed"
            or fab_sched_doc["bunker_human_gates"]["human_gates_total"] != 15
            or fab_sched_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not fab_sched_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or len(fab_sched_doc["site_schedules"]) != 7
            or fab_sched_payloads[0] != committed_fab_sched):
        raise RuntimeError("fab-schedule has invalid schema, gates, site count, or committed-file drift")
    multisite_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "settlement-multisite",
         "--output-dir", "{output}", "--json"],
        ("result.json", "fab-schedule.json", "contribution.json"), "settlement-multisite",
    )
    multisite_rollup = json.loads(multisite_payloads[0])
    committed_contrib_v2 = (ROOT / "examples/settlement-002/contribution.json").read_bytes()
    if (multisite_rollup["schema"] != "open-construction-equipment/settlement-multisite-rollup/1"
            or multisite_rollup["simulation_only"] is not True
            or multisite_rollup["fabricationRelease"]
            or multisite_rollup["constructionAuthorized"]
            or not multisite_rollup["constructionBlocked"]
            or not multisite_rollup["nonHabitable"]
            or multisite_rollup["habitable"]
            or multisite_rollup["physical_operation_authorized"]
            or multisite_rollup["physicalValidationPerformed"]
            or multisite_rollup["sustainability"] != "not_assessed"
            or multisite_rollup["site_count"] != 7
            or multisite_rollup["bunker_construction_gates"]["human_gates_total"] != 15
            or multisite_rollup["bunker_construction_gates"]["human_gates_resolved"] != 0
            or not multisite_rollup["bunker_construction_gates"]["all_human_gates_unresolved"]
            or multisite_payloads[1] != committed_fab_sched
            or multisite_payloads[2] != committed_contrib_v2):
        raise RuntimeError("settlement-multisite rollup/contribution has invalid schema, gates, pin, or committed-file drift")
    impl_matrix_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "implement-matrix",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "implement-matrix",
    )
    impl_matrix_doc = json.loads(impl_matrix_payloads[0])
    committed_impl_matrix = (ROOT / "examples/settlement-003/implement-matrix.json").read_bytes()
    if (impl_matrix_doc["schema"] != "open-construction-equipment/implement-matrix/1"
            or impl_matrix_doc["simulation_only"] is not True
            or impl_matrix_doc["readiness"] != "R0"
            or impl_matrix_doc["fabricationRelease"]
            or impl_matrix_doc["constructionAuthorized"]
            or not impl_matrix_doc["constructionBlocked"]
            or not impl_matrix_doc["nonHabitable"]
            or impl_matrix_doc["sustainability"] != "not_assessed"
            or impl_matrix_doc["bunker_human_gates"]["human_gates_total"] != 15
            or impl_matrix_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not impl_matrix_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or impl_matrix_payloads[0] != committed_impl_matrix):
        raise RuntimeError("implement-matrix has invalid schema, gates, readiness, or committed-file drift")
    s3_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "emit-settlement-003",
         "--output-dir", "{output}", "--json"],
        ("result.json", "implement-matrix.json"), "emit-settlement-003",
    )
    s3_contrib_doc = json.loads(s3_payloads[0])
    committed_s3_contrib = (ROOT / "examples/settlement-003/operations-contribution.json").read_bytes()
    if (s3_contrib_doc["schema"] != "operations-contribution/1"
            or s3_contrib_doc["scenario_id"] != "settlement-003"
            or s3_contrib_doc["repo"] != "open-construction-equipment"
            or s3_contrib_doc["zone_id"] != "fabrication-yard"
            or s3_contrib_doc["longevity_links"] != []
            or not s3_contrib_doc["longevity_note"]
            or s3_payloads[0] != committed_s3_contrib
            or s3_payloads[1] != committed_impl_matrix):
        raise RuntimeError("emit-settlement-003 has invalid schema, fields, or committed-file drift")
    cap_inc_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "cap-inc-fab-plan",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "cap-inc-fab-plan",
    )
    cap_inc_doc = json.loads(cap_inc_payloads[0])
    committed_cap_inc = (ROOT / "examples/settlement-004/cap-inc-fab-plan.json").read_bytes()
    if (cap_inc_doc["schema"] != "open-construction-equipment/cap-inc-fab-plan/1"
            or cap_inc_doc["scenario_id"] != "settlement-004"
            or cap_inc_doc["simulation_only"] is not True
            or cap_inc_doc["readiness"] != "R0"
            or cap_inc_doc["fabricationRelease"]
            or cap_inc_doc["constructionAuthorized"]
            or not cap_inc_doc["constructionBlocked"]
            or not cap_inc_doc["nonHabitable"]
            or cap_inc_doc["physical_flight_ready"]
            or cap_inc_doc["habitability_assessed"]
            or cap_inc_doc["sustainability"] != "not_assessed"
            or cap_inc_doc["bunker_human_gates"]["human_gates_total"] != 15
            or cap_inc_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not cap_inc_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or cap_inc_payloads[0] != committed_cap_inc):
        raise RuntimeError("cap-inc-fab-plan has invalid schema, gates, readiness, or committed-file drift")
    s4_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "emit-settlement-004",
         "--output-dir", "{output}", "--json"],
        ("result.json", "cap-inc-fab-plan.json"), "emit-settlement-004",
    )
    s4_contrib_doc = json.loads(s4_payloads[0])
    committed_s4_contrib = (ROOT / "examples/settlement-004/operations-contribution.json").read_bytes()
    if (s4_contrib_doc["schema"] != "operations-contribution/2"
            or s4_contrib_doc["scenario_id"] != "settlement-004"
            or s4_contrib_doc["repo"] != "open-construction-equipment"
            or s4_contrib_doc["zone_id"] != "fabrication-yard"
            or s4_contrib_doc["longevity_links"] != []
            or not s4_contrib_doc["longevity_note"]
            or s4_payloads[0] != committed_s4_contrib
            or s4_payloads[1] != committed_cap_inc):
        raise RuntimeError("emit-settlement-004 has invalid schema, fields, or committed-file drift")
    s5_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "emit-settlement-005",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "emit-settlement-005",
    )
    s5_contrib_doc = json.loads(s5_payloads[0])
    committed_s5_contrib = (ROOT / "examples/settlement-005/operations-contribution.json").read_bytes()
    if (s5_contrib_doc["schema"] != "operations-contribution/3"
            or s5_contrib_doc["scenario_id"] != "settlement-005"
            or s5_contrib_doc["repo"] != "open-construction-equipment"
            or s5_contrib_doc["zone_id"] != "fabrication-yard"
            or s5_contrib_doc["longevity_links"] != []
            or not s5_contrib_doc["longevity_note"]
            or s5_payloads[0] != committed_s5_contrib):
        raise RuntimeError("emit-settlement-005 has invalid schema, fields, or committed-file drift")
    cap_inc_v2_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "cap-inc-fab-plan-v2",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "cap-inc-fab-plan-v2",
    )
    cap_inc_v2_doc = json.loads(cap_inc_v2_payloads[0])
    committed_cap_inc_v2 = (ROOT / "examples/settlement-005/cap-inc-fab-plan-v2.json").read_bytes()
    v2_summary = cap_inc_v2_doc["portfolio_summary"]
    if (cap_inc_v2_doc["schema"] != "open-construction-equipment/cap-inc-fab-plan/2"
            or cap_inc_v2_doc["scenario_id"] != "settlement-005"
            or cap_inc_v2_doc["simulation_only"] is not True
            or cap_inc_v2_doc["readiness"] != "R0"
            or cap_inc_v2_doc["lifecycle_gates_status"] != "G0-G7 not_met"
            or cap_inc_v2_doc["fabricationRelease"]
            or cap_inc_v2_doc["constructionAuthorized"]
            or not cap_inc_v2_doc["constructionBlocked"]
            or not cap_inc_v2_doc["nonHabitable"]
            or cap_inc_v2_doc["physical_flight_ready"]
            or cap_inc_v2_doc["habitability_assessed"]
            or cap_inc_v2_doc["sustainability"] != "not_assessed"
            or cap_inc_v2_doc["bunker_human_gates"]["human_gates_total"] != 15
            or cap_inc_v2_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not cap_inc_v2_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or v2_summary["phase3_recurring_fab_bay_study_totals"]["total_allocated_fab_bay_hours_per_week"] != "48.152354"
            or v2_summary["cap_inc_one_time_study_totals"]["roadmap_7_site_total_hours"] != "301"
            or v2_summary["cap_inc_one_time_study_totals"]["total_hours_including_optional_deep_space_ship"] != "346"
            or v2_summary["follow_me_drone_agent_wo_drn_001_summary"]["recurring_envelope_hours_per_site_per_week"] != "3.019618"
            or v2_summary["follow_me_drone_agent_wo_drn_001_summary"]["one_time_commissioning_kit_setup_inclusive_hours_per_site"] != "6.569722"
            or v2_summary["wo_ls_001_restoration_summary"]["restored_wo_ls_001_hours_per_enclosed_site_per_week"] != "5.25"
            or cap_inc_v2_payloads[0] != committed_cap_inc_v2):
        raise RuntimeError("cap-inc-fab-plan-v2 has invalid schema, gates, totals, or committed-file drift")
    s6_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "emit-settlement-006",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "emit-settlement-006",
    )
    s6_contrib_doc = json.loads(s6_payloads[0])
    committed_s6_contrib = (ROOT / "examples/settlement-006/operations-contribution.json").read_bytes()
    if (s6_contrib_doc["schema"] != "operations-contribution/4"
            or s6_contrib_doc["scenario_id"] != "settlement-006"
            or s6_contrib_doc["repo"] != "open-construction-equipment"
            or s6_contrib_doc["zone_id"] != "fabrication-yard"
            or s6_contrib_doc["longevity_links"] != []
            or not s6_contrib_doc["longevity_note"]
            or s6_payloads[0] != committed_s6_contrib):
        raise RuntimeError("emit-settlement-006 has invalid schema, fields, or committed-file drift")
    wg_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "workshop-gantt-v1",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "workshop-gantt-v1",
    )
    wg_doc = json.loads(wg_payloads[0])
    committed_wg = (ROOT / "examples/settlement-006/workshop-gantt-and-power-profile.json").read_bytes()
    wg_p3 = wg_doc["phase3_hub_reconciliation"]
    wg_storm = wg_doc["daily_electrical_and_thermal_profiles"]["florida_storm_window_verification"]
    wg_ctl = wg_doc["florida_ctl01_energy_reconciliation"]
    if (wg_doc["schema"] != "open-construction-equipment/workshop-gantt-and-power-profile/1"
            or wg_doc["scenario_id"] != "settlement-006"
            or wg_doc["readiness"] != "R0"
            or wg_doc["physical_fabrication_completed"] is not False
            or wg_doc["synthetic_illustrative_only"] is not True
            or wg_doc["simulation_only"] is not True
            or wg_doc["fabricationRelease"]
            or wg_doc["constructionAuthorized"]
            or not wg_doc["constructionBlocked"]
            or not wg_doc["nonHabitable"]
            or wg_doc["bunker_gates_status"] != "BG-001..015 UNRESOLVED"
            or wg_doc["bunker_human_gates"]["human_gates_total"] != 15
            or wg_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not wg_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or wg_p3["phase3_recurring_fab_bay_study_totals"]["total_allocated_fab_bay_hours_per_week"] != "80.652354"
            or not wg_p3["counterfactual_invariance"]["zero_fabrication_bay_to_humanoid_displacement"]
            or not wg_storm["avoids_1500_1900_storm_window"]
            or wg_storm["workshop_last_slot_end_clock"] != "14:10"
            or wg_storm["workshop_storm_shed_kwh"] != "0"
            or wg_ctl["oce_full_attachment_rural_florida_duty"]["ac_charger_input_kwh_per_op_day"] != "35.083333"
            or wg_ctl["rfa_midday_solar_and_overnight_split"]["overnight_split_topup"]["energy_kwh_per_op_day"] != "23.083333"
            or wg_payloads[0] != committed_wg):
        raise RuntimeError("workshop-gantt-v1 has invalid schema, gates, invariants, or committed-file drift")
    s7_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "emit-settlement-007",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "emit-settlement-007",
    )
    s7_contrib_doc = json.loads(s7_payloads[0])
    committed_s7_contrib = (ROOT / "examples/settlement-007/operations-contribution.json").read_bytes()
    if (s7_contrib_doc["schema"] != "operations-contribution/5"
            or s7_contrib_doc["scenario_id"] != "settlement-007"
            or s7_contrib_doc["repo"] != "open-construction-equipment"
            or s7_contrib_doc["zone_id"] != "fabrication-yard"
            or s7_contrib_doc["longevity_links"] != []
            or not s7_contrib_doc["longevity_note"]
            or s7_payloads[0] != committed_s7_contrib):
        raise RuntimeError("emit-settlement-007 has invalid schema, fields, or committed-file drift")
    wcb_payloads = run_twice_and_compare(
        [sys.executable, "-m", "open_construction_equipment", "workshop-campaign-bom-v1",
         "--output-dir", "{output}", "--json"],
        ("result.json",), "workshop-campaign-bom-v1",
    )
    wcb_doc = json.loads(wcb_payloads[0])
    committed_wcb = (ROOT / "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json").read_bytes()
    wcb_p3 = wcb_doc["phase3_hub_reconciliation"]
    wcb_bom = wcb_doc["honest_two_tier_bom"]
    wcb_t1 = wcb_bom["tier_1_quantified_r2_drone_filament_bom"]
    wcb_t2 = wcb_bom["tier_2_unquantified_r0_cap_inc_concept_bom"]
    wcb_pins = wcb_doc["provenance"]["cross_repo_read_only_pins"]
    if (wcb_doc["schema"] != "open-construction-equipment/workshop-campaign-energy-and-bom-rollup/1"
            or wcb_doc["scenario_id"] != "settlement-007"
            or wcb_doc["readiness"] != "R0"
            or wcb_doc["physical_fabrication_completed"] is not False
            or wcb_doc["synthetic_illustrative_only"] is not True
            or wcb_doc["simulation_only"] is not True
            or wcb_doc["fabricationRelease"]
            or wcb_doc["constructionAuthorized"]
            or not wcb_doc["constructionBlocked"]
            or not wcb_doc["nonHabitable"]
            or wcb_doc["bunker_gates_status"] != "BG-001..015 UNRESOLVED"
            or wcb_doc["bunker_human_gates"]["human_gates_total"] != 15
            or wcb_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not wcb_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or wcb_p3["phase3_recurring_fab_bay_study_totals"]["total_allocated_fab_bay_hours_per_week"] != "80.652354"
            or not wcb_p3["counterfactual_invariance"]["zero_fabrication_bay_to_humanoid_displacement"]
            or wcb_pins["habitat_resource_sandbox_phase3_allocation_json"]["sha256"]
            != "976fc241f35805bfacd279aae05e3f08320effa78396085ef3cec16edd633e7f"
            or wcb_pins["habitat_resource_sandbox_phase3_energy_thermal_overlay_csv"]["sha256"]
            != "678f5dede32d74d11b3657ab1a2d6b23b3c1a293dd4cb9f2c118bfefeaa8ade3"
            or wcb_t1["r3_printed"] is not False
            or wcb_t2["tier_2_total_mass_kg"] is not None
            or wcb_bom["tier_boundary_policy"]["combined_tier1_plus_tier2_mass_kg"] is not None
            or any(
                part["part_mass_kg"] is not None
                or part["mass_status"] != "unquantified_r0_concept_only"
                or part["print_authorized"] is not False
                or part["sterile_fluid_path"] is not False
                for part in wcb_t2["parts"]
            )
            or wcb_payloads[0] != committed_wcb):
        raise RuntimeError("workshop-campaign-bom-v1 has invalid schema, gates, 2-tier BOM, Hub pins, or committed-file drift")
    print("Generated CAD XML/Python/OpenSCAD checks passed; external tools not executed:", json.dumps(external_tool_report(), sort_keys=True))
    require(run([sys.executable, "firmware/ctl01/run_host_tests.py"]), "firmware host tests")
    require(run([sys.executable, "tools/wheel_smoke.py"]), "offline wheel smoke")
    print(static_openscad_check())
    print("ALL CHECKS PASSED — SIMULATION ONLY; no physical validation performed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, OSError) as exc:
        print(f"CHECK FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

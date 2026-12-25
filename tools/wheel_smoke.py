# SPDX-License-Identifier: Apache-2.0
"""Build/install a non-editable wheel offline and test its installed CLI."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
from typing import Any
import venv
import zipfile

ROOT = Path(__file__).resolve().parents[1]

PACKAGE_VALIDATION_UNIT_COUNTERS = (
    "analysisInputsChecked",
    "analysisLc002InputsChecked",
    "analysisLc003InputsChecked",
    "analysisHydraulicInputsChecked",
    "analysisElectricalThermalInputsChecked",
    "bunkerInputsChecked",
    "physicsInputsChecked",
    "cadScenesChecked",
    "powertrainInputsChecked",
    "geohazardScreenInputsChecked",
    "geohazardAdaptInputsChecked",
    "economicsInputsChecked",
    "operatingHandoffInputsChecked",
    "robotInterfacesChecked",
    "operatingCyclesChecked",
    "agricultureSupportChecked",
    "gateEvidenceLedgerChecked",
    "settlementContributionChecked",
    "fabScheduleChecked",
    "settlementMultisiteChecked",
    "implementMatrixChecked",
    "settlementOperationsChecked",
    "capIncFabPlanChecked",
    "settlement004Checked",
    "settlement005Checked",
    "capIncFabPlanV2Checked",
    "settlement006Checked",
    "workshopGanttV1Checked",
    "settlement007Checked",
    "workshopCampaignBomV1Checked",
    "equipmentCatalogChecked",
    "mpgMechanicsChecked",
    "mpgDetailChecked",
    "mpgBenchChecked",
    "mpgElectricalChecked",
    "mpgFrameChecked",
    "mpgLiftSyncChecked",
    "mpgFoundationChecked",
)


def _run_raw(command: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(map(str, command)), flush=True)
    return subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True, check=False, timeout=120)


def _run(command: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> str:
    result = _run_raw(command, cwd=cwd, env=env)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"command failed with exit {result.returncode}: {command[0]}")
    return result.stdout


def _build_tools() -> str | None:
    try:
        importlib.metadata.version("pip")
        version = importlib.metadata.version("setuptools")
    except importlib.metadata.PackageNotFoundError:
        return None
    try:
        parts = tuple(int(part) for part in version.split(".")[:2])
    except ValueError:
        parts = (0, 0)
    if parts < (77, 0):
        return None
    return version


def expected_wheel_data_files(repo_root: Path = ROOT) -> list[tuple[str, Path]]:
    """Expand every [tool.setuptools.data-files] entry declared in pyproject.toml."""

    with (repo_root / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)
    entries: list[tuple[str, Path]] = []
    for destination, patterns in project["tool"]["setuptools"]["data-files"].items():
        for pattern in patterns:
            matches = sorted(path for path in repo_root.glob(pattern) if path.is_file())
            if not matches:
                raise RuntimeError(f"pyproject.toml data-files pattern matched nothing: {pattern}")
            for source_path in matches:
                entries.append((f"{destination}/{source_path.name}", source_path))
    return entries


def check_wheel_archive(wheel: Path, repo_root: Path = ROOT) -> None:
    """Verify wheel licenses, zero .scad entries, and complete shared data-files."""

    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        scad_members = sorted(name for name in names if name.lower().endswith(".scad"))
        if scad_members:
            raise RuntimeError(f"wheel must contain 0 .scad entries, found: {', '.join(scad_members)}")
        docs_members = sorted(name for name in names if "/docs/" in name or name.startswith("docs/"))
        if docs_members:
            raise RuntimeError(f"wheel must contain 0 docs/ entries, found: {', '.join(docs_members)}")
        acms_members = sorted(
            name for name in names if "/projects/acms01/" in name or name.startswith("projects/acms01/")
        )
        if acms_members:
            raise RuntimeError(f"wheel must contain 0 projects/acms01/ entries, found: {', '.join(acms_members)}")
        mfg_members = sorted(
            name for name in names if "/manufacturing/" in name or name.startswith("manufacturing/")
        )
        if mfg_members:
            raise RuntimeError(f"wheel must contain 0 manufacturing/ entries, found: {', '.join(mfg_members)}")
        license_dirs = {
            name.split(".dist-info/licenses/")[0] + ".dist-info/licenses"
            for name in names
            if ".dist-info/licenses/" in name
        }
        if len(license_dirs) != 1:
            raise RuntimeError("wheel lacks one conventional dist-info/licenses directory")
        license_dir = license_dirs.pop()
        for relative in (
            "LICENSE", "NOTICE.md", "LICENSES/Apache-2.0.txt",
            "LICENSES/CERN-OHL-S-2.0.txt", "LICENSES/CC-BY-SA-4.0.txt",
        ):
            member = f"{license_dir}/{relative}"
            if member not in names or archive.read(member) != (repo_root / relative).read_bytes():
                raise RuntimeError(f"wheel license payload missing or stale: {relative}")
        data_dirs = {
            name.split(".data/data/")[0] + ".data/data"
            for name in names
            if ".data/data/" in name
        }
        if len(data_dirs) != 1:
            raise RuntimeError("wheel lacks one conventional .data/data directory")
        data_prefix = data_dirs.pop()
        for relative_dest, source_path in expected_wheel_data_files(repo_root):
            member = f"{data_prefix}/{relative_dest}"
            if member not in names:
                raise RuntimeError(f"wheel lacks declared data-file: {relative_dest}")
            if archive.read(member) != source_path.read_bytes():
                raise RuntimeError(f"wheel data-file payload differs from source: {relative_dest}")


def check_package_validation(validation: dict[str, Any]) -> None:
    """Verify every package-scoped validation flag and counter."""

    if (validation["status"] != "passed"
            or validation["validationScope"] != "package-resources"
            or validation["fullRepositoryValidation"]
            or validation["bunkerCadGeometryChecked"]
            or validation["fabricationReadinessChecked"] != 0
            or validation["explorerArtifactsChecked"] != 0
            or validation["portfolioSummaryChecked"] != 0
            or validation["acmsCorpusChecked"] != 0
            or validation["acmsStudiosChecked"] != 0
            or validation["acmsHardwarePackagesChecked"] != 0
            or validation.get("acmsV2HardwarePackagesChecked") != 0
            or validation.get("acmsV2StudioChecked") != 0
            or validation.get("acmsV2SuiteChecked") != 1
            or validation.get("bunkerMiningStudioChecked") != 0
            or validation.get("bunkerMiningSuiteChecked") != 1
            or validation.get("acmsHardwareAnalysesChecked") != 5
            or validation.get("ctl01TbdSizingChecked") != 4
            or validation.get("mpgSimChecked") != 2
            or validation.get("mpgManufacturingGatesChecked") != 0
            or validation.get("jsonFilesChecked", 0) <= 0
            or validation.get("csvFilesChecked", 0) <= 0
            or validation["errors"]):
        raise RuntimeError(f"installed package validation has wrong result/scope: {validation}")
    missing_or_wrong = [
        counter for counter in PACKAGE_VALIDATION_UNIT_COUNTERS if validation.get(counter) != 1
    ]
    if missing_or_wrong:
        raise RuntimeError(
            f"installed package validation did not pass every unit counter: {', '.join(missing_or_wrong)}"
        )
    expected_counts = {
        "serviceIdsChecked": 20,
        "mpgMaintenanceServiceIdsChecked": 14,
        "analysisTraceIdsChecked": 9,
        "extendedAnalysisTraceIdsChecked": 69,
        "bunkerWorkPackagesChecked": 22,
        "bunkerGatesChecked": 15,
        "bunkerFleetEntriesChecked": 8,
    }
    for key, expected in expected_counts.items():
        if validation.get(key) != expected:
            raise RuntimeError(f"installed package validation counter {key}={validation.get(key)}, expected {expected}")


def _check_powertrain_closures(powertrain: dict[str, Any]) -> None:
    for task in powertrain["taskResults"]:
        path_name = task["path"]
        req, served, unserved = (
            task["requiredElectricalEnergy_kWh"],
            task["servedEnergy_kWh"],
            task["unservedEnergy_kWh"],
        )
        energy_tol = max(1e-9, 1e-12 * max(req, served, unserved))
        if any(value < 0 for value in (req, served, unserved)) or abs(served + unserved - req) > energy_tol:
            raise RuntimeError(f"installed powertrain energy closure failed: {task['taskId']} {path_name}")
        source_flows = (
            task["solarDirect_kWh"],
            task["batteryDischarge_kWh"],
            task["hydrogenElectricalOutput_kWh"],
            task["generatorOutput_kWh"],
        )
        source_tol = max(1e-9, 1e-12 * max(served, sum(source_flows)))
        if any(flow < 0 for flow in source_flows) or abs(sum(source_flows) - served) > source_tol:
            raise RuntimeError(f"installed powertrain source balance failed: {task['taskId']} {path_name}")
        stock = task["batteryStorage"]
        if path_name in {"BATTERY_LFP", "SOLAR_H2_PEMFC", "SOLAR_H2_ICE"}:
            if not isinstance(stock, dict):
                raise RuntimeError(f"installed powertrain missing batteryStorage: {task['taskId']} {path_name}")
            stock_values = (
                stock["opening_kWh"], stock["chargingInput_kWh"],
                stock["conversionLoss_kWh"], stock["closing_kWh"],
            )
            residual = (
                stock["opening_kWh"] + stock["chargingInput_kWh"] - task["batteryDischarge_kWh"]
                - stock["conversionLoss_kWh"] - stock["closing_kWh"]
            )
            scale = max(stock["opening_kWh"], stock["closing_kWh"], stock["chargingInput_kWh"], task["batteryDischarge_kWh"])
            if any(value < 0 for value in stock_values) or abs(residual) > max(1e-9, 1e-12 * scale):
                raise RuntimeError(f"installed powertrain battery closure failed: {task['taskId']} {path_name}")
        elif stock is not None:
            raise RuntimeError(f"installed powertrain unexpected batteryStorage: {task['taskId']} {path_name}")
        h2_stock = task["hydrogenStorage"]
        if path_name in {"SOLAR_H2_PEMFC", "SOLAR_H2_ICE"}:
            if not isinstance(h2_stock, dict):
                raise RuntimeError(f"installed powertrain missing hydrogenStorage: {task['taskId']} {path_name}")
            h2_values = (
                h2_stock["opening_kg"], h2_stock["produced_kg"],
                h2_stock["consumed_kg"], h2_stock["closing_kg"],
            )
            h2_scale = max(*h2_values, task["hydrogenProduced_kg"], task["hydrogenConsumed_kg"])
            h2_tol = max(1e-9, 1e-12 * h2_scale)
            h2_residual = h2_stock["opening_kg"] + h2_stock["produced_kg"] - h2_stock["consumed_kg"] - h2_stock["closing_kg"]
            if (any(value < 0 for value in h2_values)
                    or abs(h2_stock["produced_kg"] - task["hydrogenProduced_kg"]) > h2_tol
                    or abs(h2_stock["consumed_kg"] - task["hydrogenConsumed_kg"]) > h2_tol
                    or abs(h2_residual) > h2_tol):
                raise RuntimeError(f"installed powertrain hydrogen closure failed: {task['taskId']} {path_name}")
        elif h2_stock is not None:
            raise RuntimeError(f"installed powertrain unexpected hydrogenStorage: {task['taskId']} {path_name}")
        collected = task["solarCollected_kWh"]
        solar_uses = (
            task["solarDirect_kWh"],
            stock["chargingInput_kWh"] if stock is not None else 0.0,
            task["hydrogenSolarInput_kWh"],
            task["solarCurtailed_kWh"],
        )
        if collected < 0 or any(flow < 0 for flow in solar_uses) or abs(sum(solar_uses) - collected) > max(1e-9, 1e-12 * collected):
            raise RuntimeError(f"installed powertrain solar balance failed: {task['taskId']} {path_name}")


def check_installed_new_commands(
    run_dir: Path, oce: Path, env: dict[str, str], *, repo_root: Path = ROOT,
) -> None:
    """Exercise all v0.5.0, operations, and settlement-001..007 wheel commands."""

    mansion = ("build-plan", "--project", "mansion", "--site-case", "A", "--ground-case",
               str(repo_root / "examples/mansion/synthetic-ground.json"))
    frame = (*mansion,
             "--foundation", str(repo_root / "examples/mansion/synthetic-foundation.json"),
             "--steel-flow", str(repo_root / "examples/supply/synthetic-steel-flow.json"),
             "--concrete-flow", str(repo_root / "examples/concrete/synthetic-mansion.json"),
             "--frame-shop", str(repo_root / "examples/mansion/synthetic-frame-shop.json"),
             "--output-dir", "builds/build-plan/frame")
    shipyard = ("build-plan", "--project", "cruise", "--block-plan",
                str(repo_root / "examples/shipyard/synthetic-cruise-blocks.json"))
    dock = (*shipyard, "--dock-handling", str(repo_root / "examples/shipyard/synthetic-cruise-handling.json"),
            "--output-dir", "builds/build-plan/dock-handling")
    float_inputs = (*shipyard, "--dock-handling", str(repo_root / "examples/shipyard/synthetic-cruise-handling.json"),
                    "--float-out-case", str(repo_root / "examples/shipyard/synthetic-cruise-float-out.json"))
    afloat = (*float_inputs, "--output-dir", "builds/build-plan/float-out")
    outfit = (*float_inputs,
              "--quay-outfit", str(repo_root / "examples/shipyard/synthetic-cruise-quay-outfit.json"),
              "--output-dir", "builds/build-plan/quay-outfit")
    plates = (*float_inputs, "--steel-flow", str(repo_root / "examples/supply/synthetic-steel-flow.json"),
              "--plate-shop", str(repo_root / "examples/shipyard/synthetic-cruise-plate-shop.json"),
              "--output-dir", "builds/build-plan/plates")
    steel = (*shipyard, "--steel", "scrap", "--steel-flow", str(repo_root / "examples/supply/synthetic-steel-flow.json"),
             "--output-dir", "builds/build-plan/steel")
    concrete = ("build-plan", "--concrete-flow", str(repo_root / "examples/concrete/synthetic-bunker.json"),
                "--output-dir", "builds/build-plan/concrete")
    mission = ("build-plan", "--earthworks", "--haulers", "3", "--mission-case",
               str(repo_root / "examples/earthworks/synthetic-return-hold.json"),
               "--output-dir", "builds/build-plan/mission")
    staged_inputs = ("build-plan", "--earthworks", "--haulers", "3",
                     "--mission-case", str(repo_root / "examples/earthworks/synthetic-native-mission.json"),
                     "--temporary-works", str(repo_root / "examples/earthworks/synthetic-temporary-works.json"))
    temporary = (*staged_inputs, "--output-dir", "builds/build-plan/temporary")
    earthwork_costs = (*staged_inputs, "--repeats", "100",
                       "--earthwork-costs", str(repo_root / "examples/earthworks/synthetic-earthwork-costs.json"),
                       "--output-dir", "builds/build-plan/earthwork-costs")
    backfill = (*staged_inputs,
                "--concrete-flow", str(repo_root / "examples/concrete/synthetic-bunker.json"),
                "--backfill-case", str(repo_root / "examples/earthworks/synthetic-backfill.json"),
                "--output-dir", "builds/build-plan/backfill")
    cycle = ("build-plan", "--arm-cycle", str(repo_root / "examples/earthworks/synthetic-extended-arm-cycle.json"),
             "--concrete-flow", str(repo_root / "examples/concrete/synthetic-bunker.json"),
             "--output-dir", "builds/build-plan/arm-cycle")
    loaded = ("build-plan", "--earthworks", "--loose-density-kg-m3", "2090",
              "--arm-cycle", str(repo_root / "examples/earthworks/synthetic-arm-cycle.json"),
              "--arm-load-case", str(repo_root / "examples/earthworks/synthetic-arm-load.json"),
              "--concrete-flow", str(repo_root / "examples/concrete/synthetic-bunker.json"),
              "--output-dir", "builds/build-plan/arm-load")
    commands = (
        (("analyze", "--case", "lc002"), "builds/analysis/lc002/result.json"),
        (("analyze", "--case", "lc003"), "builds/analysis/lc003/result.json"),
        (("analyze", "--case", "hydraulic"), "builds/analysis/hydraulic/result.json"),
        (("analyze", "--case", "electrical-thermal"), "builds/analysis/electrical-thermal/result.json"),
        (("physics",), "builds/physics/result.json"),
        (("export-cad",), "builds/cad/result.json"),
        (("powertrain",), "builds/powertrain/result.json"),
        (("site", "--mode", "screen"), "builds/geohazard/screen/result.json"),
        (("site", "--mode", "adapt"), "builds/geohazard/adapt/result.json"),
        (("economics",), "builds/economics/result.json"),
        (("operating-handoff",), "builds/operating-handoff/result.json"),
        (("robot-interfaces",), "builds/robot-interfaces/result.json"),
        (("operating-cycles",), "builds/operating-cycles/result.json"),
        (("agriculture-support",), "builds/agriculture-support/result.json"),
        (("settlement",), "builds/settlement-001/result.json"),
        (("fab-schedule",), "builds/fab-schedule/result.json"),
        (("settlement-multisite",), "builds/settlement-002/result.json"),
        (("implement-matrix",), "builds/implement-matrix/result.json"),
        (("emit-settlement-003",), "builds/settlement-003/result.json"),
        (("cap-inc-fab-plan",), "builds/cap-inc-fab-plan/result.json"),
        (("emit-settlement-004",), "builds/settlement-004/result.json"),
        (("emit-settlement-005",), "builds/settlement-005/result.json"),
        (("cap-inc-fab-plan-v2",), "builds/cap-inc-fab-plan-v2/result.json"),
        (("emit-settlement-006",), "builds/settlement-006/result.json"),
        (("workshop-gantt-v1",), "builds/workshop-gantt-v1/result.json"),
        (("emit-settlement-007",), "builds/settlement-007/result.json"),
        (("workshop-campaign-bom-v1",), "builds/workshop-campaign-bom-v1/result.json"),
        (("catalog",), "builds/catalog/result.json"),
        (("catalog", "--kit", "OCE-MPG-01:APP-MPG-COMPACT-2L3B", "OCE-CTL-01", "--output-dir", "builds/catalog-kit"), "builds/catalog-kit/result.json"),
        (("showroom-export",), "builds/showroom/result.json"),
        (("mpg-analyze",), "builds/analysis/mpg001/result.json"),
        (("mpg-sim", "--scenario", "dining-rush", "--output-dir", "builds/mpg-sim-dining"), "builds/mpg-sim-dining/result.json"),
        (("mpg-sim", "--scenario", "tower-4l2b", "--output-dir", "builds/mpg-sim-tower"), "builds/mpg-sim-tower/result.json"),
        (("mpg-detail", "--output-dir", "builds/mpg-detail"), "builds/mpg-detail/result.json"),
        (("mpg-bench", "--output-dir", "builds/mpg-bench"), "builds/mpg-bench/result.json"),
        (("mpg-electrical", "--output-dir", "builds/mpg-electrical"), "builds/mpg-electrical/result.json"),
        (("mpg-frame", "--output-dir", "builds/mpg-frame"), "builds/mpg-frame/result.json"),
        (("mpg-lift-sync", "--output-dir", "builds/mpg-lift-sync"), "builds/mpg-lift-sync/result.json"),
        (("mpg-foundation", "--output-dir", "builds/mpg-foundation"), "builds/mpg-foundation/result.json"),
        (("mpg-erection-climate", "--output-dir", "builds/mpg-erection-climate"), "builds/mpg-erection-climate/result.json"),
        (("mpg-dynamics-fatigue", "--output-dir", "builds/mpg-dynamics-fatigue"), "builds/mpg-dynamics-fatigue/result.json"),
        (("mpg-hydraulics-acoustics", "--output-dir", "builds/mpg-hydraulics-acoustics"), "builds/mpg-hydraulics-acoustics/result.json"),
        (("mpg-space-frame", "--output-dir", "builds/mpg-space-frame"), "builds/mpg-space-frame/result.json"),
        (("mpg-dispatch-queue", "--output-dir", "builds/mpg-dispatch-queue"), "builds/mpg-dispatch-queue/result.json"),
        (("mpg-fire-corrosion-carbon", "--output-dir", "builds/mpg-fire-corrosion-carbon"), "builds/mpg-fire-corrosion-carbon/result.json"),
        (("mpg-vehicle-ergonomics", "--output-dir", "builds/mpg-vehicle-ergonomics"), "builds/mpg-vehicle-ergonomics/result.json"),
        (("mpg-power-blackout-ev", "--output-dir", "builds/mpg-power-blackout-ev"), "builds/mpg-power-blackout-ev/result.json"),
        (("mpg-interlock-v2", "--output-dir", "builds/mpg-interlock-v2"), "builds/mpg-interlock-v2/result.json"),
        (("mpg-interlock-reliability", "--output-dir", "builds/mpg-interlock-reliability"), "builds/mpg-interlock-reliability/result.json"),
        (("analyze", "--case", "mpg001", "--output-dir", "builds/analysis/mpg001-alias"), "builds/analysis/mpg001-alias/result.json"),
        (("analyze", "--case", "brk001"), "builds/analysis/brk001/result.json"),
        (("analyze", "--case", "str001"), "builds/analysis/str001/result.json"),
        (("analyze", "--case", "hyd002"), "builds/analysis/hyd002/result.json"),
        (("analyze", "--case", "thm001"), "builds/analysis/thm001/result.json"),
        (("acms-hardware", "--machine", "all"), "builds/analysis/acms-hardware/result.json"),
        (("build-plan",), "builds/build-plan/bunker/result.json"),
        (("build-plan", "--earthworks", "--haulers", "3", "--output-dir", "builds/earthworks"),
         "builds/earthworks/result.json"),
        (("build-plan", "--project", "cruise"), "builds/build-plan/cruise/result.json"),
        (mansion, "builds/build-plan/mansion/result.json"),
        (frame, "builds/build-plan/frame/result.json"),
        (shipyard, "builds/build-plan/cruise/result.json"),
        (dock, "builds/build-plan/dock-handling/result.json"),
        (afloat, "builds/build-plan/float-out/result.json"),
        (outfit, "builds/build-plan/quay-outfit/result.json"),
        (plates, "builds/build-plan/plates/result.json"),
        (steel, "builds/build-plan/steel/result.json"),
        (concrete, "builds/build-plan/concrete/result.json"),
        (mission, "builds/build-plan/mission/result.json"),
        (temporary, "builds/build-plan/temporary/result.json"),
        (earthwork_costs, "builds/build-plan/earthwork-costs/result.json"),
        (backfill, "builds/build-plan/backfill/result.json"),
        (cycle, "builds/build-plan/arm-cycle/result.json"),
        (loaded, "builds/build-plan/arm-load/result.json"),
        (("acms-v2", "--rig0", "--output-dir", "builds/acms-v2-rig0"), "builds/acms-v2-rig0/result.json"),
        (("acms-v2", "--rig1", "--output-dir", "builds/acms-v2-rig1"), "builds/acms-v2-rig1/result.json"),
        (("acms-v2", "--rig2", "--output-dir", "builds/acms-v2-rig2"), "builds/acms-v2-rig2/result.json"),
        (("acms-v2", "--fleet", "--output-dir", "builds/acms-v2-fleet"), "builds/acms-v2-fleet/result.json"),
        (("bunker-mining", "--output-dir", "builds/bunker-mining"), "builds/bunker-mining/result.json"),
    )
    reports: dict[tuple[str, ...], dict[str, Any]] = {}
    for arguments, relative_result in commands:
        report_text = _run([str(oce), *arguments, "--json"], cwd=run_dir, env=env)
        result_path = run_dir / relative_result
        if not result_path.is_file() or result_path.read_text(encoding="utf-8") != report_text:
            raise RuntimeError(f"installed {arguments[0]} result.json does not match stdout")
        reports[arguments] = json.loads(report_text)
    for key, machine in [(("build-plan",), "OCE-EXC-01"), (("build-plan", "--project", "cruise"), "GANTRY")]:
        plan = reports[key]
        if (plan["constructionAuthorized"] or plan["launchAuthorized"] or plan["physicalAutonomyAuthorized"]
                or machine not in plan["equipment"] or any(t["physicalStartAllowed"] for t in plan["tasks"])):
            raise RuntimeError("installed build-plan has invalid equipment or permissions")
    study = reports[("build-plan", "--earthworks", "--haulers", "3", "--output-dir", "builds/earthworks")]
    replay = study["details"]["earthworks"]["replay"]
    if replay["state"] != "SIMULATED_RECEIPTS_COMPLETE" or replay["physicalDispatchAllowed"]:
        raise RuntimeError("installed earthworks simulation has invalid status or permissions")
    limited = study["details"]["earthworks"]["excavatorEnergy"]["cases"]["OCE-EXC-01"]["oneChargeReplay"]
    if limited["state"] != "HOLD_EXCAVATOR_ENERGY" or limited["physicalDispatchAllowed"] or limited["automaticRestart"]:
        raise RuntimeError("installed single-charge comparison failed to hold")
    combined = study["details"]["earthworks"]["fleetEnergy"]["haulerProfiles"]["DW15e"]["configurations"]["ZX85-6EB-PLUS"]
    if (combined["limitingResources"] != ["HAULERS"] or combined["physicalDispatchAllowed"]
            or combined["heldBeforeTransfer"] != 190):
        raise RuntimeError("installed fleet energy comparison did not hold when the haulers ran short")
    returned = reports[mission]["details"]["earthworks"]["mission"]
    if (returned["hold"]["event"] != "returned" or returned["confirmedTrips"] != 5 or returned["returnedTrips"] != 4
            or returned["automaticRestart"] or returned["physicalDispatchAllowed"]):
        raise RuntimeError("installed earthwork mission did not retain the unverified return")
    staged = reports[temporary]["details"]["earthworks"]
    works = staged["temporaryWorks"]
    if (works["water"]["peak_ml"] != 180000 or works["water"]["stored_ml"] != 0
            or works["completedPassVolume_cm3"] != 136875000 or staged["mission"]["confirmedTrips"] != 215
            or works["physicalExcavationAllowed"]):
        raise RuntimeError("installed temporary works did not preserve sump storage and transfer custody")
    cost = reports[earthwork_costs]["details"]["earthworks"]["costStudy"]
    if (cost["lowestCampaign_cents"] != 47954300 or cost["lowestCostHaulers"] != [3]
            or cost["candidates"][0]["bestCampaign_cents"] is not None or cost["procurementAuthorized"]):
        raise RuntimeError("installed cost study did not rank equivalent completed runs")
    fill = reports[backfill]["details"]["backfill"]
    if (fill["reviewedVolume_cm3"] != 57037500 or fill["balance"]["reclaim"]["reviewed_g"] != 92421874
            or fill["balance"]["borrow"]["reviewed_g"] != 9104876 or fill["physicalBackfillAllowed"]):
        raise RuntimeError("installed backfill did not preserve screened and supplemental material custody")
    cycle_details = reports[cycle]["details"]
    arm = cycle_details["excavatorCycle"]
    if (arm["state"] != "HELD" or arm["segments"][0]["witness"]["obstacle"] != "GROUND-FAR"
            or arm["physicalDispatchAllowed"]
            or cycle_details["concreteFlow"]["baseline"]["volumeBalance_m3"]["placed"] != 0):
        raise RuntimeError("installed excavator cycle did not hold concrete after ground-wall interference")
    loaded_details = reports[loaded]["details"]
    static = loaded_details["excavatorLoad"]
    if (static["state"] != "HELD" or "TRACK_CONTACT" not in static["reasons"]
            or static["payload"]["maximum"]["payload_kg"] != 585.2 or static["physicalDispatchAllowed"]
            or loaded_details["concreteFlow"]["baseline"]["volumeBalance_m3"]["placed"] != 0):
        raise RuntimeError("installed loaded arm case failed to hold heavy spoil")
    ground = reports[mansion]["details"]["groundMonitor"]
    if ground["hold"] != {"task": "CHECK-2", "reasons": ["DIFFERENTIAL_UNCERTAIN"]} or ground["physicalLoadingAllowed"]:
        raise RuntimeError("installed mansion replay failed to hold on uncertain movement")
    shop = reports[frame]["details"]["frameShop"]
    if (shop["openedStock_kg"] != 2025 or shop["siteReplay"]["placedStoreys"] != 2
            or shop["siteReplay"]["reviewedStoreys"] != 1
            or shop["siteReplay"]["hold"] != ground["hold"] or shop["structuralRelease"]):
        raise RuntimeError("installed frame shop did not preserve the staged ground hold")
    blocks = reports[shipyard]["details"]["blockPlan"]
    if blocks["baseline"]["completion_min"] != 857 or blocks["launchAuthorized"]:
        raise RuntimeError("installed shipyard block replay changed completion or permission")
    handling = reports[dock]["details"]["blockPlan"]["dockHandling"]
    if (handling["custody"]["releasedBlocks"] != 6 or handling["custody"]["berthReservedFor"] is not None
            or handling["physicalDispatchAllowed"] or handling["liftVerified"]):
        raise RuntimeError("installed dock handling did not preserve final block custody")
    launch = reports[afloat]["details"]["floatOut"]
    if (launch["state"] != "SIMULATED_QUAY_HANDOFF" or launch["launchAuthorized"]
            or not launch["transitionReviewRequired"] or launch["totals"]["mass_kg"] != 70329330):
        raise RuntimeError("installed float-out did not preserve weight accounting or simulation boundary")
    fitted = reports[outfit]["details"]["quayOutfit"]
    if (fitted["baseline"]["state"] != "SIMULATED_OUTFIT_CHECKS_COMPLETE"
            or fitted["baseline"]["serviceReviewed"] != 6
            or fitted["baseline"]["cargoSeated_kg"] != 20550
            or fitted["baseline"]["completion_min"] != 970
            or fitted["additionalFactoryCell"]["change_min"] != -60
            or any(fitted[k] for k in ("trialAuthorized", "stabilityVerified",
                                       "physicalValidationPerformed", "automaticRestart"))):
        raise RuntimeError("installed quay-outfit did not preserve module custody or simulation boundary")
    plated = reports[plates]["details"]
    shop = plated["blockPlan"]["plateShop"]
    if (shop["issuedStock_kg"] != 24000 or shop["materialBalance"]["L1"]["usableBlank_g"] != 20100000
            or plated["floatOut"]["totals"]["mass_kg"] != launch["totals"]["mass_kg"]
            or shop["physicalFabricationAllowed"]):
        raise RuntimeError("installed plate shop did not separate issued steel and installed vessel weight")
    steel_details = reports[steel]["details"]
    if (steel_details["steelFlow"]["routes"]["scrap"]["receivedTotal_kg"] != 33400
            or steel_details["blockPlan"]["baseline"]["completion_min"] != 1012
            or reports[steel]["procurementAuthorized"]):
        raise RuntimeError("installed steel ledger failed to link receipts to the block plan")
    placed = reports[concrete]["details"]["concreteFlow"]
    if (placed["baseline"]["reviewed_m3"] != 17.6625 or placed["baseline"]["volumeBalance_m3"]["returned"] != 0.883125
            or placed["structuralRelease"]):
        raise RuntimeError("installed concrete flow has invalid review and return accounting")
    cad = reports[("export-cad",)]
    for case_name, expected_id in (
        ("lc002", "AN-LC-002A"),
        ("lc003", "AN-LC-003A"),
        ("hydraulic", "AN-HYD-001A"),
        ("electrical-thermal", "AN-ELC-001A"),
        ("brk001", "AN-BRK-001A"),
        ("str001", "AN-STR-001A"),
        ("hyd002", "AN-HYD-002A"),
        ("thm001", "AN-THM-001A"),
    ):
        report = reports[("analyze", "--case", case_name)]
        if (report["analysisId"] != expected_id
                or report["acceptanceStatus"] != "NOT_ASSESSED"
                or report["reviewStatus"] != "UNREVIEWED"
                or report["physicalValidationPerformed"]):
            raise RuntimeError(f"installed analyze --case {case_name} has invalid identity/status")
    hw_suite = reports[("acms-hardware", "--machine", "all")]
    if (hw_suite.get("schemaVersion") != "1.0.0"
            or hw_suite.get("machineCount") != 5
            or hw_suite.get("acceptanceStatus") != "NOT_ASSESSED"
            or hw_suite.get("reviewStatus") != "UNREVIEWED"
            or hw_suite.get("physicalValidationPerformed") is not False
            or "ENG-C03" not in hw_suite["machines"]["crawler-m2"]["surfacedContradictions"]
            or "ENG-C07" not in hw_suite["machines"]["crawler-m2"]["surfacedContradictions"]
            or "ENG-C04" not in hw_suite["machines"]["rail-arm01"]["surfacedContradictions"]
            or "ACC-014" not in hw_suite["machines"]["rail-arm01"]["surfacedContradictions"]):
        raise RuntimeError("installed acms-hardware --machine all has invalid identity/status/contradictions")
    cad_dir = run_dir / "builds/cad"
    expected = (
        "scene.obj", "scene.mtl", "blender_scene.py", "ctl01_bunker_physics.xml",
        "scene.scad", "scene_freecad.py",
    )
    if tuple(artifact["filename"] for artifact in cad["artifacts"]) != expected:
        raise RuntimeError("installed CAD manifest has wrong artifact names/order")
    for artifact in cad["artifacts"]:
        payload = (cad_dir / artifact["filename"]).read_bytes()
        if len(payload) != artifact["sizeBytes"] or hashlib.sha256(payload).hexdigest() != artifact["sha256"]:
            raise RuntimeError(f"installed CAD artifact hash/size mismatch: {artifact['filename']}")
    if "mtllib scene.mtl\n" not in (cad_dir / "scene.obj").read_text(encoding="utf-8"):
        raise RuntimeError("installed CAD OBJ lacks its scene.mtl reference")
    _check_powertrain_closures(reports[("powertrain",)])
    screen = reports[("site", "--mode", "screen")]
    adapt = reports[("site", "--mode", "adapt")]
    if screen["purchaseRecommendationMade"] or adapt["constructionAuthorized"]:
        raise RuntimeError("installed site commands made a prohibited decision")
    if reports[("economics",)]["procurementAuthorized"] or reports[("powertrain",)]["operationalRelease"]:
        raise RuntimeError("installed economics/powertrain made a prohibited release")
    if (reports[("operating-handoff",)]["construction_authorized"]
            or reports[("operating-handoff",)]["physical_operation_authorized"]
            or reports[("operating-handoff",)]["one_time_construction_energy_included"]):
        raise RuntimeError("installed operating-handoff violated separation or authorization boundaries")
    if (reports[("robot-interfaces",)]["manufacturing_release"]
            or reports[("robot-interfaces",)]["construction_authorized"]
            or reports[("robot-interfaces",)]["human_gates_resolved"] != 0):
        raise RuntimeError("installed robot-interfaces violated gate or non-release boundaries")
    if (reports[("operating-cycles",)]["construction_authorized"]
            or reports[("operating-cycles",)]["physical_operation_authorized"]
            or reports[("operating-cycles",)]["one_time_construction_energy_included"]
            or reports[("operating-cycles",)]["human_gate_rollup"]["human_gates_resolved"] != 0):
        raise RuntimeError("installed operating-cycles violated separation, authorization, or gate boundaries")
    agriculture = reports[("agriculture-support",)]
    if (agriculture["simulation_only"] is not True
            or agriculture["physical_operation_authorized"]
            or agriculture["agronomic_claim_allowed"]
            or agriculture["construction_authorized"]
            or agriculture["human_gate_rollup"]["human_gates_resolved"] != 0):
        raise RuntimeError("installed agriculture-support violated simulation, gate, or non-authorization boundaries")
    cat_kit = reports[("catalog", "--kit", "OCE-MPG-01:APP-MPG-COMPACT-2L3B", "OCE-CTL-01", "--output-dir", "builds/catalog-kit")]
    if (cat_kit["counts"]["equipment_total"] != 27
            or cat_kit["counts"]["applications_total"] != 38
            or "kit_consolidation_plan" not in cat_kit
            or cat_kit["kit_consolidation_plan"]["summary"]["sku_reuse_reduction_count"] <= 0):
        raise RuntimeError("installed catalog --kit report failed consolidation checks")
    sr = reports[("showroom-export",)]
    sr_dir = run_dir / "builds/showroom"
    if len(sr["artifacts"]) != 15 or sr["external_tool_execution_performed"] is not False:
        raise RuntimeError("installed showroom-export manifest did not emit all 15 artifacts")
    for art in sr["artifacts"]:
        raw = (sr_dir / art["filename"]).read_bytes()
        if len(raw) != art["size_bytes"] or hashlib.sha256(raw).hexdigest() != art["sha256"] or not art.get("media_type"):
            raise RuntimeError(f"installed showroom-export artifact mismatch: {art['filename']}")
    mpg_direct = reports[("mpg-analyze",)]
    mpg_alias = reports[("analyze", "--case", "mpg001", "--output-dir", "builds/analysis/mpg001-alias")]
    if mpg_direct != mpg_alias or mpg_direct["results"]["hydraulicLift"]["reevingRatio"] != 2:
        raise RuntimeError("installed analyze --case mpg001 differs from mpg-analyze or lacks 2:1 reeved baseline")
    for sim_cmd, sim_dir_rel, expected_drive in (
        (("mpg-sim", "--scenario", "dining-rush", "--output-dir", "builds/mpg-sim-dining"), "builds/mpg-sim-dining", "hyd_2to1"),
        (("mpg-sim", "--scenario", "tower-4l2b", "--output-dir", "builds/mpg-sim-tower"), "builds/mpg-sim-tower", "chain_hoist"),
    ):
        sim_rep = reports[sim_cmd]
        sim_dir = run_dir / sim_dir_rel
        if (sim_rep["analysisId"] != "AN-MPG-002A"
                or sim_rep["gridSummary"]["driveArchitecture"] != expected_drive
                or sim_rep["safetyInterlockSummary"]["mutualExclusionViolations"] != 0
                or not (sim_dir / "timeline.svg").is_file()
                or not (sim_dir / "mpg01_puzzle_physics.xml").is_file()):
            raise RuntimeError(f"installed mpg-sim ({expected_drive}) failed artifact or safety checks")
    det_rep = reports[("mpg-detail", "--output-dir", "builds/mpg-detail")]
    det_dir = run_dir / "builds/mpg-detail"
    if (det_rep["analysisId"] != "AN-MPG-003A"
            or len(det_rep["componentFmea"]) != 10
            or not det_rep["dropLatchDetail"]["springLocksBeforeGravityDrop"]
            or not all((det_dir / fname).is_file() for fname in det_rep["drawingFiles"])):
        raise RuntimeError("installed mpg-detail failed artifact or FMEA checks")
    bench_rep = reports[("mpg-bench", "--output-dir", "builds/mpg-bench")]
    bench_dir = run_dir / "builds/mpg-bench"
    if (bench_rep["analysisId"] != "AN-MPG-004A"
            or bench_rep["physicalValidationPerformed"] is not False
            or bench_rep["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or not bench_rep["recordAnalysis"]["allRequiredMatrixRunsPresent"]
            or not bench_rep["recordAnalysis"]["allGatesPass"]
            or len(bench_rep["recordAnalysis"]["gateDiagnostics"]) != 7
            or not (bench_dir / "DWG-MPG-04-proof-bench-and-chain-gauge.svg").is_file()
            or bench_rep["recordAnalysis"]["recordsSha256"] not in (bench_dir / "report.html").read_text("ascii")):
        raise RuntimeError("installed mpg-bench failed artifact, epistemic, or 7-gate checks")
    elec_rep = reports[("mpg-electrical", "--output-dir", "builds/mpg-electrical")]
    elec_dir = run_dir / "builds/mpg-electrical"
    if (elec_rep["analysisId"] != "AN-MPG-005A"
            or elec_rep["physicalValidationPerformed"] is not False
            or elec_rep["protectionSettingsStatus"] != "TBD"
            or elec_rep["sensorValidityMatrix"]["bomSensorTotalCount"] != 24
            or not elec_rep["lightCurtainAndEnvelopeSafety"]["meetsSetbackScreen"]
            or not (elec_dir / "DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg").is_file()):
        raise RuntimeError("installed mpg-electrical failed artifact, epistemic, or safety-chain checks")
    frame_rep = reports[("mpg-frame", "--output-dir", "builds/mpg-frame")]
    frame_dir = run_dir / "builds/mpg-frame"
    if (frame_rep["analysisId"] != "AN-MPG-006A"
            or frame_rep["physicalValidationPerformed"] is not False
            or frame_rep["structuralDesignStatus"] != "TBD"
            or not frame_rep["portalFrameSummary"]["allEquilibriumResidualsVerified"]
            or not (frame_dir / "DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg").is_file()):
        raise RuntimeError("installed mpg-frame failed artifact, epistemic, or frame-solver checks")
    ls_rep = reports[("mpg-lift-sync", "--output-dir", "builds/mpg-lift-sync")]
    ls_dir = run_dir / "builds/mpg-lift-sync"
    if (ls_rep["analysisId"] != "AN-MPG-007A"
            or ls_rep["physicalValidationPerformed"] is not False
            or ls_rep["hydraulicSyncDesignStatus"] != "TBD"
            or ls_rep["palletStructuralStatus"] != "TBD"
            or not ls_rep["palletGrillageScreen"]["summary"]["allEquilibriumResidualsVerified"]
            or not (ls_dir / "DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg").is_file()):
        raise RuntimeError("installed mpg-lift-sync failed artifact, epistemic, or lift-sync checks")
    fnd_rep = reports[("mpg-foundation", "--output-dir", "builds/mpg-foundation")]
    fnd_dir = run_dir / "builds/mpg-foundation"
    if (fnd_rep["analysisId"] != "AN-MPG-009A"
            or fnd_rep["physicalValidationPerformed"] is not False
            or fnd_rep["foundationDesignStatus"] != "TBD"
            or not fnd_rep["foundationSummary"]["allBaseplateEquilibriumResidualsVerified"]
            or not (fnd_dir / "DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg").is_file()):
        raise RuntimeError("installed mpg-foundation failed artifact, epistemic, or foundation checks")
    ec_rep = reports[("mpg-erection-climate", "--output-dir", "builds/mpg-erection-climate")]
    ec_dir = run_dir / "builds/mpg-erection-climate"
    if (ec_rep["analysisId"] != "AN-MPG-010A"
            or ec_rep["physicalValidationPerformed"] is not False
            or ec_rep["erectionAndClimateDesignStatus"] != "TBD"
            or not ec_rep["summary"]["shimmedSlottedRailMaintainsClearance"]
            or not ec_rep["summary"]["servicePropsPassAllCasesIncluding2xProof"]
            or not (ec_dir / "DWG-MPG-10-erection-tolerance-climate-and-service-props.svg").is_file()):
        raise RuntimeError("installed mpg-erection-climate failed artifact, epistemic, or climate/prop checks")
    df_rep = reports[("mpg-dynamics-fatigue", "--output-dir", "builds/mpg-dynamics-fatigue")]
    df_dir = run_dir / "builds/mpg-dynamics-fatigue"
    if (df_rep["analysisId"] != "AN-MPG-011A"
            or df_rep["physicalValidationPerformed"] is not False
            or df_rep["dynamicsAndFatigueDesignStatus"] != "TBD"
            or not df_rep["summary"]["allModalEigenResidualsVerified"]
            or not df_rep["summary"]["fourLevelBracedBaseWeldInfiniteLife"]
            or not (df_dir / "DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg").is_file()):
        raise RuntimeError("installed mpg-dynamics-fatigue failed artifact, epistemic, or dynamics/fatigue checks")
    ha_rep = reports[("mpg-hydraulics-acoustics", "--output-dir", "builds/mpg-hydraulics-acoustics")]
    ha_dir = run_dir / "builds/mpg-hydraulics-acoustics"
    if (ha_rep["analysisId"] != "AN-MPG-012A"
            or ha_rep["physicalValidationPerformed"] is not False
            or ha_rep["hydraulicsAndAcousticsDesignStatus"] != "TBD"
            or not ha_rep["summary"]["allTransientsWithin25MPaHoseRating"]
            or not ha_rep["summary"]["allPressuresExceedSkinInjectionThreshold"]
            or not ha_rep["summary"]["shroud50mmPassesNighttime50dBAAt15m"]
            or not (ha_dir / "DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg").is_file()):
        raise RuntimeError("installed mpg-hydraulics-acoustics failed artifact, epistemic, or hydraulics/acoustics checks")
    sf_rep = reports[("mpg-space-frame", "--output-dir", "builds/mpg-space-frame")]
    sf_dir = run_dir / "builds/mpg-space-frame"
    if (sf_rep["analysisId"] != "AN-MPG-013A"
            or sf_rep["physicalValidationPerformed"] is not False
            or sf_rep["spaceFrameDesignStatus"] != "TBD"
            or not sf_rep["summary"]["allEquilibriumResidualsVerified"]
            or not sf_rep["summary"]["parity2dTo3dVerified"]
            or not sf_rep["summary"]["cBox4l2bPassesHOver400AndAisc"]
            or not (sf_dir / "DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg").is_file()):
        raise RuntimeError("installed mpg-space-frame failed artifact, epistemic, or 3D space-frame checks")
    dq_rep = reports[("mpg-dispatch-queue", "--output-dir", "builds/mpg-dispatch-queue")]
    dq_dir = run_dir / "builds/mpg-dispatch-queue"
    if (dq_rep["analysisId"] != "AN-MPG-014A"
            or dq_rep["physicalValidationPerformed"] is not False
            or dq_rep["dispatchQueueDesignStatus"] != "TBD"
            or not dq_rep["summary"]["mg1PollaczekKhinchineParityVerified"]
            or not dq_rep["summary"]["twoLevelHigherThroughputThanFourLevel"]
            or not dq_rep["summary"]["summer45cPassiveFifoTriggersThermalLockouts"]
            or not dq_rep["summary"]["summer45cActiveCoolerPreposZeroLockouts"]
            or not (dq_dir / "DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg").is_file()):
        raise RuntimeError("installed mpg-dispatch-queue failed artifact, epistemic, or queueing/thermal checks")
    fcc_rep = reports[("mpg-fire-corrosion-carbon", "--output-dir", "builds/mpg-fire-corrosion-carbon")]
    fcc_dir = run_dir / "builds/mpg-fire-corrosion-carbon"
    if (fcc_rep["analysisId"] != "AN-MPG-015A"
            or fcc_rep["physicalValidationPerformed"] is not False
            or fcc_rep["fireCorrosionCarbonDesignStatus"] != "TBD"
            or not fcc_rep["summary"]["rk4ConvectiveAnalyticalParityVerified"]
            or not fcc_rep["summary"]["board25mmAchievesR60BothColumns"]
            or not fcc_rep["summary"]["eafStrictlyLowerThanBofAndRcDeck"]
            or not (fcc_dir / "DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg").is_file()):
        raise RuntimeError("installed mpg-fire-corrosion-carbon failed artifact, epistemic, or fire/corrosion/carbon checks")
    ve_rep = reports[("mpg-vehicle-ergonomics", "--output-dir", "builds/mpg-vehicle-ergonomics")]
    ve_dir = run_dir / "builds/mpg-vehicle-ergonomics"
    if (ve_rep["analysisId"] != "AN-MPG-016A"
            or ve_rep["physicalValidationPerformed"] is not False
            or ve_rep["vehicleErgonomicsDesignStatus"] != "TBD"
            or not ve_rep["summary"]["rampAnalyticalParityVerified"]
            or not ve_rep["summary"]["ackermannRadiusParityVerified"]
            or not ve_rep["summary"]["reverseStrictlyTighterThanForwardAllCases"]
            or not (ve_dir / "DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg").is_file()):
        raise RuntimeError("installed mpg-vehicle-ergonomics failed artifact, epistemic, or vehicle ergonomics checks")
    pbe_rep = reports[("mpg-power-blackout-ev", "--output-dir", "builds/mpg-power-blackout-ev")]
    pbe_dir = run_dir / "builds/mpg-power-blackout-ev"
    if (pbe_rep["analysisId"] != "AN-MPG-017A"
            or pbe_rep["physicalValidationPerformed"] is not False
            or pbe_rep["powerBlackoutEvDesignStatus"] != "TBD"
            or not pbe_rep["summary"]["evacuationEnergyParityVerified"]
            or not pbe_rep["summary"]["lfpQuadraticParityVerified"]
            or not pbe_rep["summary"]["residential230v16aWithLfpPasses"]
            or not (pbe_dir / "DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg").is_file()):
        raise RuntimeError("installed mpg-power-blackout-ev failed artifact, epistemic, or blackout/LFP/PV/EV checks")
    iv2_rep = reports[("mpg-interlock-v2", "--output-dir", "builds/mpg-interlock-v2")]
    iv2_dir = run_dir / "builds/mpg-interlock-v2"
    if (iv2_rep["analysisId"] != "AN-MPG-018A"
            or iv2_rep["physicalValidationPerformed"] is not False
            or iv2_rep["safetyRated"] is not False
            or iv2_rep["v2SetpointStatus"] != "TBD"
            or not iv2_rep["summary"]["allThresholdsMatchUpstream"]
            or iv2_rep["summary"]["totalCounterexamplesFound"] != 0
            or not iv2_rep["summary"]["allHilScenariosMatched"]
            or not (iv2_dir / "DWG-MPG-18-interlock-v2-dual-channel-hil-and-model-check.svg").is_file()):
        raise RuntimeError("installed mpg-interlock-v2 failed artifact, epistemic, or Interlock v2 checks")
    ir_rep = reports[("mpg-interlock-reliability", "--output-dir", "builds/mpg-interlock-reliability")]
    ir_dir = run_dir / "builds/mpg-interlock-reliability"
    if (ir_rep["analysisId"] != "AN-MPG-019A"
            or ir_rep["physicalValidationPerformed"] is not False
            or ir_rep["safetyRated"] is not False
            or ir_rep["reliabilityDataStatus"] != "TBD"
            or ir_rep["bandLabelNotice"] != "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM"
            or not ir_rep["summary"]["allUpstreamSyncMatched"]
            or ir_rep["summary"]["safetyFunctionsEvaluated"] != 8
            or not (ir_dir / "DWG-MPG-19-interlock-reliability-pfh-spurious-trip-and-proof-test.svg").is_file()):
        raise RuntimeError("installed mpg-interlock-reliability failed artifact, epistemic, or reliability checks")
    bm_rep = reports[("bunker-mining", "--output-dir", "builds/bunker-mining")]
    bm_dir = run_dir / "builds/bunker-mining"
    if (bm_rep["schema"] != "open-construction-equipment/bunker-mining/1"
            or bm_rep["status"] != "SIMULATED_UNREVIEWED"
            or bm_rep["physicalValidationPerformed"] is not False
            or bm_rep["constructionAuthorized"] is not False
            or bm_rep["occupancyAuthorized"] is not False
            or bm_rep["quotesObtained"] is not False
            or bm_rep["equipmentAndMaintenance"]["catalogEquipmentTotal"] != 27
            or not bm_rep["equipmentAndMaintenance"]["gapClosures"]["oceExc01DepthGapClosed"]["closed"]
            or not bm_rep["equipmentAndMaintenance"]["gapClosures"]["oceExc01EnergyGapClosed"]["closed"]
            or not all((bm_dir / fname).is_file() for fname in bm_rep["drawingFiles"])):
        raise RuntimeError("installed bunker-mining failed artifact, epistemic, or gap-closure checks")
    committed_matches = (
        ("builds/settlement-001/contribution.json", "examples/settlement-001/contribution.json"),
        ("builds/fab-schedule/result.json", "examples/settlement-002/fab-schedule.json"),
        ("builds/settlement-002/fab-schedule.json", "examples/settlement-002/fab-schedule.json"),
        ("builds/settlement-002/contribution.json", "examples/settlement-002/contribution.json"),
        ("builds/implement-matrix/result.json", "examples/settlement-003/implement-matrix.json"),
        ("builds/settlement-003/result.json", "examples/settlement-003/operations-contribution.json"),
        ("builds/settlement-003/implement-matrix.json", "examples/settlement-003/implement-matrix.json"),
        ("builds/cap-inc-fab-plan/result.json", "examples/settlement-004/cap-inc-fab-plan.json"),
        ("builds/settlement-004/result.json", "examples/settlement-004/operations-contribution.json"),
        ("builds/settlement-004/cap-inc-fab-plan.json", "examples/settlement-004/cap-inc-fab-plan.json"),
        ("builds/settlement-005/result.json", "examples/settlement-005/operations-contribution.json"),
        ("builds/cap-inc-fab-plan-v2/result.json", "examples/settlement-005/cap-inc-fab-plan-v2.json"),
        ("builds/settlement-006/result.json", "examples/settlement-006/operations-contribution.json"),
        ("builds/workshop-gantt-v1/result.json", "examples/settlement-006/workshop-gantt-and-power-profile.json"),
        ("builds/settlement-007/result.json", "examples/settlement-007/operations-contribution.json"),
        ("builds/workshop-campaign-bom-v1/result.json", "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json"),
    )
    for produced_rel, committed_rel in committed_matches:
        if (run_dir / produced_rel).read_bytes() != (repo_root / committed_rel).read_bytes():
            raise RuntimeError(f"installed output {produced_rel} drifted from {committed_rel}")
    for source_only_args in (
        ("fab-readiness", "--json"),
        ("fab-readiness", "--check"),
        ("mpg-safety-case", "--json"),
        ("build-explorer", "--json"),
        ("build-explorer", "--check"),
        ("portfolio-summary", "--json"),
        ("portfolio-summary", "--check"),
        ("acms-check", "--json"),
        ("acms-engineering", "--json"),
        ("acms-engineering", "--check"),
        ("acms-workcell", "--json"),
        ("acms-workcell", "--check"),
        ("acms-supply", "--json"),
        ("acms-supply", "--check"),
        ("acms-v2", "--check"),
        ("acms-v2", "--studio"),
        ("bunker-mining", "--check"),
        ("bunker-mining", "--studio"),
    ):
        fail_result = _run_raw([str(oce), *source_only_args], cwd=run_dir, env=env)
        if fail_result.returncode != 2 or "ERROR:" not in fail_result.stderr or "Traceback" in fail_result.stderr:
            raise RuntimeError(
                f"installed {' '.join(source_only_args)} did not fail closed with exit 2 outside a source checkout: "
                f"rc={fail_result.returncode}, stderr={fail_result.stderr!r}"
            )
        if source_only_args[0] == "fab-readiness" and ".scad" not in fail_result.stderr:
            raise RuntimeError(f"installed {' '.join(source_only_args)} stderr did not mention .scad: {fail_result.stderr!r}")
    print("Installed extended commands passed (incl. build-plan, acms-hardware, acms-v2 --rig0/--rig1/--rig2/--fleet); "
          "fab-readiness, build-explorer, portfolio-summary, and acms-{check,engineering,workcell,supply} failed closed with exit 2 (0 .scad, 0 docs/, 0 projects/acms01 in wheel)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-build-tools", action="store_true",
                        help="fail instead of reporting a skip when setuptools >=77 is unavailable")
    args = parser.parse_args(argv)
    setuptools_version = _build_tools()
    if setuptools_version is None:
        message = "WHEEL SMOKE SKIPPED: preinstalled pip and setuptools >=77 required for offline PEP 517 build"
        if args.require_build_tools:
            print(f"ERROR: {message}", file=sys.stderr)
            return 2
        print(message)
        return 0
    print(f"Offline build backend: setuptools {setuptools_version}; no dependency downloads")
    env = os.environ.copy()
    env["PIP_NO_INDEX"] = "1"
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    with tempfile.TemporaryDirectory(prefix="oce-wheel-smoke-") as directory:
        work = Path(directory)
        source = work / "source"
        ignore = shutil.ignore_patterns(".git", ".venv", "venv", "builds", "__pycache__", "*.egg-info")
        shutil.copytree(ROOT, source, ignore=ignore)
        (work / "build").mkdir()
        (work / "dist").mkdir()
        _run([sys.executable, "-m", "pip", "wheel", "--no-index", "--no-deps", "--no-build-isolation",
              "--wheel-dir", str(work / "dist"), str(source)], cwd=work / "build", env=env)
        wheels = list((work / "dist").glob("*.whl"))
        if len(wheels) != 1:
            raise RuntimeError(f"expected one wheel, found {len(wheels)}")
        wheel = wheels[0]
        check_wheel_archive(wheel, ROOT)
        target = work / "venv"
        venv.EnvBuilder(with_pip=False, clear=True, symlinks=True).create(target)
        python = target / "bin/python"
        oce = target / "bin/oce"
        # Use the already-available outer pip; ensurepip is not a build dependency.
        _run([sys.executable, "-m", "pip", "--python", str(python),
              "install", "--no-index", "--no-deps", str(wheel)], cwd=work, env=env)
        run_dir = work / "clean-run"
        run_dir.mkdir()
        installed_env = env.copy()
        installed_env.pop("PYTHONPATH", None)
        validation = json.loads(_run([str(oce), "validate", "--json"], cwd=run_dir, env=installed_env))
        check_package_validation(validation)
        simulation = json.loads(_run([str(oce), "simulate", "--json"], cwd=run_dir, env=installed_env))
        if simulation["status"] != "succeeded":
            raise RuntimeError(f"installed default simulation failed: {simulation['finalReasons']}")
        if not (run_dir / "builds/demo/result.json").is_file() or not (run_dir / "builds/demo/trajectory.svg").is_file():
            raise RuntimeError("installed simulation did not write default reports in the clean working directory")
        analysis = json.loads(_run([str(oce), "analyze", "--json"], cwd=run_dir, env=installed_env))
        if (analysis["analysisId"] != "AN-LC-001A" or analysis["acceptanceStatus"] != "NOT_ASSESSED"
                or analysis["reviewStatus"] != "UNREVIEWED" or analysis["physicalValidationPerformed"]):
            raise RuntimeError(f"installed analysis has wrong identity/status: {analysis}")
        analysis_path = run_dir / "builds/analysis/lc001/result.json"
        if not analysis_path.is_file() or json.loads(analysis_path.read_text(encoding="utf-8")) != analysis:
            raise RuntimeError("installed analysis did not write matching default deterministic output")
        bunker = json.loads(_run([str(oce), "bunker", "--json"], cwd=run_dir, env=installed_env))
        if (bunker["projectId"] != "BUNKER-01" or bunker["constructionAuthorized"]
                or bunker["physicalValidationPerformed"]
                or bunker["readinessStatus"] != "BLOCKED_UNRESOLVED_HUMAN_GATES"
                or len(bunker["unresolvedGateIds"]) != 15):
            raise RuntimeError(f"installed bunker plan has wrong identity/status: {bunker}")
        bunker_dir = run_dir / "builds/bunker01"
        bunker_json = bunker_dir / "result.json"
        bunker_svg = bunker_dir / "schedule.svg"
        if not bunker_json.is_file() or json.loads(bunker_json.read_text(encoding="utf-8")) != bunker:
            raise RuntimeError("installed bunker planner did not write matching deterministic JSON")
        if not bunker_svg.is_file() or "SYNTHETIC PLAN — CONSTRUCTION BLOCKED" not in bunker_svg.read_text(encoding="utf-8"):
            raise RuntimeError("installed bunker planner did not write blocked schedule SVG")
        bunker_energy_path = bunker_dir / "construction-energy.json"
        if not bunker_energy_path.is_file():
            raise RuntimeError("installed bunker planner did not write construction-energy JSON")
        bunker_energy = json.loads(bunker_energy_path.read_text(encoding="utf-8"))
        unknown_packages = [row for row in bunker_energy["workPackages"] if row["estimateStatus"] == "UNKNOWN"]
        unknown_fleet = [row for row in bunker_energy["fleet"] if row["estimateStatus"] == "UNKNOWN"]
        if (bunker_energy != bunker["constructionEnergy"] or bunker_energy["modeledOnlySubtotal_kWh"] != 246
                or len(unknown_packages) != 14 or len(unknown_fleet) != 1
                or any(row["electricEnergy_kWh"] is not None for row in unknown_packages + unknown_fleet)
                or bunker_energy["habitatDailyOperatingDemandIncluded"]):
            raise RuntimeError("installed bunker construction-energy export has invalid coverage or scope")
        manifest = json.loads((bunker_dir / "component-manifest.json").read_text(encoding="utf-8"))
        unknown_ids = sorted(row["packageId"] for row in unknown_packages) + [
            row["fleetId"] for row in unknown_fleet
        ]
        if (manifest["unknownEnergyIds"] != sorted(unknown_ids)
                or manifest["constructionAuthorized"] or manifest["physicalValidationPerformed"]
                or manifest["habitatDailyOperatingDemandIncluded"]):
            raise RuntimeError("installed bunker component manifest has invalid coverage or scope")
        resources = json.loads((bunker_dir / "construction-resources.json").read_text(encoding="utf-8"))
        if (resources["quantities"] != bunker["quantities"]
                or resources["constructionEnergy"] != bunker_energy
                or resources["planRevision"] != bunker_energy["sources"][0]["revision"]
                or resources["unresolvedGateIds"] != bunker["unresolvedGateIds"]
                or resources["constructionAuthorized"] or resources["physicalValidationPerformed"]
                or resources["habitatDailyOperatingDemandIncluded"]):
            raise RuntimeError("installed bunker construction resources have invalid reconciliation or scope")
        _run([str(oce), "bunker", "--multilevel", "--json"], cwd=run_dir, env=installed_env)
        multilevel = json.loads(
            (bunker_dir / "construction-resources-multilevel.json").read_text(encoding="utf-8")
        )
        if (multilevel["exportId"] != "BUNKER-01-CONSTRUCTION-RESOURCES-MULTILEVEL"
                or multilevel["levelCount"] != 3
                or len(multilevel["quantities"]["multilevel"]["levels"]) != 3
                or multilevel["verticalTransportEnergy"]["estimateStatus"] != "MODELED_SYNTHETIC"
                or multilevel["constructionEnergy"]["unknownWorkPackageCount"] != 14
                or multilevel["constructionAuthorized"] or multilevel["physicalValidationPerformed"]
                or multilevel["habitable"] or not multilevel["nonHabitable"]
                or not multilevel["constructionBlocked"]):
            raise RuntimeError("installed bunker multilevel resources have invalid coverage or scope")
        _run([str(oce), "bunker", "--gate-evidence-ledger", "--json"], cwd=run_dir, env=installed_env)
        gate_ledger = json.loads((bunker_dir / "gate-evidence-ledger.json").read_text(encoding="utf-8"))
        if (gate_ledger["schema"] != "open-construction-equipment/bunker-gate-evidence-ledger/1"
                or gate_ledger["construction_authorized"]
                or gate_ledger["physical_validation_performed"]
                or gate_ledger["acceptance_performed"]
                or gate_ledger["human_gates_total"] != 15
                or gate_ledger["human_gates_resolved"] != 0
                or not gate_ledger["all_human_gates_unresolved"]):
            raise RuntimeError("installed bunker gate-evidence ledger has invalid coverage or status")
        compared = json.loads(
            _run([str(oce), "compare-bunker-schedule", str(bunker_json)], cwd=run_dir, env=installed_env)
        )
        if not compared["graphMatches"]:
            raise RuntimeError("installed compare-bunker-schedule failed on default BUNKER-01 result")
        maintenance = json.loads(_run([str(oce), "maintenance", "--json"], cwd=run_dir, env=installed_env))
        if maintenance["summary"]["total"] != 20 or maintenance["platform"] != "OCE-CTL-01":
            raise RuntimeError("installed CTL-01 maintenance data is incomplete")
        mpg_maint = json.loads(_run([str(oce), "maintenance", "--platform", "mpg01", "--json"], cwd=run_dir, env=installed_env))
        if mpg_maint["summary"]["total"] != 14 or mpg_maint["platform"] != "OCE-MPG-01":
            raise RuntimeError("installed MPG-01 maintenance data is incomplete")
        bom = json.loads(_run([str(oce), "bom", "--json"], cwd=run_dir, env=installed_env))
        if bom["itemCount"] != 63:
            raise RuntimeError("installed BOM data is incomplete")
        pkg_share = target / "share/open-construction-equipment"
        for bom_rel, expected_platform, min_items in (
            ("hardware/mpg01/bom/mpg01-bom.csv", "OCE-MPG-01", 10),
            ("hardware/acms-printer01/bom/acms-printer01-bom.csv", "ACMS-PRINTER-01", 10),
            ("hardware/acms-batcher01/bom/acms-batcher01-bom.csv", "ACMS-BATCHER-01", 10),
            ("hardware/acms-carrier01/bom/acms-carrier01-bom.csv", "ACMS-CARRIER-01", 10),
            ("hardware/acms-crawler-m2/bom/acms-crawler-m2-bom.csv", "ACMS-CRAWLER-M2", 10),
            ("hardware/acms-rail-arm01/bom/acms-rail-arm01-bom.csv", "ACMS-RAIL-ARM-01", 10),
            ("hardware/acms-v2-m-earth/bom/acms-v2-m-earth-bom.csv", "ACMS-V2-M-EARTH", 11),
            ("hardware/acms-v2-m-press/bom/acms-v2-m-press-bom.csv", "ACMS-V2-M-PRESS", 11),
            ("hardware/acms-v2-m-set/bom/acms-v2-m-set-bom.csv", "ACMS-V2-M-SET", 11),
            ("hardware/acms-v2-m-serve/bom/acms-v2-m-serve-bom.csv", "ACMS-V2-M-SERVE", 11),
            ("hardware/acms-v2-manifold-6s/bom/acms-v2-manifold-6s-bom.csv", "ACMS-V2-MANIFOLD-6S", 11),
            ("hardware/acms-v2-spine-2700/bom/acms-v2-spine-2700-bom.csv", "ACMS-V2-SPINE-2700", 11),
            ("hardware/acms-v2-rig1-manifold-bench/bom/acms-v2-rig1-bom.csv", "ACMS-V2-RIG1-MANIFOLD-BENCH", 12),
            ("hardware/acms-v2-rig2-mpress-die/bom/acms-v2-rig2-bom.csv", "ACMS-V2-RIG2-MPRESS-DIE", 17),
            ("hardware/acms-v2-rig3-mset-truss/bom/acms-v2-rig3-bom.csv", "ACMS-V2-RIG3-MSET-TRUSS", 12),
            ("hardware/acms-v2-rig4-mserve-spine/bom/acms-v2-rig4-bom.csv", "ACMS-V2-RIG4-MSERVE-SPINE", 12),
            ("hardware/acms-v2-rig5-closed-loop-room/bom/acms-v2-rig5-bom.csv", "ACMS-V2-RIG5-CLOSED-LOOP-ROOM", 12),
            ("hardware/acms-v2-feedstock-cells/bom/acms-v2-feedstock-cells-bom.csv", "ACMS-V2-FEEDSTOCK-CELLS", 12),
            ("hardware/acms-v2-rig0-mearth-site/bom/acms-v2-rig0-bom.csv", "ACMS-V2-RIG0-MEARTH-SITE", 11),
            ("hardware/acms-v2-fleet-bootstrap/bom/acms-v2-fleet-bootstrap-bom.csv", "ACMS-V2-FLEET-BOOTSTRAP", 12),
            ("hardware/oce-exc-deep01/bom/oce-exc-deep01-bom.csv", "OCE-EXC-DEEP-01", 15),
            ("hardware/oce-quarry-plant01/bom/oce-quarry-plant01-bom.csv", "OCE-QUARRY-PLANT-01", 15),
            ("hardware/oce-mine-underground01/bom/oce-mine-underground01-bom.csv", "OCE-MINE-UNDERGROUND-01", 15),
        ):
            extra_bom = json.loads(
                _run([str(oce), "bom", "--bom", str(pkg_share / bom_rel), "--json"], cwd=run_dir, env=installed_env)
            )
            if extra_bom.get("platform") != expected_platform or extra_bom.get("itemCount", 0) < min_items:
                raise RuntimeError(f"installed packaged BOM check failed for {bom_rel}: {extra_bom}")
        check_installed_new_commands(run_dir, oce, installed_env, repo_root=ROOT)
        _run([str(python), "-c",
              "import importlib.util; assert all(importlib.util.find_spec(name) is None "
              "for name in ('cadquery', 'mujoco', 'jsonschema'))"],
             cwd=run_dir, env=installed_env)
        print(f"Wheel: {wheel.name}")
        print(f"Installed validation: {validation['status']} ({validation['validationScope']}; "
              f"{validation['jsonFilesChecked']} JSON, {validation['csvFilesChecked']} CSV)")
        print(f"Installed demo: {simulation['status']}; duration {simulation['metrics']['duration_s']:.3f} s; "
              f"goal error {simulation['metrics']['finalGoalError_m']:.3f} m")
        print(f"Installed analysis: {analysis['analysisId']}; resultant x {analysis['results']['resultantX_m']:.6f} m; "
              f"acceptance {analysis['acceptanceStatus']}")
        print(f"Installed BUNKER-01: {bunker['schedule']['syntheticDurationHours']:g} synthetic h; "
              f"{bunker['energy']['modeledOnlyElectricEnergy_kWh']:g} modeled-only kWh; construction BLOCKED")
        print(f"Installed maintenance/BOM: {maintenance['summary']['total']} service items; {bom['itemCount']} BOM items")
        print("Wheel licenses/NOTICE/data-files: complete, byte-identical to source, 0 .scad and 0 docs/ entries")
        print("WHEEL SMOKE PASSED — clean non-editable install, all wheel-runnable commands + source-only commands exit 2, simulation only.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"WHEEL SMOKE FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

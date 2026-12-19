# SPDX-License-Identifier: Apache-2.0
"""Deterministic, blocked material-to-project equipment trade studies."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from . import bunker
from .backfill import backfill
from .build_routes import CATALOG, EQUIPMENT, FEEDBACK, FLEET, PROJECTS, Step, bunker_route, mansion_route, ship_route
from .build_screens import bunker_power, excavation_screen, foundation_screen, site_screen, yard_screen
from .config import ConfigError, load_json
from .concrete_flow import concrete_flow
from .earthworks import SKIP_M3, earthworks_study
from .excavator_cycle import excavator_cycle
from .equipment_catalog import (
    CATALOG_DATABASE_REL, load_equipment_database, plan_equipment_kit, resolve_application_part_usages,
)
from .float_out import float_out
from .frame_shop import frame_shop
from .ground_monitor import ground_monitor
from .operations_handoff import export_robot_interfaces
from .powertrain import load_powertrain_input
from .quay_outfit import quay_outfit
from .resources import default_data_root
from .shipyard import block_plan, planned_steel_lots
from .steel_flow import PRODUCTS, steel_flow

SCHEMA = "open-construction-equipment/build-plan/1"
CONTROLS = ("native", "legacy", "manual")
NOTICE = (
    "AI-authored synthetic study. All reviews unresolved. No physical work, autonomy, "
    "fabrication, procurement, entry, occupancy, launch or service authorized."
)


def _count(value: int, name: str, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{name} must be an integer from {low} to {high}")


def _bunker_data(root: Path, catalog: dict, density: float | None, steel: str) -> tuple[list[Step], dict, list]:
    base = root / "projects/bunker01"
    folder = base / "construction"
    work, gates = folder / "work-breakdown.csv", folder / "quality-gates.csv"
    registers = bunker.load_bunker_registers(work, gates, folder / "fleet-register.csv")
    plan = bunker.plan_bunker(bunker.load_bunker_input(root / "examples/bunker/synthetic-bunker01.json"),
                              registers, bunker.load_bunker_site(base / "site-inputs.json"))
    robots = export_robot_interfaces(folder / "robot-interface-register.csv", work, gates)
    supports = {row["work_package_id"]: row["notes"] for row in robots["humanoid_work_packages"]}
    if plan["unresolvedGateIds"] != [f"BG-{n:03d}" for n in range(1, 16)]:
        raise ConfigError("all fifteen BUNKER-01 gates must remain unresolved")
    return bunker_route(registers, supports, steel), {
        "excavation": excavation_screen(plan["quantities"], catalog, density),
        "humanGates": [asdict(g) for g in registers.gates],
        "fleet": {FLEET[f.fleet_id]: {"id": f.fleet_id, "availability": f.availability,
                                      "gap": f.capability_gaps} for f in registers.fleet},
    }, plan["energy"]["byFleet"]


def operator(step: Step, control: str, humanoid: bool) -> str:
    """Preference applies only to the primary machine, never a human review."""
    if control == "manual" or step.interface == "specialist":
        return "specialist"
    if control == "legacy" and step.interface == "dual":
        return "humanoid" if humanoid else "specialist"
    return "machine"


def _route(steps: list[Step], control: str, without: set[str], issues: dict[str, list[str]]) -> tuple[list, dict]:
    rows = []
    ancestors: dict[str, set[str]] = {}
    failures: dict[str, set[str]] = {}
    direct: dict[str, list[str]] = {}
    for step in steps:
        key = step.key
        if key in ancestors or not set(step.needs) <= ancestors.keys():
            raise ConfigError(f"duplicate, missing or out-of-order dependency at {key}")
        ancestors[key] = set(step.needs).union(*(ancestors[p] for p in step.needs))
        for machine in step.machines:
            if machine not in CATALOG and machine not in EQUIPMENT:
                raise ConfigError(f"unmapped equipment at {key}")
            direct.setdefault(machine, []).append(key)
        feedback = None
        if step.interface != "specialist":
            if step.interface not in ("native", "dual") or not step.machines or step.machines[0] not in FEEDBACK:
                raise ConfigError(f"missing machine interface at {key}")
            observe, hold = FEEDBACK[step.machines[0]]
            feedback = {"observe": observe, "holdForReview": hold, "automaticRestart": False}
        local = [*issues.get(key, ()), *sorted(without.intersection(step.machines))]
        failures[key] = set(local).union(*(failures[p] for p in step.needs))
        mode = operator(step, control, "HUM-01" not in without)
        rows.append({
            **asdict(step), "primaryOperatorConcept": mode, "feedbackConcept": feedback,
            "operatorByControl": {c: operator(step, c, "HUM-01" not in without) for c in CONTROLS},
            "directGaps": local, "includingUpstreamGaps": sorted(failures[key]),
            "reviewStatus": "UNRESOLVED", "physicalStartAllowed": False,
        })
    if without - direct.keys() - {"HUM-01"}:
        raise ConfigError("excluded equipment must belong to this project")
    fleet = {}
    for machine, keys in direct.items():
        name, gap = CATALOG[machine] if machine in CATALOG else EQUIPMENT[machine]
        affected = [k for k, prior in ancestors.items() if k in keys or prior.intersection(keys)]
        fleet[machine] = {"name": name, "engineeringNeed": gap, "tasks": keys, "affectedIfAbsent": affected,
                          "excluded": machine in without, "status": "external_required"}
    return rows, fleet


def _kit(db: dict, steps: list[Step], repeats: int, haulers: int) -> dict:
    """Only the catalog subset has parts, tooling and synthetic cost coverage."""
    machines_needed = {key for step in steps for key in step.machines}
    selections = [(k, None, haulers if k == "OCE-HAUL-01" else 1) for k in sorted(machines_needed) if k in CATALOG]
    plan = plan_equipment_kit(db, selections)
    parts = {p["part_id"]: p for p in db["shared_parts"]}
    machines = {e["equipment_id"]: e for e in db["equipment"]}
    for selection in plan["selections"]:
        item = machines[selection["equipment_id"]]
        selection["parts_per_unit"] = resolve_application_part_usages(item, selection["application_id"], parts)
        selection["concept_stages"] = item["fabrication"]["assembly_steps"]
    for line in plan["consolidated_bom"]:
        line["make_buy"] = parts[line["part_id"]]["make_buy"]
    cost = plan["summary"]["total_synthetic_cost_usd"]
    return {
        "scope": "Required catalog concepts only, including placeholders and excluded machines.",
        "selections": plan["selections"], "summary": plan["summary"],
        "parts": plan["consolidated_bom"], "materials": plan["material_tonnage"],
        "tools": plan["unified_shop_tooling"], "assembly": plan["assembly_schedule_dag"],
        "repeatBuilds": repeats, "syntheticKitAllocationPerBuild_usd": round(cost / repeats, 2),
        "unpricedEquipment": sorted(machines_needed - CATALOG.keys()),
        "projectCost_usd": None, "automationSavings_usd": None,
        "exclusions": "Purchased systems, project materials, external plant, labor, energy, wear, downtime and finance.",
    }


def _equipment_outages(steps: list[Step], without: tuple[str, ...]) -> dict[str, set[str]]:
    excluded = set(without)
    outages = {}
    for step in steps:
        outages[step.key] = excluded.intersection(step.machines).union(*(outages[dep] for dep in step.needs))
    return outages


def _frame_study(document: dict, details: dict, tasks: list[dict], storeys: int) -> dict:
    stages = {row["key"]: row for row in tasks}
    supply = details.get("steelFlow")
    receipt = supply["routes"][supply["selectedRoute"]]["orders"].get("PROFILE") if supply else None
    site_reasons = stages["LEVEL-1"]["includingUpstreamGaps"].copy()
    if details["groundMonitor"]["status"] == "UNMODELED":
        site_reasons.append("STAGED_GROUND_MONITORING_MISSING")
    if details.get("concreteFlow", {}).get("baseline", {}).get("state") != "SIMULATED_REVIEWS_COMPLETE":
        site_reasons.append("FOUNDATION_CONCRETE_REVIEW_UNCONFIRMED")
    reviews = {n: stages[f"CHECK-{n}"]["directGaps"] for n in range(1, storeys + 1)}
    return frame_shop(document, storeys, profile_receipt=receipt,
                      shop_reasons=stages["FRAME"]["includingUpstreamGaps"],
                      site_reasons=site_reasons, reviews=reviews)


def build_plan(project: str = "bunker", *, steel: str = "ore", control: str = "native",
               without: tuple[str, ...] = (), repeats: int = 1, haulers: int = 1,
               storeys: int | None = None, site_case: str | None = None, density: float | None = None,
               foundation: Path | None = None, yard: Path | None = None, earthworks: str | None = None,
               missing_receipt: int | None = None, shuttle_seconds: int | None = None,
               excavator_case: Path | None = None, ground_case: Path | None = None, blocks: Path | None = None,
               steel_case: Path | None = None, concrete_case: Path | None = None,
               mission_case: Path | None = None, arm_cycle_case: Path | None = None,
               arm_load_case: Path | None = None, dock_handling_case: Path | None = None,
               float_case: Path | None = None, frame_case: Path | None = None, temporary_case: Path | None = None,
               plate_case: Path | None = None, earthwork_cost_case: Path | None = None,
               backfill_case: Path | None = None, outfit_case: Path | None = None,
               root: Path | None = None) -> dict[str, Any]:
    """Compile a synthetic route in dependency order. Never dispatch any work."""
    if project not in PROJECTS or control not in CONTROLS or steel not in ("ore", "scrap"):
        raise ConfigError("unknown build project, control or steel route")
    land = project in ("bunker", "mansion")
    if land and any(case is not None for case in (yard, blocks, dock_handling_case, float_case, plate_case, outfit_case)):
        raise ConfigError("yard and block comparisons apply only to ship projects")
    if dock_handling_case is not None and blocks is None:
        raise ConfigError("dock handling requires a shipyard block plan")
    if float_case is not None and blocks is None:
        raise ConfigError("float-out requires a shipyard block plan")
    if plate_case is not None and (blocks is None or steel_case is None):
        raise ConfigError("plate shop requires a shipyard block plan and linked steel flow")
    if outfit_case is not None and (float_case is None or dock_handling_case is None):
        raise ConfigError("quay outfitting requires linked dock handling and float-out")
    if not land and concrete_case is not None:
        raise ConfigError("concrete flow applies only to land projects")
    if not land and (site_case is not None or haulers != 1):
        raise ConfigError("site cases and spoil haulers apply only to land projects")
    if project != "mansion" and any(x is not None for x in (storeys, foundation, ground_case)):
        raise ConfigError("storeys, foundation and ground monitoring inputs apply only to the mansion")
    if project != "mansion" and frame_case is not None:
        raise ConfigError("frame shop input applies only to the mansion")
    if project != "bunker" and arm_cycle_case is not None:
        raise ConfigError("excavator arm cycles apply only to the bunker")
    if project != "bunker" and density is not None:
        raise ConfigError("loose spoil density applies only to the bunker")
    if earthworks is not None and (project != "bunker" or type(earthworks) is not str or earthworks not in SKIP_M3):
        raise ConfigError("earthworks requires the bunker and a levelled or heaped comparison")
    if arm_load_case is not None and (arm_cycle_case is None or earthworks is None):
        raise ConfigError("excavator load screening requires both an arm cycle and an earthworks comparison")
    if temporary_case is not None and (project != "bunker" or mission_case is None or earthworks is None):
        raise ConfigError("temporary works requires a linked bunker earthworks mission")
    if earthwork_cost_case is not None and temporary_case is None:
        raise ConfigError("earthwork costs require the temporary works mission")
    if backfill_case is not None and (project != "bunker" or temporary_case is None or concrete_case is None):
        raise ConfigError("backfill requires the staged bunker mission and concrete replay")
    if earthworks is None and any(x is not None for x in (missing_receipt, shuttle_seconds, excavator_case, mission_case)):
        raise ConfigError("receipt, shuttle, excavator and mission options require an earthworks comparison")
    _count(repeats, "repeats", 1, 100000)
    _count(haulers, "haulers", 1, 100)
    if not isinstance(without, (tuple, list)) or any(type(k) is not str for k in without):
        raise ConfigError("expected a list of excluded equipment IDs")
    root = root or default_data_root()
    db = load_equipment_database(root / CATALOG_DATABASE_REL)
    catalog = {e["equipment_id"]: e for e in db["equipment"]}
    if not CATALOG.keys() <= catalog.keys():
        raise ConfigError("missing build equipment catalog references")
    issues: dict[str, list[str]] = {}
    details: dict[str, Any] = {}
    if land:
        site = details["site"] = site_screen(root, site_case)
        if site["decision"] != "RELATIVE_CANDIDATE":
            issues["BW-003" if project == "bunker" else "GROUND"] = ["SITE_" + site["decision"]]
    if project == "bunker":
        steps, info, energy = _bunker_data(root, catalog, density, steel)
        details.update(info)
        if info["excavation"]["depthShortfall_m"] > 0:
            issues["BW-008"] = ["EXCAVATOR_DEPTH_SHORTFALL"]
        if arm_cycle_case is not None:
            cycle = details["excavatorCycle"] = excavator_cycle(details["excavation"], load_json(arm_cycle_case))
            if cycle["state"] != "SIMULATED_CLEAR":
                issues.setdefault("BW-008", []).append("EXCAVATOR_CYCLE_HELD")
        if missing_receipt is not None and mission_case is None:
            issues["BW-009"] = ["MISSING_TRANSFER_RECEIPT"]
    elif project == "mansion":
        storeys = 3 if storeys is None else storeys
        _count(storeys, "storeys", 2, 100)
        steps = mansion_route(storeys, steel)
        screen = details["foundation"] = foundation_screen(load_json(foundation) if foundation else None, storeys)
        if screen["review"] != "REVIEW_REQUIRED":
            issues["DESIGN"] = ["FOUNDATION_" + screen["review"]]
        for level in screen["levels"]:
            if level["exceeded"]:
                issues[f"CHECK-{level['storey']}"] = level["exceeded"]
        investigation_tasks = {"BRIEF", "SURVEY", "GEOPHYS", "BORINGS", "WATER-BASE", "GROUND"}
        ground_equipment = {m for step in steps if step.key in investigation_tasks for m in step.machines}
        upstream = sorted(ground_equipment.intersection(without))
        if site["decision"] in ("ENGINEERING_REVIEW", "REJECT_ON_MODELED_CONSTRAINT"):
            upstream.append("SITE_" + site["decision"])
        evidence = load_json(ground_case) if ground_case is not None else None
        monitor = details["groundMonitor"] = ground_monitor(evidence, storeys, upstream=upstream, pressure=screen)
        if hold := monitor["hold"]:
            # Preserve separate site, pressure and evidence concerns.
            issues.setdefault(hold["task"], []).extend(
                reason for reason in hold["reasons"] if reason not in issues.get(hold["task"], ()))
    else:
        steps = ship_route(project == "cruise", steel)
        screen = details["yard"] = yard_screen(project, load_json(yard) if yard else None)
        if screen["review"] == "UNKNOWN":
            issues["DOCK"] = ["DOCK_AND_BLOCK_LIFT_CAPACITY_UNKNOWN"]
        for key in screen["exceeded"]:
            task = {"transporterLimit_kg": "BLOCK", "gantryLimit_kg": "HULL"}.get(key, "DOCK")
            issues.setdefault(task, []).append(key)
        issues["FLOAT"] = ["STABILITY_AND_WATERTIGHTNESS_UNKNOWN"]

    block_document = load_json(blocks) if blocks is not None else None
    receipts = None
    if steel_case is not None:
        lots = planned_steel_lots(block_document) if block_document is not None else None
        supply = details["steelFlow"] = steel_flow(load_json(steel_case), project, steel, ship_orders=lots,
                                                  without=set(without))
        selected_route = supply["routes"][steel]
        for key, line in selected_route["orders"].items():
            if line["shortfall_kg"]:
                stage = PRODUCTS[line["product"]][project]
                issues.setdefault(stage, []).append("STEEL_RECEIPT_SHORT_" + key)
        if block_document is not None:
            receipts = {key: line["usableArrival_min"] for key, line in selected_route["orders"].items()}
    if block_document is not None:
        outages = _equipment_outages(steps, without)
        availability = {key: ["UNAVAILABLE_" + m for m in sorted(values)] for key, values in outages.items()}
        if set(details["yard"]["exceeded"]) & {"netDockLength_m", "netDockWidth_m"}:
            availability["TRANSFER"].append("DOCK_DIMENSIONS_EXCEED_INPUT")
        dock_document = load_json(dock_handling_case) if dock_handling_case is not None else None
        plate_document = load_json(plate_case) if plate_case is not None else None
        study = details["blockPlan"] = block_plan(block_document, availability, steel_arrivals=receipts,
                                                  dock_case=dock_document, project=project, plate_case=plate_document)
        for event in study["baseline"]["ledger"]:
            if event["state"] in ("HOLD", "HOLD_AFTER_WORK"):
                marker = event["scope"] + "_BLOCK_STUDY_HOLD"
                stage = "PLATE" if event["stage"] == "CUT" else event["stage"]
                issues.setdefault(stage, []).append(marker)
        if float_case is not None:
            floating = load_json(float_case)
            run = details["floatOut"] = float_out(floating, study, project, unavailable=outages["FLOAT"],
                                                  quay_unavailable=outages["QUAY"] - outages["FLOAT"])
            if hold := run["hold"]:
                task = "QUAY" if hold["stage"].startswith("QUAY") else "FLOAT"
                issues.setdefault(task, []).extend("FLOAT_OUT_" + reason for reason in hold["reasons"])
            if outfit_case is not None:
                factory = "CABIN" if project == "cruise" else "JOINERY"
                outfit = details["quayOutfit"] = quay_outfit(
                    load_json(outfit_case), run, floating, project, factory_missing=outages[factory],
                    fit_missing=outages["FIT"] - outages[factory] - outages["QUAY"],
                    test_missing=outages["TESTS"] - outages["FIT"])
                if hold := outfit["baseline"]["hold"]:
                    issues.setdefault(hold["task"], []).extend("QUAY_OUTFIT_" + reason for reason in hold["reasons"])
                for unit, row in outfit["factory"].items():
                    if row["reasons"]:
                        issues.setdefault(factory, []).extend(f"{unit}_{reason}" for reason in row["reasons"])
    kit = _kit(db, steps, repeats, haulers)
    if project == "bunker":
        power = details["power"] = bunker_power(db, kit, details["fleet"], energy)
        for machine, row in power["byEquipment"].items():
            if row["minimumAdditionalEnergy_kWh"]:
                first = next(step.key for step in steps if machine in step.machines)
                issues.setdefault(first, []).append(f"{machine}_SINGLE_CHARGE_DEFICIT")
        density_rc = next((m["density_kg_m3"] for m in db["materials"] if m["material_id"] == "MAT-CONCRETE-RC"), None)
        if density_rc is None:
            raise ConfigError("missing reinforced concrete material reference")
        quantities = details["excavation"]["quantities"]
        quantities["catalogConcreteDensity_kg_m3"] = density_rc
        quantities["grossConcreteMassProxy_kg"] = round(quantities["grossConcrete_m3"] * density_rc, 6)

    rows, fleet = _route(steps, control, set(without), issues)
    for key in fleet.keys() & CATALOG.keys():
        fleet[key]["status"] = catalog[key]["modeling_status"]
        fleet[key]["shopToolIds"] = catalog[key]["fabrication"]["shop_tooling"]
    roles = Counter(row["primaryOperatorConcept"] for row in rows)
    if roles["humanoid"]:
        kit["unpricedEquipment"].append("HUM-01")
    plan = {
        "schema": SCHEMA, "project": project, "title": PROJECTS[project], "steelSource": steel,
        "control": control, "without": sorted(set(without)), "details": details,
        "tasks": rows, "equipment": fleet, "kit": kit,
        "operatorCounts": {k: roles[k] for k in ("machine", "humanoid", "specialist")},
        "humanoid": {"id": "HUM-01", "engineeringNeed": EQUIPMENT["HUM-01"][1],
                     "status": "excluded" if "HUM-01" in without else "assigned" if roles["humanoid"] else "idle"},
        "status": "BLOCKED_UNRESOLVED_HUMAN_GATES", "notice": NOTICE, "siteKnown": False,
        "physicalValidationPerformed": False, "physicalAutonomyAuthorized": False, "constructionAuthorized": False,
        "launchAuthorized": False, "procurementAuthorized": False, "manufacturingRelease": False,
    }
    route_update = False
    mission_hold = None
    if earthworks is not None:
        powertrain = load_powertrain_input(root / "examples/powertrain/synthetic-microgrid.json")
        document = load_json(excavator_case) if excavator_case is not None else None
        mission_document = load_json(mission_case) if mission_case is not None else None
        load_document = load_json(arm_load_case) if arm_load_case is not None else None
        temporary_document = load_json(temporary_case) if temporary_case is not None else None
        costs = load_json(earthwork_cost_case) if earthwork_cost_case is not None else None
        details["earthworks"] = earthworks_study(plan, catalog, earthworks, battery=powertrain.battery,
                                                excavator_case=document, missing=missing_receipt,
                                                shuttle_seconds=shuttle_seconds, mission_case=mission_document,
                                                arm_load_case=load_document, temporary_case=temporary_document,
                                                cost_case=costs)
        load_result = details.get("excavatorLoad")
        if load_result is not None and load_result["state"] != "SIMULATED_CLEAR":
            issues.setdefault("BW-008", []).append("EXCAVATOR_LOAD_HELD")
            route_update = True
        mission = details["earthworks"].get("mission")
        if mission is not None and (mission_hold := mission["hold"]):
            event = mission_hold["event"]
            task = "BW-009" if event in ("destination", "returned") else "BW-008"
            issues.setdefault(task, []).extend("EARTHWORK_MISSION_" + reason for reason in mission_hold["reasons"])
            route_update = True
    if concrete_case is not None:
        task = "BW-014" if project == "bunker" else "FOUND"
        geometry = details["excavation"]["quantities"] if project == "bunker" else None
        outage = _equipment_outages(steps, without)[task]
        initial = ["UNAVAILABLE_" + m for m in sorted(outage)]
        if site["decision"] == "REJECT_ON_MODELED_CONSTRAINT":
            initial.append("SITE_REJECT_ON_MODELED_CONSTRAINT")
        elif details.get("groundMonitor", {}).get("hold") and details["groundMonitor"]["hold"]["task"] == "GROUND":
            initial.append("GROUND_INVESTIGATION_HOLD")
        if any(gap.startswith("STEEL_RECEIPT_SHORT_") for gap in issues.get("BARS", ())):
            initial.append("REINFORCEMENT_RECEIPT_SHORT")
        initial.extend(reason for reason in ("EXCAVATOR_CYCLE_HELD", "EXCAVATOR_LOAD_HELD")
                       if reason in issues.get("BW-008", ()))
        if mission_hold is not None:
            initial.append("EARTHWORK_MISSION_HOLD")
        flow = details["concreteFlow"] = concrete_flow(load_json(concrete_case), project, geometry, initial)
        hold = flow["baseline"]["hold"]
        if hold:
            route_update = True
            stage = "BATCH" if hold["stage"] == "BATCH" else task
            issues.setdefault(stage, []).extend("CONCRETE_" + reason for reason in hold["reasons"])
    if backfill_case is not None:
        native = next(row["primaryOperatorConcept"] == "machine" for row in plan["tasks"] if row["key"] == "BW-016")
        fill = details["backfill"] = backfill(load_json(backfill_case), details["excavation"]["quantities"],
                                              details["earthworks"], details["concreteFlow"],
                                              unavailable=_equipment_outages(steps, without), native=native,
                                              site_held=site["decision"] == "ENGINEERING_REVIEW")
        if hold := fill["hold"]:
            issues.setdefault(hold["task"], []).extend("BACKFILL_" + reason for reason in hold["reasons"])
            route_update = True
    if route_update:
        plan["tasks"], _ = _route(steps, control, set(without), issues)
    if frame_case is not None:
        frame = details["frameShop"] = _frame_study(load_json(frame_case), details, plan["tasks"], storeys)
        for reason in frame["shopBlockers"]:
            if reason.startswith("PROFILE_"):
                issues.setdefault("FRAME", []).append(reason)
        if hold := frame["siteReplay"]["hold"]:
            current = next(row["includingUpstreamGaps"] for row in plan["tasks"] if row["key"] == hold["task"])
            issues.setdefault(hold["task"], []).extend(
                "FRAME_SHOP_" + reason for reason in hold["reasons"]
                if reason not in current and reason not in frame["shopBlockers"])
        plan["tasks"], _ = _route(steps, control, set(without), issues)
    return plan


def summary(report: dict) -> str:
    lines = [report["title"] + " | " + report["status"], NOTICE]
    if fill := report["details"].get("backfill"):
        lines.append(f"Backfill | {fill['reviewedVolume_cm3'] / 1e6:g} of {fill['targetVolume_cm3'] / 1e6:g} m³ reviewed "
                     f"in replay | {fill['balance']['borrow']['reviewed_g'] / 1000:,.3f} kg reviewed from borrow")
        if hold := fill["hold"]:
            lines.append(f"  {hold['task']} | " + ", ".join(hold["reasons"]))
    if "yard" in report["details"]:
        ref = report["details"]["yard"]["scaleOnly"]
        lines.append(f"Scale comparison only | {ref['reference']} | {ref['length_m']:g} x {ref['beam_m']:g} m")
    if marine := report["details"].get("blockPlan"):
        baseline = marine["baseline"]
        lines.append(f"Block study | {baseline['state']} | {baseline['erectedBlocks']}/{len(marine['blocks'])} erected "
                     f"in replay | latest modeled work {baseline['latestWork_min']} min")
        for row in baseline["ledger"]:
            if row["state"] in ("HOLD", "HOLD_AFTER_WORK"):
                lines.append(f"  {row['id']} | " + ", ".join(row["reasons"]))
        if plates := marine.get("plateShop"):
            lines.append(f"Plate shop | {plates['issuedStock_kg']:,} kg of sheets opened | "
                         f"{sum('received_min' in kit for kit in plates['kits'].values())} plate kits received")
        if dock := marine.get("dockHandling"):
            berth = dock["custody"]
            lines.append(f"Dock handoff | {berth['seatedBlocks']} set down | {berth['releasedBlocks']} released")
            if berth["berthReservedFor"] is not None:
                key = berth["berthReservedFor"]
                lines.append(f"  Berth reserved for {key} | {berth['blocks'][key]['state']}")
        for row in marine["additionalBays"]:
            result = f"{row['change_min']:+d} min" if row["change_min"] is not None else "completion unresolved"
            lines.append(f"  Extra {row['additionalBay']} bay | {result}")
    if float_out_run := report["details"].get("floatOut"):
        lines.append(f"Float-out | {float_out_run['state']} | {float_out_run['totals']['mass_kg']:,.0f} kg modeled")
        if water := float_out_run["equilibrium"]:
            lines.append(f"  Initial corrected GM {water['initialCorrectedGM_m']:.3f} m | "
                         f"level draft {water['levelDraft_m']:.3f} m")
        if hold := float_out_run["hold"]:
            lines.append(f"  {hold['stage']} | " + ", ".join(hold["reasons"]))
    if outfit := report["details"].get("quayOutfit"):
        run = outfit["baseline"]
        lines.append(f"Quay outfitting | {run['serviceReviewed']}/{len(outfit['manifest'])} modules reviewed | "
                     f"{run['cargoSeated_kg']:,} kg seated")
        if hold := run["hold"]:
            lines.append(f"  {hold['stage']} | " + ", ".join(hold["reasons"]))
    if monitor := report["details"].get("groundMonitor"):
        lines.append(f"Ground evidence and monitoring | {monitor['status']}")
        if hold := monitor["hold"]:
            lines.append(f"Synthetic hold at {hold['task']} | " + ", ".join(hold["reasons"]))
    if frame := report["details"].get("frameShop"):
        replay = frame["siteReplay"]
        lines.append(f"Frame shop | {frame['openedStock_kg']:g} kg stock opened | "
                     f"{replay['placedStoreys']} storeys placed | {replay['reviewedStoreys']} reviewed in replay")
        if hold := replay["hold"]:
            lines.append(f"  {hold['task']} hold | " + ", ".join(hold["reasons"]))
    if stock := report["details"].get("steelFlow"):
        for route, line in stock["routes"].items():
            mark = "*" if route == stock["selectedRoute"] else " "
            lines.append(f"{mark} {route} route | {line['state']} | minimum feed {line['minSourceInput_kg']} kg | "
                         f"{line['receivedTotal_kg']} kg with simulated receipts | "
                         f"synthetic spend USD {line['syntheticSpent_usd']:,.2f}")
        for key, order in stock["routes"][stock["selectedRoute"]]["orders"].items():
            lines.append(f"  {key} {order['product']} | {order['received_kg']}/{order['required_kg']} kg receipted | "
                         f"{', '.join(order['holdReasons']) or 'matched in replay'}")
    if concrete := report["details"].get("concreteFlow"):
        run = concrete["baseline"]
        balance = run["volumeBalance_m3"]
        lines.append(f"Concrete | {run['state']} | {balance['placed']} of {concrete['targetPlacement_m3']} m³ placed | "
                     f"{run['reviewed_m3']} m³ reviewed | {balance['returned']} m³ returned")
        if hold := run["hold"]:
            lines.append(f"  {hold['stage']} hold at {hold['at_min']} min | " + ", ".join(hold["reasons"]))
    if cycle := report["details"].get("excavatorCycle"):
        lines.append(f"Excavator arm cycle | {cycle['state']} | {cycle['revision']} | {cycle['frontage']} frontage")
        for row in cycle["segments"]:
            lines.append(f"  {row['from']} to {row['to']} | {row['state']}")
    if load := report["details"].get("excavatorLoad"):
        payload = load["payload"]["maximum"]["payload_kg"]
        lines.append(f"Static excavator load | {load['state']} | {payload:g} kg maximum material per bucket pass")
        if load["reasons"]:
            lines.append("  " + ", ".join(load["reasons"]))
    for row in report["tasks"]:
        names = " + ".join(f"{report['equipment'][k]['name']} [{k}]" for k in row["machines"]) or "Human review"
        lines.append(f"{row['key']:10} {row['title']} | {row['primaryOperatorConcept']} | {names}")
        if row["directGaps"]:
            lines.append("           Gap | " + ", ".join(row["directGaps"]))
    if "excavation" in report["details"]:
        dig = report["details"]["excavation"]
        lines.append(f"Cut {dig['requiredDepth_m']:g} m | placeholder {dig['placeholderDepth_m']:g} m | "
                     f"shortfall {dig['depthShortfall_m']:g} m")
        for mid, energy in report["details"]["power"]["byEquipment"].items():
            deficit = energy["minimumAdditionalEnergy_kWh"]
            if deficit:
                lines.append(f"{mid} | minimum beyond one nominal charge {deficit:g} kWh")
    if study := report["details"].get("earthworks"):
        if mission := study.get("mission"):
            lines.append(f"Earthwork mission | {mission['state']} at {mission['elapsed_s']} s | "
                         f"{mission['confirmedTrips']} destination receipts | {mission['returnedTrips']} verified returns")
            if hold := mission["hold"]:
                transfer = f" | transfer {hold['transfer']}" if hold["transfer"] is not None else ""
                lines.append(f"  {hold['event']}{transfer} | " + ", ".join(hold["reasons"]))
        if works := study.get("temporaryWorks"):
            water = works["water"]
            complete = sum(row["state"] == "SIMULATED_TRANSFERS_COMPLETE" for row in works["stages"])
            lines.append(f"Temporary works | {complete}/{len(works['stages'])} stages with confirmed transfers | "
                         f"peak sump {water['peak_ml'] / 1000:g} L against {water['holdLimit_ml'] / 1000:g} L input")
        if costs := study.get("costStudy"):
            total = costs["lowestCampaign_cents"]
            if total is None:
                lines.append("Synthetic excavation cash comparison | no completed eligible fleet")
            else:
                fleet = ", ".join(str(n) for n in costs["lowestCostHaulers"])
                lines.append(f"Synthetic excavation cash comparison | {costs['repeats']} identical cuts | "
                             f"USD {total / 100:,.2f} | least-cost hauler counts {fleet}")
        demand, inputs, replay = study["demand"], study["inputs"], study["replay"]
        lines.append(study["notice"])
        for ref in study["excavators"]:
            lines.append(f"{ref['name']} | depth minus cut {ref['depthDifference_m']:+g} m | "
                         f"nominal minus allowance {ref['differenceFromAllowance_kWh']:+g} kWh")
        for side in study["workingRange"]["frontages"].values():
            demand_radius = side["caseFarRadius_m"] or side["farRadiusLowerBound_m"]
            label = side["caseCoverage"]["status"] if side["caseCoverage"] else "lower bound only"
            lines.append(f"{side['frontage_m']:g} m frontage | far corner radius {demand_radius:.3f} m | {label}")
        budget = study["excavatorEnergy"]
        lines.append(f"One-charge energy sensitivity | minimum nominal {budget['minimumNominal_kWh']:.3f} kWh")
        for key, case in budget["cases"].items():
            run = case["oneChargeReplay"]
            lines.append(f"{key} | {case['delivered_kWh']:g} kWh available | {case['deficit_kWh']:g} kWh gap | "
                         f"{run['state']} | {run['confirmedTrips']} receipts")
        lines.append("Combined one-charge comparisons")
        for profile, hauling in study["fleetEnergy"]["haulerProfiles"].items():
            minimum = hauling["fewestHaulersForEnergy"] or "unavailable"
            lines.append(f"{profile} | {hauling['deliveredPerUnit_kWh']:g} kWh delivered per hauler | "
                         f"{hauling['tripBudgetPerUnit']} trips per hauler | energy minimum {minimum} haulers")
            for excavator, run in hauling["configurations"].items():
                limiting = ", ".join(run["limitingResources"])
                detail = f" before transfer {run['heldBeforeTransfer']} ({limiting})" if limiting else ""
                lines.append(f"  {excavator} + {inputs['haulers']} haulers | {run['state']}{detail} | "
                             f"{run['confirmedTrips']} receipts")
        lines.append("Uninterrupted energy comparison")
        lines.append(f"{inputs['skip']} | {inputs['looseDensity_kg_m3']:g} kg/m³ | {demand['loadLimit']} limited | "
                     f"{demand['separateLotTrips']} transfers | {demand['bucketPasses']} passes | "
                     f"{inputs['shuttle_s']} s shuttle")
        for row in study["uninterruptedComparison"]:
            mark = "*" if row["haulers"] == inputs["haulers"] else " "
            lines.append(f"{mark} Haulers {row['haulers']} | {row['elapsed_s']/3600:.2f} h uninterrupted | "
                         f"{row['loaderWait_s']} s loader wait | +USD {row['addedCatalogSubtotal_usd']:,.2f} synthetic")
            if mark == "*" and row["maxShuttleWithoutWait_s"] is not None:
                lines.append(f"  Longest shuttle without loader wait for this fleet {row['maxShuttleWithoutWait_s']} s")
        balance = replay["balance_m3"]
        lines.append(f"{replay['state']} at {replay['elapsed_s']} s | {replay['confirmedTrips']} confirmed trips | "
                     f"{balance['confirmed']} m³ confirmed | {balance['inDoubt']} m³ in doubt | "
                     f"{balance['unassigned']} m³ unassigned")
    kit = report["kit"]
    lines.append(f"Catalog subset | {kit['summary']['total_units']} units | "
                 f"USD {kit['syntheticKitAllocationPerBuild_usd']:,.2f} synthetic allocation per build | "
                 "total cost and savings unknown")
    return "\n".join(lines)

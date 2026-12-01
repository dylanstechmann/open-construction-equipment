# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-001 fabrication-yard rollup and contribution emitter.

AI-assisted personal hobby and learning module. All quantities, service links,
and capacity declarations are synthetic and illustrative. BG-001..015 remain
UNRESOLVED (`constructionAuthorized=false`, `constructionBlocked=true`,
`nonHabitable=true`), `sustainability` remains `not_assessed`, and every
executable output is SIMULATION ONLY with no physical, habitation, agronomic,
or construction readiness claimed.
"""

from __future__ import annotations

from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any

from .agriculture_support import (
    agriculture_support_json,
    export_agriculture_support,
)
from .bom import summarize_bom
from .bunker import (
    PROJECT_ID,
    component_manifest_export,
    component_manifest_json,
    construction_resource_export,
    gate_evidence_ledger_export,
    gate_evidence_ledger_json,
    load_bunker_input,
    load_bunker_registers,
    load_bunker_site,
    plan_bunker,
)
from .config import ConfigError, load_json, load_mission_config
from .economics import load_economics_input
from .geohazard_rural import reject_private_location_data
from .maintenance import evaluate_maintenance, load_service_history, load_service_plan
from .operations_handoff import (
    COMPONENT_ID,
    PLATFORM_ID,
    build_operating_handoff,
    export_robot_interfaces,
    load_operating_handoff_input,
)
from .resources import default_data_root

SCENARIO_SCHEMA = "settlement-scenario/1"
CONTRIBUTION_SCHEMA = "settlement-contribution/1"
FABRICATION_YARD_ROLLUP_SCHEMA = "open-construction-equipment/fabrication-yard-rollup/1"
SCHEMA_VERSION = "1.0.0"

REPO_NAME = "open-construction-equipment"
ZONE_ID = "fabrication-yard"
DEFAULT_SITE = "earth-subsurface"
SCENARIO_ID = "settlement-001"
PINNED_SCENARIO_SHA256 = "7f0afd3e4553a3ba2560fba8256aba6ba68c4c8fb0c75b495e51cb2317f73e00"
GENERATED_BY_COMMAND = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment settlement "
    "--scenario examples/settlement-001/scenario.json "
    "--out examples/settlement-001/contribution.json"
)

CANONICAL_RESOURCES = (
    "electricity_kwh_per_day",
    "water_l_per_day",
    "floor_area_m2",
    "crew_hours_per_day",
    "robot_hours_per_day",
    "drone_flight_minutes_per_day",
    "oxygen_kg_per_day",
    "consumables_kg_per_day",
    "food_kcal_per_day",
)
VALID_RESOURCE_DIRECTIONS = frozenset({"demand", "supply"})
VALID_RESOURCE_STATUSES = frozenset({"derived", "declared_assumption", "not_assessed"})
VALID_SERVICE_DIRECTIONS = frozenset({"provides", "needs"})
VALID_SERVICE_STATUSES = frozenset(
    {"derived", "declared_assumption", "not_assessed", "evidence_only", "planned"}
)

REQUIRED_CONTRIBUTION_KEYS = frozenset(
    {
        "schema",
        "scenario_id",
        "scenario_sha256",
        "repo",
        "zone_id",
        "site",
        "synthetic",
        "resources",
        "services",
        "dependencies",
        "gates",
        "generated_by",
    }
)
REQUIRED_RESOURCE_KEYS = frozenset(
    {"resource", "direction", "value", "status", "basis", "source_ref"}
)
REQUIRED_SERVICE_KEYS = frozenset(
    {"service_id", "direction", "counterpart_zone", "status", "description"}
)
REQUIRED_DEPENDENCY_KEYS = frozenset({"on_repo", "reason"})

_EXTENSION_SERVICE_RE = re.compile(r"^x_[a-z0-9]+(?:_[a-z0-9]+)*$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_GATE_IDS = tuple(f"BG-{number:03d}" for number in range(1, 16))


def canonical_json_bytes(obj: Any) -> bytes:
    """Encode an object as canonical UTF-8 LF JSON with sorted keys and 2-space indent."""
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    return text.encode("utf-8")


def canonical_json_text(obj: Any) -> str:
    return canonical_json_bytes(obj).decode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    source = Path(path)
    try:
        raw = source.read_bytes()
    except OSError as exc:
        raise ConfigError(f"cannot read {source} for SHA-256 pin: {exc}") from exc
    return sha256_bytes(raw)


def _check_safe_output_path(path: Path) -> None:
    if path.is_symlink():
        raise ConfigError(f"refusing to write through symlink: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing to write under symlink parent: {parent}")


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_valid_non_negative_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def _to_decimal(value: int | float) -> Decimal:
    return Decimal(str(value))


def _decimal_to_float(value: Decimal) -> float:
    rounded = float(round(value, 6))
    return 0.0 if rounded == 0 else rounded


def _format_num(value: float) -> str:
    d = Decimal(f"{value:.6f}").normalize()
    if d == Decimal(0):
        return "0"
    return format(d, "f")


def _polygon_area_m2(points: tuple[Any, ...]) -> float:
    area_2 = Decimal(0)
    for start, end in zip(points, points[1:] + points[:1]):
        area_2 += _to_decimal(start.x) * _to_decimal(end.y) - _to_decimal(end.x) * _to_decimal(start.y)
    return _decimal_to_float(abs(area_2) / Decimal(2))


def validate_settlement_scenario(obj: Any) -> list[str]:
    """Validate a vendored settlement-scenario/1 object and return any errors."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["scenario root must be a JSON object"]
    required = {
        "schema",
        "scenario_id",
        "synthetic",
        "disclaimer",
        "horizon_days",
        "sites",
        "default_site",
        "population",
        "resources",
        "zones",
        "services",
    }
    missing = sorted(required - set(obj.keys()))
    if missing:
        errors.append(f"scenario missing required keys: {', '.join(missing)}")
    if obj.get("schema") != SCENARIO_SCHEMA:
        errors.append(f"scenario.schema must be {SCENARIO_SCHEMA!r}")
    if not _is_non_empty_str(obj.get("scenario_id")):
        errors.append("scenario.scenario_id must be a non-empty string")
    if obj.get("synthetic") is not True:
        errors.append("scenario.synthetic must be true")
    if not _is_non_empty_str(obj.get("disclaimer")):
        errors.append("scenario.disclaimer must be a non-empty string")
    horizon = obj.get("horizon_days")
    if type(horizon) is not int or horizon <= 0:
        errors.append("scenario.horizon_days must be a positive integer")

    sites = obj.get("sites")
    if not isinstance(sites, list) or not sites or not all(_is_non_empty_str(s) for s in sites):
        errors.append("scenario.sites must be a non-empty list of strings")
    elif len(set(sites)) != len(sites):
        errors.append("scenario.sites must not contain duplicates")
    elif obj.get("default_site") not in sites:
        errors.append("scenario.default_site must be in scenario.sites")

    pop = obj.get("population")
    if not isinstance(pop, dict) or type(pop.get("residents")) is not int or pop["residents"] <= 0:
        errors.append("scenario.population.residents must be a positive integer")

    resources = obj.get("resources")
    if (
        not isinstance(resources, list)
        or not resources
        or not all(_is_non_empty_str(r) for r in resources)
    ):
        errors.append("scenario.resources must be a non-empty list of strings")
    elif len(set(resources)) != len(resources):
        errors.append("scenario.resources must not contain duplicates")
    elif set(resources) != set(CANONICAL_RESOURCES):
        errors.append("scenario.resources must declare the 9 canonical settlement resources")

    zones = obj.get("zones")
    zone_ids: set[str] = set()
    zone_repos: dict[str, set[str]] = {}
    if not isinstance(zones, list) or not zones:
        errors.append("scenario.zones must be a non-empty list")
    else:
        for idx, zone in enumerate(zones):
            if not isinstance(zone, dict):
                errors.append(f"scenario.zones[{idx}] must be an object")
                continue
            zid = zone.get("zone_id")
            if not _is_non_empty_str(zid):
                errors.append(f"scenario.zones[{idx}].zone_id must be a non-empty string")
                continue
            if zid in zone_ids:
                errors.append(f"duplicate scenario zone_id: {zid!r}")
                continue
            zone_ids.add(zid)
            repos = zone.get("repos")
            if not isinstance(repos, list) or not repos or not all(_is_non_empty_str(r) for r in repos):
                errors.append(f"scenario.zones[{idx}].repos must be a non-empty list of strings")
            else:
                zone_repos[zid] = set(repos)
    if ZONE_ID not in zone_repos or REPO_NAME not in zone_repos[ZONE_ID]:
        errors.append(f"scenario.zones must map {ZONE_ID!r} to {REPO_NAME!r}")

    services = obj.get("services")
    if not isinstance(services, list) or not services:
        errors.append("scenario.services must be a non-empty list")
    else:
        seen_sids: set[str] = set()
        for idx, svc in enumerate(services):
            if not isinstance(svc, dict):
                errors.append(f"scenario.services[{idx}] must be an object")
                continue
            sid = svc.get("service_id")
            if not _is_non_empty_str(sid):
                errors.append(f"scenario.services[{idx}].service_id must be a non-empty string")
            elif sid in seen_sids:
                errors.append(f"duplicate scenario service_id: {sid!r}")
            else:
                seen_sids.add(sid)
            if svc.get("provider_zone") not in zone_ids:
                errors.append(f"scenario.services[{idx}].provider_zone is not declared in scenario.zones")
            if not _is_non_empty_str(svc.get("description")):
                errors.append(f"scenario.services[{idx}].description must be a non-empty string")

    return errors


def load_settlement_scenario(path: str | Path) -> tuple[dict[str, Any], str]:
    """Load and validate settlement-scenario/1 JSON and return (object, exact_file_sha256)."""
    source = Path(path)
    digest = sha256_file(source)
    obj = load_json(source)
    reject_private_location_data(obj, "settlementScenario")
    errors = validate_settlement_scenario(obj)
    if errors:
        raise ConfigError("invalid settlement scenario: " + "; ".join(errors))
    return obj, digest


def validate_settlement_contribution(
    obj: Any,
    scenario: dict[str, Any],
    expected_scenario_sha256: str,
) -> list[str]:
    """Validate a settlement-contribution/1 object strictly against a loaded scenario."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["contribution root must be a JSON object"]
    try:
        reject_private_location_data(obj, "settlementContribution")
    except ConfigError as exc:
        errors.append(str(exc))

    keys = set(obj.keys())
    missing = sorted(REQUIRED_CONTRIBUTION_KEYS - keys)
    extra = sorted(keys - REQUIRED_CONTRIBUTION_KEYS)
    if missing:
        errors.append(f"missing required top-level keys: {', '.join(missing)}")
    if extra:
        errors.append(f"unexpected top-level keys: {', '.join(extra)}")

    if obj.get("schema") != CONTRIBUTION_SCHEMA:
        errors.append(f"schema must be {CONTRIBUTION_SCHEMA!r}")
    if obj.get("scenario_id") != scenario["scenario_id"]:
        errors.append(f"scenario_id must be {scenario['scenario_id']!r}")
    sha = obj.get("scenario_sha256")
    if not isinstance(sha, str) or not _SHA256_RE.match(sha):
        errors.append("scenario_sha256 must be a 64-character lowercase hex string")
    elif sha != expected_scenario_sha256:
        errors.append(f"scenario_sha256 mismatch: expected {expected_scenario_sha256}, got {sha}")
    if obj.get("synthetic") is not True:
        errors.append("synthetic must be boolean true")

    zone_map = {z["zone_id"]: set(z["repos"]) for z in scenario["zones"]}
    zone_id = obj.get("zone_id")
    repo = obj.get("repo")
    if not _is_non_empty_str(zone_id) or zone_id not in zone_map:
        errors.append(f"zone_id {zone_id!r} is not declared in scenario.zones")
    if not _is_non_empty_str(repo):
        errors.append("repo must be a non-empty string")
    elif zone_id in zone_map and repo not in zone_map[zone_id]:
        errors.append(f"repo {repo!r} is not listed under zone {zone_id!r}")

    if obj.get("site") not in scenario["sites"]:
        errors.append(f"site {obj.get('site')!r} is not in scenario.sites")
    if not _is_non_empty_str(obj.get("generated_by")):
        errors.append("generated_by must be a non-empty string")

    canonical_resources = list(scenario["resources"])
    canonical_resource_set = set(canonical_resources)
    resources = obj.get("resources")
    seen_resources: set[str] = set()
    seen_res_dir: set[tuple[str, str]] = set()
    if not isinstance(resources, list):
        errors.append("resources must be a list")
    else:
        for idx, entry in enumerate(resources):
            prefix = f"resources[{idx}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            ekeys = set(entry.keys())
            if ekeys != REQUIRED_RESOURCE_KEYS:
                errors.append(f"{prefix} must have exact keys {sorted(REQUIRED_RESOURCE_KEYS)}")
            res = entry.get("resource")
            if res not in canonical_resource_set:
                errors.append(f"{prefix}.resource {res!r} is not in scenario.resources")
            else:
                seen_resources.add(res)
            direction = entry.get("direction")
            if direction not in VALID_RESOURCE_DIRECTIONS:
                errors.append(f"{prefix}.direction must be 'demand' or 'supply'")
            elif res in canonical_resource_set:
                pair = (res, direction)
                if pair in seen_res_dir:
                    errors.append(f"{prefix} duplicates resource+direction {pair}")
                seen_res_dir.add(pair)
            status = entry.get("status")
            value = entry.get("value")
            if status not in VALID_RESOURCE_STATUSES:
                errors.append(f"{prefix}.status must be one of {sorted(VALID_RESOURCE_STATUSES)}")
            elif status == "not_assessed":
                if value is not None:
                    errors.append(f"{prefix}.value must be null when status is 'not_assessed'")
            else:
                if value is None or not _is_valid_non_negative_number(value):
                    errors.append(f"{prefix}.value must be a finite non-negative number when status is {status!r}")
            if not _is_non_empty_str(entry.get("basis")):
                errors.append(f"{prefix}.basis must be a non-empty string")
            if not _is_non_empty_str(entry.get("source_ref")):
                errors.append(f"{prefix}.source_ref must be a non-empty string")
        missing_res = [r for r in canonical_resources if r not in seen_resources]
        if missing_res:
            errors.append(f"resources must cover all 9 canonical resources; missing: {', '.join(missing_res)}")

    canonical_service_ids = {s["service_id"] for s in scenario["services"]}
    services = obj.get("services")
    seen_svc: set[tuple[str, str, str | None]] = set()
    if not isinstance(services, list):
        errors.append("services must be a list")
    else:
        for idx, entry in enumerate(services):
            prefix = f"services[{idx}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            if set(entry.keys()) != REQUIRED_SERVICE_KEYS:
                errors.append(f"{prefix} must have exact keys {sorted(REQUIRED_SERVICE_KEYS)}")
            sid = entry.get("service_id")
            if not isinstance(sid, str) or (
                sid not in canonical_service_ids and not _EXTENSION_SERVICE_RE.match(sid)
            ):
                errors.append(f"{prefix}.service_id {sid!r} is not canonical or x_*")
            direction = entry.get("direction")
            if direction not in VALID_SERVICE_DIRECTIONS:
                errors.append(f"{prefix}.direction must be 'provides' or 'needs'")
            czone = entry.get("counterpart_zone")
            if czone is not None and czone not in zone_map:
                errors.append(f"{prefix}.counterpart_zone {czone!r} must be null or a declared zone_id")
            if entry.get("status") not in VALID_SERVICE_STATUSES:
                errors.append(f"{prefix}.status must be one of {sorted(VALID_SERVICE_STATUSES)}")
            if not _is_non_empty_str(entry.get("description")):
                errors.append(f"{prefix}.description must be a non-empty string")
            if isinstance(sid, str) and isinstance(direction, str) and (czone is None or isinstance(czone, str)):
                key = (sid, direction, czone)
                if key in seen_svc:
                    errors.append(f"{prefix} duplicates service entry {key}")
                seen_svc.add(key)

    dependencies = obj.get("dependencies")
    seen_deps: set[tuple[str, str]] = set()
    if not isinstance(dependencies, list):
        errors.append("dependencies must be a list")
    else:
        for idx, entry in enumerate(dependencies):
            prefix = f"dependencies[{idx}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            if set(entry.keys()) != REQUIRED_DEPENDENCY_KEYS:
                errors.append(f"{prefix} must have exact keys {sorted(REQUIRED_DEPENDENCY_KEYS)}")
            on_repo = entry.get("on_repo")
            reason = entry.get("reason")
            if not _is_non_empty_str(on_repo):
                errors.append(f"{prefix}.on_repo must be a non-empty string")
            if not _is_non_empty_str(reason):
                errors.append(f"{prefix}.reason must be a non-empty string")
            if isinstance(on_repo, str) and isinstance(reason, str):
                pair = (on_repo, reason)
                if pair in seen_deps:
                    errors.append(f"{prefix} duplicates dependency {pair}")
                seen_deps.add(pair)

    gates = obj.get("gates")
    if not isinstance(gates, list) or not all(_is_non_empty_str(g) for g in gates):
        errors.append("gates must be a list of non-empty strings")
    elif len(set(gates)) != len(gates):
        errors.append("gates must not contain duplicates")

    return errors


def build_fabrication_yard_rollup(
    data_root: str | Path | None = None,
    *,
    scenario_path: str | Path | None = None,
    site: str | None = None,
) -> dict[str, Any]:
    """Build the synthetic fabrication-bay & fleet daily-demand rollup.

    Links OCE's agriculture-support task windows, recurring operating-handoff
    duty cycles, BUNKER-01 BG-001..015 gate-evidence ledger, robot-interface
    register, yard geofence, concept BOM, proposed maintenance intervals, and
    synthetic humanoid/drone/machinery part-fabrication capacity declarations.

    All outputs are strictly simulation-only: constructionAuthorized=false,
    constructionBlocked=true, nonHabitable=true, fabricationRelease=false,
    BG-001..015 UNRESOLVED, and sustainability="not_assessed".
    """
    root = Path(data_root) if data_root is not None else default_data_root()
    scenario_file = Path(scenario_path) if scenario_path is not None else root / "examples/settlement-001/scenario.json"
    scenario, scenario_sha = load_settlement_scenario(scenario_file)

    selected_site = site if site is not None else scenario["default_site"]
    if selected_site not in scenario["sites"]:
        raise ConfigError(f"settlement site {selected_site!r} is not declared in scenario.sites")

    operating_path = root / "examples/operations/synthetic-operating-handoff.json"
    ag_tasks_path = root / "examples/operations/synthetic-agriculture-support-tasks.json"
    yard_path = root / "examples/missions/synthetic-yard.json"
    bunker_input_path = root / "examples/bunker/synthetic-bunker01.json"
    work_breakdown_path = root / "projects/bunker01/construction/work-breakdown.csv"
    quality_gates_path = root / "projects/bunker01/construction/quality-gates.csv"
    fleet_register_path = root / "projects/bunker01/construction/fleet-register.csv"
    robot_register_path = root / "projects/bunker01/construction/robot-interface-register.csv"
    site_inputs_path = root / "projects/bunker01/site-inputs.json"
    bom_path = root / "hardware/ctl01/bom/ctl01-bom.csv"
    service_plan_path = root / "maintenance/ctl01/service-intervals.json"
    service_history_path = root / "examples/maintenance/synthetic-service-history.json"
    economics_path = root / "examples/economics/synthetic-pathways.json"

    bunker_model = load_bunker_input(bunker_input_path)
    bunker_registers = load_bunker_registers(work_breakdown_path, quality_gates_path, fleet_register_path)
    bunker_site = load_bunker_site(site_inputs_path)
    bunker_plan = plan_bunker(bunker_model, bunker_registers, bunker_site)
    bunker_resources = construction_resource_export(bunker_model, bunker_registers)
    manifest_bytes = component_manifest_json(
        component_manifest_export(bunker_model, bunker_registers)
    ).encode("utf-8")
    manifest_sha = sha256_bytes(manifest_bytes)
    gate_ledger = gate_evidence_ledger_export(bunker_registers, quality_gates_path)
    gate_ledger_sha = sha256_bytes(gate_evidence_ledger_json(gate_ledger).encode("utf-8"))

    # Fail-closed gate and non-authorization assertions
    if (
        bunker_plan["constructionAuthorized"]
        or bunker_plan["physicalValidationPerformed"]
        or bunker_plan["readinessStatus"] != "BLOCKED_UNRESOLVED_HUMAN_GATES"
        or gate_ledger["construction_authorized"]
        or gate_ledger["acceptance_performed"]
        or gate_ledger["human_gates_total"] != len(_GATE_IDS)
        or gate_ledger["human_gates_resolved"] != 0
        or not gate_ledger["all_human_gates_unresolved"]
        or gate_ledger["unresolved_human_gate_ids"] != list(_GATE_IDS)
    ):
        raise ConfigError("BUNKER-01 BG-001..015 unresolved-gate invariant failed")

    operating_input = load_operating_handoff_input(operating_path)
    operating_export = build_operating_handoff(
        operating_input,
        component_manifest_sha256=manifest_sha,
        work_breakdown=work_breakdown_path,
    )
    if (
        operating_export["construction_authorized"]
        or operating_export["physical_operation_authorized"]
        or operating_export["one_time_construction_energy_included"]
    ):
        raise ConfigError("operating-handoff separation/authorization invariant failed")

    ag_export = export_agriculture_support(ag_tasks_path, quality_gates_path)
    ag_export_sha = sha256_bytes(agriculture_support_json(ag_export).encode("utf-8"))
    if (
        ag_export["simulation_only"] is not True
        or ag_export["physical_operation_authorized"]
        or ag_export["agronomic_claim_allowed"]
        or ag_export["construction_authorized"]
        or ag_export["one_time_construction_energy_included"]
        or ag_export["farm_energy_ledger"]["joined"]
        or ag_export["human_gate_rollup"]["human_gates_resolved"] != 0
    ):
        raise ConfigError("agriculture-support separation/authorization/gate invariant failed")

    robot_export = export_robot_interfaces(robot_register_path, work_breakdown_path, quality_gates_path)
    if (
        robot_export["manufacturing_release"]
        or robot_export["construction_authorized"]
        or robot_export["human_gates_resolved"] != 0
        or not robot_export["all_human_gates_unresolved"]
    ):
        raise ConfigError("robot-interfaces non-release/gate invariant failed")

    mission = load_mission_config(yard_path)
    yard_area_m2 = _polygon_area_m2(mission.geofence)
    bom_summary = summarize_bom(bom_path)
    if bom_summary["status"] == "RELEASED":
        raise ConfigError("concept BOM must not claim RELEASED status")

    service_plan = load_service_plan(service_plan_path)
    service_history = load_service_history(service_history_path)
    maintenance_report = evaluate_maintenance(service_plan, service_history)

    economics_input = load_economics_input(economics_path)
    diy_one_time_fab_hours = _decimal_to_float(
        sum(
            _to_decimal(item.quantity) * _to_decimal(item.labor_hours_per_unit)
            for item in economics_input.fabrication
            if "diy" in item.applies_to
        )
    )

    op_ledger = operating_export["operating_energy_ledger"]
    daily_charger_input_kwh = _decimal_to_float(_to_decimal(op_ledger["modeled_daily_charger_input_kwh"]))
    daily_delivered_kwh = _decimal_to_float(_to_decimal(op_ledger["modeled_daily_delivered_kwh"]))
    daily_operating_hours = _decimal_to_float(_to_decimal(op_ledger["modeled_daily_operating_hours"]))

    ag_windows = ag_export["role_class_task_windows"]
    ag_human_minutes = sum(row["window_minutes"] for row in ag_windows["human"])
    ag_humanoid_minutes = sum(row["window_minutes"] for row in ag_windows["humanoid-concept"])
    ag_tracked_minutes = sum(row["window_minutes"] for row in ag_windows["tracked-concept"])
    ag_wheeled_minutes = sum(row["window_minutes"] for row in ag_windows["wheeled-concept"])

    ag_human_hours = _decimal_to_float(Decimal(ag_human_minutes) / Decimal(60))
    daily_crew_hours = _decimal_to_float(_to_decimal(daily_operating_hours) + Decimal(ag_human_minutes) / Decimal(60))
    daily_humanoid_robot_hours = _decimal_to_float(Decimal(ag_humanoid_minutes) / Decimal(60))

    bunker_geom = bunker_plan["quantities"]["geometry"]
    bunker_energy = bunker_resources["constructionEnergy"]
    bunker_internal_floor_m2 = _decimal_to_float(
        _to_decimal(bunker_model.geometry.internal_length_m)
        * _to_decimal(bunker_model.geometry.internal_width_m)
    )
    humanoid_wp_ids = [
        f"{row['task_id']}/{row['work_package_id']}"
        for row in robot_export["humanoid_work_packages"]
    ]

    rollup = {
        "schema": FABRICATION_YARD_ROLLUP_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "repo": REPO_NAME,
        "zone_id": ZONE_ID,
        "site": selected_site,
        "project_id": PROJECT_ID,
        "platform_id": PLATFORM_ID,
        "component_id": COMPONENT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "synthetic": True,
        "simulation_only": True,
        "constructionAuthorized": False,
        "constructionBlocked": True,
        "nonHabitable": True,
        "habitable": False,
        "physical_operation_authorized": False,
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "agronomic_claim_allowed": False,
        "one_time_construction_energy_included": False,
        "sustainability": "not_assessed",
        "fleet_daily_demand": {
            "electricity_kwh_per_day": {
                "direction": "demand",
                "status": "derived",
                "value": daily_charger_input_kwh,
                "modeled_daily_delivered_kwh": daily_delivered_kwh,
                "charging_efficiency": operating_export["charging_window_assumptions"]["charging_efficiency"],
                "fits_single_daily_window": operating_export["charging_window_assumptions"]["fits_single_daily_window"],
                "daily_window_utilization_fraction": operating_export["charging_window_assumptions"]["daily_window_utilization_fraction"],
                "source_ref": "examples/operations/synthetic-operating-handoff.json",
            },
            "crew_hours_per_day": {
                "direction": "demand",
                "status": "derived",
                "value": daily_crew_hours,
                "operating_handoff_hours_per_day": daily_operating_hours,
                "agriculture_human_walkdown_hours_per_day": ag_human_hours,
                "maintenance_task_hours_imputed": False,
                "source_ref": "examples/operations/synthetic-operating-handoff.json; examples/operations/synthetic-agriculture-support-tasks.json",
            },
            "floor_area_m2": {
                "direction": "demand",
                "status": "derived",
                "value": yard_area_m2,
                "blocked_bunker_internal_floor_m2_excluded": bunker_internal_floor_m2,
                "source_ref": "examples/missions/synthetic-yard.json",
            },
            "robot_hours_per_day": {
                "direction": "demand",
                "status": "derived",
                "value": daily_humanoid_robot_hours,
                "agriculture_humanoid_window_minutes": ag_humanoid_minutes,
                "blocked_bunker_humanoid_packages_excluded": humanoid_wp_ids,
                "source_ref": "examples/operations/synthetic-agriculture-support-tasks.json",
            },
            "not_assessed_resources": [
                "water_l_per_day",
                "drone_flight_minutes_per_day",
                "oxygen_kg_per_day",
                "consumables_kg_per_day",
                "food_kcal_per_day",
            ],
        },
        "agriculture_support_link": {
            "schema": ag_export["schema"],
            "export_id": ag_export["export_id"],
            "result_sha256": ag_export_sha,
            "simulation_only": ag_export["simulation_only"],
            "agronomic_claim_allowed": ag_export["agronomic_claim_allowed"],
            "farm_energy_ledger_joined": ag_export["farm_energy_ledger"]["joined"],
            "task_windows_total": ag_export["task_windows_total"],
            "task_window_minutes_total": ag_export["task_window_minutes_total"],
            "role_class_minutes": {
                "human": ag_human_minutes,
                "humanoid-concept": ag_humanoid_minutes,
                "tracked-concept": ag_tracked_minutes,
                "wheeled-concept": ag_wheeled_minutes,
            },
            "role_class_counts": ag_export["role_class_counts"],
        },
        "bunker_construction_gates": {
            "project_id": PROJECT_ID,
            "readiness_status": bunker_plan["readinessStatus"],
            "construction_authorized": False,
            "construction_blocked": True,
            "non_habitable": True,
            "habitable": False,
            "acceptance_performed": False,
            "human_gates_total": gate_ledger["human_gates_total"],
            "human_gates_resolved": gate_ledger["human_gates_resolved"],
            "all_human_gates_unresolved": gate_ledger["all_human_gates_unresolved"],
            "unresolved_human_gate_ids": gate_ledger["unresolved_human_gate_ids"],
            "gate_evidence_ledger_sha256": gate_ledger_sha,
            "component_manifest_sha256": manifest_sha,
            "one_time_construction_scope_excluded_from_daily": {
                "geometric_excavation_m3": bunker_geom["excavationVolume_m3"],
                "gross_concrete_m3": bunker_plan["quantities"]["concrete"]["grossVolume_m3"],
                "synthetic_critical_path_hours": bunker_plan["schedule"]["syntheticDurationHours"],
                "modeled_only_electric_energy_kwh": bunker_energy["modeledOnlySubtotal_kWh"],
                "unknown_work_package_count": bunker_energy["unknownWorkPackageCount"],
                "unknown_fleet_ids": bunker_energy["unknownFleetIds"],
                "humanoid_work_packages": humanoid_wp_ids,
            },
        },
        "maintenance_and_bom_reference": {
            "concept_bom_item_count": bom_summary["itemCount"],
            "concept_bom_mixed_unit_quantity_total": bom_summary["totalQuantity"],
            "concept_bom_status": bom_summary["status"],
            "proposed_service_interval_count": maintenance_report["summary"]["total"],
            "synthetic_due_or_overdue_count": (
                maintenance_report["summary"]["due"] + maintenance_report["summary"]["overdue"]
            ),
            "daily_consumables_kg_assessed": False,
            "reference_one_time_diy_fabrication_hours": diy_one_time_fab_hours,
        },
        "fabrication_bay_capacity_declarations": [
            {
                "capability_id": "oce_machinery_parts",
                "service_id": "fabrication_bay_time",
                "target_zone": ZONE_ID,
                "target_repos": [REPO_NAME],
                "status": "planned",
                "synthetic": True,
                "simulation_only": True,
                "construction_authorized": False,
                "fabrication_release": False,
                "daily_allocated_bay_hours": None,
                "daily_consumables_kg": None,
                "scope": (
                    "Conceptual workshop machining, welding, and structural/attachment part fabrication "
                    "for OCE-CTL-01 (BF-001) and fleet subassemblies (63 concept BOM items; "
                    "120.0 h reference one-time DIY fabrication labor in synthetic-pathways.json; "
                    "daily bay hours and consumable mass not_assessed)."
                ),
                "source_refs": [
                    "hardware/ctl01/bom/ctl01-bom.csv",
                    "examples/economics/synthetic-pathways.json",
                ],
            },
            {
                "capability_id": "humanoid_robot_parts",
                "service_id": "fabrication_bay_time",
                "target_zone": "robotics-bay",
                "target_repos": ["humanoid-robotics"],
                "status": "planned",
                "synthetic": True,
                "simulation_only": True,
                "construction_authorized": False,
                "fabrication_release": False,
                "daily_allocated_bay_hours": None,
                "daily_consumables_kg": None,
                "linked_interface_ids": [row["task_id"] for row in robot_export["humanoid_work_packages"]],
                "linked_agriculture_window_ids": [
                    row["window_id"] for row in ag_windows["humanoid-concept"]
                ],
                "scope": (
                    "Shared workshop machining and bracket/housing/end-effector adapter fabrication "
                    "supporting robotics-bay digital humanoid concepts linked to RI-015, RI-019, RI-020 "
                    "and humanoid_tote_handoff_window (synthetic declaration only; no released CAD, "
                    "fabrication release, or physical capability claim)."
                ),
                "source_refs": [
                    "projects/bunker01/construction/robot-interface-register.csv",
                    "examples/operations/synthetic-agriculture-support-tasks.json",
                ],
            },
            {
                "capability_id": "drone_airframe_and_mount_parts",
                "service_id": "fabrication_bay_time",
                "target_zone": "drone-ops",
                "target_repos": ["follow-me-drone-agent", "aerial-workload-study"],
                "status": "planned",
                "synthetic": True,
                "simulation_only": True,
                "construction_authorized": False,
                "fabrication_release": False,
                "daily_allocated_bay_hours": None,
                "daily_consumables_kg": None,
                "scope": (
                    "Shared workshop machining and bracket/skid/sensor-mount spare part fabrication "
                    "supporting drone-ops inspection airframes alongside BUNKER-01 schedule comparison "
                    "(synthetic declaration only; no airframe release, flight approval, or consumables rate)."
                ),
                "source_refs": [
                    "examples/settlement-001/scenario.json",
                    "docs/bunker-planning.md",
                ],
            },
        ],
        "source_pins": {
            "scenario": {
                "canonical_path": "examples/settlement-001/scenario.json",
                "sha256": scenario_sha,
            },
            "operating_handoff": {
                "canonical_path": "examples/operations/synthetic-operating-handoff.json",
                "sha256": sha256_file(operating_path),
            },
            "agriculture_support_tasks": {
                "canonical_path": "examples/operations/synthetic-agriculture-support-tasks.json",
                "sha256": sha256_file(ag_tasks_path),
            },
            "synthetic_yard": {
                "canonical_path": "examples/missions/synthetic-yard.json",
                "sha256": sha256_file(yard_path),
            },
            "bunker_input": {
                "canonical_path": "examples/bunker/synthetic-bunker01.json",
                "sha256": sha256_file(bunker_input_path),
            },
            "quality_gates": {
                "canonical_path": "projects/bunker01/construction/quality-gates.csv",
                "sha256": sha256_file(quality_gates_path),
            },
            "work_breakdown": {
                "canonical_path": "projects/bunker01/construction/work-breakdown.csv",
                "sha256": sha256_file(work_breakdown_path),
            },
            "fleet_register": {
                "canonical_path": "projects/bunker01/construction/fleet-register.csv",
                "sha256": sha256_file(fleet_register_path),
            },
            "robot_interface_register": {
                "canonical_path": "projects/bunker01/construction/robot-interface-register.csv",
                "sha256": sha256_file(robot_register_path),
            },
            "concept_bom": {
                "canonical_path": "hardware/ctl01/bom/ctl01-bom.csv",
                "sha256": sha256_file(bom_path),
            },
        },
        "notice": (
            "SIMULATION ONLY — synthetic AI-assisted hobby/learning fabrication-yard rollup. "
            "BG-001..015 remain UNRESOLVED (constructionAuthorized=false, constructionBlocked=true, "
            "nonHabitable=true, fabricationRelease=false), sustainability remains not_assessed, and "
            "one-time BUNKER-01 construction energy is excluded from recurring daily demand."
        ),
    }
    reject_private_location_data(rollup, "fabricationYardRollup")
    return rollup


def build_settlement_contribution(
    data_root: str | Path | None = None,
    *,
    scenario_path: str | Path | None = None,
    site: str | None = None,
    generated_by: str = GENERATED_BY_COMMAND,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build (rollup, settlement-contribution/1) from OCE fixtures and validate strictly."""
    root = Path(data_root) if data_root is not None else default_data_root()
    scenario_file = Path(scenario_path) if scenario_path is not None else root / "examples/settlement-001/scenario.json"
    scenario, scenario_sha = load_settlement_scenario(scenario_file)

    rollup = build_fabrication_yard_rollup(root, scenario_path=scenario_file, site=site)
    fleet = rollup["fleet_daily_demand"]
    elec = fleet["electricity_kwh_per_day"]
    crew = fleet["crew_hours_per_day"]
    area = fleet["floor_area_m2"]
    robot = fleet["robot_hours_per_day"]
    bunker_gates = rollup["bunker_construction_gates"]
    one_time = bunker_gates["one_time_construction_scope_excluded_from_daily"]
    maint = rollup["maintenance_and_bom_reference"]

    contribution: dict[str, Any] = {
        "schema": CONTRIBUTION_SCHEMA,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "repo": REPO_NAME,
        "zone_id": ZONE_ID,
        "site": rollup["site"],
        "synthetic": True,
        "resources": [
            {
                "resource": "electricity_kwh_per_day",
                "direction": "demand",
                "value": elec["value"],
                "status": "derived",
                "basis": (
                    f"Recurring OCE-CTL-01 (BF-001) daily battery-charging electrical input from "
                    f"operating-handoff ledger ({_format_num(elec['modeled_daily_delivered_kwh'])} kWh/day delivered "
                    f"across dry_yard, agriculture_support, and utility_corridor cycles / "
                    f"{_format_num(elec['charging_efficiency'])} charging efficiency = {_format_num(elec['value'])} kWh/day "
                    f"charger input; utilization {_format_num(elec['daily_window_utilization_fraction'])} of 19.8 kWh/day "
                    f"window). Strictly excludes one-time BUNKER-01 construction energy "
                    f"({_format_num(one_time['modeled_only_electric_energy_kwh'])} kWh modeled subtotal; "
                    f"{one_time['unknown_work_package_count']} work packages and "
                    f"{', '.join(one_time['unknown_fleet_ids'])} remain null/UNKNOWN)."
                ),
                "source_ref": elec["source_ref"],
            },
            {
                "resource": "water_l_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "OCE recurring operating-handoff and BUNKER-01 construction-resource ledgers do not "
                    "model daily yard water consumption (optional seasonal hydrogen-electrolyzer water "
                    "sensitivity in synthetic-microgrid.json is not an active daily yard allocation); "
                    "not imputed."
                ),
                "source_ref": "examples/operations/synthetic-operating-handoff.json",
            },
            {
                "resource": "floor_area_m2",
                "direction": "demand",
                "value": area["value"],
                "status": "derived",
                "basis": (
                    f"Synthetic OCE-CTL-01 rectangular yard geofence operating footprint from "
                    f"synthetic-yard.json (16.0 m * 12.0 m = {_format_num(area['value'])} m2). Blocked non-habitable "
                    f"BUNKER-01 internal utility enclosure ({_format_num(area['blocked_bunker_internal_floor_m2_excluded'])} m2; "
                    "BG-001..015 UNRESOLVED, constructionBlocked=true, nonHabitable=true) is excluded and "
                    "never claimed as supplied habitat floor area."
                ),
                "source_ref": area["source_ref"],
            },
            {
                "resource": "crew_hours_per_day",
                "direction": "demand",
                "value": crew["value"],
                "status": "derived",
                "basis": (
                    f"Daily supervised operator/walkdown crew hours combining "
                    f"{_format_num(crew['operating_handoff_hours_per_day'])} h/day recurring OCE-CTL-01 operating "
                    f"duty cycles (11.7 h/week / 7 from synthetic-operating-handoff.json; manual/supervised "
                    f"only, physical_operation_authorized=false) plus "
                    f"{_format_num(crew['agriculture_human_walkdown_hours_per_day'])} h/day "
                    f"human_supervised_walkdown_window (30 min from synthetic-agriculture-support-tasks.json) "
                    f"= {_format_num(crew['value'])} h/day. Proposed maintenance interval durations are not modeled and "
                    f"one-time BUNKER-01 critical-path hours ({_format_num(one_time['synthetic_critical_path_hours'])} h) "
                    "are excluded."
                ),
                "source_ref": crew["source_ref"],
            },
            {
                "resource": "robot_hours_per_day",
                "direction": "demand",
                "value": robot["value"],
                "status": "derived",
                "basis": (
                    f"Synthetic daily humanoid-concept material-handoff task window from agriculture-support "
                    f"export (humanoid_tote_handoff_window: {robot['agriculture_humanoid_window_minutes']} min "
                    f"= {_format_num(robot['value'])} h/day, role_class=humanoid-concept, simulation_only=true, "
                    "physical_operation_authorized=false). Blocked one-time BUNKER-01 humanoid packages "
                    f"({', '.join(robot['blocked_bunker_humanoid_packages_excluded'])}) are excluded."
                ),
                "source_ref": robot["source_ref"],
            },
            {
                "resource": "drone_flight_minutes_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "OCE compares BUNKER-01 work-package dependency graphs (compare-bunker-schedule) and "
                    "does not model daily aerial drone flight minutes; flight budgets remain in drone-ops."
                ),
                "source_ref": "docs/bunker-planning.md",
            },
            {
                "resource": "oxygen_kg_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "OCE models non-habitable construction equipment and utility enclosures only "
                    "(nonHabitable=true, BG-015 UNRESOLVED) and models no crew metabolic O2 demand or "
                    "atmosphere revitalization."
                ),
                "source_ref": "projects/bunker01/construction/quality-gates.csv",
            },
            {
                "resource": "consumables_kg_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    f"Concept BOM ({maint['concept_bom_item_count']} items, mixed units) and proposed "
                    f"service-intervals.json ({maint['proposed_service_interval_count']} intervals) carry "
                    "no daily replacement mass rates and economics wear reserves are monetary only; daily "
                    "consumable mass is not imputed."
                ),
                "source_ref": "hardware/ctl01/bom/ctl01-bom.csv; maintenance/ctl01/service-intervals.json",
            },
            {
                "resource": "food_kcal_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "OCE models no crew nutrition or agronomic food yield (agronomic_claim_allowed=false "
                    "in agriculture-support, nonHabitable=true in BUNKER-01)."
                ),
                "source_ref": "examples/operations/synthetic-agriculture-support-tasks.json",
            },
        ],
        "services": [
            {
                "service_id": "excavation_and_earthworks",
                "direction": "provides",
                "counterpart_zone": "life-support",
                "status": "planned",
                "description": (
                    f"Synthetic subsurface/site excavation, grading, trenching, and bulk earthmoving "
                    f"quantity/schedule modeling (BUNKER-01 {_format_num(one_time['geometric_excavation_m3'])} m3 "
                    "geometric excavation; constructionAuthorized=false, constructionBlocked=true, "
                    "BG-001..015 UNRESOLVED, BF-002/BF-003/BF-004 fleet concepts missing; simulation only)."
                ),
            },
            {
                "service_id": "equipment_maintenance",
                "direction": "provides",
                "counterpart_zone": None,
                "status": "derived",
                "description": (
                    f"Proposed non-OEM inspection and repair planning across "
                    f"{maint['proposed_service_interval_count']} SVC-001..SVC-020 service intervals and "
                    "8 PR-001..PR-008 procedures for OCE-CTL-01 machinery and shared utility/robot rigs "
                    "(not an OEM schedule; physical servicing unauthorized)."
                ),
            },
            {
                "service_id": "fabrication_bay_time",
                "direction": "provides",
                "counterpart_zone": None,
                "status": "planned",
                "description": (
                    "Shared workshop machining, welding, and part fabrication capacity covering humanoid "
                    "robot parts (robotics-bay) and drone airframe/mount parts (drone-ops) as well as "
                    "OCE-CTL-01 machinery and attachment parts (synthetic simulation-only declaration; "
                    "fabricationRelease=false, constructionAuthorized=false)."
                ),
            },
            {
                "service_id": "power_and_water_utilities",
                "direction": "needs",
                "counterpart_zone": "life-support",
                "status": "derived",
                "description": (
                    f"Requires daily electrical bus supply ({_format_num(elec['value'])} kWh/day charger input from "
                    "synthetic-operating-handoff.json) for OCE-CTL-01 battery charging and utility "
                    "coordination with life-support; daily water demand remains not_assessed."
                ),
            },
            {
                "service_id": "robot_labor",
                "direction": "needs",
                "counterpart_zone": "robotics-bay",
                "status": "derived",
                "description": (
                    f"Requires supervised digital humanoid robot assistance for tagged-tote material "
                    f"handoff ({_format_num(robot['value'])} h/day window in agriculture-support) and conceptual "
                    "confined-space tool/valve/sensor tasks (RI-015/BW-015, RI-019/BW-019, RI-020/BW-020; "
                    "BG-009, BG-010, BG-012 UNRESOLVED)."
                ),
            },
            {
                "service_id": "aerial_inspection",
                "direction": "needs",
                "counterpart_zone": "drone-ops",
                "status": "planned",
                "description": (
                    "Requires aerial optical and telemetry yard/site inspection and work-package schedule "
                    "comparison support coordinated via compare-bunker-schedule with drone-ops; daily "
                    "drone flight minutes remain not_assessed."
                ),
            },
            {
                "service_id": "crew_training",
                "direction": "needs",
                "counterpart_zone": "training-center",
                "status": "planned",
                "description": (
                    "Requires interactive simulation training modules covering OCE-CTL-01 manual and "
                    "supervisory safety boundaries, BUNKER-01 human-gate reviews, and proposed maintenance "
                    "procedures."
                ),
            },
        ],
        "dependencies": [
            {
                "on_repo": "habitat-resource-sandbox",
                "reason": "Daily electrical bus supply coordination, utility reservoir interfaces, and settlement-001 scenario/balance reconciliation.",
            },
            {
                "on_repo": "humanoid-robotics",
                "reason": "Supervised humanoid-concept labor interfaces (RI-015, RI-019, RI-020; humanoid_tote_handoff_window) and shared fabrication-bay robot part coordination.",
            },
            {
                "on_repo": "follow-me-drone-agent",
                "reason": "Autonomous perimeter/yard aerial optical inspection support and shared fabrication-bay drone mount/airframe spare part coordination.",
            },
            {
                "on_repo": "aerial-workload-study",
                "reason": "BUNKER-01 work-package dependency graph comparison (compare-bunker-schedule) and aerial survey dispatch coordination.",
            },
            {
                "on_repo": "rural-florida-agriculture",
                "reason": "Shared oce-role-class/1 vocabulary alignment (tracked-concept, humanoid-concept) and synthetic agriculture-support staging cycles without joining farm energy ledgers.",
            },
            {
                "on_repo": "uniStemCourseSimulators",
                "reason": "Interactive operator simulation lessons for construction safety boundaries, robotics interfaces, and maintenance procedures.",
            },
        ],
        "gates": [
            "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
            "Sustainability remains not_assessed across all modeled sites and work packages.",
            "SIMULATION ONLY: physical_operation_authorized=false, physicalValidationPerformed=false, fabricationRelease=false; no physical, habitation, agronomic, or construction readiness claimed.",
            "One-time BUNKER-01 construction energy (246 kWh modeled subtotal; 14 work packages and BF-006 remain null/UNKNOWN) is strictly excluded from recurring daily operating demand.",
            "Owner review and approval of synthetic settlement-001 contribution and fabrication-yard rollup pending (AI-assisted personal hobby/learning prototype; not owner-supplied requirements).",
        ],
        "generated_by": generated_by,
    }

    errors = validate_settlement_contribution(contribution, scenario, scenario_sha)
    if errors:
        raise ConfigError("built settlement contribution failed validation: " + "; ".join(errors))

    contrib_bytes = canonical_json_bytes(contribution)
    rollup_with_pin = dict(rollup)
    rollup_with_pin["contribution_pin"] = {
        "schema": CONTRIBUTION_SCHEMA,
        "bytes": len(contrib_bytes),
        "sha256": sha256_bytes(contrib_bytes),
    }
    return rollup_with_pin, contribution


def write_settlement_contribution(contribution: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF settlement-contribution/1 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(contribution)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_settlement_outputs(
    rollup: dict[str, Any],
    contribution: dict[str, Any],
    output_dir: str | Path,
) -> tuple[Path, Path]:
    """Write canonical result.json (rollup) and contribution.json into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    contrib_path = destination / "contribution.json"
    _check_safe_output_path(result_path)
    _check_safe_output_path(contrib_path)
    result_path.write_bytes(canonical_json_bytes(rollup))
    contrib_path.write_bytes(canonical_json_bytes(contribution))
    return result_path, contrib_path

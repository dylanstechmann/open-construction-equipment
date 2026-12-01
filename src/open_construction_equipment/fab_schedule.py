# SPDX-License-Identifier: Apache-2.0
"""Deterministic synthetic fabrication-bay & maintenance work-order scheduler.

AI-assisted personal hobby and learning module for settlement-002 multi-site
workshop scheduling. Deterministically allocates daily synthetic workshop
``fabrication_bay_time`` and ``equipment_maintenance`` slots across requesting
zones (``life-support``, ``robotics-bay``, ``drone-ops``, ``farm``, plus
internal ``fabrication-yard`` fleet inspection/dust-mitigation slots where
applicable) across all 7 modeled settlement-002 sites.

All outputs are strictly SIMULATION ONLY with ``fabricationRelease=false``,
``constructionAuthorized=false``, ``constructionBlocked=true``,
``nonHabitable=true``, ``BG-001..015`` UNRESOLVED, and ``sustainability`` set
to ``not_assessed``. No daily consumable mass or water demand is imputed.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from .agriculture_support import agriculture_support_json, export_agriculture_support
from .bom import summarize_bom
from .bunker import (
    PROJECT_ID,
    gate_evidence_ledger_export,
    gate_evidence_ledger_json,
    load_bunker_input,
    load_bunker_registers,
    load_bunker_site,
    plan_bunker,
)
from .config import ConfigError, load_json
from .economics import load_economics_input
from .geohazard_rural import reject_private_location_data
from .maintenance import evaluate_maintenance, load_service_history, load_service_plan
from .operations_handoff import COMPONENT_ID, PLATFORM_ID, export_robot_interfaces
from .resources import default_data_root
from .settlement import (
    CANONICAL_RESOURCES,
    REPO_NAME,
    ZONE_ID,
    _check_safe_output_path,
    _decimal_to_float,
    _format_num,
    _is_non_empty_str,
    _is_valid_non_negative_number,
    _to_decimal,
    canonical_json_bytes,
    canonical_json_text,
    sha256_bytes,
    sha256_file,
)

FAB_SCHEDULE_SCHEMA = "open-construction-equipment/fabrication-bay-schedule/1"
SCHEMA_VERSION = "1.0.0"

SCENARIO_V2_SCHEMA = "settlement-scenario/2"
SCENARIO_V2_ID = "settlement-002"
PINNED_SCENARIO_V2_SHA256 = "6ea84242c01b3dfdb44ce62723e6de99651c0ccab531f7f120cfd0ea1b35e9ea"
PINNED_SCENARIO_V2_BYTES = 9129

VALID_SITE_TIERS = frozenset({"priority_integrated", "comparative_exploration"})
VALID_APPLICABILITIES = frozenset({"applicable", "limited_envelope", "not_applicable"})

REQUIRED_SCENARIO_V2_KEYS = frozenset(
    {
        "schema",
        "scenario_id",
        "synthetic",
        "disclaimer",
        "horizon_days",
        "population",
        "resources",
        "sites",
        "deferred_sites",
        "zones",
        "services",
    }
)
REQUIRED_SITE_META_KEYS = frozenset(
    {
        "site_id",
        "title",
        "tier",
        "gravity_g",
        "atmosphere_mode",
        "resupply_mode",
        "source_fixture",
    }
)

EXPECTED_SITE_IDS = (
    "earth-subsurface",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "satellite-platform",
    "sky-island",
)
REQUESTING_CLIENT_ZONES = (
    "life-support",
    "robotics-bay",
    "drone-ops",
    "farm",
)

SHIFT_START_MINUTE = 480  # 08:00 local workshop clock
SHIFT_END_MINUTE = 960  # 16:00 local workshop clock (480 min shift)
CHANGEOVER_GAP_MINUTES = 10  # Synthetic LOTO/setup changeover buffer between slots

FAB_SCHEDULE_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment fab-schedule "
    "--scenario examples/settlement-002/scenario.json "
    "--out examples/settlement-002/fab-schedule.json"
)

_GATE_IDS = tuple(f"BG-{number:03d}" for number in range(1, 16))


@dataclass(frozen=True)
class WorkshopStation:
    station_id: str
    service_id: str
    title: str
    max_daily_minutes: int
    linked_oce_references: tuple[str, ...]
    scope_note: str


@dataclass(frozen=True)
class WorkOrderRequest:
    work_order_id: str
    requesting_zone: str
    requesting_repos: tuple[str, ...]
    service_id: str
    station_id: str
    priority: int
    title: str
    part_family: str
    duration_minutes: int
    average_power_kw: Decimal
    compact_indoor_applicable: bool
    linked_refs: tuple[str, ...]
    scope_note: str


@dataclass(frozen=True)
class SiteWorkshopPolicy:
    site_id: str
    applicability: str
    workshop_mode: str
    active: bool
    include_earthmoving_fleet_wo: bool
    dust_mitigation_wo_minutes: int
    dust_mitigation_power_kw: Decimal
    dust_mitigation_title: str
    dust_mitigation_note: str
    power_multiplier: Decimal
    bay_floor_area_m2: Decimal
    shift_start_minute: int
    shift_end_minute: int
    changeover_gap_minutes: int
    mode_note: str


WORKSHOP_STATIONS: tuple[WorkshopStation, ...] = (
    WorkshopStation(
        station_id="BAY-FAB-01",
        service_id="fabrication_bay_time",
        title="Shared Bench Machining, Fixture & Light Welding Station",
        max_daily_minutes=SHIFT_END_MINUTE - SHIFT_START_MINUTE,
        linked_oce_references=(
            "hardware/ctl01/bom/ctl01-bom.csv",
            "examples/economics/synthetic-pathways.json",
            "projects/bunker01/construction/robot-interface-register.csv",
        ),
        scope_note=(
            "Synthetic bench fabrication station concept linked to tool-welder, tool-fixture, "
            "and fabricator role assumptions in synthetic-pathways.json; fabricationRelease=false "
            "and no manufacturing CAD or weld qualification is released."
        ),
    ),
    WorkshopStation(
        station_id="BAY-MAINT-01",
        service_id="equipment_maintenance",
        title="Mechanical, Hydraulic & Electrical Maintenance Bench",
        max_daily_minutes=SHIFT_END_MINUTE - SHIFT_START_MINUTE,
        linked_oce_references=(
            "maintenance/ctl01/service-intervals.json",
            "maintenance/ctl01/service-schedule.csv",
            "examples/maintenance/synthetic-service-history.json",
        ),
        scope_note=(
            "Synthetic maintenance bench concept linked to 20 proposed non-OEM SVC-001..SVC-020 "
            "intervals and 8 PR-001..PR-008 procedures; physical servicing unauthorized."
        ),
    ),
)

DEFAULT_WORK_ORDERS: tuple[WorkOrderRequest, ...] = (
    WorkOrderRequest(
        work_order_id="WO-LS-001",
        requesting_zone="life-support",
        requesting_repos=("habitat-resource-sandbox",),
        service_id="fabrication_bay_time",
        station_id="BAY-FAB-01",
        priority=1,
        title="Life-support CO2 scrubber and water-pump mounting brackets",
        part_family="scrubber_and_pump_brackets",
        duration_minutes=45,
        average_power_kw=Decimal("1.6"),
        compact_indoor_applicable=True,
        linked_refs=(
            "examples/settlement-002/scenario.json",
            "examples/economics/synthetic-pathways.json",
        ),
        scope_note=(
            "Synthetic priority-1 bench fabrication slot for scrubber housing and circulation-pump "
            "mounting brackets supporting life-support utility hardware; fabricationRelease=false."
        ),
    ),
    WorkOrderRequest(
        work_order_id="WO-LS-002",
        requesting_zone="life-support",
        requesting_repos=("habitat-resource-sandbox",),
        service_id="equipment_maintenance",
        station_id="BAY-MAINT-01",
        priority=1,
        title="Life-support scrubber blower, treatment-pump, and heat-rejection bench maintenance",
        part_family="scrubber_and_pump_maintenance",
        duration_minutes=45,
        average_power_kw=Decimal("0.8"),
        compact_indoor_applicable=True,
        linked_refs=(
            "maintenance/ctl01/service-intervals.json",
            "examples/settlement-002/scenario.json",
        ),
        scope_note=(
            "Synthetic priority-1 electrical/mechanical lockout inspection and bench repair slot "
            "supporting life-support scrubber, treatment, and thermal-rejection pumps; simulation only."
        ),
    ),
    WorkOrderRequest(
        work_order_id="WO-ROB-001",
        requesting_zone="robotics-bay",
        requesting_repos=("humanoid-robotics",),
        service_id="fabrication_bay_time",
        station_id="BAY-FAB-01",
        priority=2,
        title="Humanoid robot wear parts, actuator brackets, and end-effector adapters",
        part_family="humanoid_wear_parts_and_brackets",
        duration_minutes=45,
        average_power_kw=Decimal("1.6"),
        compact_indoor_applicable=True,
        linked_refs=(
            "projects/bunker01/construction/robot-interface-register.csv",
            "examples/operations/synthetic-agriculture-support-tasks.json",
        ),
        scope_note=(
            "Synthetic priority-2 workshop fabrication slot for digital humanoid wear bushings, "
            "joint brackets, and tote-handoff adapters linked to RI-015, RI-019, RI-020 and "
            "humanoid_tote_handoff_window; fabricationRelease=false."
        ),
    ),
    WorkOrderRequest(
        work_order_id="WO-ROB-002",
        requesting_zone="robotics-bay",
        requesting_repos=("humanoid-robotics",),
        service_id="equipment_maintenance",
        station_id="BAY-MAINT-01",
        priority=2,
        title="Humanoid actuator-harness, fastener, and sensor-mount bench inspection",
        part_family="humanoid_bench_maintenance",
        duration_minutes=30,
        average_power_kw=Decimal("0.8"),
        compact_indoor_applicable=True,
        linked_refs=(
            "projects/bunker01/construction/robot-interface-register.csv",
            "maintenance/ctl01/service-intervals.json",
        ),
        scope_note=(
            "Synthetic priority-2 maintenance bench slot for humanoid joint-harness continuity and "
            "mechanical wear inspection; physical servicing unauthorized."
        ),
    ),
    WorkOrderRequest(
        work_order_id="WO-DRN-001",
        requesting_zone="drone-ops",
        requesting_repos=("follow-me-drone-agent", "aerial-workload-study"),
        service_id="fabrication_bay_time",
        station_id="BAY-FAB-01",
        priority=3,
        title="Drone airframe struts, landing skids, and optical sensor-mount spares",
        part_family="drone_airframe_and_mount_spares",
        duration_minutes=30,
        average_power_kw=Decimal("1.2"),
        compact_indoor_applicable=True,
        linked_refs=(
            "examples/settlement-002/scenario.json",
            "docs/bunker-planning.md",
        ),
        scope_note=(
            "Synthetic priority-3 workshop fabrication slot for drone-ops airframe brackets, "
            "skids, and optical/telemetry sensor mounts (pressurized-interior micro-UAV/free-flyer "
            "mounts on vacuum/microgravity sites); fabricationRelease=false, no flight approval."
        ),
    ),
    WorkOrderRequest(
        work_order_id="WO-DRN-002",
        requesting_zone="drone-ops",
        requesting_repos=("follow-me-drone-agent", "aerial-workload-study"),
        service_id="equipment_maintenance",
        station_id="BAY-MAINT-01",
        priority=3,
        title="Drone motor-mount, gimbal, and telemetry-harness bench diagnostics",
        part_family="drone_bench_maintenance",
        duration_minutes=30,
        average_power_kw=Decimal("0.6"),
        compact_indoor_applicable=True,
        linked_refs=(
            "examples/settlement-002/scenario.json",
            "maintenance/ctl01/service-intervals.json",
        ),
        scope_note=(
            "Synthetic priority-3 bench inspection and mount alignment slot for drone-ops "
            "inspection vehicles; no airworthiness or flight readiness claimed."
        ),
    ),
    WorkOrderRequest(
        work_order_id="WO-FRM-001",
        requesting_zone="farm",
        requesting_repos=("rural-florida-agriculture",),
        service_id="fabrication_bay_time",
        station_id="BAY-FAB-01",
        priority=3,
        title="Hydroponic tray brackets, manifold clips, and irrigation valve fixtures",
        part_family="hydroponic_and_irrigation_fixtures",
        duration_minutes=30,
        average_power_kw=Decimal("1.2"),
        compact_indoor_applicable=True,
        linked_refs=(
            "examples/operations/synthetic-agriculture-support-tasks.json",
            "examples/settlement-002/scenario.json",
        ),
        scope_note=(
            "Synthetic priority-3 workshop fabrication slot for controlled-environment farm "
            "hydroponic rail brackets, irrigation manifold clips, and valve fixtures; no agronomic "
            "claim or farm energy ledger join."
        ),
    ),
    WorkOrderRequest(
        work_order_id="WO-OCE-001",
        requesting_zone="fabrication-yard",
        requesting_repos=(REPO_NAME,),
        service_id="equipment_maintenance",
        station_id="BAY-MAINT-01",
        priority=4,
        title="OCE-CTL-01 (BF-001) daily proposed SVC-001..SVC-020 / PR-001..PR-008 inspection slot",
        part_family="ctl01_fleet_preventive_maintenance",
        duration_minutes=45,
        average_power_kw=Decimal("1.0"),
        compact_indoor_applicable=False,
        linked_refs=(
            "maintenance/ctl01/service-intervals.json",
            "examples/maintenance/synthetic-service-history.json",
            "hardware/ctl01/bom/ctl01-bom.csv",
        ),
        scope_note=(
            "Synthetic priority-4 internal fleet maintenance bench slot for proposed non-OEM "
            "OCE-CTL-01 pre/post-use checks, hydraulic-line visual checks, and battery-isolation "
            "inspection on subsurface earthmoving sites; physical servicing unauthorized."
        ),
    ),
)

SITE_WORKSHOP_POLICIES: dict[str, SiteWorkshopPolicy] = {
    "earth-subsurface": SiteWorkshopPolicy(
        site_id="earth-subsurface",
        applicability="applicable",
        workshop_mode="full_yard_and_enclosed_workshop",
        active=True,
        include_earthmoving_fleet_wo=True,
        dust_mitigation_wo_minutes=0,
        dust_mitigation_power_kw=Decimal("0"),
        dust_mitigation_title="",
        dust_mitigation_note="",
        power_multiplier=Decimal("1.0"),
        bay_floor_area_m2=Decimal("24.0"),
        shift_start_minute=SHIFT_START_MINUTE,
        shift_end_minute=SHIFT_END_MINUTE,
        changeover_gap_minutes=CHANGEOVER_GAP_MINUTES,
        mode_note=(
            "Full terrestrial 1.0 g subsurface yard plus 24.0 m2 enclosed fabrication and "
            "maintenance bay serving life-support, robotics-bay, drone-ops, farm, and OCE-CTL-01 "
            "fleet maintenance work orders (1.0x synthetic station power)."
        ),
    ),
    "moon-subsurface": SiteWorkshopPolicy(
        site_id="moon-subsurface",
        applicability="limited_envelope",
        workshop_mode="pressurized_regolith_dust_mitigation_workshop",
        active=True,
        include_earthmoving_fleet_wo=True,
        dust_mitigation_wo_minutes=60,
        dust_mitigation_power_kw=Decimal("1.2"),
        dust_mitigation_title="Lunar abrasive-regolith airlock decontamination and vacuum-seal inspection",
        dust_mitigation_note=(
            "Synthetic priority-2 lunar regolith dust-mitigation maintenance slot covering airlock "
            "wipe-down, rotary/linear seal inspection, and thermal-radiator cleaning for reduced-gravity "
            "0.165 g vacuum-external operations; physical readiness unvalidated."
        ),
        power_multiplier=Decimal("1.1"),
        bay_floor_area_m2=Decimal("24.0"),
        shift_start_minute=SHIFT_START_MINUTE,
        shift_end_minute=SHIFT_END_MINUTE,
        changeover_gap_minutes=CHANGEOVER_GAP_MINUTES,
        mode_note=(
            "Reduced-gravity (0.165 g) vacuum-external lunar subsurface envelope: adds a 60 min "
            "WO-DUST-001 abrasive-regolith decontamination/seal-inspection slot and 1.1x workshop "
            "power overhead for pressurized dust filtration and thermal rejection. Drone spares "
            "apply strictly to pressurized-interior optical mounts (no vacuum rotorcraft flight)."
        ),
    ),
    "mars-subsurface": SiteWorkshopPolicy(
        site_id="mars-subsurface",
        applicability="limited_envelope",
        workshop_mode="pressurized_fine_dust_mitigation_workshop",
        active=True,
        include_earthmoving_fleet_wo=True,
        dust_mitigation_wo_minutes=45,
        dust_mitigation_power_kw=Decimal("1.0"),
        dust_mitigation_title="Martian fine-dust filter cleaning, perchlorate-safe seal check, and battery pre-heat check",
        dust_mitigation_note=(
            "Synthetic priority-2 Martian fine-dust and cold thin-CO2 maintenance slot covering "
            "dust-exclusion seals, HEPA intake screens, and cold-soak battery pre-heat verification "
            "for 0.38 g operations; physical readiness unvalidated."
        ),
        power_multiplier=Decimal("1.1"),
        bay_floor_area_m2=Decimal("24.0"),
        shift_start_minute=SHIFT_START_MINUTE,
        shift_end_minute=SHIFT_END_MINUTE,
        changeover_gap_minutes=CHANGEOVER_GAP_MINUTES,
        mode_note=(
            "Reduced-gravity (0.38 g) thin-CO2 Martian subsurface envelope: adds a 45 min "
            "WO-DUST-001 fine-dust/perchlorate-safe seal and cold-soak inspection slot and 1.1x "
            "workshop power overhead for filtration and bay thermal conditioning."
        ),
    ),
    "earth-underwater": SiteWorkshopPolicy(
        site_id="earth-underwater",
        applicability="limited_envelope",
        workshop_mode="compact_indoor_pressurized_workshop_only",
        active=True,
        include_earthmoving_fleet_wo=False,
        dust_mitigation_wo_minutes=0,
        dust_mitigation_power_kw=Decimal("0"),
        dust_mitigation_title="",
        dust_mitigation_note="",
        power_multiplier=Decimal("1.0"),
        bay_floor_area_m2=Decimal("18.0"),
        shift_start_minute=SHIFT_START_MINUTE,
        shift_end_minute=SHIFT_END_MINUTE,
        changeover_gap_minutes=CHANGEOVER_GAP_MINUTES,
        mode_note=(
            "Compact 18.0 m2 pressurized subsea indoor workshop and maintenance bay only: no "
            "earthmoving excavation fleet (WO-OCE-001 excluded); schedules all 7 cross-zone "
            "fabrication and maintenance slots for life-support, robotics-bay, drone-ops "
            "(interior/tethered optical mounts), and farm."
        ),
    ),
    "orbital-station": SiteWorkshopPolicy(
        site_id="orbital-station",
        applicability="limited_envelope",
        workshop_mode="compact_microgravity_workshop_rack_only",
        active=True,
        include_earthmoving_fleet_wo=False,
        dust_mitigation_wo_minutes=0,
        dust_mitigation_power_kw=Decimal("0"),
        dust_mitigation_title="",
        dust_mitigation_note="",
        power_multiplier=Decimal("0.75"),
        bay_floor_area_m2=Decimal("12.0"),
        shift_start_minute=SHIFT_START_MINUTE,
        shift_end_minute=SHIFT_END_MINUTE,
        changeover_gap_minutes=CHANGEOVER_GAP_MINUTES,
        mode_note=(
            "Compact 12.0 m2 microgravity (0.0 g) enclosed fabrication/maintenance glovebox rack "
            "only: no earthmoving excavation fleet (WO-OCE-001 excluded); power-limited at 0.75x "
            "station draw across the 7 cross-zone client work orders (interior free-flyer mounts "
            "for drone-ops; enclosed additive/bench brackets without open terrestrial welding)."
        ),
    ),
    "sky-island": SiteWorkshopPolicy(
        site_id="sky-island",
        applicability="limited_envelope",
        workshop_mode="compact_lightweight_deck_workshop_only",
        active=True,
        include_earthmoving_fleet_wo=False,
        dust_mitigation_wo_minutes=0,
        dust_mitigation_power_kw=Decimal("0"),
        dust_mitigation_title="",
        dust_mitigation_note="",
        power_multiplier=Decimal("0.8"),
        bay_floor_area_m2=Decimal("16.0"),
        shift_start_minute=SHIFT_START_MINUTE,
        shift_end_minute=SHIFT_END_MINUTE,
        changeover_gap_minutes=CHANGEOVER_GAP_MINUTES,
        mode_note=(
            "Compact 16.0 m2 lightweight high-altitude deck workshop and maintenance bay only: "
            "no earthmoving excavation fleet (WO-OCE-001 excluded); wind-intermittent lightweight "
            "bench tooling capped at 0.8x station draw across the 7 cross-zone client work orders."
        ),
    ),
    "satellite-platform": SiteWorkshopPolicy(
        site_id="satellite-platform",
        applicability="not_applicable",
        workshop_mode="uncrewed_no_local_workshop",
        active=False,
        include_earthmoving_fleet_wo=False,
        dust_mitigation_wo_minutes=0,
        dust_mitigation_power_kw=Decimal("0"),
        dust_mitigation_title="",
        dust_mitigation_note="",
        power_multiplier=Decimal("0.0"),
        bay_floor_area_m2=Decimal("0.0"),
        shift_start_minute=SHIFT_START_MINUTE,
        shift_end_minute=SHIFT_END_MINUTE,
        changeover_gap_minutes=CHANGEOVER_GAP_MINUTES,
        mode_note=(
            "Uncrewed/periodically tended microgravity satellite platform: no local heavy "
            "earthmoving machinery and no crewed fabrication/maintenance bay (0 scheduled slots, "
            "0.0 local workshop electricity, floor area, and technician hours)."
        ),
    ),
}


def _minute_to_hhmm(minute: int) -> str:
    hours, mins = divmod(minute, 60)
    return f"{hours:02d}:{mins:02d}"


def validate_settlement_scenario_v2(obj: Any) -> list[str]:
    """Validate a vendored settlement-scenario/2 object and return a list of errors."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["scenario root must be a JSON object"]
    try:
        reject_private_location_data(obj, "settlementScenarioV2")
    except ConfigError as exc:
        errors.append(str(exc))

    keys = set(obj.keys())
    missing = sorted(REQUIRED_SCENARIO_V2_KEYS - keys)
    extra = sorted(keys - REQUIRED_SCENARIO_V2_KEYS)
    if missing:
        errors.append(f"scenario missing required keys: {', '.join(missing)}")
    if extra:
        errors.append(f"scenario unexpected keys: {', '.join(extra)}")

    if obj.get("schema") != SCENARIO_V2_SCHEMA:
        errors.append(f"scenario.schema must be {SCENARIO_V2_SCHEMA!r}")
    if not _is_non_empty_str(obj.get("scenario_id")):
        errors.append("scenario.scenario_id must be a non-empty string")
    if obj.get("synthetic") is not True:
        errors.append("scenario.synthetic must be true")
    if not _is_non_empty_str(obj.get("disclaimer")):
        errors.append("scenario.disclaimer must be a non-empty string")

    horizon = obj.get("horizon_days")
    if type(horizon) is not int or horizon <= 0:
        errors.append("scenario.horizon_days must be a positive integer")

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

    sites = obj.get("sites")
    site_ids: set[str] = set()
    if not isinstance(sites, list) or not sites:
        errors.append("scenario.sites must be a non-empty list")
    else:
        for idx, site in enumerate(sites):
            if not isinstance(site, dict):
                errors.append(f"scenario.sites[{idx}] must be an object")
                continue
            if set(site.keys()) != REQUIRED_SITE_META_KEYS:
                errors.append(
                    f"scenario.sites[{idx}] must have exact keys {sorted(REQUIRED_SITE_META_KEYS)}"
                )
            sid = site.get("site_id")
            if not _is_non_empty_str(sid):
                errors.append(f"scenario.sites[{idx}].site_id must be a non-empty string")
            elif sid in site_ids:
                errors.append(f"duplicate scenario site_id: {sid!r}")
            else:
                site_ids.add(sid)
            if site.get("tier") not in VALID_SITE_TIERS:
                errors.append(
                    f"scenario.sites[{idx}].tier must be one of {sorted(VALID_SITE_TIERS)}"
                )
            if not _is_valid_non_negative_number(site.get("gravity_g")):
                errors.append(
                    f"scenario.sites[{idx}].gravity_g must be a finite non-negative number"
                )
            for key in ("title", "atmosphere_mode", "resupply_mode", "source_fixture"):
                if not _is_non_empty_str(site.get(key)):
                    errors.append(f"scenario.sites[{idx}].{key} must be a non-empty string")

    deferred = obj.get("deferred_sites")
    if not isinstance(deferred, list):
        errors.append("scenario.deferred_sites must be a list")
    else:
        for idx, item in enumerate(deferred):
            if not isinstance(item, dict):
                errors.append(f"scenario.deferred_sites[{idx}] must be an object")
                continue
            for key in ("site_id", "status", "boundary_ref", "reason"):
                if not _is_non_empty_str(item.get(key)):
                    errors.append(
                        f"scenario.deferred_sites[{idx}].{key} must be a non-empty string"
                    )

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
            if not _is_non_empty_str(zone.get("title")):
                errors.append(f"scenario.zones[{idx}].title must be a non-empty string")
            repos = zone.get("repos")
            if not isinstance(repos, list) or not repos or not all(_is_non_empty_str(r) for r in repos):
                errors.append(f"scenario.zones[{idx}].repos must be a non-empty list of strings")
            else:
                zone_repos[zid] = set(repos)

    if ZONE_ID not in zone_repos or REPO_NAME not in zone_repos[ZONE_ID]:
        errors.append(f"scenario.zones must map {ZONE_ID!r} to {REPO_NAME!r}")
    for client_zone in REQUESTING_CLIENT_ZONES:
        if client_zone not in zone_ids:
            errors.append(f"scenario.zones missing expected requesting zone {client_zone!r}")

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
                errors.append(
                    f"scenario.services[{idx}].provider_zone is not declared in scenario.zones"
                )
            if not _is_non_empty_str(svc.get("description")):
                errors.append(f"scenario.services[{idx}].description must be a non-empty string")

    return errors


def load_settlement_scenario_v2(path: str | Path) -> tuple[dict[str, Any], str]:
    """Load and validate settlement-scenario/2 JSON and return (object, exact_file_sha256)."""
    source = Path(path)
    digest = sha256_file(source)
    obj = load_json(source)
    errors = validate_settlement_scenario_v2(obj)
    if errors:
        raise ConfigError("invalid settlement-002 scenario: " + "; ".join(errors))
    return obj, digest


def _build_site_requests(
    base_orders: tuple[WorkOrderRequest, ...],
    policy: SiteWorkshopPolicy,
) -> list[WorkOrderRequest]:
    """Select site-applicable work-order requests, adding dust mitigation where required."""
    if not policy.active:
        return []
    requests: list[WorkOrderRequest] = []
    for order in base_orders:
        if not policy.include_earthmoving_fleet_wo and not order.compact_indoor_applicable:
            continue
        requests.append(order)
    if policy.dust_mitigation_wo_minutes > 0:
        requests.append(
            WorkOrderRequest(
                work_order_id="WO-DUST-001",
                requesting_zone=ZONE_ID,
                requesting_repos=(REPO_NAME,),
                service_id="equipment_maintenance",
                station_id="BAY-MAINT-01",
                priority=2,
                title=policy.dust_mitigation_title,
                part_family="regolith_and_dust_seal_mitigation",
                duration_minutes=policy.dust_mitigation_wo_minutes,
                average_power_kw=policy.dust_mitigation_power_kw,
                compact_indoor_applicable=False,
                linked_refs=(
                    "maintenance/ctl01/service-intervals.json",
                    "examples/settlement-002/scenario.json",
                ),
                scope_note=policy.dust_mitigation_note,
            )
        )
    return requests


def schedule_site_work_orders(
    policy: SiteWorkshopPolicy,
    *,
    site_meta: dict[str, Any],
    base_orders: tuple[WorkOrderRequest, ...] = DEFAULT_WORK_ORDERS,
    stations: tuple[WorkshopStation, ...] = WORKSHOP_STATIONS,
) -> dict[str, Any]:
    """Deterministically schedule daily workshop slots for one settlement-002 site.

    Orders eligible work orders by ``(priority, work_order_id)`` and allocates
    non-overlapping sequential single-technician slots across ``BAY-FAB-01``
    (``fabrication_bay_time``) and ``BAY-MAINT-01`` (``equipment_maintenance``)
    with explicit lockout/changeover gaps inside ``[shift_start_minute, shift_end_minute]``.
    """
    station_ids = {st.station_id for st in stations}
    candidates = _build_site_requests(base_orders, policy)
    ordered = sorted(candidates, key=lambda req: (req.priority, req.work_order_id))

    shift_capacity_min = policy.shift_end_minute - policy.shift_start_minute
    if shift_capacity_min <= 0:
        raise ConfigError(f"invalid shift window for {policy.site_id}")

    technician_next_free = policy.shift_start_minute
    station_next_free = {st_id: policy.shift_start_minute for st_id in station_ids}

    scheduled_slots: list[dict[str, Any]] = []
    deferred_orders: list[dict[str, Any]] = []

    if not policy.active:
        for order in sorted(base_orders, key=lambda req: (req.priority, req.work_order_id)):
            deferred_orders.append(
                {
                    "work_order_id": order.work_order_id,
                    "requesting_zone": order.requesting_zone,
                    "service_id": order.service_id,
                    "reason": "site_not_applicable_uncrewed_no_local_workshop",
                }
            )
    else:
        for req in ordered:
            if req.station_id not in station_ids:
                raise ConfigError(f"unknown workshop station {req.station_id!r} in {req.work_order_id}")
            if req.duration_minutes <= 0:
                raise ConfigError(f"work order {req.work_order_id} duration must be positive")
            start_min = max(policy.shift_start_minute, technician_next_free, station_next_free[req.station_id])
            end_min = start_min + req.duration_minutes
            if end_min > policy.shift_end_minute:
                deferred_orders.append(
                    {
                        "work_order_id": req.work_order_id,
                        "requesting_zone": req.requesting_zone,
                        "service_id": req.service_id,
                        "reason": "exceeds_daily_shift_window",
                    }
                )
                continue

            dur_h = Decimal(req.duration_minutes) / Decimal(60)
            eff_kw = req.average_power_kw * policy.power_multiplier
            energy_kwh = eff_kw * dur_h

            scheduled_slots.append(
                {
                    "work_order_id": req.work_order_id,
                    "priority": req.priority,
                    "requesting_zone": req.requesting_zone,
                    "requesting_repos": list(req.requesting_repos),
                    "service_id": req.service_id,
                    "station_id": req.station_id,
                    "part_family": req.part_family,
                    "title": req.title,
                    "start_minute": start_min,
                    "end_minute": end_min,
                    "start_clock": _minute_to_hhmm(start_min),
                    "end_clock": _minute_to_hhmm(end_min),
                    "duration_minutes": req.duration_minutes,
                    "duration_hours": _decimal_to_float(dur_h),
                    "crew_hours": _decimal_to_float(dur_h),
                    "average_power_kw": _decimal_to_float(eff_kw),
                    "electricity_kwh": _decimal_to_float(energy_kwh),
                    "electricity_status": "declared_assumption",
                    "consumables_kg": None,
                    "consumables_status": "not_assessed",
                    "water_l": None,
                    "water_status": "not_assessed",
                    "synthetic": True,
                    "simulation_only": True,
                    "fabrication_release": False,
                    "construction_authorized": False,
                    "physical_operation_authorized": False,
                    "linked_refs": list(req.linked_refs),
                    "scope_note": req.scope_note,
                }
            )
            technician_next_free = end_min + policy.changeover_gap_minutes
            station_next_free[req.station_id] = end_min + policy.changeover_gap_minutes

    # Post-schedule conflict and bounds invariants
    prev_end = policy.shift_start_minute
    for slot in scheduled_slots:
        if slot["start_minute"] < prev_end or slot["end_minute"] > policy.shift_end_minute:
            raise ConfigError(
                f"workshop schedule overlap or shift-window breach in {policy.site_id}: {slot['work_order_id']}"
            )
        prev_end = slot["end_minute"]

    # Rollups using exact Decimal arithmetic
    total_min = sum(slot["duration_minutes"] for slot in scheduled_slots)
    fab_min = sum(slot["duration_minutes"] for slot in scheduled_slots if slot["service_id"] == "fabrication_bay_time")
    maint_min = sum(
        slot["duration_minutes"] for slot in scheduled_slots if slot["service_id"] == "equipment_maintenance"
    )
    total_kwh_dec = sum((_to_decimal(slot["electricity_kwh"]) for slot in scheduled_slots), Decimal(0))
    fab_kwh_dec = sum(
        (_to_decimal(slot["electricity_kwh"]) for slot in scheduled_slots if slot["service_id"] == "fabrication_bay_time"),
        Decimal(0),
    )
    maint_kwh_dec = sum(
        (_to_decimal(slot["electricity_kwh"]) for slot in scheduled_slots if slot["service_id"] == "equipment_maintenance"),
        Decimal(0),
    )

    changeover_total_min = (
        policy.changeover_gap_minutes * (len(scheduled_slots) - 1) if len(scheduled_slots) > 1 else 0
    )
    occupied_span_min = total_min + changeover_total_min

    # Per requesting zone rollup
    all_zones = sorted({*REQUESTING_CLIENT_ZONES, ZONE_ID})
    by_zone: dict[str, Any] = {}
    for zid in all_zones:
        z_slots = [slot for slot in scheduled_slots if slot["requesting_zone"] == zid]
        z_fab_min = sum(slot["duration_minutes"] for slot in z_slots if slot["service_id"] == "fabrication_bay_time")
        z_maint_min = sum(slot["duration_minutes"] for slot in z_slots if slot["service_id"] == "equipment_maintenance")
        z_kwh = sum((_to_decimal(slot["electricity_kwh"]) for slot in z_slots), Decimal(0))
        by_zone[zid] = {
            "work_order_ids": [slot["work_order_id"] for slot in z_slots],
            "work_order_count": len(z_slots),
            "fabrication_bay_hours_per_day": _decimal_to_float(Decimal(z_fab_min) / Decimal(60)),
            "equipment_maintenance_hours_per_day": _decimal_to_float(Decimal(z_maint_min) / Decimal(60)),
            "total_hours_per_day": _decimal_to_float(Decimal(z_fab_min + z_maint_min) / Decimal(60)),
            "electricity_kwh_per_day": _decimal_to_float(z_kwh),
            "consumables_kg_per_day": None,
            "part_families": sorted({slot["part_family"] for slot in z_slots}),
        }

    # Per station rollup
    by_station: dict[str, Any] = {}
    for st in stations:
        s_slots = [slot for slot in scheduled_slots if slot["station_id"] == st.station_id]
        s_min = sum(slot["duration_minutes"] for slot in s_slots)
        s_kwh = sum((_to_decimal(slot["electricity_kwh"]) for slot in s_slots), Decimal(0))
        by_station[st.station_id] = {
            "service_id": st.service_id,
            "work_order_count": len(s_slots),
            "active_minutes": s_min,
            "active_hours_per_day": _decimal_to_float(Decimal(s_min) / Decimal(60)),
            "electricity_kwh_per_day": _decimal_to_float(s_kwh),
        }

    return {
        "site_id": policy.site_id,
        "site_title": site_meta["title"],
        "site_tier": site_meta["tier"],
        "gravity_g": site_meta["gravity_g"],
        "atmosphere_mode": site_meta["atmosphere_mode"],
        "applicability": policy.applicability,
        "workshop_mode": policy.workshop_mode,
        "active": policy.active,
        "earthmoving_fleet_included": policy.include_earthmoving_fleet_wo,
        "power_multiplier": _decimal_to_float(policy.power_multiplier),
        "mode_note": policy.mode_note,
        "shift_window": {
            "start_minute": policy.shift_start_minute,
            "end_minute": policy.shift_end_minute,
            "start_clock": _minute_to_hhmm(policy.shift_start_minute),
            "end_clock": _minute_to_hhmm(policy.shift_end_minute),
            "capacity_minutes": shift_capacity_min,
            "changeover_gap_minutes": policy.changeover_gap_minutes,
            "active_minutes": total_min,
            "changeover_minutes_total": changeover_total_min,
            "occupied_span_minutes": occupied_span_min,
            "active_utilization_fraction": _decimal_to_float(Decimal(total_min) / Decimal(shift_capacity_min)),
            "occupied_utilization_fraction": _decimal_to_float(
                Decimal(occupied_span_min) / Decimal(shift_capacity_min)
            ),
            "technician_count": 1 if policy.active else 0,
        },
        "totals": {
            "scheduled_work_orders": len(scheduled_slots),
            "deferred_work_orders": len(deferred_orders),
            "fabrication_bay_hours_per_day": _decimal_to_float(Decimal(fab_min) / Decimal(60)),
            "equipment_maintenance_hours_per_day": _decimal_to_float(Decimal(maint_min) / Decimal(60)),
            "total_workshop_hours_per_day": _decimal_to_float(Decimal(total_min) / Decimal(60)),
            "workshop_crew_hours_per_day": _decimal_to_float(Decimal(total_min) / Decimal(60)),
            "fabrication_electricity_kwh_per_day": _decimal_to_float(fab_kwh_dec),
            "maintenance_electricity_kwh_per_day": _decimal_to_float(maint_kwh_dec),
            "workshop_electricity_kwh_per_day": _decimal_to_float(total_kwh_dec),
            "bay_floor_area_m2": _decimal_to_float(policy.bay_floor_area_m2),
            "consumables_kg_per_day": None,
            "water_l_per_day": None,
            "resource_basis_status": "declared_assumption",
        },
        "by_requesting_zone": by_zone,
        "by_station": by_station,
        "scheduled_slots": scheduled_slots,
        "deferred_work_orders": deferred_orders,
    }


def build_fabrication_bay_schedule(
    data_root: str | Path | None = None,
    *,
    scenario_path: str | Path | None = None,
    generated_by: str = FAB_SCHEDULE_GENERATED_BY,
) -> dict[str, Any]:
    """Build the canonical 7-site synthetic fabrication-bay & maintenance work-order schedule."""
    root = Path(data_root) if data_root is not None else default_data_root()
    scenario_file = (
        Path(scenario_path) if scenario_path is not None else root / "examples/settlement-002/scenario.json"
    )
    scenario, scenario_sha = load_settlement_scenario_v2(scenario_file)

    bunker_input_path = root / "examples/bunker/synthetic-bunker01.json"
    work_breakdown_path = root / "projects/bunker01/construction/work-breakdown.csv"
    quality_gates_path = root / "projects/bunker01/construction/quality-gates.csv"
    fleet_register_path = root / "projects/bunker01/construction/fleet-register.csv"
    robot_register_path = root / "projects/bunker01/construction/robot-interface-register.csv"
    site_inputs_path = root / "projects/bunker01/site-inputs.json"
    ag_tasks_path = root / "examples/operations/synthetic-agriculture-support-tasks.json"
    bom_path = root / "hardware/ctl01/bom/ctl01-bom.csv"
    service_plan_path = root / "maintenance/ctl01/service-intervals.json"
    service_history_path = root / "examples/maintenance/synthetic-service-history.json"
    economics_path = root / "examples/economics/synthetic-pathways.json"

    bunker_model = load_bunker_input(bunker_input_path)
    bunker_registers = load_bunker_registers(work_breakdown_path, quality_gates_path, fleet_register_path)
    bunker_site = load_bunker_site(site_inputs_path)
    bunker_plan = plan_bunker(bunker_model, bunker_registers, bunker_site)
    gate_ledger = gate_evidence_ledger_export(bunker_registers, quality_gates_path)
    gate_ledger_sha = sha256_bytes(gate_evidence_ledger_json(gate_ledger).encode("utf-8"))

    # Fail-closed BG-001..015 unresolved-gate invariant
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

    ag_export = export_agriculture_support(ag_tasks_path, quality_gates_path)
    ag_export_sha = sha256_bytes(agriculture_support_json(ag_export).encode("utf-8"))
    if (
        ag_export["simulation_only"] is not True
        or ag_export["physical_operation_authorized"]
        or ag_export["agronomic_claim_allowed"]
        or ag_export["construction_authorized"]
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

    bom_summary = summarize_bom(bom_path)
    if bom_summary["status"] == "RELEASED":
        raise ConfigError("concept BOM must not claim RELEASED status")

    service_plan = load_service_plan(service_plan_path)
    service_history = load_service_history(service_history_path)
    maintenance_report = evaluate_maintenance(service_plan, service_history)

    economics_input = load_economics_input(economics_path)
    diy_one_time_fab_hours = _decimal_to_float(
        sum(
            (_to_decimal(item.quantity) * _to_decimal(item.labor_hours_per_unit) for item in economics_input.fabrication if "diy" in item.applies_to),
            Decimal(0),
        )
    )

    scenario_sites_by_id = {site["site_id"]: site for site in scenario["sites"]}
    if set(scenario_sites_by_id.keys()) != set(SITE_WORKSHOP_POLICIES.keys()):
        raise ConfigError(
            "scenario.sites does not match configured 7-site workshop policies: "
            f"expected {sorted(SITE_WORKSHOP_POLICIES.keys())}, got {sorted(scenario_sites_by_id.keys())}"
        )

    site_schedules = [
        schedule_site_work_orders(
            SITE_WORKSHOP_POLICIES[site_id],
            site_meta=scenario_sites_by_id[site_id],
        )
        for site_id in sorted(scenario_sites_by_id.keys())
    ]
    baseline = next(item for item in site_schedules if item["site_id"] == "earth-subsurface")

    schedule_doc: dict[str, Any] = {
        "schema": FAB_SCHEDULE_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "repo": REPO_NAME,
        "zone_id": ZONE_ID,
        "platform_id": PLATFORM_ID,
        "component_id": COMPONENT_ID,
        "project_id": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "synthetic": True,
        "simulation_only": True,
        "fabricationRelease": False,
        "constructionAuthorized": False,
        "constructionBlocked": True,
        "nonHabitable": True,
        "habitable": False,
        "physical_operation_authorized": False,
        "physicalValidationPerformed": False,
        "agronomic_claim_allowed": False,
        "one_time_construction_energy_included": False,
        "sustainability": "not_assessed",
        "generated_by": generated_by,
        "requesting_client_zones": list(REQUESTING_CLIENT_ZONES),
        "stations": [
            {
                "station_id": st.station_id,
                "service_id": st.service_id,
                "title": st.title,
                "max_daily_minutes": st.max_daily_minutes,
                "linked_oce_references": list(st.linked_oce_references),
                "scope_note": st.scope_note,
            }
            for st in WORKSHOP_STATIONS
        ],
        "baseline_site": "earth-subsurface",
        "baseline_summary": {
            "scheduled_work_orders": baseline["totals"]["scheduled_work_orders"],
            "fabrication_bay_hours_per_day": baseline["totals"]["fabrication_bay_hours_per_day"],
            "equipment_maintenance_hours_per_day": baseline["totals"]["equipment_maintenance_hours_per_day"],
            "total_workshop_hours_per_day": baseline["totals"]["total_workshop_hours_per_day"],
            "workshop_electricity_kwh_per_day": baseline["totals"]["workshop_electricity_kwh_per_day"],
            "bay_floor_area_m2": baseline["totals"]["bay_floor_area_m2"],
            "consumables_kg_per_day": None,
            "water_l_per_day": None,
            "client_zone_hours_per_day": {
                zid: baseline["by_requesting_zone"][zid]["total_hours_per_day"]
                for zid in REQUESTING_CLIENT_ZONES
            },
            "client_zone_part_families": {
                zid: baseline["by_requesting_zone"][zid]["part_families"]
                for zid in REQUESTING_CLIENT_ZONES
            },
        },
        "site_schedules": site_schedules,
        "bunker_human_gates": {
            "project_id": PROJECT_ID,
            "readiness_status": bunker_plan["readinessStatus"],
            "construction_authorized": False,
            "construction_blocked": True,
            "non_habitable": True,
            "acceptance_performed": False,
            "human_gates_total": gate_ledger["human_gates_total"],
            "human_gates_resolved": gate_ledger["human_gates_resolved"],
            "all_human_gates_unresolved": gate_ledger["all_human_gates_unresolved"],
            "unresolved_human_gate_ids": gate_ledger["unresolved_human_gate_ids"],
            "gate_evidence_ledger_sha256": gate_ledger_sha,
        },
        "linked_oce_references": {
            "concept_bom_item_count": bom_summary["itemCount"],
            "concept_bom_status": bom_summary["status"],
            "proposed_service_interval_count": maintenance_report["summary"]["total"],
            "synthetic_due_or_overdue_count": (
                maintenance_report["summary"]["due"] + maintenance_report["summary"]["overdue"]
            ),
            "reference_one_time_diy_fabrication_hours": diy_one_time_fab_hours,
            "humanoid_interface_ids": [row["task_id"] for row in robot_export["humanoid_work_packages"]],
            "agriculture_support_export_sha256": ag_export_sha,
            "daily_consumables_kg_assessed": False,
            "daily_workshop_water_l_assessed": False,
        },
        "source_pins": {
            "scenario_v2": {
                "canonical_path": "examples/settlement-002/scenario.json",
                "sha256": scenario_sha,
            },
            "quality_gates": {
                "canonical_path": "projects/bunker01/construction/quality-gates.csv",
                "sha256": sha256_file(quality_gates_path),
            },
            "robot_interface_register": {
                "canonical_path": "projects/bunker01/construction/robot-interface-register.csv",
                "sha256": sha256_file(robot_register_path),
            },
            "agriculture_support_tasks": {
                "canonical_path": "examples/operations/synthetic-agriculture-support-tasks.json",
                "sha256": sha256_file(ag_tasks_path),
            },
            "concept_bom": {
                "canonical_path": "hardware/ctl01/bom/ctl01-bom.csv",
                "sha256": sha256_file(bom_path),
            },
            "service_intervals": {
                "canonical_path": "maintenance/ctl01/service-intervals.json",
                "sha256": sha256_file(service_plan_path),
            },
            "economics_pathways": {
                "canonical_path": "examples/economics/synthetic-pathways.json",
                "sha256": sha256_file(economics_path),
            },
        },
        "notice": (
            "SIMULATION ONLY — AI-assisted personal hobby/learning synthetic fabrication-bay and "
            "maintenance work-order schedule. BG-001..015 remain UNRESOLVED "
            "(fabricationRelease=false, constructionAuthorized=false, constructionBlocked=true, "
            "nonHabitable=true, physical_operation_authorized=false), sustainability remains "
            "not_assessed, and daily consumable mass and water demand are never imputed."
        ),
    }

    reject_private_location_data(schedule_doc, "fabricationBaySchedule")
    return schedule_doc


def validate_fabrication_bay_schedule(
    obj: Any,
    scenario: dict[str, Any],
    expected_scenario_sha256: str,
) -> list[str]:
    """Validate an open-construction-equipment/fabrication-bay-schedule/1 object."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["fab schedule root must be a JSON object"]
    try:
        reject_private_location_data(obj, "fabricationBaySchedule")
    except ConfigError as exc:
        errors.append(str(exc))

    if obj.get("schema") != FAB_SCHEDULE_SCHEMA:
        errors.append(f"schema must be {FAB_SCHEDULE_SCHEMA!r}")
    if obj.get("scenario_id") != scenario["scenario_id"]:
        errors.append(f"scenario_id must be {scenario['scenario_id']!r}")
    if obj.get("scenario_sha256") != expected_scenario_sha256:
        errors.append("scenario_sha256 mismatch")
    if obj.get("synthetic") is not True or obj.get("simulation_only") is not True:
        errors.append("synthetic and simulation_only must both be true")
    for false_flag in (
        "fabricationRelease",
        "constructionAuthorized",
        "habitable",
        "physical_operation_authorized",
        "physicalValidationPerformed",
        "one_time_construction_energy_included",
    ):
        if obj.get(false_flag) is not False:
            errors.append(f"{false_flag} must be false")
    if obj.get("constructionBlocked") is not True or obj.get("nonHabitable") is not True:
        errors.append("constructionBlocked and nonHabitable must be true")
    if obj.get("sustainability") != "not_assessed":
        errors.append("sustainability must be 'not_assessed'")

    gates = obj.get("bunker_human_gates")
    if not isinstance(gates, dict):
        errors.append("bunker_human_gates must be an object")
    else:
        if (
            gates.get("human_gates_total") != len(_GATE_IDS)
            or gates.get("human_gates_resolved") != 0
            or gates.get("all_human_gates_unresolved") is not True
            or gates.get("unresolved_human_gate_ids") != list(_GATE_IDS)
        ):
            errors.append("bunker_human_gates must keep all 15 BG-001..015 gates UNRESOLVED")

    site_schedules = obj.get("site_schedules")
    expected_sites = sorted(s["site_id"] for s in scenario["sites"])
    if not isinstance(site_schedules, list):
        errors.append("site_schedules must be a list")
    else:
        got_sites = [s.get("site_id") for s in site_schedules if isinstance(s, dict)]
        if got_sites != expected_sites:
            errors.append(f"site_schedules must cover sorted 7 sites {expected_sites}, got {got_sites}")
        for site_sched in site_schedules:
            if not isinstance(site_sched, dict):
                continue
            sid = site_sched.get("site_id")
            slots = site_sched.get("scheduled_slots", [])
            totals = site_sched.get("totals", {})
            if totals.get("consumables_kg_per_day") is not None or totals.get("water_l_per_day") is not None:
                errors.append(f"{sid}: consumables_kg_per_day and water_l_per_day must remain null (not_assessed)")
            prev_end = 0
            for slot in slots:
                if slot.get("start_minute", -1) < prev_end:
                    errors.append(f"{sid}: overlapping slot {slot.get('work_order_id')}")
                prev_end = slot.get("end_minute", 0)
                if slot.get("fabrication_release") is not False or slot.get("construction_authorized") is not False:
                    errors.append(f"{sid}: slot {slot.get('work_order_id')} must keep release/auth false")
                if slot.get("consumables_kg") is not None or slot.get("water_l") is not None:
                    errors.append(f"{sid}: slot {slot.get('work_order_id')} must not impute consumables or water")
            if site_sched.get("active"):
                zones_served = {slot.get("requesting_zone") for slot in slots}
                missing_zones = [z for z in REQUESTING_CLIENT_ZONES if z not in zones_served]
                if missing_zones:
                    errors.append(f"{sid}: active workshop missing client zones: {', '.join(missing_zones)}")
            else:
                if slots:
                    errors.append(f"{sid}: inactive site must have 0 scheduled slots")

    return errors


def write_fabrication_bay_schedule(schedule: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF fabrication-bay-schedule/1 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(schedule)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_fabrication_bay_schedule_outputs(
    schedule: dict[str, Any],
    output_dir: str | Path,
) -> Path:
    """Write canonical result.json into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    _check_safe_output_path(result_path)
    result_path.write_bytes(canonical_json_bytes(schedule))
    return result_path


def format_schedule_summary(schedule: dict[str, Any]) -> str:
    """Render a concise single-line console summary of the fabrication-bay schedule."""
    base = schedule["baseline_summary"]
    return (
        f"Fabrication-bay schedule {schedule['scenario_id']} ({schedule['baseline_site']} baseline): "
        f"{base['scheduled_work_orders']} work orders, "
        f"{_format_num(base['fabrication_bay_hours_per_day'])} h/d fab + "
        f"{_format_num(base['equipment_maintenance_hours_per_day'])} h/d maint = "
        f"{_format_num(base['total_workshop_hours_per_day'])} h/d, "
        f"{_format_num(base['workshop_electricity_kwh_per_day'])} kWh/d across "
        f"{len(schedule['site_schedules'])} sites; "
        f"{schedule['bunker_human_gates']['human_gates_total']} BG gates UNRESOLVED"
    )


__all__ = [
    "CHANGEOVER_GAP_MINUTES",
    "DEFAULT_WORK_ORDERS",
    "EXPECTED_SITE_IDS",
    "FAB_SCHEDULE_GENERATED_BY",
    "FAB_SCHEDULE_SCHEMA",
    "PINNED_SCENARIO_V2_BYTES",
    "PINNED_SCENARIO_V2_SHA256",
    "REQUESTING_CLIENT_ZONES",
    "REQUIRED_SCENARIO_V2_KEYS",
    "REQUIRED_SITE_META_KEYS",
    "SCENARIO_V2_ID",
    "SCENARIO_V2_SCHEMA",
    "SHIFT_END_MINUTE",
    "SHIFT_START_MINUTE",
    "SITE_WORKSHOP_POLICIES",
    "SiteWorkshopPolicy",
    "VALID_APPLICABILITIES",
    "VALID_SITE_TIERS",
    "WORKSHOP_STATIONS",
    "WorkOrderRequest",
    "WorkshopStation",
    "build_fabrication_bay_schedule",
    "canonical_json_bytes",
    "canonical_json_text",
    "format_schedule_summary",
    "load_settlement_scenario_v2",
    "schedule_site_work_orders",
    "validate_fabrication_bay_schedule",
    "validate_settlement_scenario_v2",
    "write_fabrication_bay_schedule",
    "write_fabrication_bay_schedule_outputs",
]

# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-002 multi-site rollup and contribution/2 emitter.

AI-assisted personal hobby and learning module mapping OCE's ``fabrication-yard``
zone across all 7 modeled sites in ``settlement-scenario/2``
(``earth-subsurface``, ``earth-underwater``, ``mars-subsurface``,
``moon-subsurface``, ``orbital-station``, ``satellite-platform``,
``sky-island``) while keeping ``deep-space-ship`` explicitly deferred.

Combines the derived ``settlement-001`` Earth baseline from ``settlement.py``
with the deterministic daily workshop schedule from ``fab_schedule.py``.
Every output is strictly SIMULATION ONLY with ``fabricationRelease=false``,
``constructionAuthorized=false``, ``constructionBlocked=true``,
``nonHabitable=true``, ``BG-001..015`` UNRESOLVED, and ``sustainability``
set to ``not_assessed``. Unmodeled resources remain ``not_assessed`` (``null``)
and are never imputed.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re
from typing import Any

from .config import ConfigError
from .fab_schedule import (
    EXPECTED_SITE_IDS,
    FAB_SCHEDULE_SCHEMA,
    PINNED_SCENARIO_V2_BYTES,
    PINNED_SCENARIO_V2_SHA256,
    REQUESTING_CLIENT_ZONES,
    SCENARIO_V2_ID,
    SCENARIO_V2_SCHEMA,
    VALID_APPLICABILITIES,
    build_fabrication_bay_schedule,
    load_settlement_scenario_v2,
    validate_fabrication_bay_schedule,
    validate_settlement_scenario_v2,
    write_fabrication_bay_schedule,
)
from .geohazard_rural import reject_private_location_data
from .resources import default_data_root
from .settlement import (
    CANONICAL_RESOURCES,
    REPO_NAME,
    REQUIRED_DEPENDENCY_KEYS,
    REQUIRED_RESOURCE_KEYS,
    REQUIRED_SERVICE_KEYS,
    VALID_RESOURCE_DIRECTIONS,
    VALID_RESOURCE_STATUSES,
    VALID_SERVICE_DIRECTIONS,
    VALID_SERVICE_STATUSES,
    ZONE_ID,
    _check_safe_output_path,
    _decimal_to_float,
    _format_num,
    _is_non_empty_str,
    _is_valid_non_negative_number,
    _to_decimal,
    build_fabrication_yard_rollup,
    canonical_json_bytes,
    canonical_json_text,
    sha256_bytes,
)

CONTRIBUTION_V2_SCHEMA = "settlement-contribution/2"
MULTISITE_ROLLUP_SCHEMA = "open-construction-equipment/settlement-multisite-rollup/1"
SCHEMA_VERSION = "1.0.0"

GENERATED_BY_V2_COMMAND = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment settlement-multisite "
    "--scenario examples/settlement-002/scenario.json "
    "--out examples/settlement-002/contribution.json"
)

REQUIRED_CONTRIBUTION_V2_KEYS = frozenset(
    {
        "schema",
        "scenario_id",
        "scenario_sha256",
        "repo",
        "zone_id",
        "synthetic",
        "site_profiles",
        "services",
        "dependencies",
        "gates",
        "generated_by",
    }
)
REQUIRED_SITE_PROFILE_KEYS = frozenset(
    {"site_id", "applicability", "applicability_note", "resources"}
)

_EXTENSION_SERVICE_RE = re.compile(r"^x_[a-z0-9]+(?:_[a-z0-9]+)*$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class SiteEnvelopeSpec:
    site_id: str
    applicability: str
    has_earthmoving_fleet: bool
    fleet_elec_multiplier: Decimal
    yard_floor_area_m2: Decimal
    fleet_crew_included: bool
    robot_hours_per_day: Decimal
    robot_status: str
    robot_basis: str
    robot_source_ref: str
    applicability_note: str
    elec_envelope_note: str
    floor_envelope_note: str
    crew_envelope_note: str


SITE_ENVELOPE_SPECS: dict[str, SiteEnvelopeSpec] = {
    "earth-subsurface": SiteEnvelopeSpec(
        site_id="earth-subsurface",
        applicability="applicable",
        has_earthmoving_fleet=True,
        fleet_elec_multiplier=Decimal("1.0"),
        yard_floor_area_m2=Decimal("192.0"),
        fleet_crew_included=True,
        robot_hours_per_day=Decimal("1.0"),
        robot_status="derived",
        robot_basis=(
            "Derived terrestrial baseline from agriculture-support export "
            "(humanoid_tote_handoff_window: 60 min = 1 h/day, role_class=humanoid-concept, "
            "simulation_only=true, physical_operation_authorized=false); workshop machining and "
            "maintenance remain human-led per robot-interface-register.csv. Blocked one-time "
            "BUNKER-01 humanoid packages (RI-015/BW-015, RI-019/BW-019, RI-020/BW-020) are excluded."
        ),
        robot_source_ref="examples/operations/synthetic-agriculture-support-tasks.json",
        applicability_note=(
            "Full terrestrial 1.0 g subsurface yard and enclosed fabrication/maintenance bay: "
            "integrates the derived settlement-001 OCE-CTL-01 baseline (8.380952 kWh/d charger "
            "input, 192 m2 yard geofence, 2.171429 crew h/d, 1 h/d humanoid handoff) with the "
            "declared daily workshop bay schedule from examples/settlement-002/fab-schedule.json "
            "(5.65 kWh/d, 24 m2 enclosed bay, 5 crew h/d across 8 work orders). One-time BUNKER-01 "
            "construction energy (246 kWh modeled subtotal) remains strictly excluded and BG-001..015 "
            "remain UNRESOLVED."
        ),
        elec_envelope_note=(
            "Integrated Earth demand summing the derived OCE-CTL-01 daily charger input baseline "
            "(8.380952 kWh/day from synthetic-operating-handoff.json) plus the declared daily "
            "workshop schedule load (5.65 kWh/day across 8 slots in fab-schedule.json: 3.6 kWh/day "
            "fabrication_bay_time + 2.05 kWh/day equipment_maintenance) = 14.030952 kWh/day; marked "
            "declared_assumption because workshop station power is a declared synthetic assumption "
            "added to the derived fleet baseline. Excludes one-time BUNKER-01 construction energy."
        ),
        floor_envelope_note=(
            "Integrated Earth floor area summing the derived OCE-CTL-01 yard geofence operating "
            "footprint (16.0 m * 12.0 m = 192 m2 from synthetic-yard.json) plus a separate declared "
            "24 m2 enclosed fabrication and maintenance workshop bay (fab-schedule.json) = 216 m2; "
            "marked declared_assumption due to the added workshop bay envelope. Blocked non-habitable "
            "BUNKER-01 internal floor area (12 m2; BG-001..015 UNRESOLVED) is excluded."
        ),
        crew_envelope_note=(
            "Integrated Earth crew hours summing the derived settlement-001 fleet/walkdown baseline "
            "(1.671429 h/day OCE-CTL-01 operating cycles + 0.5 h/day human_supervised_walkdown_window "
            "= 2.171429 h/day) plus 5 h/day declared workshop technician slots from fab-schedule.json "
            "(2.5 h/day fabrication_bay_time + 2.5 h/day equipment_maintenance across 8 work orders) "
            "= 7.171429 h/day; marked declared_assumption because workshop slot durations are synthetic "
            "declarations added to the derived baseline."
        ),
    ),
    "moon-subsurface": SiteEnvelopeSpec(
        site_id="moon-subsurface",
        applicability="limited_envelope",
        has_earthmoving_fleet=True,
        fleet_elec_multiplier=Decimal("1.25"),
        yard_floor_area_m2=Decimal("96.0"),
        fleet_crew_included=True,
        robot_hours_per_day=Decimal("1.5"),
        robot_status="declared_assumption",
        robot_basis=(
            "Declared reduced-gravity (0.165 g) lunar dust-lock material-handoff envelope: "
            "1 h/day baseline humanoid_tote_handoff_window plus 0.5 h/day supervised airlock/dust-lock "
            "tool and part transfer assist linked to RI-015/RI-019/RI-020 = 1.5 h/day "
            "(simulation_only=true, physical_operation_authorized=false; vacuum/regolith readiness unvalidated)."
        ),
        robot_source_ref=(
            "examples/operations/synthetic-agriculture-support-tasks.json; "
            "projects/bunker01/construction/robot-interface-register.csv"
        ),
        applicability_note=(
            "Limited reduced-gravity (0.165 g) vacuum-external lunar subsurface envelope: "
            "terrestrial OCE-CTL-01 hardware is unvalidated for vacuum thermal rejection, reduced "
            "traction drawbar limits, and abrasive lunar regolith dust. Models a 1.25x thermal-"
            "conditioned fleet charging allowance plus pressurized workshop schedule (fab-schedule.json: "
            "9 slots including 60 min WO-DUST-001 regolith decon/seal inspection and 1.1x filtration/"
            "thermal power overhead); BG-001..015 remain UNRESOLVED."
        ),
        elec_envelope_note=(
            "Declared lunar subsurface electrical envelope summing 1.25x terrestrial OCE-CTL-01 "
            "charger input for vacuum thermal conditioning and airlock cycling (1.25 * 8.380952 = "
            "10.47619 kWh/day) plus the moon-subsurface pressurized workshop schedule from "
            "fab-schedule.json (7.535 kWh/day across 9 work orders at 1.1x filtration/thermal "
            "overhead, including WO-DUST-001) = 18.01119 kWh/day."
        ),
        floor_envelope_note=(
            "Declared lunar subsurface yard and bay footprint combining a compact 96 m2 airlock-"
            "coupled regolith staging apron (0.5x terrestrial 192 m2 yard geofence) plus a 24 m2 "
            "pressurized fabrication and maintenance workshop bay (fab-schedule.json) = 120 m2."
        ),
        crew_envelope_note=(
            "Declared lunar subsurface crew hours combining 2.171429 h/day teleoperated/supervised "
            "fleet and walkdown baseline plus 6 h/day pressurized workshop schedule from "
            "fab-schedule.json (2.5 h/day fabrication_bay_time + 3.5 h/day equipment_maintenance "
            "including 1 h/day WO-DUST-001 abrasive-regolith decon and vacuum-seal inspection) "
            "= 8.171429 h/day."
        ),
    ),
    "mars-subsurface": SiteEnvelopeSpec(
        site_id="mars-subsurface",
        applicability="limited_envelope",
        has_earthmoving_fleet=True,
        fleet_elec_multiplier=Decimal("1.125"),
        yard_floor_area_m2=Decimal("120.0"),
        fleet_crew_included=True,
        robot_hours_per_day=Decimal("1.25"),
        robot_status="declared_assumption",
        robot_basis=(
            "Declared reduced-gravity (0.38 g) Martian dust-lock material-handoff envelope: "
            "1 h/day baseline humanoid_tote_handoff_window plus 0.25 h/day supervised fine-dust "
            "airlock tool/part transfer assist linked to RI-015/RI-019/RI-020 = 1.25 h/day "
            "(simulation_only=true, physical_operation_authorized=false; Martian readiness unvalidated)."
        ),
        robot_source_ref=(
            "examples/operations/synthetic-agriculture-support-tasks.json; "
            "projects/bunker01/construction/robot-interface-register.csv"
        ),
        applicability_note=(
            "Limited reduced-gravity (0.38 g) thin-CO2 Martian subsurface envelope: terrestrial "
            "OCE-CTL-01 hardware is unvalidated for cold-soak batteries, thin-atmosphere convective "
            "cooling, and perchlorate-bearing fine dust. Models a 1.125x thermal-conditioned fleet "
            "charging allowance plus pressurized workshop schedule (fab-schedule.json: 9 slots "
            "including 45 min WO-DUST-001 dust-filter/seal/pre-heat check and 1.1x filtration/thermal "
            "power overhead); BG-001..015 remain UNRESOLVED."
        ),
        elec_envelope_note=(
            "Declared Martian subsurface electrical envelope summing 1.125x terrestrial OCE-CTL-01 "
            "charger input for cold thin-CO2 thermal conditioning (1.125 * 8.380952 = "
            "9.428571 kWh/day) plus the mars-subsurface pressurized workshop schedule from "
            "fab-schedule.json (7.04 kWh/day across 9 work orders at 1.1x filtration/thermal "
            "overhead, including WO-DUST-001) = 16.468571 kWh/day."
        ),
        floor_envelope_note=(
            "Declared Martian subsurface yard and bay footprint combining a compact 120 m2 "
            "regolith staging apron (0.625x terrestrial 192 m2 yard geofence) plus a 24 m2 "
            "pressurized fabrication and maintenance workshop bay (fab-schedule.json) = 144 m2."
        ),
        crew_envelope_note=(
            "Declared Martian subsurface crew hours combining 2.171429 h/day teleoperated/supervised "
            "fleet and walkdown baseline plus 5.75 h/day pressurized workshop schedule from "
            "fab-schedule.json (2.5 h/day fabrication_bay_time + 3.25 h/day equipment_maintenance "
            "including 0.75 h/day WO-DUST-001 fine-dust filter/seal/battery pre-heat check) "
            "= 7.921429 h/day."
        ),
    ),
    "earth-underwater": SiteEnvelopeSpec(
        site_id="earth-underwater",
        applicability="limited_envelope",
        has_earthmoving_fleet=False,
        fleet_elec_multiplier=Decimal("0"),
        yard_floor_area_m2=Decimal("0"),
        fleet_crew_included=False,
        robot_hours_per_day=Decimal("0.5"),
        robot_status="declared_assumption",
        robot_basis=(
            "Declared compact 1.0 g indoor pressurized subsea workshop material-handoff assist "
            "(0.5x terrestrial 60-min humanoid_tote_handoff_window = 0.5 h/day; no outdoor yard "
            "earthmoving operations; simulation_only=true, physical_operation_authorized=false)."
        ),
        robot_source_ref=(
            "examples/operations/synthetic-agriculture-support-tasks.json; "
            "examples/settlement-002/scenario.json"
        ),
        applicability_note=(
            "Limited compact indoor workshop and maintenance bay envelope only (pressurized subsea "
            "umbilical habitat, 1.0 g): no earthmoving excavation machinery or 192 m2 outdoor yard "
            "(WO-OCE-001 excluded). Schedules 7 cross-zone fabrication and maintenance slots in "
            "fab-schedule.json (4.25 crew h/day, 4.9 kWh/day, 18 m2 enclosed bay) serving "
            "life-support, robotics-bay, drone-ops (interior/tethered mounts), and farm."
        ),
        elec_envelope_note=(
            "Declared compact subsea indoor workshop electrical load from fab-schedule.json "
            "(4.9 kWh/day across 7 cross-zone work orders: 3.6 kWh/day fabrication_bay_time + "
            "1.3 kWh/day equipment_maintenance; no heavy OCE-CTL-01 traction charging)."
        ),
        floor_envelope_note=(
            "Declared compact pressurized subsea indoor workshop and maintenance bay floor area "
            "from fab-schedule.json (18 m2; no terrestrial 192 m2 earthmoving yard)."
        ),
        crew_envelope_note=(
            "Declared compact subsea indoor workshop technician hours from fab-schedule.json "
            "(4.25 h/day across 7 cross-zone work orders: 2.5 h/day fabrication_bay_time + "
            "1.75 h/day equipment_maintenance; no earthmoving loader operator hours)."
        ),
    ),
    "orbital-station": SiteEnvelopeSpec(
        site_id="orbital-station",
        applicability="limited_envelope",
        has_earthmoving_fleet=False,
        fleet_elec_multiplier=Decimal("0"),
        yard_floor_area_m2=Decimal("0"),
        fleet_crew_included=False,
        robot_hours_per_day=Decimal("0.0"),
        robot_status="declared_assumption",
        robot_basis=(
            "Declared 0.0 h/day bipedal humanoid tote-handoff demand on ISS-like orbital-station "
            "(0.0 g microgravity): terrestrial walking humanoid-concept windows in "
            "synthetic-agriculture-support-tasks.json do not apply in microgravity, and free-flying "
            "orbital manipulators are outside OCE scope."
        ),
        robot_source_ref=(
            "examples/operations/synthetic-agriculture-support-tasks.json; "
            "examples/settlement-002/scenario.json"
        ),
        applicability_note=(
            "Limited compact microgravity (0.0 g) enclosed workshop rack and glovebox maintenance "
            "bay only: no earthmoving excavation machinery or yard (WO-OCE-001 excluded) and no "
            "open terrestrial welding. Schedules 7 power-limited (0.75x) cross-zone slots in "
            "fab-schedule.json (4.25 crew h/day, 3.675 kWh/day, 12 m2 rack footprint) covering "
            "life-support, robotics-bay, interior free-flyer drone-ops mounts, and farm."
        ),
        elec_envelope_note=(
            "Declared power-limited microgravity enclosed workshop rack electrical load from "
            "fab-schedule.json (3.675 kWh/day across 7 cross-zone work orders at 0.75x station "
            "power: 2.7 kWh/day fabrication_bay_time + 0.975 kWh/day equipment_maintenance; "
            "no heavy earthmoving charging)."
        ),
        floor_envelope_note=(
            "Declared compact ISS-style enclosed maintenance and fabrication rack footprint from "
            "fab-schedule.json (12 m2; no earthmoving yard)."
        ),
        crew_envelope_note=(
            "Declared microgravity enclosed workshop rack technician hours from fab-schedule.json "
            "(4.25 h/day across 7 cross-zone work orders: 2.5 h/day fabrication_bay_time + "
            "1.75 h/day equipment_maintenance; no earthmoving operator hours)."
        ),
    ),
    "sky-island": SiteEnvelopeSpec(
        site_id="sky-island",
        applicability="limited_envelope",
        has_earthmoving_fleet=False,
        fleet_elec_multiplier=Decimal("0"),
        yard_floor_area_m2=Decimal("0"),
        fleet_crew_included=False,
        robot_hours_per_day=Decimal("0.5"),
        robot_status="declared_assumption",
        robot_basis=(
            "Declared compact 1.0 g high-altitude indoor deck workshop material-handoff assist "
            "(0.5x terrestrial 60-min humanoid_tote_handoff_window = 0.5 h/day; no outdoor heavy "
            "earthmoving operations; simulation_only=true, physical_operation_authorized=false)."
        ),
        robot_source_ref=(
            "examples/operations/synthetic-agriculture-support-tasks.json; "
            "examples/settlement-002/scenario.json"
        ),
        applicability_note=(
            "Limited compact lightweight high-altitude indoor deck workshop and maintenance bay "
            "only (1.0 g, intermittent wind power): no earthmoving excavation machinery or yard "
            "(WO-OCE-001 excluded). Schedules 7 lightweight (0.8x power) cross-zone slots in "
            "fab-schedule.json (4.25 crew h/day, 3.92 kWh/day, 16 m2 deck bay) serving "
            "life-support, robotics-bay, drone-ops, and farm."
        ),
        elec_envelope_note=(
            "Declared wind-intermittent lightweight indoor workshop electrical load from "
            "fab-schedule.json (3.92 kWh/day across 7 cross-zone work orders at 0.8x station "
            "power: 2.88 kWh/day fabrication_bay_time + 1.04 kWh/day equipment_maintenance; "
            "no heavy earthmoving charging)."
        ),
        floor_envelope_note=(
            "Declared compact lightweight high-altitude indoor deck workshop bay floor area "
            "from fab-schedule.json (16 m2; no heavy earthmoving yard)."
        ),
        crew_envelope_note=(
            "Declared compact high-altitude indoor workshop technician hours from fab-schedule.json "
            "(4.25 h/day across 7 cross-zone work orders: 2.5 h/day fabrication_bay_time + "
            "1.75 h/day equipment_maintenance; no earthmoving operator hours)."
        ),
    ),
    "satellite-platform": SiteEnvelopeSpec(
        site_id="satellite-platform",
        applicability="not_applicable",
        has_earthmoving_fleet=False,
        fleet_elec_multiplier=Decimal("0"),
        yard_floor_area_m2=Decimal("0"),
        fleet_crew_included=False,
        robot_hours_per_day=Decimal("0.0"),
        robot_status="declared_assumption",
        robot_basis=(
            "Uncrewed/periodically tended microgravity satellite platform: fabrication-yard is "
            "not_applicable; 0 h/day local humanoid-concept handoff demand (orbital servicing "
            "spacecraft robotics are outside OCE scope)."
        ),
        robot_source_ref="examples/settlement-002/fab-schedule.json; examples/settlement-002/scenario.json",
        applicability_note=(
            "Not applicable: uncrewed/periodically tended microgravity satellite platform hosts "
            "neither local heavy construction machinery nor a crewed fabrication/maintenance bay "
            "(0 scheduled slots in fab-schedule.json; 0.0 local electricity, floor area, crew, "
            "and robot demand; unmodeled resources remain not_assessed)."
        ),
        elec_envelope_note=(
            "Uncrewed satellite platform: fabrication-yard is not_applicable with 0 local "
            "machinery or workshop electrical demand (0 kWh/day; 0 scheduled slots in fab-schedule.json)."
        ),
        floor_envelope_note=(
            "Uncrewed satellite platform: fabrication-yard is not_applicable with 0 local "
            "yard or crewed workshop bay floor area (0 m2 in fab-schedule.json)."
        ),
        crew_envelope_note=(
            "Uncrewed satellite platform: fabrication-yard is not_applicable with 0 local "
            "workshop technician or equipment operator hours (0 h/day in fab-schedule.json)."
        ),
    ),
}


def _validate_resource_list_v2(
    resources: Any,
    canonical_resources: list[str],
    prefix: str,
) -> list[str]:
    errors: list[str] = []
    canonical_set = set(canonical_resources)
    seen_resources: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    if not isinstance(resources, list):
        return [f"{prefix} must be a list"]

    for idx, entry in enumerate(resources):
        ep = f"{prefix}[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{ep} must be an object")
            continue
        ekeys = set(entry.keys())
        emissing = sorted(REQUIRED_RESOURCE_KEYS - ekeys)
        eextra = sorted(ekeys - REQUIRED_RESOURCE_KEYS)
        if emissing:
            errors.append(f"{ep} missing keys: {', '.join(emissing)}")
        if eextra:
            errors.append(f"{ep} unexpected keys: {', '.join(eextra)}")

        res = entry.get("resource")
        if res not in canonical_set:
            errors.append(f"{ep}.resource {res!r} is not in scenario.resources")
        else:
            seen_resources.add(res)

        direction = entry.get("direction")
        if direction not in VALID_RESOURCE_DIRECTIONS:
            errors.append(f"{ep}.direction must be 'demand' or 'supply'")
        elif res in canonical_set:
            pair = (res, direction)
            if pair in seen_pairs:
                errors.append(f"{ep} duplicates resource+direction {pair}")
            seen_pairs.add(pair)

        status = entry.get("status")
        value = entry.get("value")
        if status not in VALID_RESOURCE_STATUSES:
            errors.append(f"{ep}.status must be one of {sorted(VALID_RESOURCE_STATUSES)}")
        elif status == "not_assessed":
            if value is not None:
                errors.append(f"{ep}.value must be null when status is 'not_assessed'")
        else:
            if value is None or not _is_valid_non_negative_number(value):
                errors.append(f"{ep}.value must be a finite non-negative number when status is {status!r}")

        if not _is_non_empty_str(entry.get("basis")):
            errors.append(f"{ep}.basis must be a non-empty string")
        if not _is_non_empty_str(entry.get("source_ref")):
            errors.append(f"{ep}.source_ref must be a non-empty string")

    missing = [r for r in canonical_resources if r not in seen_resources]
    if missing:
        errors.append(
            f"{prefix} must cover all {len(canonical_resources)} canonical resources; "
            f"missing: {', '.join(missing)}"
        )
    return errors


def validate_settlement_contribution_v2(
    obj: Any,
    scenario: dict[str, Any],
    expected_scenario_sha256: str,
) -> list[str]:
    """Validate a settlement-contribution/2 object strictly against settlement-scenario/2."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["contribution root must be a JSON object"]
    try:
        reject_private_location_data(obj, "settlementContributionV2")
    except ConfigError as exc:
        errors.append(str(exc))

    keys = set(obj.keys())
    missing = sorted(REQUIRED_CONTRIBUTION_V2_KEYS - keys)
    extra = sorted(keys - REQUIRED_CONTRIBUTION_V2_KEYS)
    if missing:
        errors.append(f"missing required top-level keys: {', '.join(missing)}")
    if extra:
        errors.append(f"unexpected top-level keys: {', '.join(extra)}")

    if obj.get("schema") != CONTRIBUTION_V2_SCHEMA:
        errors.append(f"schema must be {CONTRIBUTION_V2_SCHEMA!r}, got {obj.get('schema')!r}")
    if obj.get("scenario_id") != scenario["scenario_id"]:
        errors.append(f"scenario_id must be {scenario['scenario_id']!r}, got {obj.get('scenario_id')!r}")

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
        errors.append(
            f"repo {repo!r} is not listed under zone {zone_id!r} "
            f"(expected one of {sorted(zone_map[zone_id])})"
        )

    if not _is_non_empty_str(obj.get("generated_by")):
        errors.append("generated_by must be a non-empty string")

    expected_site_ids = sorted(s["site_id"] for s in scenario["sites"])
    expected_site_set = set(expected_site_ids)
    canonical_resources = list(scenario["resources"])
    site_profiles = obj.get("site_profiles")
    seen_sites: set[str] = set()
    if not isinstance(site_profiles, list):
        errors.append("site_profiles must be a list")
    else:
        ordered_ids: list[str] = []
        for idx, sp in enumerate(site_profiles):
            sp_prefix = f"site_profiles[{idx}]"
            if not isinstance(sp, dict):
                errors.append(f"{sp_prefix} must be an object")
                continue
            sp_keys = set(sp.keys())
            smissing = sorted(REQUIRED_SITE_PROFILE_KEYS - sp_keys)
            sextra = sorted(sp_keys - REQUIRED_SITE_PROFILE_KEYS)
            if smissing:
                errors.append(f"{sp_prefix} missing keys: {', '.join(smissing)}")
            if sextra:
                errors.append(f"{sp_prefix} unexpected keys: {', '.join(sextra)}")

            sid = sp.get("site_id")
            if sid not in expected_site_set:
                errors.append(f"{sp_prefix}.site_id {sid!r} is not declared in scenario.sites")
            elif sid in seen_sites:
                errors.append(f"{sp_prefix} duplicates site_id {sid!r}")
            else:
                seen_sites.add(sid)
                ordered_ids.append(sid)

            if sp.get("applicability") not in VALID_APPLICABILITIES:
                errors.append(
                    f"{sp_prefix}.applicability must be one of {sorted(VALID_APPLICABILITIES)}"
                )
            if not _is_non_empty_str(sp.get("applicability_note")):
                errors.append(f"{sp_prefix}.applicability_note must be a non-empty string")

            errors.extend(
                _validate_resource_list_v2(
                    sp.get("resources"),
                    canonical_resources,
                    f"{sp_prefix}.resources",
                )
            )
        missing_sites = [s for s in expected_site_ids if s not in seen_sites]
        if missing_sites:
            errors.append(
                f"site_profiles must cover all {len(expected_site_ids)} scenario sites; "
                f"missing: {', '.join(missing_sites)}"
            )
        elif ordered_ids != sorted(ordered_ids):
            errors.append("site_profiles must be sorted by site_id")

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


def _build_site_profile(
    spec: SiteEnvelopeSpec,
    site_sched: dict[str, Any],
    *,
    base_fleet_elec_kwh: Decimal,
    base_fleet_crew_h: Decimal,
    maint_interval_count: int,
    bom_item_count: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build one site_profile entry and its decomposition record for the rollup."""
    totals = site_sched["totals"]
    ws_elec = _to_decimal(totals["workshop_electricity_kwh_per_day"])
    ws_area = _to_decimal(totals["bay_floor_area_m2"])
    ws_crew = _to_decimal(totals["workshop_crew_hours_per_day"])

    fleet_elec = base_fleet_elec_kwh * spec.fleet_elec_multiplier if spec.has_earthmoving_fleet else Decimal(0)
    total_elec = fleet_elec + ws_elec

    fleet_area = spec.yard_floor_area_m2 if spec.has_earthmoving_fleet else Decimal(0)
    total_area = fleet_area + ws_area

    fleet_crew = base_fleet_crew_h if spec.fleet_crew_included else Decimal(0)
    total_crew = fleet_crew + ws_crew

    is_na = spec.applicability == "not_applicable"
    elec_src = (
        "examples/settlement-002/fab-schedule.json; examples/settlement-002/scenario.json"
        if is_na
        else (
            "examples/operations/synthetic-operating-handoff.json; examples/settlement-002/fab-schedule.json"
            if spec.has_earthmoving_fleet
            else "examples/settlement-002/fab-schedule.json"
        )
    )
    area_src = (
        "examples/settlement-002/fab-schedule.json; examples/settlement-002/scenario.json"
        if is_na
        else (
            "examples/missions/synthetic-yard.json; examples/settlement-002/fab-schedule.json"
            if spec.has_earthmoving_fleet
            else "examples/settlement-002/fab-schedule.json"
        )
    )
    crew_src = (
        "examples/settlement-002/fab-schedule.json; examples/settlement-002/scenario.json"
        if is_na
        else (
            "examples/operations/synthetic-operating-handoff.json; "
            "examples/operations/synthetic-agriculture-support-tasks.json; "
            "examples/settlement-002/fab-schedule.json"
            if spec.fleet_crew_included
            else "examples/settlement-002/fab-schedule.json"
        )
    )

    na_prefix = (
        "Uncrewed satellite-platform is not_applicable for local fabrication-yard operations; "
        if is_na
        else ""
    )

    resources = [
        {
            "resource": "electricity_kwh_per_day",
            "direction": "demand",
            "value": _decimal_to_float(total_elec),
            "status": "declared_assumption",
            "basis": spec.elec_envelope_note,
            "source_ref": elec_src,
        },
        {
            "resource": "water_l_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                f"{na_prefix}OCE recurring operating-handoff and fab-schedule.json do not model "
                "daily yard or workshop water consumption (dry/minimum-quantity bench assumptions; "
                "seasonal hydrogen-electrolyzer sensitivity is not an active daily allocation); not imputed."
            ),
            "source_ref": "examples/operations/synthetic-operating-handoff.json; examples/settlement-002/fab-schedule.json",
        },
        {
            "resource": "floor_area_m2",
            "direction": "demand",
            "value": _decimal_to_float(total_area),
            "status": "declared_assumption",
            "basis": spec.floor_envelope_note,
            "source_ref": area_src,
        },
        {
            "resource": "crew_hours_per_day",
            "direction": "demand",
            "value": _decimal_to_float(total_crew),
            "status": "declared_assumption",
            "basis": spec.crew_envelope_note,
            "source_ref": crew_src,
        },
        {
            "resource": "robot_hours_per_day",
            "direction": "demand",
            "value": _decimal_to_float(spec.robot_hours_per_day),
            "status": spec.robot_status,
            "basis": spec.robot_basis,
            "source_ref": spec.robot_source_ref,
        },
        {
            "resource": "drone_flight_minutes_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                f"{na_prefix}OCE fabricates drone mount/airframe spares (WO-DRN-001/WO-DRN-002 in "
                "fab-schedule.json) and compares BUNKER-01 work-package graphs, but does not model "
                "daily aerial drone flight minutes; flight budgets remain in drone-ops."
            ),
            "source_ref": "docs/bunker-planning.md; examples/settlement-002/fab-schedule.json",
        },
        {
            "resource": "oxygen_kg_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                f"{na_prefix}OCE models non-habitable construction equipment, utility enclosures, "
                "and workshop benches only (nonHabitable=true, BG-015 UNRESOLVED) and models no "
                "crew metabolic O2 demand or atmosphere revitalization."
            ),
            "source_ref": "projects/bunker01/construction/quality-gates.csv",
        },
        {
            "resource": "consumables_kg_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                f"{na_prefix}Concept BOM ({bom_item_count} items, mixed units), proposed "
                f"service-intervals.json ({maint_interval_count} intervals), and fab-schedule.json "
                "track slot hours without daily feedstock or spare replacement mass rates; daily "
                "consumable mass is never imputed."
            ),
            "source_ref": (
                "hardware/ctl01/bom/ctl01-bom.csv; maintenance/ctl01/service-intervals.json; "
                "examples/settlement-002/fab-schedule.json"
            ),
        },
        {
            "resource": "food_kcal_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                f"{na_prefix}OCE models no crew nutrition or agronomic food yield "
                "(agronomic_claim_allowed=false in agriculture-support, nonHabitable=true in BUNKER-01)."
            ),
            "source_ref": "examples/operations/synthetic-agriculture-support-tasks.json",
        },
    ]

    site_profile = {
        "site_id": spec.site_id,
        "applicability": spec.applicability,
        "applicability_note": spec.applicability_note,
        "resources": resources,
    }
    breakdown = {
        "site_id": spec.site_id,
        "applicability": spec.applicability,
        "workshop_mode": site_sched["workshop_mode"],
        "scheduled_work_orders": totals["scheduled_work_orders"],
        "fleet_electricity_kwh_per_day": _decimal_to_float(fleet_elec),
        "workshop_electricity_kwh_per_day": _decimal_to_float(ws_elec),
        "total_electricity_kwh_per_day": _decimal_to_float(total_elec),
        "yard_floor_area_m2": _decimal_to_float(fleet_area),
        "workshop_bay_floor_area_m2": _decimal_to_float(ws_area),
        "total_floor_area_m2": _decimal_to_float(total_area),
        "fleet_crew_hours_per_day": _decimal_to_float(fleet_crew),
        "workshop_crew_hours_per_day": _decimal_to_float(ws_crew),
        "total_crew_hours_per_day": _decimal_to_float(total_crew),
        "robot_hours_per_day": _decimal_to_float(spec.robot_hours_per_day),
        "robot_hours_status": spec.robot_status,
        "fabrication_bay_hours_per_day": totals["fabrication_bay_hours_per_day"],
        "equipment_maintenance_hours_per_day": totals["equipment_maintenance_hours_per_day"],
    }
    return site_profile, breakdown


def build_settlement_multisite(
    data_root: str | Path | None = None,
    *,
    scenario_path: str | Path | None = None,
    generated_by: str = GENERATED_BY_V2_COMMAND,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Build (rollup, fab_schedule, settlement-contribution/2) and validate strictly."""
    root = Path(data_root) if data_root is not None else default_data_root()
    scenario_file = (
        Path(scenario_path) if scenario_path is not None else root / "examples/settlement-002/scenario.json"
    )
    scenario, scenario_sha = load_settlement_scenario_v2(scenario_file)

    # Derive Earth baseline directly from settlement.py without duplicating arithmetic
    baseline_rollup = build_fabrication_yard_rollup(root)
    fleet = baseline_rollup["fleet_daily_demand"]
    base_elec = _to_decimal(fleet["electricity_kwh_per_day"]["value"])
    base_crew = _to_decimal(fleet["crew_hours_per_day"]["value"])
    base_area = _to_decimal(fleet["floor_area_m2"]["value"])
    base_robot = _to_decimal(fleet["robot_hours_per_day"]["value"])
    bunker_gates = baseline_rollup["bunker_construction_gates"]
    one_time = bunker_gates["one_time_construction_scope_excluded_from_daily"]
    maint = baseline_rollup["maintenance_and_bom_reference"]

    # Build and strictly validate the 7-site workshop schedule
    fab_schedule = build_fabrication_bay_schedule(root, scenario_path=scenario_file)
    sched_errors = validate_fabrication_bay_schedule(fab_schedule, scenario, scenario_sha)
    if sched_errors:
        raise ConfigError("built fabrication-bay schedule failed validation: " + "; ".join(sched_errors))
    fab_sched_bytes = canonical_json_bytes(fab_schedule)
    fab_sched_sha = sha256_bytes(fab_sched_bytes)

    sched_by_site = {item["site_id"]: item for item in fab_schedule["site_schedules"]}
    expected_sites = sorted(s["site_id"] for s in scenario["sites"])
    if set(expected_sites) != set(SITE_ENVELOPE_SPECS.keys()):
        raise ConfigError(
            "scenario.sites does not match configured 7-site envelopes: "
            f"expected {sorted(SITE_ENVELOPE_SPECS.keys())}, got {expected_sites}"
        )

    site_profiles: list[dict[str, Any]] = []
    site_breakdowns: list[dict[str, Any]] = []
    for site_id in expected_sites:
        sp, breakdown = _build_site_profile(
            SITE_ENVELOPE_SPECS[site_id],
            sched_by_site[site_id],
            base_fleet_elec_kwh=base_elec,
            base_fleet_crew_h=base_crew,
            maint_interval_count=maint["proposed_service_interval_count"],
            bom_item_count=maint["concept_bom_item_count"],
        )
        site_profiles.append(sp)
        site_breakdowns.append(breakdown)

    base_summary = fab_schedule["baseline_summary"]
    earth_breakdown = next(item for item in site_breakdowns if item["site_id"] == "earth-subsurface")

    contribution: dict[str, Any] = {
        "schema": CONTRIBUTION_V2_SCHEMA,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "repo": REPO_NAME,
        "zone_id": ZONE_ID,
        "synthetic": True,
        "site_profiles": site_profiles,
        "services": [
            {
                "service_id": "excavation_and_earthworks",
                "direction": "provides",
                "counterpart_zone": "life-support",
                "status": "planned",
                "description": (
                    f"Synthetic subsurface/site excavation, grading, trenching, and bulk earthmoving "
                    f"quantity/schedule modeling for Earth, Moon, and Mars subsurface profiles "
                    f"(BUNKER-01 {_format_num(one_time['geometric_excavation_m3'])} m3 terrestrial "
                    "reference excavation; inapplicable on underwater, orbital, sky-island, and "
                    "satellite sites; constructionAuthorized=false, constructionBlocked=true, "
                    "BG-001..015 UNRESOLVED; simulation only)."
                ),
            },
            {
                "service_id": "equipment_maintenance",
                "direction": "provides",
                "counterpart_zone": None,
                "status": "derived",
                "description": (
                    f"Proposed non-OEM inspection and repair planning across "
                    f"{maint['proposed_service_interval_count']} SVC-001..SVC-020 intervals, 8 "
                    "PR-001..PR-008 procedures, and scheduled daily BAY-MAINT-01 slots in "
                    f"examples/settlement-002/fab-schedule.json ({_format_num(base_summary['equipment_maintenance_hours_per_day'])} h/day "
                    "Earth baseline; 3.5 h/day Moon and 3.25 h/day Mars including dust-mitigation "
                    "WO-DUST-001; 1.75 h/day compact indoor bays; physical servicing unauthorized)."
                ),
            },
            {
                "service_id": "fabrication_bay_time",
                "direction": "provides",
                "counterpart_zone": None,
                "status": "derived",
                "description": (
                    "Deterministic daily BAY-FAB-01 workshop machining, fixture, and part-fabrication "
                    f"schedule emitted in examples/settlement-002/fab-schedule.json "
                    f"({_format_num(base_summary['fabrication_bay_hours_per_day'])} h/day across all 6 crewed sites) "
                    "explicitly allocating slots for humanoid robot wear parts/brackets (WO-ROB-001, "
                    "robotics-bay), drone airframe/mount spares (WO-DRN-001, drone-ops), hydroponic/"
                    "irrigation fixtures (WO-FRM-001, farm), and scrubber/pump brackets (WO-LS-001, "
                    "life-support); simulation only with fabricationRelease=false and "
                    "constructionAuthorized=false."
                ),
            },
            {
                "service_id": "power_and_water_utilities",
                "direction": "needs",
                "counterpart_zone": "life-support",
                "status": "derived",
                "description": (
                    f"Requires daily electrical bus supply across 6 crewed sites (Earth baseline "
                    f"{_format_num(earth_breakdown['total_electricity_kwh_per_day'])} kWh/day = "
                    f"{_format_num(_decimal_to_float(base_elec))} kWh/day derived OCE-CTL-01 charger "
                    f"input + {_format_num(base_summary['workshop_electricity_kwh_per_day'])} kWh/day "
                    "declared workshop schedule in fab-schedule.json; 18.01119 kWh/day Moon, "
                    "16.468571 kWh/day Mars, 3.675–4.9 kWh/day compact indoor bays; 0 kWh/day uncrewed "
                    "satellite-platform); daily water demand remains not_assessed."
                ),
            },
            {
                "service_id": "robot_labor",
                "direction": "needs",
                "counterpart_zone": "robotics-bay",
                "status": "derived",
                "description": (
                    f"Requires supervised digital humanoid robot assistance for tagged-tote material "
                    f"handoff ({_format_num(_decimal_to_float(base_robot))} h/day derived Earth window "
                    "in agriculture-support; 1.5 h/day Moon and 1.25 h/day Mars dust-lock envelopes; "
                    "0.5 h/day compact 1.0 g indoor bays; 0 h/day on 0.0 g orbital-station and uncrewed "
                    "satellite-platform) alongside conceptual RI-015/RI-019/RI-020 tasks "
                    "(BG-009, BG-010, BG-012 UNRESOLVED)."
                ),
            },
            {
                "service_id": "aerial_inspection",
                "direction": "needs",
                "counterpart_zone": "drone-ops",
                "status": "planned",
                "description": (
                    "Requires aerial optical and telemetry yard/site inspection and work-package "
                    "schedule comparison support coordinated via compare-bunker-schedule with drone-ops "
                    "(interior/pressurized inspection mounts on vacuum and microgravity sites); daily "
                    "drone flight minutes remain not_assessed."
                ),
            },
            {
                "service_id": "crew_training",
                "direction": "needs",
                "counterpart_zone": "training-center",
                "status": "planned",
                "description": (
                    "Requires interactive multi-site simulation training modules covering OCE-CTL-01 "
                    "manual/supervisory safety boundaries, BUNKER-01 human-gate reviews, workshop "
                    "lockout/fabrication procedures, and dust-mitigation maintenance."
                ),
            },
        ],
        "dependencies": [
            {
                "on_repo": "habitat-resource-sandbox",
                "reason": (
                    "Multi-site electrical bus supply coordination, utility reservoir interfaces, "
                    "scrubber/pump bracket workshop work orders (WO-LS-001, WO-LS-002), and "
                    "settlement-002 7-site balance reconciliation."
                ),
            },
            {
                "on_repo": "humanoid-robotics",
                "reason": (
                    "Supervised humanoid-concept labor interfaces (RI-015, RI-019, RI-020; "
                    "humanoid_tote_handoff_window) and scheduled fabrication-bay wear-part/bracket "
                    "work orders (WO-ROB-001, WO-ROB-002)."
                ),
            },
            {
                "on_repo": "follow-me-drone-agent",
                "reason": (
                    "Autonomous perimeter/yard aerial optical inspection support and scheduled "
                    "fabrication-bay drone airframe/mount spare work orders (WO-DRN-001, WO-DRN-002)."
                ),
            },
            {
                "on_repo": "aerial-workload-study",
                "reason": (
                    "BUNKER-01 work-package dependency graph comparison (compare-bunker-schedule) "
                    "and aerial survey dispatch coordination."
                ),
            },
            {
                "on_repo": "rural-florida-agriculture",
                "reason": (
                    "Shared oce-role-class/1 vocabulary alignment (tracked-concept, humanoid-concept), "
                    "synthetic agriculture-support staging cycles, and scheduled hydroponic/irrigation "
                    "fixture work orders (WO-FRM-001) without joining farm energy ledgers."
                ),
            },
            {
                "on_repo": "uniStemCourseSimulators",
                "reason": (
                    "Interactive operator simulation lessons for multi-site construction safety "
                    "boundaries, robotics interfaces, workshop fabrication, and maintenance procedures."
                ),
            },
        ],
        "gates": [
            "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
            "Sustainability remains not_assessed across all 7 modeled sites and work packages.",
            "SIMULATION ONLY: physical_operation_authorized=false, physicalValidationPerformed=false, fabricationRelease=false; no physical, habitation, agronomic, or construction readiness claimed.",
            "One-time BUNKER-01 construction energy (246 kWh modeled subtotal; 14 work packages and BF-006 remain null/UNKNOWN) is strictly excluded from recurring daily operating and workshop demand.",
            "Integrated deep-space-ship remains deferred in settlement-002 scenario metadata pending the five physical ledgers in examples/spaceship-concept-boundary.json.",
            "Owner review and approval of synthetic settlement-002 multi-site contribution and fabrication-bay work-order schedule pending (AI-assisted personal hobby/learning prototype; not owner-supplied requirements).",
        ],
        "generated_by": generated_by,
    }

    contrib_errors = validate_settlement_contribution_v2(contribution, scenario, scenario_sha)
    if contrib_errors:
        raise ConfigError(
            "built settlement-002 contribution failed validation: " + "; ".join(contrib_errors)
        )

    contrib_bytes = canonical_json_bytes(contribution)
    contrib_sha = sha256_bytes(contrib_bytes)

    rollup: dict[str, Any] = {
        "schema": MULTISITE_ROLLUP_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "repo": REPO_NAME,
        "zone_id": ZONE_ID,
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
        "site_count": len(site_profiles),
        "deferred_sites": scenario["deferred_sites"],
        "earth_derived_baseline_from_settlement_001": {
            "electricity_kwh_per_day": _decimal_to_float(base_elec),
            "floor_area_m2": _decimal_to_float(base_area),
            "crew_hours_per_day": _decimal_to_float(base_crew),
            "robot_hours_per_day": _decimal_to_float(base_robot),
            "workshop_integration_mode": "integrated_with_explicit_baseline_and_fab_schedule_decomposition",
        },
        "site_breakdowns": site_breakdowns,
        "bunker_construction_gates": bunker_gates,
        "agriculture_support_link": baseline_rollup["agriculture_support_link"],
        "fab_schedule_pin": {
            "schema": FAB_SCHEDULE_SCHEMA,
            "canonical_path": "examples/settlement-002/fab-schedule.json",
            "bytes": len(fab_sched_bytes),
            "sha256": fab_sched_sha,
            "requesting_client_zones": list(REQUESTING_CLIENT_ZONES),
        },
        "contribution_pin": {
            "schema": CONTRIBUTION_V2_SCHEMA,
            "canonical_path": "examples/settlement-002/contribution.json",
            "bytes": len(contrib_bytes),
            "sha256": contrib_sha,
        },
        "notice": (
            "SIMULATION ONLY — AI-assisted personal hobby/learning settlement-002 multi-site "
            "fabrication-yard rollup. BG-001..015 remain UNRESOLVED (fabricationRelease=false, "
            "constructionAuthorized=false, constructionBlocked=true, nonHabitable=true), "
            "sustainability remains not_assessed, and deep-space-ship remains deferred."
        ),
    }
    reject_private_location_data(rollup, "settlementMultisiteRollup")
    return rollup, fab_schedule, contribution


def write_settlement_contribution_v2(contribution: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF settlement-contribution/2 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(contribution)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_settlement_multisite_outputs(
    rollup: dict[str, Any],
    fab_schedule: dict[str, Any],
    contribution: dict[str, Any],
    output_dir: str | Path,
) -> tuple[Path, Path, Path]:
    """Write canonical result.json, fab-schedule.json, and contribution.json into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    fab_path = destination / "fab-schedule.json"
    contrib_path = destination / "contribution.json"
    for path in (result_path, fab_path, contrib_path):
        _check_safe_output_path(path)
    result_path.write_bytes(canonical_json_bytes(rollup))
    fab_path.write_bytes(canonical_json_bytes(fab_schedule))
    contrib_path.write_bytes(canonical_json_bytes(contribution))
    return result_path, fab_path, contrib_path


__all__ = [
    "CONTRIBUTION_V2_SCHEMA",
    "EXPECTED_SITE_IDS",
    "GENERATED_BY_V2_COMMAND",
    "MULTISITE_ROLLUP_SCHEMA",
    "PINNED_SCENARIO_V2_BYTES",
    "PINNED_SCENARIO_V2_SHA256",
    "REQUIRED_CONTRIBUTION_V2_KEYS",
    "REQUIRED_SITE_PROFILE_KEYS",
    "SCENARIO_V2_ID",
    "SCENARIO_V2_SCHEMA",
    "SITE_ENVELOPE_SPECS",
    "SiteEnvelopeSpec",
    "build_settlement_multisite",
    "canonical_json_bytes",
    "canonical_json_text",
    "load_settlement_scenario_v2",
    "validate_settlement_contribution_v2",
    "validate_settlement_scenario_v2",
    "write_fabrication_bay_schedule",
    "write_settlement_contribution_v2",
    "write_settlement_multisite_outputs",
]

# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-004 CAP-INC workshop fabrication plan and operations-contribution/2 emitter.

AI-assisted personal hobby and learning module coupling ``open-construction-equipment``'s
multi-site ``fabrication_bay`` weekly schedule (``examples/settlement-002/fab-schedule.json``)
plus a compact ``deep-space-ship`` onboard zero-g workshop allowance (``14 h/wk``, ``R0``
``declared_assumption``, strictly enclosed additive printing + small bench maintenance, NO
heavy welding or earthmoving) against:

- ``humanoid-robotics`` ``CAP-INC-01..06`` one-time fabrication build batches (``373 h``
  across 7 active sites: ``57 h`` x 6 enclosed sites + ``31 h`` rural Florida; ``185 h``
  ``additive_fabrication`` + ``188 h`` ``machining_welding``),
- ``open-perfusion-rig`` ``syringe_carriage`` recurring additive print slot (``0.82 h/wk``
  across 6 enclosed sites; ``R2`` slicer estimate, ``measured: false``,
  ``sterile_fluid_path: false``), and
- ``follow-me-drone-agent`` unprinted ``R2`` printable bench/mount spares
  (``drone_airframe_and_mount_spares`` / ``WO-DRN-001`` slots on atmospheric sites;
  ``measured: false``, none is a flight part).

All OCE hardware, attachments, workshop schedules, and ``CAP-INC`` build queues remain
strictly ``R0`` concept only: ``BG-001..015`` remain UNRESOLVED, lifecycle gates
``G0-G7`` remain ``not_met``, ``sustainability`` remains ``not_assessed``,
``simulation_only=true``, ``fabricationRelease=false``, ``constructionAuthorized=false``,
``constructionBlocked=true``, ``nonHabitable=true``, ``physical_operation_authorized=false``,
``physicalValidationPerformed=false``, ``physical_flight_ready=false``, and
``habitability_assessed=false``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from typing import Any

from .bunker import gate_evidence_ledger_export, load_bunker_registers
from .config import ConfigError
from .geohazard_rural import reject_private_location_data
from .settlement import REPO_NAME, ZONE_ID, _check_safe_output_path
from .settlement_003 import (
    CONSTRUCTION_EQUIPMENT_SKILLS,
    EARTH_OPERATIONAL_SITES,
    EXPECTED_FAB_SCHEDULE_ACTIVE_SITES,
    FABRICATION_BAY_SKILLS,
)
from .settlement_004_contract import (
    CONTRIBUTION_SCHEMA,
    OperationsError,
    SCENARIO_ID,
    SCENARIO_SCHEMA,
    canonical_json,
    canonical_json_bytes,
    canonicalize_contribution,
    fmt_decimal,
    load_scenario,
    load_strict_json,
    parse_nonneg_decimal_str,
    sha256_bytes,
    validate_contribution,
)

CAP_INC_FAB_PLAN_SCHEMA = "open-construction-equipment/cap-inc-fab-plan/1"
SCHEMA_VERSION = "1.0.0"

PINNED_SCENARIO_V4_BYTES = 12094
PINNED_SCENARIO_V4_SHA256 = "a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b"
PINNED_VENDORED_CONTRACT_V4_BYTES = 47100
PINNED_VENDORED_CONTRACT_V4_SHA256 = "79caca0e4e5c874382bf08ba822a8ce6b73cd934e2cd99ef1244705afa416a47"

# Read-only cross-repo provenance pins (used offline without requiring sibling repos at runtime).
PINNED_HUMANOID_ROADMAP_BYTES = 51697
PINNED_HUMANOID_ROADMAP_SHA256 = "ab1434ba09064fe0dbc0df20cedf1034f9dba9afd232d2c0e269aa2d592ebae4"
PINNED_PERFUSION_READINESS_BYTES = 7794
PINNED_PERFUSION_READINESS_SHA256 = "a7aae3b981f4343a4d91de17ac8d7d89cd07b59a97e3435ec382da29bf3b87c8"
PINNED_DRONE_PARTS_BYTES = 4409
PINNED_DRONE_PARTS_SHA256 = "b21e22946ade025b175d25510afa822926a7eb1c53633874085e8907312657bb"
PINNED_DRONE_READINESS_BYTES = 17884
PINNED_DRONE_READINESS_SHA256 = "a2236f6a29098979b5ff26821ad4c0e4786116e09ecec57a19e41122d44460de"

CAP_INC_FAB_PLAN_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment cap-inc-fab-plan "
    "--scenario examples/settlement-004/scenario.json "
    "--out examples/settlement-004/cap-inc-fab-plan.json"
)
SETTLEMENT_004_CONTRIBUTION_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-004 "
    "--scenario examples/settlement-004/scenario.json "
    "--out examples/settlement-004/operations-contribution.json"
)

ENCLOSED_SITES: tuple[str, ...] = (
    "earth-subsurface",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "sky-island",
)
SEVEN_ACTIVE_WORKSHOP_SITES: tuple[str, ...] = (
    "earth-subsurface",
    "earth-surface-rural-florida",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "sky-island",
)
ATMOSPHERIC_DRONE_SITES: tuple[str, ...] = (
    "earth-subsurface",
    "earth-surface-rural-florida",
    "sky-island",
)

DEEP_SPACE_WORKSHOP_SKILLS: tuple[str, ...] = (
    "additive_fabrication",
    "machine_maintenance",
)
DEEP_SPACE_EXCLUDED_SKILLS: tuple[str, ...] = (
    "earthmoving_bulk",
    "grading",
    "lifting_heavy",
    "machining_welding",
    "material_transport",
    "trenching",
)
DEEP_SPACE_WORKSHOP_WEEKLY_HOURS = Decimal("14")
DEEP_SPACE_ADDITIVE_SLOT_WEEKLY_HOURS = Decimal("10.5")
DEEP_SPACE_BENCH_MAINT_SLOT_WEEKLY_HOURS = Decimal("3.5")
DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS = Decimal("2")

SLOT_CATEGORY_TO_WORK_ORDER: dict[str, str] = {
    "scrubber_and_pump_brackets": "WO-LS-001",
    "humanoid_wear_parts_and_brackets": "WO-ROB-001",
    "drone_airframe_and_mount_spares": "WO-DRN-001",
    "hydroponic_and_irrigation_fixtures": "WO-FRM-001",
    "none_software_boundary": "NONE-SOFTWARE",
}
DEDICATED_FAB_WORK_ORDERS: tuple[str, ...] = (
    "WO-DRN-001",
    "WO-FRM-001",
    "WO-LS-001",
    "WO-ROB-001",
)


@dataclass(frozen=True)
class CapIncPartSpec:
    part_id: str
    description: str
    process: str
    oce_slot_category: str
    hours_per_unit: Decimal
    units_per_site: int
    hours_per_site: Decimal


@dataclass(frozen=True)
class CapIncSpec:
    increment_id: str
    rank: int
    title: str
    target_skills: tuple[str, ...]
    site_ids: tuple[str, ...]
    sterile_fluid_path: bool
    parts: tuple[CapIncPartSpec, ...]


@dataclass(frozen=True)
class DronePrintablePartSpec:
    part_id: str
    file: str
    title: str
    gate: str
    material: str
    estimated_seconds: int
    estimated_minutes: Decimal
    estimated_grams: Decimal
    status: str


CAP_INC_SPECS: tuple[CapIncSpec, ...] = (
    CapIncSpec(
        increment_id="CAP-INC-01",
        rank=1,
        title="Optical, microscope, and sensor alignment & calibration probe end-effector",
        target_skills=("instrument_operation",),
        site_ids=SEVEN_ACTIVE_WORKSHOP_SITES,
        sterile_fluid_path=False,
        parts=(
            CapIncPartSpec(
                part_id="CAP01-PART-01",
                description="Quick-change wrist kinematic mount and datum-alignment collar for diagnostic and calibration probes",
                process="machining_welding",
                oce_slot_category="humanoid_wear_parts_and_brackets",
                hours_per_unit=Decimal("3"),
                units_per_site=2,
                hours_per_site=Decimal("6"),
            ),
            CapIncPartSpec(
                part_id="CAP01-PART-02",
                description="Optical microscope stage-indexing cradle and brightfield cassette registration jig",
                process="additive_fabrication",
                oce_slot_category="humanoid_wear_parts_and_brackets",
                hours_per_unit=Decimal("2.5"),
                units_per_site=2,
                hours_per_site=Decimal("5"),
            ),
            CapIncPartSpec(
                part_id="CAP01-PART-03",
                description="Atmosphere leak-detector wand, thermal probe, and preflight airframe sensor calibration dock shroud",
                process="additive_fabrication",
                oce_slot_category="drone_airframe_and_mount_spares",
                hours_per_unit=Decimal("1.5"),
                units_per_site=2,
                hours_per_site=Decimal("3"),
            ),
        ),
    ),
    CapIncSpec(
        increment_id="CAP-INC-02",
        rank=2,
        title="Closed inert-pipette dosing manifold & peristaltic coupler end-effector",
        target_skills=("liquid_handling",),
        site_ids=ENCLOSED_SITES,
        sterile_fluid_path=False,
        parts=(
            CapIncPartSpec(
                part_id="CAP02-PART-01",
                description="Machined peristaltic pump-head coupler block and dripless quick-disconnect manifold receiver",
                process="machining_welding",
                oce_slot_category="scrubber_and_pump_brackets",
                hours_per_unit=Decimal("3.5"),
                units_per_site=2,
                hours_per_site=Decimal("7"),
            ),
            CapIncPartSpec(
                part_id="CAP02-PART-02",
                description="Closed inert-fluid dosing manifold carriage and motorized pipette/syringe actuator housing",
                process="additive_fabrication",
                oce_slot_category="humanoid_wear_parts_and_brackets",
                hours_per_unit=Decimal("2.5"),
                units_per_site=2,
                hours_per_site=Decimal("5"),
            ),
            CapIncPartSpec(
                part_id="CAP02-PART-03",
                description="Spill-containment drip tray, tubing strain-relief clips, and calibration-beaker bench nest",
                process="additive_fabrication",
                oce_slot_category="humanoid_wear_parts_and_brackets",
                hours_per_unit=Decimal("1"),
                units_per_site=2,
                hours_per_site=Decimal("2"),
            ),
        ),
    ),
    CapIncSpec(
        increment_id="CAP-INC-03",
        rank=3,
        title="Compliant soft-grip crop harvesting & CEA tray-tending end-effector",
        target_skills=("planting_harvesting",),
        site_ids=SEVEN_ACTIVE_WORKSHOP_SITES,
        sterile_fluid_path=False,
        parts=(
            CapIncPartSpec(
                part_id="CAP03-PART-01",
                description="Compliant soft-jaw elastomer finger molds and replaceable crop-harvesting gripper contact pads",
                process="additive_fabrication",
                oce_slot_category="humanoid_wear_parts_and_brackets",
                hours_per_unit=Decimal("1.5"),
                units_per_site=4,
                hours_per_site=Decimal("6"),
            ),
            CapIncPartSpec(
                part_id="CAP03-PART-02",
                description="Lightweight shear-blade wrist carrier and CEA grow-tray indexing rail guide",
                process="machining_welding",
                oce_slot_category="hydroponic_and_irrigation_fixtures",
                hours_per_unit=Decimal("2"),
                units_per_site=2,
                hours_per_site=Decimal("4"),
            ),
        ),
    ),
    CapIncSpec(
        increment_id="CAP-INC-04",
        rank=4,
        title="S2-to-S0 software-assisted mask-QC telemetry pre-screening boundary increment",
        target_skills=("data_review_evidence",),
        site_ids=ENCLOSED_SITES,
        sterile_fluid_path=False,
        parts=(
            CapIncPartSpec(
                part_id="CAP04-PART-01",
                description="No workshop hardware fabricated: deterministic software-assisted mask-QC and SHA-256 provenance pre-screening boundary (S2-to-S0 triage with mandatory human evidence sign-off)",
                process="software_only",
                oce_slot_category="none_software_boundary",
                hours_per_unit=Decimal("0"),
                units_per_site=0,
                hours_per_site=Decimal("0"),
            ),
        ),
    ),
    CapIncSpec(
        increment_id="CAP-INC-05",
        rank=5,
        title="Quick-disconnect emitter, valve, & irrigation-tubing servicing tool head",
        target_skills=("irrigation_maintenance",),
        site_ids=SEVEN_ACTIVE_WORKSHOP_SITES,
        sterile_fluid_path=False,
        parts=(
            CapIncPartSpec(
                part_id="CAP05-PART-01",
                description="Quick-disconnect drip-emitter wrench and irrigation valve-collar actuation tool head",
                process="machining_welding",
                oce_slot_category="hydroponic_and_irrigation_fixtures",
                hours_per_unit=Decimal("2"),
                units_per_site=2,
                hours_per_site=Decimal("4"),
            ),
            CapIncPartSpec(
                part_id="CAP05-PART-02",
                description="Irrigation tubing flush-coupler adapter and manifold line-retention clip kit",
                process="additive_fabrication",
                oce_slot_category="hydroponic_and_irrigation_fixtures",
                hours_per_unit=Decimal("1"),
                units_per_site=3,
                hours_per_site=Decimal("3"),
            ),
        ),
    ),
    CapIncSpec(
        increment_id="CAP-INC-06",
        rank=6,
        title="Positive-pressure sterile-glovebox docking cuff & sealed-sleeve interface",
        target_skills=("sterile_technique",),
        site_ids=ENCLOSED_SITES,
        sterile_fluid_path=False,
        parts=(
            CapIncPartSpec(
                part_id="CAP06-PART-01",
                description="Machined positive-pressure sterile-glovebox port docking ring and sealed flange clamp",
                process="machining_welding",
                oce_slot_category="scrubber_and_pump_brackets",
                hours_per_unit=Decimal("4"),
                units_per_site=2,
                hours_per_site=Decimal("8"),
            ),
            CapIncPartSpec(
                part_id="CAP06-PART-02",
                description="Sealed-sleeve wrist retention cuff and sterilization-indicator fixture collar",
                process="additive_fabrication",
                oce_slot_category="humanoid_wear_parts_and_brackets",
                hours_per_unit=Decimal("2"),
                units_per_site=2,
                hours_per_site=Decimal("4"),
            ),
        ),
    ),
)

# open-perfusion-rig syringe_carriage recurring print parameters (R2 slicer estimate).
PERFUSION_SYRINGE_CARRIAGE_SECONDS = 2952
PERFUSION_SYRINGE_CARRIAGE_MINUTES = Decimal("49.2")
PERFUSION_SYRINGE_CARRIAGE_GRAMS = Decimal("10.14")
PERFUSION_SYRINGE_CARRIAGE_HOURS_PER_WEEK = Decimal(PERFUSION_SYRINGE_CARRIAGE_SECONDS) / Decimal(3600)

# follow-me-drone-agent R2 unprinted bench/mount parts (cad/parts.json + fabrication/readiness.json).
DRONE_PRINTABLE_PART_SPECS: tuple[DronePrintablePartSpec, ...] = (
    DronePrintablePartSpec(
        part_id="flex_test_bars",
        file="cad/flex_test_bars.scad",
        title="Test bars for a break test",
        gate="Before any printed part is trusted",
        material="PLA",
        estimated_seconds=2402,
        estimated_minutes=Decimal("40.0"),
        estimated_grams=Decimal("7.47"),
        status="unprinted",
    ),
    DronePrintablePartSpec(
        part_id="fit_gauge",
        file="cad/fit_gauge.scad",
        title="Hole-size gauge for M2 to M4 screws",
        gate="Before the thrust stand and the tag case",
        material="PLA",
        estimated_seconds=2292,
        estimated_minutes=Decimal("38.2"),
        estimated_grams=Decimal("4.68"),
        status="unprinted",
    ),
    DronePrintablePartSpec(
        part_id="thrust_stand",
        file="cad/thrust_stand.scad",
        title="Thrust-stand jig",
        gate="Gate 4, the bench",
        material="PETG",
        estimated_seconds=10564,
        estimated_minutes=Decimal("176.1"),
        estimated_grams=Decimal("36.16"),
        status="unprinted",
    ),
    DronePrintablePartSpec(
        part_id="tag_enclosure",
        file="cad/tag_enclosure.scad",
        title="Case for the rider's tag",
        gate="Gate 4, the bench, once a tag board exists",
        material="PLA",
        estimated_seconds=4793,
        estimated_minutes=Decimal("79.9"),
        estimated_grams=Decimal("13.33"),
        status="unprinted",
    ),
)

# Pinned settlement-003 Phase 3 recurring fabrication_bay demand components per site
# (matching habitat-resource-sandbox/examples/settlement-003/allocation/allocation.json and
# humanoid-robotics/examples/settlement-003/capability-roadmap.json).
HUMANOID_RECURRING_SPARES_HOURS_PER_WEEK: dict[str, Decimal] = {
    "deep-space-ship": Decimal("0"),
    "earth-subsurface": Decimal("2.42895"),
    "earth-surface-rural-florida": Decimal("0"),
    "earth-underwater": Decimal("2.2512"),
    "mars-subsurface": Decimal("2.799548"),
    "moon-subsurface": Decimal("2.986927"),
    "orbital-station": Decimal("0.814275"),
    "satellite-platform": Decimal("0"),
    "sky-island": Decimal("2.1126"),
}
CARGO_RESUPPLIED_SPARES_HOURS_PER_WEEK: dict[str, Decimal] = {
    "deep-space-ship": Decimal("0"),
    "earth-subsurface": Decimal("0"),
    "earth-surface-rural-florida": Decimal("0"),
    "earth-underwater": Decimal("0"),
    "mars-subsurface": Decimal("0"),
    "moon-subsurface": Decimal("0"),
    "orbital-station": Decimal("0"),
    "satellite-platform": Decimal("0.275625"),
    "sky-island": Decimal("0"),
}
OTHER_PHASE3_MAINT_ALLOCATED_FAB_HOURS_PER_WEEK: dict[str, Decimal] = {
    "deep-space-ship": DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS,
    "earth-subsurface": Decimal("2.5"),
    "earth-surface-rural-florida": Decimal("11.25"),
    "earth-underwater": Decimal("0"),
    "mars-subsurface": Decimal("3"),
    "moon-subsurface": Decimal("3"),
    "orbital-station": Decimal("3"),
    "satellite-platform": Decimal("0"),
    "sky-island": Decimal("3"),
}


def _ceil_int(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _load_and_verify_scenario_v4(scenario_path: Path) -> tuple[dict[str, Any], str, int]:
    try:
        raw = scenario_path.read_bytes()
        scenario, scenario_sha = load_scenario(scenario_path)
    except (OSError, OperationsError) as exc:
        raise ConfigError(f"invalid settlement-004 scenario {scenario_path}: {exc}") from exc
    if scenario.get("schema") != SCENARIO_SCHEMA or scenario.get("scenario_id") != SCENARIO_ID:
        raise ConfigError(f"expected {SCENARIO_SCHEMA} / {SCENARIO_ID} at {scenario_path}")
    reject_private_location_data(scenario, "settlement004Scenario")
    return scenario, scenario_sha, len(raw)


def _verify_unresolved_bunker_gates(
    root: Path,
    work_breakdown: Path | None = None,
    quality_gates: Path | None = None,
) -> dict[str, Any]:
    wb_path = work_breakdown or (root / "projects/bunker01/construction/work-breakdown.csv")
    qg_path = quality_gates or (root / "projects/bunker01/construction/quality-gates.csv")
    fleet_path = root / "projects/bunker01/construction/fleet-register.csv"
    registers = load_bunker_registers(wb_path, qg_path, fleet_path)
    ledger = gate_evidence_ledger_export(registers, qg_path)
    if (
        ledger["construction_authorized"]
        or ledger["physical_validation_performed"]
        or ledger["acceptance_performed"]
        or ledger["human_gates_total"] != 15
        or ledger["human_gates_resolved"] != 0
        or not ledger["all_human_gates_unresolved"]
        or any(row["status"] != "UNRESOLVED" for row in ledger["gates"])
    ):
        raise ConfigError(
            "BUNKER-01 human gates BG-001..BG-015 must all remain UNRESOLVED; refusing to emit settlement-004 outputs"
        )
    return {
        "acceptance_performed": False,
        "all_human_gates_unresolved": True,
        "construction_authorized": False,
        "construction_blocked": True,
        "gate_evidence_ledger_sha256": sha256_bytes(canonical_json_bytes(ledger)),
        "human_gates_resolved": ledger["human_gates_resolved"],
        "human_gates_total": ledger["human_gates_total"],
        "non_habitable": True,
        "project_id": "BUNKER-01",
        "readiness_status": "BLOCKED_UNRESOLVED_HUMAN_GATES",
        "unresolved_human_gate_ids": list(ledger["unresolved_human_gate_ids"]),
    }


def _load_and_verify_fab_schedule(fab_schedule_path: Path) -> tuple[dict[str, Any], str, int]:
    try:
        doc, raw = load_strict_json(fab_schedule_path)
    except (OSError, OperationsError) as exc:
        raise ConfigError(f"failed to load fab-schedule {fab_schedule_path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise ConfigError(f"fab-schedule root must be a JSON object: {fab_schedule_path}")
    if doc.get("schema") != "open-construction-equipment/fabrication-bay-schedule/1":
        raise ConfigError(f"unexpected fab-schedule schema in {fab_schedule_path}: {doc.get('schema')!r}")
    if doc.get("simulation_only") is not True or doc.get("fabricationRelease") is not False:
        raise ConfigError("fab-schedule must remain simulation_only=true and fabricationRelease=false")
    gates = doc.get("bunker_human_gates")
    if not isinstance(gates, dict) or not gates.get("all_human_gates_unresolved") or gates.get("human_gates_resolved") != 0:
        raise ConfigError("fab-schedule must preserve all 15 unresolved BG-001..015 gates")
    return doc, sha256_bytes(raw), len(raw)


def _load_and_verify_implement_matrix(implement_matrix_path: Path) -> tuple[dict[str, Any], str, int]:
    try:
        doc, raw = load_strict_json(implement_matrix_path)
    except (OSError, OperationsError) as exc:
        raise ConfigError(f"failed to load implement-matrix {implement_matrix_path}: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != "open-construction-equipment/implement-matrix/1":
        raise ConfigError(f"unexpected implement-matrix schema in {implement_matrix_path}")
    if doc.get("readiness") != "R0" or doc.get("simulation_only") is not True or doc.get("fabricationRelease") is not False:
        raise ConfigError("implement-matrix must remain R0, simulation_only=true, fabricationRelease=false")
    return doc, sha256_bytes(raw), len(raw)


def _extract_site_fab_capacities(
    fab_schedule: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], Decimal]:
    """Derive exact weekly fabrication_bay capacities and work-order slots from fab-schedule.json."""
    schedules = fab_schedule.get("site_schedules")
    if not isinstance(schedules, list):
        raise ConfigError("fab-schedule.json missing site_schedules list")

    by_site = {item["site_id"]: item for item in schedules if isinstance(item, dict) and "site_id" in item}
    active_sites = sorted(sid for sid, item in by_site.items() if item.get("active") is True)
    if tuple(active_sites) != EXPECTED_FAB_SCHEDULE_ACTIVE_SITES:
        raise ConfigError(f"unexpected active fabrication-bay sites in fab-schedule.json: {active_sites}")
    sat = by_site.get("satellite-platform")
    if not isinstance(sat, dict) or sat.get("active") is not False:
        raise ConfigError("satellite-platform must remain inactive in fab-schedule.json")

    earth_sched = by_site["earth-subsurface"]
    wo_oce_slots = [
        slot for slot in earth_sched.get("scheduled_slots", [])
        if isinstance(slot, dict) and slot.get("work_order_id") == "WO-OCE-001"
    ]
    if len(wo_oce_slots) != 1:
        raise ConfigError("expected exactly one WO-OCE-001 slot in earth-subsurface fab-schedule")
    wo_oce_weekly_hours = Decimal(str(wo_oce_slots[0]["duration_hours"])) * Decimal(7)

    profile_by_site: dict[str, str] = {
        "earth-subsurface": f"{REPO_NAME}:fabrication-bay-earth-terrestrial",
        "earth-surface-rural-florida": f"{REPO_NAME}:fabrication-bay-earth-terrestrial",
        "moon-subsurface": f"{REPO_NAME}:fabrication-bay-moon-subsurface",
        "mars-subsurface": f"{REPO_NAME}:fabrication-bay-mars-subsurface",
        "earth-underwater": f"{REPO_NAME}:fabrication-bay-compact-indoor",
        "orbital-station": f"{REPO_NAME}:fabrication-bay-compact-indoor",
        "sky-island": f"{REPO_NAME}:fabrication-bay-compact-indoor",
    }

    derived: dict[str, dict[str, Any]] = {}
    for site_id in SEVEN_ACTIVE_WORKSHOP_SITES:
        ref_site = "earth-subsurface" if site_id == "earth-surface-rural-florida" else site_id
        sched = by_site[ref_site]
        totals = sched["totals"]
        total_weekly = Decimal(str(totals["total_workshop_hours_per_day"])) * Decimal(7)
        fab_weekly = Decimal(str(totals["fabrication_bay_hours_per_day"])) * Decimal(7)
        maint_weekly = Decimal(str(totals["equipment_maintenance_hours_per_day"])) * Decimal(7)
        if fab_weekly + maint_weekly != total_weekly:
            raise ConfigError(f"fab + maint mismatch in fab-schedule.json for {ref_site}")

        slot_weekly: dict[str, Decimal] = {wo: Decimal("0") for wo in DEDICATED_FAB_WORK_ORDERS}
        for slot in sched.get("scheduled_slots", []):
            wo_id = slot.get("work_order_id")
            if wo_id in slot_weekly:
                slot_weekly[wo_id] += Decimal(str(slot["duration_hours"])) * Decimal(7)
        if sum(slot_weekly.values()) != fab_weekly:
            raise ConfigError(f"dedicated BAY-FAB-01 slots do not sum to fab_weekly for {ref_site}")

        derived[site_id] = {
            "capability_id": profile_by_site[site_id],
            "status": "derived",
            "source_ref": "examples/settlement-002/fab-schedule.json",
            "total_weekly": total_weekly,
            "bay_fab_01_weekly": fab_weekly,
            "bay_maint_01_weekly": maint_weekly,
            "slot_weekly": slot_weekly,
            "allowed_skills": list(FABRICATION_BAY_SKILLS),
            "excluded_skills": [],
        }

    derived["satellite-platform"] = {
        "capability_id": "none_no_local_fabrication_bay",
        "status": "inactive_no_local_bay",
        "source_ref": "examples/settlement-002/fab-schedule.json",
        "total_weekly": Decimal("0"),
        "bay_fab_01_weekly": Decimal("0"),
        "bay_maint_01_weekly": Decimal("0"),
        "slot_weekly": {wo: Decimal("0") for wo in DEDICATED_FAB_WORK_ORDERS},
        "allowed_skills": [],
        "excluded_skills": list(FABRICATION_BAY_SKILLS),
    }
    derived["deep-space-ship"] = {
        "capability_id": f"{REPO_NAME}:fabrication-bay-deep-space-ship",
        "status": "declared_assumption",
        "source_ref": "examples/settlement-004/cap-inc-fab-plan.json",
        "total_weekly": DEEP_SPACE_WORKSHOP_WEEKLY_HOURS,
        "bay_fab_01_weekly": DEEP_SPACE_ADDITIVE_SLOT_WEEKLY_HOURS,
        "bay_maint_01_weekly": DEEP_SPACE_BENCH_MAINT_SLOT_WEEKLY_HOURS,
        "slot_weekly": {wo: Decimal("0") for wo in DEDICATED_FAB_WORK_ORDERS},
        "allowed_skills": list(DEEP_SPACE_WORKSHOP_SKILLS),
        "excluded_skills": list(DEEP_SPACE_EXCLUDED_SKILLS),
    }
    return derived, wo_oce_weekly_hours


def _build_ranked_dispatch_queue(
    site_id: str,
    bay_fab_01_headroom: Decimal,
    drone_kit_hours: Decimal,
) -> list[dict[str, Any]]:
    """Build deterministic rank-ordered BAY-FAB-01 one-time dispatch timeline for one site."""
    if bay_fab_01_headroom <= 0:
        return []
    queue: list[dict[str, Any]] = []
    cursor_weeks = Decimal("0")
    order = 0

    for inc in sorted(CAP_INC_SPECS, key=lambda item: item.rank):
        if site_id not in inc.site_ids:
            continue
        order += 1
        inc_hours = sum((part.hours_per_site for part in inc.parts), Decimal("0"))
        add_hours = sum(
            (part.hours_per_site for part in inc.parts if part.process == "additive_fabrication"),
            Decimal("0"),
        )
        mach_hours = sum(
            (part.hours_per_site for part in inc.parts if part.process == "machining_welding"),
            Decimal("0"),
        )
        duration_weeks = inc_hours / bay_fab_01_headroom if inc_hours > 0 else Decimal("0")
        start_week = cursor_weeks
        end_week = cursor_weeks + duration_weeks
        cursor_weeks = end_week
        queue.append(
            {
                "additive_hours": fmt_decimal(add_hours),
                "completion_week_index": _ceil_int(end_week) if end_week > 0 else 0,
                "duration_weeks": fmt_decimal(duration_weeks),
                "end_week_exact": fmt_decimal(end_week),
                "fabrication_release": False,
                "hours": fmt_decimal(inc_hours),
                "job_id": inc.increment_id,
                "machining_hours": fmt_decimal(mach_hours),
                "rank_order": order,
                "readiness": "R0",
                "source_repo": "humanoid-robotics",
                "start_week_exact": fmt_decimal(start_week),
                "start_week_index": (int(start_week) + 1) if inc_hours > 0 else 0,
                "sterile_fluid_path": inc.sterile_fluid_path,
                "title": inc.title,
            }
        )

    if drone_kit_hours > 0:
        order += 1
        duration_weeks = drone_kit_hours / bay_fab_01_headroom
        start_week = cursor_weeks
        end_week = cursor_weeks + duration_weeks
        queue.append(
            {
                "additive_hours": fmt_decimal(drone_kit_hours),
                "completion_week_index": _ceil_int(end_week),
                "duration_weeks": fmt_decimal(duration_weeks),
                "end_week_exact": fmt_decimal(end_week),
                "fabrication_release": False,
                "hours": fmt_decimal(drone_kit_hours),
                "job_id": "DRONE-PRINTABLE-SPARES-KIT",
                "machining_hours": "0",
                "rank_order": order,
                "readiness": "R2",
                "source_repo": "follow-me-drone-agent",
                "start_week_exact": fmt_decimal(start_week),
                "start_week_index": int(start_week) + 1,
                "sterile_fluid_path": False,
                "title": "follow-me-drone-agent 4-part R2 unprinted bench/mount kit (flex_test_bars, fit_gauge, thrust_stand, tag_enclosure)",
            }
        )
    return queue


def build_cap_inc_fab_plan(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    fab_schedule_path: str | Path | None = None,
    implement_matrix_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = CAP_INC_FAB_PLAN_GENERATED_BY,
) -> dict[str, Any]:
    """Build the canonical settlement-004 CAP-INC and cross-repo workshop fabrication plan."""
    base = Path(root)
    scen_path = Path(scenario_path) if scenario_path is not None else (base / "examples/settlement-004/scenario.json")
    fab_path = Path(fab_schedule_path) if fab_schedule_path is not None else (base / "examples/settlement-002/fab-schedule.json")
    matrix_path = (
        Path(implement_matrix_path)
        if implement_matrix_path is not None
        else (base / "examples/settlement-003/implement-matrix.json")
    )

    scenario, scenario_sha, scenario_bytes = _load_and_verify_scenario_v4(scen_path)
    gate_summary = _verify_unresolved_bunker_gates(base, work_breakdown, quality_gates)
    fab_schedule, fab_sha, fab_bytes = _load_and_verify_fab_schedule(fab_path)
    _, matrix_sha, matrix_bytes = _load_and_verify_implement_matrix(matrix_path)
    site_caps, _ = _extract_site_fab_capacities(fab_schedule)

    sites_by_id = {site["site_id"]: site for site in scenario["sites"]}
    if "deep-space-ship" not in sites_by_id or sites_by_id["deep-space-ship"]["tier"] != "comparative_transit_ledger":
        raise ConfigError("settlement-004 scenario must declare deep-space-ship with tier comparative_transit_ledger")

    # Build demand catalog: humanoid CAP-INC-01..06
    cap_inc_records: list[dict[str, Any]] = []
    cap_inc_total_all = Decimal("0")
    cap_inc_add_all = Decimal("0")
    cap_inc_mach_all = Decimal("0")
    cap_inc_by_slot_cat: dict[str, Decimal] = {
        "drone_airframe_and_mount_spares": Decimal("0"),
        "humanoid_wear_parts_and_brackets": Decimal("0"),
        "hydroponic_and_irrigation_fixtures": Decimal("0"),
        "none_software_boundary": Decimal("0"),
        "scrubber_and_pump_brackets": Decimal("0"),
    }

    for inc in sorted(CAP_INC_SPECS, key=lambda item: item.rank):
        site_count = len(inc.site_ids)
        site_dec = Decimal(site_count)
        inc_per_site = Decimal("0")
        inc_add_site = Decimal("0")
        inc_mach_site = Decimal("0")
        part_rows: list[dict[str, Any]] = []
        for part in inc.parts:
            if part.hours_per_unit * Decimal(part.units_per_site) != part.hours_per_site:
                raise ConfigError(f"part hours mismatch for {part.part_id}")
            part_total = part.hours_per_site * site_dec
            inc_per_site += part.hours_per_site
            if part.process == "additive_fabrication":
                inc_add_site += part.hours_per_site
            elif part.process == "machining_welding":
                inc_mach_site += part.hours_per_site
            cap_inc_by_slot_cat[part.oce_slot_category] += part_total
            part_rows.append(
                {
                    "description": part.description,
                    "hours_per_site": fmt_decimal(part.hours_per_site),
                    "hours_per_unit": fmt_decimal(part.hours_per_unit),
                    "oce_slot_category": part.oce_slot_category,
                    "oce_work_order_id": SLOT_CATEGORY_TO_WORK_ORDER[part.oce_slot_category],
                    "part_id": part.part_id,
                    "part_mass_kg": None,
                    "part_mass_status": "not_assessed",
                    "process": part.process,
                    "total_hours_across_sites": fmt_decimal(part_total),
                    "units_per_site": part.units_per_site,
                }
            )
        inc_total = inc_per_site * site_dec
        inc_add_total = inc_add_site * site_dec
        inc_mach_total = inc_mach_site * site_dec
        cap_inc_total_all += inc_total
        cap_inc_add_all += inc_add_total
        cap_inc_mach_all += inc_mach_total
        cap_inc_records.append(
            {
                "additive_hours_per_site": fmt_decimal(inc_add_site),
                "eligible_for_fabrication": False,
                "fabrication_release": False,
                "hours_per_site": fmt_decimal(inc_per_site),
                "increment_id": inc.increment_id,
                "machining_hours_per_site": fmt_decimal(inc_mach_site),
                "parts": part_rows,
                "rank": inc.rank,
                "readiness": "R0",
                "simulation_only": True,
                "site_count": site_count,
                "site_ids": sorted(inc.site_ids),
                "status": "declared_assumption",
                "sterile_fluid_path": inc.sterile_fluid_path,
                "target_skills": list(inc.target_skills),
                "title": inc.title,
                "total_additive_hours_across_sites": fmt_decimal(inc_add_total),
                "total_hours_across_sites": fmt_decimal(inc_total),
                "total_machining_hours_across_sites": fmt_decimal(inc_mach_total),
            }
        )

    # Drone printable kit exact hours (20051 s / 3600 = 5.569722... h per atmospheric site)
    drone_kit_seconds = sum(p.estimated_seconds for p in DRONE_PRINTABLE_PART_SPECS)
    drone_kit_hours_exact = Decimal(drone_kit_seconds) / Decimal(3600)
    drone_kit_grams_total = sum((p.estimated_grams for p in DRONE_PRINTABLE_PART_SPECS), Decimal("0"))
    drone_kit_minutes_total = sum((p.estimated_minutes for p in DRONE_PRINTABLE_PART_SPECS), Decimal("0"))
    drone_part_rows = [
        {
            "estimated_grams": fmt_decimal(p.estimated_grams),
            "estimated_minutes": fmt_decimal(p.estimated_minutes),
            "estimated_seconds": p.estimated_seconds,
            "file": p.file,
            "gate": p.gate,
            "hours_per_unit": fmt_decimal(Decimal(p.estimated_seconds) / Decimal(3600)),
            "is_flight_part": False,
            "material": p.material,
            "measured": False,
            "part_id": p.part_id,
            "r3_printed": False,
            "r4_tested": False,
            "r5_released": False,
            "readiness": "R2",
            "status": p.status,
            "title": p.title,
        }
        for p in DRONE_PRINTABLE_PART_SPECS
    ]

    # Per-site queue coupling across all 9 settlement-004 sites
    site_queues: list[dict[str, Any]] = []
    for site_id in sorted(sites_by_id):
        site_meta = sites_by_id[site_id]
        cap_info = site_caps[site_id]
        total_cap = cap_info["total_weekly"]
        fab_cap = cap_info["bay_fab_01_weekly"]
        maint_cap = cap_info["bay_maint_01_weekly"]
        slot_caps = cap_info["slot_weekly"]

        humanoid_rec = HUMANOID_RECURRING_SPARES_HOURS_PER_WEEK[site_id]
        perfusion_rec = PERFUSION_SYRINGE_CARRIAGE_HOURS_PER_WEEK if site_id in ENCLOSED_SITES else Decimal("0")
        drone_rec = Decimal("0")
        other_maint_rec = OTHER_PHASE3_MAINT_ALLOCATED_FAB_HOURS_PER_WEEK[site_id]
        total_rec = humanoid_rec + perfusion_rec + drone_rec + other_maint_rec
        total_rec_additive = humanoid_rec + perfusion_rec + drone_rec
        cargo_spares = CARGO_RESUPPLIED_SPARES_HOURS_PER_WEEK[site_id]

        rem_full = max(Decimal("0"), total_cap - total_rec)
        rem_bay_fab = max(Decimal("0"), fab_cap - total_rec_additive)
        rem_wo_rob = max(Decimal("0"), slot_caps["WO-ROB-001"] - humanoid_rec)
        rem_wo_ls = max(Decimal("0"), slot_caps["WO-LS-001"] - perfusion_rec)
        rem_wo_frm = slot_caps["WO-FRM-001"]
        rem_wo_drn = slot_caps["WO-DRN-001"]
        rem_by_wo = {
            "WO-DRN-001": rem_wo_drn,
            "WO-FRM-001": rem_wo_frm,
            "WO-LS-001": rem_wo_ls,
            "WO-ROB-001": rem_wo_rob,
        }

        applicable_inc_ids: list[str] = []
        cap_inc_site_total = Decimal("0")
        cap_inc_site_add = Decimal("0")
        cap_inc_site_mach = Decimal("0")
        one_time_by_wo: dict[str, Decimal] = {wo: Decimal("0") for wo in DEDICATED_FAB_WORK_ORDERS}

        for inc in sorted(CAP_INC_SPECS, key=lambda item: item.rank):
            if site_id not in inc.site_ids:
                continue
            applicable_inc_ids.append(inc.increment_id)
            for part in inc.parts:
                cap_inc_site_total += part.hours_per_site
                if part.process == "additive_fabrication":
                    cap_inc_site_add += part.hours_per_site
                elif part.process == "machining_welding":
                    cap_inc_site_mach += part.hours_per_site
                wo_id = SLOT_CATEGORY_TO_WORK_ORDER[part.oce_slot_category]
                if wo_id in one_time_by_wo:
                    one_time_by_wo[wo_id] += part.hours_per_site

        drone_kit_site = drone_kit_hours_exact if site_id in ATMOSPHERIC_DRONE_SITES else Decimal("0")
        if drone_kit_site > 0:
            one_time_by_wo["WO-DRN-001"] += drone_kit_site
        combined_one_time = cap_inc_site_total + drone_kit_site

        def _weeks(demand: Decimal, headroom: Decimal) -> Decimal | None:
            if demand == 0 or headroom <= 0:
                return None
            return demand / headroom

        w_cap_full = _weeks(cap_inc_site_total, rem_full)
        w_comb_full = _weeks(combined_one_time, rem_full)
        w_cap_fab = _weeks(cap_inc_site_total, rem_bay_fab)
        w_comb_fab = _weeks(combined_one_time, rem_bay_fab)
        w_cap_rob_only = _weeks(cap_inc_site_total, rem_wo_rob)

        slot_weeks: dict[str, str | None] = {}
        max_slot_weeks: Decimal | None = None
        bottleneck_wo: str | None = None
        for wo_id in DEDICATED_FAB_WORK_ORDERS:
            dem = one_time_by_wo[wo_id]
            hdr = rem_by_wo[wo_id]
            if dem == 0:
                slot_weeks[wo_id] = "0" if hdr > 0 else None
            elif hdr > 0:
                wk = dem / hdr
                slot_weeks[wo_id] = fmt_decimal(wk)
                if max_slot_weeks is None or wk > max_slot_weeks:
                    max_slot_weeks = wk
                    bottleneck_wo = wo_id
            else:
                slot_weeks[wo_id] = None

        dispatch_queue = _build_ranked_dispatch_queue(site_id, rem_bay_fab, drone_kit_site)

        if site_id == "deep-space-ship":
            site_note = (
                "Compact onboard 0 g workshop allowance (14 h/wk R0 declared_assumption: 10.5 h/wk enclosed "
                "zero-g additive printing + 3.5 h/wk small benchtop fixture maintenance; 2 h/wk recurring "
                "printer/containment maintenance -> 12 h/wk remaining headroom). Heavy welding, chip-generating "
                "machining_welding, and earthmoving are strictly excluded in closed-cabin 0 g; CAP-INC-01..06 "
                "contain machining_welding parts and require pre-launch docking cargo or additive-only redesign. "
                "physical_flight_ready=false, habitability_assessed=false."
            )
        elif site_id == "satellite-platform":
            site_note = (
                "Uncrewed satellite-platform hosts no local fabrication bay (0 h/wk local capacity, 0 h one-time "
                "build queue); 0.275625 h/wk recurring humanoid spares remain cargo-resupplied."
            )
        elif site_id == "earth-surface-rural-florida":
            site_note = (
                "Atmospheric terrestrial field site (35 h/wk OCE fabrication_bay; 17.5 h/wk BAY-FAB-01) covering "
                "CAP-INC-01, CAP-INC-03, and CAP-INC-05 (31 h one-time) plus the 4-part follow-me-drone-agent R2 "
                "unprinted bench/mount kit (5.569722 h in WO-DRN-001). open-perfusion-rig syringe_carriage runs on "
                "the 6 enclosed bio-lab habitats (0 h/wk here)."
            )
        elif site_id in ATMOSPHERIC_DRONE_SITES:
            site_note = (
                f"Atmospheric enclosed habitat ({fmt_decimal(total_cap)} h/wk OCE fabrication_bay; 17.5 h/wk "
                f"BAY-FAB-01) coupling 57 h CAP-INC-01..06, 0.82 h/wk recurring open-perfusion-rig "
                "syringe_carriage (R2 measured=false, sterile_fluid_path=false), and 5.569722 h one-time "
                "follow-me-drone-agent R2 unprinted bench/mount kit in WO-DRN-001."
            )
        else:
            site_note = (
                f"Non-atmospheric enclosed habitat ({fmt_decimal(total_cap)} h/wk OCE fabrication_bay; 17.5 h/wk "
                f"BAY-FAB-01) coupling 57 h CAP-INC-01..06 and 0.82 h/wk recurring open-perfusion-rig "
                "syringe_carriage (R2 measured=false, sterile_fluid_path=false). No multirotor drone fleet; "
                "WO-DRN-001 (3.5 h/wk) handles CAP01-PART-03 interior sensor-dock shrouds (3 h)."
            )

        site_queues.append(
            {
                "allowed_skills": list(cap_info["allowed_skills"]),
                "atmosphere_mode": site_meta["atmosphere_mode"],
                "capacity_hours_per_week": {
                    "bay_fab_01_hours": fmt_decimal(fab_cap),
                    "bay_maint_01_hours": fmt_decimal(maint_cap),
                    "dedicated_fab_slots": {wo: fmt_decimal(slot_caps[wo]) for wo in DEDICATED_FAB_WORK_ORDERS},
                    "source_ref": cap_info["source_ref"],
                    "status": cap_info["status"],
                    "total_fab_bay_hours": fmt_decimal(total_cap),
                },
                "excluded_skills": list(cap_info["excluded_skills"]),
                "gravity_g": site_meta["gravity_g"],
                "headroom_hours_per_week": {
                    "remaining_bay_fab_01_headroom": fmt_decimal(rem_bay_fab),
                    "remaining_full_site_fab_bay_headroom": fmt_decimal(rem_full),
                    "remaining_wo_drn_001_headroom": fmt_decimal(rem_wo_drn),
                    "remaining_wo_frm_001_headroom": fmt_decimal(rem_wo_frm),
                    "remaining_wo_ls_001_headroom": fmt_decimal(rem_wo_ls),
                    "remaining_wo_rob_001_headroom": fmt_decimal(rem_wo_rob),
                },
                "notes": site_note,
                "oce_fab_capability_profile": cap_info["capability_id"],
                "one_time_build_demand_hours": {
                    "applicable_increment_ids": applicable_inc_ids,
                    "by_slot_work_order": {wo: fmt_decimal(one_time_by_wo[wo]) for wo in DEDICATED_FAB_WORK_ORDERS},
                    "cap_inc_additive_hours": fmt_decimal(cap_inc_site_add),
                    "cap_inc_machining_hours": fmt_decimal(cap_inc_site_mach),
                    "cap_inc_total_hours": fmt_decimal(cap_inc_site_total),
                    "combined_one_time_hours": fmt_decimal(combined_one_time),
                    "drone_initial_kit_hours": fmt_decimal(drone_kit_site),
                },
                "queue_timelines": {
                    "cap_inc_weeks_at_bay_fab_01_headroom": fmt_decimal(w_cap_fab) if w_cap_fab is not None else None,
                    "cap_inc_weeks_at_full_site_headroom": fmt_decimal(w_cap_full) if w_cap_full is not None else None,
                    "cap_inc_weeks_within_wo_rob_001_only": fmt_decimal(w_cap_rob_only) if w_cap_rob_only is not None else None,
                    "ceiling_weeks_at_bay_fab_01_headroom": _ceil_int(w_comb_fab) if w_comb_fab is not None else None,
                    "ceiling_weeks_at_full_site_headroom": _ceil_int(w_comb_full) if w_comb_full is not None else None,
                    "ceiling_weeks_dedicated_slot_parallel": _ceil_int(max_slot_weeks) if max_slot_weeks is not None else None,
                    "ceiling_weeks_within_wo_rob_001_only": _ceil_int(w_cap_rob_only) if w_cap_rob_only is not None else None,
                    "combined_weeks_at_bay_fab_01_headroom": fmt_decimal(w_comb_fab) if w_comb_fab is not None else None,
                    "combined_weeks_at_full_site_headroom": fmt_decimal(w_comb_full) if w_comb_full is not None else None,
                    "dedicated_slot_bottleneck_work_order": bottleneck_wo,
                    "dedicated_slot_parallel_makespan_weeks": fmt_decimal(max_slot_weeks) if max_slot_weeks is not None else None,
                    "dedicated_slot_weeks_by_work_order": slot_weeks,
                },
                "ranked_dispatch_queue_bay_fab_01": dispatch_queue,
                "recurring_weekly_demand_hours": {
                    "bay_maintenance_and_other_allocated": fmt_decimal(other_maint_rec),
                    "cargo_resupplied_spares_hours": fmt_decimal(cargo_spares),
                    "drone_printable_spares_recurring": fmt_decimal(drone_rec),
                    "humanoid_recurring_spares": fmt_decimal(humanoid_rec),
                    "open_perfusion_rig_syringe_carriage": fmt_decimal(perfusion_rec),
                    "total_recurring_additive_fab_hours": fmt_decimal(total_rec_additive),
                    "total_recurring_fab_bay_hours": fmt_decimal(total_rec),
                },
                "site_id": site_id,
                "tier": site_meta["tier"],
            }
        )

    plan: dict[str, Any] = {
        "agronomic_claim_allowed": False,
        "bunker_human_gates": gate_summary,
        "component_id": "BF-001",
        "constructionAuthorized": False,
        "constructionBlocked": True,
        "consumable_mass_kg": None,
        "consumable_mass_status": "not_assessed",
        "deep_space_workshop_allowance": {
            "additive_printing_slot_hours_per_week": fmt_decimal(DEEP_SPACE_ADDITIVE_SLOT_WEEKLY_HOURS),
            "allowed_skills": list(DEEP_SPACE_WORKSHOP_SKILLS),
            "capability_id": f"{REPO_NAME}:fabrication-bay-deep-space-ship",
            "earthmoving_allowed": False,
            "excluded_skills": list(DEEP_SPACE_EXCLUDED_SKILLS),
            "habitability_assessed": False,
            "heavy_welding_allowed": False,
            "hours_per_week": fmt_decimal(DEEP_SPACE_WORKSHOP_WEEKLY_HOURS),
            "max_safety_class": "S2_human_in_loop",
            "notes": (
                "Compact zero-g closed-cabin workshop allowance for deep-space-ship (comparative_transit_ledger): "
                "14 h/wk total (2 h/day x 7) split into 10.5 h/wk enclosed zero-g additive printing and 3.5 h/wk "
                "small benchtop hand-tool/fixture servicing (2 h/wk recurring printer/containment maintenance leaves "
                "12 h/wk remaining headroom). Strictly excludes heavy welding, open chip-generating metal cutting "
                "(machining_welding), and earthmoving/construction equipment. Remains R0 declared_assumption with "
                "physical_flight_ready=false and habitability_assessed=false."
            ),
            "physical_flight_ready": False,
            "readiness": "R0",
            "recurring_maintenance_hours_per_week": fmt_decimal(DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS),
            "recurring_maintenance_task_id": f"{REPO_NAME}:deep-space-workshop-printer-maintenance",
            "remaining_weekly_headroom_hours": fmt_decimal(
                DEEP_SPACE_WORKSHOP_WEEKLY_HOURS - DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS
            ),
            "site_id": "deep-space-ship",
            "small_bench_machining_scope": "enclosed_hand_tool_and_fixture_fitment_only_no_open_chips_or_welding",
            "small_bench_maintenance_slot_hours_per_week": fmt_decimal(DEEP_SPACE_BENCH_MAINT_SLOT_WEEKLY_HOURS),
            "status": "declared_assumption",
            "tier": "comparative_transit_ledger",
        },
        "demand_catalog": {
            "follow_me_drone_agent_printable_spares": {
                "assumed_profile_id": "generic-fdm-220-0.4mm",
                "atmospheric_site_count": len(ATMOSPHERIC_DRONE_SITES),
                "atmospheric_site_ids": list(ATMOSPHERIC_DRONE_SITES),
                "kit_estimated_grams": fmt_decimal(drone_kit_grams_total),
                "kit_estimated_minutes": fmt_decimal(drone_kit_minutes_total),
                "kit_estimated_seconds": drone_kit_seconds,
                "kit_hours_per_atmospheric_site": fmt_decimal(drone_kit_hours_exact),
                "measured": False,
                "none_is_flight_part": True,
                "notes": (
                    "All 4 OpenSCAD printable bench/mount parts from follow-me-drone-agent/cad/parts.json "
                    "(slicer estimates in follow-me-drone-agent/fabrication/readiness.json) remain unprinted R2 "
                    "estimates on an assumed generic 220x220x250 mm 0.4 mm printer profile (measured=false; none "
                    "is a flight part). Scheduled into OCE's WO-DRN-001 (drone_airframe_and_mount_spares, 3.5 h/wk) "
                    "on the 3 atmospheric sites; non-atmospheric enclosed sites keep WO-DRN-001 solely for "
                    "CAP01-PART-03 interior sensor-dock shrouds."
                ),
                "oce_slot_category": "drone_airframe_and_mount_spares",
                "oce_work_order_id": "WO-DRN-001",
                "parts": drone_part_rows,
                "process": "additive_fabrication",
                "r3_printed": False,
                "r4_tested": False,
                "r5_released": False,
                "readiness": "R2",
                "recurring_drone_additive_allocated_hours_per_week": "0",
                "repo": "follow-me-drone-agent",
                "source_refs": [
                    "follow-me-drone-agent:cad/parts.json",
                    "follow-me-drone-agent:fabrication/readiness.json",
                ],
                "total_kit_hours_across_atmospheric_sites": fmt_decimal(
                    drone_kit_hours_exact * Decimal(len(ATMOSPHERIC_DRONE_SITES))
                ),
                "wo_drn_001_weekly_slot_hours": "3.5",
            },
            "humanoid_cap_inc_increments": cap_inc_records,
            "open_perfusion_rig_recurring_slot": {
                "assumed_profile_id": "generic-fdm-220-0.4mm",
                "enclosed_site_count": len(ENCLOSED_SITES),
                "enclosed_site_ids": list(ENCLOSED_SITES),
                "estimated_grams": fmt_decimal(PERFUSION_SYRINGE_CARRIAGE_GRAMS),
                "estimated_minutes": fmt_decimal(PERFUSION_SYRINGE_CARRIAGE_MINUTES),
                "estimated_seconds": PERFUSION_SYRINGE_CARRIAGE_SECONDS,
                "file": "hardware/syringe_carriage.scad",
                "hours_per_site_per_week": fmt_decimal(PERFUSION_SYRINGE_CARRIAGE_HOURS_PER_WEEK),
                "material": "PLA",
                "measured": False,
                "notes": (
                    "Recurring bio-lab spare print slot (0.82 h/wk = 2952 s / 3600 = 49.2 min, 10.14 g PLA) "
                    "across the 6 enclosed sites from open-perfusion-rig/fabrication/readiness.json. Strictly "
                    "R2 slicer estimate (measured=false, r3_printed=false, r4_tested=false, r5_released=false); "
                    "sterile_fluid_path=false because PLA is not a sterile fluid path and ethanol wiping is not "
                    "sterilization. Printed carriage pushes a disposable syringe plunger externally only."
                ),
                "oce_station_id": "BAY-FAB-01",
                "part_id": "syringe_carriage",
                "process": "additive_fabrication",
                "r3_printed": False,
                "r4_tested": False,
                "r5_released": False,
                "readiness": "R2",
                "repo": "open-perfusion-rig",
                "safety_class": "S1_supervised_low_risk",
                "source_ref": "open-perfusion-rig:fabrication/readiness.json",
                "sterile_fluid_path": False,
                "study_sum_hours_per_week": fmt_decimal(
                    PERFUSION_SYRINGE_CARRIAGE_HOURS_PER_WEEK * Decimal(len(ENCLOSED_SITES))
                ),
                "title": "Parametric syringe plunger carriage",
            },
        },
        "disclaimer": (
            "SIMULATION ONLY — AI-assisted personal hobby and learning settlement-004 workshop "
            "fabrication queue plan for open-construction-equipment (zone fabrication-yard). Couples "
            "OCE fabrication_bay capacities (examples/settlement-002/fab-schedule.json) plus a compact "
            "14 h/wk deep-space-ship zero-g additive/small-bench workshop allowance against "
            "humanoid-robotics CAP-INC-01..06 (373 h one-time), open-perfusion-rig syringe_carriage "
            "(0.82 h/wk recurring, R2 measured=false, sterile_fluid_path=false), and follow-me-drone-agent "
            "printable spares (R2 unprinted non-flight parts, measured=false). All OCE hardware remains "
            "strictly R0 concept only; BG-001..015 remain UNRESOLVED, G0-G7 remain not_met, sustainability "
            "remains not_assessed, physical_flight_ready=false, habitability_assessed=false, "
            "fabricationRelease=false, constructionAuthorized=false, constructionBlocked=true, "
            "nonHabitable=true, and consumable/part masses are never imputed. Owner review pending "
            "(not owner-supplied requirements)."
        ),
        "fabricationRelease": False,
        "gates": [
            "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
            "Lifecycle gates G0-G7 remain not_met (human_signoff_present=false, fabricationRelease=false, physical_operation_authorized=false, physicalValidationPerformed=false).",
            "All OCE hardware, CTL-01 attachments, CAP-INC-01..06 workshop build batches, and the 14 h/wk deep-space-ship workshop allowance remain R0 concept/declared assumptions only.",
            "open-perfusion-rig syringe_carriage (0.82 h/wk, 10.14 g PLA) and follow-me-drone-agent printable parts (4 parts, 5.569722 h/kit) remain unprinted R2 slicer estimates (measured=false, r3_printed=false, r4_tested=false, r5_released=false, sterile_fluid_path=false, none is a flight part).",
            "deep-space-ship enters comparative_transit_ledger bookkeeping with physical_flight_ready=false and habitability_assessed=false; heavy welding (machining_welding) and earthmoving are strictly excluded from the onboard zero-g workshop.",
            "Sustainability remains not_assessed across all 9 settlement-004 sites; workshop consumable and CAP-INC fabricated part masses remain null (not_assessed).",
            "Owner review of synthetic settlement-004 CAP-INC workshop queue plan pending (AI-assisted personal hobby and learning prototype; not owner-supplied requirements).",
        ],
        "generated_by": generated_by,
        "habitable": False,
        "habitability_assessed": False,
        "lifecycle_gates_status": "G0-G7 not_met",
        "nonHabitable": True,
        "one_time_construction_energy_included": False,
        "physicalValidationPerformed": False,
        "physical_flight_ready": False,
        "physical_operation_authorized": False,
        "platform_id": "OCE-CTL-01",
        "portfolio_summary": {
            "active_fab_bay_site_count": 8,
            "bottleneck_summary": {
                "fastest_enclosed_site_bay_fab_01_cap_inc": {
                    "site_id": "orbital-station",
                    "weeks": next(
                        row["queue_timelines"]["cap_inc_weeks_at_bay_fab_01_headroom"]
                        for row in site_queues
                        if row["site_id"] == "orbital-station"
                    ),
                },
                "fastest_enclosed_site_full_headroom_cap_inc": {
                    "site_id": "moon-subsurface",
                    "weeks": next(
                        row["queue_timelines"]["cap_inc_weeks_at_full_site_headroom"]
                        for row in site_queues
                        if row["site_id"] == "moon-subsurface"
                    ),
                },
                "tightest_wo_rob_001_site": {
                    "dedicated_slot_parallel_makespan_weeks": next(
                        row["queue_timelines"]["dedicated_slot_parallel_makespan_weeks"]
                        for row in site_queues
                        if row["site_id"] == "moon-subsurface"
                    ),
                    "site_id": "moon-subsurface",
                    "wo_rob_001_serialized_weeks": next(
                        row["queue_timelines"]["cap_inc_weeks_within_wo_rob_001_only"]
                        for row in site_queues
                        if row["site_id"] == "moon-subsurface"
                    ),
                },
            },
            "cap_inc_one_time_study_totals": {
                "additive_fabrication_hours": fmt_decimal(cap_inc_add_all),
                "by_oce_slot_category_hours": {
                    k: fmt_decimal(v) for k, v in sorted(cap_inc_by_slot_cat.items())
                },
                "enclosed_site_additive_hours": "28",
                "enclosed_site_count": len(ENCLOSED_SITES),
                "enclosed_site_hours_per_site": "57",
                "enclosed_site_machining_hours": "29",
                "machining_welding_hours": fmt_decimal(cap_inc_mach_all),
                "rural_florida_additive_hours": "17",
                "rural_florida_hours": "31",
                "rural_florida_machining_hours": "14",
                "software_only_hours": "0",
                "total_hours": fmt_decimal(cap_inc_total_all),
            },
            "comparison_basis": (
                "Comparative alternative sites are evaluated individually per site and are never summed as "
                "concurrent multi-planet deployments; multi-site study sums (373 h CAP-INC, 4.92 h/wk "
                "syringe_carriage, 16.709167 h drone kits) are reported strictly for cross-increment conservation."
            ),
            "deep_space_ship_remaining_headroom_hours_per_week": fmt_decimal(
                DEEP_SPACE_WORKSHOP_WEEKLY_HOURS - DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS
            ),
            "deep_space_ship_workshop_maintenance_hours_per_week": fmt_decimal(
                DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS
            ),
            "deep_space_ship_workshop_weekly_capacity_hours": fmt_decimal(DEEP_SPACE_WORKSHOP_WEEKLY_HOURS),
            "follow_me_drone_agent_study_totals": {
                "atmospheric_site_count": len(ATMOSPHERIC_DRONE_SITES),
                "atmospheric_site_ids": list(ATMOSPHERIC_DRONE_SITES),
                "kit_hours_per_atmospheric_site": fmt_decimal(drone_kit_hours_exact),
                "measured": False,
                "none_is_flight_part": True,
                "printable_part_count": len(DRONE_PRINTABLE_PART_SPECS),
                "readiness": "R2",
                "study_sum_kit_hours": fmt_decimal(
                    drone_kit_hours_exact * Decimal(len(ATMOSPHERIC_DRONE_SITES))
                ),
                "wo_drn_001_slot_hours_per_site_per_week": "3.5",
            },
            "open_perfusion_rig_recurring_study_totals": {
                "enclosed_site_count": len(ENCLOSED_SITES),
                "hours_per_site_per_week": fmt_decimal(PERFUSION_SYRINGE_CARRIAGE_HOURS_PER_WEEK),
                "measured": False,
                "readiness": "R2",
                "sterile_fluid_path": False,
                "study_sum_hours_per_week": fmt_decimal(
                    PERFUSION_SYRINGE_CARRIAGE_HOURS_PER_WEEK * Decimal(len(ENCLOSED_SITES))
                ),
            },
            "site_count": len(site_queues),
        },
        "project_id": "BUNKER-01",
        "readiness": "R0",
        "repo": REPO_NAME,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "schema": CAP_INC_FAB_PLAN_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "simulation_only": True,
        "site_queues": site_queues,
        "source_inputs": {
            "cross_repo_references": {
                "follow_me_drone_agent_cad_parts": {
                    "bytes": PINNED_DRONE_PARTS_BYTES,
                    "path": "cad/parts.json",
                    "repo": "follow-me-drone-agent",
                    "sha256": PINNED_DRONE_PARTS_SHA256,
                },
                "follow_me_drone_agent_readiness": {
                    "bytes": PINNED_DRONE_READINESS_BYTES,
                    "path": "fabrication/readiness.json",
                    "repo": "follow-me-drone-agent",
                    "sha256": PINNED_DRONE_READINESS_SHA256,
                },
                "humanoid_capability_roadmap": {
                    "bytes": PINNED_HUMANOID_ROADMAP_BYTES,
                    "path": "examples/settlement-003/capability-roadmap.json",
                    "repo": "humanoid-robotics",
                    "sha256": PINNED_HUMANOID_ROADMAP_SHA256,
                },
                "open_perfusion_rig_readiness": {
                    "bytes": PINNED_PERFUSION_READINESS_BYTES,
                    "path": "fabrication/readiness.json",
                    "repo": "open-perfusion-rig",
                    "sha256": PINNED_PERFUSION_READINESS_SHA256,
                },
            },
            "local_inputs": {
                "fab_schedule_json": {
                    "bytes": fab_bytes,
                    "path": "examples/settlement-002/fab-schedule.json",
                    "sha256": fab_sha,
                },
                "implement_matrix_json": {
                    "bytes": matrix_bytes,
                    "path": "examples/settlement-003/implement-matrix.json",
                    "sha256": matrix_sha,
                },
                "scenario_json": {
                    "bytes": scenario_bytes,
                    "path": "examples/settlement-004/scenario.json",
                    "sha256": scenario_sha,
                },
            },
        },
        "sustainability": "not_assessed",
        "synthetic": True,
        "zone_id": ZONE_ID,
    }

    errors = validate_cap_inc_fab_plan(plan, scenario, scenario_sha)
    if errors:
        raise ConfigError("built invalid cap-inc-fab-plan: " + "; ".join(errors))
    reject_private_location_data(plan, "capIncFabPlan")
    return plan


def validate_cap_inc_fab_plan(
    obj: Any,
    scenario: dict[str, Any],
    scenario_sha256: str,
) -> list[str]:
    """Validate an open-construction-equipment/cap-inc-fab-plan/1 object."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["cap-inc-fab-plan root must be a JSON object"]
    if obj.get("schema") != CAP_INC_FAB_PLAN_SCHEMA:
        errors.append(f"schema must be {CAP_INC_FAB_PLAN_SCHEMA!r}")
    if obj.get("scenario_id") != scenario.get("scenario_id"):
        errors.append("scenario_id mismatch")
    if obj.get("scenario_sha256") != scenario_sha256:
        errors.append("scenario_sha256 mismatch")
    if obj.get("repo") != REPO_NAME or obj.get("zone_id") != ZONE_ID:
        errors.append("repo/zone_id mismatch")
    if obj.get("readiness") != "R0":
        errors.append("top-level readiness must be 'R0'")
    if obj.get("sustainability") != "not_assessed":
        errors.append("sustainability must be 'not_assessed'")
    if obj.get("lifecycle_gates_status") != "G0-G7 not_met":
        errors.append("lifecycle_gates_status must be 'G0-G7 not_met'")
    if (
        obj.get("simulation_only") is not True
        or obj.get("synthetic") is not True
        or obj.get("fabricationRelease") is not False
        or obj.get("constructionAuthorized") is not False
        or obj.get("constructionBlocked") is not True
        or obj.get("nonHabitable") is not True
        or obj.get("habitable") is not False
        or obj.get("habitability_assessed") is not False
        or obj.get("physical_flight_ready") is not False
        or obj.get("physical_operation_authorized") is not False
        or obj.get("physicalValidationPerformed") is not False
        or obj.get("agronomic_claim_allowed") is not False
        or obj.get("consumable_mass_kg") is not None
    ):
        errors.append("standing boundary/non-authorization/flight/habitability flags violated")

    gates = obj.get("bunker_human_gates")
    if (
        not isinstance(gates, dict)
        or gates.get("human_gates_total") != 15
        or gates.get("human_gates_resolved") != 0
        or gates.get("all_human_gates_unresolved") is not True
    ):
        errors.append("bunker_human_gates must record 15 unresolved BG gates")

    ds = obj.get("deep_space_workshop_allowance")
    if not isinstance(ds, dict):
        errors.append("deep_space_workshop_allowance must be an object")
    else:
        if ds.get("hours_per_week") != "14":
            errors.append("deep_space_workshop_allowance.hours_per_week must be '14'")
        if ds.get("readiness") != "R0" or ds.get("status") != "declared_assumption":
            errors.append("deep_space_workshop_allowance must be R0 declared_assumption")
        if ds.get("heavy_welding_allowed") is not False or ds.get("earthmoving_allowed") is not False:
            errors.append("deep_space_workshop_allowance must forbid heavy welding and earthmoving")
        if ds.get("allowed_skills") != list(DEEP_SPACE_WORKSHOP_SKILLS):
            errors.append("deep_space_workshop_allowance.allowed_skills mismatch")
        if "machining_welding" in (ds.get("allowed_skills") or []):
            errors.append("deep_space_workshop_allowance must not include machining_welding")
        if ds.get("physical_flight_ready") is not False or ds.get("habitability_assessed") is not False:
            errors.append("deep_space_workshop_allowance must keep physical_flight_ready=false and habitability_assessed=false")

    demand = obj.get("demand_catalog")
    if not isinstance(demand, dict):
        errors.append("demand_catalog must be an object")
    else:
        incs = demand.get("humanoid_cap_inc_increments")
        if not isinstance(incs, list) or len(incs) != 6:
            errors.append("humanoid_cap_inc_increments must have 6 increments")
        else:
            total_h = Decimal("0")
            add_h = Decimal("0")
            mach_h = Decimal("0")
            for idx, inc in enumerate(incs):
                if inc.get("readiness") != "R0" or inc.get("simulation_only") is not True or inc.get("fabrication_release") is not False:
                    errors.append(f"humanoid_cap_inc_increments[{idx}] violates R0/simulation_only/no-release invariant")
                total_h += parse_nonneg_decimal_str(inc.get("total_hours_across_sites"))
                add_h += parse_nonneg_decimal_str(inc.get("total_additive_hours_across_sites"))
                mach_h += parse_nonneg_decimal_str(inc.get("total_machining_hours_across_sites"))
            if total_h != Decimal("373") or add_h != Decimal("185") or mach_h != Decimal("188"):
                errors.append(f"CAP-INC hours conservation failed: total={total_h}, add={add_h}, mach={mach_h}")

        perf = demand.get("open_perfusion_rig_recurring_slot")
        if not isinstance(perf, dict):
            errors.append("open_perfusion_rig_recurring_slot missing")
        else:
            if (
                perf.get("hours_per_site_per_week") != "0.82"
                or perf.get("readiness") != "R2"
                or perf.get("measured") is not False
                or perf.get("sterile_fluid_path") is not False
                or perf.get("enclosed_site_count") != 6
            ):
                errors.append("open_perfusion_rig_recurring_slot flags/hours mismatch")

        drone = demand.get("follow_me_drone_agent_printable_spares")
        if not isinstance(drone, dict):
            errors.append("follow_me_drone_agent_printable_spares missing")
        else:
            if (
                drone.get("readiness") != "R2"
                or drone.get("measured") is not False
                or drone.get("none_is_flight_part") is not True
                or drone.get("oce_slot_category") != "drone_airframe_and_mount_spares"
                or len(drone.get("parts") or []) != 4
            ):
                errors.append("follow_me_drone_agent_printable_spares flags/parts mismatch")

    declared_sites = sorted(s["site_id"] for s in scenario.get("sites", []))
    queues = obj.get("site_queues")
    if not isinstance(queues, list) or sorted(q.get("site_id", "") for q in queues if isinstance(q, dict)) != declared_sites:
        errors.append("site_queues must cover all 9 scenario sites exactly once")
    else:
        for idx, row in enumerate(queues):
            cap = row["capacity_hours_per_week"]
            rec = row["recurring_weekly_demand_hours"]
            hdr = row["headroom_hours_per_week"]
            total_c = parse_nonneg_decimal_str(cap["total_fab_bay_hours"])
            fab_c = parse_nonneg_decimal_str(cap["bay_fab_01_hours"])
            maint_c = parse_nonneg_decimal_str(cap["bay_maint_01_hours"])
            if fab_c + maint_c != total_c:
                errors.append(f"site_queues[{idx}] bay_fab_01 + bay_maint_01 != total_fab_bay")
            rec_tot = parse_nonneg_decimal_str(rec["total_recurring_fab_bay_hours"])
            rem_full = parse_nonneg_decimal_str(hdr["remaining_full_site_fab_bay_headroom"])
            if max(Decimal("0"), total_c - rec_tot) != rem_full:
                errors.append(f"site_queues[{idx}] remaining_full_site_fab_bay_headroom mismatch")

    try:
        reject_private_location_data(obj, "capIncFabPlan")
    except ConfigError as exc:
        errors.append(str(exc))
    return errors


def _build_fab_bay_capabilities_v4(
    fab_schedule: dict[str, Any],
) -> tuple[list[dict[str, Any]], Decimal]:
    """Derive settlement-004 fabrication_bay capabilities including compact deep-space-ship."""
    site_caps, wo_oce_weekly_hours = _extract_site_fab_capacities(fab_schedule)
    fab_source_ref = "examples/settlement-002/fab-schedule.json"
    compact_sites = ("earth-underwater", "orbital-station", "sky-island")

    compact_hours = {site_caps[sid]["total_weekly"] for sid in compact_sites}
    if len(compact_hours) != 1:
        raise ConfigError(f"expected uniform compact indoor bay hours across {compact_sites}, got {compact_hours}")

    fab_caps = [
        {
            "capability_id": f"{REPO_NAME}:fabrication-bay-earth-terrestrial",
            "hours_per_week": fmt_decimal(site_caps["earth-subsurface"]["total_weekly"]),
            "max_safety_class": "S2_human_in_loop",
            "performer_class": "fabrication_bay",
            "readiness": "R0",
            "site_ids": ["earth-subsurface", "earth-surface-rural-florida"],
            "skills": list(FABRICATION_BAY_SKILLS),
            "source_ref": fab_source_ref,
            "status": "derived",
        },
        {
            "capability_id": f"{REPO_NAME}:fabrication-bay-moon-subsurface",
            "hours_per_week": fmt_decimal(site_caps["moon-subsurface"]["total_weekly"]),
            "max_safety_class": "S2_human_in_loop",
            "performer_class": "fabrication_bay",
            "readiness": "R0",
            "site_ids": ["moon-subsurface"],
            "skills": list(FABRICATION_BAY_SKILLS),
            "source_ref": fab_source_ref,
            "status": "derived",
        },
        {
            "capability_id": f"{REPO_NAME}:fabrication-bay-mars-subsurface",
            "hours_per_week": fmt_decimal(site_caps["mars-subsurface"]["total_weekly"]),
            "max_safety_class": "S2_human_in_loop",
            "performer_class": "fabrication_bay",
            "readiness": "R0",
            "site_ids": ["mars-subsurface"],
            "skills": list(FABRICATION_BAY_SKILLS),
            "source_ref": fab_source_ref,
            "status": "derived",
        },
        {
            "capability_id": f"{REPO_NAME}:fabrication-bay-compact-indoor",
            "hours_per_week": fmt_decimal(compact_hours.pop()),
            "max_safety_class": "S2_human_in_loop",
            "performer_class": "fabrication_bay",
            "readiness": "R0",
            "site_ids": list(compact_sites),
            "skills": list(FABRICATION_BAY_SKILLS),
            "source_ref": fab_source_ref,
            "status": "derived",
        },
        {
            "capability_id": f"{REPO_NAME}:fabrication-bay-deep-space-ship",
            "hours_per_week": fmt_decimal(DEEP_SPACE_WORKSHOP_WEEKLY_HOURS),
            "max_safety_class": "S2_human_in_loop",
            "performer_class": "fabrication_bay",
            "readiness": "R0",
            "site_ids": ["deep-space-ship"],
            "skills": list(DEEP_SPACE_WORKSHOP_SKILLS),
            "source_ref": "examples/settlement-004/cap-inc-fab-plan.json",
            "status": "declared_assumption",
        },
    ]
    return fab_caps, wo_oce_weekly_hours


def build_settlement_004_contribution(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    fab_schedule_path: str | Path | None = None,
    implement_matrix_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = SETTLEMENT_004_CONTRIBUTION_GENERATED_BY,
    verify_repo_source_refs: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build canonical (cap_inc_fab_plan, operations_contribution/2) for settlement-004."""
    base = Path(root)
    scen_path = Path(scenario_path) if scenario_path is not None else (base / "examples/settlement-004/scenario.json")
    fab_path = Path(fab_schedule_path) if fab_schedule_path is not None else (base / "examples/settlement-002/fab-schedule.json")
    matrix_path = (
        Path(implement_matrix_path)
        if implement_matrix_path is not None
        else (base / "examples/settlement-003/implement-matrix.json")
    )

    scenario, scenario_sha, _ = _load_and_verify_scenario_v4(scen_path)
    cap_inc_plan = build_cap_inc_fab_plan(
        base,
        scenario_path=scen_path,
        fab_schedule_path=fab_path,
        implement_matrix_path=matrix_path,
        work_breakdown=work_breakdown,
        quality_gates=quality_gates,
    )
    fab_schedule, _, _ = _load_and_verify_fab_schedule(fab_path)
    implement_matrix, _, _ = _load_and_verify_implement_matrix(matrix_path)
    fab_capabilities, wo_oce_weekly_hours = _build_fab_bay_capabilities_v4(fab_schedule)

    earth_equipment_hours = implement_matrix["summary"]["total_farm_duty_hours_per_week"]

    capabilities: list[dict[str, Any]] = [
        {
            "capability_id": f"{REPO_NAME}:ctl01-construction-equipment",
            "hours_per_week": earth_equipment_hours,
            "max_safety_class": "S2_human_in_loop",
            "performer_class": "construction_equipment",
            "readiness": "R0",
            "site_ids": list(EARTH_OPERATIONAL_SITES),
            "skills": list(CONSTRUCTION_EQUIPMENT_SKILLS),
            "source_ref": "examples/settlement-003/implement-matrix.json",
            "status": "declared_assumption",
        },
        *fab_capabilities,
    ]

    tasks: list[dict[str, Any]] = [
        {
            "hours_per_week": fmt_decimal(wo_oce_weekly_hours),
            "longevity_hallmarks": [],
            "required_skills": ["machine_maintenance"],
            "safety_class": "S2_human_in_loop",
            "site_ids": list(EARTH_OPERATIONAL_SITES),
            "source_ref": "examples/settlement-002/fab-schedule.json",
            "status": "derived",
            "task_id": f"{REPO_NAME}:ctl01-fleet-preventive-maintenance",
            "title": "OCE-CTL-01 (BF-001) preventive mechanical, hydraulic, and battery-isolation maintenance (WO-OCE-001 / SVC-001..SVC-020)",
            "zone_id": ZONE_ID,
        },
        {
            "hours_per_week": fmt_decimal(Decimal("2.5")),
            "longevity_hallmarks": [],
            "required_skills": ["machine_maintenance"],
            "safety_class": "S2_human_in_loop",
            "site_ids": list(EARTH_OPERATIONAL_SITES),
            "source_ref": "maintenance/ctl01/service-intervals.json",
            "status": "declared_assumption",
            "task_id": f"{REPO_NAME}:ctl01-implement-coupler-inspection",
            "title": "CTL-01 quick-attach coupler, implement wear-parts, and hydraulic-line inspection (SVC-004 / SVC-010 / PR-006)",
            "zone_id": ZONE_ID,
        },
        {
            "hours_per_week": fmt_decimal(DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS),
            "longevity_hallmarks": [],
            "required_skills": ["machine_maintenance"],
            "safety_class": "S2_human_in_loop",
            "site_ids": ["deep-space-ship"],
            "source_ref": "examples/settlement-004/cap-inc-fab-plan.json",
            "status": "declared_assumption",
            "task_id": f"{REPO_NAME}:deep-space-workshop-printer-maintenance",
            "title": "Deep-space zero-g enclosed additive printer, particulate containment, and compact spares-bay maintenance",
            "zone_id": ZONE_ID,
        },
        {
            "hours_per_week": fmt_decimal(Decimal("3.5")),
            "longevity_hallmarks": [],
            "required_skills": ["machine_maintenance"],
            "safety_class": "S2_human_in_loop",
            "site_ids": list(EARTH_OPERATIONAL_SITES),
            "source_ref": "examples/settlement-002/fab-schedule.json",
            "status": "declared_assumption",
            "task_id": f"{REPO_NAME}:fabrication-bay-tooling-maintenance",
            "title": "Fabrication-bay machine-tool calibration, bench lockout inspection, and fixture maintenance",
            "zone_id": ZONE_ID,
        },
    ]

    contribution = canonicalize_contribution(
        {
            "schema": CONTRIBUTION_SCHEMA,
            "scenario_id": scenario["scenario_id"],
            "scenario_sha256": scenario_sha,
            "repo": REPO_NAME,
            "zone_id": ZONE_ID,
            "generated_by": generated_by,
            "disclaimer": (
                "AI-assisted personal hobby and learning operations contribution for "
                "open-construction-equipment (settlement-004, zone fabrication-yard). All OCE-CTL-01 "
                "construction_equipment capacities, fabrication_bay hours derived from "
                "examples/settlement-002/fab-schedule.json, the compact 14 h/wk deep-space-ship zero-g "
                "additive/small-bench workshop allowance (NO heavy welding or earthmoving), CAP-INC "
                "workshop queue timelines in examples/settlement-004/cap-inc-fab-plan.json, and "
                "maintenance tasks are synthetic and illustrative (all OCE hardware R0 concept only). "
                "BG-001..015 remain UNRESOLVED, lifecycle gates G0-G7 remain not_met, sustainability "
                "remains not_assessed, physical_flight_ready remains false, and habitability_assessed "
                "remains false. Moon/Mars CTL-01 earthmoving remains R0 exploratory only in "
                "docs/settlement-003.md and is excluded from active construction_equipment capability "
                "sites. No flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or "
                "construction readiness is claimed."
            ),
            "tasks": tasks,
            "capabilities": capabilities,
            "longevity_links": [],
            "longevity_note": (
                "open-construction-equipment models conceptual earthmoving equipment "
                "(OCE-CTL-01 / BF-001), blocked BUNKER-01 work-breakdown support, multi-site "
                "fabrication/maintenance bay schedules, and CAP-INC/spares workshop queue plans "
                "(including non-sterile open-perfusion-rig syringe_carriage additive slots where "
                "sterile_fluid_path=false) rather than biological aging hallmarks directly; longevity "
                "evidence links with evidence_depth grades are authored in the bio-lab, "
                "gene-editing-evidence, medical-research, neonatal-support-research, and "
                "training-center repositories."
            ),
            "gates": [
                "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
                "Lifecycle gates G0-G7 remain not_met (human_signoff_present=false, fabricationRelease=false, physical_operation_authorized=false, physicalValidationPerformed=false).",
                "All OCE hardware platforms, CTL-01 attachments, fabrication-bay models, and CAP-INC-01..06 workshop build batches remain R0 concept only (open-perfusion-rig syringe_carriage and follow-me-drone-agent printable parts remain unprinted R2 slicer estimates with measured=false and sterile_fluid_path=false); no flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or construction readiness is claimed.",
                "Sustainability remains not_assessed across all 9 settlement-004 sites; workshop consumable and fabricated part masses remain null (not_assessed).",
                "deep-space-ship enters comparative_transit_ledger operations bookkeeping with a compact 14 h/wk R0 declared_assumption zero-g additive-printing and small-bench maintenance workshop allowance (machining_welding and earthmoving strictly excluded; physical_flight_ready=false, habitability_assessed=false); Moon and Mars CTL-01 earthmoving remains R0 exploratory only (docs/settlement-003.md), not active construction_equipment capability sites.",
                "One-time BUNKER-01 construction energy (246 kWh modeled subtotal; 14 work packages and BF-006 remain null/UNKNOWN) is strictly excluded from recurring weekly operations, and one-time CAP-INC-01..06 / drone kit build hours (examples/settlement-004/cap-inc-fab-plan.json) remain separate from recurring weekly task demand.",
                "Owner review of synthetic settlement-004 CAP-INC workshop queue plan and operations contribution pending (AI-assisted personal hobby and learning prototype; not owner-supplied requirements).",
            ],
            "dependencies": [
                {
                    "on_repo": "aerial-workload-study",
                    "reason": "BUNKER-01 work-package dependency graph verification (compare-bunker-schedule) and corridor survey coordination.",
                },
                {
                    "on_repo": "follow-me-drone-agent",
                    "reason": "Yard and rural-Florida field-site aerial spot inspection, unprinted R2 drone bench/mount spares (cad/parts.json, WO-DRN-001 / WO-DRN-002), and CAP01-PART-03 calibration dock slot alignment.",
                },
                {
                    "on_repo": "habitat-resource-sandbox",
                    "reason": "Settlement-004 operations scenario contract (settlement_004_contract.py), multi-site electrical bus and crew capacity ledgers, comparative 5/5 deep-space-ship ledgers, and life-support fabrication-bay work orders (WO-LS-001, WO-LS-002).",
                },
                {
                    "on_repo": "humanoid-robotics",
                    "reason": "Supervised humanoid-concept material handoff interfaces (RI-015, RI-019, RI-020), recurring wear-part spares (WO-ROB-001, WO-ROB-002), and one-time CAP-INC-01..06 (373 h) workshop queue coupling in examples/settlement-004/cap-inc-fab-plan.json.",
                },
                {
                    "on_repo": "open-perfusion-rig",
                    "reason": "Bio-lab recurring syringe_carriage additive print slot (0.82 h/wk across 6 enclosed sites, R2 slicer estimate, measured=false, sterile_fluid_path=false) coupled in examples/settlement-004/cap-inc-fab-plan.json.",
                },
                {
                    "on_repo": "rural-florida-agriculture",
                    "reason": "Rural Florida surface farm field-site (earth-surface-rural-florida) implement-matrix task alignment and irrigation-fixture fabrication (WO-FRM-001 plus CAP-INC-03/CAP-INC-05 fixture slots).",
                },
                {
                    "on_repo": "uniStemCourseSimulators",
                    "reason": "Operator safety-boundary, lockout/tagout (PR-002), implement inspection (PR-006), and fabrication-bay training simulations.",
                },
            ],
        }
    )

    repo_root_for_check = base if verify_repo_source_refs else None
    errors = validate_contribution(contribution, scenario, scenario_sha, repo_root=repo_root_for_check)
    if errors:
        raise ConfigError("built invalid settlement-004 contribution: " + "; ".join(errors))
    reject_private_location_data(contribution, "settlement004Contribution")
    return cap_inc_plan, contribution


def write_cap_inc_fab_plan(plan: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF cap-inc-fab-plan/1 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(plan)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_settlement_004_contribution(contribution: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF operations-contribution/2 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(contribution)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_cap_inc_fab_plan_outputs(plan: dict[str, Any], output_dir: str | Path) -> Path:
    """Write canonical result.json into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    _check_safe_output_path(result_path)
    result_path.write_bytes(canonical_json_bytes(plan))
    return result_path


def write_settlement_004_outputs(
    cap_inc_plan: dict[str, Any],
    contribution: dict[str, Any],
    output_dir: str | Path,
) -> tuple[Path, Path]:
    """Write canonical result.json (operations-contribution/2) and cap-inc-fab-plan.json into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    plan_path = destination / "cap-inc-fab-plan.json"
    for path in (result_path, plan_path):
        _check_safe_output_path(path)
    result_path.write_bytes(canonical_json_bytes(contribution))
    plan_path.write_bytes(canonical_json_bytes(cap_inc_plan))
    return result_path, plan_path


__all__ = [
    "ATMOSPHERIC_DRONE_SITES",
    "CAP_INC_FAB_PLAN_GENERATED_BY",
    "CAP_INC_FAB_PLAN_SCHEMA",
    "CAP_INC_SPECS",
    "DEDICATED_FAB_WORK_ORDERS",
    "DEEP_SPACE_ADDITIVE_SLOT_WEEKLY_HOURS",
    "DEEP_SPACE_BENCH_MAINT_SLOT_WEEKLY_HOURS",
    "DEEP_SPACE_EXCLUDED_SKILLS",
    "DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS",
    "DEEP_SPACE_WORKSHOP_SKILLS",
    "DEEP_SPACE_WORKSHOP_WEEKLY_HOURS",
    "DRONE_PRINTABLE_PART_SPECS",
    "ENCLOSED_SITES",
    "PERFUSION_SYRINGE_CARRIAGE_HOURS_PER_WEEK",
    "PINNED_DRONE_PARTS_BYTES",
    "PINNED_DRONE_PARTS_SHA256",
    "PINNED_DRONE_READINESS_BYTES",
    "PINNED_DRONE_READINESS_SHA256",
    "PINNED_HUMANOID_ROADMAP_BYTES",
    "PINNED_HUMANOID_ROADMAP_SHA256",
    "PINNED_PERFUSION_READINESS_BYTES",
    "PINNED_PERFUSION_READINESS_SHA256",
    "PINNED_SCENARIO_V4_BYTES",
    "PINNED_SCENARIO_V4_SHA256",
    "PINNED_VENDORED_CONTRACT_V4_BYTES",
    "PINNED_VENDORED_CONTRACT_V4_SHA256",
    "SETTLEMENT_004_CONTRIBUTION_GENERATED_BY",
    "SEVEN_ACTIVE_WORKSHOP_SITES",
    "build_cap_inc_fab_plan",
    "build_settlement_004_contribution",
    "canonical_json",
    "canonical_json_bytes",
    "validate_cap_inc_fab_plan",
    "write_cap_inc_fab_plan",
    "write_cap_inc_fab_plan_outputs",
    "write_settlement_004_contribution",
    "write_settlement_004_outputs",
]

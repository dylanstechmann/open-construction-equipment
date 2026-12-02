# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-005 Phase 4.1 unified CAP-INC & cross-repo workshop fabrication plan (v2).

AI-assisted personal hobby and learning module coupling ``open-construction-equipment``'s
multi-site ``fabrication_bay`` weekly capacities (``examples/settlement-002/fab-schedule.json``)
plus the compact ``deep-space-ship`` onboard zero-g workshop allowance (``14 h/wk``, ``R0``
``declared_assumption``, strictly enclosed additive printing + small bench maintenance, NO
heavy welding or earthmoving) directly against:

- **Phase-3 Hub allocation recurring ``fabrication_bay`` load** parsed verbatim from the
  vendored ``examples/settlement-005/allocation/task-assignments.csv`` (eliminating stale
  hardcoded ``settlement-003`` maintenance tables across all 9 sites; ``48.152354 h/wk``
  comparative sum matching ``allocation.json`` verbatim),
- **Unified ``WO-DRN-001`` (``3.5 h/wk``) coupling** with ``follow-me-drone-agent``'s
  ``examples/settlement-005/spares-fab-coupling-v2.json``:
  - Recurring steady-state weekly drone spares (``3.019618 h/wk`` Phase-3 envelope ->
    ``0.480382 h/wk`` remaining ``WO-DRN-001`` headroom; duty-scaled ``3.019618`` Earth /
    ``2.588244`` FL / ``1.509809`` Sky with ``0.480382`` / ``0.911756`` / ``1.990191 h/wk``
    headroom), cleanly separated from
  - The one-time pre-operations 4-part CAD commissioning kit (``5.569722 h`` print +
    ``4 x 0.25 = 1 h`` setup = ``6.569722 h/kit``; ``1.877063 wk`` inside pre-ops
    ``3.5 h/wk`` ``WO-DRN-001``; ``19.709167 h`` 3-site study sum),
- **Retired bio-lab perfusion removal:** retired ``open-perfusion-rig`` (``0.82 h/wk``
  ``syringe_carriage``) is dropped from active demand, restoring ``WO-LS-001`` to its full
  ``5.25 h/wk`` across all 6 enclosed habitat sites, and
- **Active 4-increment ``CAP-INC`` one-time build queue** (``CAP-INC-01``, ``CAP-INC-02``,
  ``CAP-INC-03``, ``CAP-INC-05``; retired ``CAP-INC-04`` and ``CAP-INC-06`` dropped):
  ``301 h`` across the 7 roadmap sites (``45 h`` x 6 enclosed + ``31 h`` Florida;
  ``161 h`` ``additive_fabrication`` + ``140 h`` ``machining_welding``), plus optional
  ``+45 h`` for ``deep-space-ship`` (``346 h`` 8-site total, with ``21 h``
  ``machining_welding`` strictly requiring pre-launch fabrication/cargo manifest).

All OCE hardware, attachments, workshop schedules, zero-g workshop allowances, and ``CAP-INC``
build queues remain strictly ``R0`` concept only: ``BG-001..015`` remain UNRESOLVED, lifecycle
gates ``G0-G7`` remain ``not_met``, ``sustainability`` remains ``not_assessed``,
``simulation_only=true``, ``fabricationRelease=false``, ``constructionAuthorized=false``,
``constructionBlocked=true``, ``nonHabitable=true``, ``physical_operation_authorized=false``,
``physicalValidationPerformed=false``, ``physical_flight_ready=false``, and
``habitability_assessed=false``.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from typing import Any

from .bunker import gate_evidence_ledger_export, load_bunker_registers
from .config import ConfigError
from .geohazard_rural import reject_private_location_data
from .settlement import REPO_NAME, ZONE_ID, _check_safe_output_path
from .settlement_003 import EXPECTED_FAB_SCHEDULE_ACTIVE_SITES, FABRICATION_BAY_SKILLS
from .settlement_004 import (
    ATMOSPHERIC_DRONE_SITES,
    CAP_INC_SPECS as SETTLEMENT_004_CAP_INC_SPECS,
    DEDICATED_FAB_WORK_ORDERS,
    DEEP_SPACE_ADDITIVE_SLOT_WEEKLY_HOURS,
    DEEP_SPACE_BENCH_MAINT_SLOT_WEEKLY_HOURS,
    DEEP_SPACE_EXCLUDED_SKILLS,
    DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS,
    DEEP_SPACE_WORKSHOP_SKILLS,
    DEEP_SPACE_WORKSHOP_WEEKLY_HOURS,
    DRONE_PRINTABLE_PART_SPECS,
    ENCLOSED_SITES,
    SEVEN_ACTIVE_WORKSHOP_SITES,
    SLOT_CATEGORY_TO_WORK_ORDER,
    CapIncSpec,
    _extract_site_fab_capacities,
)
from .settlement_005 import (
    PINNED_SCENARIO_V5_BYTES,
    PINNED_SCENARIO_V5_SHA256,
    RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS,
    WO_LS_001_RESTORED_WEEKLY_HOURS,
    _load_and_verify_deep_space_workshop_source,
    _load_and_verify_scenario_v5,
)
from .settlement_005_contract import (
    ContractError,
    canonical_json,
    canonical_json_bytes,
    fmt_decimal,
    load_strict_json,
    parse_nonneg_decimal_str,
    sha256_bytes,
)

CAP_INC_FAB_PLAN_V2_SCHEMA = "open-construction-equipment/cap-inc-fab-plan/2"
CAP_INC_FAB_PLAN_V2_SCHEMA_VERSION = "2.0.0"

# Frozen Phase-3 Hub allocation inputs (habitat-resource-sandbox commit 77cce813e8e77cc1556fadc1c169bbdbab8464cf).
PINNED_HUB_PHASE3_COMMIT = "77cce813e8e77cc1556fadc1c169bbdbab8464cf"
PINNED_PHASE3_TASK_ASSIGNMENTS_BYTES = 72746
PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256 = (
    "53bc0da4604d6d0ed819a8c43081c2b4ace4355119e4f27325ba81db85c9475f"
)
PINNED_PHASE3_ALLOCATION_JSON_BYTES = 1468270
PINNED_PHASE3_ALLOCATION_JSON_SHA256 = (
    "9fb0aadcd290c60f155ef4da096dcb9b797b63fb6bf743c3ead6e6d26f18d178"
)

# Frozen Phase-2.5c follow-me-drone-agent spares coupling v2 reference (commit 5bf9cc7c28).
PINNED_DRONE_PHASE25C_COMMIT = "5bf9cc7c28"
PINNED_DRONE_SPARES_COUPLING_V2_BYTES = 39723
PINNED_DRONE_SPARES_COUPLING_V2_SHA256 = (
    "86b1d10caa1b3d91f9a72b886e94db34b03c4b8bec3fc3ad296bf32bd3f6a18e"
)

# Frozen humanoid-robotics capability roadmap baseline pin.
PINNED_HUMANOID_ROADMAP_BYTES = 51697
PINNED_HUMANOID_ROADMAP_SHA256 = (
    "ab1434ba09064fe0dbc0df20cedf1034f9dba9afd232d2c0e269aa2d592ebae4"
)

CAP_INC_FAB_PLAN_V2_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment cap-inc-fab-plan-v2 "
    "--scenario examples/settlement-005/scenario.json "
    "--task-assignments examples/settlement-005/allocation/task-assignments.csv "
    "--out examples/settlement-005/cap-inc-fab-plan-v2.json"
)

REQUIRED_TASK_ASSIGNMENTS_COLUMNS: tuple[str, ...] = (
    "site_id",
    "task_id",
    "repo",
    "zone_id",
    "safety_class",
    "required_skills",
    "longevity_hallmarks",
    "demand_hours",
    "automated_hours",
    "crew_hours",
    "unallocated_hours",
    "assigned_capabilities",
    "assigned_performer_classes",
)

ACTIVE_CAP_INC_IDS: tuple[str, ...] = (
    "CAP-INC-01",
    "CAP-INC-02",
    "CAP-INC-03",
    "CAP-INC-05",
)
# Priority order matching Phase-3 settlement-005 humanoid_skill_gaps ranked crew hours:
# 1: instrument_operation (86.5 h/wk), 2: planting_harvesting (61 h/wk),
# 3: liquid_handling (44 h/wk), 4: irrigation_maintenance (30 h/wk).
ACTIVE_CAP_INC_PRIORITY_META: dict[str, tuple[int, str]] = {
    "CAP-INC-01": (1, "86.5"),
    "CAP-INC-03": (2, "61"),
    "CAP-INC-02": (3, "44"),
    "CAP-INC-05": (4, "30"),
}
RETIRED_CAP_INC_IDS: tuple[str, ...] = ("CAP-INC-04", "CAP-INC-06")

ACTIVE_CAP_INC_SPECS: tuple[CapIncSpec, ...] = tuple(
    sorted(
        (spec for spec in SETTLEMENT_004_CAP_INC_SPECS if spec.increment_id in ACTIVE_CAP_INC_IDS),
        key=lambda item: ACTIVE_CAP_INC_PRIORITY_META[item.increment_id][0],
    )
)

DRONE_RECURRING_TASK_ID = "follow-me-drone-agent:airframe-and-mount-spare-printing"
DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS = Decimal("3.5")
DRONE_SETUP_HOURS_PER_JOB = Decimal("0.25")
DRONE_BOM_PRINT_RATE_G_PER_HOUR = Decimal("15")
DRONE_WASTE_HIGH_FACTOR = Decimal("1.2")

DRONE_CAD_REPLENISHMENT_CYCLES_WEEKS: dict[str, int] = {
    "flex_test_bars": 12,
    "fit_gauge": 12,
    "thrust_stand": 12,
    "tag_enclosure": 8,
}
DRONE_CAD_COMMISSIONING_ORDER: dict[str, int] = {
    "flex_test_bars": 1,
    "fit_gauge": 2,
    "thrust_stand": 3,
    "tag_enclosure": 4,
}
DRONE_CAD_PART_ROLES: dict[str, str] = {
    "flex_test_bars": "material_spool_flexural_qualification",
    "fit_gauge": "bench_fastener_clearance_qualification",
    "thrust_stand": "bench_motor_and_mount_qualification_jig",
    "tag_enclosure": "rider_companion_tag_enclosure_and_mount",
}

DRONE_SITE_FLIGHT_HOURS_PER_WEEK: dict[str, Decimal] = {
    "earth-subsurface": Decimal("14"),
    "earth-surface-rural-florida": Decimal("12"),
    "sky-island": Decimal("7"),
}
DRONE_BASELINE_FLIGHT_HOURS_PER_WEEK = Decimal("14")


@dataclass(frozen=True)
class DroneBomSpareSpec:
    part_id: str
    name: str
    part_role: str
    material_input_key: str
    nominal_grams: Decimal
    replenishment_cycle_weeks: int
    source_ref: str


DRONE_BOM_SPARE_SPECS: tuple[DroneBomSpareSpec, ...] = (
    DroneBomSpareSpec(
        part_id="frame_printed_petg",
        name="Printed frame (PETG), from materials",
        part_role="airframe_petg_chassis_spare",
        material_input_key="petg_per_kg",
        nominal_grams=Decimal("150"),
        replenishment_cycle_weeks=8,
        source_ref="bom/catalog.json:frame_printed_petg",
    ),
    DroneBomSpareSpec(
        part_id="guard_printed_set",
        name="Printed prop guards (set of four), from materials",
        part_role="airframe_propeller_guard_set_spare",
        material_input_key="petg_per_kg",
        nominal_grams=Decimal("30"),
        replenishment_cycle_weeks=4,
        source_ref="bom/catalog.json:guard_printed_set",
    ),
    DroneBomSpareSpec(
        part_id="cam_mount_printed",
        name="Printed camera mount, from materials",
        part_role="optical_camera_mount_spare",
        material_input_key="pla_per_kg",
        nominal_grams=Decimal("30"),
        replenishment_cycle_weeks=4,
        source_ref="bom/catalog.json:cam_mount_printed",
    ),
)


def _ceil_int(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _verify_unresolved_bunker_gates_v2(
    root: Path,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
) -> dict[str, Any]:
    wb_path = Path(work_breakdown) if work_breakdown is not None else (
        root / "projects/bunker01/construction/work-breakdown.csv"
    )
    qg_path = Path(quality_gates) if quality_gates is not None else (
        root / "projects/bunker01/construction/quality-gates.csv"
    )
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
            "BUNKER-01 human gates BG-001..BG-015 must all remain UNRESOLVED; "
            "refusing to emit settlement-005 cap-inc-fab-plan-v2"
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


def _load_and_verify_fab_schedule_v2(fab_schedule_path: Path) -> tuple[dict[str, Any], str, int]:
    try:
        doc, raw = load_strict_json(fab_schedule_path)
    except (OSError, ContractError) as exc:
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


def _load_and_verify_implement_matrix_v2(implement_matrix_path: Path) -> tuple[dict[str, Any], str, int]:
    try:
        doc, raw = load_strict_json(implement_matrix_path)
    except (OSError, ContractError) as exc:
        raise ConfigError(f"failed to load implement-matrix {implement_matrix_path}: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != "open-construction-equipment/implement-matrix/1":
        raise ConfigError(f"unexpected implement-matrix schema in {implement_matrix_path}")
    if doc.get("readiness") != "R0" or doc.get("simulation_only") is not True or doc.get("fabricationRelease") is not False:
        raise ConfigError("implement-matrix must remain R0, simulation_only=true, fabricationRelease=false")
    return doc, sha256_bytes(raw), len(raw)


def _parse_phase3_task_assignments(
    csv_path: Path,
    declared_sites: set[str],
    retired_repos: set[str],
) -> tuple[dict[str, dict[str, Any]], dict[str, Any], str, int]:
    """Parse Phase-3 task-assignments.csv directly for recurring fabrication_bay demand per site."""
    try:
        raw = csv_path.read_bytes()
    except OSError as exc:
        raise ConfigError(f"failed to read Phase-3 task-assignments CSV {csv_path}: {exc}") from exc
    csv_sha = sha256_bytes(raw)
    csv_bytes = len(raw)

    try:
        text = raw.decode("utf-8")
        reader = csv.DictReader(text.splitlines(), strict=True)
        fieldnames = tuple(reader.fieldnames or ())
        if fieldnames != REQUIRED_TASK_ASSIGNMENTS_COLUMNS:
            raise ConfigError(
                f"unexpected task-assignments.csv columns in {csv_path}: "
                f"expected {REQUIRED_TASK_ASSIGNMENTS_COLUMNS}, got {fieldnames}"
            )
        rows = list(reader)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ConfigError(f"malformed CSV in {csv_path}: {exc}") from exc

    if not rows:
        raise ConfigError(f"task-assignments.csv has zero rows: {csv_path}")

    per_site: dict[str, dict[str, Any]] = {
        sid: {
            "total_fab_bay": Decimal("0"),
            "total_additive": Decimal("0"),
            "humanoid_recurring_spares": Decimal("0"),
            "drone_recurring_spares": Decimal("0"),
            "other_additive": Decimal("0"),
            "machine_maintenance": Decimal("0"),
            "tasks": [],
        }
        for sid in sorted(declared_sites)
    }

    ds_printer_maint_performers: list[str] = []
    seen_sites: set[str] = set()

    for line_no, row in enumerate(rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"row {line_no} in {csv_path} has ragged columns")
        sid = row["site_id"].strip()
        if sid not in declared_sites:
            raise ConfigError(f"row {line_no} in {csv_path} references undeclared site_id {sid!r}")
        seen_sites.add(sid)

        repo = row["repo"].strip()
        if repo in retired_repos:
            raise ConfigError(
                f"row {line_no} in {csv_path} contains retired repository {repo!r}; "
                "refusing to incorporate retired demand"
            )

        task_id = row["task_id"].strip()
        perfs = [p.strip() for p in row["assigned_performer_classes"].split(";") if p.strip()]
        skills = [s.strip() for s in row["required_skills"].split(";") if s.strip()]

        if sid == "deep-space-ship" and task_id == f"{REPO_NAME}:deep-space-workshop-printer-maintenance":
            ds_printer_maint_performers = list(perfs)

        if "fabrication_bay" not in perfs:
            continue

        cap_entries = [c.strip() for c in row["assigned_capabilities"].split(";") if c.strip()]
        fab_hours = Decimal("0")
        matched_caps: list[str] = []
        for entry in cap_entries:
            if "=" not in entry:
                raise ConfigError(f"row {line_no} in {csv_path} has invalid assigned_capabilities token {entry!r}")
            cap_id, hours_str = entry.rsplit("=", 1)
            if cap_id.startswith(f"{REPO_NAME}:fabrication-bay-"):
                hours_val = parse_nonneg_decimal_str(hours_str)
                fab_hours += hours_val
                matched_caps.append(cap_id)

        if fab_hours <= 0 or not matched_caps:
            raise ConfigError(
                f"row {line_no} ({task_id} @ {sid}) lists performer_class fabrication_bay "
                "without positive open-construction-equipment:fabrication-bay-* hours"
            )

        site_acc = per_site[sid]
        site_acc["total_fab_bay"] += fab_hours

        if "additive_fabrication" in skills:
            station_bucket = "BAY-FAB-01"
            site_acc["total_additive"] += fab_hours
            if repo == "humanoid-robotics":
                site_acc["humanoid_recurring_spares"] += fab_hours
            elif repo == "follow-me-drone-agent":
                site_acc["drone_recurring_spares"] += fab_hours
            else:
                site_acc["other_additive"] += fab_hours
        else:
            station_bucket = "BAY-MAINT-01"
            site_acc["machine_maintenance"] += fab_hours

        site_acc["tasks"].append(
            {
                "assigned_capability_id": matched_caps[0] if len(matched_caps) == 1 else ";".join(matched_caps),
                "hours_per_week": fmt_decimal(fab_hours),
                "oce_station_bucket": station_bucket,
                "repo": repo,
                "required_skills": skills,
                "task_id": task_id,
                "zone_id": row["zone_id"].strip(),
            }
        )

    missing_sites = sorted(declared_sites - seen_sites)
    if missing_sites:
        raise ConfigError(f"task-assignments.csv missing sites: {', '.join(missing_sites)}")

    for sid in per_site:
        per_site[sid]["tasks"].sort(key=lambda item: item["task_id"])

    meta = {
        "row_count": len(rows),
        "deep_space_printer_maint_performer_classes": ds_printer_maint_performers,
    }
    return per_site, meta, csv_sha, csv_bytes


def _build_drone_coupling_catalog() -> tuple[dict[str, Any], dict[str, Any]]:
    """Compute exact follow-me-drone-agent WO-DRN-001 recurring and one-time streams."""
    cad_recurring_rows: list[dict[str, Any]] = []
    cad_commissioning_rows: list[dict[str, Any]] = []

    cad_kit_seconds = 0
    cad_kit_grams = Decimal("0")
    cad_kit_print_hours = Decimal("0")
    cad_kit_setup_hours = Decimal("0")
    cad_kit_bay_hours = Decimal("0")

    cad_weekly_print = Decimal("0")
    cad_weekly_setup = Decimal("0")
    cad_weekly_bay = Decimal("0")
    cad_weekly_nom_grams = Decimal("0")
    cad_weekly_waste_grams = Decimal("0")

    ordered_cad = sorted(
        DRONE_PRINTABLE_PART_SPECS,
        key=lambda spec: DRONE_CAD_COMMISSIONING_ORDER[spec.part_id],
    )
    for part in ordered_cad:
        cyc = DRONE_CAD_REPLENISHMENT_CYCLES_WEEKS[part.part_id]
        print_h = Decimal(part.estimated_seconds) / Decimal(3600)
        setup_h = DRONE_SETUP_HOURS_PER_JOB
        job_bay_h = print_h + setup_h
        wk_print = print_h / Decimal(cyc)
        wk_setup = setup_h / Decimal(cyc)
        wk_bay = job_bay_h / Decimal(cyc)
        wk_nom_g = part.estimated_grams / Decimal(cyc)
        wk_waste_g = wk_nom_g * DRONE_WASTE_HIGH_FACTOR

        cad_kit_seconds += part.estimated_seconds
        cad_kit_grams += part.estimated_grams
        cad_kit_print_hours += print_h
        cad_kit_setup_hours += setup_h
        cad_kit_bay_hours += job_bay_h

        cad_weekly_print += wk_print
        cad_weekly_setup += wk_setup
        cad_weekly_bay += wk_bay
        cad_weekly_nom_grams += wk_nom_g
        cad_weekly_waste_grams += wk_waste_g

        cad_recurring_rows.append(
            {
                "file": part.file,
                "gate": part.gate,
                "is_flight_part": False,
                "material_slicer_assumed": part.material,
                "measured": False,
                "oce_slot_category": "drone_airframe_and_mount_spares",
                "oce_work_order_id": "WO-DRN-001",
                "owner_measurement_pending": True,
                "part_id": part.part_id,
                "part_role": DRONE_CAD_PART_ROLES[part.part_id],
                "print_hours_per_job": fmt_decimal(print_h),
                "r2_slicer_grams": fmt_decimal(part.estimated_grams),
                "r2_slicer_seconds": part.estimated_seconds,
                "r3_printed": False,
                "r4_tested": False,
                "r5_released": False,
                "readiness": "R2",
                "replenishment_cycle_weeks": cyc,
                "setup_hours_per_job": fmt_decimal(setup_h),
                "status": part.status,
                "title": part.title,
                "total_bay_hours_per_job": fmt_decimal(job_bay_h),
                "weekly_bay_hours_baseline": fmt_decimal(wk_bay),
                "weekly_nominal_grams_baseline": fmt_decimal(wk_nom_g),
                "weekly_print_only_hours_baseline": fmt_decimal(wk_print),
                "weekly_setup_hours_baseline": fmt_decimal(wk_setup),
                "weekly_with_waste_grams_baseline": fmt_decimal(wk_waste_g),
            }
        )
        cad_commissioning_rows.append(
            {
                "file": part.file,
                "is_flight_part": False,
                "material_slicer_assumed": part.material,
                "measured": False,
                "owner_measurement_pending": True,
                "part_id": part.part_id,
                "print_only_hours": fmt_decimal(print_h),
                "r2_slicer_grams": fmt_decimal(part.estimated_grams),
                "r2_slicer_seconds": part.estimated_seconds,
                "r3_printed": False,
                "r4_tested": False,
                "r5_released": False,
                "readiness": "R2",
                "sequence_order": DRONE_CAD_COMMISSIONING_ORDER[part.part_id],
                "setup_hours": fmt_decimal(setup_h),
                "setup_inclusive_bay_hours": fmt_decimal(job_bay_h),
                "status": part.status,
                "title": part.title,
            }
        )

    bom_recurring_rows: list[dict[str, Any]] = []
    bom_weekly_print = Decimal("0")
    bom_weekly_setup = Decimal("0")
    bom_weekly_bay = Decimal("0")
    bom_weekly_nom_grams = Decimal("0")
    bom_weekly_waste_grams = Decimal("0")

    for spec in DRONE_BOM_SPARE_SPECS:
        print_h = spec.nominal_grams / DRONE_BOM_PRINT_RATE_G_PER_HOUR
        setup_h = DRONE_SETUP_HOURS_PER_JOB
        job_bay_h = print_h + setup_h
        cyc_dec = Decimal(spec.replenishment_cycle_weeks)
        wk_print = print_h / cyc_dec
        wk_setup = setup_h / cyc_dec
        wk_bay = job_bay_h / cyc_dec
        wk_nom_g = spec.nominal_grams / cyc_dec
        wk_waste_g = wk_nom_g * DRONE_WASTE_HIGH_FACTOR

        bom_weekly_print += wk_print
        bom_weekly_setup += wk_setup
        bom_weekly_bay += wk_bay
        bom_weekly_nom_grams += wk_nom_g
        bom_weekly_waste_grams += wk_waste_g

        bom_recurring_rows.append(
            {
                "cad_modeled": False,
                "is_flight_part": False,
                "material_input_key": spec.material_input_key,
                "measured": False,
                "name": spec.name,
                "nominal_grams": fmt_decimal(spec.nominal_grams),
                "oce_slot_category": "drone_airframe_and_mount_spares",
                "oce_work_order_id": "WO-DRN-001",
                "part_id": spec.part_id,
                "part_role": spec.part_role,
                "print_hours_per_job": fmt_decimal(print_h),
                "readiness": "R0",
                "replenishment_cycle_weeks": spec.replenishment_cycle_weeks,
                "setup_hours_per_job": fmt_decimal(setup_h),
                "source_ref": spec.source_ref,
                "status": "unprinted",
                "total_bay_hours_per_job": fmt_decimal(job_bay_h),
                "weekly_bay_hours_baseline": fmt_decimal(wk_bay),
                "weekly_nominal_grams_baseline": fmt_decimal(wk_nom_g),
                "weekly_print_only_hours_baseline": fmt_decimal(wk_print),
                "weekly_setup_hours_baseline": fmt_decimal(wk_setup),
                "weekly_with_waste_grams_baseline": fmt_decimal(wk_waste_g),
            }
        )

    combined_weekly_print = cad_weekly_print + bom_weekly_print
    combined_weekly_setup = cad_weekly_setup + bom_weekly_setup
    combined_weekly_bay_exact = cad_weekly_bay + bom_weekly_bay
    combined_weekly_bay_rounded = Decimal(fmt_decimal(combined_weekly_bay_exact))
    envelope_headroom = DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS - combined_weekly_bay_rounded
    envelope_util_frac = combined_weekly_bay_rounded / DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS

    per_site_duty_rows: list[dict[str, Any]] = []
    duty_scaled_by_site: dict[str, Decimal] = {}
    duty_headroom_by_site: dict[str, Decimal] = {}
    for sid in ATMOSPHERIC_DRONE_SITES:
        flight_h = DRONE_SITE_FLIGHT_HOURS_PER_WEEK[sid]
        scale = flight_h / DRONE_BASELINE_FLIGHT_HOURS_PER_WEEK
        scaled_h = Decimal(fmt_decimal(combined_weekly_bay_exact * scale))
        scaled_hdr = DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS - scaled_h
        duty_scaled_by_site[sid] = scaled_h
        duty_headroom_by_site[sid] = scaled_hdr
        per_site_duty_rows.append(
            {
                "drone_flight_hours_per_week": fmt_decimal(flight_h),
                "duty_scale_vs_earth_subsurface": fmt_decimal(scale),
                "duty_scaled_headroom_hours_per_week": fmt_decimal(scaled_hdr),
                "duty_scaled_hours_per_week": fmt_decimal(scaled_h),
                "envelope_headroom_hours_per_week": fmt_decimal(envelope_headroom),
                "envelope_hours_per_week": fmt_decimal(combined_weekly_bay_rounded),
                "fits_within_wo_drn_001_slot": scaled_h <= DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS,
                "site_id": sid,
            }
        )

    atm_count = Decimal(len(ATMOSPHERIC_DRONE_SITES))
    three_site_env = combined_weekly_bay_rounded * atm_count
    three_site_duty = sum(duty_scaled_by_site.values(), Decimal("0"))

    kit_pre_ops_weeks_print_only = cad_kit_print_hours / DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS
    kit_pre_ops_weeks_setup_inclusive = cad_kit_bay_hours / DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS

    catalog = {
        "assumed_profile_id": "generic-fdm-220-0.4mm",
        "atmospheric_site_count": len(ATMOSPHERIC_DRONE_SITES),
        "atmospheric_site_ids": list(ATMOSPHERIC_DRONE_SITES),
        "bom_readiness": "R0",
        "cad_readiness": "R2",
        "double_counting_prevented": True,
        "measured": False,
        "none_is_flight_part": True,
        "notes": (
            "Unifies OCE BAY-FAB-01 WO-DRN-001 (3.5 h/wk drone_airframe_and_mount_spares) with "
            "follow-me-drone-agent/examples/settlement-005/spares-fab-coupling-v2.json across the "
            "3 atmospheric sites (earth-subsurface, earth-surface-rural-florida, sky-island). "
            "Recurring steady-state weekly spares (3.019618 h/wk conservative envelope -> 0.480382 h/wk "
            "remaining WO-DRN-001 headroom; duty-scaled 3.019618 Earth / 2.588244 FL / 1.509809 Sky "
            "with 0.480382 / 0.911756 / 1.990191 h/wk headroom) are reconciled SEPARATELY from the "
            "one-time pre-operations 4-part CAD commissioning kit (5.569722 h print + 4x0.25 = 1 h "
            "setup = 6.569722 h/kit, 1.877063 wk inside pre-ops 3.5 h/wk WO-DRN-001). All 4 CAD parts "
            "remain unprinted R2 estimates (measured=false, r3_printed=false, r4_tested=false, "
            "r5_released=false, none is a flight part) and all 3 BOM items remain unmodeled R0 placeholders."
        ),
        "oce_slot_category": "drone_airframe_and_mount_spares",
        "oce_station_id": "BAY-FAB-01",
        "oce_work_order_id": "WO-DRN-001",
        "one_time_cad_commissioning_kit": {
            "all_parts_unprinted": True,
            "dedicated_wo_drn_001_weeks_print_only": fmt_decimal(kit_pre_ops_weeks_print_only),
            "dedicated_wo_drn_001_weeks_setup_inclusive": fmt_decimal(kit_pre_ops_weeks_setup_inclusive),
            "included_part_ids": [row["part_id"] for row in cad_commissioning_rows],
            "non_atmospheric_site_policy": "zero_drone_commissioning_kit_hours",
            "oce_job_id": "DRONE-PRINTABLE-SPARES-KIT",
            "oce_settlement_004_delta_hours_per_kit": fmt_decimal(cad_kit_setup_hours),
            "owner_measurement_pending": True,
            "part_count": len(cad_commissioning_rows),
            "per_part_breakdown": cad_commissioning_rows,
            "print_only_hours_per_kit": fmt_decimal(cad_kit_print_hours),
            "print_only_seconds_per_kit": cad_kit_seconds,
            "r2_slicer_grams_per_kit": fmt_decimal(cad_kit_grams),
            "r3_printed": False,
            "r4_tested": False,
            "r5_released": False,
            "readiness": "R2",
            "scope": "one_time_pre_ops_bench_qualification_kit",
            "setup_hours_per_job": fmt_decimal(DRONE_SETUP_HOURS_PER_JOB),
            "setup_hours_per_kit": fmt_decimal(cad_kit_setup_hours),
            "setup_inclusive_bay_hours_per_kit": fmt_decimal(cad_kit_bay_hours),
            "setup_jobs_per_kit": len(cad_commissioning_rows),
            "three_site_comparative_study_sums": {
                "comparison_basis": (
                    "Comparative alternative atmospheric sites are evaluated individually per site and are "
                    "never summed as concurrent multi-site deployments; 3-site sums are reported strictly "
                    "for cross-repo conservation."
                ),
                "print_only_hours": fmt_decimal(cad_kit_print_hours * atm_count),
                "setup_hours": fmt_decimal(cad_kit_setup_hours * atm_count),
                "setup_inclusive_bay_hours": fmt_decimal(cad_kit_bay_hours * atm_count),
            },
        },
        "owner_measurement_pending": True,
        "process": "additive_fabrication",
        "r3_printed": False,
        "r4_tested": False,
        "r5_released": False,
        "recurring_steady_state_schedule": {
            "bom_airframe_mount_parts": bom_recurring_rows,
            "bom_parts_count": len(bom_recurring_rows),
            "bom_weekly_bay_hours_baseline": fmt_decimal(bom_weekly_bay),
            "bom_weekly_print_only_hours_baseline": fmt_decimal(bom_weekly_print),
            "bom_weekly_setup_hours_baseline": fmt_decimal(bom_weekly_setup),
            "cad_parts": cad_recurring_rows,
            "cad_parts_count": len(cad_recurring_rows),
            "cad_weekly_bay_hours_baseline": fmt_decimal(cad_weekly_bay),
            "cad_weekly_print_only_hours_baseline": fmt_decimal(cad_weekly_print),
            "cad_weekly_setup_hours_baseline": fmt_decimal(cad_weekly_setup),
            "combined_weekly_bay_hours_baseline_per_site": fmt_decimal(combined_weekly_bay_rounded),
            "combined_weekly_nominal_grams_baseline_per_site": fmt_decimal(
                cad_weekly_nom_grams + bom_weekly_nom_grams
            ),
            "combined_weekly_print_only_hours_baseline_per_site": fmt_decimal(combined_weekly_print),
            "combined_weekly_setup_hours_baseline_per_site": fmt_decimal(combined_weekly_setup),
            "combined_weekly_with_waste_grams_baseline_per_site": fmt_decimal(
                cad_weekly_waste_grams + bom_weekly_waste_grams
            ),
            "envelope_fits_within_wo_drn_001": combined_weekly_bay_rounded <= DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS,
            "envelope_headroom_within_wo_drn_001_hours_per_week": fmt_decimal(envelope_headroom),
            "envelope_utilization_of_wo_drn_001_fraction": fmt_decimal(envelope_util_frac),
            "envelope_utilization_of_wo_drn_001_percent": fmt_decimal(envelope_util_frac * Decimal("100")),
            "operations_contribution_task_id": DRONE_RECURRING_TASK_ID,
            "per_site_duty_scaled_breakdown": per_site_duty_rows,
            "scope": "steady_state_weekly_replenishment",
            "three_site_comparative_sums": {
                "comparison_basis": (
                    "Comparative alternative atmospheric sites are evaluated individually per site and are "
                    "never summed as concurrent multi-site deployments; 3-site totals are reported strictly "
                    "for cross-repo conservation."
                ),
                "duty_scaled_hours_per_week": fmt_decimal(three_site_duty),
                "envelope_hours_per_week": fmt_decimal(three_site_env),
            },
        },
        "repo": "follow-me-drone-agent",
        "setup_hours_per_job": fmt_decimal(DRONE_SETUP_HOURS_PER_JOB),
        "source_refs": [
            "follow-me-drone-agent:examples/settlement-005/spares-fab-coupling-v2.json",
            "follow-me-drone-agent:cad/parts.json",
            "follow-me-drone-agent:fabrication/readiness.json",
            "follow-me-drone-agent:bom/catalog.json",
        ],
        "source_sha256": PINNED_DRONE_SPARES_COUPLING_V2_SHA256,
        "streams_are_mutually_exclusive_phases": True,
        "unmodeled_bom_fdm_print_rate_g_per_hour": fmt_decimal(DRONE_BOM_PRINT_RATE_G_PER_HOUR),
        "wo_drn_001_weekly_slot_hours": fmt_decimal(DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS),
    }

    computed = {
        "envelope_weekly_hours": combined_weekly_bay_rounded,
        "envelope_headroom_hours": envelope_headroom,
        "duty_scaled_by_site": duty_scaled_by_site,
        "duty_headroom_by_site": duty_headroom_by_site,
        "kit_print_hours": cad_kit_print_hours,
        "kit_setup_hours": cad_kit_setup_hours,
        "kit_bay_hours": cad_kit_bay_hours,
        "kit_pre_ops_weeks_print_only": kit_pre_ops_weeks_print_only,
        "kit_pre_ops_weeks_setup_inclusive": kit_pre_ops_weeks_setup_inclusive,
        "three_site_kit_print_hours": cad_kit_print_hours * atm_count,
        "three_site_kit_setup_hours": cad_kit_setup_hours * atm_count,
        "three_site_kit_bay_hours": cad_kit_bay_hours * atm_count,
        "three_site_rec_envelope": three_site_env,
        "three_site_rec_duty": three_site_duty,
    }
    return catalog, computed


def _build_ranked_cap_inc_dispatch_queue(
    site_id: str,
    bay_fab_01_headroom: Decimal,
) -> list[dict[str, Any]]:
    """Build deterministic settlement-005 priority-ranked BAY-FAB-01 one-time CAP-INC timeline."""
    if bay_fab_01_headroom <= 0:
        return []
    queue: list[dict[str, Any]] = []
    cursor_weeks = Decimal("0")
    order = 0

    for inc in ACTIVE_CAP_INC_SPECS:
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
        duration_weeks = inc_hours / bay_fab_01_headroom
        start_week = cursor_weeks
        end_week = cursor_weeks + duration_weeks
        cursor_weeks = end_week
        s5_rank, gap_hours = ACTIVE_CAP_INC_PRIORITY_META[inc.increment_id]
        queue.append(
            {
                "additive_hours": fmt_decimal(add_hours),
                "completion_week_index": _ceil_int(end_week),
                "duration_weeks": fmt_decimal(duration_weeks),
                "end_week_exact": fmt_decimal(end_week),
                "fabrication_release": False,
                "hours": fmt_decimal(inc_hours),
                "job_id": inc.increment_id,
                "machining_hours": fmt_decimal(mach_hours),
                "rank_order": order,
                "readiness": "R0",
                "settlement_005_gap_hours_per_week": gap_hours,
                "settlement_005_gap_rank": s5_rank,
                "source_repo": "humanoid-robotics",
                "start_week_exact": fmt_decimal(start_week),
                "start_week_index": int(start_week) + 1,
                "sterile_fluid_path": inc.sterile_fluid_path,
                "title": inc.title,
            }
        )
    return queue


def build_cap_inc_fab_plan_v2(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    task_assignments_path: str | Path | None = None,
    fab_schedule_path: str | Path | None = None,
    implement_matrix_path: str | Path | None = None,
    deep_space_plan_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = CAP_INC_FAB_PLAN_V2_GENERATED_BY,
) -> dict[str, Any]:
    """Build canonical settlement-005 Phase 4.1 unified CAP-INC & cross-repo fab plan (v2)."""
    base = Path(root)
    scen_path = Path(scenario_path) if scenario_path is not None else (base / "examples/settlement-005/scenario.json")
    csv_path = (
        Path(task_assignments_path)
        if task_assignments_path is not None
        else (base / "examples/settlement-005/allocation/task-assignments.csv")
    )
    fab_path = Path(fab_schedule_path) if fab_schedule_path is not None else (base / "examples/settlement-002/fab-schedule.json")
    matrix_path = (
        Path(implement_matrix_path)
        if implement_matrix_path is not None
        else (base / "examples/settlement-003/implement-matrix.json")
    )
    ds_plan_path = (
        Path(deep_space_plan_path)
        if deep_space_plan_path is not None
        else (base / "examples/settlement-004/cap-inc-fab-plan.json")
    )

    scenario, scenario_sha, scenario_bytes = _load_and_verify_scenario_v5(scen_path)
    gate_summary = _verify_unresolved_bunker_gates_v2(base, work_breakdown, quality_gates)
    fab_schedule, fab_sha, fab_bytes = _load_and_verify_fab_schedule_v2(fab_path)
    _, matrix_sha, matrix_bytes = _load_and_verify_implement_matrix_v2(matrix_path)
    _load_and_verify_deep_space_workshop_source(ds_plan_path)
    ds_plan_raw = ds_plan_path.read_bytes()
    ds_plan_sha, ds_plan_bytes = sha256_bytes(ds_plan_raw), len(ds_plan_raw)

    site_caps, _ = _extract_site_fab_capacities(fab_schedule)
    # Confirm WO-LS-001 carries full 5.25 h/wk on all 6 enclosed sites (no retired perfusion deduction).
    for sid in ENCLOSED_SITES:
        if site_caps[sid]["slot_weekly"]["WO-LS-001"] != WO_LS_001_RESTORED_WEEKLY_HOURS:
            raise ConfigError(f"WO-LS-001 capacity mismatch on {sid}: expected {WO_LS_001_RESTORED_WEEKLY_HOURS}")

    sites_by_id = {site["site_id"]: site for site in scenario["sites"]}
    retired_repos = {entry["repo"] for entry in scenario["retired_repos"]}

    phase3_by_site, phase3_meta, csv_sha, csv_bytes = _parse_phase3_task_assignments(
        csv_path,
        declared_sites=set(sites_by_id),
        retired_repos=retired_repos,
    )

    drone_catalog, drone_calc = _build_drone_coupling_catalog()

    # Cross-check Phase-3 task-assignments.csv recurring drone hours against spares-fab-coupling-v2.
    for sid in sorted(sites_by_id):
        csv_drone_h = phase3_by_site[sid]["drone_recurring_spares"]
        if sid in ATMOSPHERIC_DRONE_SITES:
            if csv_drone_h != drone_calc["envelope_weekly_hours"]:
                raise ConfigError(
                    f"Phase-3 task-assignments.csv drone spare hours on {sid} ({csv_drone_h}) "
                    f"do not match spares-fab-coupling-v2 envelope ({drone_calc['envelope_weekly_hours']})"
                )
        elif csv_drone_h != Decimal("0"):
            raise ConfigError(
                f"non-atmospheric site {sid} unexpectedly has {csv_drone_h} h/wk drone spare printing in Phase-3 CSV"
            )

    # Build active 4-increment CAP-INC demand catalog (CAP-INC-01, CAP-INC-03, CAP-INC-02, CAP-INC-05).
    cap_inc_records: list[dict[str, Any]] = []
    cap_inc_7site_total = Decimal("0")
    cap_inc_7site_add = Decimal("0")
    cap_inc_7site_mach = Decimal("0")
    cap_inc_ds_opt_total = Decimal("0")
    cap_inc_ds_opt_add = Decimal("0")
    cap_inc_ds_opt_mach = Decimal("0")
    cap_inc_7site_by_slot_cat: dict[str, Decimal] = {
        "drone_airframe_and_mount_spares": Decimal("0"),
        "humanoid_wear_parts_and_brackets": Decimal("0"),
        "hydroponic_and_irrigation_fixtures": Decimal("0"),
        "scrubber_and_pump_brackets": Decimal("0"),
    }
    cap_inc_8site_by_slot_cat: dict[str, Decimal] = {k: Decimal("0") for k in cap_inc_7site_by_slot_cat}

    for inc in ACTIVE_CAP_INC_SPECS:
        site_count = len(inc.site_ids)
        site_dec = Decimal(site_count)
        inc_per_site = Decimal("0")
        inc_add_site = Decimal("0")
        inc_mach_site = Decimal("0")
        part_rows: list[dict[str, Any]] = []
        for part in inc.parts:
            if part.hours_per_unit * Decimal(part.units_per_site) != part.hours_per_site:
                raise ConfigError(f"part hours mismatch for {part.part_id}")
            part_7site = part.hours_per_site * site_dec
            part_8site = part.hours_per_site * (site_dec + Decimal(1))
            inc_per_site += part.hours_per_site
            if part.process == "additive_fabrication":
                inc_add_site += part.hours_per_site
            elif part.process == "machining_welding":
                inc_mach_site += part.hours_per_site
            cap_inc_7site_by_slot_cat[part.oce_slot_category] += part_7site
            cap_inc_8site_by_slot_cat[part.oce_slot_category] += part_8site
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
                    "total_hours_across_roadmap_sites": fmt_decimal(part_7site),
                    "total_hours_including_optional_deep_space_ship": fmt_decimal(part_8site),
                    "units_per_site": part.units_per_site,
                }
            )
        inc_7site = inc_per_site * site_dec
        inc_7site_add = inc_add_site * site_dec
        inc_7site_mach = inc_mach_site * site_dec

        cap_inc_7site_total += inc_7site
        cap_inc_7site_add += inc_7site_add
        cap_inc_7site_mach += inc_7site_mach
        cap_inc_ds_opt_total += inc_per_site
        cap_inc_ds_opt_add += inc_add_site
        cap_inc_ds_opt_mach += inc_mach_site

        s5_rank, gap_hours = ACTIVE_CAP_INC_PRIORITY_META[inc.increment_id]
        cap_inc_records.append(
            {
                "additive_hours_per_site": fmt_decimal(inc_add_site),
                "eligible_for_fabrication": False,
                "fabrication_release": False,
                "hours_per_site": fmt_decimal(inc_per_site),
                "increment_id": inc.increment_id,
                "machining_hours_per_site": fmt_decimal(inc_mach_site),
                "optional_deep_space_ship_applicable": True,
                "optional_deep_space_ship_hours": fmt_decimal(inc_per_site),
                "parts": part_rows,
                "rank": s5_rank,
                "readiness": "R0",
                "settlement_003_roadmap_rank": inc.rank,
                "settlement_005_gap_hours_per_week": gap_hours,
                "simulation_only": True,
                "site_count": site_count,
                "site_ids": sorted(inc.site_ids),
                "status": "declared_assumption",
                "sterile_fluid_path": inc.sterile_fluid_path,
                "target_skills": list(inc.target_skills),
                "title": inc.title,
                "total_additive_hours_across_roadmap_sites": fmt_decimal(inc_7site_add),
                "total_additive_hours_including_optional_deep_space_ship": fmt_decimal(inc_7site_add + inc_add_site),
                "total_hours_across_roadmap_sites": fmt_decimal(inc_7site),
                "total_hours_including_optional_deep_space_ship": fmt_decimal(inc_7site + inc_per_site),
                "total_machining_hours_across_roadmap_sites": fmt_decimal(inc_7site_mach),
                "total_machining_hours_including_optional_deep_space_ship": fmt_decimal(inc_7site_mach + inc_mach_site),
            }
        )

    # Retired increments summary (CAP-INC-04, CAP-INC-06).
    retired_cap_inc_records: list[dict[str, Any]] = []
    retired_cap_inc_hours = Decimal("0")
    for spec in SETTLEMENT_004_CAP_INC_SPECS:
        if spec.increment_id not in RETIRED_CAP_INC_IDS:
            continue
        inc_site = sum((p.hours_per_site for p in spec.parts), Decimal("0"))
        inc_tot = inc_site * Decimal(len(spec.site_ids))
        retired_cap_inc_hours += inc_tot
        reason = (
            "Retired with organoid-phenotyping mask-QC triage boundary in settlement-005 (0 h workshop hardware)."
            if spec.increment_id == "CAP-INC-04"
            else "Retired with organoid-phenotyping / open-perfusion-rig sterile_technique tasks in settlement-005 (72 h removed across 6 enclosed sites)."
        )
        retired_cap_inc_records.append(
            {
                "increment_id": spec.increment_id,
                "previous_hours_per_site": fmt_decimal(inc_site),
                "previous_site_count": len(spec.site_ids),
                "previous_study_sum_hours": fmt_decimal(inc_tot),
                "reason": reason,
                "target_skills": list(spec.target_skills),
                "title": spec.title,
            }
        )

    # Per-site queue coupling across all 9 settlement-005 sites driven verbatim from Phase-3 CSV.
    site_queues: list[dict[str, Any]] = []
    portfolio_cap_total = Decimal("0")
    portfolio_alloc_total = Decimal("0")
    portfolio_rem_total = Decimal("0")
    by_site_allocated: dict[str, str] = {}
    by_site_remaining: dict[str, str] = {}

    for site_id in sorted(sites_by_id):
        site_meta = sites_by_id[site_id]
        cap_info = site_caps[site_id]
        total_cap = cap_info["total_weekly"]
        fab_cap = cap_info["bay_fab_01_weekly"]
        maint_cap = cap_info["bay_maint_01_weekly"]
        slot_caps = cap_info["slot_weekly"]

        p3 = phase3_by_site[site_id]
        humanoid_rec = p3["humanoid_recurring_spares"]
        drone_rec_env = p3["drone_recurring_spares"]
        other_add_rec = p3["other_additive"]
        maint_rec = p3["machine_maintenance"]
        total_rec_additive = p3["total_additive"]
        total_rec = p3["total_fab_bay"]

        if total_rec_additive + maint_rec != total_rec:
            raise ConfigError(f"Phase-3 additive + maint mismatch on {site_id}")
        if total_rec > total_cap:
            raise ConfigError(f"Phase-3 allocated fabrication_bay hours ({total_rec}) exceed capacity ({total_cap}) on {site_id}")

        drone_rec_duty = drone_calc["duty_scaled_by_site"].get(site_id, Decimal("0"))

        rem_full = total_cap - total_rec
        rem_bay_fab = max(Decimal("0"), fab_cap - total_rec_additive)
        rem_bay_maint = max(Decimal("0"), maint_cap - maint_rec)

        rem_wo_rob = max(Decimal("0"), slot_caps["WO-ROB-001"] - humanoid_rec)
        rem_wo_ls = slot_caps["WO-LS-001"]  # Full 5.25 h/wk restored across all 6 enclosed sites (and Florida)!
        rem_wo_frm = slot_caps["WO-FRM-001"]
        rem_wo_drn_env = max(Decimal("0"), slot_caps["WO-DRN-001"] - drone_rec_env)
        rem_wo_drn_duty = max(Decimal("0"), slot_caps["WO-DRN-001"] - drone_rec_duty)

        rem_by_wo_env = {
            "WO-DRN-001": rem_wo_drn_env,
            "WO-FRM-001": rem_wo_frm,
            "WO-LS-001": rem_wo_ls,
            "WO-ROB-001": rem_wo_rob,
        }

        portfolio_cap_total += total_cap
        portfolio_alloc_total += total_rec
        portfolio_rem_total += rem_full
        by_site_allocated[site_id] = fmt_decimal(total_rec)
        by_site_remaining[site_id] = fmt_decimal(rem_full)

        # Active local CAP-INC one-time demand (4 active increments; deep-space-ship is optional/pre-launch).
        applicable_inc_ids: list[str] = []
        cap_inc_site_total = Decimal("0")
        cap_inc_site_add = Decimal("0")
        cap_inc_site_mach = Decimal("0")
        cap_inc_by_wo: dict[str, Decimal] = {wo: Decimal("0") for wo in DEDICATED_FAB_WORK_ORDERS}

        for inc in ACTIVE_CAP_INC_SPECS:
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
                if wo_id in cap_inc_by_wo:
                    cap_inc_by_wo[wo_id] += part.hours_per_site

        is_atm = site_id in ATMOSPHERIC_DRONE_SITES
        kit_print_site = drone_calc["kit_print_hours"] if is_atm else Decimal("0")
        kit_setup_site = drone_calc["kit_setup_hours"] if is_atm else Decimal("0")
        kit_bay_site = drone_calc["kit_bay_hours"] if is_atm else Decimal("0")
        combined_one_time = cap_inc_site_total + kit_bay_site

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
            dem = cap_inc_by_wo[wo_id]
            hdr = rem_by_wo_env[wo_id]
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

        w_drn_duty = _weeks(cap_inc_by_wo["WO-DRN-001"], rem_wo_drn_duty)
        w_kit_pre_ops_print = drone_calc["kit_pre_ops_weeks_print_only"] if is_atm else None
        w_kit_pre_ops_bay = drone_calc["kit_pre_ops_weeks_setup_inclusive"] if is_atm else None

        opt_ds_cap_inc_total = cap_inc_ds_opt_total if site_id == "deep-space-ship" else Decimal("0")
        opt_ds_cap_inc_add = cap_inc_ds_opt_add if site_id == "deep-space-ship" else Decimal("0")
        opt_ds_cap_inc_mach = cap_inc_ds_opt_mach if site_id == "deep-space-ship" else Decimal("0")
        w_ds_opt_add_only = _weeks(opt_ds_cap_inc_add, rem_bay_fab) if site_id == "deep-space-ship" else None

        dispatch_queue = _build_ranked_cap_inc_dispatch_queue(site_id, rem_bay_fab)

        pre_ops_drone_dispatch: dict[str, Any] | None = None
        if is_atm:
            pre_ops_drone_dispatch = {
                "completion_week_index_in_wo_drn_001": _ceil_int(drone_calc["kit_pre_ops_weeks_setup_inclusive"]),
                "dedicated_wo_drn_001_slot_hours_per_week": fmt_decimal(DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS),
                "duration_weeks_in_wo_drn_001_print_only": fmt_decimal(drone_calc["kit_pre_ops_weeks_print_only"]),
                "duration_weeks_in_wo_drn_001_setup_inclusive": fmt_decimal(
                    drone_calc["kit_pre_ops_weeks_setup_inclusive"]
                ),
                "fabrication_release": False,
                "is_flight_part": False,
                "job_id": "DRONE-PRINTABLE-SPARES-KIT",
                "measured": False,
                "mutually_exclusive_with_steady_state_recurring": True,
                "part_count": len(DRONE_PRINTABLE_PART_SPECS),
                "print_only_hours": fmt_decimal(kit_print_site),
                "readiness": "R2",
                "setup_hours": fmt_decimal(kit_setup_site),
                "setup_inclusive_bay_hours": fmt_decimal(kit_bay_site),
                "source_repo": "follow-me-drone-agent",
                "title": (
                    "Pre-operations 4-part R2 unprinted CAD commissioning kit "
                    "(flex_test_bars, fit_gauge, thrust_stand, tag_enclosure; 4x0.25 h setup included)"
                ),
            }

        if site_id == "deep-space-ship":
            site_note = (
                "Compact onboard 0 g workshop allowance (14 h/wk R0 declared_assumption: 10.5 h/wk enclosed "
                "zero-g additive printing + 3.5 h/wk small benchtop maintenance). Phase-3 task-assignments.csv "
                "allocates 1.2 h/wk recurring humanoid-robotics wear-part spares to fabrication-bay-deep-space-ship "
                "(while OCE's 2 h/wk printer-maintenance task is dispatched to humanoid-deep-space-ship), leaving "
                "12.8 h/wk full workshop headroom and 9.3 h/wk additive headroom. Heavy welding and chip-generating "
                "machining_welding are strictly excluded in closed-cabin 0 g: optional 45 h CAP-INC-01/02/03/05 "
                "contains 21 h machining_welding requiring pre-launch fabrication/cargo manifest (only the 24 h "
                "additive portion could conceptually run onboard in 2.580645 wk if 0 g qualified). "
                "physical_flight_ready=false, habitability_assessed=false."
            )
        elif site_id == "satellite-platform":
            site_note = (
                "Uncrewed satellite-platform hosts no local fabrication bay (0 h/wk local capacity, 0 h/wk "
                "Phase-3 fabrication_bay load, 0 h one-time build queue); any robotic wear-part spares remain "
                "external cargo-resupplied."
            )
        elif site_id == "earth-surface-rural-florida":
            site_note = (
                "Atmospheric terrestrial field site (35 h/wk OCE fabrication_bay; 17.5 h/wk BAY-FAB-01). "
                "Phase-3 task-assignments.csv allocates 15.019618 h/wk recurring (3.019618 h/wk WO-DRN-001 "
                "drone spares envelope + 12 h/wk machine_maintenance), leaving 19.980382 h/wk full headroom "
                "and 14.480382 h/wk BAY-FAB-01 headroom (WO-DRN-001 headroom 0.480382 h/wk envelope / "
                "0.911756 h/wk duty-scaled at 2.588244 h/wk). Active CAP-INC-01/03/05 require 31 h one-time; "
                "the pre-ops 4-part drone CAD commissioning kit (6.569722 h setup-inclusive = 5.569722 h print "
                "+ 1 h setup) runs separately in pre-ops WO-DRN-001 (1.877063 wk)."
            )
        elif is_atm:
            site_note = (
                f"Atmospheric enclosed habitat ({fmt_decimal(total_cap)} h/wk OCE fabrication_bay; 17.5 h/wk "
                f"BAY-FAB-01). Phase-3 task-assignments.csv allocates {fmt_decimal(total_rec)} h/wk recurring "
                f"({fmt_decimal(humanoid_rec)} h/wk humanoid spares + {fmt_decimal(drone_rec_env)} h/wk "
                f"WO-DRN-001 drone spares envelope + {fmt_decimal(maint_rec)} h/wk maintenance), leaving "
                f"{fmt_decimal(rem_full)} h/wk full headroom and {fmt_decimal(rem_bay_fab)} h/wk BAY-FAB-01 "
                f"headroom (WO-LS-001 restored to full 5.25 h/wk after retiring open-perfusion-rig; WO-DRN-001 "
                f"headroom {fmt_decimal(rem_wo_drn_env)} h/wk envelope / {fmt_decimal(rem_wo_drn_duty)} h/wk "
                f"duty-scaled). Active CAP-INC-01/02/03/05 require 45 h one-time; pre-ops 4-part drone CAD "
                "commissioning kit (6.569722 h setup-inclusive) runs separately in pre-ops WO-DRN-001 (1.877063 wk)."
            )
        else:
            site_note = (
                f"Non-atmospheric enclosed habitat ({fmt_decimal(total_cap)} h/wk OCE fabrication_bay; 17.5 h/wk "
                f"BAY-FAB-01). Phase-3 task-assignments.csv allocates {fmt_decimal(total_rec)} h/wk recurring "
                f"({fmt_decimal(humanoid_rec)} h/wk humanoid spares + {fmt_decimal(maint_rec)} h/wk maintenance), "
                f"leaving {fmt_decimal(rem_full)} h/wk full headroom and {fmt_decimal(rem_bay_fab)} h/wk "
                "BAY-FAB-01 headroom (WO-LS-001 restored to full 5.25 h/wk after retiring open-perfusion-rig). "
                "Active CAP-INC-01/02/03/05 require 45 h one-time; no multirotor drone fleet, so WO-DRN-001 "
                "(3.5 h/wk) handles CAP01-PART-03 interior sensor-dock shrouds (3 h = 0.857143 wk)."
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
                    "remaining_bay_maint_01_headroom": fmt_decimal(rem_bay_maint),
                    "remaining_full_site_fab_bay_headroom": fmt_decimal(rem_full),
                    "remaining_wo_drn_001_headroom_duty_scaled": fmt_decimal(rem_wo_drn_duty),
                    "remaining_wo_drn_001_headroom_envelope": fmt_decimal(rem_wo_drn_env),
                    "remaining_wo_frm_001_headroom": fmt_decimal(rem_wo_frm),
                    "remaining_wo_ls_001_headroom": fmt_decimal(rem_wo_ls),
                    "remaining_wo_rob_001_headroom": fmt_decimal(rem_wo_rob),
                },
                "notes": site_note,
                "oce_fab_capability_profile": cap_info["capability_id"],
                "one_time_build_demand_hours": {
                    "applicable_increment_ids": applicable_inc_ids,
                    "cap_inc_additive_hours": fmt_decimal(cap_inc_site_add),
                    "cap_inc_by_slot_work_order": {wo: fmt_decimal(cap_inc_by_wo[wo]) for wo in DEDICATED_FAB_WORK_ORDERS},
                    "cap_inc_machining_hours": fmt_decimal(cap_inc_site_mach),
                    "cap_inc_total_hours": fmt_decimal(cap_inc_site_total),
                    "combined_one_time_hours_including_commissioning_kit": fmt_decimal(combined_one_time),
                    "drone_commissioning_kit_print_only_hours": fmt_decimal(kit_print_site),
                    "drone_commissioning_kit_setup_hours": fmt_decimal(kit_setup_site),
                    "drone_commissioning_kit_setup_inclusive_hours": fmt_decimal(kit_bay_site),
                    "optional_deep_space_cap_inc_additive_hours": fmt_decimal(opt_ds_cap_inc_add),
                    "optional_deep_space_cap_inc_hours": fmt_decimal(opt_ds_cap_inc_total),
                    "optional_deep_space_cap_inc_machining_prelaunch_required_hours": fmt_decimal(opt_ds_cap_inc_mach),
                },
                "pre_ops_drone_commissioning_dispatch": pre_ops_drone_dispatch,
                "queue_timelines": {
                    "cap_inc_dedicated_slot_bottleneck_work_order": bottleneck_wo,
                    "cap_inc_dedicated_slot_parallel_makespan_weeks": (
                        fmt_decimal(max_slot_weeks) if max_slot_weeks is not None else None
                    ),
                    "cap_inc_dedicated_slot_weeks_by_work_order": slot_weeks,
                    "cap_inc_weeks_at_bay_fab_01_headroom": fmt_decimal(w_cap_fab) if w_cap_fab is not None else None,
                    "cap_inc_weeks_at_full_site_headroom": fmt_decimal(w_cap_full) if w_cap_full is not None else None,
                    "cap_inc_weeks_within_wo_rob_001_only": (
                        fmt_decimal(w_cap_rob_only) if w_cap_rob_only is not None else None
                    ),
                    "cap_inc_wo_drn_001_weeks_at_duty_scaled_headroom": (
                        fmt_decimal(w_drn_duty) if w_drn_duty is not None else None
                    ),
                    "ceiling_weeks_cap_inc_at_bay_fab_01_headroom": _ceil_int(w_cap_fab) if w_cap_fab is not None else None,
                    "ceiling_weeks_cap_inc_at_full_site_headroom": _ceil_int(w_cap_full) if w_cap_full is not None else None,
                    "ceiling_weeks_cap_inc_dedicated_slot_parallel": (
                        _ceil_int(max_slot_weeks) if max_slot_weeks is not None else None
                    ),
                    "ceiling_weeks_combined_at_bay_fab_01_headroom": _ceil_int(w_comb_fab) if w_comb_fab is not None else None,
                    "ceiling_weeks_combined_at_full_site_headroom": _ceil_int(w_comb_full) if w_comb_full is not None else None,
                    "ceiling_weeks_drone_commissioning_kit_pre_ops": (
                        _ceil_int(w_kit_pre_ops_bay) if w_kit_pre_ops_bay is not None else None
                    ),
                    "ceiling_weeks_within_wo_rob_001_only": (
                        _ceil_int(w_cap_rob_only) if w_cap_rob_only is not None else None
                    ),
                    "combined_with_commissioning_kit_weeks_at_bay_fab_01_headroom": (
                        fmt_decimal(w_comb_fab) if w_comb_fab is not None else None
                    ),
                    "combined_with_commissioning_kit_weeks_at_full_site_headroom": (
                        fmt_decimal(w_comb_full) if w_comb_full is not None else None
                    ),
                    "drone_commissioning_kit_pre_ops_wo_drn_001_weeks_print_only": (
                        fmt_decimal(w_kit_pre_ops_print) if w_kit_pre_ops_print is not None else None
                    ),
                    "drone_commissioning_kit_pre_ops_wo_drn_001_weeks_setup_inclusive": (
                        fmt_decimal(w_kit_pre_ops_bay) if w_kit_pre_ops_bay is not None else None
                    ),
                    "optional_deep_space_onboard_additive_only_weeks": (
                        fmt_decimal(w_ds_opt_add_only) if w_ds_opt_add_only is not None else None
                    ),
                },
                "ranked_dispatch_queue_bay_fab_01": dispatch_queue,
                "recurring_weekly_demand_hours": {
                    "drone_printable_spares_recurring_duty_scaled": fmt_decimal(drone_rec_duty),
                    "drone_printable_spares_recurring_envelope": fmt_decimal(drone_rec_env),
                    "humanoid_recurring_spares": fmt_decimal(humanoid_rec),
                    "machine_maintenance_fab_bay_hours": fmt_decimal(maint_rec),
                    "other_additive_fab_hours": fmt_decimal(other_add_rec),
                    "phase3_allocated_tasks": p3["tasks"],
                    "source_ref": "examples/settlement-005/allocation/task-assignments.csv",
                    "total_recurring_additive_fab_hours": fmt_decimal(total_rec_additive),
                    "total_recurring_fab_bay_hours": fmt_decimal(total_rec),
                },
                "site_id": site_id,
                "tier": site_meta["tier"],
            }
        )

    queue_by_site = {row["site_id"]: row for row in site_queues}
    ds_p3 = phase3_by_site["deep-space-ship"]
    ds_rem_full = DEEP_SPACE_WORKSHOP_WEEKLY_HOURS - ds_p3["total_fab_bay"]
    ds_rem_add = DEEP_SPACE_ADDITIVE_SLOT_WEEKLY_HOURS - ds_p3["total_additive"]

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
            "declared_maintenance_task_hours_per_week": fmt_decimal(DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS),
            "declared_maintenance_task_id": f"{REPO_NAME}:deep-space-workshop-printer-maintenance",
            "declared_maintenance_task_phase3_performer_classes": phase3_meta[
                "deep_space_printer_maint_performer_classes"
            ],
            "earthmoving_allowed": False,
            "excluded_skills": list(DEEP_SPACE_EXCLUDED_SKILLS),
            "habitability_assessed": False,
            "heavy_welding_allowed": False,
            "hours_per_week": fmt_decimal(DEEP_SPACE_WORKSHOP_WEEKLY_HOURS),
            "max_safety_class": "S2_human_in_loop",
            "notes": (
                "Compact zero-g closed-cabin workshop allowance for deep-space-ship (comparative_transit_ledger): "
                "14 h/wk total (2 h/day x 7) split into 10.5 h/wk enclosed zero-g additive printing and 3.5 h/wk "
                "small benchtop hand-tool/fixture servicing. In Phase-3 task-assignments.csv, "
                "humanoid-robotics:wear-part-spares-fabrication-deep-space-ship consumes 1.2 h/wk additive "
                "printing on fabrication-bay-deep-space-ship (while OCE's 2 h/wk printer-maintenance task is "
                "allocated to humanoid-deep-space-ship), leaving 12.8 h/wk total workshop headroom and 9.3 h/wk "
                "additive headroom. Strictly excludes heavy welding, open chip-generating metal cutting "
                "(machining_welding), and earthmoving/construction equipment; optional 45 h CAP-INC-01/02/03/05 "
                "requires pre-launch fabrication/cargo manifest for its 21 h machining_welding parts. Remains R0 "
                "declared_assumption with physical_flight_ready=false and habitability_assessed=false."
            ),
            "optional_cap_inc_hours": fmt_decimal(cap_inc_ds_opt_total),
            "optional_cap_inc_onboard_additive_eligible_hours": fmt_decimal(cap_inc_ds_opt_add),
            "optional_cap_inc_onboard_additive_only_weeks": queue_by_site["deep-space-ship"]["queue_timelines"][
                "optional_deep_space_onboard_additive_only_weeks"
            ],
            "optional_cap_inc_prelaunch_machining_required_hours": fmt_decimal(cap_inc_ds_opt_mach),
            "phase3_allocated_fab_bay_hours_per_week": fmt_decimal(ds_p3["total_fab_bay"]),
            "phase3_allocated_fab_bay_task_ids": [t["task_id"] for t in ds_p3["tasks"]],
            "physical_flight_ready": False,
            "readiness": "R0",
            "remaining_additive_printing_headroom_hours": fmt_decimal(ds_rem_add),
            "remaining_weekly_headroom_hours": fmt_decimal(ds_rem_full),
            "site_id": "deep-space-ship",
            "small_bench_machining_scope": "enclosed_hand_tool_and_fixture_fitment_only_no_open_chips_or_welding",
            "small_bench_maintenance_slot_hours_per_week": fmt_decimal(DEEP_SPACE_BENCH_MAINT_SLOT_WEEKLY_HOURS),
            "status": "declared_assumption",
            "tier": "comparative_transit_ledger",
        },
        "demand_catalog": {
            "follow_me_drone_agent_wo_drn_001_unified": drone_catalog,
            "humanoid_cap_inc_increments": cap_inc_records,
        },
        "disclaimer": (
            "SIMULATION ONLY — AI-assisted personal hobby and learning settlement-005 Phase 4.1 unified "
            "workshop fabrication queue plan (v2) for open-construction-equipment (zone fabrication-yard). "
            "Drives recurring fabrication_bay baselines across all 9 sites directly from Phase-3 "
            "examples/settlement-005/allocation/task-assignments.csv (48.152354 h/wk comparative sum; "
            "zero hardcoded settlement-003 maintenance tables), unifies WO-DRN-001 (3.5 h/wk) with "
            "follow-me-drone-agent spares-fab-coupling-v2.json (3.019618 h/wk recurring envelope -> "
            "0.480382 h/wk headroom; duty-scaled 3.019618 Earth / 2.588244 FL / 1.509809 Sky; separately "
            "tracking the one-time setup-inclusive 4-part CAD commissioning kit at 5.569722 h print + 1 h "
            "setup = 6.569722 h/kit with zero double-counting), removes retired open-perfusion-rig "
            "(0.82 h/wk syringe_carriage dropped, restoring WO-LS-001 to full 5.25 h/wk across enclosed "
            "sites), and updates the one-time CAP-INC queue to the 4 active increments (CAP-INC-01, "
            "CAP-INC-02, CAP-INC-03, CAP-INC-05: 301 h across 7 roadmap sites; +45 h optional "
            "deep-space-ship = 346 h; retired CAP-INC-04 and CAP-INC-06 dropped). All OCE hardware "
            "remains strictly R0 concept only; BG-001..015 remain UNRESOLVED, G0-G7 remain not_met, "
            "sustainability remains not_assessed, physical_flight_ready=false, habitability_assessed=false, "
            "fabricationRelease=false, constructionAuthorized=false, constructionBlocked=true, "
            "nonHabitable=true, and consumable/part masses remain null (not_assessed). Owner review "
            "pending (not owner-supplied requirements)."
        ),
        "fabricationRelease": False,
        "gates": [
            "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
            "Lifecycle gates G0-G7 remain not_met (human_signoff_present=false, fabricationRelease=false, physical_operation_authorized=false, physicalValidationPerformed=false).",
            "All OCE hardware, CTL-01 attachments, CAP-INC-01/02/03/05 workshop build batches, and the 14 h/wk deep-space-ship workshop allowance remain R0 concept/declared assumptions only.",
            "follow-me-drone-agent 4 CAD parts (5.569722 h print + 4x0.25 = 1 h setup = 6.569722 h/kit) remain unprinted R2 slicer estimates (measured=false, r3_printed=false, r4_tested=false, r5_released=false, none is a flight part) and its 3 BOM printed items remain unmodeled R0 placeholders; one-time commissioning and steady-state recurring replenishment (3.019618 h/wk envelope) remain mutually exclusive phases with zero double-counting.",
            "Retired open-perfusion-rig (0.82 h/wk syringe_carriage) and retired CAP-INC-04 / CAP-INC-06 are excluded from active settlement-005 workshop demand, restoring WO-LS-001 to its full 5.25 h/wk across all 6 enclosed sites.",
            "deep-space-ship remains in comparative_transit_ledger bookkeeping with physical_flight_ready=false and habitability_assessed=false; heavy welding (machining_welding) and earthmoving are strictly excluded from the onboard zero-g workshop, so optional 45 h CAP-INC requires pre-launch fabrication/cargo manifest for its 21 h machining parts.",
            "Sustainability remains not_assessed across all 9 settlement-005 sites; workshop consumable and CAP-INC fabricated part masses remain null (not_assessed).",
            "Owner review of synthetic settlement-005 Phase 4.1 unified CAP-INC workshop queue plan v2 pending (AI-assisted personal hobby and learning prototype; not owner-supplied requirements).",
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
                "atmospheric_wo_drn_001_bottleneck_site": {
                    "cap_inc_wo_drn_001_duty_scaled_weeks": queue_by_site["earth-surface-rural-florida"][
                        "queue_timelines"
                    ]["cap_inc_wo_drn_001_weeks_at_duty_scaled_headroom"],
                    "cap_inc_wo_drn_001_envelope_weeks": queue_by_site["earth-surface-rural-florida"][
                        "queue_timelines"
                    ]["cap_inc_dedicated_slot_weeks_by_work_order"]["WO-DRN-001"],
                    "site_id": "earth-surface-rural-florida",
                    "wo_rob_001_weeks": queue_by_site["earth-surface-rural-florida"]["queue_timelines"][
                        "cap_inc_dedicated_slot_weeks_by_work_order"
                    ]["WO-ROB-001"],
                },
                "fastest_enclosed_site_bay_fab_01_cap_inc": {
                    "site_id": "orbital-station",
                    "weeks": queue_by_site["orbital-station"]["queue_timelines"][
                        "cap_inc_weeks_at_bay_fab_01_headroom"
                    ],
                },
                "fastest_enclosed_site_full_headroom_cap_inc": {
                    "site_id": "moon-subsurface",
                    "weeks": queue_by_site["moon-subsurface"]["queue_timelines"][
                        "cap_inc_weeks_at_full_site_headroom"
                    ],
                },
                "tightest_wo_rob_001_site": {
                    "dedicated_slot_parallel_makespan_weeks": queue_by_site["moon-subsurface"]["queue_timelines"][
                        "cap_inc_dedicated_slot_parallel_makespan_weeks"
                    ],
                    "site_id": "moon-subsurface",
                    "wo_rob_001_serialized_weeks": queue_by_site["moon-subsurface"]["queue_timelines"][
                        "cap_inc_weeks_within_wo_rob_001_only"
                    ],
                },
            },
            "cap_inc_one_time_study_totals": {
                "active_increment_ids": list(ACTIVE_CAP_INC_IDS),
                "active_priority_order": [inc.increment_id for inc in ACTIVE_CAP_INC_SPECS],
                "by_oce_slot_category_including_optional_deep_space_hours": {
                    k: fmt_decimal(v) for k, v in sorted(cap_inc_8site_by_slot_cat.items())
                },
                "by_oce_slot_category_roadmap_7_site_hours": {
                    k: fmt_decimal(v) for k, v in sorted(cap_inc_7site_by_slot_cat.items())
                },
                "enclosed_site_additive_hours": "24",
                "enclosed_site_count": len(ENCLOSED_SITES),
                "enclosed_site_hours_per_site": "45",
                "enclosed_site_machining_hours": "21",
                "optional_deep_space_ship_additive_hours": fmt_decimal(cap_inc_ds_opt_add),
                "optional_deep_space_ship_hours": fmt_decimal(cap_inc_ds_opt_total),
                "optional_deep_space_ship_machining_hours": fmt_decimal(cap_inc_ds_opt_mach),
                "retired_increment_ids": list(RETIRED_CAP_INC_IDS),
                "roadmap_7_site_additive_hours": fmt_decimal(cap_inc_7site_add),
                "roadmap_7_site_machining_hours": fmt_decimal(cap_inc_7site_mach),
                "roadmap_7_site_total_hours": fmt_decimal(cap_inc_7site_total),
                "rural_florida_additive_hours": "17",
                "rural_florida_hours": "31",
                "rural_florida_machining_hours": "14",
                "total_additive_hours_including_optional_deep_space_ship": fmt_decimal(
                    cap_inc_7site_add + cap_inc_ds_opt_add
                ),
                "total_hours_including_optional_deep_space_ship": fmt_decimal(
                    cap_inc_7site_total + cap_inc_ds_opt_total
                ),
                "total_machining_hours_including_optional_deep_space_ship": fmt_decimal(
                    cap_inc_7site_mach + cap_inc_ds_opt_mach
                ),
            },
            "comparison_basis": (
                "Comparative alternative sites are evaluated individually per site and are never summed as "
                "concurrent multi-planet deployments; multi-site study sums (48.152354 h/wk Phase-3 "
                "fabrication_bay baseline, 301 h 7-site / 346 h 8-site CAP-INC, 9.058854 h/wk envelope / "
                "7.117671 h/wk duty-scaled recurring drone spares, 19.709167 h setup-inclusive 3-site "
                "commissioning kits) are reported strictly for cross-repository conservation."
            ),
            "deep_space_ship_summary": {
                "optional_cap_inc_hours": fmt_decimal(cap_inc_ds_opt_total),
                "optional_cap_inc_prelaunch_machining_hours": fmt_decimal(cap_inc_ds_opt_mach),
                "phase3_allocated_fab_bay_hours_per_week": fmt_decimal(ds_p3["total_fab_bay"]),
                "remaining_additive_headroom_hours_per_week": fmt_decimal(ds_rem_add),
                "remaining_full_headroom_hours_per_week": fmt_decimal(ds_rem_full),
                "workshop_weekly_capacity_hours": fmt_decimal(DEEP_SPACE_WORKSHOP_WEEKLY_HOURS),
            },
            "follow_me_drone_agent_wo_drn_001_summary": {
                "atmospheric_site_count": len(ATMOSPHERIC_DRONE_SITES),
                "atmospheric_site_ids": list(ATMOSPHERIC_DRONE_SITES),
                "bom_readiness": "R0",
                "cad_readiness": "R2",
                "double_counting_prevented": True,
                "measured": False,
                "none_is_flight_part": True,
                "one_time_commissioning_kit_3_site_print_only_hours": fmt_decimal(
                    drone_calc["three_site_kit_print_hours"]
                ),
                "one_time_commissioning_kit_3_site_setup_inclusive_hours": fmt_decimal(
                    drone_calc["three_site_kit_bay_hours"]
                ),
                "one_time_commissioning_kit_pre_ops_wo_drn_001_weeks": fmt_decimal(
                    drone_calc["kit_pre_ops_weeks_setup_inclusive"]
                ),
                "one_time_commissioning_kit_print_only_hours_per_site": fmt_decimal(drone_calc["kit_print_hours"]),
                "one_time_commissioning_kit_setup_hours_per_site": fmt_decimal(drone_calc["kit_setup_hours"]),
                "one_time_commissioning_kit_setup_inclusive_hours_per_site": fmt_decimal(drone_calc["kit_bay_hours"]),
                "printable_cad_part_count": len(DRONE_PRINTABLE_PART_SPECS),
                "recurring_3_site_duty_scaled_hours_per_week": fmt_decimal(drone_calc["three_site_rec_duty"]),
                "recurring_3_site_envelope_hours_per_week": fmt_decimal(drone_calc["three_site_rec_envelope"]),
                "recurring_duty_scaled_headroom_by_site": {
                    sid: fmt_decimal(drone_calc["duty_headroom_by_site"][sid]) for sid in ATMOSPHERIC_DRONE_SITES
                },
                "recurring_duty_scaled_hours_by_site": {
                    sid: fmt_decimal(drone_calc["duty_scaled_by_site"][sid]) for sid in ATMOSPHERIC_DRONE_SITES
                },
                "recurring_envelope_headroom_hours_per_site_per_week": fmt_decimal(
                    drone_calc["envelope_headroom_hours"]
                ),
                "recurring_envelope_hours_per_site_per_week": fmt_decimal(drone_calc["envelope_weekly_hours"]),
                "unmodeled_bom_part_count": len(DRONE_BOM_SPARE_SPECS),
                "wo_drn_001_slot_hours_per_site_per_week": fmt_decimal(DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS),
            },
            "phase3_recurring_fab_bay_study_totals": {
                "by_site_allocated_hours_per_week": by_site_allocated,
                "by_site_remaining_hours_per_week": by_site_remaining,
                "source_ref": "examples/settlement-005/allocation/task-assignments.csv",
                "source_sha256": csv_sha,
                "task_assignments_row_count": phase3_meta["row_count"],
                "total_allocated_fab_bay_hours_per_week": fmt_decimal(portfolio_alloc_total),
                "total_capacity_fab_bay_hours_per_week": fmt_decimal(portfolio_cap_total),
                "total_remaining_fab_bay_hours_per_week": fmt_decimal(portfolio_rem_total),
            },
            "site_count": len(site_queues),
            "wo_ls_001_restoration_summary": {
                "enclosed_site_count": len(ENCLOSED_SITES),
                "enclosed_site_ids": list(ENCLOSED_SITES),
                "restored_wo_ls_001_hours_per_enclosed_site_per_week": fmt_decimal(WO_LS_001_RESTORED_WEEKLY_HOURS),
                "retired_hours_per_enclosed_site_per_week": fmt_decimal(RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS),
                "retired_part_id": "syringe_carriage",
                "retired_repo": "open-perfusion-rig",
                "retired_study_sum_hours_per_week": fmt_decimal(
                    RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS * Decimal(len(ENCLOSED_SITES))
                ),
            },
        },
        "project_id": "BUNKER-01",
        "readiness": "R0",
        "repo": REPO_NAME,
        "retired_from_settlement_004": {
            "cap_inc_study_hours_delta_vs_settlement_004": fmt_decimal(-retired_cap_inc_hours),
            "retired_cap_inc_increments": retired_cap_inc_records,
            "retired_recurring_slots": [
                {
                    "affected_site_ids": list(ENCLOSED_SITES),
                    "part_id": "syringe_carriage",
                    "previous_hours_per_enclosed_site_per_week": fmt_decimal(RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS),
                    "previous_study_sum_hours_per_week": fmt_decimal(
                        RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS * Decimal(len(ENCLOSED_SITES))
                    ),
                    "repo": "open-perfusion-rig",
                    "restored_wo_ls_001_hours_per_week": fmt_decimal(WO_LS_001_RESTORED_WEEKLY_HOURS),
                    "restored_work_order_id": "WO-LS-001",
                    "retired_in_scenario": True,
                }
            ],
        },
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "schema": CAP_INC_FAB_PLAN_V2_SCHEMA,
        "schema_version": CAP_INC_FAB_PLAN_V2_SCHEMA_VERSION,
        "simulation_only": True,
        "site_queues": site_queues,
        "source_inputs": {
            "cross_repo_references": {
                "follow_me_drone_agent_spares_fab_coupling_v2": {
                    "bytes": PINNED_DRONE_SPARES_COUPLING_V2_BYTES,
                    "commit": PINNED_DRONE_PHASE25C_COMMIT,
                    "path": "examples/settlement-005/spares-fab-coupling-v2.json",
                    "repo": "follow-me-drone-agent",
                    "sha256": PINNED_DRONE_SPARES_COUPLING_V2_SHA256,
                },
                "habitat_resource_sandbox_phase3_allocation_json": {
                    "bytes": PINNED_PHASE3_ALLOCATION_JSON_BYTES,
                    "commit": PINNED_HUB_PHASE3_COMMIT,
                    "path": "examples/settlement-005/allocation/allocation.json",
                    "repo": "habitat-resource-sandbox",
                    "sha256": PINNED_PHASE3_ALLOCATION_JSON_SHA256,
                },
                "habitat_resource_sandbox_phase3_task_assignments_csv": {
                    "bytes": PINNED_PHASE3_TASK_ASSIGNMENTS_BYTES,
                    "commit": PINNED_HUB_PHASE3_COMMIT,
                    "path": "examples/settlement-005/allocation/task-assignments.csv",
                    "repo": "habitat-resource-sandbox",
                    "sha256": PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256,
                },
                "humanoid_capability_roadmap_baseline": {
                    "bytes": PINNED_HUMANOID_ROADMAP_BYTES,
                    "path": "examples/settlement-003/capability-roadmap.json",
                    "repo": "humanoid-robotics",
                    "sha256": PINNED_HUMANOID_ROADMAP_SHA256,
                },
            },
            "local_inputs": {
                "deep_space_workshop_source_json": {
                    "bytes": ds_plan_bytes,
                    "path": "examples/settlement-004/cap-inc-fab-plan.json",
                    "sha256": ds_plan_sha,
                },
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
                "phase3_task_assignments_csv": {
                    "bytes": csv_bytes,
                    "path": "examples/settlement-005/allocation/task-assignments.csv",
                    "sha256": csv_sha,
                },
                "scenario_json": {
                    "bytes": scenario_bytes,
                    "path": "examples/settlement-005/scenario.json",
                    "sha256": scenario_sha,
                },
            },
        },
        "sustainability": "not_assessed",
        "synthetic": True,
        "zone_id": ZONE_ID,
    }

    errors = validate_cap_inc_fab_plan_v2(plan, scenario, scenario_sha)
    if errors:
        raise ConfigError("built invalid cap-inc-fab-plan-v2: " + "; ".join(errors))
    reject_private_location_data(plan, "capIncFabPlanV2")
    return plan


def validate_cap_inc_fab_plan_v2(
    obj: Any,
    scenario: dict[str, Any],
    scenario_sha256: str,
) -> list[str]:
    """Validate an open-construction-equipment/cap-inc-fab-plan/2 object."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["cap-inc-fab-plan-v2 root must be a JSON object"]
    if obj.get("schema") != CAP_INC_FAB_PLAN_V2_SCHEMA:
        errors.append(f"schema must be {CAP_INC_FAB_PLAN_V2_SCHEMA!r}")
    if obj.get("schema_version") != CAP_INC_FAB_PLAN_V2_SCHEMA_VERSION:
        errors.append(f"schema_version must be {CAP_INC_FAB_PLAN_V2_SCHEMA_VERSION!r}")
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
        or obj.get("one_time_construction_energy_included") is not False
        or obj.get("consumable_mass_kg") is not None
    ):
        errors.append("standing boundary/non-authorization/flight/habitability flags violated")

    gates = obj.get("bunker_human_gates")
    if (
        not isinstance(gates, dict)
        or gates.get("human_gates_total") != 15
        or gates.get("human_gates_resolved") != 0
        or gates.get("all_human_gates_unresolved") is not True
        or gates.get("acceptance_performed") is not False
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
        if "open_perfusion_rig_recurring_slot" in demand:
            errors.append("retired open_perfusion_rig_recurring_slot must be removed from demand_catalog")
        incs = demand.get("humanoid_cap_inc_increments")
        if not isinstance(incs, list) or len(incs) != 4:
            errors.append("humanoid_cap_inc_increments must have exactly 4 active increments")
        else:
            inc_ids = sorted(item.get("increment_id", "") for item in incs if isinstance(item, dict))
            if inc_ids != list(ACTIVE_CAP_INC_IDS):
                errors.append(f"active increment IDs mismatch: expected {list(ACTIVE_CAP_INC_IDS)}, got {inc_ids}")
            total_7 = Decimal("0")
            add_7 = Decimal("0")
            mach_7 = Decimal("0")
            total_8 = Decimal("0")
            for idx, inc in enumerate(incs):
                if (
                    inc.get("readiness") != "R0"
                    or inc.get("simulation_only") is not True
                    or inc.get("fabrication_release") is not False
                    or inc.get("eligible_for_fabrication") is not False
                ):
                    errors.append(f"humanoid_cap_inc_increments[{idx}] violates R0/simulation_only/no-release invariant")
                total_7 += parse_nonneg_decimal_str(inc.get("total_hours_across_roadmap_sites"))
                add_7 += parse_nonneg_decimal_str(inc.get("total_additive_hours_across_roadmap_sites"))
                mach_7 += parse_nonneg_decimal_str(inc.get("total_machining_hours_across_roadmap_sites"))
                total_8 += parse_nonneg_decimal_str(inc.get("total_hours_including_optional_deep_space_ship"))
            if total_7 != Decimal("301") or add_7 != Decimal("161") or mach_7 != Decimal("140") or total_8 != Decimal("346"):
                errors.append(
                    f"active CAP-INC conservation failed: 7-site={total_7} (add={add_7}, mach={mach_7}), 8-site={total_8}"
                )

        drone = demand.get("follow_me_drone_agent_wo_drn_001_unified")
        if not isinstance(drone, dict):
            errors.append("follow_me_drone_agent_wo_drn_001_unified missing")
        else:
            if (
                drone.get("cad_readiness") != "R2"
                or drone.get("bom_readiness") != "R0"
                or drone.get("measured") is not False
                or drone.get("none_is_flight_part") is not True
                or drone.get("double_counting_prevented") is not True
                or drone.get("streams_are_mutually_exclusive_phases") is not True
                or drone.get("oce_work_order_id") != "WO-DRN-001"
                or drone.get("wo_drn_001_weekly_slot_hours") != "3.5"
            ):
                errors.append("follow_me_drone_agent_wo_drn_001_unified flags/slot mismatch")
            rec = drone.get("recurring_steady_state_schedule") or {}
            kit = drone.get("one_time_cad_commissioning_kit") or {}
            if (
                rec.get("combined_weekly_bay_hours_baseline_per_site") != "3.019618"
                or rec.get("envelope_headroom_within_wo_drn_001_hours_per_week") != "0.480382"
                or kit.get("print_only_hours_per_kit") != "5.569722"
                or kit.get("setup_hours_per_kit") != "1"
                or kit.get("setup_inclusive_bay_hours_per_kit") != "6.569722"
            ):
                errors.append("follow_me_drone_agent_wo_drn_001_unified recurring/commissioning hours mismatch")

    declared_sites = sorted(s["site_id"] for s in scenario.get("sites", []))
    queues = obj.get("site_queues")
    if not isinstance(queues, list) or sorted(q.get("site_id", "") for q in queues if isinstance(q, dict)) != declared_sites:
        errors.append("site_queues must cover all 9 scenario sites exactly once")
    else:
        sum_alloc = Decimal("0")
        for idx, row in enumerate(queues):
            sid = row["site_id"]
            cap = row["capacity_hours_per_week"]
            rec = row["recurring_weekly_demand_hours"]
            hdr = row["headroom_hours_per_week"]
            total_c = parse_nonneg_decimal_str(cap["total_fab_bay_hours"])
            fab_c = parse_nonneg_decimal_str(cap["bay_fab_01_hours"])
            maint_c = parse_nonneg_decimal_str(cap["bay_maint_01_hours"])
            if fab_c + maint_c != total_c:
                errors.append(f"site_queues[{idx}] ({sid}) bay_fab_01 + bay_maint_01 != total_fab_bay")
            rec_tot = parse_nonneg_decimal_str(rec["total_recurring_fab_bay_hours"])
            rec_add = parse_nonneg_decimal_str(rec["total_recurring_additive_fab_hours"])
            rec_mnt = parse_nonneg_decimal_str(rec["machine_maintenance_fab_bay_hours"])
            if rec_add + rec_mnt != rec_tot:
                errors.append(f"site_queues[{idx}] ({sid}) recurring additive + maint != total")
            tasks_sum = sum(
                (parse_nonneg_decimal_str(t["hours_per_week"]) for t in rec.get("phase3_allocated_tasks", [])),
                Decimal("0"),
            )
            if tasks_sum != rec_tot:
                errors.append(f"site_queues[{idx}] ({sid}) phase3_allocated_tasks sum ({tasks_sum}) != total ({rec_tot})")
            rem_full = parse_nonneg_decimal_str(hdr["remaining_full_site_fab_bay_headroom"])
            if max(Decimal("0"), total_c - rec_tot) != rem_full:
                errors.append(f"site_queues[{idx}] ({sid}) remaining_full_site_fab_bay_headroom mismatch")
            if sid in ENCLOSED_SITES and hdr.get("remaining_wo_ls_001_headroom") != "5.25":
                errors.append(f"site_queues[{idx}] ({sid}) WO-LS-001 must be restored to full 5.25 h/wk")
            sum_alloc += rec_tot
        summary_tot = (
            (obj.get("portfolio_summary") or {})
            .get("phase3_recurring_fab_bay_study_totals", {})
            .get("total_allocated_fab_bay_hours_per_week")
        )
        if summary_tot is None or parse_nonneg_decimal_str(summary_tot) != sum_alloc:
            errors.append(f"portfolio_summary allocated fab_bay total ({summary_tot}) != site sum ({sum_alloc})")

    try:
        reject_private_location_data(obj, "capIncFabPlanV2")
    except ConfigError as exc:
        errors.append(str(exc))
    return errors


def write_cap_inc_fab_plan_v2(plan: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF cap-inc-fab-plan/2 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(plan)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_cap_inc_fab_plan_v2_outputs(plan: dict[str, Any], output_dir: str | Path) -> Path:
    """Write canonical result.json (cap-inc-fab-plan/2) into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    _check_safe_output_path(result_path)
    result_path.write_bytes(canonical_json_bytes(plan))
    return result_path


__all__ = [
    "ACTIVE_CAP_INC_IDS",
    "ACTIVE_CAP_INC_PRIORITY_META",
    "ACTIVE_CAP_INC_SPECS",
    "CAP_INC_FAB_PLAN_V2_GENERATED_BY",
    "CAP_INC_FAB_PLAN_V2_SCHEMA",
    "CAP_INC_FAB_PLAN_V2_SCHEMA_VERSION",
    "DRONE_BOM_SPARE_SPECS",
    "DRONE_RECURRING_TASK_ID",
    "DRONE_SITE_FLIGHT_HOURS_PER_WEEK",
    "DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS",
    "PINNED_DRONE_PHASE25C_COMMIT",
    "PINNED_DRONE_SPARES_COUPLING_V2_BYTES",
    "PINNED_DRONE_SPARES_COUPLING_V2_SHA256",
    "PINNED_HUB_PHASE3_COMMIT",
    "PINNED_HUMANOID_ROADMAP_BYTES",
    "PINNED_HUMANOID_ROADMAP_SHA256",
    "PINNED_PHASE3_ALLOCATION_JSON_BYTES",
    "PINNED_PHASE3_ALLOCATION_JSON_SHA256",
    "PINNED_PHASE3_TASK_ASSIGNMENTS_BYTES",
    "PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256",
    "PINNED_SCENARIO_V5_BYTES",
    "PINNED_SCENARIO_V5_SHA256",
    "RETIRED_CAP_INC_IDS",
    "build_cap_inc_fab_plan_v2",
    "canonical_json",
    "canonical_json_bytes",
    "validate_cap_inc_fab_plan_v2",
    "write_cap_inc_fab_plan_v2",
    "write_cap_inc_fab_plan_v2_outputs",
]

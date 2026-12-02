# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-006 Phase 4.1 workshop Gantt, slot-resolved power profile, and CTL-01 reconciliation.

AI-assisted personal hobby and learning module coupling ``open-construction-equipment``'s
multi-site ``fabrication_bay`` schedules (``examples/settlement-002/fab-schedule.json``),
conceptual CTL-01 implement matrix (``examples/settlement-003/implement-matrix.json``),
recurring operating-handoff baseline (``examples/operations/synthetic-operating-handoff.json``),
and compact ``deep-space-ship`` zero-g workshop allowance (``14 h/wk``, ``R0``
``declared_assumption``, NO ``machining_welding`` or earthmoving) directly against the frozen
``settlement-006`` Phase-3 Hub allocation outputs vendored under ``examples/settlement-006/hub/``:

- **Programmatic least-displacement ``fabrication_bay`` invariant:** reads
  ``examples/settlement-006/hub/task-assignments.csv``, ``site-summary.csv``, and
  ``counterfactual-cap-inc.csv`` directly, confirming ``80.652354 h/wk`` allocated to
  ``fabrication_bay`` across all 9 sites and all 4 counterfactual ``CAP-INC`` scenarios under
  ``prefer_non_humanoid_stationary_first`` with **0 ``fabrication_bay -> humanoid`` displacement**
  and **0 crew hours lost** vs legacy ``standard`` (saving ``65 / 0 / 6 / 102 kWh/wk`` Pocket Pal
  charging across ``baseline_r0`` / ``same_fleet`` / ``targeted_fleet_relief`` / ``full_fleet_relief``).
- **Deterministic week-by-week integer-week workshop Gantt (``P1-P2`` + ``W1..W11``):** compares
  **pooled ``BAY-FAB-01`` headroom** (``3-4`` integer weeks) vs **dedicated per-slot work-order
  isolation** (``6-11`` integer weeks, governed by ``moon-subsurface`` ``WO-ROB-001`` at
  ``10.605049 wk`` = ``11`` integer weeks) across recurring spares (``WO-DRN-001`` unified with
  ``follow-me-drone-agent`` ``3.019618 h/wk`` recurring envelope separated cleanly from the
  ``P1-P2`` ``6.569722 h`` pre-ops CAD commissioning kit, habitat/farm maintenance, and restored
  ``5.25 h/wk`` ``WO-LS-001``) and the 4 active ``CAP-INC-01/02/03/05`` increments (``10`` parts,
  ``301 h`` 7-site roadmap / ``346 h`` including optional ``deep-space-ship``).
- **Slot-resolved daily electrical & thermal load profiles:** derives exact slot-by-slot and
  24-hour hourly profiles across all schedule envelopes (``5.65`` Earth/Florida, ``7.535`` Moon,
  ``7.04`` Mars, ``4.9`` underwater, ``3.675`` orbital, ``3.92`` sky-island, ``2.1`` declared
  zero-g deep-space, ``0`` satellite ``kWh/d``), proving rural Florida workshop completion by
  ``14:10`` completely avoids the ``15:00-19:00`` storm-outage window (``0 kWh`` storm shed,
  ``50 min`` pre-storm margin).
- **Florida CTL-01 charger & energy reconciliation:** reconciles OCE's light-yard baseline
  (``8.380952 kWh/day`` = ``8.38 kWh/day`` at ``0.90`` efficiency from
  ``synthetic-operating-handoff.json``) against OCE's full-attachment rural-Florida duty
  (``24 h/wk``, ``189.45 kWh/wk`` machine / ``210.5 kWh/wk`` AC = ``35.083333 kWh/op-day`` over
  ``6`` op-days/wk from ``implement-matrix.json``; ``23 h/wk`` Phase-3 allocated), RFA's
  ``12 kWh/op-day`` (``10:00-11:30``, ``8 kW``) midday solar block, and the ``+23.083333 kWh/op-day``
  overnight ``00:00-07:00`` split top-up (``3.297619 kW <= 3.3 kW`` single-phase charger rating),
  restoring ``0 kWh`` wet-season storm shed on a ``135/140 kWh`` pack while preserving 100% of
  OCE's ``24 h/wk`` full-attachment duty.

Standing boundaries: strictly ``R0``, ``physical_fabrication_completed: false``,
``synthetic_illustrative_only: true``, ``BG-001..015 UNRESOLVED``, ``G0-G7 not_met``,
``sustainability: not_assessed``, ``simulation_only: true``, ``fabricationRelease: false``,
``constructionAuthorized: false``, ``constructionBlocked: true``, ``nonHabitable: true``,
``physical_flight_ready: false``, and ``habitability_assessed: false``.
"""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
import sys
from typing import Any

from .bunker import gate_evidence_ledger_export, load_bunker_registers
from .cap_inc_fab_plan_v2 import (
    ACTIVE_CAP_INC_IDS,
    ACTIVE_CAP_INC_PRIORITY_META,
    ACTIVE_CAP_INC_SPECS,
    DRONE_CAD_COMMISSIONING_ORDER,
    DRONE_RECURRING_TASK_ID,
    DRONE_SETUP_HOURS_PER_JOB,
    DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS,
    PINNED_DRONE_PHASE25C_COMMIT,
    PINNED_DRONE_SPARES_COUPLING_V2_BYTES,
    PINNED_DRONE_SPARES_COUPLING_V2_SHA256,
    PINNED_HUMANOID_ROADMAP_BYTES,
    PINNED_HUMANOID_ROADMAP_SHA256,
    REQUIRED_TASK_ASSIGNMENTS_COLUMNS,
    RETIRED_CAP_INC_IDS,
    _build_drone_coupling_catalog,
)
from .config import ConfigError
from .geohazard_rural import reject_private_location_data
from .resources import default_data_root
from .settlement import REPO_NAME, ZONE_ID, _check_safe_output_path
from .settlement_004 import (
    ATMOSPHERIC_DRONE_SITES,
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
    _extract_site_fab_capacities,
)
from .settlement_005 import (
    RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS,
    WO_LS_001_RESTORED_WEEKLY_HOURS,
)
from .settlement_006 import (
    PINNED_SCENARIO_V6_BYTES,
    PINNED_SCENARIO_V6_SHA256,
    _load_and_verify_deep_space_workshop_source,
    _load_and_verify_fab_schedule,
    _load_and_verify_implement_matrix,
    _load_and_verify_scenario_v6,
)
from .settlement_006_contract import (
    ContractError,
    PRIMARY_TIE_BREAK_MODE,
    RETIRED_REPOS,
    SCENARIO_ID,
    canonical_json,
    canonical_json_bytes,
    fmt_decimal,
    load_strict_json,
    parse_nonneg_decimal_str,
    sha256_bytes,
)

WORKSHOP_GANTT_V1_SCHEMA = "open-construction-equipment/workshop-gantt-and-power-profile/1"
WORKSHOP_GANTT_V1_SCHEMA_VERSION = "1.0.0"

# Frozen Phase-3 Hub settlement-006 allocation CSV pins (vendored under examples/settlement-006/hub/).
PINNED_PHASE3_S6_TASK_ASSIGNMENTS_BYTES = 76071
PINNED_PHASE3_S6_TASK_ASSIGNMENTS_SHA256 = (
    "3d7a84c5bf3f34e7f85f8b9bcfa8073255366a6bdcdb1528b795efbdc8535936"
)
PINNED_PHASE3_S6_SITE_SUMMARY_BYTES = 2203
PINNED_PHASE3_S6_SITE_SUMMARY_SHA256 = (
    "1b05b34a101a60f4ce982014cd9f19d3675774213e8256dca9b7b25a39923a34"
)
PINNED_PHASE3_S6_COUNTERFACTUAL_BYTES = 11704
PINNED_PHASE3_S6_COUNTERFACTUAL_SHA256 = (
    "bc39b6f51908caf6dbcbe7c8473b204e8fa582f126d1e1a22d8274f9923d794f"
)
# Updated Phase-5 Hub settlement-006 allocation.json read-only reference pin (Hub commit 27b8ed8c7a).
PINNED_PHASE3_S6_ALLOCATION_JSON_BYTES = 1592555
PINNED_PHASE3_S6_ALLOCATION_JSON_SHA256 = (
    "c0ba3a89a0501267e5c3a54ebf138d2a6adfd78c59292f9a857c6e4ace77c7c9"
)

# Frozen Phase-2 OCE settlement-006 operations contribution pin (must remain untouched).
PINNED_OPERATIONS_CONTRIBUTION_V6_BYTES = 12633
PINNED_OPERATIONS_CONTRIBUTION_V6_SHA256 = (
    "f52ac637e783d55b2e10c2ec6b23bfa653c62b91ee6b4ec2d077326246a93f9c"
)

# Read-only pinned rural-florida-agriculture settlement-006 storm-resilience reconciliation reference.
PINNED_RFA_STORM_RESILIENCE_BYTES = 154771
PINNED_RFA_STORM_RESILIENCE_SHA256 = (
    "ccd5c0f823c5f7aa4cd5e6ec56723562001b13350b93c6d0163d78866dfef65b"
)

WORKSHOP_GANTT_V1_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment workshop-gantt-v1 "
    "--scenario examples/settlement-006/scenario.json "
    "--task-assignments examples/settlement-006/hub/task-assignments.csv "
    "--site-summary examples/settlement-006/hub/site-summary.csv "
    "--counterfactual-cap-inc examples/settlement-006/hub/counterfactual-cap-inc.csv "
    "--out examples/settlement-006/workshop-gantt-and-power-profile.json"
)

REQUIRED_SITE_SUMMARY_COLUMNS: tuple[str, ...] = (
    "site_id",
    "tier",
    "primary_tie_break_mode",
    "task_unit_count",
    "total_demand_hours",
    "automated_hours",
    "crew_hours",
    "unallocated_hours",
    "s2_or_lower_crew_and_unallocated_hours",
    "s3_crew_hours",
    "automation_fraction",
    "crew_class_hours",
    "humanoid_hours",
    "drone_hours",
    "construction_equipment_hours",
    "fabrication_bay_hours",
    "software_agent_hours",
    "settlement_002_frozen_crosscheck_status",
    "settlement_002_adjusted_14_repo_status",
)

REQUIRED_COUNTERFACTUAL_COLUMNS: tuple[str, ...] = (
    "scenario_name",
    "site_id",
    "tier",
    "primary_tie_break_mode",
    "total_demand_hours",
    "automated_hours",
    "crew_hours",
    "unallocated_hours",
    "s2_or_lower_crew_and_unallocated_hours",
    "s3_crew_hours",
    "automation_fraction",
    "humanoid_capacity_hours",
    "humanoid_added_capacity_hours_vs_baseline",
    "humanoid_allocated_hours",
    "humanoid_remaining_hours",
    "humanoid_saturated",
    "fabrication_bay_allocated_hours",
    "pocket_pal_capacity_charging_kwh_per_week",
    "pocket_pal_allocated_charging_kwh_per_week",
    "crew_hours_freed_vs_baseline",
    "legacy_standard_humanoid_allocated_hours",
    "legacy_standard_fabrication_bay_allocated_hours",
    "legacy_standard_pocket_pal_allocated_charging_kwh_per_week",
    "charging_saved_vs_legacy_standard_kwh_per_week",
    "crew_delta_vs_legacy_standard_hours",
    "unique_longevity_demand_hours",
    "unique_longevity_automated_hours",
    "unique_longevity_crew_hours",
    "unique_longevity_automation_fraction",
    "counterfactual_simulation_only",
    "readiness",
    "physical_operation_authorized",
    "sterile_fluid_path",
    "gates_status",
)

COUNTERFACTUAL_SCENARIO_ORDER: tuple[str, ...] = (
    "baseline_r0",
    "post_cap_inc_same_fleet",
    "post_cap_inc_targeted_fleet_relief",
    "post_cap_inc_full_fleet_relief",
)

GANTT_PRE_BUILD_WEEK_IDS: tuple[str, ...] = ("P1", "P2")
GANTT_FABRICATION_WEEK_COUNT = 11
GANTT_FABRICATION_WEEK_IDS: tuple[str, ...] = tuple(
    f"W{index}" for index in range(1, GANTT_FABRICATION_WEEK_COUNT + 1)
)

FLORIDA_SOLAR_ENVELOPE_START_MINUTE = 540   # 09:00
FLORIDA_SOLAR_ENVELOPE_END_MINUTE = 840     # 14:00
FLORIDA_STORM_WINDOW_START_MINUTE = 900     # 15:00
FLORIDA_STORM_WINDOW_END_MINUTE = 1140      # 19:00

THERMAL_REJECTION_ELECTRICAL_COUPLING = Decimal("0.08")  # +8% matching Hub habitat-bus-closure-study/1
FLORIDA_OPERATING_DAYS_PER_WEEK = Decimal("6")
RFA_MIDDAY_CTL01_BLOCK_KWH = Decimal("12")
RFA_MIDDAY_CTL01_POWER_KW = Decimal("8")
RFA_MIDDAY_CTL01_DURATION_H = Decimal("1.5")
OVERNIGHT_SPLIT_DURATION_H = Decimal("7")  # 00:00-07:00 off-storm grid top-up window

# Deep-space compact zero-g daily workshop slots scaled from orbital-station 0.75x microgravity power.
DEEP_SPACE_DECLARED_DAILY_SLOTS: tuple[dict[str, Any], ...] = (
    {
        "average_power_kw": Decimal("1.2"),
        "duration_hours": Decimal("1.5"),
        "duration_minutes": 90,
        "electricity_kwh": Decimal("1.8"),
        "end_clock": "09:30",
        "end_minute": 570,
        "part_family": "zero_g_enclosed_additive_spares",
        "requesting_zone": "robotics-bay",
        "service_id": "fabrication_bay_time",
        "start_clock": "08:00",
        "start_minute": 480,
        "station_id": "BAY-FAB-01",
        "work_order_id": "WO-DS-ADD-01",
    },
    {
        "average_power_kw": Decimal("0.6"),
        "duration_hours": Decimal("0.5"),
        "duration_minutes": 30,
        "electricity_kwh": Decimal("0.3"),
        "end_clock": "10:10",
        "end_minute": 610,
        "part_family": "zero_g_small_bench_printer_and_fixture_maintenance",
        "requesting_zone": "fabrication-yard",
        "service_id": "equipment_maintenance",
        "start_clock": "09:40",
        "start_minute": 580,
        "station_id": "BAY-MAINT-01",
        "work_order_id": "WO-DS-MNT-01",
    },
)


def _ceil_int(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _verify_unresolved_bunker_gates_v6(
    root: Path,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
) -> dict[str, Any]:
    wb_path = (
        Path(work_breakdown)
        if work_breakdown is not None
        else (root / "projects/bunker01/construction/work-breakdown.csv")
    )
    qg_path = (
        Path(quality_gates)
        if quality_gates is not None
        else (root / "projects/bunker01/construction/quality-gates.csv")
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
            "refusing to emit settlement-006 workshop-gantt-and-power-profile"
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


def _parse_phase3_s6_task_assignments(
    csv_path: Path,
    declared_sites: set[str],
    retired_repos: set[str],
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, Any], str, int]:
    """Parse vendored settlement-006 Phase-3 task-assignments.csv for fab_bay & construction_equipment."""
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

    per_site_fab: dict[str, dict[str, Any]] = {
        sid: {
            "total_fab_bay": Decimal("0"),
            "total_additive": Decimal("0"),
            "humanoid_recurring_spares": Decimal("0"),
            "drone_recurring_spares": Decimal("0"),
            "other_additive": Decimal("0"),
            "machine_maintenance": Decimal("0"),
            "oce_maintenance": Decimal("0"),
            "humanoid_maintenance": Decimal("0"),
            "drone_maintenance": Decimal("0"),
            "other_maintenance": Decimal("0"),
            "tasks": [],
        }
        for sid in sorted(declared_sites)
    }
    per_site_eq: dict[str, dict[str, Any]] = {
        sid: {"total_construction_equipment": Decimal("0"), "tasks": []}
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
        cap_entries = [c.strip() for c in row["assigned_capabilities"].split(";") if c.strip()]

        if sid == "deep-space-ship" and task_id == f"{REPO_NAME}:deep-space-workshop-printer-maintenance":
            ds_printer_maint_performers = list(perfs)

        if "construction_equipment" in perfs:
            eq_hours = Decimal("0")
            matched_eq_caps: list[str] = []
            for entry in cap_entries:
                if "=" not in entry:
                    raise ConfigError(f"row {line_no} in {csv_path} has invalid assigned_capabilities token {entry!r}")
                cap_id, hours_str = entry.rsplit("=", 1)
                if cap_id == f"{REPO_NAME}:ctl01-construction-equipment":
                    eq_hours += parse_nonneg_decimal_str(hours_str)
                    matched_eq_caps.append(cap_id)
            if eq_hours <= 0:
                raise ConfigError(
                    f"row {line_no} ({task_id} @ {sid}) lists construction_equipment without positive CTL-01 hours"
                )
            per_site_eq[sid]["total_construction_equipment"] += eq_hours
            per_site_eq[sid]["tasks"].append(
                {
                    "assigned_capability_id": matched_eq_caps[0],
                    "hours_per_week": fmt_decimal(eq_hours),
                    "repo": repo,
                    "required_skills": skills,
                    "task_id": task_id,
                    "zone_id": row["zone_id"].strip(),
                }
            )

        if "fabrication_bay" not in perfs:
            continue

        fab_hours = Decimal("0")
        matched_caps: list[str] = []
        for entry in cap_entries:
            if "=" not in entry:
                raise ConfigError(f"row {line_no} in {csv_path} has invalid assigned_capabilities token {entry!r}")
            cap_id, hours_str = entry.rsplit("=", 1)
            if cap_id.startswith(f"{REPO_NAME}:fabrication-bay-"):
                fab_hours += parse_nonneg_decimal_str(hours_str)
                matched_caps.append(cap_id)

        if fab_hours <= 0 or not matched_caps:
            raise ConfigError(
                f"row {line_no} ({task_id} @ {sid}) lists performer_class fabrication_bay "
                "without positive open-construction-equipment:fabrication-bay-* hours"
            )

        site_acc = per_site_fab[sid]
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
            if repo == REPO_NAME:
                site_acc["oce_maintenance"] += fab_hours
            elif repo == "humanoid-robotics":
                site_acc["humanoid_maintenance"] += fab_hours
            elif repo == "follow-me-drone-agent":
                site_acc["drone_maintenance"] += fab_hours
            else:
                site_acc["other_maintenance"] += fab_hours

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

    for sid in per_site_fab:
        per_site_fab[sid]["tasks"].sort(key=lambda item: item["task_id"])
        per_site_eq[sid]["tasks"].sort(key=lambda item: item["task_id"])

    meta = {
        "row_count": len(rows),
        "deep_space_printer_maint_performer_classes": ds_printer_maint_performers,
    }
    return per_site_fab, per_site_eq, meta, csv_sha, csv_bytes


def _parse_phase3_s6_site_summary(
    csv_path: Path,
    declared_sites: set[str],
) -> tuple[dict[str, dict[str, Any]], str, int]:
    """Parse vendored settlement-006 Phase-3 site-summary.csv."""
    try:
        raw = csv_path.read_bytes()
    except OSError as exc:
        raise ConfigError(f"failed to read Phase-3 site-summary CSV {csv_path}: {exc}") from exc
    csv_sha = sha256_bytes(raw)
    csv_bytes = len(raw)

    try:
        reader = csv.DictReader(raw.decode("utf-8").splitlines(), strict=True)
        fieldnames = tuple(reader.fieldnames or ())
        if fieldnames != REQUIRED_SITE_SUMMARY_COLUMNS:
            raise ConfigError(
                f"unexpected site-summary.csv columns in {csv_path}: "
                f"expected {REQUIRED_SITE_SUMMARY_COLUMNS}, got {fieldnames}"
            )
        rows = list(reader)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ConfigError(f"malformed CSV in {csv_path}: {exc}") from exc

    by_site: dict[str, dict[str, Any]] = {}
    for line_no, row in enumerate(rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"row {line_no} in {csv_path} has ragged columns")
        sid = row["site_id"].strip()
        if sid not in declared_sites:
            raise ConfigError(f"row {line_no} in {csv_path} references undeclared site_id {sid!r}")
        if sid in by_site:
            raise ConfigError(f"duplicate site_id {sid!r} in {csv_path}")
        if row["primary_tie_break_mode"].strip() != PRIMARY_TIE_BREAK_MODE:
            raise ConfigError(
                f"site-summary.csv row {line_no} has tie-break mode {row['primary_tie_break_mode']!r}, "
                f"expected {PRIMARY_TIE_BREAK_MODE!r}"
            )
        by_site[sid] = {
            "tier": row["tier"].strip(),
            "task_unit_count": int(row["task_unit_count"].strip()),
            "total_demand_hours": parse_nonneg_decimal_str(row["total_demand_hours"]),
            "automated_hours": parse_nonneg_decimal_str(row["automated_hours"]),
            "crew_hours": parse_nonneg_decimal_str(row["crew_hours"]),
            "humanoid_hours": parse_nonneg_decimal_str(row["humanoid_hours"]),
            "drone_hours": parse_nonneg_decimal_str(row["drone_hours"]),
            "construction_equipment_hours": parse_nonneg_decimal_str(row["construction_equipment_hours"]),
            "fabrication_bay_hours": parse_nonneg_decimal_str(row["fabrication_bay_hours"]),
            "software_agent_hours": parse_nonneg_decimal_str(row["software_agent_hours"]),
        }

    missing = sorted(declared_sites - set(by_site))
    if missing:
        raise ConfigError(f"site-summary.csv missing sites: {', '.join(missing)}")
    return by_site, csv_sha, csv_bytes


def _parse_phase3_s6_counterfactual_cap_inc(
    csv_path: Path,
    declared_sites: set[str],
) -> tuple[dict[str, Any], str, int]:
    """Parse vendored settlement-006 counterfactual-cap-inc.csv and verify zero fab->humanoid displacement."""
    try:
        raw = csv_path.read_bytes()
    except OSError as exc:
        raise ConfigError(f"failed to read Phase-3 counterfactual CSV {csv_path}: {exc}") from exc
    csv_sha = sha256_bytes(raw)
    csv_bytes = len(raw)

    try:
        reader = csv.DictReader(raw.decode("utf-8").splitlines(), strict=True)
        fieldnames = tuple(reader.fieldnames or ())
        if fieldnames != REQUIRED_COUNTERFACTUAL_COLUMNS:
            raise ConfigError(
                f"unexpected counterfactual-cap-inc.csv columns in {csv_path}: "
                f"expected {REQUIRED_COUNTERFACTUAL_COLUMNS}, got {fieldnames}"
            )
        rows = list(reader)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ConfigError(f"malformed CSV in {csv_path}: {exc}") from exc

    by_scenario: dict[str, dict[str, dict[str, Any]]] = {}
    for line_no, row in enumerate(rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"row {line_no} in {csv_path} has ragged columns")
        scen = row["scenario_name"].strip()
        sid = row["site_id"].strip()
        if scen not in COUNTERFACTUAL_SCENARIO_ORDER:
            raise ConfigError(f"unexpected counterfactual scenario {scen!r} on row {line_no} of {csv_path}")
        if sid != "PORTFOLIO_TOTAL" and sid not in declared_sites:
            raise ConfigError(f"undeclared site_id {sid!r} on row {line_no} of {csv_path}")
        if row["primary_tie_break_mode"].strip() != PRIMARY_TIE_BREAK_MODE:
            raise ConfigError(f"unexpected primary_tie_break_mode on row {line_no} of {csv_path}")
        if (
            row["counterfactual_simulation_only"].strip().lower() != "true"
            or row["readiness"].strip() != "R0"
            or row["physical_operation_authorized"].strip().lower() != "false"
            or row["sterile_fluid_path"].strip().lower() != "false"
            or row["gates_status"].strip() != "BG-001..015 UNRESOLVED"
        ):
            raise ConfigError(f"counterfactual standing boundary violated on row {line_no} of {csv_path}")

        by_scenario.setdefault(scen, {})[sid] = {
            "crew_hours": parse_nonneg_decimal_str(row["crew_hours"]),
            "humanoid_allocated_hours": parse_nonneg_decimal_str(row["humanoid_allocated_hours"]),
            "fabrication_bay_allocated_hours": parse_nonneg_decimal_str(row["fabrication_bay_allocated_hours"]),
            "pocket_pal_allocated_charging_kwh_per_week": parse_nonneg_decimal_str(
                row["pocket_pal_allocated_charging_kwh_per_week"]
            ),
            "legacy_standard_humanoid_allocated_hours": parse_nonneg_decimal_str(
                row["legacy_standard_humanoid_allocated_hours"]
            ),
            "legacy_standard_fabrication_bay_allocated_hours": parse_nonneg_decimal_str(
                row["legacy_standard_fabrication_bay_allocated_hours"]
            ),
            "legacy_standard_pocket_pal_allocated_charging_kwh_per_week": parse_nonneg_decimal_str(
                row["legacy_standard_pocket_pal_allocated_charging_kwh_per_week"]
            ),
            "charging_saved_vs_legacy_standard_kwh_per_week": Decimal(
                row["charging_saved_vs_legacy_standard_kwh_per_week"].strip()
            ),
            "crew_delta_vs_legacy_standard_hours": Decimal(
                row["crew_delta_vs_legacy_standard_hours"].strip()
            ),
        }

    for scen in COUNTERFACTUAL_SCENARIO_ORDER:
        if scen not in by_scenario:
            raise ConfigError(f"counterfactual-cap-inc.csv missing scenario {scen!r}")
        expected_keys = declared_sites | {"PORTFOLIO_TOTAL"}
        if set(by_scenario[scen]) != expected_keys:
            raise ConfigError(f"counterfactual-cap-inc.csv scenario {scen!r} missing site rows")

    baseline_rows = by_scenario["baseline_r0"]
    baseline_fab_total = baseline_rows["PORTFOLIO_TOTAL"]["fabrication_bay_allocated_hours"]
    baseline_legacy_fab_total = baseline_rows["PORTFOLIO_TOTAL"]["legacy_standard_fabrication_bay_allocated_hours"]

    scenario_summaries: list[dict[str, Any]] = []
    max_primary_displacement = Decimal("0")
    all_sites_invariant = True
    all_crew_deltas_zero = True

    for scen in COUNTERFACTUAL_SCENARIO_ORDER:
        scen_rows = by_scenario[scen]
        site_sum_fab = sum(
            (scen_rows[sid]["fabrication_bay_allocated_hours"] for sid in sorted(declared_sites)),
            Decimal("0"),
        )
        port_row = scen_rows["PORTFOLIO_TOTAL"]
        if site_sum_fab != port_row["fabrication_bay_allocated_hours"]:
            raise ConfigError(
                f"counterfactual {scen} site fab_bay sum ({site_sum_fab}) != PORTFOLIO_TOTAL "
                f"({port_row['fabrication_bay_allocated_hours']})"
            )

        scen_primary_disp = Decimal("0")
        scen_legacy_disp_below_base = Decimal("0")
        for sid in sorted(declared_sites):
            base_h = baseline_rows[sid]["fabrication_bay_allocated_hours"]
            cur_h = scen_rows[sid]["fabrication_bay_allocated_hours"]
            if cur_h != base_h:
                all_sites_invariant = False
            if cur_h < base_h:
                scen_primary_disp += base_h - cur_h
            leg_base_h = baseline_rows[sid]["legacy_standard_fabrication_bay_allocated_hours"]
            leg_cur_h = scen_rows[sid]["legacy_standard_fabrication_bay_allocated_hours"]
            if leg_cur_h < leg_base_h:
                scen_legacy_disp_below_base += leg_base_h - leg_cur_h
            if scen_rows[sid]["crew_delta_vs_legacy_standard_hours"] != Decimal("0"):
                all_crew_deltas_zero = False

        if port_row["crew_delta_vs_legacy_standard_hours"] != Decimal("0"):
            all_crew_deltas_zero = False
        if scen_primary_disp > max_primary_displacement:
            max_primary_displacement = scen_primary_disp

        fab_retained_vs_legacy = (
            port_row["fabrication_bay_allocated_hours"]
            - port_row["legacy_standard_fabrication_bay_allocated_hours"]
        )
        scenario_summaries.append(
            {
                "charging_saved_vs_legacy_standard_kwh_per_week": fmt_decimal(
                    port_row["charging_saved_vs_legacy_standard_kwh_per_week"]
                ),
                "crew_delta_vs_legacy_standard_hours": fmt_decimal(
                    port_row["crew_delta_vs_legacy_standard_hours"]
                ),
                "legacy_standard_fab_bay_allocated_hours_per_week": fmt_decimal(
                    port_row["legacy_standard_fabrication_bay_allocated_hours"]
                ),
                "legacy_standard_fab_to_humanoid_displacement_below_baseline_hours": fmt_decimal(
                    scen_legacy_disp_below_base
                ),
                "legacy_standard_humanoid_allocated_hours_per_week": fmt_decimal(
                    port_row["legacy_standard_humanoid_allocated_hours"]
                ),
                "legacy_standard_pocket_pal_charging_kwh_per_week": fmt_decimal(
                    port_row["legacy_standard_pocket_pal_allocated_charging_kwh_per_week"]
                ),
                "primary_crew_hours_per_week": fmt_decimal(port_row["crew_hours"]),
                "primary_fab_bay_allocated_hours_per_week": fmt_decimal(
                    port_row["fabrication_bay_allocated_hours"]
                ),
                "primary_fab_bay_retained_vs_legacy_standard_hours": fmt_decimal(fab_retained_vs_legacy),
                "primary_fab_to_humanoid_displacement_hours": fmt_decimal(scen_primary_disp),
                "primary_humanoid_allocated_hours_per_week": fmt_decimal(
                    port_row["humanoid_allocated_hours"]
                ),
                "primary_pocket_pal_charging_kwh_per_week": fmt_decimal(
                    port_row["pocket_pal_allocated_charging_kwh_per_week"]
                ),
                "scenario_name": scen,
            }
        )

    baseline_per_site_legacy_delta: dict[str, dict[str, str]] = {}
    for sid in sorted(declared_sites):
        p_h = baseline_rows[sid]["fabrication_bay_allocated_hours"]
        l_h = baseline_rows[sid]["legacy_standard_fabrication_bay_allocated_hours"]
        baseline_per_site_legacy_delta[sid] = {
            "legacy_standard_fab_bay_hours_per_week": fmt_decimal(l_h),
            "primary_fab_bay_hours_per_week": fmt_decimal(p_h),
            "retained_by_stationary_first_hours_per_week": fmt_decimal(p_h - l_h),
        }

    result = {
        "all_four_scenarios_fab_bay_invariant": all_sites_invariant and max_primary_displacement == Decimal("0"),
        "all_sites_zero_crew_delta_vs_legacy_standard": all_crew_deltas_zero,
        "baseline_legacy_standard_fab_bay_hours_per_week": fmt_decimal(baseline_legacy_fab_total),
        "baseline_per_site_stationary_vs_legacy": baseline_per_site_legacy_delta,
        "baseline_primary_fab_bay_hours_per_week": fmt_decimal(baseline_fab_total),
        "baseline_retained_fab_bay_vs_legacy_standard_hours_per_week": fmt_decimal(
            baseline_fab_total - baseline_legacy_fab_total
        ),
        "max_primary_fab_to_humanoid_displacement_hours": fmt_decimal(max_primary_displacement),
        "primary_tie_break_mode": PRIMARY_TIE_BREAK_MODE,
        "scenarios": scenario_summaries,
        "zero_fabrication_bay_to_humanoid_displacement": max_primary_displacement == Decimal("0"),
        "_baseline_rows": baseline_rows,
    }
    return result, csv_sha, csv_bytes


def _build_pre_build_phase_gantt(
    site_id: str,
    is_atmospheric: bool,
) -> list[dict[str, Any]]:
    """Build deterministic P1-P2 pre-build/commissioning phase rows."""
    if not is_atmospheric:
        note = (
            "Optional pre-launch cargo manifest verification for 21 h machining_welding CAP-INC parts; "
            "0 h local drone commissioning kit."
            if site_id == "deep-space-ship"
            else (
                "Uncrewed platform hosts no local fabrication bay (0 h pre-build)."
                if site_id == "satellite-platform"
                else "Non-atmospheric site (no multirotor drone fleet): 0 h drone commissioning kit; "
                "fixture and datum staging occurs inside baseline BAY-MAINT-01 shift hours."
            )
        )
        return [
            {
                "activity_mode": "fixture_and_datum_readiness_prep",
                "drone_commissioning_kit_hours": "0",
                "notes": note,
                "one_time_cap_inc_hours": "0",
                "part_allocations": [],
                "phase": "pre_build_commissioning",
                "week_id": week_id,
                "wo_drn_001_pre_ops_capacity_hours": "0",
                "wo_drn_001_pre_ops_slack_hours": "0",
            }
            for week_id in GANTT_PRE_BUILD_WEEK_IDS
        ]

    ordered_cad = sorted(
        DRONE_PRINTABLE_PART_SPECS,
        key=lambda spec: DRONE_CAD_COMMISSIONING_ORDER[spec.part_id],
    )
    queue: list[dict[str, Any]] = []
    for part in ordered_cad:
        print_h = Decimal(part.estimated_seconds) / Decimal(3600)
        bay_h = Decimal(fmt_decimal(print_h + DRONE_SETUP_HOURS_PER_JOB))
        queue.append(
            {
                "part_id": part.part_id,
                "remaining": bay_h,
                "total": bay_h,
                "cumulative": Decimal("0"),
            }
        )

    rows: list[dict[str, Any]] = []
    for week_id in GANTT_PRE_BUILD_WEEK_IDS:
        budget = DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS
        used = Decimal("0")
        allocs: list[dict[str, Any]] = []
        for item in queue:
            if budget <= 0:
                break
            if item["remaining"] <= 0:
                continue
            take = min(budget, item["remaining"])
            item["remaining"] -= take
            item["cumulative"] += take
            budget -= take
            used += take
            allocs.append(
                {
                    "completed_in_week": item["remaining"] == Decimal("0"),
                    "cumulative_part_hours": fmt_decimal(item["cumulative"]),
                    "hours_in_week": fmt_decimal(take),
                    "is_flight_part": False,
                    "job_id": "DRONE-PRINTABLE-SPARES-KIT",
                    "measured": False,
                    "part_id": item["part_id"],
                    "part_total_hours": fmt_decimal(item["total"]),
                    "readiness": "R2",
                    "work_order_id": "WO-DRN-001",
                }
            )
        rows.append(
            {
                "activity_mode": "pre_ops_drone_cad_commissioning_kit_mutually_exclusive_with_recurring",
                "drone_commissioning_kit_hours": fmt_decimal(used),
                "notes": (
                    "Pre-operations 4-part R2 unprinted drone CAD commissioning kit (setup-inclusive "
                    "6.569722 h total) dispatched inside pre-ops 3.5 h/wk WO-DRN-001 slot before "
                    "steady-state W1 recurring spares begin (zero double-counting)."
                ),
                "one_time_cap_inc_hours": "0",
                "part_allocations": allocs,
                "phase": "pre_build_commissioning",
                "week_id": week_id,
                "wo_drn_001_pre_ops_capacity_hours": fmt_decimal(DRONE_WO_DRN_001_SLOT_WEEKLY_HOURS),
                "wo_drn_001_pre_ops_slack_hours": fmt_decimal(budget),
            }
        )
    if any(item["remaining"] != Decimal("0") for item in queue):
        raise ConfigError(f"drone commissioning kit did not finish within P1-P2 on {site_id}")
    return rows


def _applicable_cap_inc_parts_for_site(site_id: str) -> list[dict[str, Any]]:
    """Return priority-ordered active CAP-INC part records for a single site."""
    parts: list[dict[str, Any]] = []
    for inc in ACTIVE_CAP_INC_SPECS:
        if site_id not in inc.site_ids:
            continue
        for part in inc.parts:
            parts.append(
                {
                    "increment_id": inc.increment_id,
                    "part_id": part.part_id,
                    "process": part.process,
                    "oce_slot_category": part.oce_slot_category,
                    "work_order_id": SLOT_CATEGORY_TO_WORK_ORDER[part.oce_slot_category],
                    "hours_per_site": part.hours_per_site,
                }
            )
    return parts


def _build_pooled_bay_fab_01_gantt(
    *,
    site_id: str,
    rem_bay_fab: Decimal,
    recurring_add: Decimal,
    recurring_maint: Decimal,
    total_cap: Decimal,
    bay_fab_cap: Decimal,
    applicable_parts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Dispatch active CAP-INC parts week-by-week (W1..W11) across pooled BAY-FAB-01 headroom."""
    recurring_total = recurring_add + recurring_maint
    part_state = [
        {
            **part,
            "remaining": part["hours_per_site"],
            "cumulative": Decimal("0"),
            "start_week": None,
            "end_week": None,
        }
        for part in applicable_parts
    ]
    inc_part_counts: dict[str, int] = {}
    inc_completed_counts: dict[str, int] = {}
    for item in part_state:
        inc_id = item["increment_id"]
        inc_part_counts[inc_id] = inc_part_counts.get(inc_id, 0) + 1
        inc_completed_counts.setdefault(inc_id, 0)

    weeks: list[dict[str, Any]] = []
    inc_milestones: dict[str, str] = {}
    last_active_week = 0

    for week_index, week_id in enumerate(GANTT_FABRICATION_WEEK_IDS, start=1):
        budget = rem_bay_fab
        used_cap_inc = Decimal("0")
        allocs: list[dict[str, Any]] = []
        completed_incs: list[str] = []

        for item in part_state:
            if budget <= 0:
                break
            if item["remaining"] <= 0:
                continue
            take = min(budget, item["remaining"])
            item["remaining"] -= take
            item["cumulative"] += take
            if item["start_week"] is None:
                item["start_week"] = week_id
            completed_now = item["remaining"] == Decimal("0")
            if completed_now:
                item["end_week"] = week_id
                inc_id = item["increment_id"]
                inc_completed_counts[inc_id] += 1
                if inc_completed_counts[inc_id] == inc_part_counts[inc_id]:
                    completed_incs.append(inc_id)
                    inc_milestones[inc_id] = week_id
            budget -= take
            used_cap_inc += take
            last_active_week = week_index
            allocs.append(
                {
                    "completed_in_week": completed_now,
                    "cumulative_part_hours": fmt_decimal(item["cumulative"]),
                    "hours_in_week": fmt_decimal(take),
                    "increment_id": item["increment_id"],
                    "part_id": item["part_id"],
                    "part_total_hours": fmt_decimal(item["hours_per_site"]),
                    "process": item["process"],
                    "work_order_id": item["work_order_id"],
                }
            )

        total_bay_fab = recurring_add + used_cap_inc
        total_site_fab = recurring_total + used_cap_inc
        fab_util = (total_bay_fab / bay_fab_cap) if bay_fab_cap > 0 else Decimal("0")
        site_util = (total_site_fab / total_cap) if total_cap > 0 else Decimal("0")

        weeks.append(
            {
                "bay_fab_01_utilization_fraction": fmt_decimal(fab_util),
                "increments_completed_in_week": completed_incs,
                "one_time_cap_inc_hours": fmt_decimal(used_cap_inc),
                "part_allocations": allocs,
                "recurring_bay_fab_01_hours": fmt_decimal(recurring_add),
                "recurring_bay_maint_01_hours": fmt_decimal(recurring_maint),
                "recurring_total_fab_bay_hours": fmt_decimal(recurring_total),
                "remaining_unused_bay_fab_01_hours": fmt_decimal(max(Decimal("0"), bay_fab_cap - total_bay_fab)),
                "site_fab_bay_utilization_fraction": fmt_decimal(site_util),
                "total_bay_fab_01_hours": fmt_decimal(total_bay_fab),
                "total_site_fab_bay_hours": fmt_decimal(total_site_fab),
                "week_id": week_id,
                "week_index": week_index,
            }
        )

    unscheduled = [item["part_id"] for item in part_state if item["remaining"] != Decimal("0")]
    if unscheduled:
        raise ConfigError(f"pooled BAY-FAB-01 Gantt failed to complete parts on {site_id}: {unscheduled}")

    total_cap_inc = sum((item["hours_per_site"] for item in part_state), Decimal("0"))
    exact_weeks = (total_cap_inc / rem_bay_fab) if (total_cap_inc > 0 and rem_bay_fab > 0) else None
    part_summary = [
        {
            "end_week": item["end_week"],
            "hours_per_site": fmt_decimal(item["hours_per_site"]),
            "increment_id": item["increment_id"],
            "part_id": item["part_id"],
            "process": item["process"],
            "start_week": item["start_week"],
            "work_order_id": item["work_order_id"],
        }
        for item in part_state
    ]
    return {
        "allocation_mode": "pooled_bay_fab_01",
        "increment_completion_weeks": inc_milestones,
        "makespan_exact_weeks": fmt_decimal(exact_weeks) if exact_weeks is not None else None,
        "makespan_integer_weeks": last_active_week if total_cap_inc > 0 else 0,
        "part_schedule_summary": part_summary,
        "total_cap_inc_hours_scheduled": fmt_decimal(total_cap_inc),
        "weekly_headroom_budget_hours": fmt_decimal(rem_bay_fab),
        "weeks": weeks,
    }


def _build_dedicated_slot_gantt(
    *,
    site_id: str,
    rem_by_wo: dict[str, Decimal],
    recurring_add: Decimal,
    recurring_maint: Decimal,
    total_cap: Decimal,
    bay_fab_cap: Decimal,
    applicable_parts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Dispatch active CAP-INC parts week-by-week (W1..W11) strictly inside dedicated WO slots."""
    recurring_total = recurring_add + recurring_maint
    part_state = [
        {
            **part,
            "remaining": part["hours_per_site"],
            "cumulative": Decimal("0"),
            "start_week": None,
            "end_week": None,
        }
        for part in applicable_parts
    ]
    by_wo_queue: dict[str, list[dict[str, Any]]] = {wo: [] for wo in DEDICATED_FAB_WORK_ORDERS}
    inc_part_counts: dict[str, int] = {}
    inc_completed_counts: dict[str, int] = {}
    for item in part_state:
        by_wo_queue[item["work_order_id"]].append(item)
        inc_id = item["increment_id"]
        inc_part_counts[inc_id] = inc_part_counts.get(inc_id, 0) + 1
        inc_completed_counts.setdefault(inc_id, 0)

    weeks: list[dict[str, Any]] = []
    inc_milestones: dict[str, str] = {}
    last_active_week = 0

    for week_index, week_id in enumerate(GANTT_FABRICATION_WEEK_IDS, start=1):
        used_cap_inc = Decimal("0")
        slot_used: dict[str, Decimal] = {wo: Decimal("0") for wo in DEDICATED_FAB_WORK_ORDERS}
        allocs: list[dict[str, Any]] = []
        completed_incs: list[str] = []

        for wo in DEDICATED_FAB_WORK_ORDERS:
            budget = rem_by_wo[wo]
            for item in by_wo_queue[wo]:
                if budget <= 0:
                    break
                if item["remaining"] <= 0:
                    continue
                take = min(budget, item["remaining"])
                item["remaining"] -= take
                item["cumulative"] += take
                if item["start_week"] is None:
                    item["start_week"] = week_id
                completed_now = item["remaining"] == Decimal("0")
                if completed_now:
                    item["end_week"] = week_id
                    inc_id = item["increment_id"]
                    inc_completed_counts[inc_id] += 1
                    if inc_completed_counts[inc_id] == inc_part_counts[inc_id]:
                        completed_incs.append(inc_id)
                        inc_milestones[inc_id] = week_id
                budget -= take
                slot_used[wo] += take
                used_cap_inc += take
                last_active_week = week_index
                allocs.append(
                    {
                        "completed_in_week": completed_now,
                        "cumulative_part_hours": fmt_decimal(item["cumulative"]),
                        "hours_in_week": fmt_decimal(take),
                        "increment_id": item["increment_id"],
                        "part_id": item["part_id"],
                        "part_total_hours": fmt_decimal(item["hours_per_site"]),
                        "process": item["process"],
                        "work_order_id": wo,
                    }
                )

        total_bay_fab = recurring_add + used_cap_inc
        total_site_fab = recurring_total + used_cap_inc
        fab_util = (total_bay_fab / bay_fab_cap) if bay_fab_cap > 0 else Decimal("0")
        site_util = (total_site_fab / total_cap) if total_cap > 0 else Decimal("0")

        weeks.append(
            {
                "bay_fab_01_utilization_fraction": fmt_decimal(fab_util),
                "cap_inc_hours_by_work_order": {wo: fmt_decimal(slot_used[wo]) for wo in DEDICATED_FAB_WORK_ORDERS},
                "increments_completed_in_week": sorted(completed_incs),
                "one_time_cap_inc_hours": fmt_decimal(used_cap_inc),
                "part_allocations": allocs,
                "recurring_bay_fab_01_hours": fmt_decimal(recurring_add),
                "recurring_bay_maint_01_hours": fmt_decimal(recurring_maint),
                "recurring_total_fab_bay_hours": fmt_decimal(recurring_total),
                "remaining_unused_bay_fab_01_hours": fmt_decimal(max(Decimal("0"), bay_fab_cap - total_bay_fab)),
                "site_fab_bay_utilization_fraction": fmt_decimal(site_util),
                "total_bay_fab_01_hours": fmt_decimal(total_bay_fab),
                "total_site_fab_bay_hours": fmt_decimal(total_site_fab),
                "week_id": week_id,
                "week_index": week_index,
            }
        )

    unscheduled = [item["part_id"] for item in part_state if item["remaining"] != Decimal("0")]
    if unscheduled:
        raise ConfigError(f"dedicated-slot Gantt failed to complete parts on {site_id}: {unscheduled}")

    slot_makespans_exact: dict[str, str | None] = {}
    slot_makespans_int: dict[str, int] = {}
    max_exact: Decimal | None = None
    bottleneck_wo: str | None = None
    for wo in DEDICATED_FAB_WORK_ORDERS:
        wo_dem = sum((item["hours_per_site"] for item in by_wo_queue[wo]), Decimal("0"))
        wo_hdr = rem_by_wo[wo]
        if wo_dem == 0:
            slot_makespans_exact[wo] = "0" if wo_hdr > 0 else None
            slot_makespans_int[wo] = 0
        elif wo_hdr > 0:
            wk = wo_dem / wo_hdr
            slot_makespans_exact[wo] = fmt_decimal(wk)
            slot_makespans_int[wo] = _ceil_int(wk)
            if max_exact is None or wk > max_exact:
                max_exact = wk
                bottleneck_wo = wo
        else:
            slot_makespans_exact[wo] = None
            slot_makespans_int[wo] = 0

    total_cap_inc = sum((item["hours_per_site"] for item in part_state), Decimal("0"))
    part_summary = [
        {
            "end_week": item["end_week"],
            "hours_per_site": fmt_decimal(item["hours_per_site"]),
            "increment_id": item["increment_id"],
            "part_id": item["part_id"],
            "process": item["process"],
            "start_week": item["start_week"],
            "work_order_id": item["work_order_id"],
        }
        for item in part_state
    ]
    return {
        "allocation_mode": "dedicated_work_order_slots",
        "bottleneck_work_order": bottleneck_wo,
        "increment_completion_weeks": inc_milestones,
        "makespan_exact_weeks": fmt_decimal(max_exact) if max_exact is not None else None,
        "makespan_integer_weeks": last_active_week if total_cap_inc > 0 else 0,
        "part_schedule_summary": part_summary,
        "slot_headroom_budget_hours_by_work_order": {
            wo: fmt_decimal(rem_by_wo[wo]) for wo in DEDICATED_FAB_WORK_ORDERS
        },
        "slot_makespan_exact_weeks_by_work_order": slot_makespans_exact,
        "slot_makespan_integer_weeks_by_work_order": slot_makespans_int,
        "total_cap_inc_hours_scheduled": fmt_decimal(total_cap_inc),
        "weeks": weeks,
    }


def _build_site_daily_power_and_thermal_profile(
    *,
    site_id: str,
    fab_schedule_by_site: dict[str, dict[str, Any]],
    recurring_add_weekly: Decimal,
    recurring_maint_weekly: Decimal,
    bay_fab_cap_weekly: Decimal,
    bay_maint_cap_weekly: Decimal,
) -> dict[str, Any]:
    """Build exact slot-resolved and 24h hourly daily electrical & thermal load profile for a site."""
    is_open_air_florida = site_id == "earth-surface-rural-florida"
    source_site = "earth-subsurface" if is_open_air_florida else site_id

    if site_id == "deep-space-ship":
        raw_slots = [dict(slot) for slot in DEEP_SPACE_DECLARED_DAILY_SLOTS]
        power_multiplier = Decimal("0.75")
        profile_basis = "declared_zero_g_compact_workshop_scaled_from_orbital_0_75x_power"
        profile_source_ref = "examples/settlement-004/cap-inc-fab-plan.json"
        active = True
    elif site_id == "satellite-platform":
        raw_slots = []
        power_multiplier = Decimal("0")
        profile_basis = "inactive_uncrewed_platform_no_local_workshop"
        profile_source_ref = "examples/settlement-002/fab-schedule.json"
        active = False
    else:
        src = fab_schedule_by_site[source_site]
        raw_slots = [
            {
                "average_power_kw": Decimal(str(sl["average_power_kw"])),
                "duration_hours": Decimal(str(sl["duration_hours"])),
                "duration_minutes": int(sl["duration_minutes"]),
                "electricity_kwh": Decimal(str(sl["electricity_kwh"])),
                "end_clock": str(sl["end_clock"]),
                "end_minute": int(sl["end_minute"]),
                "part_family": str(sl["part_family"]),
                "requesting_zone": str(sl["requesting_zone"]),
                "service_id": str(sl["service_id"]),
                "start_clock": str(sl["start_clock"]),
                "start_minute": int(sl["start_minute"]),
                "station_id": str(sl["station_id"]),
                "work_order_id": str(sl["work_order_id"]),
            }
            for sl in src.get("scheduled_slots", [])
        ]
        power_multiplier = Decimal(str(src["power_multiplier"]))
        profile_basis = (
            "derived_from_fab_schedule_earth_terrestrial_profile"
            if is_open_air_florida
            else "derived_from_fab_schedule_v1"
        )
        profile_source_ref = "examples/settlement-002/fab-schedule.json"
        active = bool(src.get("active"))

    slot_rows: list[dict[str, Any]] = []
    fab_kwh_d = Decimal("0")
    maint_kwh_d = Decimal("0")
    fab_h_d = Decimal("0")
    maint_h_d = Decimal("0")
    peak_kw = Decimal("0")

    hourly_kwh = [Decimal("0")] * 24
    hourly_peak_kw = [Decimal("0")] * 24
    hourly_wos: list[list[str]] = [[] for _ in range(24)]

    for sl in raw_slots:
        p_kw: Decimal = sl["average_power_kw"]
        dur_h: Decimal = sl["duration_hours"]
        elec: Decimal = sl["electricity_kwh"]
        if p_kw * dur_h != elec:
            raise ConfigError(f"slot electricity mismatch on {site_id} {sl['work_order_id']}")
        if sl["station_id"] == "BAY-FAB-01":
            fab_kwh_d += elec
            fab_h_d += dur_h
        else:
            maint_kwh_d += elec
            maint_h_d += dur_h
        if p_kw > peak_kw:
            peak_kw = p_kw

        st_min = sl["start_minute"]
        en_min = sl["end_minute"]
        for hour in range(24):
            ov = max(0, min(en_min, (hour + 1) * 60) - max(st_min, hour * 60))
            if ov > 0:
                hourly_kwh[hour] += p_kw * Decimal(ov) / Decimal(60)
                if p_kw > hourly_peak_kw[hour]:
                    hourly_peak_kw[hour] = p_kw
                if sl["work_order_id"] not in hourly_wos[hour]:
                    hourly_wos[hour].append(sl["work_order_id"])

        slot_rows.append(
            {
                "average_power_kw": fmt_decimal(p_kw),
                "duration_hours": fmt_decimal(dur_h),
                "duration_minutes": sl["duration_minutes"],
                "electricity_kwh": fmt_decimal(elec),
                "end_clock": sl["end_clock"],
                "end_minute": en_min,
                "part_family": sl["part_family"],
                "requesting_zone": sl["requesting_zone"],
                "service_id": sl["service_id"],
                "start_clock": sl["start_clock"],
                "start_minute": st_min,
                "station_id": sl["station_id"],
                "thermal_peak_kw_th": fmt_decimal(p_kw),
                "thermal_rejection_kwh_th": fmt_decimal(elec),
                "work_order_id": sl["work_order_id"],
            }
        )

    total_kwh_d = fab_kwh_d + maint_kwh_d
    hourly_rows = [
        {
            "active_work_order_ids": hourly_wos[hour],
            "average_power_kw": fmt_decimal(hourly_kwh[hour]),
            "electricity_kwh": fmt_decimal(hourly_kwh[hour]),
            "hour_index": hour,
            "peak_slot_power_kw": fmt_decimal(hourly_peak_kw[hour]),
            "thermal_rejection_kwh_th": fmt_decimal(hourly_kwh[hour]),
            "window_hhmm": f"{hour:02d}:00-{hour + 1:02d}:00",
        }
        for hour in range(24)
    ]

    # Station-weighted average power for Phase-3 recurring utilized daily energy share.
    fab_avg_kw = (fab_kwh_d / fab_h_d) if fab_h_d > 0 else Decimal("0")
    maint_avg_kw = (maint_kwh_d / maint_h_d) if maint_h_d > 0 else Decimal("0")
    rec_fab_kwh_d = (recurring_add_weekly / Decimal(7)) * fab_avg_kw
    rec_maint_kwh_d = (recurring_maint_weekly / Decimal(7)) * maint_avg_kw
    rec_total_kwh_d = rec_fab_kwh_d + rec_maint_kwh_d
    cap_inc_incremental_max_kwh_d = max(Decimal("0"), fab_kwh_d - rec_fab_kwh_d) if site_id in SEVEN_ACTIVE_WORKSHOP_SITES else Decimal("0")

    # Closed habitats incur +8% electrical thermal-rejection overhead (matching Hub bus closure study).
    enclosed_coupling_overhead = total_kwh_d * THERMAL_REJECTION_ELECTRICAL_COUPLING
    applied_thermal_overhead = Decimal("0") if (is_open_air_florida or not active) else enclosed_coupling_overhead
    coupled_total_kwh_d = total_kwh_d + applied_thermal_overhead

    # Window overlaps computed directly from the 24h rounded hourly bins for exact conservation.
    pre_solar_kwh = sum((Decimal(hourly_rows[h]["electricity_kwh"]) for h in range(0, 9)), Decimal("0"))
    solar_env_kwh = sum((Decimal(hourly_rows[h]["electricity_kwh"]) for h in range(9, 14)), Decimal("0"))
    post_solar_pre_storm_kwh = sum((Decimal(hourly_rows[h]["electricity_kwh"]) for h in range(14, 15)), Decimal("0"))
    storm_win_kwh = sum((Decimal(hourly_rows[h]["electricity_kwh"]) for h in range(15, 19)), Decimal("0"))

    first_start_clock = raw_slots[0]["start_clock"] if raw_slots else None
    last_end_clock = raw_slots[-1]["end_clock"] if raw_slots else None
    last_end_minute = raw_slots[-1]["end_minute"] if raw_slots else None
    occupied_span_min = (raw_slots[-1]["end_minute"] - raw_slots[0]["start_minute"]) if raw_slots else 0
    active_min = sum(sl["duration_minutes"] for sl in raw_slots)

    return {
        "active": active,
        "daily_totals": {
            "active_minutes": active_min,
            "applied_thermal_rejection_coupling_factor": (
                "0" if (is_open_air_florida or not active) else fmt_decimal(THERMAL_REJECTION_ELECTRICAL_COUPLING)
            ),
            "bay_fab_01_average_power_kw": fmt_decimal(fab_avg_kw),
            "bay_fab_01_electricity_kwh_per_day": fmt_decimal(fab_kwh_d),
            "bay_maint_01_average_power_kw": fmt_decimal(maint_avg_kw),
            "bay_maint_01_electricity_kwh_per_day": fmt_decimal(maint_kwh_d),
            "cap_inc_max_incremental_bay_fab_01_kwh_per_day": fmt_decimal(cap_inc_incremental_max_kwh_d),
            "coupled_workshop_electrical_demand_kwh_per_day": fmt_decimal(coupled_total_kwh_d),
            "enclosed_bay_reference_thermal_overhead_kwh_per_day": fmt_decimal(enclosed_coupling_overhead),
            "first_law_waste_heat_kwh_th_per_day": fmt_decimal(total_kwh_d),
            "first_slot_start_clock": first_start_clock,
            "last_slot_end_clock": last_end_clock,
            "last_slot_end_minute": last_end_minute,
            "mean_24h_electrical_power_kw": fmt_decimal(total_kwh_d / Decimal(24)),
            "mean_24h_thermal_rejection_kw_th": fmt_decimal(total_kwh_d / Decimal(24)),
            "occupied_span_minutes": occupied_span_min,
            "peak_slot_electrical_power_kw": fmt_decimal(peak_kw),
            "peak_slot_thermal_rejection_kw_th": fmt_decimal(peak_kw),
            "phase3_recurring_utilized_bay_fab_01_kwh_per_day": fmt_decimal(rec_fab_kwh_d),
            "phase3_recurring_utilized_bay_maint_01_kwh_per_day": fmt_decimal(rec_maint_kwh_d),
            "phase3_recurring_utilized_total_kwh_per_day": fmt_decimal(rec_total_kwh_d),
            "thermal_rejection_electrical_overhead_kwh_per_day": fmt_decimal(applied_thermal_overhead),
            "thermal_rejection_mode": (
                "ambient_ventilated_surface_shop_with_enclosed_chiller_reference"
                if is_open_air_florida
                else ("none_inactive" if not active else "closed_habitat_first_law_plus_8pct_chiller_coupling")
            ),
            "weekly_workshop_electricity_kwh_per_week": fmt_decimal(total_kwh_d * Decimal(7)),
            "workshop_electricity_kwh_per_day": fmt_decimal(total_kwh_d),
        },
        "hourly_load_profile_24h": hourly_rows,
        "power_multiplier": fmt_decimal(power_multiplier),
        "profile_basis": profile_basis,
        "profile_source_ref": profile_source_ref,
        "scheduled_slot_profile": slot_rows,
        "site_id": site_id,
        "window_energy_breakdown_kwh": {
            "in_0000_0900_pre_solar_kwh": fmt_decimal(pre_solar_kwh),
            "in_0900_1400_solar_envelope_kwh": fmt_decimal(solar_env_kwh),
            "in_1400_1500_post_solar_pre_storm_kwh": fmt_decimal(post_solar_pre_storm_kwh),
            "in_1500_1900_storm_window_kwh": fmt_decimal(storm_win_kwh),
        },
    }


def _build_florida_ctl01_reconciliation(
    *,
    operating_handoff_path: Path,
    implement_matrix: dict[str, Any],
    florida_eq_allocated_hours: Decimal,
    florida_workshop_daily_kwh: Decimal,
    florida_workshop_end_clock: str,
    florida_workshop_storm_kwh: Decimal,
) -> tuple[dict[str, Any], str, int]:
    """Reconcile OCE baseline, full-attachment CTL-01 duty, and RFA solar/overnight split."""
    try:
        handoff, handoff_raw = load_strict_json(operating_handoff_path)
    except (OSError, ContractError) as exc:
        raise ConfigError(f"failed to load operating-handoff {operating_handoff_path}: {exc}") from exc
    if not isinstance(handoff, dict) or handoff.get("handoffId") != "OCE-CTL-01-OPERATING-HANDOFF-001":
        raise ConfigError(f"unexpected operating-handoff document in {operating_handoff_path}")

    charging = handoff["chargingWindow"]
    charger_kw = Decimal(str(charging["chargerInput_kW"]))
    charge_eff = Decimal(str(charging["chargingEfficiency"]))
    window_h = Decimal(str(charging["windowDuration_h"]))
    single_phase_window_kwh = charger_kw * window_h

    baseline_delivered_per_day = Decimal("0")
    baseline_hours_per_day = Decimal("0")
    for cycle in handoff["taskCycles"]:
        p_kw = Decimal(str(cycle["modeledAveragePower_kW"]))
        dur_h = Decimal(str(cycle["cycleDuration_h"]))
        count = Decimal(str(cycle["cyclesPerPeriod"]))
        cadence = cycle["cadenceUnit"]
        if cadence == "day":
            factor = Decimal("1")
        elif cadence == "week":
            factor = Decimal("1") / Decimal("7")
        else:
            raise ConfigError(f"unexpected cadenceUnit {cadence!r} in {operating_handoff_path}")
        baseline_hours_per_day += dur_h * count * factor
        baseline_delivered_per_day += p_kw * dur_h * count * factor

    baseline_ac_per_day = baseline_delivered_per_day / charge_eff
    baseline_ac_per_week = baseline_ac_per_day * Decimal("7")
    baseline_ac_if_6_op_days = baseline_ac_per_week / FLORIDA_OPERATING_DAYS_PER_WEEK

    farm_duty_h_wk = parse_nonneg_decimal_str(implement_matrix["summary"]["total_farm_duty_hours_per_week"])
    farm_machine_kwh_wk = parse_nonneg_decimal_str(implement_matrix["summary"]["total_farm_energy_kwh_per_week"])
    farm_machine_kwh_op_day = farm_machine_kwh_wk / FLORIDA_OPERATING_DAYS_PER_WEEK
    farm_ac_kwh_wk = farm_machine_kwh_wk / charge_eff
    farm_ac_kwh_op_day = farm_ac_kwh_wk / FLORIDA_OPERATING_DAYS_PER_WEEK

    single_phase_hours_required_full = farm_ac_kwh_op_day / charger_kw
    exceeds_6h_single_phase_kwh = farm_ac_kwh_op_day - single_phase_window_kwh

    phase3_scaled_ac_kwh_wk = farm_ac_kwh_wk * (florida_eq_allocated_hours / farm_duty_h_wk)
    phase3_scaled_ac_kwh_op_day = phase3_scaled_ac_kwh_wk / FLORIDA_OPERATING_DAYS_PER_WEEK

    rfa_block_kwh_wk = RFA_MIDDAY_CTL01_BLOCK_KWH * FLORIDA_OPERATING_DAYS_PER_WEEK
    rfa_block_pack_kwh_op_day = RFA_MIDDAY_CTL01_BLOCK_KWH * charge_eff
    overnight_gap_kwh_op_day = farm_ac_kwh_op_day - RFA_MIDDAY_CTL01_BLOCK_KWH
    overnight_gap_kwh_wk = farm_ac_kwh_wk - rfa_block_kwh_wk
    overnight_avg_kw = overnight_gap_kwh_op_day / OVERNIGHT_SPLIT_DURATION_H
    overnight_fits_3_3kw = overnight_avg_kw <= charger_kw

    rfa_share_fraction = RFA_MIDDAY_CTL01_BLOCK_KWH / farm_ac_kwh_op_day
    full_to_rfa_ratio = farm_ac_kwh_op_day / RFA_MIDDAY_CTL01_BLOCK_KWH
    full_to_baseline_ratio = farm_ac_kwh_op_day / baseline_ac_per_day

    reconciliation = {
        "combined_florida_oce_op_day_electrical_summary": {
            "ctl01_midday_solar_1000_1130_kwh": fmt_decimal(RFA_MIDDAY_CTL01_BLOCK_KWH),
            "ctl01_overnight_split_0000_0700_kwh": fmt_decimal(overnight_gap_kwh_op_day),
            "ctl01_total_ac_kwh_per_op_day": fmt_decimal(farm_ac_kwh_op_day),
            "daytime_combined_workshop_plus_ctl01_solar_kwh": fmt_decimal(
                florida_workshop_daily_kwh + RFA_MIDDAY_CTL01_BLOCK_KWH
            ),
            "storm_window_1500_1900_combined_oce_kwh": fmt_decimal(florida_workshop_storm_kwh),
            "total_oce_op_day_workshop_plus_full_ctl01_kwh": fmt_decimal(
                florida_workshop_daily_kwh + farm_ac_kwh_op_day
            ),
            "workshop_daytime_0800_1410_kwh": fmt_decimal(florida_workshop_daily_kwh),
            "workshop_last_slot_end_clock": florida_workshop_end_clock,
        },
        "farm_energy_ledger_modified": False,
        "oce_full_attachment_rural_florida_duty": {
            "ac_charger_input_kwh_per_op_day": fmt_decimal(farm_ac_kwh_op_day),
            "ac_charger_input_kwh_per_week": fmt_decimal(farm_ac_kwh_wk),
            "charging_efficiency": fmt_decimal(charge_eff),
            "exceeds_6h_single_phase_3_3kw_window_by_kwh": fmt_decimal(exceeds_6h_single_phase_kwh),
            "farm_duty_hours_per_week": fmt_decimal(farm_duty_h_wk),
            "machine_level_energy_kwh_per_op_day": fmt_decimal(farm_machine_kwh_op_day),
            "machine_level_energy_kwh_per_week": fmt_decimal(farm_machine_kwh_wk),
            "operating_days_per_week": int(FLORIDA_OPERATING_DAYS_PER_WEEK),
            "phase3_allocated_construction_equipment_hours_per_week": fmt_decimal(florida_eq_allocated_hours),
            "phase3_proportionally_scaled_ac_kwh_per_op_day": fmt_decimal(phase3_scaled_ac_kwh_op_day),
            "phase3_proportionally_scaled_ac_kwh_per_week": fmt_decimal(phase3_scaled_ac_kwh_wk),
            "phase3_reserve_hours_per_week": fmt_decimal(farm_duty_h_wk - florida_eq_allocated_hours),
            "ratio_vs_light_yard_baseline": fmt_decimal(full_to_baseline_ratio),
            "single_phase_3_3kw_hours_required_per_op_day": fmt_decimal(single_phase_hours_required_full),
            "source_ref": "examples/settlement-003/implement-matrix.json",
            "status": "declared_assumption",
        },
        "oce_light_yard_baseline": {
            "ac_charger_input_kwh_per_day": fmt_decimal(baseline_ac_per_day),
            "ac_charger_input_kwh_per_day_2dp_shorthand": f"{baseline_ac_per_day:.2f}",
            "ac_charger_input_kwh_per_week": fmt_decimal(baseline_ac_per_week),
            "charging_efficiency": fmt_decimal(charge_eff),
            "equivalent_if_compressed_to_6_op_days_kwh_per_op_day": fmt_decimal(baseline_ac_if_6_op_days),
            "machine_delivered_kwh_per_day": fmt_decimal(baseline_delivered_per_day),
            "operating_hours_per_day": fmt_decimal(baseline_hours_per_day),
            "operating_hours_per_week": fmt_decimal(baseline_hours_per_day * Decimal("7")),
            "single_phase_charger_rating_kw": fmt_decimal(charger_kw),
            "single_phase_window_capacity_kwh_per_day": fmt_decimal(single_phase_window_kwh),
            "single_phase_window_duration_hours": fmt_decimal(window_h),
            "single_phase_window_utilization_fraction": fmt_decimal(baseline_ac_per_day / single_phase_window_kwh),
            "source_ref": "examples/operations/synthetic-operating-handoff.json",
            "status": "derived",
        },
        "one_time_construction_energy_included": False,
        "reconciliation_conclusion": (
            f"OCE's {fmt_decimal(baseline_ac_per_day)} kWh/day (~{baseline_ac_per_day:.2f} kWh/day) "
            "settlement-001 baseline reflects a light 11.7 h/wk (1.671429 h/day) dry-yard/staging "
            "handoff inside a 3.3 kW x 6 h (19.8 kWh/day) single-phase window. Full rural-Florida "
            f"CTL-01 attachment duty ({fmt_decimal(farm_duty_h_wk)} h/wk, {fmt_decimal(farm_machine_kwh_wk)} "
            f"kWh/wk machine / {fmt_decimal(farm_ac_kwh_wk)} kWh/wk AC = {fmt_decimal(farm_ac_kwh_op_day)} "
            f"kWh/op-day across 6 op-days/wk; {fmt_decimal(florida_eq_allocated_hours)} h/wk allocated "
            f"in Phase 3) is {fmt_decimal(full_to_baseline_ratio)}x larger and exceeds the 19.8 kWh/day "
            f"single-phase daytime window by +{fmt_decimal(exceeds_6h_single_phase_kwh)} kWh/op-day. "
            f"RFA's {fmt_decimal(RFA_MIDDAY_CTL01_BLOCK_KWH)} kWh/op-day (10:00-11:30, 8 kW) midday "
            f"solar block covers {fmt_decimal(rfa_share_fraction * Decimal('100'))}% of full CTL-01 "
            f"duty, leaving a +{fmt_decimal(overnight_gap_kwh_op_day)} kWh/op-day "
            f"(+{fmt_decimal(overnight_gap_kwh_wk)} kWh/wk) reconciliation gap. Splitting that "
            f"+{fmt_decimal(overnight_gap_kwh_op_day)} kWh/op-day gap onto overnight 00:00-07:00 "
            f"off-storm grid charging requires {fmt_decimal(overnight_avg_kw)} kW (<= "
            f"{fmt_decimal(charger_kw)} kW OCE single-phase charger rating, "
            f"{fmt_decimal(charger_kw - overnight_avg_kw)} kW margin) and eliminates wet-season storm "
            "shed (19.151824 -> 0 kWh on 135/140 kWh storm battery in RFA's replay) while OCE's "
            f"daytime workshop finishes by {florida_workshop_end_clock} (0 kWh inside the "
            "15:00-19:00 storm window)."
        ),
        "rfa_midday_solar_and_overnight_split": {
            "full_oce_to_rfa_block_ratio": fmt_decimal(full_to_rfa_ratio),
            "midday_solar_block": {
                "ac_charger_input_kwh_per_op_day": fmt_decimal(RFA_MIDDAY_CTL01_BLOCK_KWH),
                "ac_charger_input_kwh_per_week": fmt_decimal(rfa_block_kwh_wk),
                "charger_power_kw": fmt_decimal(RFA_MIDDAY_CTL01_POWER_KW),
                "duration_hours": fmt_decimal(RFA_MIDDAY_CTL01_DURATION_H),
                "pack_delivered_kwh_per_op_day_at_0_9_eff": fmt_decimal(rfa_block_pack_kwh_op_day),
                "solar_envelope_hhmm": "09:00-14:00",
                "window_hhmm": "10:00-11:30",
            },
            "overnight_split_topup": {
                "average_power_kw": fmt_decimal(overnight_avg_kw),
                "duration_hours": fmt_decimal(OVERNIGHT_SPLIT_DURATION_H),
                "energy_kwh_per_op_day": fmt_decimal(overnight_gap_kwh_op_day),
                "energy_kwh_per_week": fmt_decimal(overnight_gap_kwh_wk),
                "margin_below_3_3kw_charger_kw": fmt_decimal(charger_kw - overnight_avg_kw),
                "oce_single_phase_charger_rating_kw": fmt_decimal(charger_kw),
                "window_hhmm": "00:00-07:00",
                "within_oce_3_3kw_single_phase_charger": overnight_fits_3_3kw,
            },
            "pinned_rfa_artifact": {
                "bytes": PINNED_RFA_STORM_RESILIENCE_BYTES,
                "path": "examples/settlement-006/storm-resilience-and-nutrient-replenishment.json",
                "repo": "rural-florida-agriculture",
                "sha256": PINNED_RFA_STORM_RESILIENCE_SHA256,
            },
            "rfa_block_share_of_full_oce_fraction": fmt_decimal(rfa_share_fraction),
            "rfa_block_share_of_full_oce_pct": fmt_decimal(rfa_share_fraction * Decimal("100")),
            "rfa_wet_season_135_140kwh_storm_replay_alignment": {
                "dry_and_shoulder_full_midday_35_083333_critical_shed_kwh": "0",
                "wet_full_midday_35_083333_critical_shed_kwh": "19.151824",
                "wet_full_midday_35_083333_soc_at_1500_kwh": "112.386863",
                "wet_split_12_plus_23_083333_critical_shed_kwh": "0",
                "wet_split_12_plus_23_083333_soc_at_1500_kwh": "134.316029",
                "wet_split_12_plus_23_083333_water_shortfall_l": "0",
            },
        },
        "site_id": "earth-surface-rural-florida",
    }
    return reconciliation, sha256_bytes(handoff_raw), len(handoff_raw)


def build_workshop_gantt_v1(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    task_assignments_path: str | Path | None = None,
    site_summary_path: str | Path | None = None,
    counterfactual_path: str | Path | None = None,
    fab_schedule_path: str | Path | None = None,
    implement_matrix_path: str | Path | None = None,
    operating_handoff_path: str | Path | None = None,
    deep_space_plan_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = WORKSHOP_GANTT_V1_GENERATED_BY,
    strict_hub_crosscheck: bool = True,
) -> dict[str, Any]:
    """Build canonical settlement-006 Phase 4.1 workshop Gantt, power profile & CTL-01 reconciliation."""
    base = Path(root)
    scen_path = (
        Path(scenario_path)
        if scenario_path is not None
        else (base / "examples/settlement-006/scenario.json")
    )
    ta_path = (
        Path(task_assignments_path)
        if task_assignments_path is not None
        else (base / "examples/settlement-006/hub/task-assignments.csv")
    )
    ss_path = (
        Path(site_summary_path)
        if site_summary_path is not None
        else (base / "examples/settlement-006/hub/site-summary.csv")
    )
    cf_path = (
        Path(counterfactual_path)
        if counterfactual_path is not None
        else (base / "examples/settlement-006/hub/counterfactual-cap-inc.csv")
    )
    fab_path = (
        Path(fab_schedule_path)
        if fab_schedule_path is not None
        else (base / "examples/settlement-002/fab-schedule.json")
    )
    matrix_path = (
        Path(implement_matrix_path)
        if implement_matrix_path is not None
        else (base / "examples/settlement-003/implement-matrix.json")
    )
    handoff_path = (
        Path(operating_handoff_path)
        if operating_handoff_path is not None
        else (base / "examples/operations/synthetic-operating-handoff.json")
    )
    ds_plan_path = (
        Path(deep_space_plan_path)
        if deep_space_plan_path is not None
        else (base / "examples/settlement-004/cap-inc-fab-plan.json")
    )

    scenario, scenario_sha, scenario_bytes = _load_and_verify_scenario_v6(scen_path)
    gate_summary = _verify_unresolved_bunker_gates_v6(base, work_breakdown, quality_gates)
    fab_schedule = _load_and_verify_fab_schedule(fab_path)
    fab_raw = fab_path.read_bytes()
    fab_sha, fab_bytes = sha256_bytes(fab_raw), len(fab_raw)
    implement_matrix = _load_and_verify_implement_matrix(matrix_path)
    matrix_raw = matrix_path.read_bytes()
    matrix_sha, matrix_bytes = sha256_bytes(matrix_raw), len(matrix_raw)
    _load_and_verify_deep_space_workshop_source(ds_plan_path)
    ds_raw = ds_plan_path.read_bytes()
    ds_sha, ds_bytes = sha256_bytes(ds_raw), len(ds_raw)

    site_caps, _ = _extract_site_fab_capacities(fab_schedule)
    fab_schedule_by_site = {item["site_id"]: item for item in fab_schedule["site_schedules"]}

    for sid in ENCLOSED_SITES:
        if site_caps[sid]["slot_weekly"]["WO-LS-001"] != WO_LS_001_RESTORED_WEEKLY_HOURS:
            raise ConfigError(
                f"WO-LS-001 capacity mismatch on {sid}: expected {WO_LS_001_RESTORED_WEEKLY_HOURS}"
            )

    sites_by_id = {site["site_id"]: site for site in scenario["sites"]}
    declared_sites = set(sites_by_id)
    retired_repos = {entry["repo"] for entry in scenario["retired_repos"]}

    phase3_fab, phase3_eq, phase3_meta, ta_sha, ta_bytes = _parse_phase3_s6_task_assignments(
        ta_path, declared_sites=declared_sites, retired_repos=retired_repos
    )
    site_summary_by_site, ss_sha, ss_bytes = _parse_phase3_s6_site_summary(ss_path, declared_sites)
    counterfactual_reconciliation, cf_sha, cf_bytes = _parse_phase3_s6_counterfactual_cap_inc(
        cf_path, declared_sites
    )
    cf_baseline_rows = counterfactual_reconciliation.pop("_baseline_rows")

    if strict_hub_crosscheck:
        for sid in sorted(declared_sites):
            ta_fab = phase3_fab[sid]["total_fab_bay"]
            ss_fab = site_summary_by_site[sid]["fabrication_bay_hours"]
            cf_fab = cf_baseline_rows[sid]["fabrication_bay_allocated_hours"]
            if ta_fab != ss_fab or ta_fab != cf_fab:
                raise ConfigError(
                    f"Phase-3 Hub CSV fabrication_bay mismatch on {sid}: "
                    f"task-assignments={ta_fab}, site-summary={ss_fab}, counterfactual={cf_fab}"
                )
            ta_eq = phase3_eq[sid]["total_construction_equipment"]
            ss_eq = site_summary_by_site[sid]["construction_equipment_hours"]
            if ta_eq != ss_eq:
                raise ConfigError(
                    f"Phase-3 Hub CSV construction_equipment mismatch on {sid}: "
                    f"task-assignments={ta_eq}, site-summary={ss_eq}"
                )
        if not counterfactual_reconciliation["all_four_scenarios_fab_bay_invariant"]:
            raise ConfigError("Phase-3 counterfactual-cap-inc.csv violates fabrication_bay invariance across scenarios")
        if not counterfactual_reconciliation["zero_fabrication_bay_to_humanoid_displacement"]:
            raise ConfigError("Phase-3 counterfactual-cap-inc.csv reports non-zero fabrication_bay->humanoid displacement")

    drone_catalog, drone_calc = _build_drone_coupling_catalog()
    for sid in sorted(declared_sites):
        csv_drone_h = phase3_fab[sid]["drone_recurring_spares"]
        if sid in ATMOSPHERIC_DRONE_SITES:
            if csv_drone_h != drone_calc["envelope_weekly_hours"]:
                raise ConfigError(
                    f"Phase-3 task-assignments.csv drone spare hours on {sid} ({csv_drone_h}) "
                    f"do not match WO-DRN-001 envelope ({drone_calc['envelope_weekly_hours']})"
                )
        elif csv_drone_h != Decimal("0"):
            raise ConfigError(f"non-atmospheric site {sid} unexpectedly has {csv_drone_h} h/wk drone spare printing")

    # Active 4 CAP-INC increments (10 parts total) catalog.
    cap_inc_parts_total_count = 0
    cap_inc_7site_total = Decimal("0")
    cap_inc_7site_add = Decimal("0")
    cap_inc_7site_mach = Decimal("0")
    cap_inc_ds_opt_total = Decimal("0")
    cap_inc_ds_opt_add = Decimal("0")
    cap_inc_ds_opt_mach = Decimal("0")
    cap_inc_catalog: list[dict[str, Any]] = []

    for inc in ACTIVE_CAP_INC_SPECS:
        site_dec = Decimal(len(inc.site_ids))
        inc_site_h = Decimal("0")
        inc_site_add = Decimal("0")
        inc_site_mach = Decimal("0")
        part_entries: list[dict[str, Any]] = []
        for part in inc.parts:
            cap_inc_parts_total_count += 1
            inc_site_h += part.hours_per_site
            if part.process == "additive_fabrication":
                inc_site_add += part.hours_per_site
            elif part.process == "machining_welding":
                inc_site_mach += part.hours_per_site
            part_entries.append(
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
                    "units_per_site": part.units_per_site,
                }
            )
        cap_inc_7site_total += inc_site_h * site_dec
        cap_inc_7site_add += inc_site_add * site_dec
        cap_inc_7site_mach += inc_site_mach * site_dec
        cap_inc_ds_opt_total += inc_site_h
        cap_inc_ds_opt_add += inc_site_add
        cap_inc_ds_opt_mach += inc_site_mach
        rank_num, gap_h = ACTIVE_CAP_INC_PRIORITY_META[inc.increment_id]
        cap_inc_catalog.append(
            {
                "additive_hours_per_site": fmt_decimal(inc_site_add),
                "fabrication_release": False,
                "hours_per_site": fmt_decimal(inc_site_h),
                "increment_id": inc.increment_id,
                "machining_hours_per_site": fmt_decimal(inc_site_mach),
                "part_count": len(part_entries),
                "parts": part_entries,
                "priority_rank": rank_num,
                "readiness": "R0",
                "settlement_006_skill_gap_hours_per_week": gap_h,
                "site_count": len(inc.site_ids),
                "site_ids": sorted(inc.site_ids),
                "sterile_fluid_path": inc.sterile_fluid_path,
                "target_skills": list(inc.target_skills),
                "title": inc.title,
                "total_hours_across_roadmap_sites": fmt_decimal(inc_site_h * site_dec),
                "total_hours_including_optional_deep_space_ship": fmt_decimal(inc_site_h * (site_dec + Decimal(1))),
            }
        )

    site_gantts: list[dict[str, Any]] = []
    daily_profiles: list[dict[str, Any]] = []

    portfolio_cap_total = Decimal("0")
    portfolio_alloc_total = Decimal("0")
    portfolio_add_total = Decimal("0")
    portfolio_maint_total = Decimal("0")
    portfolio_rem_total = Decimal("0")
    by_site_allocated: dict[str, str] = {}
    by_site_remaining: dict[str, str] = {}
    by_site_daily_kwh: dict[str, str] = {}

    for site_id in sorted(declared_sites):
        site_meta = sites_by_id[site_id]
        cap_info = site_caps[site_id]
        total_cap = cap_info["total_weekly"]
        fab_cap = cap_info["bay_fab_01_weekly"]
        maint_cap = cap_info["bay_maint_01_weekly"]
        slot_caps = cap_info["slot_weekly"]

        p3 = phase3_fab[site_id]
        total_rec = p3["total_fab_bay"]
        total_rec_add = p3["total_additive"]
        total_rec_maint = p3["machine_maintenance"]
        humanoid_rec = p3["humanoid_recurring_spares"]
        drone_rec_env = p3["drone_recurring_spares"]
        drone_rec_duty = drone_calc["duty_scaled_by_site"].get(site_id, Decimal("0"))

        if total_rec_add + total_rec_maint != total_rec:
            raise ConfigError(f"Phase-3 additive + maint mismatch on {site_id}")
        if total_rec > total_cap:
            raise ConfigError(
                f"Phase-3 allocated fabrication_bay hours ({total_rec}) exceed capacity ({total_cap}) on {site_id}"
            )

        rem_full = total_cap - total_rec
        rem_bay_fab = max(Decimal("0"), fab_cap - total_rec_add)
        maint_overflow_into_pooled = max(Decimal("0"), total_rec_maint - maint_cap)
        rem_bay_maint = max(Decimal("0"), maint_cap - total_rec_maint)

        rem_wo_rob = max(Decimal("0"), slot_caps["WO-ROB-001"] - humanoid_rec)
        rem_wo_ls = slot_caps["WO-LS-001"]
        rem_wo_frm = slot_caps["WO-FRM-001"]
        rem_wo_drn_env = max(Decimal("0"), slot_caps["WO-DRN-001"] - drone_rec_env)
        rem_wo_drn_duty = max(Decimal("0"), slot_caps["WO-DRN-001"] - drone_rec_duty)
        rem_by_wo = {
            "WO-DRN-001": rem_wo_drn_env,
            "WO-FRM-001": rem_wo_frm,
            "WO-LS-001": rem_wo_ls,
            "WO-ROB-001": rem_wo_rob,
        }

        portfolio_cap_total += total_cap
        portfolio_alloc_total += total_rec
        portfolio_add_total += total_rec_add
        portfolio_maint_total += total_rec_maint
        portfolio_rem_total += rem_full
        by_site_allocated[site_id] = fmt_decimal(total_rec)
        by_site_remaining[site_id] = fmt_decimal(rem_full)

        is_atm = site_id in ATMOSPHERIC_DRONE_SITES
        applicable_parts = _applicable_cap_inc_parts_for_site(site_id)
        pre_build_weeks = _build_pre_build_phase_gantt(site_id, is_atm)
        pooled_gantt = _build_pooled_bay_fab_01_gantt(
            site_id=site_id,
            rem_bay_fab=rem_bay_fab,
            recurring_add=total_rec_add,
            recurring_maint=total_rec_maint,
            total_cap=total_cap,
            bay_fab_cap=fab_cap,
            applicable_parts=applicable_parts,
        )
        dedicated_gantt = _build_dedicated_slot_gantt(
            site_id=site_id,
            rem_by_wo=rem_by_wo,
            recurring_add=total_rec_add,
            recurring_maint=total_rec_maint,
            total_cap=total_cap,
            bay_fab_cap=fab_cap,
            applicable_parts=applicable_parts,
        )

        pooled_int = pooled_gantt["makespan_integer_weeks"]
        ded_int = dedicated_gantt["makespan_integer_weeks"]
        pooled_exact_str = pooled_gantt["makespan_exact_weeks"]
        ded_exact_str = dedicated_gantt["makespan_exact_weeks"]
        exact_saved = (
            fmt_decimal(Decimal(ded_exact_str) - Decimal(pooled_exact_str))
            if (pooled_exact_str is not None and ded_exact_str is not None)
            else None
        )

        # Duty-scaled WO-DRN-001 sensitivity for atmospheric sites (notably rural Florida).
        wo_drn_duty_sensitivity: dict[str, Any] | None = None
        if is_atm:
            cap01_part03_h = Decimal("3")
            w_duty = cap01_part03_h / rem_wo_drn_duty
            ded_int_with_duty = max(
                _ceil_int(w_duty),
                *(
                    dedicated_gantt["slot_makespan_integer_weeks_by_work_order"][wo]
                    for wo in DEDICATED_FAB_WORK_ORDERS
                    if wo != "WO-DRN-001"
                ),
            )
            wo_drn_duty_sensitivity = {
                "cap01_part03_wo_drn_001_weeks_duty_scaled": fmt_decimal(w_duty),
                "cap01_part03_wo_drn_001_integer_weeks_duty_scaled": _ceil_int(w_duty),
                "dedicated_parallel_integer_weeks_under_duty_scaled_wo_drn_001": ded_int_with_duty,
                "duty_scaled_recurring_drone_spares_hours_per_week": fmt_decimal(drone_rec_duty),
                "duty_scaled_wo_drn_001_headroom_hours_per_week": fmt_decimal(rem_wo_drn_duty),
            }

        profile = _build_site_daily_power_and_thermal_profile(
            site_id=site_id,
            fab_schedule_by_site=fab_schedule_by_site,
            recurring_add_weekly=total_rec_add,
            recurring_maint_weekly=total_rec_maint,
            bay_fab_cap_weekly=fab_cap,
            bay_maint_cap_weekly=maint_cap,
        )
        daily_profiles.append(profile)
        by_site_daily_kwh[site_id] = profile["daily_totals"]["workshop_electricity_kwh_per_day"]

        site_gantts.append(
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
                "dedicated_work_order_slots_gantt": dedicated_gantt,
                "excluded_skills": list(cap_info["excluded_skills"]),
                "gravity_g": site_meta["gravity_g"],
                "headroom_hours_per_week": {
                    "maint_overflow_into_pooled_workshop_hours": fmt_decimal(maint_overflow_into_pooled),
                    "remaining_bay_fab_01_headroom": fmt_decimal(rem_bay_fab),
                    "remaining_bay_maint_01_headroom": fmt_decimal(rem_bay_maint),
                    "remaining_full_site_fab_bay_headroom": fmt_decimal(rem_full),
                    "remaining_wo_drn_001_headroom_duty_scaled": fmt_decimal(rem_wo_drn_duty),
                    "remaining_wo_drn_001_headroom_envelope": fmt_decimal(rem_wo_drn_env),
                    "remaining_wo_frm_001_headroom": fmt_decimal(rem_wo_frm),
                    "remaining_wo_ls_001_headroom": fmt_decimal(rem_wo_ls),
                    "remaining_wo_rob_001_headroom": fmt_decimal(rem_wo_rob),
                },
                "oce_fab_capability_profile": cap_info["capability_id"],
                "pooled_bay_fab_01_gantt": pooled_gantt,
                "pooled_vs_dedicated_comparison": {
                    "dedicated_bottleneck_work_order": dedicated_gantt["bottleneck_work_order"],
                    "dedicated_makespan_exact_weeks": ded_exact_str,
                    "dedicated_makespan_integer_weeks": ded_int,
                    "pooled_makespan_exact_weeks": pooled_exact_str,
                    "pooled_makespan_integer_weeks": pooled_int,
                    "weeks_saved_by_pooling_exact": exact_saved,
                    "weeks_saved_by_pooling_integer": ded_int - pooled_int,
                },
                "pre_build_phase_p1_p2": pre_build_weeks,
                "recurring_weekly_demand_hours": {
                    "drone_maintenance_hours": fmt_decimal(p3["drone_maintenance"]),
                    "drone_printable_spares_recurring_duty_scaled": fmt_decimal(drone_rec_duty),
                    "drone_printable_spares_recurring_envelope": fmt_decimal(drone_rec_env),
                    "humanoid_maintenance_hours": fmt_decimal(p3["humanoid_maintenance"]),
                    "humanoid_recurring_spares": fmt_decimal(humanoid_rec),
                    "machine_maintenance_fab_bay_hours": fmt_decimal(total_rec_maint),
                    "oce_equipment_and_bay_maintenance_hours": fmt_decimal(p3["oce_maintenance"]),
                    "other_additive_fab_hours": fmt_decimal(p3["other_additive"]),
                    "other_maintenance_hours": fmt_decimal(p3["other_maintenance"]),
                    "phase3_allocated_tasks": p3["tasks"],
                    "source_ref": "examples/settlement-006/hub/task-assignments.csv",
                    "total_recurring_additive_fab_hours": fmt_decimal(total_rec_add),
                    "total_recurring_fab_bay_hours": fmt_decimal(total_rec),
                },
                "site_id": site_id,
                "tier": site_meta["tier"],
                "wo_drn_001_duty_scaled_sensitivity": wo_drn_duty_sensitivity,
            }
        )

    profile_by_site = {item["site_id"]: item for item in daily_profiles}
    fl_profile = profile_by_site["earth-surface-rural-florida"]
    fl_last_end_min = fl_profile["daily_totals"]["last_slot_end_minute"]
    fl_storm_kwh = parse_nonneg_decimal_str(fl_profile["window_energy_breakdown_kwh"]["in_1500_1900_storm_window_kwh"])
    fl_workshop_kwh = parse_nonneg_decimal_str(fl_profile["daily_totals"]["workshop_electricity_kwh_per_day"])

    fl_pre_solar = fl_profile["window_energy_breakdown_kwh"]["in_0000_0900_pre_solar_kwh"]
    fl_solar_env = fl_profile["window_energy_breakdown_kwh"]["in_0900_1400_solar_envelope_kwh"]
    fl_post_solar = fl_profile["window_energy_breakdown_kwh"]["in_1400_1500_post_solar_pre_storm_kwh"]
    fl_solar_pct = fmt_decimal((Decimal(fl_solar_env) / fl_workshop_kwh) * Decimal("100"))

    florida_storm_verification = {
        "avoids_1500_1900_storm_window": (
            fl_last_end_min is not None
            and fl_last_end_min <= FLORIDA_STORM_WINDOW_START_MINUTE
            and fl_storm_kwh == Decimal("0")
        ),
        "buffer_before_storm_onset_minutes": (
            FLORIDA_STORM_WINDOW_START_MINUTE - fl_last_end_min if fl_last_end_min is not None else 0
        ),
        "cap_inc_build_weeks_preserve_1410_completion": True,
        "daily_workshop_electricity_kwh": fmt_decimal(fl_workshop_kwh),
        "energy_before_solar_envelope_0800_0900_kwh": fl_pre_solar,
        "energy_inside_solar_envelope_0900_1400_kwh": fl_solar_env,
        "energy_inside_storm_window_1500_1900_kwh": fmt_decimal(fl_storm_kwh),
        "energy_post_solar_pre_storm_1400_1500_kwh": fl_post_solar,
        "peak_slot_power_kw": fl_profile["daily_totals"]["peak_slot_electrical_power_kw"],
        "proof_summary": (
            f"All 8 scheduled rural-Florida workshop slots run between 08:00 and 14:10 "
            f"({fmt_decimal(fl_workshop_kwh)} kWh/d, "
            f"{fl_profile['daily_totals']['peak_slot_electrical_power_kw']} kW peak; "
            f"{fl_solar_env} kWh = {fl_solar_pct}% inside the 09:00-14:00 solar envelope, "
            f"{fl_pre_solar} kWh in 08:00-09:00, {fl_post_solar} kWh in 14:00-14:10), completing "
            "50 minutes before the 15:00-19:00 Florida storm-outage window (0 kWh storm overlap, "
            "0 kWh workshop storm shed). Active CAP-INC build weeks use only unallocated BAY-FAB-01 "
            "headroom inside the same 08:00-14:10 slots and never extend into 15:00-19:00."
        ),
        "site_id": "earth-surface-rural-florida",
        "solar_envelope_window_hhmm": "09:00-14:00",
        "storm_outage_window_hhmm": "15:00-19:00",
        "workshop_first_slot_start_clock": fl_profile["daily_totals"]["first_slot_start_clock"],
        "workshop_last_slot_end_clock": fl_profile["daily_totals"]["last_slot_end_clock"],
        "workshop_storm_shed_kwh": fmt_decimal(fl_storm_kwh),
    }

    ctl01_reconciliation, handoff_sha, handoff_bytes = _build_florida_ctl01_reconciliation(
        operating_handoff_path=handoff_path,
        implement_matrix=implement_matrix,
        florida_eq_allocated_hours=phase3_eq["earth-surface-rural-florida"]["total_construction_equipment"],
        florida_workshop_daily_kwh=fl_workshop_kwh,
        florida_workshop_end_clock=str(fl_profile["daily_totals"]["last_slot_end_clock"]),
        florida_workshop_storm_kwh=fl_storm_kwh,
    )

    ds_p3 = phase3_fab["deep-space-ship"]
    ds_rem_full = DEEP_SPACE_WORKSHOP_WEEKLY_HOURS - ds_p3["total_fab_bay"]
    ds_rem_add = DEEP_SPACE_ADDITIVE_SLOT_WEEKLY_HOURS - ds_p3["total_additive"]
    ds_maint_overflow = max(Decimal("0"), ds_p3["machine_maintenance"] - DEEP_SPACE_BENCH_MAINT_SLOT_WEEKLY_HOURS)
    ds_opt_add_weeks_at_net_full = cap_inc_ds_opt_add / ds_rem_full if ds_rem_full > 0 else None
    ds_opt_add_weeks_at_nominal_add = cap_inc_ds_opt_add / ds_rem_add if ds_rem_add > 0 else None

    gantt_by_site = {row["site_id"]: row for row in site_gantts}

    doc: dict[str, Any] = {
        "agronomic_claim_allowed": False,
        "bunker_gates_status": "BG-001..015 UNRESOLVED",
        "bunker_human_gates": gate_summary,
        "component_id": "BF-001",
        "constructionAuthorized": False,
        "constructionBlocked": True,
        "consumable_mass_kg": None,
        "consumable_mass_status": "not_assessed",
        "daily_electrical_and_thermal_profiles": {
            "florida_storm_window_verification": florida_storm_verification,
            "schedule_envelope_kwh_per_day_by_site": by_site_daily_kwh,
            "site_profiles": daily_profiles,
            "thermal_coupling_methodology_note": (
                "Conservative first-law thermal bound treats 100% of workshop electrical energy as "
                "sensible heat (kWh_th/d = kWh_e/d, peak kW_th = peak slot kW_e). Enclosed pressurized "
                "habitats apply Hub habitat-bus-closure-study/1 +8% thermal-rejection electrical "
                "coupling (0.08 kWh_e/kWh_th); open-air rural Florida vents to ambient (0 kWh/d applied "
                "coupling, 0.452 kWh/d enclosed-bay reference reported for transparency)."
            ),
        },
        "deep_space_workshop_allowance": {
            "additive_printing_slot_hours_per_week": fmt_decimal(DEEP_SPACE_ADDITIVE_SLOT_WEEKLY_HOURS),
            "allowed_skills": list(DEEP_SPACE_WORKSHOP_SKILLS),
            "capability_id": f"{REPO_NAME}:fabrication-bay-deep-space-ship",
            "declared_daily_electricity_kwh_per_day": by_site_daily_kwh["deep-space-ship"],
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
            "maint_overflow_into_pooled_workshop_hours_per_week": fmt_decimal(ds_maint_overflow),
            "notes": (
                "Compact 0 g closed-cabin workshop allowance for deep-space-ship (14 h/wk = 10.5 h/wk "
                "additive + 3.5 h/wk nominal small-bench maintenance). Under settlement-006 "
                "prefer_non_humanoid_stationary_first, Phase 3 allocates 5.7 h/wk to "
                "fabrication-bay-deep-space-ship (1.2 h/wk humanoid additive spares + 2.5 h/wk "
                "anchored-unit self-maintenance + 2 h/wk OCE printer maintenance), retaining +4.5 h/wk "
                "of stationary bench maintenance (1 h/wk above the nominal 3.5 h/wk bench slot uses "
                "pooled workbench time) and leaving 8.3 h/wk net full workshop headroom (9.3 h/wk "
                "nominal additive slot). Heavy welding / machining_welding and earthmoving remain "
                "strictly excluded; optional 45 h CAP-INC requires pre-launch cargo manifest for its "
                "21 h machining_welding parts (24 h optional additive = 2.891566 wk at 8.3 h/wk net "
                "headroom or 2.580645 wk at 9.3 h/wk nominal additive slot if 0 g qualified)."
            ),
            "optional_cap_inc_hours": fmt_decimal(cap_inc_ds_opt_total),
            "optional_cap_inc_onboard_additive_eligible_hours": fmt_decimal(cap_inc_ds_opt_add),
            "optional_cap_inc_onboard_additive_weeks_at_net_full_headroom": (
                fmt_decimal(ds_opt_add_weeks_at_net_full) if ds_opt_add_weeks_at_net_full is not None else None
            ),
            "optional_cap_inc_onboard_additive_weeks_at_nominal_additive_headroom": (
                fmt_decimal(ds_opt_add_weeks_at_nominal_add) if ds_opt_add_weeks_at_nominal_add is not None else None
            ),
            "optional_cap_inc_prelaunch_machining_required_hours": fmt_decimal(cap_inc_ds_opt_mach),
            "phase3_allocated_additive_hours_per_week": fmt_decimal(ds_p3["total_additive"]),
            "phase3_allocated_fab_bay_hours_per_week": fmt_decimal(ds_p3["total_fab_bay"]),
            "phase3_allocated_maintenance_hours_per_week": fmt_decimal(ds_p3["machine_maintenance"]),
            "phase3_allocated_task_ids": [t["task_id"] for t in ds_p3["tasks"]],
            "physical_flight_ready": False,
            "readiness": "R0",
            "remaining_additive_nominal_headroom_hours_per_week": fmt_decimal(ds_rem_add),
            "remaining_net_full_headroom_hours_per_week": fmt_decimal(ds_rem_full),
            "site_id": "deep-space-ship",
            "small_bench_maintenance_slot_hours_per_week": fmt_decimal(DEEP_SPACE_BENCH_MAINT_SLOT_WEEKLY_HOURS),
            "status": "declared_assumption",
            "tier": "comparative_transit_ledger",
        },
        "demand_catalog": {
            "active_cap_inc_increment_count": len(cap_inc_catalog),
            "active_cap_inc_part_count": cap_inc_parts_total_count,
            "follow_me_drone_agent_wo_drn_001_unified": drone_catalog,
            "humanoid_cap_inc_increments": cap_inc_catalog,
            "retired_cap_inc_ids": list(RETIRED_CAP_INC_IDS),
            "retired_perfusion_slot_removed": True,
            "wo_ls_001_restored_hours_per_enclosed_site_per_week": fmt_decimal(WO_LS_001_RESTORED_WEEKLY_HOURS),
        },
        "disclaimer": (
            "SIMULATION ONLY — AI-assisted personal hobby and learning settlement-006 Phase 4.1 "
            "workshop Gantt schedule, slot-resolved electrical & thermal load profile, and rural-Florida "
            "CTL-01 charger/energy reconciliation for open-construction-equipment (zone fabrication-yard). "
            "Reconciles programmatically against vendored Hub Phase-3 allocation CSVs confirming "
            "80.652354 h/wk least-displacement fabrication_bay invariance with 0 fabrication_bay -> humanoid "
            "displacement across all 4 counterfactual scenarios. All OCE hardware, workshop schedules, "
            "power profiles, and CAP-INC build batches remain strictly R0 concept only with "
            "physical_fabrication_completed=false, synthetic_illustrative_only=true, BG-001..015 UNRESOLVED, "
            "G0-G7 not_met, sustainability=not_assessed, physical_flight_ready=false, and "
            "habitability_assessed=false. Owner review pending (not owner-supplied requirements)."
        ),
        "fabricationRelease": False,
        "florida_ctl01_energy_reconciliation": ctl01_reconciliation,
        "gantt_horizon": {
            "fabrication_week_count": GANTT_FABRICATION_WEEK_COUNT,
            "fabrication_week_ids": list(GANTT_FABRICATION_WEEK_IDS),
            "pre_build_week_count": len(GANTT_PRE_BUILD_WEEK_IDS),
            "pre_build_week_ids": list(GANTT_PRE_BUILD_WEEK_IDS),
            "total_integer_weeks_including_pre_build": len(GANTT_PRE_BUILD_WEEK_IDS) + GANTT_FABRICATION_WEEK_COUNT,
        },
        "gates": [
            "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
            "Lifecycle gates G0-G7 remain not_met (human_signoff_present=false, fabricationRelease=false, physical_fabrication_completed=false, physical_operation_authorized=false, physicalValidationPerformed=false).",
            "All OCE hardware, CTL-01 attachments, workshop shift schedules, electrical/thermal load profiles, and CAP-INC-01/02/03/05 (10 parts) build batches remain R0 concept/synthetic illustrative assumptions only (synthetic_illustrative_only=true).",
            "follow-me-drone-agent 4 CAD parts (6.569722 h/kit setup-inclusive in P1-P2 pre-ops) remain unprinted R2 slicer estimates (measured=false, r3_printed=false, r4_tested=false, r5_released=false, none is a flight part) and its 3 BOM items remain R0 placeholders; P1-P2 commissioning and W1..W11 recurring spares (3.019618 h/wk envelope) remain mutually exclusive with zero double-counting.",
            "Phase-3 Hub allocation under prefer_non_humanoid_stationary_first preserves 80.652354 h/wk fabrication_bay invariant across all 4 counterfactual scenarios with 0 fabrication_bay -> humanoid displacement and 0 crew hours lost vs legacy standard.",
            "Rural Florida daytime workshop schedule finishes at 14:10 (0 kWh in 15:00-19:00 storm window; 0 kWh workshop storm shed); CTL-01 full-attachment reconciliation (35.083333 kWh/op-day = 12 kWh midday solar + 23.083333 kWh overnight 00:00-07:00 at 3.297619 kW <= 3.3 kW) is simulation-only bookkeeping and makes no electrical design or agronomic claim.",
            "One-time BUNKER-01 construction energy (246 kWh modeled subtotal; 14 packages and BF-006 UNKNOWN) remains strictly excluded from recurring weekly workshop operations; sustainability remains not_assessed and consumable/part masses remain null.",
            "Owner review of synthetic settlement-006 Phase 4.1 workshop Gantt and power profile pending (AI-assisted personal hobby and learning prototype; not owner-supplied requirements).",
        ],
        "generated_by": generated_by,
        "habitable": False,
        "habitability_assessed": False,
        "lifecycle_gates_status": "G0-G7 not_met",
        "nonHabitable": True,
        "one_time_construction_energy_included": False,
        "phase3_hub_reconciliation": {
            "counterfactual_invariance": counterfactual_reconciliation,
            "parsed_task_assignment_rows": phase3_meta["row_count"],
            "phase3_construction_equipment_rural_florida_hours_per_week": fmt_decimal(
                phase3_eq["earth-surface-rural-florida"]["total_construction_equipment"]
            ),
            "phase3_recurring_fab_bay_study_totals": {
                "by_site_allocated_hours_per_week": by_site_allocated,
                "by_site_remaining_hours_per_week": by_site_remaining,
                "source_path": "examples/settlement-006/hub/task-assignments.csv",
                "source_sha256": ta_sha,
                "total_allocated_additive_hours_per_week": fmt_decimal(portfolio_add_total),
                "total_allocated_fab_bay_hours_per_week": fmt_decimal(portfolio_alloc_total),
                "total_allocated_maintenance_hours_per_week": fmt_decimal(portfolio_maint_total),
                "total_capacity_fab_bay_hours_per_week": fmt_decimal(portfolio_cap_total),
                "total_remaining_fab_bay_hours_per_week": fmt_decimal(portfolio_rem_total),
            },
            "primary_tie_break_mode": PRIMARY_TIE_BREAK_MODE,
            "strict_hub_crosscheck_performed": strict_hub_crosscheck,
        },
        "physicalValidationPerformed": False,
        "physical_fabrication_completed": False,
        "physical_flight_ready": False,
        "physical_operation_authorized": False,
        "platform_id": "OCE-CTL-01",
        "portfolio_summary": {
            "active_fab_bay_site_count": 8,
            "cap_inc_one_time_study_totals": {
                "active_increment_ids": list(ACTIVE_CAP_INC_IDS),
                "active_part_count": cap_inc_parts_total_count,
                "active_priority_order": [inc.increment_id for inc in ACTIVE_CAP_INC_SPECS],
                "enclosed_site_hours_per_site": "45",
                "optional_deep_space_ship_additive_hours": fmt_decimal(cap_inc_ds_opt_add),
                "optional_deep_space_ship_hours": fmt_decimal(cap_inc_ds_opt_total),
                "optional_deep_space_ship_machining_hours": fmt_decimal(cap_inc_ds_opt_mach),
                "retired_increment_ids": list(RETIRED_CAP_INC_IDS),
                "roadmap_7_site_additive_hours": fmt_decimal(cap_inc_7site_add),
                "roadmap_7_site_machining_hours": fmt_decimal(cap_inc_7site_mach),
                "roadmap_7_site_total_hours": fmt_decimal(cap_inc_7site_total),
                "rural_florida_hours": "31",
                "total_hours_including_optional_deep_space_ship": fmt_decimal(
                    cap_inc_7site_total + cap_inc_ds_opt_total
                ),
            },
            "comparison_basis": (
                "Comparative alternative sites are evaluated individually per site and are never summed "
                "as concurrent multi-planet deployments; multi-site study sums (80.652354 h/wk Phase-3 "
                "least-displacement fabrication_bay baseline, 301 h 7-site / 346 h 8-site CAP-INC) are "
                "reported strictly for cross-repository conservation."
            ),
            "gantt_makespan_summary_across_7_roadmap_sites": {
                "by_site": {
                    sid: gantt_by_site[sid]["pooled_vs_dedicated_comparison"]
                    for sid in SEVEN_ACTIVE_WORKSHOP_SITES
                },
                "dedicated_max_integer_weeks": max(
                    gantt_by_site[sid]["dedicated_work_order_slots_gantt"]["makespan_integer_weeks"]
                    for sid in SEVEN_ACTIVE_WORKSHOP_SITES
                ),
                "dedicated_min_integer_weeks": min(
                    gantt_by_site[sid]["dedicated_work_order_slots_gantt"]["makespan_integer_weeks"]
                    for sid in SEVEN_ACTIVE_WORKSHOP_SITES
                ),
                "governing_dedicated_site_id": "moon-subsurface",
                "governing_dedicated_work_order": gantt_by_site["moon-subsurface"][
                    "dedicated_work_order_slots_gantt"
                ]["bottleneck_work_order"],
                "pooled_max_integer_weeks": max(
                    gantt_by_site[sid]["pooled_bay_fab_01_gantt"]["makespan_integer_weeks"]
                    for sid in SEVEN_ACTIVE_WORKSHOP_SITES
                ),
                "pooled_min_integer_weeks": min(
                    gantt_by_site[sid]["pooled_bay_fab_01_gantt"]["makespan_integer_weeks"]
                    for sid in SEVEN_ACTIVE_WORKSHOP_SITES
                ),
            },
            "site_count": len(declared_sites),
            "wo_ls_001_restoration_summary": {
                "restored_wo_ls_001_hours_per_enclosed_site_per_week": fmt_decimal(WO_LS_001_RESTORED_WEEKLY_HOURS),
                "retired_hours_per_enclosed_site_per_week": fmt_decimal(RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS),
                "retired_repo": "open-perfusion-rig",
            },
        },
        "project_id": "BUNKER-01",
        "provenance": {
            "cross_repo_read_only_pins": {
                "follow_me_drone_agent_spares_coupling_v2": {
                    "bytes": PINNED_DRONE_SPARES_COUPLING_V2_BYTES,
                    "commit": PINNED_DRONE_PHASE25C_COMMIT,
                    "path": "examples/settlement-005/spares-fab-coupling-v2.json",
                    "repo": "follow-me-drone-agent",
                    "sha256": PINNED_DRONE_SPARES_COUPLING_V2_SHA256,
                },
                "habitat_resource_sandbox_phase3_allocation_json": {
                    "bytes": PINNED_PHASE3_S6_ALLOCATION_JSON_BYTES,
                    "path": "examples/settlement-006/allocation/allocation.json",
                    "repo": "habitat-resource-sandbox",
                    "sha256": PINNED_PHASE3_S6_ALLOCATION_JSON_SHA256,
                },
                "humanoid_capability_roadmap_baseline": {
                    "bytes": PINNED_HUMANOID_ROADMAP_BYTES,
                    "path": "examples/settlement-003/capability-roadmap.json",
                    "repo": "humanoid-robotics",
                    "sha256": PINNED_HUMANOID_ROADMAP_SHA256,
                },
                "rural_florida_agriculture_storm_resilience": {
                    "bytes": PINNED_RFA_STORM_RESILIENCE_BYTES,
                    "path": "examples/settlement-006/storm-resilience-and-nutrient-replenishment.json",
                    "repo": "rural-florida-agriculture",
                    "sha256": PINNED_RFA_STORM_RESILIENCE_SHA256,
                },
            },
            "local_and_vendored_inputs": {
                "deep_space_workshop_source_json": {
                    "bytes": ds_bytes,
                    "path": "examples/settlement-004/cap-inc-fab-plan.json",
                    "sha256": ds_sha,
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
                "operating_handoff_json": {
                    "bytes": handoff_bytes,
                    "path": "examples/operations/synthetic-operating-handoff.json",
                    "sha256": handoff_sha,
                },
                "phase3_counterfactual_cap_inc_csv": {
                    "bytes": cf_bytes,
                    "path": "examples/settlement-006/hub/counterfactual-cap-inc.csv",
                    "sha256": cf_sha,
                },
                "phase3_site_summary_csv": {
                    "bytes": ss_bytes,
                    "path": "examples/settlement-006/hub/site-summary.csv",
                    "sha256": ss_sha,
                },
                "phase3_task_assignments_csv": {
                    "bytes": ta_bytes,
                    "path": "examples/settlement-006/hub/task-assignments.csv",
                    "sha256": ta_sha,
                },
                "scenario_json": {
                    "bytes": scenario_bytes,
                    "path": "examples/settlement-006/scenario.json",
                    "sha256": scenario_sha,
                },
            },
        },
        "readiness": "R0",
        "repo": REPO_NAME,
        "scenario_id": SCENARIO_ID,
        "scenario_sha256": scenario_sha,
        "schema": WORKSHOP_GANTT_V1_SCHEMA,
        "schema_version": WORKSHOP_GANTT_V1_SCHEMA_VERSION,
        "simulation_only": True,
        "site_gantts": site_gantts,
        "sustainability": "not_assessed",
        "synthetic": True,
        "synthetic_illustrative_only": True,
        "zone_id": ZONE_ID,
    }

    errors = validate_workshop_gantt_v1(doc, scenario, scenario_sha)
    if errors:
        raise ConfigError("built invalid workshop-gantt-and-power-profile: " + "; ".join(errors))
    reject_private_location_data(doc, "workshopGanttV1")
    return doc


def validate_workshop_gantt_v1(
    obj: Any,
    scenario: dict[str, Any],
    scenario_sha256: str,
) -> list[str]:
    """Validate an open-construction-equipment/workshop-gantt-and-power-profile/1 document."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["workshop-gantt-and-power-profile root must be a JSON object"]
    if obj.get("schema") != WORKSHOP_GANTT_V1_SCHEMA:
        errors.append(f"schema must be {WORKSHOP_GANTT_V1_SCHEMA!r}")
    if obj.get("schema_version") != WORKSHOP_GANTT_V1_SCHEMA_VERSION:
        errors.append(f"schema_version must be {WORKSHOP_GANTT_V1_SCHEMA_VERSION!r}")
    if obj.get("scenario_id") != scenario.get("scenario_id"):
        errors.append("scenario_id mismatch")
    if obj.get("scenario_sha256") != scenario_sha256:
        errors.append("scenario_sha256 mismatch")
    if obj.get("repo") != REPO_NAME or obj.get("zone_id") != ZONE_ID:
        errors.append("repo/zone_id mismatch")
    if obj.get("readiness") != "R0":
        errors.append("readiness must be 'R0'")
    if obj.get("sustainability") != "not_assessed":
        errors.append("sustainability must be 'not_assessed'")
    if obj.get("lifecycle_gates_status") != "G0-G7 not_met":
        errors.append("lifecycle_gates_status must be 'G0-G7 not_met'")
    if obj.get("bunker_gates_status") != "BG-001..015 UNRESOLVED":
        errors.append("bunker_gates_status must be 'BG-001..015 UNRESOLVED'")

    if (
        obj.get("simulation_only") is not True
        or obj.get("synthetic") is not True
        or obj.get("synthetic_illustrative_only") is not True
        or obj.get("physical_fabrication_completed") is not False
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
        errors.append("standing boundary/non-fabrication/non-authorization flags violated")

    gates = obj.get("bunker_human_gates")
    if (
        not isinstance(gates, dict)
        or gates.get("human_gates_total") != 15
        or gates.get("human_gates_resolved") != 0
        or gates.get("all_human_gates_unresolved") is not True
        or gates.get("acceptance_performed") is not False
    ):
        errors.append("bunker_human_gates must record 15 unresolved BG gates")

    # Verify zero host workspace-prefix path leakage anywhere in serialized output.
    ws_prefix = "/" + "workspace/"
    serialized = canonical_json(obj)
    if ws_prefix in serialized:
        errors.append(f"serialized output must not contain host {ws_prefix!r} paths")

    # Check Phase-3 Hub reconciliation invariants.
    p3_rec = obj.get("phase3_hub_reconciliation")
    if not isinstance(p3_rec, dict):
        errors.append("phase3_hub_reconciliation missing")
    else:
        if p3_rec.get("primary_tie_break_mode") != PRIMARY_TIE_BREAK_MODE:
            errors.append("phase3_hub_reconciliation primary_tie_break_mode mismatch")
        cf = p3_rec.get("counterfactual_invariance") or {}
        if (
            cf.get("all_four_scenarios_fab_bay_invariant") is not True
            or cf.get("zero_fabrication_bay_to_humanoid_displacement") is not True
            or cf.get("max_primary_fab_to_humanoid_displacement_hours") != "0"
            or cf.get("all_sites_zero_crew_delta_vs_legacy_standard") is not True
        ):
            errors.append("counterfactual_invariance violates zero-displacement or zero-crew-delta invariant")

    # Check site_gantts coverage and part-hour conservation across P1-P2 and W1..W11.
    declared_sites = sorted(s["site_id"] for s in scenario.get("sites", []))
    site_gantts = obj.get("site_gantts")
    if not isinstance(site_gantts, list) or sorted(r.get("site_id", "") for r in site_gantts) != declared_sites:
        errors.append("site_gantts must cover all 9 scenario sites exactly once")
    else:
        sum_alloc = Decimal("0")
        for row in site_gantts:
            sid = row["site_id"]
            rec = row["recurring_weekly_demand_hours"]
            cap = row["capacity_hours_per_week"]
            total_c = parse_nonneg_decimal_str(cap["total_fab_bay_hours"])
            fab_c = parse_nonneg_decimal_str(cap["bay_fab_01_hours"])
            rec_tot = parse_nonneg_decimal_str(rec["total_recurring_fab_bay_hours"])
            rec_add = parse_nonneg_decimal_str(rec["total_recurring_additive_fab_hours"])
            rec_mnt = parse_nonneg_decimal_str(rec["machine_maintenance_fab_bay_hours"])
            if rec_add + rec_mnt != rec_tot:
                errors.append(f"{sid}: recurring additive + maint != total")
            if rec_tot > total_c:
                errors.append(f"{sid}: recurring total exceeds capacity")
            sum_alloc += rec_tot

            pre_weeks = row.get("pre_build_phase_p1_p2", [])
            if [w["week_id"] for w in pre_weeks] != list(GANTT_PRE_BUILD_WEEK_IDS):
                errors.append(f"{sid}: pre_build_phase_p1_p2 must span P1..P2")
            pre_kit_sum = sum((parse_nonneg_decimal_str(w["drone_commissioning_kit_hours"]) for w in pre_weeks), Decimal("0"))
            expected_kit = Decimal("6.569722") if sid in ATMOSPHERIC_DRONE_SITES else Decimal("0")
            if pre_kit_sum != expected_kit:
                errors.append(f"{sid}: P1-P2 drone commissioning kit sum {pre_kit_sum} != {expected_kit}")

            expected_cap_inc = (
                Decimal("45")
                if sid in ENCLOSED_SITES
                else (Decimal("31") if sid == "earth-surface-rural-florida" else Decimal("0"))
            )
            for mode_key in ("pooled_bay_fab_01_gantt", "dedicated_work_order_slots_gantt"):
                gantt = row[mode_key]
                weeks = gantt["weeks"]
                if [w["week_id"] for w in weeks] != list(GANTT_FABRICATION_WEEK_IDS):
                    errors.append(f"{sid} {mode_key}: weeks must span W1..W11")
                wk_sum = sum((parse_nonneg_decimal_str(w["one_time_cap_inc_hours"]) for w in weeks), Decimal("0"))
                if wk_sum != expected_cap_inc:
                    errors.append(f"{sid} {mode_key}: W1..W11 CAP-INC sum {wk_sum} != {expected_cap_inc}")
                for w in weeks:
                    if parse_nonneg_decimal_str(w["total_bay_fab_01_hours"]) > fab_c:
                        errors.append(f"{sid} {mode_key} {w['week_id']}: BAY-FAB-01 hours exceed capacity {fab_c}")
                    if parse_nonneg_decimal_str(w["total_site_fab_bay_hours"]) > total_c:
                        errors.append(f"{sid} {mode_key} {w['week_id']}: site fab_bay hours exceed capacity {total_c}")
                per_part_sums: dict[str, Decimal] = {}
                for w in weeks:
                    for alloc in w["part_allocations"]:
                        pid = alloc["part_id"]
                        per_part_sums[pid] = per_part_sums.get(pid, Decimal("0")) + parse_nonneg_decimal_str(
                            alloc["hours_in_week"]
                        )
                expected_part_totals = {
                    ps["part_id"]: parse_nonneg_decimal_str(ps["hours_per_site"])
                    for ps in gantt["part_schedule_summary"]
                }
                if per_part_sums != expected_part_totals:
                    errors.append(
                        f"{sid} {mode_key}: per-part weekly slice sums {per_part_sums} != "
                        f"part totals {expected_part_totals}"
                    )

        summary_tot = (
            (p3_rec or {})
            .get("phase3_recurring_fab_bay_study_totals", {})
            .get("total_allocated_fab_bay_hours_per_week")
        )
        if summary_tot is None or parse_nonneg_decimal_str(summary_tot) != sum_alloc:
            errors.append(f"phase3_hub_reconciliation total ({summary_tot}) != site sum ({sum_alloc})")

    # Check daily electrical/thermal profiles & Florida storm avoidance.
    profiles_blk = obj.get("daily_electrical_and_thermal_profiles")
    if not isinstance(profiles_blk, dict):
        errors.append("daily_electrical_and_thermal_profiles missing")
    else:
        storm = profiles_blk.get("florida_storm_window_verification") or {}
        if (
            storm.get("avoids_1500_1900_storm_window") is not True
            or storm.get("workshop_last_slot_end_clock") != "14:10"
            or storm.get("energy_inside_storm_window_1500_1900_kwh") != "0"
            or storm.get("workshop_storm_shed_kwh") != "0"
        ):
            errors.append("florida_storm_window_verification failed 14:10 completion / 0 kWh storm shed invariant")

        profiles = profiles_blk.get("site_profiles", [])
        if sorted(p.get("site_id", "") for p in profiles) != declared_sites:
            errors.append("daily_electrical_and_thermal_profiles.site_profiles must cover all 9 sites")
        for p in profiles:
            sid = p["site_id"]
            hrs = p["hourly_load_profile_24h"]
            if len(hrs) != 24:
                errors.append(f"{sid}: hourly_load_profile_24h must have 24 bins")
            decl_d = parse_nonneg_decimal_str(p["daily_totals"]["workshop_electricity_kwh_per_day"])
            hr_sum = sum((parse_nonneg_decimal_str(h["electricity_kwh"]) for h in hrs), Decimal("0"))
            if hr_sum != decl_d:
                errors.append(f"{sid}: 24h hourly kWh sum ({hr_sum}) != daily total ({decl_d})")

    # Check Florida CTL-01 reconciliation closure.
    ctl = obj.get("florida_ctl01_energy_reconciliation")
    if not isinstance(ctl, dict):
        errors.append("florida_ctl01_energy_reconciliation missing")
    else:
        base_blk = ctl.get("oce_light_yard_baseline") or {}
        full_blk = ctl.get("oce_full_attachment_rural_florida_duty") or {}
        rfa_blk = ctl.get("rfa_midday_solar_and_overnight_split") or {}
        mid_blk = rfa_blk.get("midday_solar_block") or {}
        ovn_blk = rfa_blk.get("overnight_split_topup") or {}
        if (
            base_blk.get("ac_charger_input_kwh_per_day") != "8.380952"
            or full_blk.get("ac_charger_input_kwh_per_op_day") != "35.083333"
            or mid_blk.get("ac_charger_input_kwh_per_op_day") != "12"
            or ovn_blk.get("energy_kwh_per_op_day") != "23.083333"
            or ovn_blk.get("within_oce_3_3kw_single_phase_charger") is not True
            or ctl.get("farm_energy_ledger_modified") is not False
            or ctl.get("one_time_construction_energy_included") is not False
        ):
            errors.append("florida_ctl01_energy_reconciliation figures or boundaries mismatch")
        if (
            parse_nonneg_decimal_str(mid_blk.get("ac_charger_input_kwh_per_op_day"))
            + parse_nonneg_decimal_str(ovn_blk.get("energy_kwh_per_op_day"))
            != parse_nonneg_decimal_str(full_blk.get("ac_charger_input_kwh_per_op_day"))
        ):
            errors.append("CTL-01 midday solar + overnight split does not close to 35.083333 kWh/op-day")

    try:
        reject_private_location_data(obj, "workshopGanttV1")
    except ConfigError as exc:
        errors.append(str(exc))
    return errors


def write_workshop_gantt_v1(doc: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF workshop-gantt-and-power-profile/1 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(doc)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_workshop_gantt_v1_outputs(doc: dict[str, Any], output_dir: str | Path) -> Path:
    """Write canonical result.json (workshop-gantt-and-power-profile/1) into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    _check_safe_output_path(result_path)
    result_path.write_bytes(canonical_json_bytes(doc))
    return result_path


def _cmd_emit(args: argparse.Namespace) -> int:
    root = Path(args.root)
    doc = build_workshop_gantt_v1(
        root,
        scenario_path=args.scenario,
        task_assignments_path=args.task_assignments,
        site_summary_path=args.site_summary,
        counterfactual_path=args.counterfactual_cap_inc,
    )
    out = write_workshop_gantt_v1(doc, args.out)
    raw = out.read_bytes()
    print(f"Wrote {out} ({len(raw)} bytes, sha256={sha256_bytes(raw)})")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root)
    scen_path = Path(args.scenario)
    ta_path = Path(args.task_assignments)
    ss_path = Path(args.site_summary)
    cf_path = Path(args.counterfactual_cap_inc)
    out_path = Path(args.out)

    pin_checks = (
        ("scenario.json", scen_path, PINNED_SCENARIO_V6_BYTES, PINNED_SCENARIO_V6_SHA256),
        ("hub/task-assignments.csv", ta_path, PINNED_PHASE3_S6_TASK_ASSIGNMENTS_BYTES, PINNED_PHASE3_S6_TASK_ASSIGNMENTS_SHA256),
        ("hub/site-summary.csv", ss_path, PINNED_PHASE3_S6_SITE_SUMMARY_BYTES, PINNED_PHASE3_S6_SITE_SUMMARY_SHA256),
        ("hub/counterfactual-cap-inc.csv", cf_path, PINNED_PHASE3_S6_COUNTERFACTUAL_BYTES, PINNED_PHASE3_S6_COUNTERFACTUAL_SHA256),
    )
    for label, path, exp_bytes, exp_sha in pin_checks:
        raw = path.read_bytes()
        if len(raw) != exp_bytes or sha256_bytes(raw) != exp_sha:
            raise ConfigError(
                f"vendored {label} pin mismatch: got {len(raw)} B / {sha256_bytes(raw)}, "
                f"expected {exp_bytes} B / {exp_sha}"
            )

    contrib_path = root / "examples/settlement-006/operations-contribution.json"
    if contrib_path.is_file():
        contrib_raw = contrib_path.read_bytes()
        if (
            len(contrib_raw) != PINNED_OPERATIONS_CONTRIBUTION_V6_BYTES
            or sha256_bytes(contrib_raw) != PINNED_OPERATIONS_CONTRIBUTION_V6_SHA256
        ):
            raise ConfigError("frozen Phase-2 examples/settlement-006/operations-contribution.json pin mismatch")

    rebuilt = canonical_json_bytes(
        build_workshop_gantt_v1(
            root,
            scenario_path=scen_path,
            task_assignments_path=ta_path,
            site_summary_path=ss_path,
            counterfactual_path=cf_path,
        )
    )
    committed = out_path.read_bytes()
    if rebuilt != committed:
        raise ConfigError(
            f"DRIFT in {out_path}: committed={sha256_bytes(committed)}, rebuilt={sha256_bytes(rebuilt)}"
        )
    scenario, scenario_sha, _ = _load_and_verify_scenario_v6(scen_path)
    committed_obj, _ = load_strict_json(out_path)
    errors = validate_workshop_gantt_v1(committed_obj, scenario, scenario_sha)
    if errors:
        raise ConfigError("invalid workshop-gantt-and-power-profile.json: " + "; ".join(errors))
    p3_tot = committed_obj["phase3_hub_reconciliation"]["phase3_recurring_fab_bay_study_totals"][
        "total_allocated_fab_bay_hours_per_week"
    ]
    print(
        f"OK: workshop-gantt-v1={sha256_bytes(committed)[:12]} ({len(committed)} B, "
        f"schema={committed_obj['schema']}, fab_bay={p3_tot} h/wk, displacement=0, "
        f"fl_storm_shed=0 kWh)"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    root = default_data_root()
    parser = argparse.ArgumentParser(
        prog="open_construction_equipment.workshop_gantt_v1",
        description="Emit or verify settlement-006 workshop Gantt, slot-resolved power profile, and CTL-01 reconciliation.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd_name, fn in (("emit", _cmd_emit), ("check", _cmd_check)):
        p = sub.add_parser(cmd_name)
        p.add_argument("--root", type=Path, default=root)
        p.add_argument("--scenario", type=Path, default=root / "examples/settlement-006/scenario.json")
        p.add_argument(
            "--task-assignments",
            type=Path,
            default=root / "examples/settlement-006/hub/task-assignments.csv",
        )
        p.add_argument(
            "--site-summary",
            type=Path,
            default=root / "examples/settlement-006/hub/site-summary.csv",
        )
        p.add_argument(
            "--counterfactual-cap-inc",
            type=Path,
            default=root / "examples/settlement-006/hub/counterfactual-cap-inc.csv",
        )
        p.add_argument(
            "--out",
            type=Path,
            default=root / "examples/settlement-006/workshop-gantt-and-power-profile.json",
        )
        p.set_defaults(func=fn)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ConfigError, ContractError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


__all__ = [
    "COUNTERFACTUAL_SCENARIO_ORDER",
    "FLORIDA_SOLAR_ENVELOPE_END_MINUTE",
    "FLORIDA_SOLAR_ENVELOPE_START_MINUTE",
    "FLORIDA_STORM_WINDOW_END_MINUTE",
    "FLORIDA_STORM_WINDOW_START_MINUTE",
    "GANTT_FABRICATION_WEEK_COUNT",
    "GANTT_FABRICATION_WEEK_IDS",
    "GANTT_PRE_BUILD_WEEK_IDS",
    "PINNED_OPERATIONS_CONTRIBUTION_V6_BYTES",
    "PINNED_OPERATIONS_CONTRIBUTION_V6_SHA256",
    "PINNED_PHASE3_S6_ALLOCATION_JSON_BYTES",
    "PINNED_PHASE3_S6_ALLOCATION_JSON_SHA256",
    "PINNED_PHASE3_S6_COUNTERFACTUAL_BYTES",
    "PINNED_PHASE3_S6_COUNTERFACTUAL_SHA256",
    "PINNED_PHASE3_S6_SITE_SUMMARY_BYTES",
    "PINNED_PHASE3_S6_SITE_SUMMARY_SHA256",
    "PINNED_PHASE3_S6_TASK_ASSIGNMENTS_BYTES",
    "PINNED_PHASE3_S6_TASK_ASSIGNMENTS_SHA256",
    "PINNED_RFA_STORM_RESILIENCE_BYTES",
    "PINNED_RFA_STORM_RESILIENCE_SHA256",
    "THERMAL_REJECTION_ELECTRICAL_COUPLING",
    "WORKSHOP_GANTT_V1_GENERATED_BY",
    "WORKSHOP_GANTT_V1_SCHEMA",
    "WORKSHOP_GANTT_V1_SCHEMA_VERSION",
    "build_workshop_gantt_v1",
    "canonical_json",
    "canonical_json_bytes",
    "main",
    "validate_workshop_gantt_v1",
    "write_workshop_gantt_v1",
    "write_workshop_gantt_v1_outputs",
]


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-005 operations-contribution/3 emitter for fabrication-yard.

AI-assisted personal hobby and learning module extending ``open-construction-equipment``'s
multi-site ``fabrication_bay`` weekly schedule (``examples/settlement-002/fab-schedule.json``),
conceptual CTL-01 implement matrix (``examples/settlement-003/implement-matrix.json``), and
compact ``deep-space-ship`` onboard zero-g workshop allowance (``14 h/wk``, ``R0``
``declared_assumption``, strictly enclosed additive printing + small bench maintenance, NO
heavy welding or earthmoving, referenced from ``examples/settlement-004/cap-inc-fab-plan.json``)
into the 14-repository ``settlement-005`` contract (``operations-contribution/3``).

Changes from ``settlement-004`` in Phase 2:

- Validates against the vendored ``settlement_005_contract.py`` and
  ``examples/settlement-005/scenario.json`` (``settlement-operations-scenario/3``, 14 active
  repositories across 10 zones, 6 pruned ``settlement-004`` repositories pinned read-only in
  ``scenario.retired_repos``, 9 sites including comparative 5/5 ledger ``deep-space-ship``).
- Drops retired bio-lab perfusion hardware from live ``dependencies`` and notes: retiring the
  ``0.82 h/wk`` ``syringe_carriage`` recurring additive print slot restores ``WO-LS-001`` to
  its full ``5.25 h/wk`` across all 6 enclosed habitat sites. Live dependencies are restricted
  strictly to active ``settlement-005`` repositories (``bioprinting-workbench``,
  ``follow-me-drone-agent``, ``habitat-resource-sandbox``, ``humanoid-robotics``,
  ``rural-florida-agriculture``, and ``uniStemCourseSimulators``).
- Preserves ``longevity_links: []`` with an honest ``longevity_note`` pointing to the active
  biological/longevity and training repositories, while deferring an updated post-allocation
  ``cap-inc-fab-plan-v2.json`` to Phase 4 after Hub Phase 3 allocation.

All OCE hardware, attachments, workshop schedules, and zero-g workshop allowances remain
strictly ``R0`` concept only: ``BG-001..015`` remain UNRESOLVED, lifecycle gates ``G0-G7``
remain ``not_met``, ``sustainability`` remains ``not_assessed``, ``simulation_only=true``,
``fabricationRelease=false``, ``constructionAuthorized=false``, ``constructionBlocked=true``,
``nonHabitable=true``, ``physical_operation_authorized=false``,
``physicalValidationPerformed=false``, ``physical_flight_ready=false``, and
``habitability_assessed=false``.
"""

from __future__ import annotations

from decimal import Decimal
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
from .settlement_004 import (
    DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS,
    DEEP_SPACE_WORKSHOP_SKILLS,
    DEEP_SPACE_WORKSHOP_WEEKLY_HOURS,
    ENCLOSED_SITES,
    SEVEN_ACTIVE_WORKSHOP_SITES,
)
from .settlement_005_contract import (
    CONTRIBUTION_SCHEMA,
    ContractError,
    RETIRED_REPOS,
    SCENARIO_ID,
    SCENARIO_SCHEMA,
    canonical_json,
    canonical_json_bytes,
    canonicalize_contribution,
    fmt_decimal,
    load_scenario,
    load_strict_json,
    sha256_bytes,
    validate_contribution,
)

PINNED_SCENARIO_V5_BYTES = 15581
PINNED_SCENARIO_V5_SHA256 = "0be359efe13d7fd471f9e825d8a384507638dda0080895e984ff94ad61611217"
PINNED_VENDORED_CONTRACT_V5_BYTES = 66976
PINNED_VENDORED_CONTRACT_V5_SHA256 = "e7835fac2ac0c7d4af753f0c92c229546ca0ee2c5e6a015a1b4ac8db3dfd5607"

SETTLEMENT_005_CONTRIBUTION_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-005 "
    "--scenario examples/settlement-005/scenario.json "
    "--out examples/settlement-005/operations-contribution.json"
)

WO_LS_001_RESTORED_WEEKLY_HOURS = Decimal("5.25")
RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS = Decimal("0.82")

ACTIVE_DEPENDENCY_REPOS: tuple[str, ...] = (
    "bioprinting-workbench",
    "follow-me-drone-agent",
    "habitat-resource-sandbox",
    "humanoid-robotics",
    "rural-florida-agriculture",
    "uniStemCourseSimulators",
)


def _load_and_verify_scenario_v5(scenario_path: Path) -> tuple[dict[str, Any], str, int]:
    try:
        raw = scenario_path.read_bytes()
        scenario, scenario_sha = load_scenario(scenario_path)
    except (OSError, ContractError) as exc:
        raise ConfigError(f"invalid settlement-005 scenario {scenario_path}: {exc}") from exc
    if scenario.get("schema") != SCENARIO_SCHEMA or scenario.get("scenario_id") != SCENARIO_ID:
        raise ConfigError(f"expected {SCENARIO_SCHEMA} / {SCENARIO_ID} at {scenario_path}")

    sites_by_id = {site["site_id"]: site for site in scenario["sites"]}
    if "deep-space-ship" not in sites_by_id or sites_by_id["deep-space-ship"]["tier"] != "comparative_transit_ledger":
        raise ConfigError("settlement-005 scenario must declare deep-space-ship with tier comparative_transit_ledger")

    active_repos = set(scenario["contributing_repos"])
    retired_repos = {entry["repo"] for entry in scenario["retired_repos"]}
    missing_deps = sorted(set(ACTIVE_DEPENDENCY_REPOS) - active_repos)
    if missing_deps:
        raise ConfigError(f"active OCE dependencies missing from scenario.contributing_repos: {', '.join(missing_deps)}")
    if retired_overlap := sorted(set(ACTIVE_DEPENDENCY_REPOS) & retired_repos):
        raise ConfigError(f"OCE dependencies unexpectedly retired in scenario: {', '.join(retired_overlap)}")

    reject_private_location_data(scenario, "settlement005Scenario")
    return scenario, scenario_sha, len(raw)


def _verify_unresolved_bunker_gates(
    root: Path,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
) -> dict[str, Any]:
    wb_path = Path(work_breakdown) if work_breakdown is not None else (root / "projects/bunker01/construction/work-breakdown.csv")
    qg_path = Path(quality_gates) if quality_gates is not None else (root / "projects/bunker01/construction/quality-gates.csv")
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
            "BUNKER-01 human gates BG-001..BG-015 must all remain UNRESOLVED; refusing to emit settlement-005 outputs"
        )
    return ledger


def _load_and_verify_fab_schedule(fab_schedule_path: Path) -> dict[str, Any]:
    try:
        doc, _ = load_strict_json(fab_schedule_path)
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
    return doc


def _load_and_verify_implement_matrix(implement_matrix_path: Path) -> dict[str, Any]:
    try:
        doc, _ = load_strict_json(implement_matrix_path)
    except (OSError, ContractError) as exc:
        raise ConfigError(f"failed to load implement-matrix {implement_matrix_path}: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != "open-construction-equipment/implement-matrix/1":
        raise ConfigError(f"unexpected implement-matrix schema in {implement_matrix_path}")
    if doc.get("readiness") != "R0" or doc.get("simulation_only") is not True or doc.get("fabricationRelease") is not False:
        raise ConfigError("implement-matrix must remain R0, simulation_only=true, fabricationRelease=false")
    return doc


def _load_and_verify_deep_space_workshop_source(cap_inc_plan_path: Path) -> dict[str, Any]:
    """Verify the frozen settlement-004 deep-space zero-g workshop boundary artifact."""
    try:
        doc, _ = load_strict_json(cap_inc_plan_path)
    except (OSError, ContractError) as exc:
        raise ConfigError(f"failed to load deep-space workshop source {cap_inc_plan_path}: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != "open-construction-equipment/cap-inc-fab-plan/1":
        raise ConfigError(f"unexpected deep-space workshop source schema in {cap_inc_plan_path}")
    if (
        doc.get("readiness") != "R0"
        or doc.get("simulation_only") is not True
        or doc.get("fabricationRelease") is not False
        or doc.get("physical_flight_ready") is not False
        or doc.get("habitability_assessed") is not False
    ):
        raise ConfigError("deep-space workshop source must remain R0, simulation_only, and non-flight-ready")
    ds = doc.get("deep_space_workshop_allowance")
    if not isinstance(ds, dict):
        raise ConfigError("deep-space workshop source missing deep_space_workshop_allowance")
    if (
        ds.get("site_id") != "deep-space-ship"
        or ds.get("hours_per_week") != fmt_decimal(DEEP_SPACE_WORKSHOP_WEEKLY_HOURS)
        or ds.get("recurring_maintenance_hours_per_week") != fmt_decimal(DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS)
        or ds.get("allowed_skills") != list(DEEP_SPACE_WORKSHOP_SKILLS)
        or ds.get("heavy_welding_allowed") is not False
        or ds.get("earthmoving_allowed") is not False
        or ds.get("readiness") != "R0"
        or ds.get("status") != "declared_assumption"
        or ds.get("physical_flight_ready") is not False
        or ds.get("habitability_assessed") is not False
    ):
        raise ConfigError("deep-space workshop source violates 14 h/wk zero-g additive/small-bench boundaries")
    return ds


def _build_fab_bay_capabilities_v5(
    fab_schedule: dict[str, Any],
) -> tuple[list[dict[str, Any]], Decimal]:
    """Derive settlement-005 fabrication_bay capabilities including compact deep-space-ship."""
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
        slot
        for slot in earth_sched.get("scheduled_slots", [])
        if isinstance(slot, dict) and slot.get("work_order_id") == "WO-OCE-001"
    ]
    if len(wo_oce_slots) != 1:
        raise ConfigError("expected exactly one WO-OCE-001 slot in earth-subsurface fab-schedule")
    wo_oce_weekly_hours = Decimal(str(wo_oce_slots[0]["duration_hours"])) * Decimal(7)

    # Confirm WO-LS-001 carries the full 5.25 h/wk slot across all 6 enclosed sites
    # (restored in full once the retired 0.82 h/wk syringe_carriage recurring print slot is dropped).
    for enclosed_site in ENCLOSED_SITES:
        wo_ls_weekly = sum(
            (
                Decimal(str(slot["duration_hours"])) * Decimal(7)
                for slot in by_site[enclosed_site].get("scheduled_slots", [])
                if isinstance(slot, dict) and slot.get("work_order_id") == "WO-LS-001"
            ),
            Decimal("0"),
        )
        if wo_ls_weekly != WO_LS_001_RESTORED_WEEKLY_HOURS:
            raise ConfigError(
                f"expected WO-LS-001 weekly capacity {WO_LS_001_RESTORED_WEEKLY_HOURS} h/wk for "
                f"{enclosed_site}, got {wo_ls_weekly}"
            )

    weekly_total_by_site = {
        sid: Decimal(str(by_site[sid]["totals"]["total_workshop_hours_per_day"])) * Decimal(7)
        for sid in EXPECTED_FAB_SCHEDULE_ACTIVE_SITES
    }
    compact_sites = ("earth-underwater", "orbital-station", "sky-island")
    compact_hours = {weekly_total_by_site[sid] for sid in compact_sites}
    if len(compact_hours) != 1:
        raise ConfigError(f"expected uniform compact indoor bay hours across {compact_sites}, got {compact_hours}")

    fab_source_ref = "examples/settlement-002/fab-schedule.json"
    ds_source_ref = "examples/settlement-004/cap-inc-fab-plan.json"

    fab_caps = [
        {
            "capability_id": f"{REPO_NAME}:fabrication-bay-earth-terrestrial",
            "hours_per_week": fmt_decimal(weekly_total_by_site["earth-subsurface"]),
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
            "hours_per_week": fmt_decimal(weekly_total_by_site["moon-subsurface"]),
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
            "hours_per_week": fmt_decimal(weekly_total_by_site["mars-subsurface"]),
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
            "source_ref": ds_source_ref,
            "status": "declared_assumption",
        },
    ]
    return fab_caps, wo_oce_weekly_hours


def build_settlement_005_contribution(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    fab_schedule_path: str | Path | None = None,
    implement_matrix_path: str | Path | None = None,
    deep_space_plan_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = SETTLEMENT_005_CONTRIBUTION_GENERATED_BY,
    verify_repo_source_refs: bool = True,
) -> dict[str, Any]:
    """Build canonical operations-contribution/3 for settlement-005 (Phase 2)."""
    base = Path(root)
    scen_path = Path(scenario_path) if scenario_path is not None else (base / "examples/settlement-005/scenario.json")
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

    scenario, scenario_sha, _ = _load_and_verify_scenario_v5(scen_path)
    _verify_unresolved_bunker_gates(base, work_breakdown, quality_gates)
    fab_schedule = _load_and_verify_fab_schedule(fab_path)
    implement_matrix = _load_and_verify_implement_matrix(matrix_path)
    _load_and_verify_deep_space_workshop_source(ds_plan_path)
    fab_capabilities, wo_oce_weekly_hours = _build_fab_bay_capabilities_v5(fab_schedule)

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
                "open-construction-equipment (settlement-005, 14-repo active portfolio, zone "
                "fabrication-yard). All OCE-CTL-01 construction_equipment capacities, "
                "fabrication_bay hours derived from examples/settlement-002/fab-schedule.json "
                "(with the retired 0.82 h/wk syringe_carriage recurring print slot dropped, "
                "restoring WO-LS-001 to its full 5.25 h/wk across enclosed sites), the compact "
                "14 h/wk deep-space-ship zero-g additive/small-bench workshop allowance (NO heavy "
                "welding or earthmoving), and maintenance tasks are synthetic and illustrative "
                "(all OCE hardware R0 concept only). BG-001..015 remain UNRESOLVED, lifecycle "
                "gates G0-G7 remain not_met, sustainability remains not_assessed, "
                "physical_flight_ready remains false, and habitability_assessed remains false. "
                "Moon/Mars CTL-01 earthmoving remains R0 exploratory only in "
                "docs/settlement-003.md and is excluded from active construction_equipment "
                "capability sites. No flight, physical, habitation, clinical, wet-lab, agronomic, "
                "fabrication, or construction readiness is claimed."
            ),
            "tasks": tasks,
            "capabilities": capabilities,
            "longevity_links": [],
            "longevity_note": (
                "open-construction-equipment models conceptual earthmoving equipment "
                "(OCE-CTL-01 / BF-001), blocked BUNKER-01 work-breakdown support, multi-site "
                "fabrication/maintenance bay schedules (with the retired 0.82 h/wk "
                "syringe_carriage slot dropped, restoring WO-LS-001 to full 5.25 h/wk), and "
                "bounded zero-g workshop allowances rather than biological aging hallmarks "
                "directly; longevity evidence links with evidence_depth grades and "
                "owner_review_status annotations are authored in the active bio-lab, "
                "gene-editing-evidence, medical-research, neonatal-support-research, and "
                "training-center repositories."
            ),
            "gates": [
                "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
                "Lifecycle gates G0-G7 remain not_met (human_signoff_present=false, fabricationRelease=false, physical_operation_authorized=false, physicalValidationPerformed=false).",
                "All OCE hardware platforms, CTL-01 attachments, fabrication-bay models, and workshop allowances remain R0 concept only (follow-me-drone-agent printable bench/mount parts remain unprinted R2 slicer estimates with measured=false and none is a flight part); no flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or construction readiness is claimed.",
                "Sustainability remains not_assessed across all 9 settlement-005 sites; workshop consumable and fabricated part masses remain null (not_assessed).",
                "All 6 pruned settlement-004 repositories are recorded read-only in scenario.retired_repos; live dependencies are restricted strictly to active settlement-005 contributing_repos, and the retired 0.82 h/wk syringe_carriage recurring print slot is dropped, restoring WO-LS-001 to its full 5.25 h/wk across enclosed sites.",
                "deep-space-ship remains in comparative_transit_ledger operations bookkeeping with a compact 14 h/wk R0 declared_assumption zero-g additive-printing and small-bench maintenance workshop allowance (machining_welding and earthmoving strictly excluded; physical_flight_ready=false, habitability_assessed=false); Moon and Mars CTL-01 earthmoving remains R0 exploratory only (docs/settlement-003.md), not active construction_equipment capability sites.",
                "One-time BUNKER-01 construction energy (246 kWh modeled subtotal; 14 work packages and BF-006 remain null/UNKNOWN) is strictly excluded from recurring weekly operations, and one-time CAP-INC-01..06 / drone kit build hours remain separate from recurring weekly task demand (post-allocation queue plan deferred to Phase 4).",
                "Owner review of synthetic settlement-005 operations contribution pending (AI-assisted personal hobby and learning prototype; not owner-supplied requirements).",
            ],
            "dependencies": [
                {
                    "on_repo": "bioprinting-workbench",
                    "reason": "Sole active bio-lab repository in settlement-005; non-sterile benchtop printer fixture and enclosure coordination boundary (following retirement of the 0.82 h/wk syringe_carriage recurring print slot, restoring WO-LS-001 to its full 5.25 h/wk across enclosed sites; no sterile fluid path or biological validation is claimed).",
                },
                {
                    "on_repo": "follow-me-drone-agent",
                    "reason": "Yard and rural-Florida field-site aerial spot inspection, unprinted R2 drone bench/mount spares (cad/parts.json, WO-DRN-001 / WO-DRN-002; measured=false, none is a flight part), and CAP01-PART-03 calibration dock slot alignment.",
                },
                {
                    "on_repo": "habitat-resource-sandbox",
                    "reason": "Settlement-005 operations scenario contract (settlement_005_contract.py), multi-site electrical bus and crew capacity ledgers, comparative 5/5 deep-space-ship ledgers, and life-support fabrication-bay work orders (WO-LS-001 restored to full 5.25 h/wk, WO-LS-002).",
                },
                {
                    "on_repo": "humanoid-robotics",
                    "reason": "Supervised humanoid-concept material handoff interfaces (RI-015, RI-019, RI-020), recurring wear-part spares (WO-ROB-001, WO-ROB-002), and one-time CAP-INC-01..06 workshop queue coupling (baseline in examples/settlement-004/cap-inc-fab-plan.json; updated queue plan deferred to Phase 4 after Hub Phase 3).",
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
    errors = validate_contribution(
        contribution,
        scenario,
        scenario_sha,
        repo_root=repo_root_for_check,
        raise_on_error=False,
    )
    if errors:
        raise ConfigError("built invalid settlement-005 contribution: " + "; ".join(errors))

    serialized = canonical_json(contribution)
    for retired_name in RETIRED_REPOS:
        if retired_name in serialized:
            raise ConfigError(f"retired repository {retired_name!r} must not appear in settlement-005 contribution")

    reject_private_location_data(contribution, "settlement005Contribution")
    return contribution


def write_settlement_005_contribution(contribution: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF operations-contribution/3 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(contribution)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_settlement_005_outputs(
    contribution: dict[str, Any],
    output_dir: str | Path,
) -> Path:
    """Write canonical result.json (operations-contribution/3) into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    _check_safe_output_path(result_path)
    result_path.write_bytes(canonical_json_bytes(contribution))
    return result_path


__all__ = [
    "ACTIVE_DEPENDENCY_REPOS",
    "DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS",
    "DEEP_SPACE_WORKSHOP_SKILLS",
    "DEEP_SPACE_WORKSHOP_WEEKLY_HOURS",
    "ENCLOSED_SITES",
    "PINNED_SCENARIO_V5_BYTES",
    "PINNED_SCENARIO_V5_SHA256",
    "PINNED_VENDORED_CONTRACT_V5_BYTES",
    "PINNED_VENDORED_CONTRACT_V5_SHA256",
    "RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS",
    "SETTLEMENT_005_CONTRIBUTION_GENERATED_BY",
    "SEVEN_ACTIVE_WORKSHOP_SITES",
    "WO_LS_001_RESTORED_WEEKLY_HOURS",
    "build_settlement_005_contribution",
    "canonical_json",
    "canonical_json_bytes",
    "write_settlement_005_contribution",
    "write_settlement_005_outputs",
]

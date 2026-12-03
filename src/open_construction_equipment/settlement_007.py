# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-007 operations-contribution/5 emitter for fabrication-yard.

AI-assisted personal hobby and learning module extending ``open-construction-equipment``'s
multi-site ``fabrication_bay`` weekly schedule (``examples/settlement-002/fab-schedule.json``),
conceptual CTL-01 implement matrix (``examples/settlement-003/implement-matrix.json``), and
compact ``deep-space-ship`` onboard zero-g workshop allowance (``14 h/wk``, ``R0``
``declared_assumption``, strictly enclosed additive printing + small bench maintenance, NO
heavy welding or earthmoving, referenced from ``examples/settlement-004/cap-inc-fab-plan.json``)
into the 14-repository ``settlement-007`` contract (``operations-contribution/5``).

Phase 2 scope:

- Validates against vendored ``settlement_007_contract.py`` and
  ``examples/settlement-007/scenario.json`` (``settlement-operations-scenario/5``, 14 active
  repositories across 10 zones, 6 pruned ``settlement-004`` repositories pinned read-only in
  ``scenario.retired_repos``, 9 sites including comparative 5/5 ledger ``deep-space-ship``,
  primary allocation tie-break policy ``prefer_non_humanoid_stationary_first`` with ``standard``
  retained for legacy comparison).
- Preserves all 6 ``R0`` capabilities and 4 ``S2_human_in_loop`` ``machine_maintenance`` tasks,
  keeps ``WO-LS-001`` restored to its full ``5.25 h/wk`` across all 6 enclosed sites (retired
  ``0.82 h/wk`` ``syringe_carriage`` slot dropped), restricts all 6 live dependencies strictly
  to active ``settlement-007`` ``contributing_repos``, keeps ``longevity_links: []`` with an
  honest ``longevity_note``, and defers the post-allocation ``settlement-007`` 13-week campaign
  BOM rollup and workshop plan to Phase 4 after Hub Phase 3 allocation.

All OCE hardware, attachments, workshop schedules, and zero-g workshop allowances remain
strictly ``R0`` concept only: ``BG-001..015`` remain UNRESOLVED, lifecycle gates ``G0-G7``
remain ``not_met``, ``sustainability`` remains ``not_assessed``, ``simulation_only=true``,
``fabricationRelease=false``, ``constructionAuthorized=false``, ``constructionBlocked=true``,
``nonHabitable=true``, ``physical_operation_authorized=false``,
``physicalValidationPerformed=false``, ``physical_flight_ready=false``, and
``habitability_assessed=false``.
"""

from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path
import sys
from typing import Any

from .bunker import gate_evidence_ledger_export, load_bunker_registers
from .config import ConfigError
from .geohazard_rural import reject_private_location_data
from .resources import default_data_root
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
from .settlement_005 import (
    ACTIVE_DEPENDENCY_REPOS,
    RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS,
    WO_LS_001_RESTORED_WEEKLY_HOURS,
)
from .settlement_006 import (
    _build_fab_bay_capabilities_v6,
    _load_and_verify_deep_space_workshop_source,
    _load_and_verify_fab_schedule,
    _load_and_verify_implement_matrix,
)
from .settlement_007_contract import (
    CONTRIBUTION_SCHEMA,
    ContractError,
    PRIMARY_TIE_BREAK_MODE,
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

PINNED_SCENARIO_V7_BYTES = 16908
PINNED_SCENARIO_V7_SHA256 = "c116fd948ed6bd31aa4b4f4145330ab20ae06b77cb656273a021050c145ab475"
PINNED_VENDORED_CONTRACT_V7_BYTES = 107744
PINNED_VENDORED_CONTRACT_V7_SHA256 = "90c3245a41067833281c309ffb885be0e30c7be7a5256885f92b5f444c2f511e"

SETTLEMENT_007_CONTRIBUTION_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-007 "
    "--scenario examples/settlement-007/scenario.json "
    "--out examples/settlement-007/operations-contribution.json"
)


def _load_and_verify_scenario_v7(scenario_path: Path) -> tuple[dict[str, Any], str, int]:
    try:
        raw = scenario_path.read_bytes()
        scenario, scenario_sha = load_scenario(scenario_path)
    except (OSError, ContractError) as exc:
        raise ConfigError(f"invalid settlement-007 scenario {scenario_path}: {exc}") from exc
    if scenario.get("schema") != SCENARIO_SCHEMA or scenario.get("scenario_id") != SCENARIO_ID:
        raise ConfigError(f"expected {SCENARIO_SCHEMA} / {SCENARIO_ID} at {scenario_path}")
    if scenario.get("primary_tie_break_mode") != PRIMARY_TIE_BREAK_MODE:
        raise ConfigError(
            f"settlement-007 scenario must declare primary_tie_break_mode={PRIMARY_TIE_BREAK_MODE!r}"
        )

    sites_by_id = {site["site_id"]: site for site in scenario["sites"]}
    if (
        "deep-space-ship" not in sites_by_id
        or sites_by_id["deep-space-ship"]["tier"] != "comparative_transit_ledger"
    ):
        raise ConfigError(
            "settlement-007 scenario must declare deep-space-ship with tier comparative_transit_ledger"
        )

    active_repos = set(scenario["contributing_repos"])
    retired_repos = {entry["repo"] for entry in scenario["retired_repos"]}
    missing_deps = sorted(set(ACTIVE_DEPENDENCY_REPOS) - active_repos)
    if missing_deps:
        raise ConfigError(
            f"active OCE dependencies missing from scenario.contributing_repos: {', '.join(missing_deps)}"
        )
    if retired_overlap := sorted(set(ACTIVE_DEPENDENCY_REPOS) & retired_repos):
        raise ConfigError(
            f"OCE dependencies unexpectedly retired in scenario: {', '.join(retired_overlap)}"
        )

    reject_private_location_data(scenario, "settlement007Scenario")
    return scenario, scenario_sha, len(raw)


def _verify_unresolved_bunker_gates_v7(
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
            "BUNKER-01 human gates BG-001..BG-015 must all remain UNRESOLVED; refusing to emit settlement-007 outputs"
        )
    return ledger


def build_settlement_007_contribution(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    fab_schedule_path: str | Path | None = None,
    implement_matrix_path: str | Path | None = None,
    deep_space_plan_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = SETTLEMENT_007_CONTRIBUTION_GENERATED_BY,
    verify_repo_source_refs: bool = True,
) -> dict[str, Any]:
    """Build canonical operations-contribution/5 for settlement-007 (Phase 2 pin)."""
    base = Path(root)
    scen_path = (
        Path(scenario_path)
        if scenario_path is not None
        else (base / "examples/settlement-007/scenario.json")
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
    ds_plan_path = (
        Path(deep_space_plan_path)
        if deep_space_plan_path is not None
        else (base / "examples/settlement-004/cap-inc-fab-plan.json")
    )

    scenario, scenario_sha, _ = _load_and_verify_scenario_v7(scen_path)
    _verify_unresolved_bunker_gates_v7(base, work_breakdown, quality_gates)
    fab_schedule = _load_and_verify_fab_schedule(fab_path)
    implement_matrix = _load_and_verify_implement_matrix(matrix_path)
    _load_and_verify_deep_space_workshop_source(ds_plan_path)
    fab_capabilities, wo_oce_weekly_hours = _build_fab_bay_capabilities_v6(fab_schedule)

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
                "open-construction-equipment (settlement-007, 14-repo active portfolio, zone "
                "fabrication-yard, primary allocation tie-break policy "
                "prefer_non_humanoid_stationary_first with standard retained for legacy "
                "comparison). All OCE-CTL-01 construction_equipment capacities, "
                "fabrication_bay hours derived from examples/settlement-002/fab-schedule.json "
                "(with the retired 0.82 h/wk syringe_carriage recurring print slot dropped, "
                "restoring WO-LS-001 to its full 5.25 h/wk across enclosed sites), the compact "
                "14 h/wk deep-space-ship zero-g additive/small-bench workshop allowance (NO heavy "
                "welding or earthmoving), and maintenance tasks are synthetic and illustrative "
                "(all OCE hardware R0 concept only). Phase 2 pins operations-contribution/5; "
                "the post-allocation settlement-007 13-week campaign BOM rollup and workshop "
                "schedule is deferred to Phase 4 after Hub Phase 3 allocation. BG-001..015 remain "
                "UNRESOLVED, lifecycle gates G0-G7 remain not_met, sustainability remains "
                "not_assessed, physical_flight_ready remains false, and habitability_assessed "
                "remains false. Moon/Mars CTL-01 earthmoving remains R0 exploratory only in "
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
                "directly; longevity evidence links with evidence_depth grades, "
                "owner_review_status annotations, optional in_silico_or_synthetic_only "
                "virtual_cell_tool_hooks, and non-authorizing owner-s3-adjudication-worksheet/1 "
                "packets are authored in the active bio-lab, gene-editing-evidence, "
                "medical-research, neonatal-support-research, and training-center repositories."
            ),
            "gates": [
                "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
                "Lifecycle gates G0-G7 remain not_met (human_signoff_present=false, fabricationRelease=false, physical_operation_authorized=false, physicalValidationPerformed=false).",
                "All OCE hardware platforms, CTL-01 attachments, fabrication-bay models, and workshop allowances remain R0 concept only (follow-me-drone-agent printable bench/mount parts remain unprinted R2 slicer estimates with measured=false and none is a flight part); no flight, physical, habitation, clinical, wet-lab, agronomic, fabrication, or construction readiness is claimed.",
                "Sustainability remains not_assessed across all 9 settlement-007 sites; workshop consumable and fabricated part masses remain null (not_assessed).",
                "All 6 pruned settlement-004 repositories are recorded read-only in scenario.retired_repos; live dependencies are restricted strictly to active settlement-007 contributing_repos, primary tie-break policy is prefer_non_humanoid_stationary_first, and the retired 0.82 h/wk syringe_carriage recurring print slot remains dropped, preserving WO-LS-001 at its full 5.25 h/wk across enclosed sites.",
                "deep-space-ship remains in comparative_transit_ledger operations bookkeeping with a compact 14 h/wk R0 declared_assumption zero-g additive-printing and small-bench maintenance workshop allowance (machining_welding and earthmoving strictly excluded; physical_flight_ready=false, habitability_assessed=false); Moon and Mars CTL-01 earthmoving remains R0 exploratory only (docs/settlement-003.md), not active construction_equipment capability sites.",
                "One-time BUNKER-01 construction energy (246 kWh modeled subtotal; 14 work packages and BF-006 remain null/UNKNOWN) is strictly excluded from recurring weekly operations, and one-time CAP-INC-01..06 / drone kit build hours remain separate from recurring weekly task demand (post-allocation settlement-007 13-week campaign BOM rollup deferred to Phase 4 after Hub Phase 3).",
                "Owner review of synthetic settlement-007 operations contribution pending (AI-assisted personal hobby and learning prototype; not owner-supplied requirements).",
            ],
            "dependencies": [
                {
                    "on_repo": "bioprinting-workbench",
                    "reason": "Sole active bio-lab repository in settlement-007; non-sterile benchtop printer fixture and enclosure coordination boundary (following retirement of the 0.82 h/wk syringe_carriage recurring print slot, preserving WO-LS-001 at its full 5.25 h/wk across enclosed sites; no sterile fluid path or biological validation is claimed).",
                },
                {
                    "on_repo": "follow-me-drone-agent",
                    "reason": "Yard and rural-Florida field-site aerial spot inspection, unprinted R2 drone bench/mount spares (cad/parts.json, WO-DRN-001 / WO-DRN-002; measured=false, none is a flight part), and CAP01-PART-03 calibration dock slot alignment.",
                },
                {
                    "on_repo": "habitat-resource-sandbox",
                    "reason": "Settlement-007 operations scenario contract (settlement_007_contract.py, primary tie-break prefer_non_humanoid_stationary_first), multi-site electrical bus and crew capacity ledgers, comparative 5/5 deep-space-ship ledgers, and life-support fabrication-bay work orders (WO-LS-001 restored to full 5.25 h/wk, WO-LS-002).",
                },
                {
                    "on_repo": "humanoid-robotics",
                    "reason": "Supervised humanoid-concept material handoff interfaces (RI-015, RI-019, RI-020), recurring wear-part spares (WO-ROB-001, WO-ROB-002), and one-time CAP-INC-01..06 workshop queue coupling (settlement-006 baseline in examples/settlement-006/workshop-gantt-and-power-profile.json; settlement-007 13-week campaign BOM rollup deferred to Phase 4 after Hub Phase 3).",
                },
                {
                    "on_repo": "rural-florida-agriculture",
                    "reason": "Rural Florida surface farm field-site (earth-surface-rural-florida) CTL-01 implement-matrix alignment (24 h/wk, 189.45 kWh/wk machine / 210.5 kWh/wk AC = 35.083333 kWh/op-day at 0.90 efficiency) and irrigation-fixture fabrication (WO-FRM-001 plus CAP-INC-03/CAP-INC-05 fixture slots).",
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
        raise ConfigError("built invalid settlement-007 contribution: " + "; ".join(errors))

    serialized = canonical_json(contribution)
    for retired_name in RETIRED_REPOS:
        if retired_name in serialized:
            raise ConfigError(
                f"retired repository {retired_name!r} must not appear in settlement-007 contribution"
            )

    reject_private_location_data(contribution, "settlement007Contribution")
    return contribution


def write_settlement_007_contribution(contribution: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF operations-contribution/5 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(contribution)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_settlement_007_outputs(
    contribution: dict[str, Any],
    output_dir: str | Path,
) -> Path:
    """Write canonical result.json (operations-contribution/5) into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    _check_safe_output_path(result_path)
    result_path.write_bytes(canonical_json_bytes(contribution))
    return result_path


def _cmd_emit(args: argparse.Namespace) -> int:
    root = Path(args.root)
    contrib = build_settlement_007_contribution(root, scenario_path=args.scenario)
    out = write_settlement_007_contribution(contrib, args.out)
    raw = out.read_bytes()
    print(f"Wrote {out} ({len(raw)} bytes, sha256={sha256_bytes(raw)})")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root)
    scen_path = Path(args.scenario)
    contrib_path = Path(args.out)
    scen_raw = scen_path.read_bytes()
    if len(scen_raw) != PINNED_SCENARIO_V7_BYTES or sha256_bytes(scen_raw) != PINNED_SCENARIO_V7_SHA256:
        raise ConfigError("vendored examples/settlement-007/scenario.json pin mismatch")
    scenario, scenario_sha = load_scenario(scen_path)
    rebuilt = canonical_json_bytes(build_settlement_007_contribution(root, scenario_path=scen_path))
    committed = contrib_path.read_bytes()
    if rebuilt != committed:
        raise ConfigError(
            f"DRIFT in {contrib_path}: committed={sha256_bytes(committed)}, rebuilt={sha256_bytes(rebuilt)}"
        )
    committed_obj, _ = load_strict_json(contrib_path)
    errors = validate_contribution(
        committed_obj, scenario, scenario_sha, repo_root=root, raise_on_error=False
    )
    if errors:
        raise ConfigError("invalid operations-contribution.json: " + "; ".join(errors))
    print(
        f"OK: scenario={scenario_sha[:12]} ({len(scen_raw)} B), "
        f"contribution={sha256_bytes(committed)[:12]} ({len(committed)} B, "
        f"schema={committed_obj['schema']})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    root = default_data_root()
    parser = argparse.ArgumentParser(
        prog="open_construction_equipment.settlement_007",
        description="Emit or verify open-construction-equipment settlement-007 contribution v5.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd_name, fn in (("emit", _cmd_emit), ("check", _cmd_check)):
        p = sub.add_parser(cmd_name)
        p.add_argument("--root", type=Path, default=root)
        p.add_argument("--scenario", type=Path, default=root / "examples/settlement-007/scenario.json")
        p.add_argument("--out", type=Path, default=root / "examples/settlement-007/operations-contribution.json")
        p.set_defaults(func=fn)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ConfigError, ContractError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


__all__ = [
    "ACTIVE_DEPENDENCY_REPOS",
    "DEEP_SPACE_MAINTENANCE_TASK_WEEKLY_HOURS",
    "DEEP_SPACE_WORKSHOP_SKILLS",
    "DEEP_SPACE_WORKSHOP_WEEKLY_HOURS",
    "ENCLOSED_SITES",
    "PINNED_SCENARIO_V7_BYTES",
    "PINNED_SCENARIO_V7_SHA256",
    "PINNED_VENDORED_CONTRACT_V7_BYTES",
    "PINNED_VENDORED_CONTRACT_V7_SHA256",
    "RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS",
    "SETTLEMENT_007_CONTRIBUTION_GENERATED_BY",
    "SEVEN_ACTIVE_WORKSHOP_SITES",
    "WO_LS_001_RESTORED_WEEKLY_HOURS",
    "build_settlement_007_contribution",
    "canonical_json",
    "canonical_json_bytes",
    "write_settlement_007_contribution",
    "write_settlement_007_outputs",
]


if __name__ == "__main__":
    raise SystemExit(main())

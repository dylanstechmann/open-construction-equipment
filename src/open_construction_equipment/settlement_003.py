# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-003 implement matrix and operations-contribution/1 emitter.

AI-assisted personal hobby and learning module mapping the OCE-CTL-01 (BF-001)
concept compact track loader, its conceptual attachments, blocked BUNKER-01
work-breakdown items, and the settlement-002 fabrication/maintenance bay
schedule into the ``settlement-003`` operations contract
(``operations-contribution/1``).

All hardware, attachments, and schedules remain ``R0`` concept only:
``BG-001..015`` remain UNRESOLVED, lifecycle gates ``G0-G7`` remain ``not_met``,
``sustainability`` remains ``not_assessed``, ``fabricationRelease=false``,
``constructionAuthorized=false``, ``constructionBlocked=true``,
``nonHabitable=true``, and ``physical_operation_authorized=false``.
Moon and Mars CTL-01 earthmoving remains R0 exploratory only (documented in
``docs/settlement-003.md``) and is NOT emitted as active
``construction_equipment`` capability sites.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from .bunker import gate_evidence_ledger_export, load_bunker_registers
from .config import ConfigError
from .geohazard_rural import reject_private_location_data
from .settlement import REPO_NAME, ZONE_ID, _check_safe_output_path
from .settlement_operations import (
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

IMPLEMENT_MATRIX_SCHEMA = "open-construction-equipment/implement-matrix/1"
SCHEMA_VERSION = "1.0.0"

PINNED_SCENARIO_V3_BYTES = 11221
PINNED_SCENARIO_V3_SHA256 = "c5ec0463af9f6ed752ff8cb39713ca837bd8c80b98f7d0114fa46f3c4c8219c6"
PINNED_VENDORED_VALIDATOR_SHA256 = "fb45a5010c0db2917913efa9fc7dfab8d63b81b9a0612ff7718751b9122ec402"

IMPLEMENT_MATRIX_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment implement-matrix "
    "--scenario examples/settlement-003/scenario.json "
    "--out examples/settlement-003/implement-matrix.json"
)
OPERATIONS_CONTRIBUTION_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment emit-settlement-003 "
    "--scenario examples/settlement-003/scenario.json "
    "--out examples/settlement-003/operations-contribution.json"
)

CTL01_ATTACHMENTS: tuple[str, ...] = (
    "auger",
    "box_blade",
    "bucket",
    "grapple",
    "mulcher_brush_cutter",
    "pallet_forks",
    "trencher",
)
RURAL_FLORIDA_FARM_TASKS: tuple[str, ...] = (
    "fence_post_holes",
    "hurricane_debris_cleanup",
    "irrigation_trenching",
    "palmetto_scrub_clearing",
    "raised_bed_shaping",
    "retention_pond_ditch_maintenance",
)
CONSTRUCTION_EQUIPMENT_SKILLS: tuple[str, ...] = (
    "earthmoving_bulk",
    "grading",
    "lifting_heavy",
    "material_transport",
    "trenching",
)
FABRICATION_BAY_SKILLS: tuple[str, ...] = (
    "additive_fabrication",
    "machine_maintenance",
    "machining_welding",
)
EARTH_OPERATIONAL_SITES: tuple[str, ...] = (
    "earth-subsurface",
    "earth-surface-rural-florida",
)
EXPECTED_FAB_SCHEDULE_ACTIVE_SITES: tuple[str, ...] = (
    "earth-subsurface",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "sky-island",
)
REQUIRED_BUNKER_CATEGORIES: frozenset[str] = frozenset({"excavation", "backfill", "grading"})


@dataclass(frozen=True)
class AttachmentSpec:
    attachment_id: str
    title: str
    bom_ref: str
    interface_refs: tuple[str, ...]
    auxiliary_hydraulics_required: bool
    readiness: str
    status: str
    source_ref: str
    notes: str


@dataclass(frozen=True)
class FarmTaskMappingSpec:
    mapping_id: str
    attachment_id: str
    farm_task_id: str
    title: str
    skills: tuple[str, ...]
    duty_hours_per_week: Decimal
    assumed_power_draw_kw: Decimal
    source_ref: str
    notes: str


@dataclass(frozen=True)
class BunkerWbsMappingSpec:
    mapping_id: str
    attachment_id: str
    wbs_id: str
    wbs_activity_category: str
    skills: tuple[str, ...]
    duty_hours_per_week: Decimal
    assumed_power_draw_kw: Decimal
    notes: str


ATTACHMENT_SPECS: tuple[AttachmentSpec, ...] = (
    AttachmentSpec(
        attachment_id="auger",
        title="Concept hydraulic earth auger",
        bom_ref="SYS-ATT (unlisted concept attachment; coupler BOM-ATT-001)",
        interface_refs=("IF-MEC-003", "IF-MEC-004", "IF-HYD-001"),
        auxiliary_hydraulics_required=True,
        readiness="R0",
        status="declared_assumption",
        source_ref="hardware/ctl01/bom/ctl01-bom.csv",
        notes=(
            "R0 concept only: requires future auxiliary hydraulic flow/return circuit "
            "(DI-HYD-002 TBD) and torque-reaction assessment on universal-style quick attach."
        ),
    ),
    AttachmentSpec(
        attachment_id="box_blade",
        title="Concept grading box blade / land plane",
        bom_ref="SYS-ATT (unlisted concept attachment; coupler BOM-ATT-001)",
        interface_refs=("IF-MEC-003", "IF-MEC-004", "IF-HYD-002", "IF-HYD-003"),
        auxiliary_hydraulics_required=False,
        readiness="R0",
        status="declared_assumption",
        source_ref="hardware/ctl01/bom/ctl01-bom.csv",
        notes=(
            "R0 concept only: passive lift/tilt grading implement; cutting-edge loads, "
            "pitch geometry, and traction-slip envelopes remain TBD."
        ),
    ),
    AttachmentSpec(
        attachment_id="bucket",
        title="General-purpose concept loader bucket",
        bom_ref="BOM-ATT-002",
        interface_refs=("IF-MEC-003", "IF-MEC-004", "IF-HYD-002", "IF-HYD-003"),
        auxiliary_hydraulics_required=False,
        readiness="R0",
        status="declared_assumption",
        source_ref="hardware/ctl01/bom/ctl01-bom.csv",
        notes=(
            "R0 concept bucket listed in ctl01-bom.csv (concept_unreleased); capacity, "
            "mass, CG, and breakout stability remain TBD under DI-ROC-001 (500 kg target)."
        ),
    ),
    AttachmentSpec(
        attachment_id="grapple",
        title="Concept root and brush grapple",
        bom_ref="SYS-ATT (unlisted concept attachment; coupler BOM-ATT-001)",
        interface_refs=("IF-MEC-003", "IF-MEC-004", "IF-HYD-001"),
        auxiliary_hydraulics_required=True,
        readiness="R0",
        status="declared_assumption",
        source_ref="hardware/ctl01/bom/ctl01-bom.csv",
        notes=(
            "R0 concept only: requires auxiliary hydraulic clamp circuit (DI-HYD-002 TBD), "
            "load-holding check valves, and irregular-load stability analysis."
        ),
    ),
    AttachmentSpec(
        attachment_id="mulcher_brush_cutter",
        title="Concept rotary brush cutter / light mulcher",
        bom_ref="SYS-ATT (unlisted concept attachment; coupler BOM-ATT-001)",
        interface_refs=("IF-MEC-003", "IF-MEC-004", "IF-HYD-001", "IF-THM-001"),
        auxiliary_hydraulics_required=True,
        readiness="R0",
        status="declared_assumption",
        source_ref="hardware/ctl01/bom/ctl01-bom.csv",
        notes=(
            "R0 concept only: high continuous power draw approaches the 10 kW hydraulic pump "
            "target (DI-HYD-001/DI-HYD-002 TBD) and requires debris-throw guarding (ROPS/FOPS TBD) "
            "plus cooling verification (DI-THM-001 TBD)."
        ),
    ),
    AttachmentSpec(
        attachment_id="pallet_forks",
        title="Concept pallet forks and material-handling frame",
        bom_ref="SYS-ATT (unlisted concept attachment; coupler BOM-ATT-001)",
        interface_refs=("IF-MEC-003", "IF-MEC-004", "IF-HYD-002", "IF-HYD-003"),
        auxiliary_hydraulics_required=False,
        readiness="R0",
        status="declared_assumption",
        source_ref="hardware/ctl01/bom/ctl01-bom.csv",
        notes=(
            "R0 concept only: bounded by the unvalidated 500 kg rated operating capacity target "
            "(DI-ROC-001); load-center stability and fork retention remain TBD."
        ),
    ),
    AttachmentSpec(
        attachment_id="trencher",
        title="Concept hydraulic utility and irrigation trencher",
        bom_ref="SYS-ATT (unlisted concept attachment; coupler BOM-ATT-001)",
        interface_refs=("IF-MEC-003", "IF-MEC-004", "IF-HYD-001", "IF-THM-001"),
        auxiliary_hydraulics_required=True,
        readiness="R0",
        status="declared_assumption",
        source_ref="hardware/ctl01/bom/ctl01-bom.csv",
        notes=(
            "R0 concept only: requires auxiliary hydraulic drive circuit (DI-HYD-002 TBD), "
            "creep-speed traction coordination, and official utility locates before any ground disturbance."
        ),
    ),
)

FARM_TASK_MAPPING_SPECS: tuple[FarmTaskMappingSpec, ...] = (
    FarmTaskMappingSpec(
        mapping_id="FARM-MAP-001",
        attachment_id="mulcher_brush_cutter",
        farm_task_id="palmetto_scrub_clearing",
        title="Palmetto scrub and woody understory clearing along field margins",
        skills=("earthmoving_bulk", "grading"),
        duty_hours_per_week=Decimal("4"),
        assumed_power_draw_kw=Decimal("11.5"),
        source_ref="examples/operations/synthetic-agriculture-support-tasks.json",
        notes=(
            "Synthetic R0 rural-Florida scrub-clearing duty assumption; requires unreleased "
            "auxiliary hydraulics, operator impact shielding, and thermal cooling review."
        ),
    ),
    FarmTaskMappingSpec(
        mapping_id="FARM-MAP-002",
        attachment_id="auger",
        farm_task_id="fence_post_holes",
        title="Perimeter and paddock fence-post hole boring in sandy coastal-plain soil",
        skills=("trenching",),
        duty_hours_per_week=Decimal("2.5"),
        assumed_power_draw_kw=Decimal("7.5"),
        source_ref="examples/operations/synthetic-agriculture-support-tasks.json",
        notes=(
            "Synthetic R0 rural-Florida post-hole boring assumption; official utility locates "
            "and auxiliary hydraulic flow/torque limits remain TBD."
        ),
    ),
    FarmTaskMappingSpec(
        mapping_id="FARM-MAP-003",
        attachment_id="trencher",
        farm_task_id="irrigation_trenching",
        title="Shallow agricultural irrigation manifold and drip-header trenching",
        skills=("trenching",),
        duty_hours_per_week=Decimal("3.5"),
        assumed_power_draw_kw=Decimal("10"),
        source_ref="examples/operations/synthetic-agriculture-support-tasks.json",
        notes=(
            "Synthetic R0 rural-Florida irrigation-trenching assumption; no agronomic claim, "
            "soil-stability assessment, or auxiliary hydraulic release."
        ),
    ),
    FarmTaskMappingSpec(
        mapping_id="FARM-MAP-004",
        attachment_id="bucket",
        farm_task_id="raised_bed_shaping",
        title="Raised-bed soil, compost, and mulch placement and rough shaping",
        skills=("earthmoving_bulk", "grading", "material_transport"),
        duty_hours_per_week=Decimal("3"),
        assumed_power_draw_kw=Decimal("6.5"),
        source_ref="examples/operations/synthetic-operating-handoff.json",
        notes=(
            "Synthetic R0 rural-Florida raised-bed earthwork assumption using BOM-ATT-002 "
            "concept bucket; no agronomic or physical suitability claimed."
        ),
    ),
    FarmTaskMappingSpec(
        mapping_id="FARM-MAP-005",
        attachment_id="pallet_forks",
        farm_task_id="raised_bed_shaping",
        title="Raised-bed bulk substrate, amendment, and irrigation pallet staging",
        skills=("lifting_heavy", "material_transport"),
        duty_hours_per_week=Decimal("2.5"),
        assumed_power_draw_kw=Decimal("4.8"),
        source_ref="examples/operations/synthetic-operating-handoff.json",
        notes=(
            "Synthetic R0 rural-Florida staging duty aligned with the 4.8 kW "
            "raised_bed_supply_staging assumption in synthetic-operating-handoff.json."
        ),
    ),
    FarmTaskMappingSpec(
        mapping_id="FARM-MAP-006",
        attachment_id="box_blade",
        farm_task_id="retention_pond_ditch_maintenance",
        title="Retention-pond berm, drainage swale, and ditch-bank finish grading",
        skills=("grading",),
        duty_hours_per_week=Decimal("3"),
        assumed_power_draw_kw=Decimal("7.5"),
        source_ref="examples/operations/synthetic-agriculture-support-tasks.json",
        notes=(
            "Synthetic R0 rural-Florida surface-drainage grading assumption; wetland/waterway "
            "setbacks and slope-stability limits remain unassessed human gates."
        ),
    ),
    FarmTaskMappingSpec(
        mapping_id="FARM-MAP-007",
        attachment_id="bucket",
        farm_task_id="retention_pond_ditch_maintenance",
        title="Retention-pond sediment cleanout and ditch spoil loading",
        skills=("earthmoving_bulk", "material_transport"),
        duty_hours_per_week=Decimal("2"),
        assumed_power_draw_kw=Decimal("7"),
        source_ref="examples/operations/synthetic-agriculture-support-tasks.json",
        notes=(
            "Synthetic R0 rural-Florida drainage-ditch spoil loading assumption using "
            "BOM-ATT-002 concept bucket; wet-soil bearing and buoyancy limits remain TBD."
        ),
    ),
    FarmTaskMappingSpec(
        mapping_id="FARM-MAP-008",
        attachment_id="grapple",
        farm_task_id="hurricane_debris_cleanup",
        title="Post-storm downed timber, palmetto frond, and yard debris clearing",
        skills=("lifting_heavy", "material_transport"),
        duty_hours_per_week=Decimal("3.5"),
        assumed_power_draw_kw=Decimal("6.2"),
        source_ref="examples/operations/synthetic-operating-handoff.json",
        notes=(
            "Synthetic R0 annualized storm-season debris-cleanup assumption; physical storm "
            "response, auxiliary hydraulics, and overhead-hazard protection remain TBD."
        ),
    ),
)

BUNKER_WBS_MAPPING_SPECS: tuple[BunkerWbsMappingSpec, ...] = (
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-001",
        attachment_id="bucket",
        wbs_id="BW-008",
        wbs_activity_category="excavation",
        skills=("earthmoving_bulk",),
        duty_hours_per_week=Decimal("4"),
        assumed_power_draw_kw=Decimal("8"),
        notes=(
            "Synthetic R0 auxiliary excavation trim/support envelope only: fleet-register.csv "
            "explicitly notes BF-001 cannot excavate BUNKER-01 alone (BF-002 missing); "
            "one-time construction energy remains strictly excluded and BG-002/003/005/006/007 UNRESOLVED."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-002",
        attachment_id="bucket",
        wbs_id="BW-009",
        wbs_activity_category="excavation",
        skills=("earthmoving_bulk", "material_transport"),
        duty_hours_per_week=Decimal("3"),
        assumed_power_draw_kw=Decimal("7"),
        notes=(
            "Synthetic R0 spoil stockpile loading and short-haul staging under BF-001 alongside "
            "missing hauler BF-003; BG-006 and BG-007 remain UNRESOLVED."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-003",
        attachment_id="trencher",
        wbs_id="BW-010",
        wbs_activity_category="excavation",
        skills=("trenching",),
        duty_hours_per_week=Decimal("3"),
        assumed_power_draw_kw=Decimal("9.5"),
        notes=(
            "Synthetic R0 perimeter drainage-trench assistance concept under specialist "
            "groundwork direction; auxiliary hydraulics TBD and BG-005/006/007 UNRESOLVED."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-004",
        attachment_id="box_blade",
        wbs_id="BW-010",
        wbs_activity_category="grading",
        skills=("grading",),
        duty_hours_per_week=Decimal("2.5"),
        assumed_power_draw_kw=Decimal("7.5"),
        notes=(
            "Synthetic R0 drainage subbase leveling and bedding-slope grading assistance "
            "under specialist groundwork supervision; BG-005/006/007 remain UNRESOLVED."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-005",
        attachment_id="bucket",
        wbs_id="BW-016",
        wbs_activity_category="backfill",
        skills=("earthmoving_bulk", "material_transport"),
        duty_hours_per_week=Decimal("3.5"),
        assumed_power_draw_kw=Decimal("7"),
        notes=(
            "Synthetic R0 controlled backfill lift placement under BF-001 prior to specialist "
            "compaction (BF-004 missing); BG-010 and BG-011 remain UNRESOLVED."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-006",
        attachment_id="box_blade",
        wbs_id="BW-016",
        wbs_activity_category="grading",
        skills=("grading",),
        duty_hours_per_week=Decimal("2.5"),
        assumed_power_draw_kw=Decimal("7.2"),
        notes=(
            "Synthetic R0 final soil-cover grading and surface-drainage restoration after "
            "backfill under specialist inspection; BG-010 and BG-011 remain UNRESOLVED."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-007",
        attachment_id="pallet_forks",
        wbs_id="BW-007",
        wbs_activity_category="site_staging",
        skills=("lifting_heavy", "material_transport"),
        duty_hours_per_week=Decimal("2"),
        assumed_power_draw_kw=Decimal("4.5"),
        notes=(
            "Synthetic R0 temporary barrier, conduit pallet, and exclusion-zone material staging "
            "listed under BF-001 in fleet-register.csv; BG-002/003/005/006/007 remain UNRESOLVED."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-008",
        attachment_id="auger",
        wbs_id="BW-007",
        wbs_activity_category="site_staging",
        skills=("trenching",),
        duty_hours_per_week=Decimal("1.5"),
        assumed_power_draw_kw=Decimal("7.5"),
        notes=(
            "Synthetic R0 temporary exclusion-zone perimeter post-hole concept support after "
            "official utility locates (BW-004); auxiliary hydraulics TBD."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-009",
        attachment_id="grapple",
        wbs_id="BW-007",
        wbs_activity_category="site_staging",
        skills=("lifting_heavy", "material_transport"),
        duty_hours_per_week=Decimal("1"),
        assumed_power_draw_kw=Decimal("6.2"),
        notes=(
            "Synthetic R0 laydown-pad brush and surface debris clearing concept support "
            "during site setup; auxiliary hydraulics TBD and BG-002..007 UNRESOLVED."
        ),
    ),
    BunkerWbsMappingSpec(
        mapping_id="BUNKER-MAP-010",
        attachment_id="mulcher_brush_cutter",
        wbs_id="BW-007",
        wbs_activity_category="site_staging",
        skills=("earthmoving_bulk", "grading"),
        duty_hours_per_week=Decimal("1"),
        assumed_power_draw_kw=Decimal("11.5"),
        notes=(
            "Synthetic R0 access-corridor vegetation clearing concept support during temporary "
            "site setup; auxiliary hydraulics and thermal envelope TBD."
        ),
    ),
)


def _load_and_verify_scenario_v3(scenario_path: Path) -> tuple[dict[str, Any], str]:
    try:
        scenario, scenario_sha = load_scenario(scenario_path)
    except (OSError, OperationsError) as exc:
        raise ConfigError(f"invalid settlement-003 scenario {scenario_path}: {exc}") from exc
    if scenario.get("schema") != SCENARIO_SCHEMA or scenario.get("scenario_id") != SCENARIO_ID:
        raise ConfigError(
            f"expected {SCENARIO_SCHEMA} / {SCENARIO_ID} at {scenario_path}"
        )
    reject_private_location_data(scenario, "settlement003Scenario")
    return scenario, scenario_sha


def _verify_unresolved_bunker_gates(
    root: Path,
    work_breakdown: Path | None = None,
    quality_gates: Path | None = None,
) -> tuple[Any, dict[str, Any]]:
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
            "BUNKER-01 human gates BG-001..BG-015 must all remain UNRESOLVED; refusing to emit settlement-003 outputs"
        )
    gate_summary = {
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
    return registers, gate_summary


def _load_and_verify_fab_schedule(fab_schedule_path: Path) -> tuple[dict[str, Any], str]:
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
    return doc, sha256_bytes(raw)


def build_implement_matrix(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = IMPLEMENT_MATRIX_GENERATED_BY,
) -> dict[str, Any]:
    """Build the canonical settlement-003 CTL-01 implement matrix document."""
    base = Path(root)
    scen_path = Path(scenario_path) if scenario_path is not None else (base / "examples/settlement-003/scenario.json")
    wb_path = Path(work_breakdown) if work_breakdown is not None else (base / "projects/bunker01/construction/work-breakdown.csv")
    qg_path = Path(quality_gates) if quality_gates is not None else (base / "projects/bunker01/construction/quality-gates.csv")

    scenario, scenario_sha = _load_and_verify_scenario_v3(scen_path)
    registers, gate_summary = _verify_unresolved_bunker_gates(base, wb_path, qg_path)
    wbs_by_id = {pkg.package_id: pkg for pkg in registers.packages}

    declared_sites = {s["site_id"] for s in scenario["sites"]}
    for required_site in EARTH_OPERATIONAL_SITES:
        if required_site not in declared_sites:
            raise ConfigError(f"required Earth site {required_site!r} missing from scenario")

    attachments = [
        {
            "attachment_id": spec.attachment_id,
            "auxiliary_hydraulics_required": spec.auxiliary_hydraulics_required,
            "bom_ref": spec.bom_ref,
            "interface_refs": list(spec.interface_refs),
            "notes": spec.notes,
            "readiness": spec.readiness,
            "source_ref": spec.source_ref,
            "status": spec.status,
            "title": spec.title,
        }
        for spec in sorted(ATTACHMENT_SPECS, key=lambda item: item.attachment_id)
    ]

    farm_task_mappings: list[dict[str, Any]] = []
    farm_hours_total = Decimal("0")
    farm_energy_total = Decimal("0")
    for spec in sorted(FARM_TASK_MAPPING_SPECS, key=lambda item: item.mapping_id):
        energy = spec.duty_hours_per_week * spec.assumed_power_draw_kw
        farm_hours_total += spec.duty_hours_per_week
        farm_energy_total += energy
        farm_task_mappings.append(
            {
                "assumed_power_draw_kw": fmt_decimal(spec.assumed_power_draw_kw),
                "attachment_id": spec.attachment_id,
                "duty_hours_per_week": fmt_decimal(spec.duty_hours_per_week),
                "farm_task_id": spec.farm_task_id,
                "mapping_id": spec.mapping_id,
                "modeled_energy_kwh_per_week": fmt_decimal(energy),
                "notes": spec.notes,
                "readiness": "R0",
                "safety_class": "S2_human_in_loop",
                "site_id": "earth-surface-rural-florida",
                "skills": sorted(spec.skills),
                "source_ref": spec.source_ref,
                "status": "declared_assumption",
                "title": spec.title,
            }
        )

    bunker_wbs_mappings: list[dict[str, Any]] = []
    bunker_hours_total = Decimal("0")
    bunker_energy_total = Decimal("0")
    for spec in sorted(BUNKER_WBS_MAPPING_SPECS, key=lambda item: item.mapping_id):
        if spec.wbs_id not in wbs_by_id:
            raise ConfigError(f"WBS ID {spec.wbs_id!r} not found in {wb_path}")
        pkg = wbs_by_id[spec.wbs_id]
        energy = spec.duty_hours_per_week * spec.assumed_power_draw_kw
        bunker_hours_total += spec.duty_hours_per_week
        bunker_energy_total += energy
        bunker_wbs_mappings.append(
            {
                "assumed_power_draw_kw": fmt_decimal(spec.assumed_power_draw_kw),
                "attachment_id": spec.attachment_id,
                "duty_hours_per_week": fmt_decimal(spec.duty_hours_per_week),
                "mapping_id": spec.mapping_id,
                "modeled_energy_kwh_per_week": fmt_decimal(energy),
                "notes": spec.notes,
                "readiness": "R0",
                "required_gate_ids": sorted(pkg.required_gate_ids),
                "safety_class": "S2_human_in_loop",
                "site_id": "earth-subsurface",
                "skills": sorted(spec.skills),
                "source_ref": "projects/bunker01/construction/work-breakdown.csv",
                "status": "declared_assumption",
                "wbs_activity_category": spec.wbs_activity_category,
                "wbs_duration_hours": fmt_decimal(pkg.duration_hours),
                "wbs_id": pkg.package_id,
                "wbs_name": pkg.name,
            }
        )

    if farm_hours_total != bunker_hours_total:
        raise ConfigError(
            "expected matching weekly equipment envelope across Earth sites "
            f"(farm={farm_hours_total}, bunker={bunker_hours_total})"
        )

    matrix: dict[str, Any] = {
        "agronomic_claim_allowed": False,
        "attachments": attachments,
        "bunker_human_gates": gate_summary,
        "bunker_wbs_mappings": bunker_wbs_mappings,
        "component_id": "BF-001",
        "constructionAuthorized": False,
        "constructionBlocked": True,
        "disclaimer": (
            "SIMULATION ONLY — AI-assisted personal hobby and learning CTL-01 concept implement "
            "matrix for settlement-003. All attachments, duty hours, and power draws are synthetic "
            "illustrative R0 declared assumptions; BG-001..015 remain UNRESOLVED, lifecycle gates "
            "G0-G7 remain not_met, sustainability remains not_assessed, and one-time BUNKER-01 "
            "construction energy is excluded. Moon/Mars earthmoving remains R0 exploratory only "
            "(not active capability sites). Owner review pending (not owner-supplied requirements)."
        ),
        "exploratory_offworld_note": (
            "Moon (moon-subsurface, 0.165 g vacuum) and Mars (mars-subsurface, 0.38 g thin CO2) "
            "CTL-01 earthmoving remains R0 exploratory only and is documented solely in "
            "docs/settlement-003.md; active construction_equipment capabilities are restricted to "
            "earth-subsurface and earth-surface-rural-florida."
        ),
        "fabricationRelease": False,
        "farm_task_mappings": farm_task_mappings,
        "generated_by": generated_by,
        "habitable": False,
        "lifecycle_gates_status": "G0-G7 not_met",
        "nonHabitable": True,
        "one_time_construction_energy_included": False,
        "physicalValidationPerformed": False,
        "physical_operation_authorized": False,
        "platform_id": "OCE-CTL-01",
        "project_id": "BUNKER-01",
        "readiness": "R0",
        "repo": REPO_NAME,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "schema": IMPLEMENT_MATRIX_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "simulation_only": True,
        "summary": {
            "attachment_count": len(attachments),
            "bunker_wbs_ids_cited": sorted({row["wbs_id"] for row in bunker_wbs_mappings}),
            "bunker_wbs_mapping_count": len(bunker_wbs_mappings),
            "derived_weekly_equipment_hours_per_site": {
                "earth-subsurface": fmt_decimal(bunker_hours_total),
                "earth-surface-rural-florida": fmt_decimal(farm_hours_total),
            },
            "farm_task_ids_covered": sorted({row["farm_task_id"] for row in farm_task_mappings}),
            "farm_task_mapping_count": len(farm_task_mappings),
            "total_bunker_wbs_duty_hours_per_week": fmt_decimal(bunker_hours_total),
            "total_bunker_wbs_energy_kwh_per_week": fmt_decimal(bunker_energy_total),
            "total_farm_duty_hours_per_week": fmt_decimal(farm_hours_total),
            "total_farm_energy_kwh_per_week": fmt_decimal(farm_energy_total),
        },
        "sustainability": "not_assessed",
        "synthetic": True,
        "zone_id": ZONE_ID,
    }

    errors = validate_implement_matrix(matrix, scenario, scenario_sha, repo_root=base)
    if errors:
        raise ConfigError("built invalid implement-matrix: " + "; ".join(errors))
    reject_private_location_data(matrix, "implementMatrix")
    return matrix


def validate_implement_matrix(
    obj: Any,
    scenario: dict[str, Any],
    scenario_sha256: str,
    *,
    repo_root: Path | None = None,
) -> list[str]:
    """Validate an open-construction-equipment/implement-matrix/1 object."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["implement-matrix root must be a JSON object"]
    if obj.get("schema") != IMPLEMENT_MATRIX_SCHEMA:
        errors.append(f"schema must be {IMPLEMENT_MATRIX_SCHEMA!r}")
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
    if (
        obj.get("simulation_only") is not True
        or obj.get("synthetic") is not True
        or obj.get("fabricationRelease") is not False
        or obj.get("constructionAuthorized") is not False
        or obj.get("constructionBlocked") is not True
        or obj.get("nonHabitable") is not True
        or obj.get("habitable") is not False
        or obj.get("physical_operation_authorized") is not False
        or obj.get("physicalValidationPerformed") is not False
        or obj.get("agronomic_claim_allowed") is not False
    ):
        errors.append("non-authorization/simulation-only/gate flags violated")

    gates = obj.get("bunker_human_gates")
    if (
        not isinstance(gates, dict)
        or gates.get("human_gates_total") != 15
        or gates.get("human_gates_resolved") != 0
        or gates.get("all_human_gates_unresolved") is not True
    ):
        errors.append("bunker_human_gates must record 15 unresolved BG gates")

    attachments = obj.get("attachments")
    if not isinstance(attachments, list):
        errors.append("attachments must be a list")
        attachment_ids: set[str] = set()
    else:
        attachment_ids = {item.get("attachment_id") for item in attachments if isinstance(item, dict)}
        if attachment_ids != set(CTL01_ATTACHMENTS):
            errors.append(
                f"attachments must cover exactly {list(CTL01_ATTACHMENTS)}, got {sorted(a for a in attachment_ids if a)}"
            )
        for idx, item in enumerate(attachments):
            if not isinstance(item, dict) or item.get("readiness") != "R0":
                errors.append(f"attachments[{idx}].readiness must be 'R0'")

    declared_skills = {s["skill_id"] for s in scenario.get("skills", [])}
    declared_sites = {s["site_id"] for s in scenario.get("sites", [])}

    farm_rows = obj.get("farm_task_mappings")
    seen_farm_tasks: set[str] = set()
    seen_farm_attachments: set[str] = set()
    if not isinstance(farm_rows, list) or not farm_rows:
        errors.append("farm_task_mappings must be a non-empty list")
    else:
        for idx, row in enumerate(farm_rows):
            prefix = f"farm_task_mappings[{idx}]"
            if not isinstance(row, dict):
                errors.append(f"{prefix} must be an object")
                continue
            if row.get("attachment_id") not in set(CTL01_ATTACHMENTS):
                errors.append(f"{prefix}.attachment_id invalid: {row.get('attachment_id')!r}")
            else:
                seen_farm_attachments.add(row["attachment_id"])
            if row.get("farm_task_id") not in set(RURAL_FLORIDA_FARM_TASKS):
                errors.append(f"{prefix}.farm_task_id invalid: {row.get('farm_task_id')!r}")
            else:
                seen_farm_tasks.add(row["farm_task_id"])
            if row.get("site_id") != "earth-surface-rural-florida" or row.get("site_id") not in declared_sites:
                errors.append(f"{prefix}.site_id must be 'earth-surface-rural-florida'")
            if row.get("readiness") != "R0":
                errors.append(f"{prefix}.readiness must be 'R0'")
            for field in ("duty_hours_per_week", "assumed_power_draw_kw", "modeled_energy_kwh_per_week"):
                try:
                    val = parse_nonneg_decimal_str(row.get(field))
                    if field in ("duty_hours_per_week", "assumed_power_draw_kw") and val <= 0:
                        errors.append(f"{prefix}.{field} must be positive")
                except ValueError as exc:
                    errors.append(f"{prefix}.{field}: {exc}")
            skills = row.get("skills")
            if not isinstance(skills, list) or not skills or not set(skills).issubset(declared_skills):
                errors.append(f"{prefix}.skills must be a non-empty subset of scenario skills")
            if repo_root is not None:
                src = row.get("source_ref")
                if not isinstance(src, str) or not (repo_root / src).exists():
                    errors.append(f"{prefix}.source_ref does not exist: {src!r}")

    if seen_farm_tasks != set(RURAL_FLORIDA_FARM_TASKS):
        errors.append(f"farm_task_mappings must cover all 6 farm tasks; missing {sorted(set(RURAL_FLORIDA_FARM_TASKS) - seen_farm_tasks)}")
    if seen_farm_attachments != set(CTL01_ATTACHMENTS):
        errors.append(f"farm_task_mappings must cover all 7 CTL-01 attachments; missing {sorted(set(CTL01_ATTACHMENTS) - seen_farm_attachments)}")

    bunker_rows = obj.get("bunker_wbs_mappings")
    seen_categories: set[str] = set()
    if not isinstance(bunker_rows, list) or not bunker_rows:
        errors.append("bunker_wbs_mappings must be a non-empty list")
    else:
        for idx, row in enumerate(bunker_rows):
            prefix = f"bunker_wbs_mappings[{idx}]"
            if not isinstance(row, dict):
                errors.append(f"{prefix} must be an object")
                continue
            if row.get("attachment_id") not in set(CTL01_ATTACHMENTS):
                errors.append(f"{prefix}.attachment_id invalid: {row.get('attachment_id')!r}")
            if row.get("site_id") != "earth-subsurface" or row.get("site_id") not in declared_sites:
                errors.append(f"{prefix}.site_id must be 'earth-subsurface'")
            if row.get("readiness") != "R0":
                errors.append(f"{prefix}.readiness must be 'R0'")
            cat = row.get("wbs_activity_category")
            if isinstance(cat, str):
                seen_categories.add(cat)
            for field in ("duty_hours_per_week", "assumed_power_draw_kw", "modeled_energy_kwh_per_week", "wbs_duration_hours"):
                try:
                    val = parse_nonneg_decimal_str(row.get(field))
                    if field in ("duty_hours_per_week", "assumed_power_draw_kw") and val <= 0:
                        errors.append(f"{prefix}.{field} must be positive")
                except ValueError as exc:
                    errors.append(f"{prefix}.{field}: {exc}")
            skills = row.get("skills")
            if not isinstance(skills, list) or not skills or not set(skills).issubset(declared_skills):
                errors.append(f"{prefix}.skills must be a non-empty subset of scenario skills")
            if repo_root is not None:
                src = row.get("source_ref")
                if not isinstance(src, str) or not (repo_root / src).exists():
                    errors.append(f"{prefix}.source_ref does not exist: {src!r}")

    if not REQUIRED_BUNKER_CATEGORIES.issubset(seen_categories):
        errors.append(
            f"bunker_wbs_mappings must cover {sorted(REQUIRED_BUNKER_CATEGORIES)}; missing {sorted(REQUIRED_BUNKER_CATEGORIES - seen_categories)}"
        )

    try:
        reject_private_location_data(obj, "implementMatrix")
    except ConfigError as exc:
        errors.append(str(exc))
    return errors


def _derive_fab_bay_capabilities(
    fab_schedule: dict[str, Any],
) -> tuple[list[dict[str, Any]], Decimal]:
    """Derive weekly fabrication_bay capabilities and WO-OCE-001 weekly hours from fab-schedule.json."""
    schedules = fab_schedule.get("site_schedules")
    if not isinstance(schedules, list):
        raise ConfigError("fab-schedule.json missing site_schedules list")

    by_site = {item["site_id"]: item for item in schedules if isinstance(item, dict) and "site_id" in item}
    active_sites = sorted(sid for sid, item in by_site.items() if item.get("active") is True)
    if tuple(active_sites) != EXPECTED_FAB_SCHEDULE_ACTIVE_SITES:
        raise ConfigError(
            f"unexpected active fabrication-bay sites in fab-schedule.json: {active_sites}"
        )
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

    # Derive weekly workshop hours = total_workshop_hours_per_day * 7 for every active site,
    # extending the Earth terrestrial 1.0 g enclosed workshop baseline to earth-surface-rural-florida.
    earth_weekly = Decimal(str(earth_sched["totals"]["total_workshop_hours_per_day"])) * Decimal(7)
    moon_weekly = Decimal(str(by_site["moon-subsurface"]["totals"]["total_workshop_hours_per_day"])) * Decimal(7)
    mars_weekly = Decimal(str(by_site["mars-subsurface"]["totals"]["total_workshop_hours_per_day"])) * Decimal(7)

    compact_sites = ("earth-underwater", "orbital-station", "sky-island")
    compact_hours = {
        Decimal(str(by_site[sid]["totals"]["total_workshop_hours_per_day"])) * Decimal(7)
        for sid in compact_sites
    }
    if len(compact_hours) != 1:
        raise ConfigError(f"expected uniform compact indoor bay hours across {compact_sites}, got {compact_hours}")
    compact_weekly = compact_hours.pop()

    fab_source_ref = "examples/settlement-002/fab-schedule.json"
    fab_caps = [
        {
            "capability_id": f"{REPO_NAME}:fabrication-bay-earth-terrestrial",
            "hours_per_week": fmt_decimal(earth_weekly),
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
            "hours_per_week": fmt_decimal(moon_weekly),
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
            "hours_per_week": fmt_decimal(mars_weekly),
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
            "hours_per_week": fmt_decimal(compact_weekly),
            "max_safety_class": "S2_human_in_loop",
            "performer_class": "fabrication_bay",
            "readiness": "R0",
            "site_ids": list(compact_sites),
            "skills": list(FABRICATION_BAY_SKILLS),
            "source_ref": fab_source_ref,
            "status": "derived",
        },
    ]
    return fab_caps, wo_oce_weekly_hours


def build_settlement_003_contribution(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    fab_schedule_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = OPERATIONS_CONTRIBUTION_GENERATED_BY,
    verify_repo_source_refs: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build canonical (implement_matrix, operations_contribution) for settlement-003."""
    base = Path(root)
    scen_path = Path(scenario_path) if scenario_path is not None else (base / "examples/settlement-003/scenario.json")
    fab_path = (
        Path(fab_schedule_path)
        if fab_schedule_path is not None
        else (base / "examples/settlement-002/fab-schedule.json")
    )

    scenario, scenario_sha = _load_and_verify_scenario_v3(scen_path)
    implement_matrix = build_implement_matrix(
        base,
        scenario_path=scen_path,
        work_breakdown=work_breakdown,
        quality_gates=quality_gates,
    )
    fab_schedule, _ = _load_and_verify_fab_schedule(fab_path)
    fab_capabilities, wo_oce_weekly_hours = _derive_fab_bay_capabilities(fab_schedule)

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
                "open-construction-equipment (zone fabrication-yard). All OCE-CTL-01 "
                "construction_equipment capacities, fabrication_bay hours derived from "
                "settlement-002/fab-schedule.json, and maintenance tasks are synthetic "
                "and illustrative (all hardware R0 concept only). BG-001..015 remain "
                "UNRESOLVED, lifecycle gates G0-G7 remain not_met, sustainability "
                "remains not_assessed, and deep-space-ship remains exploratory_deferred. "
                "Moon/Mars CTL-01 earthmoving remains R0 exploratory only in "
                "docs/settlement-003.md and is excluded from active construction_equipment "
                "capability sites. No physical, habitation, agronomic, fabrication, or "
                "construction readiness is claimed."
            ),
            "tasks": tasks,
            "capabilities": capabilities,
            "longevity_links": [],
            "longevity_note": (
                "open-construction-equipment models conceptual earthmoving equipment "
                "(OCE-CTL-01 / BF-001), blocked BUNKER-01 work-breakdown support, and "
                "fabrication/maintenance bay schedules rather than biological aging "
                "hallmarks directly; longevity evidence and modeling links are authored "
                "in the bio-lab, gene-editing-evidence, medical-research, "
                "neonatal-support-research, and training-center repositories."
            ),
            "gates": [
                "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
                "Lifecycle gates G0-G7 remain not_met (human_signoff_present=false, fabricationRelease=false, physical_operation_authorized=false, physicalValidationPerformed=false).",
                "All hardware platforms, CTL-01 attachments, and fabrication-bay models remain R0 concept only; no physical, habitation, agronomic, fabrication, or construction readiness is claimed.",
                "Sustainability remains not_assessed across all 9 settlement-003 sites.",
                "Integrated deep-space-ship remains exploratory_deferred pending the five physical ledgers in examples/spaceship-concept-boundary.json; Moon and Mars CTL-01 earthmoving remains R0 exploratory only (docs/settlement-003.md), not active construction_equipment capability sites.",
                "One-time BUNKER-01 construction energy (246 kWh modeled subtotal; 14 work packages and BF-006 remain null/UNKNOWN) is strictly excluded from recurring weekly operations.",
                "Owner review of synthetic settlement-003 implement matrix and operations contribution pending (AI-assisted personal hobby and learning prototype; not owner-supplied requirements).",
            ],
            "dependencies": [
                {
                    "on_repo": "aerial-workload-study",
                    "reason": "BUNKER-01 work-package dependency graph verification (compare-bunker-schedule) and corridor survey coordination.",
                },
                {
                    "on_repo": "follow-me-drone-agent",
                    "reason": "Yard and rural-Florida field-site aerial spot inspection and fabrication-bay drone airframe/mount spare work orders (WO-DRN-001, WO-DRN-002).",
                },
                {
                    "on_repo": "habitat-resource-sandbox",
                    "reason": "Settlement-003 operations scenario contract, multi-site electrical bus and crew capacity ledgers, and life-support fabrication-bay work orders (WO-LS-001, WO-LS-002).",
                },
                {
                    "on_repo": "humanoid-robotics",
                    "reason": "Supervised humanoid-concept material handoff interfaces (RI-015, RI-019, RI-020) and fabrication-bay wear-part work orders (WO-ROB-001, WO-ROB-002).",
                },
                {
                    "on_repo": "rural-florida-agriculture",
                    "reason": "Rural Florida surface farm field-site (earth-surface-rural-florida) implement-matrix task alignment (scrub clearing, post holes, irrigation trenching, raised beds, pond/ditch maintenance, storm debris) and irrigation-fixture fabrication (WO-FRM-001).",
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
        raise ConfigError("built invalid settlement-003 contribution: " + "; ".join(errors))
    reject_private_location_data(contribution, "settlement003Contribution")
    return implement_matrix, contribution


def write_implement_matrix(matrix: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF implement-matrix/1 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(matrix)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_operations_contribution(contribution: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF operations-contribution/1 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(contribution)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_implement_matrix_outputs(matrix: dict[str, Any], output_dir: str | Path) -> Path:
    """Write canonical result.json into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    _check_safe_output_path(result_path)
    result_path.write_bytes(canonical_json_bytes(matrix))
    return result_path


def write_settlement_003_outputs(
    implement_matrix: dict[str, Any],
    contribution: dict[str, Any],
    output_dir: str | Path,
) -> tuple[Path, Path]:
    """Write canonical result.json (operations-contribution/1) and implement-matrix.json into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    matrix_path = destination / "implement-matrix.json"
    for path in (result_path, matrix_path):
        _check_safe_output_path(path)
    result_path.write_bytes(canonical_json_bytes(contribution))
    matrix_path.write_bytes(canonical_json_bytes(implement_matrix))
    return result_path, matrix_path


__all__ = [
    "ATTACHMENT_SPECS",
    "BUNKER_WBS_MAPPING_SPECS",
    "CONSTRUCTION_EQUIPMENT_SKILLS",
    "CTL01_ATTACHMENTS",
    "EARTH_OPERATIONAL_SITES",
    "EXPECTED_FAB_SCHEDULE_ACTIVE_SITES",
    "FABRICATION_BAY_SKILLS",
    "FARM_TASK_MAPPING_SPECS",
    "IMPLEMENT_MATRIX_GENERATED_BY",
    "IMPLEMENT_MATRIX_SCHEMA",
    "OPERATIONS_CONTRIBUTION_GENERATED_BY",
    "PINNED_SCENARIO_V3_BYTES",
    "PINNED_SCENARIO_V3_SHA256",
    "PINNED_VENDORED_VALIDATOR_SHA256",
    "REQUIRED_BUNKER_CATEGORIES",
    "RURAL_FLORIDA_FARM_TASKS",
    "build_implement_matrix",
    "build_settlement_003_contribution",
    "canonical_json",
    "canonical_json_bytes",
    "validate_implement_matrix",
    "write_implement_matrix",
    "write_implement_matrix_outputs",
    "write_operations_contribution",
    "write_settlement_003_outputs",
]

# SPDX-License-Identifier: Apache-2.0
"""Synthetic settlement-007 Phase 4.2 13-week workshop campaign energy/thermal & honest 2-tier BOM rollup.

AI-assisted personal hobby and learning module extending ``open-construction-equipment``'s
multi-site ``fabrication_bay`` schedules (``examples/settlement-002/fab-schedule.json``),
conceptual CTL-01 implement matrix (``examples/settlement-003/implement-matrix.json``),
and compact ``deep-space-ship`` zero-g workshop allowance (``14 h/wk``, ``R0``
``declared_assumption``, NO ``machining_welding`` or earthmoving) directly against the frozen
``settlement-007`` Phase-3 Hub allocation outputs vendored under ``examples/settlement-007/hub/``:

- **Programmatic Hub Phase-3 anchor & least-displacement invariant:** parses
  ``examples/settlement-007/hub/task-assignments.csv``, ``site-summary.csv``,
  ``counterfactual-cap-inc.csv``, and ``energy-thermal-overlay.csv`` (pinned SHA-256
  ``678f5dede32d74d11b3657ab1a2d6b23b3c1a293dd4cb9f2c118bfefeaa8ade3``) alongside the pinned
  read-only digest of Hub ``allocation.json``
  (``976fc241f35805bfacd279aae05e3f08320effa78396085ef3cec16edd633e7f``), confirming
  ``80.652354 h/wk`` allocated to ``fabrication_bay`` across all 9 sites and all 4 counterfactual
  ``CAP-INC`` scenarios under ``prefer_non_humanoid_stationary_first`` with **0
  ``fabrication_bay -> humanoid`` displacement** and **0 crew hours lost** vs legacy ``standard``.
- **Deterministic 13-week (``P1-P2`` pre-campaign + ``W1..W11`` campaign) energy, thermal
  rejection, & ``+8%`` habitat HVAC/power coupling rollup:** tracks week-by-week and cumulative
  electricity (``kWh``), first-law waste heat (``kWh_th = kWh_e``), and ``+8%`` thermal-rejection
  electrical coupling (``0.08 kWh_e/kWh_th`` on enclosed habitats; ``0`` applied + ``+8%``
  enclosed-bay reference on ambient-ventilated rural Florida) across all 9 sites for both
  **pooled ``BAY-FAB-01``** and **dedicated work-order slots** dispatch modes, proving exact
  13-week cumulative energy conservation between dispatch modes and quantifying the workshop
  campaign share of each enclosed site's 13-week Hub coupled habitat bus demand.
- **Honest 2-tier BOM with zero invented masses:**
  - **Tier 1 (Quantified ``R2`` ``follow-me-drone-agent`` CAD parts):** exact PLA/PETG
    PrusaSlicer ``R2`` mass estimates, ``+20%`` scrap/purge allowance (``waste_high_factor = 1.2``),
    standard ``1 kg`` spool counts, and ``settlement-007`` ``tag_enclosure`` lid-lip thickness
    trade bounds (``1.20 mm`` baseline ``13.33 g`` -> ``1.30 mm`` ``+0.041405 g`` -> ``1.35 mm``
    ``+0.062014 g`` -> ``1.40 mm`` ``+0.082562 g``; ``r3_printed=false``, ``measured=false``,
    ``auto_applied=false``, ``cad_file_modified=false``). Unmodeled ``R0`` drone
    ``bom/catalog.json`` placeholders are kept strictly outside Tier-1 ``R2`` totals.
  - **Tier 2 (Unprinted ``R0`` ``CAP-INC`` concept parts):** all 10 active parts across
    ``CAP-INC-01/02/03/05`` explicitly record ``part_mass_kg: null``,
    ``mass_status: "unquantified_r0_concept_only"``, ``print_authorized: false``, and
    ``sterile_fluid_path: false`` — never inventing fake gram estimates for ``R0`` concepts and
    never blending Tier 1 and Tier 2 into a combined mass (``combined_tier1_plus_tier2_mass_kg: null``).

Standing boundaries: strictly ``R0``, ``physical_fabrication_completed: false``,
``synthetic_illustrative_only: true``, ``BG-001..015 UNRESOLVED``, ``G0-G7 not_met``,
``sustainability: not_assessed``, ``simulation_only: true``, ``fabricationRelease: false``,
``constructionAuthorized: false``, ``constructionBlocked: true``, ``nonHabitable: true``,
``physical_flight_ready: false``, and ``habitability_assessed: false``.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
import sys
from typing import Any

from .bunker import gate_evidence_ledger_export, load_bunker_registers
from .cap_inc_fab_plan_v2 import (
    ACTIVE_CAP_INC_IDS,
    ACTIVE_CAP_INC_PRIORITY_META,
    ACTIVE_CAP_INC_SPECS,
    DRONE_BASELINE_FLIGHT_HOURS_PER_WEEK,
    DRONE_BOM_SPARE_SPECS,
    DRONE_CAD_COMMISSIONING_ORDER,
    DRONE_CAD_PART_ROLES,
    DRONE_CAD_REPLENISHMENT_CYCLES_WEEKS,
    DRONE_SITE_FLIGHT_HOURS_PER_WEEK,
    DRONE_WASTE_HIGH_FACTOR,
    PINNED_DRONE_PHASE25C_COMMIT,
    PINNED_DRONE_SPARES_COUPLING_V2_BYTES,
    PINNED_DRONE_SPARES_COUPLING_V2_SHA256,
    PINNED_HUMANOID_ROADMAP_BYTES,
    PINNED_HUMANOID_ROADMAP_SHA256,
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
    _load_and_verify_deep_space_workshop_source,
    _load_and_verify_fab_schedule,
    _load_and_verify_implement_matrix,
)
from .settlement_007 import (
    PINNED_SCENARIO_V7_BYTES,
    PINNED_SCENARIO_V7_SHA256,
    _load_and_verify_scenario_v7,
)
from .settlement_007_contract import (
    ContractError,
    PRIMARY_TIE_BREAK_MODE,
    SCENARIO_ID,
    canonical_json,
    canonical_json_bytes,
    fmt_decimal,
    load_strict_json,
    parse_nonneg_decimal_str,
    sha256_bytes,
)
from .workshop_gantt_v1 import (
    DEEP_SPACE_DECLARED_DAILY_SLOTS,
    FLORIDA_STORM_WINDOW_START_MINUTE,
    GANTT_FABRICATION_WEEK_COUNT,
    GANTT_FABRICATION_WEEK_IDS,
    GANTT_PRE_BUILD_WEEK_IDS,
    THERMAL_REJECTION_ELECTRICAL_COUPLING,
    _applicable_cap_inc_parts_for_site,
    _build_dedicated_slot_gantt,
    _build_pooled_bay_fab_01_gantt,
    _build_pre_build_phase_gantt,
    _build_site_daily_power_and_thermal_profile,
    _parse_phase3_s6_counterfactual_cap_inc,
    _parse_phase3_s6_site_summary,
    _parse_phase3_s6_task_assignments,
)

WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA = (
    "open-construction-equipment/workshop-campaign-energy-and-bom-rollup/1"
)
WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA_VERSION = "1.0.0"

CAMPAIGN_PRE_BUILD_WEEK_IDS: tuple[str, ...] = GANTT_PRE_BUILD_WEEK_IDS
CAMPAIGN_ACTIVE_WEEK_IDS: tuple[str, ...] = GANTT_FABRICATION_WEEK_IDS
CAMPAIGN_ALL_WEEK_IDS: tuple[str, ...] = CAMPAIGN_PRE_BUILD_WEEK_IDS + CAMPAIGN_ACTIVE_WEEK_IDS
CAMPAIGN_TOTAL_WEEKS = len(CAMPAIGN_ALL_WEEK_IDS)  # 13 weeks (P1-P2 + W1..W11)
CAMPAIGN_TOTAL_DAYS = CAMPAIGN_TOTAL_WEEKS * 7     # 91 days

STANDARD_FILAMENT_SPOOL_GRAMS = Decimal("1000")
STANDARD_FILAMENT_SPOOL_KG = Decimal("1")
TIER1_SCRAP_PURGE_FRACTION = DRONE_WASTE_HIGH_FACTOR - Decimal("1")  # 0.20 (+20%)
TIER2_MASS_STATUS = "unquantified_r0_concept_only"

# Frozen Phase-3 Hub settlement-007 allocation inputs (vendored under examples/settlement-007/hub/).
PINNED_PHASE3_S7_TASK_ASSIGNMENTS_BYTES = 76029
PINNED_PHASE3_S7_TASK_ASSIGNMENTS_SHA256 = (
    "5fa9b9a2e5742fa30bb544210781dc1e2b7f69f85fa29c2963b8ca28fedc3b74"
)
PINNED_PHASE3_S7_SITE_SUMMARY_BYTES = 2203
PINNED_PHASE3_S7_SITE_SUMMARY_SHA256 = (
    "1b05b34a101a60f4ce982014cd9f19d3675774213e8256dca9b7b25a39923a34"
)
PINNED_PHASE3_S7_COUNTERFACTUAL_BYTES = 11704
PINNED_PHASE3_S7_COUNTERFACTUAL_SHA256 = (
    "bc39b6f51908caf6dbcbe7c8473b204e8fa582f126d1e1a22d8274f9923d794f"
)
PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_BYTES = 7085
PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256 = (
    "678f5dede32d74d11b3657ab1a2d6b23b3c1a293dd4cb9f2c118bfefeaa8ade3"
)
# Pinned read-only Hub settlement-007 allocation.json reference digest.
PINNED_PHASE3_S7_ALLOCATION_JSON_BYTES = 1728183
PINNED_PHASE3_S7_ALLOCATION_JSON_SHA256 = (
    "976fc241f35805bfacd279aae05e3f08320effa78396085ef3cec16edd633e7f"
)

# Frozen Phase-2 OCE settlement-007 operations contribution pin (must remain untouched).
PINNED_OPERATIONS_CONTRIBUTION_V7_BYTES = 12745
PINNED_OPERATIONS_CONTRIBUTION_V7_SHA256 = (
    "5bcb5791207367aaf151ea15a8ef72f1a685d26785a655018c4363a63f0821d9"
)

# Read-only pinned follow-me-drone-agent settlement-007 SPC/lip-trade & R2 readiness artifacts.
PINNED_DRONE_S7_SPC_LIP_TRADE_BYTES = 437141
PINNED_DRONE_S7_SPC_LIP_TRADE_SHA256 = (
    "7e3c591198a2129f7ab61553abcf9dc34d2f08fc310c6ef0395b30575b533c12"
)
PINNED_DRONE_READINESS_BYTES = 17884
PINNED_DRONE_READINESS_SHA256 = (
    "a2236f6a29098979b5ff26821ad4c0e4786116e09ecec57a19e41122d44460de"
)

WORKSHOP_CAMPAIGN_BOM_V1_GENERATED_BY = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment workshop-campaign-bom-v1 "
    "--scenario examples/settlement-007/scenario.json "
    "--task-assignments examples/settlement-007/hub/task-assignments.csv "
    "--site-summary examples/settlement-007/hub/site-summary.csv "
    "--counterfactual-cap-inc examples/settlement-007/hub/counterfactual-cap-inc.csv "
    "--energy-thermal-overlay examples/settlement-007/hub/energy-thermal-overlay.csv "
    "--out examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json"
)

REQUIRED_OVERLAY_COLUMNS: tuple[str, ...] = (
    "site_id",
    "tier",
    "settlement_002_elec_supply_kwh_d",
    "settlement_002_elec_demand_kwh_d",
    "settlement_002_elec_net_kwh_d",
    "pruned_retired_elec_demand_kwh_d",
    "adjusted_14_repo_elec_demand_kwh_d",
    "adjusted_14_repo_elec_net_kwh_d",
    "bus_coupled_demand_kwh_d",
    "bus_coupled_deficit_kwh_d",
    "bus_thermal_overhead_kwh_d",
    "oce_workshop_ref_kwh_d",
    "florida_solar_baseline_kwh_d",
    "florida_solar_wet_kwh_d",
    "florida_solar_dry_kwh_d",
    "florida_curtailed_baseline_kwh_d",
    "florida_curtailed_wet_kwh_d",
    "florida_curtailed_dry_kwh_d",
    "florida_compound_midday_base_kwh_d",
    "florida_compound_midday_plus1_kwh_d",
    "transient_cycle_hours",
    "transient_pure_pv_li_ion_mass_kg",
    "transient_hybrid_25kwe_li_ion_mass_kg",
    "transient_fission_48h_failover_li_ion_mass_kg",
    "deep_space_primary_heat_kw_14_repo",
    "deep_space_aug_heat_kw_14_repo",
    "overlay_note",
)


@dataclass(frozen=True)
class DroneR2PartMeta:
    part_id: str
    volume_cm3: Decimal
    solid_stl_pla_grams: Decimal
    solid_stl_petg_grams: Decimal
    filament_cm3: Decimal
    filament_mm: Decimal
    scad_sha256: str
    stl_sha256: str
    catalog_item: str | None
    catalog_discrepancy_flagged: bool
    catalog_placeholder_grams: Decimal | None
    catalog_placeholder_material: str | None
    material_card_note: str


# Verbatim from follow-me-drone-agent/fabrication/readiness.json (SHA-256 a2236f6a...)
# and examples/settlement-007/r3-spc-batch-and-lip-trade.json (SHA-256 7e3c5911...).
DRONE_R2_PART_METADATA: dict[str, DroneR2PartMeta] = {
    "flex_test_bars": DroneR2PartMeta(
        part_id="flex_test_bars",
        volume_cm3=Decimal("9.588"),
        solid_stl_pla_grams=Decimal("11.89"),
        solid_stl_petg_grams=Decimal("12.18"),
        filament_cm3=Decimal("6.03"),
        filament_mm=Decimal("2506.1"),
        scad_sha256="7687e7e3262a73f9314b8707810903777396333f7b90eaf517cb49dc83b9ad0d",
        stl_sha256="c9cbdb95c0eeb719cfd6abc4756fd218c79b6f83fd01156ef194bd992463bacf",
        catalog_item=None,
        catalog_discrepancy_flagged=False,
        catalog_placeholder_grams=None,
        catalog_placeholder_material=None,
        material_card_note="PLA assumed for R2 slicer estimate (print card: material under test PLA/PETG).",
    ),
    "fit_gauge": DroneR2PartMeta(
        part_id="fit_gauge",
        volume_cm3=Decimal("5.101"),
        solid_stl_pla_grams=Decimal("6.32"),
        solid_stl_petg_grams=Decimal("6.48"),
        filament_cm3=Decimal("3.78"),
        filament_mm=Decimal("1569.9"),
        scad_sha256="4cacf053a02d3b079136b3c267937d1bff68a382a86e683be97028c6d626e8c0",
        stl_sha256="c81c511d3ebb17b4563d18b48067d7ec4a03f6a8828685d34c791d7b9e65a8bd",
        catalog_item=None,
        catalog_discrepancy_flagged=False,
        catalog_placeholder_grams=None,
        catalog_placeholder_material=None,
        material_card_note="PLA assumed default for R2 slicer estimate.",
    ),
    "thrust_stand": DroneR2PartMeta(
        part_id="thrust_stand",
        volume_cm3=Decimal("44.388"),
        solid_stl_pla_grams=Decimal("55.04"),
        solid_stl_petg_grams=Decimal("56.37"),
        filament_cm3=Decimal("28.47"),
        filament_mm=Decimal("11837.9"),
        scad_sha256="57b8d50468865c255da7916beb7450f2cdaea20ea25a86e116eedb99ff333308",
        stl_sha256="7304828227c37f8365d184caed91302514cde4304d3fbbee269461d108f5bf6e",
        catalog_item="thrust_stand_make",
        catalog_discrepancy_flagged=True,
        catalog_placeholder_grams=Decimal("80"),
        catalog_placeholder_material="PLA",
        material_card_note=(
            "PETG per print card (36.16 g R2 PrusaSlicer); bom/catalog.json placeholder (80 g PLA) "
            "exceeds 100% solid STL mass (55.04 g PLA) and is flagged rather than used."
        ),
    ),
    "tag_enclosure": DroneR2PartMeta(
        part_id="tag_enclosure",
        volume_cm3=Decimal("11.618"),
        solid_stl_pla_grams=Decimal("14.40632"),
        solid_stl_petg_grams=Decimal("14.75486"),
        filament_cm3=Decimal("10.75"),
        filament_mm=Decimal("4470.3"),
        scad_sha256="4e073a72b590c674a8c2659fd853aeb2c37f49c7b7a69fb66f9c6144e5788db3",
        stl_sha256="6b4f57f0275de77821f9242389122a079da64b9586a33144435b83424a9ce8e6",
        catalog_item="tag_enclosure_printed",
        catalog_discrepancy_flagged=True,
        catalog_placeholder_grams=Decimal("25"),
        catalog_placeholder_material="PLA",
        material_card_note=(
            "PLA indoors (13.33 g R2 baseline at 1.20 mm lid lip), PETG outdoors note on print card; "
            "bom/catalog.json placeholder (25 g PLA) exceeds 100% solid STL mass (14.40632 g PLA)."
        ),
    ),
}


@dataclass(frozen=True)
class TagEnclosureLipBound:
    case_id: str
    lid_lip_thickness_mm: Decimal
    extrusion_width_mm: Decimal
    pla_mass_delta_grams: Decimal
    projected_r2_pla_grams: Decimal
    projected_solid_stl_pla_grams: Decimal
    inner_cavity_mm: tuple[str, str]
    requires_scad_edit: bool
    clears_3_perimeter_advisory: bool
    note: str


# Verbatim bounds from follow-me-drone-agent/examples/settlement-007/r3-spc-batch-and-lip-trade.json.
TAG_ENCLOSURE_LIP_TRADE_BOUNDS: tuple[TagEnclosureLipBound, ...] = (
    TagEnclosureLipBound(
        case_id="baseline_1p20mm_0p40w",
        lid_lip_thickness_mm=Decimal("1.2"),
        extrusion_width_mm=Decimal("0.4"),
        pla_mass_delta_grams=Decimal("0"),
        projected_r2_pla_grams=Decimal("13.33"),
        projected_solid_stl_pla_grams=Decimal("14.40632"),
        inner_cavity_mm=("44", "29"),
        requires_scad_edit=False,
        clears_3_perimeter_advisory=True,
        note="Unmodified cad/tag_enclosure.scad (1.20 mm lip): clears 3x0.40 mm but triggers advisory at 0.45 mm width.",
    ),
    TagEnclosureLipBound(
        case_id="min_clearing_1p30mm_0p42w",
        lid_lip_thickness_mm=Decimal("1.3"),
        extrusion_width_mm=Decimal("0.42"),
        pla_mass_delta_grams=Decimal("0.041405"),
        projected_r2_pla_grams=Decimal("13.371405"),
        projected_solid_stl_pla_grams=Decimal("14.447725"),
        inner_cavity_mm=("43.8", "28.8"),
        requires_scad_edit=True,
        clears_3_perimeter_advisory=True,
        note="Minimum lip clearing 3x0.42 mm extrusion width (+0.041405 g PLA/part; auto_applied=false).",
    ),
    TagEnclosureLipBound(
        case_id="min_clearing_1p35mm_0p45w",
        lid_lip_thickness_mm=Decimal("1.35"),
        extrusion_width_mm=Decimal("0.45"),
        pla_mass_delta_grams=Decimal("0.062014"),
        projected_r2_pla_grams=Decimal("13.392014"),
        projected_solid_stl_pla_grams=Decimal("14.468334"),
        inner_cavity_mm=("43.7", "28.7"),
        requires_scad_edit=True,
        clears_3_perimeter_advisory=True,
        note="Minimum lip clearing assumed generic-fdm-220-0.4mm profile (3x0.45 mm = 1.35 mm; +0.062014 g PLA/part; auto_applied=false).",
    ),
    TagEnclosureLipBound(
        case_id="upper_bound_1p40mm_0p45w",
        lid_lip_thickness_mm=Decimal("1.4"),
        extrusion_width_mm=Decimal("0.45"),
        pla_mass_delta_grams=Decimal("0.082562"),
        projected_r2_pla_grams=Decimal("13.412562"),
        projected_solid_stl_pla_grams=Decimal("14.488882"),
        inner_cavity_mm=("43.6", "28.6"),
        requires_scad_edit=True,
        clears_3_perimeter_advisory=True,
        note="Upper trade-table lip bound (1.40 mm across 0.40/0.42/0.45 mm widths; +0.082562 g PLA/part; 0.993758 g below baseline solid ceiling; auto_applied=false).",
    ),
)


def _ceil_int(value: Decimal) -> int:
    if value <= 0:
        return 0
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _quantize_6dp(value: Decimal) -> Decimal:
    return Decimal(fmt_decimal(value))


def _optional_decimal(raw: str) -> Decimal | None:
    stripped = raw.strip()
    if not stripped:
        return None
    try:
        val = Decimal(stripped)
    except Exception as exc:
        raise ConfigError(f"invalid decimal {raw!r} in energy-thermal-overlay.csv") from exc
    if not val.is_finite():
        raise ConfigError(f"non-finite decimal {raw!r} in energy-thermal-overlay.csv")
    return val


def _verify_unresolved_bunker_gates_v7_bom(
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
            "refusing to emit settlement-007 workshop-campaign-energy-and-bom-rollup"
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


def _parse_phase3_s7_energy_thermal_overlay(
    csv_path: Path,
    declared_sites: set[str],
) -> tuple[dict[str, dict[str, Any]], dict[str, Any], str, int]:
    """Parse vendored settlement-007 Phase-3 energy-thermal-overlay.csv directly."""
    try:
        raw = csv_path.read_bytes()
    except OSError as exc:
        raise ConfigError(f"failed to read Phase-3 energy-thermal-overlay CSV {csv_path}: {exc}") from exc
    csv_sha = sha256_bytes(raw)
    csv_bytes = len(raw)

    try:
        text = raw.decode("utf-8")
        reader = csv.DictReader(text.splitlines(), strict=True)
        fieldnames = tuple(reader.fieldnames or ())
        missing_cols = [col for col in REQUIRED_OVERLAY_COLUMNS if col not in fieldnames]
        if missing_cols:
            raise ConfigError(
                f"energy-thermal-overlay.csv missing required columns: {', '.join(missing_cols)}"
            )
        rows = list(reader)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ConfigError(f"failed to parse energy-thermal-overlay CSV {csv_path}: {exc}") from exc

    by_site: dict[str, dict[str, Any]] = {}
    portfolio_row: dict[str, Any] | None = None

    for row in rows:
        sid = row["site_id"]
        if sid == "PORTFOLIO_TOTAL":
            portfolio_row = dict(row)
            continue
        if sid not in declared_sites:
            raise ConfigError(f"undeclared site_id {sid!r} in energy-thermal-overlay.csv")
        if sid in by_site:
            raise ConfigError(f"duplicate site_id {sid!r} in energy-thermal-overlay.csv")

        adj_14 = _optional_decimal(row["adjusted_14_repo_elec_demand_kwh_d"])
        coupled_d = _optional_decimal(row["bus_coupled_demand_kwh_d"])
        thermal_ovh_d = _optional_decimal(row["bus_thermal_overhead_kwh_d"])
        if adj_14 is not None and coupled_d is not None and thermal_ovh_d is not None:
            expected_ovh = _quantize_6dp(adj_14 * THERMAL_REJECTION_ELECTRICAL_COUPLING)
            if abs(thermal_ovh_d - expected_ovh) > Decimal("0.000002"):
                raise ConfigError(
                    f"energy-thermal-overlay.csv +8% overhead mismatch on {sid}: "
                    f"got {thermal_ovh_d}, expected ~{expected_ovh}"
                )
            if abs((adj_14 + thermal_ovh_d) - coupled_d) > Decimal("0.000002"):
                raise ConfigError(
                    f"energy-thermal-overlay.csv coupled bus closure mismatch on {sid}: "
                    f"{adj_14} + {thermal_ovh_d} != {coupled_d}"
                )

        by_site[sid] = {
            "adjusted_14_repo_elec_demand_kwh_d": adj_14,
            "adjusted_14_repo_elec_net_kwh_d": _optional_decimal(row["adjusted_14_repo_elec_net_kwh_d"]),
            "bus_coupled_deficit_kwh_d": _optional_decimal(row["bus_coupled_deficit_kwh_d"]),
            "bus_coupled_demand_kwh_d": coupled_d,
            "bus_primary_generation_architecture": row.get("bus_primary_generation_architecture", "").strip() or None,
            "bus_thermal_overhead_kwh_d": thermal_ovh_d,
            "deep_space_aug_heat_kw_14_repo": _optional_decimal(row["deep_space_aug_heat_kw_14_repo"]),
            "deep_space_primary_heat_kw_14_repo": _optional_decimal(row["deep_space_primary_heat_kw_14_repo"]),
            "florida_compound_midday_base_kwh_d": _optional_decimal(row["florida_compound_midday_base_kwh_d"]),
            "florida_compound_midday_plus1_kwh_d": _optional_decimal(row["florida_compound_midday_plus1_kwh_d"]),
            "florida_curtailed_baseline_kwh_d": _optional_decimal(row["florida_curtailed_baseline_kwh_d"]),
            "florida_curtailed_dry_kwh_d": _optional_decimal(row["florida_curtailed_dry_kwh_d"]),
            "florida_curtailed_wet_kwh_d": _optional_decimal(row["florida_curtailed_wet_kwh_d"]),
            "florida_solar_baseline_kwh_d": _optional_decimal(row["florida_solar_baseline_kwh_d"]),
            "florida_solar_dry_kwh_d": _optional_decimal(row["florida_solar_dry_kwh_d"]),
            "florida_solar_wet_kwh_d": _optional_decimal(row["florida_solar_wet_kwh_d"]),
            "oce_workshop_ref_kwh_d": _optional_decimal(row["oce_workshop_ref_kwh_d"]),
            "overlay_note": row["overlay_note"],
            "settlement_002_elec_supply_kwh_d": _optional_decimal(row["settlement_002_elec_supply_kwh_d"]),
            "tier": row["tier"],
            "transient_cycle_hours": int(row["transient_cycle_hours"]) if row["transient_cycle_hours"].strip() else None,
            "transient_fission_48h_failover_li_ion_mass_kg": _optional_decimal(
                row["transient_fission_48h_failover_li_ion_mass_kg"]
            ),
            "transient_hybrid_25kwe_li_ion_mass_kg": _optional_decimal(
                row["transient_hybrid_25kwe_li_ion_mass_kg"]
            ),
            "transient_pure_pv_li_ion_mass_kg": _optional_decimal(row["transient_pure_pv_li_ion_mass_kg"]),
        }

    missing_sites = sorted(declared_sites - set(by_site))
    if missing_sites:
        raise ConfigError(f"energy-thermal-overlay.csv missing sites: {', '.join(missing_sites)}")
    if portfolio_row is None:
        raise ConfigError("energy-thermal-overlay.csv missing PORTFOLIO_TOTAL row")

    portfolio_meta = {
        "charging_saved_vs_legacy_std_baseline_kwh_wk": portfolio_row["charging_saved_vs_legacy_std_baseline_kwh_wk"],
        "charging_saved_vs_legacy_std_full_kwh_wk": portfolio_row["charging_saved_vs_legacy_std_full_kwh_wk"],
        "charging_saved_vs_legacy_std_targeted_kwh_wk": portfolio_row["charging_saved_vs_legacy_std_targeted_kwh_wk"],
        "pocket_pal_alloc_kwh_wk_baseline": portfolio_row["pocket_pal_alloc_kwh_wk_baseline"],
        "pocket_pal_alloc_kwh_wk_full": portfolio_row["pocket_pal_alloc_kwh_wk_full"],
        "pocket_pal_alloc_kwh_wk_same_fleet": portfolio_row["pocket_pal_alloc_kwh_wk_same_fleet"],
        "pocket_pal_alloc_kwh_wk_targeted": portfolio_row["pocket_pal_alloc_kwh_wk_targeted"],
        "row_count": len(rows),
    }
    return by_site, portfolio_meta, csv_sha, csv_bytes


def _extract_exact_station_power_ratios(
    site_id: str,
    fab_schedule_by_site: dict[str, dict[str, Any]],
) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Return exact rational (fab_hours_d, fab_kwh_d, maint_hours_d, maint_kwh_d) for a site."""
    if site_id == "deep-space-ship":
        fab_h = sum((s["duration_hours"] for s in DEEP_SPACE_DECLARED_DAILY_SLOTS if s["station_id"] == "BAY-FAB-01"), Decimal("0"))
        fab_e = sum((s["electricity_kwh"] for s in DEEP_SPACE_DECLARED_DAILY_SLOTS if s["station_id"] == "BAY-FAB-01"), Decimal("0"))
        mnt_h = sum((s["duration_hours"] for s in DEEP_SPACE_DECLARED_DAILY_SLOTS if s["station_id"] != "BAY-FAB-01"), Decimal("0"))
        mnt_e = sum((s["electricity_kwh"] for s in DEEP_SPACE_DECLARED_DAILY_SLOTS if s["station_id"] != "BAY-FAB-01"), Decimal("0"))
        return fab_h, fab_e, mnt_h, mnt_e
    if site_id == "satellite-platform":
        zero = Decimal("0")
        return zero, zero, zero, zero
    source_site = "earth-subsurface" if site_id == "earth-surface-rural-florida" else site_id
    slots = fab_schedule_by_site[source_site]["scheduled_slots"]
    fab_h = sum((Decimal(str(s["duration_hours"])) for s in slots if s["station_id"] == "BAY-FAB-01"), Decimal("0"))
    fab_e = sum((Decimal(str(s["electricity_kwh"])) for s in slots if s["station_id"] == "BAY-FAB-01"), Decimal("0"))
    mnt_h = sum((Decimal(str(s["duration_hours"])) for s in slots if s["station_id"] != "BAY-FAB-01"), Decimal("0"))
    mnt_e = sum((Decimal(str(s["electricity_kwh"])) for s in slots if s["station_id"] != "BAY-FAB-01"), Decimal("0"))
    return fab_h, fab_e, mnt_h, mnt_e


def _build_13_week_mode_trajectory(
    *,
    mode_name: str,
    pre_build_weeks: list[dict[str, Any]],
    active_gantt_weeks: list[dict[str, Any]],
    recurring_drone_weekly: Decimal,
    recurring_non_drone_add_weekly: Decimal,
    recurring_maint_weekly: Decimal,
    fab_h_d: Decimal,
    fab_e_d: Decimal,
    mnt_h_d: Decimal,
    mnt_e_d: Decimal,
    applied_coupling_factor: Decimal,
) -> dict[str, Any]:
    """Build deterministic 13-week (P1-P2 + W1..W11) cumulative energy/thermal/+8% trajectory."""

    def _fab_kwh(hours: Decimal) -> Decimal:
        return (hours * fab_e_d / fab_h_d) if fab_h_d > 0 else Decimal("0")

    def _mnt_kwh(hours: Decimal) -> Decimal:
        return (hours * mnt_e_d / mnt_h_d) if mnt_h_d > 0 else Decimal("0")

    rows: list[dict[str, Any]] = []
    cum_pre_kit_h = Decimal("0")
    cum_rec_drone_h = Decimal("0")
    cum_rec_non_drone_h = Decimal("0")
    cum_cap_inc_h = Decimal("0")
    cum_maint_h = Decimal("0")

    peak_weekly_elec = Decimal("0")
    peak_weekly_coupled = Decimal("0")
    peak_week_ids: list[str] = []

    week_inputs: list[tuple[int, str, str, Decimal, Decimal, Decimal, Decimal, Decimal]] = []
    for idx, pw in enumerate(pre_build_weeks, start=1):
        kit_h = parse_nonneg_decimal_str(pw["drone_commissioning_kit_hours"])
        week_inputs.append(
            (
                idx,
                pw["week_id"],
                "pre_campaign_commissioning",
                kit_h,
                Decimal("0"),  # mutually exclusive with W1..W11 recurring drone spares
                recurring_non_drone_add_weekly,
                Decimal("0"),
                recurring_maint_weekly,
            )
        )
    for idx, gw in enumerate(active_gantt_weeks, start=len(pre_build_weeks) + 1):
        cap_inc_h = parse_nonneg_decimal_str(gw["one_time_cap_inc_hours"])
        week_inputs.append(
            (
                idx,
                gw["week_id"],
                "campaign_operations_and_cap_inc",
                Decimal("0"),
                recurring_drone_weekly,
                recurring_non_drone_add_weekly,
                cap_inc_h,
                recurring_maint_weekly,
            )
        )

    for (
        campaign_week_index,
        week_id,
        phase,
        kit_h,
        rec_drone_h,
        rec_non_drone_h,
        cap_inc_h,
        maint_h,
    ) in week_inputs:
        bay_fab_h = kit_h + rec_drone_h + rec_non_drone_h + cap_inc_h
        total_h = bay_fab_h + maint_h

        wk_fab_e = _fab_kwh(bay_fab_h)
        wk_mnt_e = _mnt_kwh(maint_h)
        wk_elec_exact = wk_fab_e + wk_mnt_e
        wk_elec_q = _quantize_6dp(wk_elec_exact)
        wk_ovh_q = _quantize_6dp(wk_elec_exact * applied_coupling_factor)
        wk_cpl_q = wk_elec_q + wk_ovh_q
        wk_ref_8pct_q = _quantize_6dp(wk_elec_exact * THERMAL_REJECTION_ELECTRICAL_COUPLING)

        cum_pre_kit_h += kit_h
        cum_rec_drone_h += rec_drone_h
        cum_rec_non_drone_h += rec_non_drone_h
        cum_cap_inc_h += cap_inc_h
        cum_maint_h += maint_h

        cum_fab_h = cum_pre_kit_h + cum_rec_drone_h + cum_rec_non_drone_h + cum_cap_inc_h
        cum_elec_exact = _fab_kwh(cum_fab_h) + _mnt_kwh(cum_maint_h)
        cum_elec_q = _quantize_6dp(cum_elec_exact)
        cum_ovh_q = _quantize_6dp(cum_elec_exact * applied_coupling_factor)
        cum_cpl_q = cum_elec_q + cum_ovh_q

        if wk_elec_q > peak_weekly_elec:
            peak_weekly_elec = wk_elec_q
            peak_weekly_coupled = wk_cpl_q
            peak_week_ids = [week_id]
        elif wk_elec_q == peak_weekly_elec and wk_elec_q > 0:
            peak_week_ids.append(week_id)

        rows.append(
            {
                "bay_fab_01_hours": fmt_decimal(bay_fab_h),
                "bay_maint_01_hours": fmt_decimal(maint_h),
                "campaign_week_index": campaign_week_index,
                "coupled_electrical_kwh": fmt_decimal(wk_cpl_q),
                "cumulative_coupled_electrical_kwh": fmt_decimal(cum_cpl_q),
                "cumulative_electricity_kwh": fmt_decimal(cum_elec_q),
                "cumulative_thermal_coupling_overhead_kwh": fmt_decimal(cum_ovh_q),
                "cumulative_thermal_rejection_kwh_th": fmt_decimal(cum_elec_q),
                "electricity_kwh": fmt_decimal(wk_elec_q),
                "enclosed_bay_reference_8pct_coupling_kwh": fmt_decimal(wk_ref_8pct_q),
                "one_time_cap_inc_hours": fmt_decimal(cap_inc_h),
                "phase": phase,
                "pre_ops_drone_kit_hours": fmt_decimal(kit_h),
                "recurring_drone_spares_hours": fmt_decimal(rec_drone_h),
                "recurring_non_drone_additive_hours": fmt_decimal(rec_non_drone_h),
                "thermal_coupling_overhead_kwh": fmt_decimal(wk_ovh_q),
                "thermal_rejection_kwh_th": fmt_decimal(wk_elec_q),
                "total_workshop_hours": fmt_decimal(total_h),
                "week_id": week_id,
            }
        )

    tot_fab_h = cum_pre_kit_h + cum_rec_drone_h + cum_rec_non_drone_h + cum_cap_inc_h
    tot_h = tot_fab_h + cum_maint_h

    tot_pre_kit_e = _quantize_6dp(_fab_kwh(cum_pre_kit_h))
    tot_rec_drone_e = _quantize_6dp(_fab_kwh(cum_rec_drone_h))
    tot_rec_non_drone_e = _quantize_6dp(_fab_kwh(cum_rec_non_drone_h))
    tot_cap_inc_e = _quantize_6dp(_fab_kwh(cum_cap_inc_h))
    tot_maint_e = _quantize_6dp(_mnt_kwh(cum_maint_h))

    tot_elec_exact = _fab_kwh(tot_fab_h) + _mnt_kwh(cum_maint_h)
    tot_elec_q = _quantize_6dp(tot_elec_exact)
    tot_ovh_q = _quantize_6dp(tot_elec_exact * applied_coupling_factor)
    tot_cpl_q = tot_elec_q + tot_ovh_q
    tot_ref_8pct_q = _quantize_6dp(tot_elec_exact * THERMAL_REJECTION_ELECTRICAL_COUPLING)
    tot_ref_cpl_q = tot_elec_q + tot_ref_8pct_q

    return {
        "cumulative_13_week_totals": {
            "bay_fab_01_hours": fmt_decimal(tot_fab_h),
            "bay_maint_01_hours": fmt_decimal(cum_maint_h),
            "coupled_electrical_kwh": fmt_decimal(tot_cpl_q),
            "electricity_kwh": fmt_decimal(tot_elec_q),
            "enclosed_bay_reference_8pct_coupling_kwh": fmt_decimal(tot_ref_8pct_q),
            "enclosed_bay_reference_coupled_kwh": fmt_decimal(tot_ref_cpl_q),
            "mean_91d_coupled_power_kw": fmt_decimal(tot_cpl_q / Decimal(CAMPAIGN_TOTAL_DAYS * 24)),
            "mean_91d_electrical_power_kw": fmt_decimal(tot_elec_q / Decimal(CAMPAIGN_TOTAL_DAYS * 24)),
            "one_time_cap_inc_electricity_kwh": fmt_decimal(tot_cap_inc_e),
            "one_time_cap_inc_hours": fmt_decimal(cum_cap_inc_h),
            "peak_weekly_coupled_electrical_kwh": fmt_decimal(peak_weekly_coupled),
            "peak_weekly_electricity_kwh": fmt_decimal(peak_weekly_elec),
            "peak_weekly_week_ids": peak_week_ids,
            "pre_ops_drone_kit_electricity_kwh": fmt_decimal(tot_pre_kit_e),
            "pre_ops_drone_kit_hours": fmt_decimal(cum_pre_kit_h),
            "recurring_drone_spares_electricity_kwh": fmt_decimal(tot_rec_drone_e),
            "recurring_drone_spares_hours": fmt_decimal(cum_rec_drone_h),
            "recurring_machine_maintenance_electricity_kwh": fmt_decimal(tot_maint_e),
            "recurring_non_drone_additive_electricity_kwh": fmt_decimal(tot_rec_non_drone_e),
            "recurring_non_drone_additive_hours": fmt_decimal(cum_rec_non_drone_h),
            "thermal_coupling_overhead_kwh": fmt_decimal(tot_ovh_q),
            "thermal_rejection_kwh_th": fmt_decimal(tot_elec_q),
            "total_workshop_hours": fmt_decimal(tot_h),
        },
        "dispatch_mode": mode_name,
        "weeks": rows,
    }


def _build_tier1_drone_r2_bom(declared_sites: set[str]) -> dict[str, Any]:
    """Build Tier-1 quantified R2 follow-me-drone-agent filament & spool BOM over 13 weeks."""
    ordered_parts = sorted(
        DRONE_PRINTABLE_PART_SPECS,
        key=lambda item: DRONE_CAD_COMMISSIONING_ORDER[item.part_id],
    )
    active_weeks = Decimal(GANTT_FABRICATION_WEEK_COUNT)  # 11 weeks W1..W11

    part_rows: list[dict[str, Any]] = []
    kit_pla_g = Decimal("0")
    kit_petg_g = Decimal("0")
    w11_pla_g = Decimal("0")
    w11_petg_g = Decimal("0")

    for spec in ordered_parts:
        meta = DRONE_R2_PART_METADATA[spec.part_id]
        cycle_w = Decimal(DRONE_CAD_REPLENISHMENT_CYCLES_WEEKS[spec.part_id])
        nom_g = spec.estimated_grams
        scrap_g = nom_g * TIER1_SCRAP_PURGE_FRACTION
        gross_g = nom_g * DRONE_WASTE_HIGH_FACTOR

        w11_equiv_prints = active_weeks / cycle_w
        w11_nom_g = nom_g * w11_equiv_prints
        w11_gross_g = w11_nom_g * DRONE_WASTE_HIGH_FACTOR

        tot_13wk_equiv_prints = Decimal("1") + w11_equiv_prints
        tot_13wk_nom_g = nom_g + w11_nom_g
        tot_13wk_scrap_g = tot_13wk_nom_g * TIER1_SCRAP_PURGE_FRACTION
        tot_13wk_gross_g = tot_13wk_nom_g * DRONE_WASTE_HIGH_FACTOR

        # Discrete whole prints across P1-P2 (1 kit) + floor(11 / cycle_w) replenishment prints.
        discrete_w11_prints = int(GANTT_FABRICATION_WEEK_COUNT // DRONE_CAD_REPLENISHMENT_CYCLES_WEEKS[spec.part_id])
        discrete_13wk_prints = 1 + discrete_w11_prints
        discrete_13wk_nom_g = nom_g * Decimal(discrete_13wk_prints)
        discrete_13wk_gross_g = discrete_13wk_nom_g * DRONE_WASTE_HIGH_FACTOR

        if spec.material == "PLA":
            kit_pla_g += nom_g
            w11_pla_g += w11_nom_g
        elif spec.material == "PETG":
            kit_petg_g += nom_g
            w11_petg_g += w11_nom_g
        else:
            raise ConfigError(f"unexpected drone R2 material {spec.material!r} for {spec.part_id}")

        part_rows.append(
            {
                "bom_tier": "tier_1_quantified_r2_drone_cad",
                "campaign_13wk_amortized_envelope_per_atmospheric_site": {
                    "gross_with_20pct_scrap_purge_grams": fmt_decimal(tot_13wk_gross_g),
                    "gross_with_20pct_scrap_purge_kg": fmt_decimal(tot_13wk_gross_g / Decimal("1000")),
                    "nominal_grams": fmt_decimal(tot_13wk_nom_g),
                    "nominal_kg": fmt_decimal(tot_13wk_nom_g / Decimal("1000")),
                    "p1_p2_commissioning_kit_prints": 1,
                    "scrap_purge_allowance_grams": fmt_decimal(tot_13wk_scrap_g),
                    "total_print_equivalents_13wk": fmt_decimal(tot_13wk_equiv_prints),
                    "w1_w11_amortized_print_equivalents": fmt_decimal(w11_equiv_prints),
                    "w1_w11_nominal_grams": fmt_decimal(w11_nom_g),
                    "w1_w11_with_scrap_grams": fmt_decimal(w11_gross_g),
                },
                "campaign_13wk_discrete_whole_prints_per_atmospheric_site": {
                    "discrete_prints_total": discrete_13wk_prints,
                    "gross_with_20pct_scrap_purge_grams": fmt_decimal(discrete_13wk_gross_g),
                    "nominal_grams": fmt_decimal(discrete_13wk_nom_g),
                    "p1_p2_kit_prints": 1,
                    "w1_w11_whole_replenishment_prints": discrete_w11_prints,
                },
                "catalog_discrepancy_flagged": meta.catalog_discrepancy_flagged,
                "catalog_item": meta.catalog_item,
                "catalog_placeholder_grams": (
                    fmt_decimal(meta.catalog_placeholder_grams) if meta.catalog_placeholder_grams is not None else None
                ),
                "catalog_placeholder_material": meta.catalog_placeholder_material,
                "commissioning_order": DRONE_CAD_COMMISSIONING_ORDER[spec.part_id],
                "file": spec.file,
                "is_flight_part": False,
                "mass_status": "r2_slicer_estimate_unprinted",
                "material_card_note": meta.material_card_note,
                "material_slicer_assumed": spec.material,
                "measured": False,
                "oce_slot_category": "drone_airframe_and_mount_spares",
                "oce_work_order_id": "WO-DRN-001",
                "part_id": spec.part_id,
                "part_role": DRONE_CAD_PART_ROLES[spec.part_id],
                "per_print_r2_slicer": {
                    "estimated_seconds": spec.estimated_seconds,
                    "filament_cm3": fmt_decimal(meta.filament_cm3),
                    "filament_mm": fmt_decimal(meta.filament_mm),
                    "gross_with_20pct_scrap_purge_grams": fmt_decimal(gross_g),
                    "nominal_grams": fmt_decimal(nom_g),
                    "nominal_kg": fmt_decimal(nom_g / Decimal("1000")),
                    "scrap_purge_allowance_grams": fmt_decimal(scrap_g),
                    "solid_stl_petg_ceiling_grams": fmt_decimal(meta.solid_stl_petg_grams),
                    "solid_stl_pla_ceiling_grams": fmt_decimal(meta.solid_stl_pla_grams),
                    "stl_volume_cm3": fmt_decimal(meta.volume_cm3),
                },
                "print_authorized": False,
                "r3_printed": False,
                "r4_tested": False,
                "r5_released": False,
                "readiness": "R2",
                "replenishment_cycle_weeks": DRONE_CAD_REPLENISHMENT_CYCLES_WEEKS[spec.part_id],
                "scad_sha256": meta.scad_sha256,
                "source_ref": "follow-me-drone-agent:fabrication/readiness.json",
                "status": spec.status,
                "sterile_fluid_path": False,
                "stl_sha256": meta.stl_sha256,
                "title": spec.title,
            }
        )

    tot_13wk_pla_g = kit_pla_g + w11_pla_g
    tot_13wk_petg_g = kit_petg_g + w11_petg_g
    tot_13wk_all_g = tot_13wk_pla_g + tot_13wk_petg_g
    tot_13wk_pla_scrap_g = tot_13wk_pla_g * TIER1_SCRAP_PURGE_FRACTION
    tot_13wk_petg_scrap_g = tot_13wk_petg_g * TIER1_SCRAP_PURGE_FRACTION
    tot_13wk_pla_gross_g = tot_13wk_pla_g * DRONE_WASTE_HIGH_FACTOR
    tot_13wk_petg_gross_g = tot_13wk_petg_g * DRONE_WASTE_HIGH_FACTOR
    tot_13wk_all_gross_g = tot_13wk_pla_gross_g + tot_13wk_petg_gross_g

    # Settlement-007 tag_enclosure lip-trade sensitivity on 13-week campaign totals (2.375 prints/site).
    tag_13wk_prints = Decimal("1") + (active_weeks / Decimal(DRONE_CAD_REPLENISHMENT_CYCLES_WEEKS["tag_enclosure"]))
    lip_trade_rows: list[dict[str, Any]] = []
    for bound in TAG_ENCLOSURE_LIP_TRADE_BOUNDS:
        delta_13wk_nom = bound.pla_mass_delta_grams * tag_13wk_prints
        delta_13wk_gross = delta_13wk_nom * DRONE_WASTE_HIGH_FACTOR
        case_pla_nom = tot_13wk_pla_g + delta_13wk_nom
        case_pla_gross = case_pla_nom * DRONE_WASTE_HIGH_FACTOR
        case_all_nom = case_pla_nom + tot_13wk_petg_g
        case_all_gross = case_pla_gross + tot_13wk_petg_gross_g
        lip_trade_rows.append(
            {
                "auto_applied": False,
                "cad_file_modified": False,
                "campaign_13wk_pla_gross_grams_per_site": fmt_decimal(case_pla_gross),
                "campaign_13wk_pla_nominal_grams_per_site": fmt_decimal(case_pla_nom),
                "campaign_13wk_tag_enclosure_delta_gross_grams": fmt_decimal(delta_13wk_gross),
                "campaign_13wk_tag_enclosure_delta_nominal_grams": fmt_decimal(delta_13wk_nom),
                "campaign_13wk_total_r2_gross_grams_per_site": fmt_decimal(case_all_gross),
                "campaign_13wk_total_r2_nominal_grams_per_site": fmt_decimal(case_all_nom),
                "case_id": bound.case_id,
                "clears_3_perimeter_advisory": bound.clears_3_perimeter_advisory,
                "extrusion_width_mm": fmt_decimal(bound.extrusion_width_mm),
                "inner_cavity_mm": list(bound.inner_cavity_mm),
                "lid_lip_thickness_mm": fmt_decimal(bound.lid_lip_thickness_mm),
                "note": bound.note,
                "per_print_pla_mass_delta_grams": fmt_decimal(bound.pla_mass_delta_grams),
                "per_print_projected_r2_pla_grams": fmt_decimal(bound.projected_r2_pla_grams),
                "per_print_projected_solid_stl_pla_grams": fmt_decimal(bound.projected_solid_stl_pla_grams),
                "r3_printed": False,
                "requires_scad_edit": bound.requires_scad_edit,
                "stock_1kg_spools_pla_per_site": _ceil_int(case_pla_gross / STANDARD_FILAMENT_SPOOL_GRAMS),
                "stock_1kg_spools_petg_per_site": _ceil_int(tot_13wk_petg_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS),
            }
        )

    # Per-site 13-week Tier-1 R2 filament & spool breakdown across all 9 sites.
    per_site_tier1: list[dict[str, Any]] = []
    atm_3site_env_pla_gross = Decimal("0")
    atm_3site_env_petg_gross = Decimal("0")
    atm_3site_duty_pla_gross = Decimal("0")
    atm_3site_duty_petg_gross = Decimal("0")
    atm_3site_env_pla_nom = Decimal("0")
    atm_3site_env_petg_nom = Decimal("0")
    atm_3site_duty_pla_nom = Decimal("0")
    atm_3site_duty_petg_nom = Decimal("0")

    upper_lip_bound = TAG_ENCLOSURE_LIP_TRADE_BOUNDS[-1]  # 1.40 mm upper trade bound (+0.082562 g/print)
    for sid in sorted(declared_sites):
        if sid in ATMOSPHERIC_DRONE_SITES:
            flight_h = DRONE_SITE_FLIGHT_HOURS_PER_WEEK[sid]
            duty_scale = flight_h / DRONE_BASELINE_FLIGHT_HOURS_PER_WEEK
            duty_pla_nom = kit_pla_g + (w11_pla_g * duty_scale)
            duty_petg_nom = kit_petg_g + (w11_petg_g * duty_scale)
            duty_pla_gross = duty_pla_nom * DRONE_WASTE_HIGH_FACTOR
            duty_petg_gross = duty_petg_nom * DRONE_WASTE_HIGH_FACTOR

            env_pla_spools_frac = tot_13wk_pla_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS
            env_petg_spools_frac = tot_13wk_petg_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS
            pla_spools_int = _ceil_int(env_pla_spools_frac)
            petg_spools_int = _ceil_int(env_petg_spools_frac)

            upper_delta_13 = upper_lip_bound.pla_mass_delta_grams * tag_13wk_prints
            upper_pla_gross = (tot_13wk_pla_g + upper_delta_13) * DRONE_WASTE_HIGH_FACTOR
            upper_tot_gross = upper_pla_gross + tot_13wk_petg_gross_g

            atm_3site_env_pla_nom += tot_13wk_pla_g
            atm_3site_env_petg_nom += tot_13wk_petg_g
            atm_3site_env_pla_gross += tot_13wk_pla_gross_g
            atm_3site_env_petg_gross += tot_13wk_petg_gross_g
            atm_3site_duty_pla_nom += duty_pla_nom
            atm_3site_duty_petg_nom += duty_petg_nom
            atm_3site_duty_pla_gross += duty_pla_gross
            atm_3site_duty_petg_gross += duty_petg_gross

            per_site_tier1.append(
                {
                    "active_atmospheric_drone_site": True,
                    "duty_scale_vs_earth_subsurface": fmt_decimal(duty_scale),
                    "duty_scaled_13wk_petg_gross_grams": fmt_decimal(duty_petg_gross),
                    "duty_scaled_13wk_petg_nominal_grams": fmt_decimal(duty_petg_nom),
                    "duty_scaled_13wk_pla_gross_grams": fmt_decimal(duty_pla_gross),
                    "duty_scaled_13wk_pla_nominal_grams": fmt_decimal(duty_pla_nom),
                    "duty_scaled_13wk_total_gross_grams": fmt_decimal(duty_pla_gross + duty_petg_gross),
                    "duty_scaled_13wk_total_nominal_grams": fmt_decimal(duty_pla_nom + duty_petg_nom),
                    "envelope_13wk_petg_gross_grams": fmt_decimal(tot_13wk_petg_gross_g),
                    "envelope_13wk_petg_nominal_grams": fmt_decimal(tot_13wk_petg_g),
                    "envelope_13wk_petg_scrap_purge_grams": fmt_decimal(tot_13wk_petg_scrap_g),
                    "envelope_13wk_pla_gross_grams": fmt_decimal(tot_13wk_pla_gross_g),
                    "envelope_13wk_pla_nominal_grams": fmt_decimal(tot_13wk_pla_g),
                    "envelope_13wk_pla_scrap_purge_grams": fmt_decimal(tot_13wk_pla_scrap_g),
                    "envelope_13wk_total_gross_grams": fmt_decimal(tot_13wk_all_gross_g),
                    "envelope_13wk_total_gross_kg": fmt_decimal(tot_13wk_all_gross_g / Decimal("1000")),
                    "envelope_13wk_total_nominal_grams": fmt_decimal(tot_13wk_all_g),
                    "envelope_13wk_total_nominal_kg": fmt_decimal(tot_13wk_all_g / Decimal("1000")),
                    "envelope_13wk_upper_1p40mm_lip_total_gross_grams": fmt_decimal(upper_tot_gross),
                    "fractional_1kg_spools_petg_with_scrap": fmt_decimal(env_petg_spools_frac),
                    "fractional_1kg_spools_pla_with_scrap": fmt_decimal(env_pla_spools_frac),
                    "integer_1kg_spools_to_stock_petg": petg_spools_int,
                    "integer_1kg_spools_to_stock_pla": pla_spools_int,
                    "integer_1kg_spools_to_stock_total": pla_spools_int + petg_spools_int,
                    "r3_printed": False,
                    "site_id": sid,
                }
            )
        else:
            per_site_tier1.append(
                {
                    "active_atmospheric_drone_site": False,
                    "duty_scale_vs_earth_subsurface": "0",
                    "duty_scaled_13wk_petg_gross_grams": "0",
                    "duty_scaled_13wk_petg_nominal_grams": "0",
                    "duty_scaled_13wk_pla_gross_grams": "0",
                    "duty_scaled_13wk_pla_nominal_grams": "0",
                    "duty_scaled_13wk_total_gross_grams": "0",
                    "duty_scaled_13wk_total_nominal_grams": "0",
                    "envelope_13wk_petg_gross_grams": "0",
                    "envelope_13wk_petg_nominal_grams": "0",
                    "envelope_13wk_petg_scrap_purge_grams": "0",
                    "envelope_13wk_pla_gross_grams": "0",
                    "envelope_13wk_pla_nominal_grams": "0",
                    "envelope_13wk_pla_scrap_purge_grams": "0",
                    "envelope_13wk_total_gross_grams": "0",
                    "envelope_13wk_total_gross_kg": "0",
                    "envelope_13wk_total_nominal_grams": "0",
                    "envelope_13wk_total_nominal_kg": "0",
                    "envelope_13wk_upper_1p40mm_lip_total_gross_grams": "0",
                    "fractional_1kg_spools_petg_with_scrap": "0",
                    "fractional_1kg_spools_pla_with_scrap": "0",
                    "integer_1kg_spools_to_stock_petg": 0,
                    "integer_1kg_spools_to_stock_pla": 0,
                    "integer_1kg_spools_to_stock_total": 0,
                    "r3_printed": False,
                    "site_id": sid,
                }
            )

    # Disclose unmodeled R0 drone bom/catalog.json placeholders separately (strictly excluded from Tier 1).
    unmodeled_r0_drone_bom: list[dict[str, Any]] = []
    unmodeled_w11_pla_gross = Decimal("0")
    unmodeled_w11_petg_gross = Decimal("0")
    for bspec in DRONE_BOM_SPARE_SPECS:
        mat = "PETG" if bspec.material_input_key == "petg_per_kg" else "PLA"
        w11_nom = bspec.nominal_grams * active_weeks / Decimal(bspec.replenishment_cycle_weeks)
        w11_gross = w11_nom * DRONE_WASTE_HIGH_FACTOR
        if mat == "PLA":
            unmodeled_w11_pla_gross += w11_gross
        else:
            unmodeled_w11_petg_gross += w11_gross
        unmodeled_r0_drone_bom.append(
            {
                "cad_modeled": False,
                "catalog_placeholder_grams_per_job": fmt_decimal(bspec.nominal_grams),
                "excluded_from_tier1_reason": (
                    "No OpenSCAD source, STL mesh, or R2 PrusaSlicer run exists; catalog mass is an "
                    "unverified R0 placeholder excluded from Tier-1 quantified R2 totals."
                ),
                "included_in_tier1_quantified_r2_totals": False,
                "material_placeholder": mat,
                "measured": False,
                "part_id": bspec.part_id,
                "part_role": bspec.part_role,
                "print_authorized": False,
                "r2_slicer_verified": False,
                "r3_printed": False,
                "readiness": "R0",
                "replenishment_cycle_weeks": bspec.replenishment_cycle_weeks,
                "source_ref": f"follow-me-drone-agent:{bspec.source_ref}",
                "w1_w11_placeholder_gross_grams_per_site_sensitivity_only": fmt_decimal(w11_gross),
            }
        )

    return {
        "assumed_printer_profile": {
            "assumed": True,
            "bed_mm": [220, 220, 250],
            "extrusion_width_mm": "0.45",
            "min_wall_mm": "0.8",
            "nozzle_mm": "0.4",
            "profile_id": "generic-fdm-220-0.4mm",
            "slicer_version": "PrusaSlicer 2.7.2",
        },
        "cad_file_modified": False,
        "is_flight_hardware": False,
        "mass_basis": "follow-me-drone-agent R2 PrusaSlicer estimates under assumed generic-fdm-220-0.4mm profile",
        "measured_hardware_mass": False,
        "p1_p2_commissioning_kit_per_atmospheric_site": {
            "combined_gross_with_20pct_scrap_purge_grams": fmt_decimal((kit_pla_g + kit_petg_g) * DRONE_WASTE_HIGH_FACTOR),
            "combined_nominal_grams": fmt_decimal(kit_pla_g + kit_petg_g),
            "combined_scrap_purge_allowance_grams": fmt_decimal((kit_pla_g + kit_petg_g) * TIER1_SCRAP_PURGE_FRACTION),
            "petg_gross_with_20pct_scrap_purge_grams": fmt_decimal(kit_petg_g * DRONE_WASTE_HIGH_FACTOR),
            "petg_nominal_grams": fmt_decimal(kit_petg_g),
            "pla_gross_with_20pct_scrap_purge_grams": fmt_decimal(kit_pla_g * DRONE_WASTE_HIGH_FACTOR),
            "pla_nominal_grams": fmt_decimal(kit_pla_g),
        },
        "part_count": len(part_rows),
        "parts": part_rows,
        "per_atmospheric_site_13wk_baseline_summary": {
            "combined_gross_with_20pct_scrap_purge_grams": fmt_decimal(tot_13wk_all_gross_g),
            "combined_gross_with_20pct_scrap_purge_kg": fmt_decimal(tot_13wk_all_gross_g / Decimal("1000")),
            "combined_nominal_grams": fmt_decimal(tot_13wk_all_g),
            "combined_nominal_kg": fmt_decimal(tot_13wk_all_g / Decimal("1000")),
            "combined_scrap_purge_allowance_grams": fmt_decimal(tot_13wk_pla_scrap_g + tot_13wk_petg_scrap_g),
            "fractional_1kg_spools_petg_with_scrap": fmt_decimal(tot_13wk_petg_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS),
            "fractional_1kg_spools_pla_with_scrap": fmt_decimal(tot_13wk_pla_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS),
            "integer_1kg_spools_to_stock_petg": _ceil_int(tot_13wk_petg_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS),
            "integer_1kg_spools_to_stock_pla": _ceil_int(tot_13wk_pla_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS),
            "integer_1kg_spools_to_stock_total": (
                _ceil_int(tot_13wk_pla_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS)
                + _ceil_int(tot_13wk_petg_gross_g / STANDARD_FILAMENT_SPOOL_GRAMS)
            ),
            "petg_gross_with_20pct_scrap_purge_grams": fmt_decimal(tot_13wk_petg_gross_g),
            "petg_nominal_grams": fmt_decimal(tot_13wk_petg_g),
            "petg_scrap_purge_allowance_grams": fmt_decimal(tot_13wk_petg_scrap_g),
            "pla_gross_with_20pct_scrap_purge_grams": fmt_decimal(tot_13wk_pla_gross_g),
            "pla_nominal_grams": fmt_decimal(tot_13wk_pla_g),
            "pla_scrap_purge_allowance_grams": fmt_decimal(tot_13wk_pla_scrap_g),
            "w1_w11_combined_nominal_grams": fmt_decimal(w11_pla_g + w11_petg_g),
            "w1_w11_petg_nominal_grams": fmt_decimal(w11_petg_g),
            "w1_w11_pla_nominal_grams": fmt_decimal(w11_pla_g),
        },
        "per_site_13wk_breakdown": per_site_tier1,
        "print_authorized": False,
        "r3_printed": False,
        "r4_tested": False,
        "r5_released": False,
        "readiness_tier": "R2",
        "scrap_purge_allowance_fraction": fmt_decimal(TIER1_SCRAP_PURGE_FRACTION),
        "scrap_purge_allowance_source": "follow-me-drone-agent:bom/catalog.json waste_high=1.2 (+20% scrap/purge/reprint)",
        "standard_spool_mass_grams": fmt_decimal(STANDARD_FILAMENT_SPOOL_GRAMS),
        "standard_spool_mass_kg": fmt_decimal(STANDARD_FILAMENT_SPOOL_KG),
        "tag_enclosure_settlement_007_lip_trade_bounds": {
            "auto_applied": False,
            "cad_file_modified": False,
            "options": lip_trade_rows,
            "part_id": "tag_enclosure",
            "pinned_source_artifact": {
                "bytes": PINNED_DRONE_S7_SPC_LIP_TRADE_BYTES,
                "path": "examples/settlement-007/r3-spc-batch-and-lip-trade.json",
                "repo": "follow-me-drone-agent",
                "sha256": PINNED_DRONE_S7_SPC_LIP_TRADE_SHA256,
            },
            "r3_printed": False,
            "tag_enclosure_13wk_print_equivalents_per_site": fmt_decimal(tag_13wk_prints),
        },
        "three_atmospheric_site_comparative_conservation_sums": {
            "comparison_basis": (
                "Comparative alternative atmospheric sites (earth-subsurface, earth-surface-rural-florida, "
                "sky-island) are evaluated individually per site and never summed as concurrent deployments; "
                "3-site study sums are reported strictly for cross-repository conservation."
            ),
            "duty_scaled_13wk_petg_gross_grams": fmt_decimal(atm_3site_duty_petg_gross),
            "duty_scaled_13wk_petg_nominal_grams": fmt_decimal(atm_3site_duty_petg_nom),
            "duty_scaled_13wk_pla_gross_grams": fmt_decimal(atm_3site_duty_pla_gross),
            "duty_scaled_13wk_pla_nominal_grams": fmt_decimal(atm_3site_duty_pla_nom),
            "duty_scaled_13wk_total_gross_grams": fmt_decimal(atm_3site_duty_pla_gross + atm_3site_duty_petg_gross),
            "duty_scaled_13wk_total_nominal_grams": fmt_decimal(atm_3site_duty_pla_nom + atm_3site_duty_petg_nom),
            "envelope_13wk_petg_gross_grams": fmt_decimal(atm_3site_env_petg_gross),
            "envelope_13wk_petg_nominal_grams": fmt_decimal(atm_3site_env_petg_nom),
            "envelope_13wk_pla_gross_grams": fmt_decimal(atm_3site_env_pla_gross),
            "envelope_13wk_pla_nominal_grams": fmt_decimal(atm_3site_env_pla_nom),
            "envelope_13wk_total_gross_grams": fmt_decimal(atm_3site_env_pla_gross + atm_3site_env_petg_gross),
            "envelope_13wk_total_nominal_grams": fmt_decimal(atm_3site_env_pla_nom + atm_3site_env_petg_nom),
            "site_ids": sorted(ATMOSPHERIC_DRONE_SITES),
            "stock_1kg_spools_per_site": 2,
            "stock_1kg_spools_3_sites_comparative_sum": 6,
        },
        "tier_id": "tier_1_quantified_r2_drone_cad",
        "unmodeled_r0_drone_bom_placeholders_excluded_from_tier1": {
            "included_in_tier1_quantified_r2_totals": False,
            "part_count": len(unmodeled_r0_drone_bom),
            "parts": unmodeled_r0_drone_bom,
            "spool_adequacy_sensitivity_note": (
                f"Strictly excluded from Tier-1 R2 totals because these 3 bom/catalog.json airframe/mount "
                f"items lack CAD/STL/slicer models (R0 placeholders). As a bounding check only, if modeled "
                f"at their catalog placeholder masses over W1..W11 (+20% scrap: "
                f"{fmt_decimal(unmodeled_w11_pla_gross)} g PLA + {fmt_decimal(unmodeled_w11_petg_gross)} g PETG), "
                f"combined per-site PLA ({fmt_decimal(tot_13wk_pla_gross_g + unmodeled_w11_pla_gross)} g) and "
                f"PETG ({fmt_decimal(tot_13wk_petg_gross_g + unmodeled_w11_petg_gross)} g) would still remain "
                "below 1000 g (1 spool each)."
            ),
        },
        "waste_high_factor": fmt_decimal(DRONE_WASTE_HIGH_FACTOR),
    }


def _build_tier2_cap_inc_r0_bom() -> dict[str, Any]:
    """Build Tier-2 unprinted R0 CAP-INC concept BOM with strictly null masses and print_authorized=False."""
    parts: list[dict[str, Any]] = []
    increments_summary: list[dict[str, Any]] = []
    total_7site_hours = Decimal("0")
    total_7site_add_hours = Decimal("0")
    total_7site_mach_hours = Decimal("0")
    optional_ds_hours = Decimal("0")
    optional_ds_add_hours = Decimal("0")
    optional_ds_mach_hours = Decimal("0")

    for inc in ACTIVE_CAP_INC_SPECS:
        rank_num, gap_h = ACTIVE_CAP_INC_PRIORITY_META[inc.increment_id]
        site_dec = Decimal(len(inc.site_ids))
        inc_site_h = Decimal("0")
        inc_add_h = Decimal("0")
        inc_mach_h = Decimal("0")

        for part in inc.parts:
            inc_site_h += part.hours_per_site
            if part.process == "additive_fabrication":
                inc_add_h += part.hours_per_site
            elif part.process == "machining_welding":
                inc_mach_h += part.hours_per_site
            parts.append(
                {
                    "applicable_site_ids": sorted(inc.site_ids),
                    "bom_tier": "tier_2_unquantified_r0_cap_inc_concept",
                    "cad_model_exists": False,
                    "description": part.description,
                    "fabrication_release": False,
                    "hours_per_site": fmt_decimal(part.hours_per_site),
                    "hours_per_unit": fmt_decimal(part.hours_per_unit),
                    "increment_id": inc.increment_id,
                    "mass_status": TIER2_MASS_STATUS,
                    "measured": False,
                    "oce_slot_category": part.oce_slot_category,
                    "oce_work_order_id": SLOT_CATEGORY_TO_WORK_ORDER[part.oce_slot_category],
                    "part_id": part.part_id,
                    "part_mass_g": None,
                    "part_mass_kg": None,
                    "print_authorized": False,
                    "process": part.process,
                    "r3_printed": False,
                    "readiness": "R0",
                    "scrap_allowance_kg": None,
                    "spool_count": None,
                    "sterile_fluid_path": False,
                    "units_per_site": part.units_per_site,
                }
            )

        total_7site_hours += inc_site_h * site_dec
        total_7site_add_hours += inc_add_h * site_dec
        total_7site_mach_hours += inc_mach_h * site_dec
        optional_ds_hours += inc_site_h
        optional_ds_add_hours += inc_add_h
        optional_ds_mach_hours += inc_mach_h

        increments_summary.append(
            {
                "additive_hours_per_site": fmt_decimal(inc_add_h),
                "applicable_site_count": len(inc.site_ids),
                "applicable_site_ids": sorted(inc.site_ids),
                "hours_per_site": fmt_decimal(inc_site_h),
                "increment_id": inc.increment_id,
                "machining_hours_per_site": fmt_decimal(inc_mach_h),
                "mass_status": TIER2_MASS_STATUS,
                "part_count": len(inc.parts),
                "part_mass_kg": None,
                "print_authorized": False,
                "priority_rank": rank_num,
                "readiness": "R0",
                "settlement_007_skill_gap_hours_per_week": gap_h,
                "sterile_fluid_path": False,
                "target_skills": list(inc.target_skills),
                "title": inc.title,
            }
        )

    return {
        "active_increment_count": len(increments_summary),
        "active_increment_ids": list(ACTIVE_CAP_INC_IDS),
        "active_part_count": len(parts),
        "all_part_mass_kg_null": True,
        "all_print_authorized_false": True,
        "all_sterile_fluid_path_false": True,
        "enclosed_site_hours_per_site": "45",
        "fabrication_release": False,
        "honesty_policy": (
            "All 10 active CAP-INC-01/02/03/05 end-effector and fixture concept parts lack CAD meshes "
            "and slicer runs (strictly R0 concept only). Every part therefore carries part_mass_kg=null, "
            "mass_status='unquantified_r0_concept_only', print_authorized=false, and "
            "sterile_fluid_path=false; zero gram or spool estimates are invented."
        ),
        "increments": increments_summary,
        "mass_status": TIER2_MASS_STATUS,
        "optional_deep_space_ship_additive_hours": fmt_decimal(optional_ds_add_hours),
        "optional_deep_space_ship_hours": fmt_decimal(optional_ds_hours),
        "optional_deep_space_ship_machining_prelaunch_only_hours": fmt_decimal(optional_ds_mach_hours),
        "parts": parts,
        "print_authorized": False,
        "readiness_tier": "R0",
        "retired_increment_ids": list(RETIRED_CAP_INC_IDS),
        "roadmap_7_site_additive_hours": fmt_decimal(total_7site_add_hours),
        "roadmap_7_site_machining_hours": fmt_decimal(total_7site_mach_hours),
        "roadmap_7_site_total_hours": fmt_decimal(total_7site_hours),
        "rural_florida_hours": "31",
        "sterile_fluid_path": False,
        "tier_2_spool_count": None,
        "tier_2_total_mass_kg": None,
        "tier_id": "tier_2_unquantified_r0_cap_inc_concept",
        "total_hours_including_optional_deep_space_ship": fmt_decimal(total_7site_hours + optional_ds_hours),
    }


def build_workshop_campaign_bom_v1(
    root: str | Path,
    *,
    scenario_path: str | Path | None = None,
    task_assignments_path: str | Path | None = None,
    site_summary_path: str | Path | None = None,
    counterfactual_path: str | Path | None = None,
    energy_thermal_overlay_path: str | Path | None = None,
    fab_schedule_path: str | Path | None = None,
    implement_matrix_path: str | Path | None = None,
    deep_space_plan_path: str | Path | None = None,
    work_breakdown: str | Path | None = None,
    quality_gates: str | Path | None = None,
    generated_by: str = WORKSHOP_CAMPAIGN_BOM_V1_GENERATED_BY,
    strict_hub_crosscheck: bool = True,
) -> dict[str, Any]:
    """Build canonical settlement-007 Phase 4.2 13-week campaign energy/thermal & honest 2-tier BOM rollup."""
    base = Path(root)
    scen_path = (
        Path(scenario_path)
        if scenario_path is not None
        else (base / "examples/settlement-007/scenario.json")
    )
    ta_path = (
        Path(task_assignments_path)
        if task_assignments_path is not None
        else (base / "examples/settlement-007/hub/task-assignments.csv")
    )
    ss_path = (
        Path(site_summary_path)
        if site_summary_path is not None
        else (base / "examples/settlement-007/hub/site-summary.csv")
    )
    cf_path = (
        Path(counterfactual_path)
        if counterfactual_path is not None
        else (base / "examples/settlement-007/hub/counterfactual-cap-inc.csv")
    )
    ov_path = (
        Path(energy_thermal_overlay_path)
        if energy_thermal_overlay_path is not None
        else (base / "examples/settlement-007/hub/energy-thermal-overlay.csv")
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

    scenario, scenario_sha, scenario_bytes = _load_and_verify_scenario_v7(scen_path)
    gate_summary = _verify_unresolved_bunker_gates_v7_bom(base, work_breakdown, quality_gates)
    fab_schedule = _load_and_verify_fab_schedule(fab_path)
    fab_raw = fab_path.read_bytes()
    fab_sha, fab_bytes = sha256_bytes(fab_raw), len(fab_raw)
    _load_and_verify_implement_matrix(matrix_path)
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
    overlay_by_site, overlay_portfolio_meta, ov_sha, ov_bytes = _parse_phase3_s7_energy_thermal_overlay(
        ov_path, declared_sites
    )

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
            raise ConfigError("Phase-3 counterfactual-cap-inc.csv violates fabrication_bay invariance")
        if not counterfactual_reconciliation["zero_fabrication_bay_to_humanoid_displacement"]:
            raise ConfigError("Phase-3 counterfactual-cap-inc.csv reports non-zero fabrication_bay->humanoid displacement")

    _, drone_calc = _build_drone_coupling_catalog()
    for sid in sorted(declared_sites):
        csv_drone_h = phase3_fab[sid]["drone_recurring_spares"]
        if sid in ATMOSPHERIC_DRONE_SITES:
            if csv_drone_h != drone_calc["envelope_weekly_hours"]:
                raise ConfigError(
                    f"Phase-3 task-assignments.csv drone spare hours on {sid} ({csv_drone_h}) "
                    f"do not match WO-DRN-001 envelope ({drone_calc['envelope_weekly_hours']})"
                )
        elif csv_drone_h != Decimal("0"):
            raise ConfigError(f"non-atmospheric site {sid} unexpectedly has {csv_drone_h} h/wk drone spares")

    site_campaign_ledgers: list[dict[str, Any]] = []
    portfolio_cap_total = Decimal("0")
    portfolio_alloc_total = Decimal("0")
    portfolio_add_total = Decimal("0")
    portfolio_maint_total = Decimal("0")
    portfolio_rem_total = Decimal("0")
    by_site_allocated: dict[str, str] = {}
    by_site_remaining: dict[str, str] = {}
    by_site_13wk_activity_elec: dict[str, str] = {}
    by_site_13wk_activity_coupled: dict[str, str] = {}
    by_site_13wk_envelope_coupled: dict[str, str] = {}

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
        non_drone_add = total_rec_add - drone_rec_env

        if total_rec_add + total_rec_maint != total_rec:
            raise ConfigError(f"Phase-3 additive + maint mismatch on {site_id}")
        if total_rec > total_cap:
            raise ConfigError(
                f"Phase-3 allocated fabrication_bay hours ({total_rec}) exceed capacity ({total_cap}) on {site_id}"
            )

        rem_full = total_cap - total_rec
        rem_bay_fab = max(Decimal("0"), fab_cap - total_rec_add)
        rem_by_wo = {
            "WO-DRN-001": max(Decimal("0"), slot_caps["WO-DRN-001"] - drone_rec_env),
            "WO-FRM-001": slot_caps["WO-FRM-001"],
            "WO-LS-001": slot_caps["WO-LS-001"],
            "WO-ROB-001": max(Decimal("0"), slot_caps["WO-ROB-001"] - humanoid_rec),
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

        daily_profile = _build_site_daily_power_and_thermal_profile(
            site_id=site_id,
            fab_schedule_by_site=fab_schedule_by_site,
            recurring_add_weekly=total_rec_add,
            recurring_maint_weekly=total_rec_maint,
            bay_fab_cap_weekly=fab_cap,
            bay_maint_cap_weekly=maint_cap,
        )
        dt = daily_profile["daily_totals"]
        daily_env_kwh = parse_nonneg_decimal_str(dt["workshop_electricity_kwh_per_day"])
        applied_coupling = parse_nonneg_decimal_str(dt["applied_thermal_rejection_coupling_factor"])
        fab_h_d, fab_e_d, mnt_h_d, mnt_e_d = _extract_exact_station_power_ratios(site_id, fab_schedule_by_site)

        pooled_13wk = _build_13_week_mode_trajectory(
            mode_name="pooled_bay_fab_01",
            pre_build_weeks=pre_build_weeks,
            active_gantt_weeks=pooled_gantt["weeks"],
            recurring_drone_weekly=drone_rec_env,
            recurring_non_drone_add_weekly=non_drone_add,
            recurring_maint_weekly=total_rec_maint,
            fab_h_d=fab_h_d,
            fab_e_d=fab_e_d,
            mnt_h_d=mnt_h_d,
            mnt_e_d=mnt_e_d,
            applied_coupling_factor=applied_coupling,
        )
        dedicated_13wk = _build_13_week_mode_trajectory(
            mode_name="dedicated_work_order_slots",
            pre_build_weeks=pre_build_weeks,
            active_gantt_weeks=dedicated_gantt["weeks"],
            recurring_drone_weekly=drone_rec_env,
            recurring_non_drone_add_weekly=non_drone_add,
            recurring_maint_weekly=total_rec_maint,
            fab_h_d=fab_h_d,
            fab_e_d=fab_e_d,
            mnt_h_d=mnt_h_d,
            mnt_e_d=mnt_e_d,
            applied_coupling_factor=applied_coupling,
        )

        pool_tot = pooled_13wk["cumulative_13_week_totals"]
        ded_tot = dedicated_13wk["cumulative_13_week_totals"]
        if (
            pool_tot["electricity_kwh"] != ded_tot["electricity_kwh"]
            or pool_tot["thermal_rejection_kwh_th"] != ded_tot["thermal_rejection_kwh_th"]
            or pool_tot["thermal_coupling_overhead_kwh"] != ded_tot["thermal_coupling_overhead_kwh"]
            or pool_tot["coupled_electrical_kwh"] != ded_tot["coupled_electrical_kwh"]
        ):
            raise ConfigError(f"13-week pooled vs dedicated cumulative energy mismatch on {site_id}")

        # 13-week (91-day) schedule-envelope upper bound.
        env_13wk_elec = daily_env_kwh * Decimal(CAMPAIGN_TOTAL_DAYS)
        env_13wk_ovh = _quantize_6dp(env_13wk_elec * applied_coupling)
        env_13wk_cpl = env_13wk_elec + env_13wk_ovh
        env_13wk_ref_8pct = _quantize_6dp(env_13wk_elec * THERMAL_REJECTION_ELECTRICAL_COUPLING)

        # Hub energy-thermal-overlay.csv cross-check & bus share over 91 days.
        ov = overlay_by_site[site_id]
        hub_bus_adj_d = ov["adjusted_14_repo_elec_demand_kwh_d"]
        hub_bus_ovh_d = ov["bus_thermal_overhead_kwh_d"]
        hub_bus_cpl_d = ov["bus_coupled_demand_kwh_d"]
        if hub_bus_cpl_d is not None and hub_bus_cpl_d > 0:
            hub_bus_cpl_13wk = hub_bus_cpl_d * Decimal(CAMPAIGN_TOTAL_DAYS)
            hub_bus_adj_13wk = (hub_bus_adj_d * Decimal(CAMPAIGN_TOTAL_DAYS)) if hub_bus_adj_d is not None else None
            hub_bus_ovh_13wk = (hub_bus_ovh_d * Decimal(CAMPAIGN_TOTAL_DAYS)) if hub_bus_ovh_d is not None else None
            act_share_pct = fmt_decimal(
                (Decimal(pool_tot["coupled_electrical_kwh"]) / hub_bus_cpl_13wk) * Decimal("100")
            )
            env_share_pct = fmt_decimal((env_13wk_cpl / hub_bus_cpl_13wk) * Decimal("100"))
        else:
            hub_bus_cpl_13wk = None
            hub_bus_adj_13wk = None
            hub_bus_ovh_13wk = None
            act_share_pct = None
            env_share_pct = None

        # Cross-check Hub oce_workshop_ref_kwh_d for workshop-only sites.
        hub_oce_ref_d = ov["oce_workshop_ref_kwh_d"]
        if strict_hub_crosscheck and site_id in {
            "earth-underwater",
            "orbital-station",
            "satellite-platform",
            "sky-island",
            "earth-surface-rural-florida",
        }:
            if hub_oce_ref_d != daily_env_kwh:
                raise ConfigError(
                    f"Hub energy-thermal-overlay.csv oce_workshop_ref_kwh_d ({hub_oce_ref_d}) != "
                    f"OCE workshop daily kWh ({daily_env_kwh}) on {site_id}"
                )

        # Optional deep-space 24 h onboard additive-only CAP-INC sensitivity (21 h machining pre-launch only).
        deep_space_optional_sensitivity: dict[str, Any] | None = None
        if site_id == "deep-space-ship":
            opt_add_h = Decimal("24")
            opt_add_e = (opt_add_h * fab_e_d / fab_h_d)
            opt_add_ovh = _quantize_6dp(opt_add_e * THERMAL_REJECTION_ELECTRICAL_COUPLING)
            opt_add_cpl = _quantize_6dp(opt_add_e) + opt_add_ovh
            deep_space_optional_sensitivity = {
                "heavy_welding_or_machining_onboard_allowed": False,
                "optional_onboard_additive_cap_inc_coupled_kwh": fmt_decimal(opt_add_cpl),
                "optional_onboard_additive_cap_inc_electricity_kwh": fmt_decimal(opt_add_e),
                "optional_onboard_additive_cap_inc_hours": fmt_decimal(opt_add_h),
                "optional_onboard_additive_cap_inc_thermal_8pct_kwh": fmt_decimal(opt_add_ovh),
                "optional_onboard_additive_cap_inc_thermal_rejection_kwh_th": fmt_decimal(opt_add_e),
                "prelaunch_machining_required_hours": "21",
                "total_13wk_coupled_if_optional_additive_included_kwh": fmt_decimal(
                    Decimal(pool_tot["coupled_electrical_kwh"]) + opt_add_cpl
                ),
            }

        florida_context: dict[str, Any] | None = None
        if site_id == "earth-surface-rural-florida":
            fl_last_min = dt["last_slot_end_minute"]
            fl_storm_kwh = parse_nonneg_decimal_str(
                daily_profile["window_energy_breakdown_kwh"]["in_1500_1900_storm_window_kwh"]
            )
            florida_context = {
                "avoids_1500_1900_storm_window": (
                    fl_last_min is not None
                    and fl_last_min <= FLORIDA_STORM_WINDOW_START_MINUTE
                    and fl_storm_kwh == Decimal("0")
                ),
                "hub_compound_midday_base_kwh_per_day": (
                    fmt_decimal(ov["florida_compound_midday_base_kwh_d"])
                    if ov["florida_compound_midday_base_kwh_d"] is not None
                    else None
                ),
                "hub_curtailed_solar_baseline_wet_dry_kwh_per_day": [
                    fmt_decimal(ov["florida_curtailed_baseline_kwh_d"]),
                    fmt_decimal(ov["florida_curtailed_wet_kwh_d"]),
                    fmt_decimal(ov["florida_curtailed_dry_kwh_d"]),
                ],
                "hub_solar_baseline_wet_dry_kwh_per_day": [
                    fmt_decimal(ov["florida_solar_baseline_kwh_d"]),
                    fmt_decimal(ov["florida_solar_wet_kwh_d"]),
                    fmt_decimal(ov["florida_solar_dry_kwh_d"]),
                ],
                "workshop_last_slot_end_clock": dt["last_slot_end_clock"],
                "workshop_storm_shed_kwh": fmt_decimal(fl_storm_kwh),
            }

        transient_context: dict[str, Any] | None = None
        if ov["transient_cycle_hours"] is not None:
            transient_context = {
                "hub_cycle_hours": ov["transient_cycle_hours"],
                "hub_fission_48h_failover_li_ion_mass_kg": fmt_decimal(
                    ov["transient_fission_48h_failover_li_ion_mass_kg"]
                ),
                "hub_hybrid_25kwe_li_ion_mass_kg": fmt_decimal(ov["transient_hybrid_25kwe_li_ion_mass_kg"]),
                "hub_pure_pv_li_ion_mass_kg": fmt_decimal(ov["transient_pure_pv_li_ion_mass_kg"]),
            }

        by_site_13wk_activity_elec[site_id] = pool_tot["electricity_kwh"]
        by_site_13wk_activity_coupled[site_id] = pool_tot["coupled_electrical_kwh"]
        by_site_13wk_envelope_coupled[site_id] = fmt_decimal(env_13wk_cpl)

        site_campaign_ledgers.append(
            {
                "active_workshop": daily_profile["active"],
                "applied_thermal_rejection_coupling_factor": fmt_decimal(applied_coupling),
                "atmosphere_mode": site_meta["atmosphere_mode"],
                "capacity_hours_per_week": {
                    "bay_fab_01_hours": fmt_decimal(fab_cap),
                    "bay_maint_01_hours": fmt_decimal(maint_cap),
                    "total_fab_bay_hours": fmt_decimal(total_cap),
                },
                "dedicated_work_order_slots_13wk": dedicated_13wk,
                "deep_space_optional_additive_sensitivity": deep_space_optional_sensitivity,
                "florida_solar_and_storm_context": florida_context,
                "hub_overlay_13wk_bus_context": {
                    "activity_campaign_share_of_hub_13wk_coupled_bus_pct": act_share_pct,
                    "deep_space_aug_heat_kw_14_repo": (
                        fmt_decimal(ov["deep_space_aug_heat_kw_14_repo"])
                        if ov["deep_space_aug_heat_kw_14_repo"] is not None
                        else None
                    ),
                    "hub_13wk_adjusted_14_repo_demand_kwh": (
                        fmt_decimal(hub_bus_adj_13wk) if hub_bus_adj_13wk is not None else None
                    ),
                    "hub_13wk_coupled_bus_demand_kwh": (
                        fmt_decimal(hub_bus_cpl_13wk) if hub_bus_cpl_13wk is not None else None
                    ),
                    "hub_13wk_thermal_overhead_kwh": (
                        fmt_decimal(hub_bus_ovh_13wk) if hub_bus_ovh_13wk is not None else None
                    ),
                    "hub_daily_coupled_bus_demand_kwh_per_day": (
                        fmt_decimal(hub_bus_cpl_d) if hub_bus_cpl_d is not None else None
                    ),
                    "hub_daily_oce_workshop_ref_kwh_per_day": (
                        fmt_decimal(hub_oce_ref_d) if hub_oce_ref_d is not None else None
                    ),
                    "hub_primary_generation_architecture": ov["bus_primary_generation_architecture"],
                    "schedule_envelope_share_of_hub_13wk_coupled_bus_pct": env_share_pct,
                    "transient_storage_context": transient_context,
                },
                "makespan_comparison": {
                    "dedicated_bottleneck_work_order": dedicated_gantt["bottleneck_work_order"],
                    "dedicated_makespan_integer_weeks": dedicated_gantt["makespan_integer_weeks"],
                    "pooled_makespan_integer_weeks": pooled_gantt["makespan_integer_weeks"],
                    "pooled_vs_dedicated_13wk_cumulative_energy_identical": True,
                    "pooled_vs_dedicated_peak_weekly_delta_kwh": fmt_decimal(
                        Decimal(pool_tot["peak_weekly_electricity_kwh"])
                        - Decimal(ded_tot["peak_weekly_electricity_kwh"])
                    ),
                    "weeks_saved_by_pooling_integer": (
                        dedicated_gantt["makespan_integer_weeks"] - pooled_gantt["makespan_integer_weeks"]
                    ),
                },
                "phase3_recurring_weekly_hours": {
                    "drone_recurring_spares": fmt_decimal(drone_rec_env),
                    "humanoid_recurring_spares": fmt_decimal(humanoid_rec),
                    "machine_maintenance": fmt_decimal(total_rec_maint),
                    "remaining_full_fab_bay_headroom": fmt_decimal(rem_full),
                    "total_additive": fmt_decimal(total_rec_add),
                    "total_fab_bay": fmt_decimal(total_rec),
                },
                "pooled_bay_fab_01_13wk": pooled_13wk,
                "schedule_envelope_13wk_upper_bound": {
                    "coupled_electrical_kwh": fmt_decimal(env_13wk_cpl),
                    "daily_workshop_electricity_kwh_per_day": fmt_decimal(daily_env_kwh),
                    "days": CAMPAIGN_TOTAL_DAYS,
                    "electricity_kwh": fmt_decimal(env_13wk_elec),
                    "enclosed_bay_reference_8pct_coupling_kwh": fmt_decimal(env_13wk_ref_8pct),
                    "thermal_coupling_overhead_kwh": fmt_decimal(env_13wk_ovh),
                    "thermal_rejection_kwh_th": fmt_decimal(env_13wk_elec),
                },
                "site_id": site_id,
                "station_average_power_kw": {
                    "bay_fab_01_kw": dt["bay_fab_01_average_power_kw"],
                    "bay_maint_01_kw": dt["bay_maint_01_average_power_kw"],
                    "peak_slot_kw": dt["peak_slot_electrical_power_kw"],
                },
                "thermal_rejection_mode": dt["thermal_rejection_mode"],
                "tier": site_meta["tier"],
            }
        )

    tier1_bom = _build_tier1_drone_r2_bom(declared_sites)
    tier2_bom = _build_tier2_cap_inc_r0_bom()

    doc: dict[str, Any] = {
        "agronomic_claim_allowed": False,
        "bunker_gates_status": "BG-001..015 UNRESOLVED",
        "bunker_human_gates": gate_summary,
        "campaign_horizon": {
            "active_campaign_week_count": GANTT_FABRICATION_WEEK_COUNT,
            "active_campaign_week_ids": list(CAMPAIGN_ACTIVE_WEEK_IDS),
            "all_week_ids": list(CAMPAIGN_ALL_WEEK_IDS),
            "pre_campaign_week_count": len(CAMPAIGN_PRE_BUILD_WEEK_IDS),
            "pre_campaign_week_ids": list(CAMPAIGN_PRE_BUILD_WEEK_IDS),
            "thermal_rejection_electrical_coupling_factor": fmt_decimal(THERMAL_REJECTION_ELECTRICAL_COUPLING),
            "total_campaign_days": CAMPAIGN_TOTAL_DAYS,
            "total_campaign_weeks": CAMPAIGN_TOTAL_WEEKS,
        },
        "component_id": "BF-001",
        "constructionAuthorized": False,
        "constructionBlocked": True,
        "disclaimer": (
            "SIMULATION ONLY — AI-assisted personal hobby and learning settlement-007 Phase 4.2 "
            "13-week (P1-P2 + W1..W11) workshop campaign energy, thermal rejection, +8% habitat "
            "HVAC/power coupling, and honest 2-tier BOM rollup for open-construction-equipment "
            "(zone fabrication-yard). Anchored programmatically to Hub Phase-3 settlement-007 "
            "allocation CSVs (80.652354 h/wk fabrication_bay invariant, 0 h/wk fabrication_bay -> "
            "humanoid displacement) and energy-thermal-overlay.csv. Tier 1 quantifies only the 4 "
            "unprinted R2 PrusaSlicer follow-me-drone-agent CAD parts (PLA/PETG, +20% scrap/purge, "
            "1 kg spools, settlement-007 tag_enclosure lip-trade bounds; r3_printed=false, "
            "measured=false); Tier 2 explicitly marks all 10 R0 CAP-INC concept parts "
            "part_mass_kg=null, mass_status='unquantified_r0_concept_only', print_authorized=false, "
            "and sterile_fluid_path=false with zero invented masses. All OCE hardware remains R0 "
            "concept only with BG-001..015 UNRESOLVED, G0-G7 not_met, sustainability=not_assessed, "
            "physical_flight_ready=false, and habitability_assessed=false. Owner review pending "
            "(not owner-supplied requirements)."
        ),
        "fabricationRelease": False,
        "gates": [
            "BG-001..015 remain UNRESOLVED (human authority required; constructionAuthorized=false, constructionBlocked=true, nonHabitable=true, acceptance_performed=false).",
            "Lifecycle gates G0-G7 remain not_met (human_signoff_present=false, fabricationRelease=false, physical_fabrication_completed=false, physical_operation_authorized=false, physicalValidationPerformed=false).",
            "All OCE hardware, workshop shift schedules, 13-week electrical/thermal trajectories, and Tier-2 CAP-INC-01/02/03/05 concept parts remain strictly R0 synthetic/illustrative assumptions (synthetic_illustrative_only=true).",
            "Honest 2-tier BOM boundary enforced: Tier 1 quantifies only follow-me-drone-agent's 4 unprinted R2 CAD parts (r3_printed=false, measured=false, auto_applied=false, none is a flight part) with unmodeled R0 catalog placeholders excluded; Tier 2 enforces part_mass_kg=null, mass_status='unquantified_r0_concept_only', print_authorized=false, and sterile_fluid_path=false on all 10 active R0 CAP-INC parts, with combined_tier1_plus_tier2_mass_kg=null.",
            "Phase-3 Hub settlement-007 allocation under prefer_non_humanoid_stationary_first preserves 80.652354 h/wk fabrication_bay invariant across all 4 counterfactual scenarios with 0 fabrication_bay -> humanoid displacement and 0 crew hours lost vs legacy standard.",
            "Comparative alternative sites are evaluated individually per site and are never summed as concurrent multi-planet deployments; site-specific 13-week electrical/thermal ledgers are reported per site only.",
            "One-time BUNKER-01 construction energy (246 kWh modeled subtotal; 14 packages and BF-006 UNKNOWN) remains strictly excluded from recurring workshop operations; sustainability remains not_assessed.",
            "Owner review of synthetic settlement-007 Phase 4.2 13-week campaign energy/thermal and 2-tier BOM rollup pending (AI-assisted personal hobby and learning prototype; not owner-supplied requirements).",
        ],
        "generated_by": generated_by,
        "habitable": False,
        "habitability_assessed": False,
        "honest_two_tier_bom": {
            "tier_1_quantified_r2_drone_filament_bom": tier1_bom,
            "tier_2_unquantified_r0_cap_inc_concept_bom": tier2_bom,
            "tier_boundary_policy": {
                "combined_mass_status": "partial_tier1_r2_quantified_only_tier2_r0_null",
                "combined_tier1_plus_tier2_mass_kg": None,
                "tier1_and_tier2_never_blended": True,
                "tier1_r3_printed": False,
                "tier2_all_part_mass_kg_null": True,
                "tier2_all_print_authorized_false": True,
                "tier2_all_sterile_fluid_path_false": True,
                "zero_invented_r0_masses": True,
            },
        },
        "lifecycle_gates_status": "G0-G7 not_met",
        "nonHabitable": True,
        "one_time_construction_energy_included": False,
        "phase3_hub_reconciliation": {
            "counterfactual_invariance": counterfactual_reconciliation,
            "energy_thermal_overlay_summary": {
                "parsed_rows": overlay_portfolio_meta["row_count"],
                "pocket_pal_alloc_kwh_wk_by_scenario": {
                    "baseline_r0": overlay_portfolio_meta["pocket_pal_alloc_kwh_wk_baseline"],
                    "post_cap_inc_full_fleet_relief": overlay_portfolio_meta["pocket_pal_alloc_kwh_wk_full"],
                    "post_cap_inc_same_fleet": overlay_portfolio_meta["pocket_pal_alloc_kwh_wk_same_fleet"],
                    "post_cap_inc_targeted_fleet_relief": overlay_portfolio_meta["pocket_pal_alloc_kwh_wk_targeted"],
                },
                "pocket_pal_charging_saved_vs_legacy_kwh_wk": {
                    "baseline_r0": overlay_portfolio_meta["charging_saved_vs_legacy_std_baseline_kwh_wk"],
                    "post_cap_inc_full_fleet_relief": overlay_portfolio_meta["charging_saved_vs_legacy_std_full_kwh_wk"],
                    "post_cap_inc_targeted_fleet_relief": overlay_portfolio_meta[
                        "charging_saved_vs_legacy_std_targeted_kwh_wk"
                    ],
                },
                "source_path": "examples/settlement-007/hub/energy-thermal-overlay.csv",
                "source_sha256": ov_sha,
            },
            "parsed_task_assignment_rows": phase3_meta["row_count"],
            "phase3_construction_equipment_rural_florida_hours_per_week": fmt_decimal(
                phase3_eq["earth-surface-rural-florida"]["total_construction_equipment"]
            ),
            "phase3_recurring_fab_bay_study_totals": {
                "by_site_allocated_hours_per_week": by_site_allocated,
                "by_site_remaining_hours_per_week": by_site_remaining,
                "source_path": "examples/settlement-007/hub/task-assignments.csv",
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
            "by_site_13wk_activity_coupled_kwh": by_site_13wk_activity_coupled,
            "by_site_13wk_activity_electricity_kwh": by_site_13wk_activity_elec,
            "by_site_13wk_schedule_envelope_coupled_kwh": by_site_13wk_envelope_coupled,
            "comparison_basis": (
                "Comparative alternative sites are evaluated individually per site and are never summed "
                "as concurrent multi-planet deployments; site-specific 13-week energy/thermal ledgers are "
                "never summed across incompatible site envelopes."
            ),
            "site_count": len(declared_sites),
            "tier_1_r2_per_atmospheric_site_13wk_gross_grams": tier1_bom["per_atmospheric_site_13wk_baseline_summary"][
                "combined_gross_with_20pct_scrap_purge_grams"
            ],
            "tier_1_r2_per_atmospheric_site_1kg_spools_to_stock": tier1_bom[
                "per_atmospheric_site_13wk_baseline_summary"
            ]["integer_1kg_spools_to_stock_total"],
            "tier_2_r0_active_cap_inc_part_count": tier2_bom["active_part_count"],
            "tier_2_r0_total_mass_kg": None,
            "wo_ls_001_restoration_summary": {
                "restored_wo_ls_001_hours_per_enclosed_site_per_week": fmt_decimal(WO_LS_001_RESTORED_WEEKLY_HOURS),
                "retired_hours_per_enclosed_site_per_week": fmt_decimal(RETIRED_SYRINGE_CARRIAGE_WEEKLY_HOURS),
                "retired_repo": "open-perfusion-rig",
            },
        },
        "project_id": "BUNKER-01",
        "provenance": {
            "cross_repo_read_only_pins": {
                "follow_me_drone_agent_fabrication_readiness": {
                    "bytes": PINNED_DRONE_READINESS_BYTES,
                    "path": "fabrication/readiness.json",
                    "repo": "follow-me-drone-agent",
                    "sha256": PINNED_DRONE_READINESS_SHA256,
                },
                "follow_me_drone_agent_s7_spc_and_lip_trade": {
                    "bytes": PINNED_DRONE_S7_SPC_LIP_TRADE_BYTES,
                    "path": "examples/settlement-007/r3-spc-batch-and-lip-trade.json",
                    "repo": "follow-me-drone-agent",
                    "sha256": PINNED_DRONE_S7_SPC_LIP_TRADE_SHA256,
                },
                "follow_me_drone_agent_spares_coupling_v2": {
                    "bytes": PINNED_DRONE_SPARES_COUPLING_V2_BYTES,
                    "commit": PINNED_DRONE_PHASE25C_COMMIT,
                    "path": "examples/settlement-005/spares-fab-coupling-v2.json",
                    "repo": "follow-me-drone-agent",
                    "sha256": PINNED_DRONE_SPARES_COUPLING_V2_SHA256,
                },
                "habitat_resource_sandbox_phase3_allocation_json": {
                    "bytes": PINNED_PHASE3_S7_ALLOCATION_JSON_BYTES,
                    "path": "examples/settlement-007/allocation/allocation.json",
                    "repo": "habitat-resource-sandbox",
                    "sha256": PINNED_PHASE3_S7_ALLOCATION_JSON_SHA256,
                },
                "habitat_resource_sandbox_phase3_energy_thermal_overlay_csv": {
                    "bytes": PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_BYTES,
                    "path": "examples/settlement-007/allocation/energy-thermal-overlay.csv",
                    "repo": "habitat-resource-sandbox",
                    "sha256": PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256,
                },
                "humanoid_capability_roadmap_baseline": {
                    "bytes": PINNED_HUMANOID_ROADMAP_BYTES,
                    "path": "examples/settlement-003/capability-roadmap.json",
                    "repo": "humanoid-robotics",
                    "sha256": PINNED_HUMANOID_ROADMAP_SHA256,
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
                "phase3_counterfactual_cap_inc_csv": {
                    "bytes": cf_bytes,
                    "path": "examples/settlement-007/hub/counterfactual-cap-inc.csv",
                    "sha256": cf_sha,
                },
                "phase3_energy_thermal_overlay_csv": {
                    "bytes": ov_bytes,
                    "path": "examples/settlement-007/hub/energy-thermal-overlay.csv",
                    "sha256": ov_sha,
                },
                "phase3_site_summary_csv": {
                    "bytes": ss_bytes,
                    "path": "examples/settlement-007/hub/site-summary.csv",
                    "sha256": ss_sha,
                },
                "phase3_task_assignments_csv": {
                    "bytes": ta_bytes,
                    "path": "examples/settlement-007/hub/task-assignments.csv",
                    "sha256": ta_sha,
                },
                "scenario_json": {
                    "bytes": scenario_bytes,
                    "path": "examples/settlement-007/scenario.json",
                    "sha256": scenario_sha,
                },
            },
        },
        "readiness": "R0",
        "repo": REPO_NAME,
        "scenario_id": SCENARIO_ID,
        "scenario_sha256": scenario_sha,
        "schema": WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA,
        "schema_version": WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA_VERSION,
        "simulation_only": True,
        "site_campaign_energy_and_thermal_ledgers": site_campaign_ledgers,
        "sustainability": "not_assessed",
        "synthetic": True,
        "synthetic_illustrative_only": True,
        "zone_id": ZONE_ID,
    }

    errors = validate_workshop_campaign_bom_v1(doc, scenario, scenario_sha)
    if errors:
        raise ConfigError(
            "built invalid workshop-campaign-energy-and-bom-rollup: " + "; ".join(errors)
        )
    reject_private_location_data(doc, "workshopCampaignBomV1")
    return doc


def validate_workshop_campaign_bom_v1(
    obj: Any,
    scenario: dict[str, Any],
    scenario_sha256: str,
) -> list[str]:
    """Validate an open-construction-equipment/workshop-campaign-energy-and-bom-rollup/1 document."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["workshop-campaign-energy-and-bom-rollup root must be a JSON object"]

    if obj.get("schema") != WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA:
        errors.append(f"schema must be {WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA!r}")
    if obj.get("schema_version") != WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA_VERSION:
        errors.append(f"schema_version must be {WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA_VERSION!r}")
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

    # Verify zero host workspace or home directory path leakage anywhere in serialized output.
    serialized = canonical_json(obj)
    for host_prefix in ("/" + "workspace/", "/" + "home/" + "vscode/"):
        if host_prefix in serialized:
            errors.append(f"serialized output must not contain host {host_prefix!r} paths")

    # Verify pinned Hub read-only digests.
    prov = obj.get("provenance") or {}
    xpins = prov.get("cross_repo_read_only_pins") or {}
    alloc_pin = xpins.get("habitat_resource_sandbox_phase3_allocation_json") or {}
    ov_pin = xpins.get("habitat_resource_sandbox_phase3_energy_thermal_overlay_csv") or {}
    if alloc_pin.get("sha256") != PINNED_PHASE3_S7_ALLOCATION_JSON_SHA256:
        errors.append("pinned Hub allocation.json SHA-256 mismatch")
    if ov_pin.get("sha256") != PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256:
        errors.append("pinned Hub energy-thermal-overlay.csv SHA-256 mismatch")

    # Verify Phase-3 Hub least-displacement reconciliation.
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

    # Verify 13-week campaign energy/thermal/+8% ledgers across all 9 sites.
    declared_sites = sorted(s["site_id"] for s in scenario.get("sites", []))
    ledgers = obj.get("site_campaign_energy_and_thermal_ledgers")
    if not isinstance(ledgers, list) or sorted(r.get("site_id", "") for r in ledgers) != declared_sites:
        errors.append("site_campaign_energy_and_thermal_ledgers must cover all 9 scenario sites exactly once")
    else:
        for row in ledgers:
            sid = row["site_id"]
            factor = parse_nonneg_decimal_str(row["applied_thermal_rejection_coupling_factor"])
            if sid in ("earth-surface-rural-florida", "satellite-platform"):
                if factor != Decimal("0"):
                    errors.append(f"{sid}: applied thermal coupling factor must be 0")
            else:
                if factor != THERMAL_REJECTION_ELECTRICAL_COUPLING:
                    errors.append(f"{sid}: applied thermal coupling factor must be 0.08")

            pool_blk = row["pooled_bay_fab_01_13wk"]
            ded_blk = row["dedicated_work_order_slots_13wk"]
            for mode_label, blk in (("pooled", pool_blk), ("dedicated", ded_blk)):
                weeks = blk["weeks"]
                if [w["week_id"] for w in weeks] != list(CAMPAIGN_ALL_WEEK_IDS):
                    errors.append(f"{sid} {mode_label}: weeks must span P1, P2, W1..W11 (13 weeks)")
                for w in weeks:
                    e_w = parse_nonneg_decimal_str(w["electricity_kwh"])
                    th_w = parse_nonneg_decimal_str(w["thermal_rejection_kwh_th"])
                    ovh_w = parse_nonneg_decimal_str(w["thermal_coupling_overhead_kwh"])
                    cpl_w = parse_nonneg_decimal_str(w["coupled_electrical_kwh"])
                    if e_w != th_w:
                        errors.append(f"{sid} {mode_label} {w['week_id']}: first-law thermal != electricity")
                    if e_w + ovh_w != cpl_w:
                        errors.append(f"{sid} {mode_label} {w['week_id']}: elec + coupling != coupled")
                    if abs(ovh_w - e_w * factor) > Decimal("0.000002"):
                        errors.append(f"{sid} {mode_label} {w['week_id']}: coupling overhead != factor * elec")
                tot = blk["cumulative_13_week_totals"]
                e_t = parse_nonneg_decimal_str(tot["electricity_kwh"])
                th_t = parse_nonneg_decimal_str(tot["thermal_rejection_kwh_th"])
                ovh_t = parse_nonneg_decimal_str(tot["thermal_coupling_overhead_kwh"])
                cpl_t = parse_nonneg_decimal_str(tot["coupled_electrical_kwh"])
                if e_t != th_t or e_t + ovh_t != cpl_t:
                    errors.append(f"{sid} {mode_label}: 13-week total closure failed")
                if abs(ovh_t - e_t * factor) > Decimal("0.000002"):
                    errors.append(f"{sid} {mode_label}: 13-week total coupling != factor * elec")
                if weeks:
                    if weeks[-1]["cumulative_coupled_electrical_kwh"] != tot["coupled_electrical_kwh"]:
                        errors.append(f"{sid} {mode_label}: W11 cumulative coupled != 13-week total")

            if (
                pool_blk["cumulative_13_week_totals"]["electricity_kwh"]
                != ded_blk["cumulative_13_week_totals"]["electricity_kwh"]
                or pool_blk["cumulative_13_week_totals"]["coupled_electrical_kwh"]
                != ded_blk["cumulative_13_week_totals"]["coupled_electrical_kwh"]
            ):
                errors.append(f"{sid}: pooled vs dedicated 13-week cumulative energy must match exactly")

            env_blk = row["schedule_envelope_13wk_upper_bound"]
            env_e = parse_nonneg_decimal_str(env_blk["electricity_kwh"])
            env_ovh = parse_nonneg_decimal_str(env_blk["thermal_coupling_overhead_kwh"])
            env_cpl = parse_nonneg_decimal_str(env_blk["coupled_electrical_kwh"])
            if env_e + env_ovh != env_cpl:
                errors.append(f"{sid}: 13-week schedule envelope closure failed")

    # Verify honest 2-tier BOM boundary.
    bom_blk = obj.get("honest_two_tier_bom")
    if not isinstance(bom_blk, dict):
        errors.append("honest_two_tier_bom missing")
    else:
        policy = bom_blk.get("tier_boundary_policy") or {}
        if (
            policy.get("combined_tier1_plus_tier2_mass_kg") is not None
            or policy.get("tier1_and_tier2_never_blended") is not True
            or policy.get("tier1_r3_printed") is not False
            or policy.get("tier2_all_part_mass_kg_null") is not True
            or policy.get("tier2_all_print_authorized_false") is not True
            or policy.get("tier2_all_sterile_fluid_path_false") is not True
            or policy.get("zero_invented_r0_masses") is not True
        ):
            errors.append("honest_two_tier_bom.tier_boundary_policy violated")

        t1 = bom_blk.get("tier_1_quantified_r2_drone_filament_bom") or {}
        if (
            t1.get("readiness_tier") != "R2"
            or t1.get("r3_printed") is not False
            or t1.get("r4_tested") is not False
            or t1.get("r5_released") is not False
            or t1.get("measured_hardware_mass") is not False
            or t1.get("print_authorized") is not False
            or t1.get("cad_file_modified") is not False
            or len(t1.get("parts") or []) != 4
        ):
            errors.append("tier_1_quantified_r2_drone_filament_bom flags or part count invalid")
        for p in t1.get("parts") or []:
            if (
                p.get("readiness") != "R2"
                or p.get("r3_printed") is not False
                or p.get("measured") is not False
                or p.get("print_authorized") is not False
                or p.get("sterile_fluid_path") is not False
                or p.get("is_flight_part") is not False
            ):
                errors.append(f"Tier-1 part {p.get('part_id')!r} violates R2 unprinted boundary flags")
        unmod = t1.get("unmodeled_r0_drone_bom_placeholders_excluded_from_tier1") or {}
        if unmod.get("included_in_tier1_quantified_r2_totals") is not False:
            errors.append("unmodeled R0 drone BOM placeholders must be excluded from Tier-1 R2 totals")

        t2 = bom_blk.get("tier_2_unquantified_r0_cap_inc_concept_bom") or {}
        if (
            t2.get("readiness_tier") != "R0"
            or t2.get("mass_status") != TIER2_MASS_STATUS
            or t2.get("tier_2_total_mass_kg") is not None
            or t2.get("tier_2_spool_count") is not None
            or t2.get("print_authorized") is not False
            or t2.get("sterile_fluid_path") is not False
            or t2.get("fabrication_release") is not False
            or len(t2.get("parts") or []) != 10
        ):
            errors.append("tier_2_unquantified_r0_cap_inc_concept_bom summary violates null-mass/R0 boundary")
        for p in t2.get("parts") or []:
            if (
                p.get("readiness") != "R0"
                or p.get("part_mass_kg") is not None
                or p.get("part_mass_g") is not None
                or p.get("scrap_allowance_kg") is not None
                or p.get("spool_count") is not None
                or p.get("mass_status") != TIER2_MASS_STATUS
                or p.get("print_authorized") is not False
                or p.get("sterile_fluid_path") is not False
                or p.get("fabrication_release") is not False
                or p.get("r3_printed") is not False
                or p.get("cad_model_exists") is not False
            ):
                errors.append(
                    f"Tier-2 R0 part {p.get('part_id')!r} must have part_mass_kg=null, "
                    f"mass_status={TIER2_MASS_STATUS!r}, print_authorized=false, sterile_fluid_path=false"
                )

    try:
        reject_private_location_data(obj, "workshopCampaignBomV1")
    except ConfigError as exc:
        errors.append(str(exc))
    return errors


def write_workshop_campaign_bom_v1(doc: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF workshop-campaign-energy-and-bom-rollup/1 JSON to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_json_bytes(doc)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def write_workshop_campaign_bom_v1_outputs(doc: dict[str, Any], output_dir: str | Path) -> Path:
    """Write canonical result.json (workshop-campaign-energy-and-bom-rollup/1) into output_dir."""
    destination = Path(output_dir)
    _check_safe_output_path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    result_path = destination / "result.json"
    _check_safe_output_path(result_path)
    result_path.write_bytes(canonical_json_bytes(doc))
    return result_path


def _cmd_emit(args: argparse.Namespace) -> int:
    root = Path(args.root)
    doc = build_workshop_campaign_bom_v1(
        root,
        scenario_path=args.scenario,
        task_assignments_path=args.task_assignments,
        site_summary_path=args.site_summary,
        counterfactual_path=args.counterfactual_cap_inc,
        energy_thermal_overlay_path=args.energy_thermal_overlay,
    )
    out = write_workshop_campaign_bom_v1(doc, args.out)
    raw = out.read_bytes()
    print(f"Wrote {out} ({len(raw)} bytes, sha256={sha256_bytes(raw)})")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root)
    scen_path = Path(args.scenario)
    ta_path = Path(args.task_assignments)
    ss_path = Path(args.site_summary)
    cf_path = Path(args.counterfactual_cap_inc)
    ov_path = Path(args.energy_thermal_overlay)
    out_path = Path(args.out)

    pin_checks = (
        ("scenario.json", scen_path, PINNED_SCENARIO_V7_BYTES, PINNED_SCENARIO_V7_SHA256),
        ("hub/task-assignments.csv", ta_path, PINNED_PHASE3_S7_TASK_ASSIGNMENTS_BYTES, PINNED_PHASE3_S7_TASK_ASSIGNMENTS_SHA256),
        ("hub/site-summary.csv", ss_path, PINNED_PHASE3_S7_SITE_SUMMARY_BYTES, PINNED_PHASE3_S7_SITE_SUMMARY_SHA256),
        ("hub/counterfactual-cap-inc.csv", cf_path, PINNED_PHASE3_S7_COUNTERFACTUAL_BYTES, PINNED_PHASE3_S7_COUNTERFACTUAL_SHA256),
        ("hub/energy-thermal-overlay.csv", ov_path, PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_BYTES, PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256),
    )
    for label, path, exp_bytes, exp_sha in pin_checks:
        raw = path.read_bytes()
        if len(raw) != exp_bytes or sha256_bytes(raw) != exp_sha:
            raise ConfigError(
                f"vendored {label} pin mismatch: got {len(raw)} B / {sha256_bytes(raw)}, "
                f"expected {exp_bytes} B / {exp_sha}"
            )

    contrib_path = root / "examples/settlement-007/operations-contribution.json"
    if contrib_path.is_file():
        contrib_raw = contrib_path.read_bytes()
        if (
            len(contrib_raw) != PINNED_OPERATIONS_CONTRIBUTION_V7_BYTES
            or sha256_bytes(contrib_raw) != PINNED_OPERATIONS_CONTRIBUTION_V7_SHA256
        ):
            raise ConfigError("frozen Phase-2 examples/settlement-007/operations-contribution.json pin mismatch")

    rebuilt = canonical_json_bytes(
        build_workshop_campaign_bom_v1(
            root,
            scenario_path=scen_path,
            task_assignments_path=ta_path,
            site_summary_path=ss_path,
            counterfactual_path=cf_path,
            energy_thermal_overlay_path=ov_path,
        )
    )
    committed = out_path.read_bytes()
    if rebuilt != committed:
        raise ConfigError(
            f"DRIFT in {out_path}: committed={sha256_bytes(committed)}, rebuilt={sha256_bytes(rebuilt)}"
        )
    scenario, scenario_sha, _ = _load_and_verify_scenario_v7(scen_path)
    committed_obj, _ = load_strict_json(out_path)
    errors = validate_workshop_campaign_bom_v1(committed_obj, scenario, scenario_sha)
    if errors:
        raise ConfigError("invalid workshop-campaign-energy-and-bom-rollup.json: " + "; ".join(errors))
    p3_tot = committed_obj["phase3_hub_reconciliation"]["phase3_recurring_fab_bay_study_totals"][
        "total_allocated_fab_bay_hours_per_week"
    ]
    t1_gross = committed_obj["portfolio_summary"]["tier_1_r2_per_atmospheric_site_13wk_gross_grams"]
    t2_cnt = committed_obj["portfolio_summary"]["tier_2_r0_active_cap_inc_part_count"]
    print(
        f"OK: workshop-campaign-bom-v1={sha256_bytes(committed)[:12]} ({len(committed)} B, "
        f"schema={committed_obj['schema']}, fab_bay={p3_tot} h/wk, displacement=0, "
        f"tier1_13wk_gross={t1_gross} g/site, tier2_r0_null_parts={t2_cnt})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    root = default_data_root()
    parser = argparse.ArgumentParser(
        prog="open_construction_equipment.workshop_campaign_bom_v1",
        description=(
            "Emit or verify settlement-007 13-week workshop campaign energy/thermal "
            "and honest 2-tier BOM rollup."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd_name, fn in (("emit", _cmd_emit), ("check", _cmd_check)):
        p = sub.add_parser(cmd_name)
        p.add_argument("--root", type=Path, default=root)
        p.add_argument("--scenario", type=Path, default=root / "examples/settlement-007/scenario.json")
        p.add_argument(
            "--task-assignments",
            type=Path,
            default=root / "examples/settlement-007/hub/task-assignments.csv",
        )
        p.add_argument(
            "--site-summary",
            type=Path,
            default=root / "examples/settlement-007/hub/site-summary.csv",
        )
        p.add_argument(
            "--counterfactual-cap-inc",
            type=Path,
            default=root / "examples/settlement-007/hub/counterfactual-cap-inc.csv",
        )
        p.add_argument(
            "--energy-thermal-overlay",
            type=Path,
            default=root / "examples/settlement-007/hub/energy-thermal-overlay.csv",
        )
        p.add_argument(
            "--out",
            type=Path,
            default=root / "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json",
        )
        p.set_defaults(func=fn)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ConfigError, ContractError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


__all__ = [
    "CAMPAIGN_ACTIVE_WEEK_IDS",
    "CAMPAIGN_ALL_WEEK_IDS",
    "CAMPAIGN_PRE_BUILD_WEEK_IDS",
    "CAMPAIGN_TOTAL_DAYS",
    "CAMPAIGN_TOTAL_WEEKS",
    "DRONE_R2_PART_METADATA",
    "PINNED_DRONE_READINESS_BYTES",
    "PINNED_DRONE_READINESS_SHA256",
    "PINNED_DRONE_S7_SPC_LIP_TRADE_BYTES",
    "PINNED_DRONE_S7_SPC_LIP_TRADE_SHA256",
    "PINNED_OPERATIONS_CONTRIBUTION_V7_BYTES",
    "PINNED_OPERATIONS_CONTRIBUTION_V7_SHA256",
    "PINNED_PHASE3_S7_ALLOCATION_JSON_BYTES",
    "PINNED_PHASE3_S7_ALLOCATION_JSON_SHA256",
    "PINNED_PHASE3_S7_COUNTERFACTUAL_BYTES",
    "PINNED_PHASE3_S7_COUNTERFACTUAL_SHA256",
    "PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_BYTES",
    "PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256",
    "PINNED_PHASE3_S7_SITE_SUMMARY_BYTES",
    "PINNED_PHASE3_S7_SITE_SUMMARY_SHA256",
    "PINNED_PHASE3_S7_TASK_ASSIGNMENTS_BYTES",
    "PINNED_PHASE3_S7_TASK_ASSIGNMENTS_SHA256",
    "STANDARD_FILAMENT_SPOOL_GRAMS",
    "STANDARD_FILAMENT_SPOOL_KG",
    "TAG_ENCLOSURE_LIP_TRADE_BOUNDS",
    "THERMAL_REJECTION_ELECTRICAL_COUPLING",
    "TIER1_SCRAP_PURGE_FRACTION",
    "TIER2_MASS_STATUS",
    "WORKSHOP_CAMPAIGN_BOM_V1_GENERATED_BY",
    "WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA",
    "WORKSHOP_CAMPAIGN_BOM_V1_SCHEMA_VERSION",
    "build_workshop_campaign_bom_v1",
    "canonical_json",
    "canonical_json_bytes",
    "main",
    "validate_workshop_campaign_bom_v1",
    "write_workshop_campaign_bom_v1",
    "write_workshop_campaign_bom_v1_outputs",
]


if __name__ == "__main__":
    raise SystemExit(main())

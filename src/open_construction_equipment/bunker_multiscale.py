# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib multi-scale bunker parametric sizing, code-gated habitable study & dispersed rural logistics.

Covers isolated mini (12 m^2), medium (100 m^2), and mansion-scale (600 m^2 single- and
two-level) bunkers while keeping legacy BUNKER-01 (projects/bunker01/) strictly untouched
and non-habitable. All outputs are SIMULATED_UNREVIEWED concept engineering screens with
zero construction, occupancy, blasting, excavation, or procurement authority.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

from .config import ConfigError
from .engineering import STANDARD_GRAVITY_MPS2
from .geohazard_rural import reject_private_location_data

BUNKER_MULTISCALE_SCHEMA_VERSION = "1.0.0"
SCALE_IDS: tuple[str, ...] = (
    "MINI_12M2",
    "MEDIUM_100M2",
    "MANSION_600M2_1L",
    "MANSION_600M2_2L",
)
EXCAVATION_MODES: tuple[str, ...] = ("benched", "shored")

# Synchronized with acms_v2_rig0.py & acms_v2_compiler.py Hoyt-Clemence allowable uplift anchor capacity:
# Q_ult = 23/m * 16 kNm = 368.0 kN -> 0.68 uplift = 250.24 kN ult -> FS=2.0 allowable = 125.12 kN
HELICAL_ANCHOR_ALLOWABLE_UPLIFT_KN = 125.12
HELICAL_ANCHOR_ULTIMATE_UPLIFT_KN = 250.24

# Reference excavator reach & battery capabilities
OCE_EXC_01_MAX_DEPTH_M = 2.50
OCE_EXC_DEEP_01_MAX_DEPTH_M = 4.85
OCE_EXC_DEEP_01_MAX_REACH_M = 7.20
OCE_EXC_DEEP_01_USABLE_KWH = 91.80  # 120 kWh * 0.85 DoD * 0.90 discharge efficiency


@dataclass(frozen=True)
class BunkerScalePreset:
    scale_id: str
    title: str
    internal_length_m: float
    internal_width_m: float
    storey_clear_height_m: float
    levels: int
    wall_thickness_m: float
    floor_thickness_m: float
    mid_slab_thickness_m: float
    roof_thickness_m: float
    soil_cover_m: float
    working_space_m: float
    drainage_bed_m: float
    outer_gallery_width_m: float
    has_service_spine: bool
    design_water_head_m: float
    default_habitable_study_applicable: bool
    bunker01_baseline_match: bool


SCALE_PRESETS: dict[str, BunkerScalePreset] = {
    "MINI_12M2": BunkerScalePreset(
        scale_id="MINI_12M2",
        title="Isolated Mini Utility Bunker (12 m^2, BUNKER-01 Geometry Reference)",
        internal_length_m=4.0,
        internal_width_m=3.0,
        storey_clear_height_m=2.4,
        levels=1,
        wall_thickness_m=0.25,
        floor_thickness_m=0.25,
        mid_slab_thickness_m=0.0,
        roof_thickness_m=0.30,
        soil_cover_m=0.50,
        working_space_m=0.75,
        drainage_bed_m=0.20,
        outer_gallery_width_m=0.0,
        has_service_spine=False,
        design_water_head_m=1.20,
        default_habitable_study_applicable=False,
        bunker01_baseline_match=True,
    ),
    "MEDIUM_100M2": BunkerScalePreset(
        scale_id="MEDIUM_100M2",
        title="Medium Rural Bunker (100 m^2, Single-Level)",
        internal_length_m=12.5,
        internal_width_m=8.0,
        storey_clear_height_m=2.8,
        levels=1,
        wall_thickness_m=0.35,
        floor_thickness_m=0.35,
        mid_slab_thickness_m=0.0,
        roof_thickness_m=0.40,
        soil_cover_m=1.00,
        working_space_m=1.00,
        drainage_bed_m=0.35,
        outer_gallery_width_m=0.0,
        has_service_spine=True,
        design_water_head_m=1.80,
        default_habitable_study_applicable=True,
        bunker01_baseline_match=False,
    ),
    "MANSION_600M2_1L": BunkerScalePreset(
        scale_id="MANSION_600M2_1L",
        title="Mansion-Scale Single-Level Bunker (600 m^2 + 2.0 m Outer Gallery)",
        internal_length_m=30.0,
        internal_width_m=20.0,
        storey_clear_height_m=3.2,
        levels=1,
        wall_thickness_m=0.45,
        floor_thickness_m=0.45,
        mid_slab_thickness_m=0.0,
        roof_thickness_m=0.50,
        soil_cover_m=1.20,
        working_space_m=1.00,
        drainage_bed_m=0.40,
        outer_gallery_width_m=2.0,
        has_service_spine=True,
        design_water_head_m=2.00,
        default_habitable_study_applicable=True,
        bunker01_baseline_match=False,
    ),
    "MANSION_600M2_2L": BunkerScalePreset(
        scale_id="MANSION_600M2_2L",
        title="Mansion-Scale Two-Level Bunker (600 m^2 Gross: 2x 300 m^2 + Lift & Dual Stairs)",
        internal_length_m=20.0,
        internal_width_m=15.0,
        storey_clear_height_m=3.0,
        levels=2,
        wall_thickness_m=0.45,
        floor_thickness_m=0.50,
        mid_slab_thickness_m=0.30,
        roof_thickness_m=0.50,
        soil_cover_m=1.20,
        working_space_m=1.00,
        drainage_bed_m=0.40,
        outer_gallery_width_m=2.0,
        has_service_spine=True,
        design_water_head_m=3.50,
        default_habitable_study_applicable=True,
        bunker01_baseline_match=False,
    ),
}

HABITABLE_CODE_GATES: tuple[dict[str, str], ...] = (
    {
        "gateId": "HG-01",
        "topic": "Dual Remote Means of Egress (IRC R311 / IBC Ch. 10)",
        "requirement": "Two physically separated exits spaced >= D/2 (or >= D/3 with NFPA 13/13D sprinklers); min 0.914 m stair width & illuminated exit signs.",
        "status": "UNRESOLVED_AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "HG-02",
        "topic": "Smoke Control, Fire Separation & Underground Detection",
        "requirement": "Interconnected smoke/CO/heat alarms, 2-hour fire-rated mechanical/BESS barrier, smoke relief shaft/damper, and fire-department access plan.",
        "status": "UNRESOLVED_AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "HG-03",
        "topic": "Continuous Mechanical Ventilation, ERV & Dehumidification (ASHRAE 62.2)",
        "requirement": "Dedicated filtered outdoor air supply, heat/energy recovery ventilation, below-grade dehumidification, and active sub-slab radon depressurization.",
        "status": "UNRESOLVED_AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "HG-04",
        "topic": "Emergency Power, Egress Lighting & Zero Indoor Combustion (NEC Art. 700/702)",
        "requirement": "72-hour critical-load LFP backup with automatic transfer, exterior-only generator siting (>= 6 m from air intakes), and UL 9540A BESS thermal enclosure.",
        "status": "UNRESOLVED_AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "HG-05",
        "topic": "Duplex Active Dewatering & Hydrostatic Uplift Certification",
        "requirement": "Duty/standby sump pumps with battery backup, high-water alarm, PE-stamped waterproofing & buoyancy anchor proof testing.",
        "status": "UNRESOLVED_AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "HG-06",
        "topic": "Potable Water, Sanitation & Sewage Ejector Lift Station",
        "requirement": "County health-department septic/leach-field permit, duplex macerator/sewage lift basin with dual check valves, and backflow-protected potable supply.",
        "status": "UNRESOLVED_AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "HG-07",
        "topic": "Geotechnical Investigation, Shoring Design & OSHA Subpart P",
        "requirement": "Site soil borings, groundwater monitoring, PE-designed shoring for cuts > 1.52 m (5 ft) or > 6.1 m (20 ft), and competent-person daily inspection.",
        "status": "UNRESOLVED_AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "HG-08",
        "topic": "Building Permit, Structural PE Stamp & Certificate of Occupancy (CO)",
        "requirement": "Full county/state building permit issuance, third-party special inspections (rebar/concrete/waterproofing), and signed Certificate of Occupancy prior to habitation.",
        "status": "UNRESOLVED_AHJ_CONFIRMATION_REQUIRED",
    },
)

UNINCORPORATED_AHJ_CHECKLIST: tuple[dict[str, str], ...] = (
    {
        "checkId": "AHJ-01",
        "authority": "County Building & Planning Department",
        "scope": "Grading permit, structural building permit (required for habitable dwellings even in most unincorporated counties), and setback verification.",
        "finding": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "checkId": "AHJ-02",
        "authority": "County Property Valuation Office / State Department of Revenue",
        "scope": "Real-property improvement valuation (unincorporated avoids city/municipal tax, NOT county, school-district, or fire/water special-district property tax).",
        "finding": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "checkId": "AHJ-03",
        "authority": "County Environmental Health Department",
        "scope": "Well drilling permit, soil percolation test, septic tank & drain-field approval (mandatory before residential electrical meter release in most counties).",
        "finding": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "checkId": "AHJ-04",
        "authority": "State Environmental Agency / EPA NPDES",
        "scope": "Stormwater Pollution Prevention Plan (SWPPP) & Construction General Permit triggered when total land disturbance >= 4,047 m^2 (1.0 acre).",
        "finding": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "checkId": "AHJ-05",
        "authority": "County Road Commission / State DOT",
        "scope": "Driveway culvert permit, posted bridge weight limits (10-20 t rural timber/county bridges vs 36.3 t federal interstate), and oversize/overweight haul bond.",
        "finding": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "checkId": "AHJ-06",
        "authority": "State Mining & Reclamation Division / Mineral Title Review",
        "scope": "Severed vs. fee-simple mineral-rights title verification and incidental-excavation vs. surface-mining quarry permit threshold before off-site spoil sales.",
        "finding": "AHJ_CONFIRMATION_REQUIRED",
    },
)


def _r(val: float, digits: int = 4) -> float:
    return round(float(val), digits) + 0.0


def _check_positive(val: Any, label: str, *, allow_zero: bool = False, upper: float | None = None) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ConfigError(f"{label} must be a finite real number")
    num = float(val)
    if allow_zero:
        if num < 0.0:
            raise ConfigError(f"{label} must be >= 0")
    elif num <= 0.0:
        raise ConfigError(f"{label} must be > 0")
    if upper is not None and num > upper:
        raise ConfigError(f"{label} must be <= {upper}")
    return num


def size_bunker_scale(
    scale_id: str,
    *,
    excavation_mode: str = "benched",
    bench_slope_h_to_v: float = 1.0,
    soil_unit_weight_kn_m3: float = 19.0,
    concrete_waste_fraction: float = 0.05,
    waterproofing_waste_fraction: float = 0.10,
    loose_bulking_factor: float = 1.25,
    compacted_to_insitu_ratio: float = 0.90,
) -> dict[str, Any]:
    """Deterministically size one multi-scale bunker preset in pure SI units."""
    if scale_id not in SCALE_PRESETS:
        raise ConfigError(f"unknown bunker scale_id {scale_id!r}; expected one of {SCALE_IDS}")
    if excavation_mode not in EXCAVATION_MODES:
        raise ConfigError(f"excavation_mode must be one of {EXCAVATION_MODES}, got {excavation_mode!r}")
    bench_slope_h_to_v = _check_positive(bench_slope_h_to_v, "bench_slope_h_to_v", allow_zero=True, upper=3.0)
    soil_unit_weight_kn_m3 = _check_positive(soil_unit_weight_kn_m3, "soil_unit_weight_kn_m3", upper=30.0)
    concrete_waste_fraction = _check_positive(concrete_waste_fraction, "concrete_waste_fraction", allow_zero=True, upper=0.5)
    waterproofing_waste_fraction = _check_positive(
        waterproofing_waste_fraction, "waterproofing_waste_fraction", allow_zero=True, upper=0.5
    )
    loose_bulking_factor = _check_positive(loose_bulking_factor, "loose_bulking_factor", upper=2.0)
    compacted_to_insitu_ratio = _check_positive(compacted_to_insitu_ratio, "compacted_to_insitu_ratio", upper=1.2)

    p = SCALE_PRESETS[scale_id]
    internal_floor_area_m2 = p.internal_length_m * p.internal_width_m * p.levels
    internal_volume_m3 = internal_floor_area_m2 * p.storey_clear_height_m
    inner_total_height_m = p.levels * p.storey_clear_height_m + (p.levels - 1) * p.mid_slab_thickness_m
    ext_length_m = p.internal_length_m + 2.0 * p.wall_thickness_m
    ext_width_m = p.internal_width_m + 2.0 * p.wall_thickness_m
    ext_height_m = p.floor_thickness_m + inner_total_height_m + p.roof_thickness_m
    ext_footprint_m2 = ext_length_m * ext_width_m
    ext_perimeter_m = 2.0 * (ext_length_m + ext_width_m)

    # Outer inspectable perimeter drainage gallery (2.0 m clear + 0.25 m outer retaining lining) for mansion scales
    gallery_wall_t_m = 0.25 if p.outer_gallery_width_m > 0.0 else 0.0
    gallery_outer_l_m = ext_length_m + 2.0 * (p.outer_gallery_width_m + gallery_wall_t_m)
    gallery_outer_w_m = ext_width_m + 2.0 * (p.outer_gallery_width_m + gallery_wall_t_m)
    pad_footprint_m2 = gallery_outer_l_m * gallery_outer_w_m

    # Excavation pit bottom & top geometry (benched 1:1 prismoid vs vertical shored secant/soldier-pile cut)
    excavation_depth_m = p.drainage_bed_m + ext_height_m + p.soil_cover_m
    pit_bottom_l_m = gallery_outer_l_m + 2.0 * p.working_space_m
    pit_bottom_w_m = gallery_outer_w_m + 2.0 * p.working_space_m
    pit_bottom_area_m2 = pit_bottom_l_m * pit_bottom_w_m

    if excavation_mode == "benched":
        # Match BUNKER-01 exact vertical rectangular cut when bench_slope_h_to_v == 0,
        # otherwise realistic OSHA Type B 1:1 benched side slopes (prismoidal volume).
        effective_slope = bench_slope_h_to_v
        pit_top_l_m = pit_bottom_l_m + 2.0 * effective_slope * excavation_depth_m
        pit_top_w_m = pit_bottom_w_m + 2.0 * effective_slope * excavation_depth_m
        pit_top_area_m2 = pit_top_l_m * pit_top_w_m
        bank_excavation_m3 = (excavation_depth_m / 3.0) * (
            pit_bottom_area_m2 + pit_top_area_m2 + math.sqrt(pit_bottom_area_m2 * pit_top_area_m2)
        )
        shoring_wall_face_m2 = 0.0
    else:
        pit_top_l_m = pit_bottom_l_m
        pit_top_w_m = pit_bottom_w_m
        pit_top_area_m2 = pit_bottom_area_m2
        bank_excavation_m3 = pit_bottom_area_m2 * excavation_depth_m
        shoring_wall_face_m2 = 2.0 * (pit_bottom_l_m + pit_bottom_w_m) * excavation_depth_m

    # Also compute exact rectangular BUNKER-01-convention cut volume for direct traceability
    rect_cut_m3 = pit_bottom_area_m2 * excavation_depth_m
    loose_spoil_m3 = bank_excavation_m3 * loose_bulking_factor

    # Structural displacement, drainage bed, and engineered backfill volume
    structure_displaced_m3 = pad_footprint_m2 * ext_height_m
    drainage_stone_m3 = pit_bottom_area_m2 * p.drainage_bed_m + ext_perimeter_m * 0.45 * 0.45
    backfill_compacted_m3 = max(0.0, bank_excavation_m3 - structure_displaced_m3 - pit_bottom_area_m2 * p.drainage_bed_m)
    backfill_bank_needed_m3 = backfill_compacted_m3 / compacted_to_insitu_ratio
    backfill_loose_needed_m3 = backfill_bank_needed_m3 * loose_bulking_factor
    excess_bank_m3 = max(0.0, bank_excavation_m3 - backfill_bank_needed_m3)
    excess_loose_m3 = excess_bank_m3 * loose_bulking_factor

    # Concrete quantities (base mat, exterior walls, roof slab, intermediate slab, outer gallery, lift/stairs)
    base_mat_m3 = pad_footprint_m2 * p.floor_thickness_m
    roof_slab_m3 = ext_footprint_m2 * p.roof_thickness_m
    ext_walls_m3 = (ext_footprint_m2 - p.internal_length_m * p.internal_width_m) * inner_total_height_m
    mid_slab_m3 = (p.internal_length_m * p.internal_width_m * p.mid_slab_thickness_m * (p.levels - 1))
    gallery_walls_m3 = (
        (pad_footprint_m2 - (ext_length_m + 2.0 * p.outer_gallery_width_m) * (ext_width_m + 2.0 * p.outer_gallery_width_m))
        * (inner_total_height_m * 0.85)
        if p.outer_gallery_width_m > 0.0
        else 0.0
    )
    # Interior columns/spine/egress core allowance (zero for MINI_12M2 to match BUNKER-01 17.6625 m^3)
    core_concrete_m3 = 0.0 if p.bunker01_baseline_match else (
        (12.0 if p.levels == 1 else 28.0) * (internal_floor_area_m2 / 600.0) + (6.0 if p.has_service_spine else 0.0)
    )
    concrete_net_m3 = base_mat_m3 + roof_slab_m3 + ext_walls_m3 + mid_slab_m3 + gallery_walls_m3 + core_concrete_m3
    concrete_gross_m3 = concrete_net_m3 * (1.0 + concrete_waste_fraction)

    # Rebar (~115 kg/m^3 typical buried heavy RC) and alternative ACMS-V2 PT strand (~10% mass of rebar)
    rebar_mass_t = (concrete_net_m3 * 115.0) / 1000.0
    pt_strand_equivalent_t = (concrete_net_m3 * 12.5) / 1000.0
    structural_steel_t = (0.35 if p.bunker01_baseline_match else 0.014 * internal_floor_area_m2)

    # Waterproofing, waterstops, geotextile, and rigid XPS insulation
    waterproofing_net_m2 = ext_footprint_m2 * 2.0 + ext_perimeter_m * ext_height_m
    if p.outer_gallery_width_m > 0.0:
        waterproofing_net_m2 += 2.0 * (gallery_outer_l_m + gallery_outer_w_m) * (inner_total_height_m * 0.85)
    waterproofing_gross_m2 = waterproofing_net_m2 * (1.0 + waterproofing_waste_fraction)
    waterstop_length_m = 2.0 * ext_perimeter_m + (ext_perimeter_m if p.levels > 1 else 0.0)
    geotextile_area_m2 = waterproofing_gross_m2 * 1.15 + pit_bottom_area_m2
    xps_insulation_m2 = ext_footprint_m2 + ext_perimeter_m * ext_height_m

    # Structural/geotechnical screening: at-rest lateral earth pressure K0=0.50 + hydrostatic + 10 kPa surcharge
    k0 = 0.50
    surcharge_kpa = 10.0
    earth_lat_base_kpa = k0 * (soil_unit_weight_kn_m3 * excavation_depth_m + surcharge_kpa)
    hydro_lat_base_kpa = (STANDARD_GRAVITY_MPS2 * 1000.0 * p.design_water_head_m) / 1000.0
    peak_wall_lateral_kpa = earth_lat_base_kpa + hydro_lat_base_kpa

    # Hydrostatic buoyancy uplift & reconciled allowable helical uplift anchors (125.12 kN allowable each)
    buoyancy_uplift_kn = hydro_lat_base_kpa * pad_footprint_m2
    factored_uplift_demand_kn = 1.50 * buoyancy_uplift_kn
    structure_dead_weight_kn = (concrete_net_m3 * 2400.0 * STANDARD_GRAVITY_MPS2) / 1000.0
    cover_weight_kn = (ext_footprint_m2 * p.soil_cover_m * soil_unit_weight_kn_m3)
    net_anchor_demand_kn = max(0.0, factored_uplift_demand_kn - 0.90 * structure_dead_weight_kn)
    # For mansion/medium bunkers with high water table, size anchors for full 1.5x buoyancy envelope (construction empty case!)
    helical_anchor_count = max(4, math.ceil(factored_uplift_demand_kn / HELICAL_ANCHOR_ALLOWABLE_UPLIFT_KN))
    anchor_allowable_total_kn = helical_anchor_count * HELICAL_ANCHOR_ALLOWABLE_UPLIFT_KN
    uplift_sf_anchors_only = anchor_allowable_total_kn / max(1e-6, buoyancy_uplift_kn)
    uplift_sf_with_dead_and_cover = (anchor_allowable_total_kn + structure_dead_weight_kn + cover_weight_kn) / max(1e-6, buoyancy_uplift_kn)

    # Equipment reach & excavation cycle screening
    exc01_shortfall_m = max(0.0, excavation_depth_m - OCE_EXC_01_MAX_DEPTH_M)
    exc_deep_single_bench_ok = excavation_depth_m <= OCE_EXC_DEEP_01_MAX_DEPTH_M
    exc_deep_staged_ramp_required = excavation_depth_m > OCE_EXC_DEEP_01_MAX_DEPTH_M
    # Realistic excavation fleet rate: 45 m^3/h bank per OCE-EXC-DEEP-01 (1 unit mini/medium, 2 units mansion)
    recommended_deep_excavators = 1 if internal_floor_area_m2 <= 150.0 else 2
    excavation_hours = bank_excavation_m3 / (45.0 * recommended_deep_excavators)
    excavation_energy_kwh = bank_excavation_m3 * 1.15  # ~1.15 kWh/m^3 electric dig+swing+load (120 m^3 -> 138 kWh)
    deep_exc_charges_required = math.ceil(excavation_energy_kwh / OCE_EXC_DEEP_01_USABLE_KWH)

    # Separate explicitly code-gated habitable-dwelling study (medium & mansion scales)
    diag_m = math.hypot(p.internal_length_m, p.internal_width_m)
    if p.default_habitable_study_applicable:
        design_occupants = max(4, min(20, int(round(internal_floor_area_m2 / 35.0))))
        # ASHRAE 62.2 proxy: 3.5 L/s per occupant + 0.15 L/s per m^2
        outdoor_air_ls = round(design_occupants * 3.5 + internal_floor_area_m2 * 0.15, 1)
        dehumid_liters_day = round(max(25.0, internal_floor_area_m2 * 0.18 + design_occupants * 2.5), 1)
        critical_load_kw = round(1.8 + internal_floor_area_m2 * 0.006, 2)
        backup_72h_kwh = round(critical_load_kw * 72.0 / 0.85, 1)  # 85% usable DoD LFP
        habitable_study: dict[str, Any] = {
            "applicable": True,
            "occupancyClass": "CODE_GATED_HABITABLE_STUDY_ONLY",
            "occupancyAuthorized": False,
            "certificateOfOccupancyObtained": False,
            "ahjApprovalObtained": False,
            "designOccupantProxyCount": design_occupants,
            "dualRemoteEgress": {
                "exitCountRequired": 2,
                "floorDiagonal_m": _r(diag_m, 2),
                "minExitSeparationUnsprinklered_m": _r(diag_m * 0.50, 2),
                "minExitSeparationSprinklered_m": _r(diag_m / 3.0, 2),
                "minClearStairWidth_m": 0.914 if internal_floor_area_m2 <= 150.0 else 1.118,
                "smokeReliefShaftIncluded": True,
            },
            "ventilationAndDehumidification": {
                "continuousOutdoorAir_L_per_s": outdoor_air_ls,
                "ervSensibleRecoveryTarget_pct": 80.0,
                "dehumidificationCapacity_L_per_day": dehumid_liters_day,
                "subSlabRadonMitigationRequired": True,
                "multiGasMonitoring": ["O2", "CO", "CO2", "CH4", "Radon"],
            },
            "emergencyPowerAndWaterSanitation": {
                "criticalLoadAverage_kW": critical_load_kw,
                "lfpBackup72hNominal_kWh": backup_72h_kwh,
                "lfp30kWhPacksRequired": math.ceil(backup_72h_kwh / 30.0),
                "duplexSumpPumps_kW_each": 1.5 if internal_floor_area_m2 <= 150.0 else 2.5,
                "sewageEjectorLiftStationRequired": True,
                "indoorCombustionProhibited": True,
            },
            "requiredCodeGates": list(HABITABLE_CODE_GATES),
        }
    else:
        habitable_study = {
            "applicable": False,
            "occupancyClass": "NON_HABITABLE_UTILITY_ONLY",
            "occupancyAuthorized": False,
            "certificateOfOccupancyObtained": False,
            "ahjApprovalObtained": False,
            "notice": "MINI_12M2 preserves the BUNKER-01 strictly non-habitable civilian utility-enclosure scope; habitation, sleeping, or shelter use is prohibited.",
            "requiredCodeGates": [],
        }

    return {
        "scaleId": p.scale_id,
        "title": p.title,
        "bunker01BaselineGeometryMatch": p.bunker01_baseline_match,
        "excavationMode": excavation_mode,
        "geometry": {
            "internalLength_m": p.internal_length_m,
            "internalWidth_m": p.internal_width_m,
            "storeyClearHeight_m": p.storey_clear_height_m,
            "levels": p.levels,
            "internalFloorArea_m2": _r(internal_floor_area_m2, 2),
            "internalVolume_m3": _r(internal_volume_m3, 2),
            "externalLength_m": _r(ext_length_m, 3),
            "externalWidth_m": _r(ext_width_m, 3),
            "externalHeight_m": _r(ext_height_m, 3),
            "outerDrainageGalleryWidth_m": p.outer_gallery_width_m,
            "padOuterLength_m": _r(gallery_outer_l_m, 3),
            "padOuterWidth_m": _r(gallery_outer_w_m, 3),
            "hasInternalServiceSpine": p.has_service_spine,
            "soilCover_m": p.soil_cover_m,
            "excavationDepth_m": _r(excavation_depth_m, 3),
            "pitBottomLength_m": _r(pit_bottom_l_m, 3),
            "pitBottomWidth_m": _r(pit_bottom_w_m, 3),
            "pitTopLength_m": _r(pit_top_l_m, 3),
            "pitTopWidth_m": _r(pit_top_w_m, 3),
            "landDisturbanceArea_m2": _r(
                pit_top_area_m2 + 2.0 * (pit_top_l_m + pit_top_w_m) * 4.0 + (loose_spoil_m3 / 2.5), 1
            ),
            "triggersSwpppOneAcre": (
                pit_top_area_m2 + 2.0 * (pit_top_l_m + pit_top_w_m) * 4.0 + (loose_spoil_m3 / 2.5)
            ) >= 4047.0,
        },
        "earthworks": {
            "bankExcavationVolume_m3": _r(bank_excavation_m3, 2),
            "rectangularCutReference_m3": _r(rect_cut_m3, 2),
            "looseSpoilVolume_m3": _r(loose_spoil_m3, 2),
            "compactedBackfillVolume_m3": _r(backfill_compacted_m3, 2),
            "backfillBankEquivalent_m3": _r(backfill_bank_needed_m3, 2),
            "backfillLooseRequired_m3": _r(backfill_loose_needed_m3, 2),
            "excessBankSpoil_m3": _r(excess_bank_m3, 2),
            "excessLooseSpoil_m3": _r(excess_loose_m3, 2),
            "shoringWallFaceArea_m2": _r(shoring_wall_face_m2, 2),
            "drainageStoneVolume_m3": _r(drainage_stone_m3, 2),
        },
        "structuralAndEnvelopeQuantities": {
            "concreteNet_m3": _r(concrete_net_m3, 2),
            "concreteGrossWithWaste_m3": _r(concrete_gross_m3, 2),
            "rebarConventional_t": _r(rebar_mass_t, 3),
            "ptStrandAcmsV2Equivalent_t": _r(pt_strand_equivalent_t, 3),
            "structuralSteelAndEmbeds_t": _r(structural_steel_t, 3),
            "waterproofingNet_m2": _r(waterproofing_net_m2, 2),
            "waterproofingGrossWithWaste_m2": _r(waterproofing_gross_m2, 2),
            "waterstopLength_m": _r(waterstop_length_m, 2),
            "geotextileFleece_m2": _r(geotextile_area_m2, 2),
            "xpsRigidInsulation_m2": _r(xps_insulation_m2, 2),
            "accessHatchesCount": 1 if p.bunker01_baseline_match else 2,
            "blastOrHeavyBulkheadDoorsCount": 0 if p.bunker01_baseline_match else (2 if p.levels == 1 else 3),
            "peakWallLateralPressure_kPa": _r(peak_wall_lateral_kpa, 2),
            "designWaterTableHead_m": p.design_water_head_m,
            "hydrostaticBuoyancyUplift_kN": _r(buoyancy_uplift_kn, 1),
            "structureDeadWeight_kN": _r(structure_dead_weight_kn, 1),
            "netAnchorDemandAfterDeadWeight_kN": _r(net_anchor_demand_kn, 1),
            "helicalUpliftAnchorCount": helical_anchor_count,
            "helicalAnchorAllowableCapacityEach_kN": HELICAL_ANCHOR_ALLOWABLE_UPLIFT_KN,
            "upliftSafetyFactorAnchorsOnly": _r(uplift_sf_anchors_only, 2),
            "upliftSafetyFactorWithDeadAndCover": _r(uplift_sf_with_dead_and_cover, 2),
        },
        "equipmentReachAndDuty": {
            "oceExc01MaxDepth_m": OCE_EXC_01_MAX_DEPTH_M,
            "oceExc01DepthShortfall_m": _r(exc01_shortfall_m, 3),
            "oceExcDeep01MaxDepth_m": OCE_EXC_DEEP_01_MAX_DEPTH_M,
            "oceExcDeep01MaxReach_m": OCE_EXC_DEEP_01_MAX_REACH_M,
            "oceExcDeep01CoversSingleBench": exc_deep_single_bench_ok,
            "stagedBenchRampRequired": exc_deep_staged_ramp_required,
            "recommendedDeepExcavators": recommended_deep_excavators,
            "estimatedExcavationHours": _r(excavation_hours, 2),
            "estimatedExcavationEnergy_kWh": _r(excavation_energy_kwh, 1),
            "deepExcavatorFullChargesRequired": deep_exc_charges_required,
        },
        "habitableCodeGateStudy": habitable_study,
    }


def model_dispersed_rural_logistics_and_tax(
    scales_by_id: dict[str, dict[str, Any]],
    *,
    site_count: int = 3,
    inter_site_spacing_km: float = 100.0,
    winter_psh: float = 3.2,
    summer_psh: float = 5.4,
    posted_rural_bridge_limit_t: float = 20.0,
    anonymous_input_guard: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Model geographically dispersed rural multi-site mobilization, off-grid charging & honest U.S. property tax."""
    if anonymous_input_guard is not None:
        reject_private_location_data(anonymous_input_guard)
    if isinstance(site_count, bool) or not isinstance(site_count, int) or not 1 <= site_count <= 20:
        raise ConfigError("site_count must be an integer between 1 and 20")
    inter_site_spacing_km = _check_positive(inter_site_spacing_km, "inter_site_spacing_km", upper=2000.0)
    winter_psh = _check_positive(winter_psh, "winter_psh", upper=10.0)
    summer_psh = _check_positive(summer_psh, "summer_psh", upper=10.0)
    if summer_psh < winter_psh:
        raise ConfigError("summer_psh must be >= winter_psh")
    posted_rural_bridge_limit_t = _check_positive(posted_rural_bridge_limit_t, "posted_rural_bridge_limit_t", upper=60.0)

    # Lowboy heavy-haul mobilization economics (USD_SYNTHETIC_UNQUOTED)
    # Typical rural tractor + 3-axle lowboy: $3.85/km loaded + $2.65/km deadhead return -> ~$6.50/km round-trip eq.
    # Plus $450 load/unload/chain-down fixed fee per machine move.
    lowboy_rate_usd_per_km = 4.25
    load_unload_fixed_usd = 450.0
    oversize_permit_per_move_usd = 180.0

    # Fleet transport weights (gross machine + trailer tare ~11.5 t for 25 t lowboy, or 3.2 t gooseneck for <6 t)
    transport_units = (
        ("OCE-CTL-01", 2.2, 1.50, "gooseneck_tandem", 3.2),
        ("OCE-EXC-DEEP-01", 10.2, 2.30, "lowboy_3axle", 11.5),
        ("OCE-HAUL-01", 3.4, 1.55, "gooseneck_tandem", 3.2),
        ("OCE-COMP-01", 1.8, 1.15, "gooseneck_tandem", 3.2),
        ("OCE-QUARRY-DRILL-01", 7.8, 2.10, "lowboy_3axle", 11.5),
        ("OCE-CRUSH-JAW-01", 17.5, 2.40, "lowboy_3axle", 11.5),
        ("OCE-CRUSH-SEC-01", 15.8, 2.34, "lowboy_3axle", 11.5),
        ("OCE-SCREEN-WASH-01", 14.2, 2.40, "lowboy_3axle", 11.5),
        ("OCE-STACK-CONV-01", 6.8, 2.16, "lowboy_3axle", 11.5),
        ("OCE-MINE-JUMBO-01", 12.5, 2.00, "lowboy_3axle", 11.5),
        ("OCE-MINE-LHD-01", 11.4, 1.75, "lowboy_3axle", 11.5),
    )
    bridge_screen: list[dict[str, Any]] = []
    for eq_id, mach_t, width_m, trailer_type, trailer_tare_t in transport_units:
        # Tractor (8.5 t) + trailer tare + machine weight vs federal 36.3 t (80k lb) and posted rural bridge limit
        tractor_t = 8.5 if trailer_type == "lowboy_3axle" else 4.2
        gross_combo_t = mach_t + trailer_tare_t + tractor_t
        est_axles = 5 if trailer_type == "lowboy_3axle" else 4
        max_axle_t = gross_combo_t / est_axles * 1.18
        legal_width = width_m <= 2.59
        passes_federal_80k = gross_combo_t <= 36.29
        passes_rural_bridge = gross_combo_t <= posted_rural_bridge_limit_t
        if not passes_federal_80k:
            mitigation = (
                "Remove swappable LFP packs/feeder skid (~1.5 t) for federal <=36.3 t gross-weight limit, "
                "and split-load/detour/county road bond for posted rural bridges"
            )
        elif not passes_rural_bridge:
            mitigation = "Split-load battery packs/counterweight or use detour/county road bond"
        else:
            mitigation = "NONE_REQUIRED"
        bridge_screen.append({
            "equipmentId": eq_id,
            "machineMass_t": _r(mach_t, 2),
            "transportWidth_m": _r(width_m, 2),
            "trailerClass": trailer_type,
            "grossCombinationMass_t": _r(gross_combo_t, 2),
            "estimatedPeakAxleLoad_t": _r(max_axle_t, 2),
            "within2p59mLegalRoadWidth": legal_width,
            "withinFederal36p3tLimit": passes_federal_80k,
            "passesPostedRuralBridgeLimit": passes_rural_bridge,
            "mitigationIfOverBridgeLimit": mitigation,
        })

    # Mobilization cost across N dispersed sites vs local commercial rental break-even (mini vs medium vs mansion)
    mobilization_curves: list[dict[str, Any]] = []
    for n_sites in (1, 3, 5, 10):
        # Total fleet moves for earthmoving core (4 loads: EXC-DEEP, CTL+COMP combined, HAUL+charging trailer)
        loads_earthmoving = 3
        loads_with_quarry = 7
        one_hop_earth_usd = loads_earthmoving * (load_unload_fixed_usd + lowboy_rate_usd_per_km * inter_site_spacing_km)
        one_hop_quarry_usd = loads_with_quarry * (
            load_unload_fixed_usd + oversize_permit_per_move_usd * 0.25 + lowboy_rate_usd_per_km * inter_site_spacing_km
        )
        # Initial dispatch + (n_sites - 1) inter-site hops + return to base
        hops = n_sites + 1
        total_mob_earth_usd = hops * one_hop_earth_usd
        total_mob_quarry_usd = hops * one_hop_quarry_usd
        # Local rental delivery/pickup proxy: ~$1,650/site (earthmoving) or ~$5,200/site (with quarry)
        local_rental_delivery_earth_usd = n_sites * 1650.0
        # Inter-site deadhead distance where moving owned earthmoving fleet exceeds local rental delivery premium
        breakeven_spacing_km = round(
            max(0.0, (1650.0 - loads_earthmoving * load_unload_fixed_usd) / (loads_earthmoving * lowboy_rate_usd_per_km)),
            1,
        )
        mobilization_curves.append({
            "siteCount": n_sites,
            "interSiteSpacing_km": _r(inter_site_spacing_km, 1),
            "totalFleetHops": hops,
            "earthmovingFleetMobilizationTotal_USD": _r(total_mob_earth_usd, 2),
            "earthmovingFleetMobilizationPerSite_USD": _r(total_mob_earth_usd / n_sites, 2),
            "quarryPlusEarthmovingMobilizationTotal_USD": _r(total_mob_quarry_usd, 2),
            "quarryPlusEarthmovingMobilizationPerSite_USD": _r(total_mob_quarry_usd / n_sites, 2),
            "localRentalDeliveryReference_USD": _r(local_rental_delivery_earth_usd, 2),
            "singleHopDeliveryBreakevenSpacing_km": breakeven_spacing_km,
        })

    # Mobile off-grid Solar + LFP Charging Trailer sizing (20 ft containerized fold-out PV + swappable LFP bank)
    daily_fleet_demand_kwh = 165.0  # 1x EXC-DEEP (90 kWh) + 1x CTL/HAUL (55 kWh) + aux/tools (20 kWh)
    trailer_pv_kwp = 18.0  # Fold-out 18 kWp bifacial array on 20-ft trailer + deployable ground wings
    trailer_lfp_kwh = 240.0  # 8x 30 kWh swappable PART-BAT-LFP-PACK bricks (204 kWh usable)
    system_derate = 0.80
    winter_daily_gen_kwh = trailer_pv_kwp * winter_psh * system_derate
    summer_daily_gen_kwh = trailer_pv_kwp * summer_psh * system_derate
    winter_solar_fraction = min(1.0, winter_daily_gen_kwh / daily_fleet_demand_kwh)
    summer_solar_fraction = min(1.0, summer_daily_gen_kwh / daily_fleet_demand_kwh)
    winter_makeup_kwh_day = max(0.0, daily_fleet_demand_kwh - winter_daily_gen_kwh)
    summer_makeup_kwh_day = max(0.0, daily_fleet_demand_kwh - summer_daily_gen_kwh)
    charging_trailer = {
        "trailerClass": "20-ft tandem gooseneck / container off-grid solar + LFP mobile charger",
        "foldOutPvArray_kWp": trailer_pv_kwp,
        "swappableLfpBankNominal_kWh": trailer_lfp_kwh,
        "swappableLfpBankUsable_kWh": _r(trailer_lfp_kwh * 0.85, 1),
        "swappable30kWhPackSlots": 8,
        "dailyActiveFleetDemand_kWh": daily_fleet_demand_kwh,
        "winterPsh_h": winter_psh,
        "summerPsh_h": summer_psh,
        "winterDailySolarHarvest_kWh": _r(winter_daily_gen_kwh, 2),
        "summerDailySolarHarvest_kWh": _r(summer_daily_gen_kwh, 2),
        "winterSolarCoverageFraction": _r(winter_solar_fraction, 4),
        "summerSolarCoverageFraction": _r(summer_solar_fraction, 4),
        "winterDailyGridOrGensetMakeup_kWh": _r(winter_makeup_kwh_day, 2),
        "summerDailyGridOrGensetMakeup_kWh": _r(summer_makeup_kwh_day, 2),
        "trailersRecommendedForSimultaneousSites": max(1, math.ceil(site_count / 2)),
    }

    # Honest U.S. Unincorporated Area & Property-Tax Sensitivity Model (strictly lawful; zero evasion/concealment)
    # Representative synthetic assessed improvement values per scale (mid civil+MEP build proxy, USD_SYNTHETIC_UNQUOTED)
    assessed_value_proxies = {
        "MINI_12M2": 38000.0,
        "MEDIUM_100M2": 225000.0,
        "MANSION_600M2_1L": 1150000.0,
        "MANSION_600M2_2L": 1320000.0,
    }
    millage_bands = (
        ("LOW_RURAL_COUNTY", "Low-tax unincorporated rural county (county + school only, 5.0 mills / 0.50%)", 0.0050),
        ("MODERATE_RURAL_COUNTY", "Moderate unincorporated county (county + school + fire/water, 12.0 mills / 1.20%)", 0.0120),
        ("HIGH_MILLAGE_COUNTY", "High-millage unincorporated county (large school/special districts, 22.0 mills / 2.20%)", 0.0220),
    )
    tax_matrix: list[dict[str, Any]] = []
    for sid in SCALE_IDS:
        if sid not in scales_by_id:
            continue
        base_val = assessed_value_proxies[sid]
        band_rows: list[dict[str, Any]] = []
        for band_id, label, rate in millage_bands:
            annual_full_usd = base_val * rate
            annual_70pct_usd = base_val * 0.70 * rate
            band_rows.append({
                "bandId": band_id,
                "label": label,
                "effectiveMillageRate_pct": _r(rate * 100.0, 2),
                "annualTaxAt100PctAssessment_USD": _r(annual_full_usd, 2),
                "annualTaxAt70PctAssessment_USD": _r(annual_70pct_usd, 2),
                "tenYearCumulativeAt100Pct_USD": _r(annual_full_usd * 10.0, 2),
                "thirtyYearCumulativeAt100Pct_USD": _r(annual_full_usd * 30.0, 2),
            })
        tax_matrix.append({
            "scaleId": sid,
            "syntheticAssessedImprovementProxy_USD": base_val,
            "multiSiteCount": site_count,
            "combinedAssessedPortfolioProxy_USD": _r(base_val * site_count, 2),
            "bands": band_rows,
        })

    result = {
        "locationDataRetained": False,
        "siteCountModeled": site_count,
        "interSiteSpacing_km": _r(inter_site_spacing_km, 1),
        "postedRuralBridgeLimit_t": _r(posted_rural_bridge_limit_t, 1),
        "lowboyRate_USD_per_km": lowboy_rate_usd_per_km,
        "loadUnloadFixed_USD": load_unload_fixed_usd,
        "bridgeAndAxleScreening": bridge_screen,
        "mobilizationScalingCurves": mobilization_curves,
        "mobileSolarChargingTrailer": charging_trailer,
        "unincorporatedPropertyTaxSensitivity": {
            "legalRealitySummary": (
                "Under U.S. real-property law, building in an unincorporated county area typically avoids "
                "municipal (city) property tax and city zoning overlays, NOT county general-fund, public "
                "school-district, fire/hospital/water special-district, or state real-property assessments. "
                "Below-grade improvements are taxable real property upon assessment; county property-valuation "
                "offices commonly detect unpermitted improvements via aerial/LiDAR imagery, septic/well/electric "
                "utility records, and recorded title transfers, with retroactive back-taxes and penalties."
            ),
            "concealmentOrTaxEvasionGuidanceIncluded": False,
            "taxAdviceProvided": False,
            "ahjConfirmationRequired": True,
            "scaleTaxSensitivity": tax_matrix,
            "lawfulAhjChecklist": list(UNINCORPORATED_AHJ_CHECKLIST),
        },
    }
    reject_private_location_data(result, "dispersedRuralLogisticsAndTax")
    return result


__all__ = [
    "BUNKER_MULTISCALE_SCHEMA_VERSION",
    "EXCAVATION_MODES",
    "HABITABLE_CODE_GATES",
    "HELICAL_ANCHOR_ALLOWABLE_UPLIFT_KN",
    "HELICAL_ANCHOR_ULTIMATE_UPLIFT_KN",
    "OCE_EXC_01_MAX_DEPTH_M",
    "OCE_EXC_DEEP_01_MAX_DEPTH_M",
    "OCE_EXC_DEEP_01_MAX_REACH_M",
    "OCE_EXC_DEEP_01_USABLE_KWH",
    "SCALE_IDS",
    "SCALE_PRESETS",
    "UNINCORPORATED_AHJ_CHECKLIST",
    "model_dispersed_rural_logistics_and_tax",
    "size_bunker_scale",
]

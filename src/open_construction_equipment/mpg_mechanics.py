# SPDX-License-Identifier: Apache-2.0
"""Deterministic, unreviewed synthetic mechanics & drive trade-study for OCE-MPG-01 (AN-MPG-001A).

Pure standard-library Python. Evaluates:
  1. Gantry HSS steel column axial stress & Euler critical buckling screen across:
     - exterior single-bay column (braced K=1.0, including column self-weight)
     - interior shared 2-bay column (supporting 2 adjacent upper bays + self-weight)
     - unbraced sway sensitivity (K=2.0) showing bracing necessity
     - 4-level x 2-bay tower interior column (H=8.4 m, 220x12.7 mm HSS, 3 upper tiers)
  2. Canonical 2:1 chain-over-sheave reeved hydraulic lift baseline vs. upsized direct-acting
     hydraulic comparison (>=65 mm rod at 4.40 m extended length) vs. ANSI-80 all-chain hoist,
     with separated electric motor/inverter heat vs. hydraulic oil heat (including vehicle
     lowering potential energy ~51.87 kJ), eccentric load factors, and quantitative wear intervals
  3. Horizontal pallet shuttle exact trapezoidal/triangular kinematics, exact non-regenerative
     positive drive work W_pos, and UHMWPE polymer wear-pad life vs. bare steel
  4. Space-time retrieval cycle & land-density comparison across 4 OCE-MPG-01 configurations
  5. Shop-floor batch jig/fixture amortization for 1, 10, and 100 modular units (zero commercial scope)

Every result carries acceptanceStatus=NOT_ASSESSED, reviewStatus=UNREVIEWED,
physicalValidationPerformed=false, fabricationRelease=false, and commercialDistributionInScope=false.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any

from .config import ConfigError, _keys, _mapping, load_json
from .engineering import STANDARD_GRAVITY_MPS2

MPG_INPUT_REL = "examples/analysis/synthetic-mpg001.json"
MPG_ANALYSIS_ID = "AN-MPG-001A"
MPG_ANALYSIS_TYPE = "MPG_STRUCTURAL_HYDRAULIC_CHAIN_SHUTTLE_SPACETIME_SCREEN"
MPG_STATUS_ID = "AGENT_AUTHORED_UNREVIEWED"

ISO46_OIL_DENSITY_KG_M3 = 870.0
ISO46_OIL_CP_J_KG_K = 1950.0
RESERVOIR_CONVECTIVE_UA_W_K = 13.5  # 1.35 m^2 wetted 55 L steel tank x 10 W/(m^2*K) natural convection
_TRACE_ID_RE = re.compile(r"^(?:DI|IF|HZ|SR|LC)-MPG-[A-Z0-9-]+$")

MPG_EXCLUSIONS = (
    "local flange/web buckling 3D nonlinear P-Delta sway and combined beam-column interaction FEA",
    "site-specific wind/seismic code spectra geotechnical soil testing and foundation punching-shear FEA",
    "dynamic hose-burst transients counterbalance valve spool dynamics and fluid cavitation",
    "cyclic roller-chain/wire-rope S-N fatigue and slack-chain fault dynamics",
    "human-occupancy safety certification building codes permitting and commercial distribution",
    "physical validation fabrication release and operational authorization",
)

MPG_LIMITATIONS = (
    "Simplified static/quasi-static rigid-body, Euler, and AISC E3 flexural buckling screening arithmetic only.",
    "Hydraulic, chain, wire-rope, and trapezoidal screw-jack trade studies separate air-rejected motor/gearbox heat from oil-side lift/lowering heat without transient CFD.",
    "Wear-interval projections (seal stroke-km, 3-bay HPU hours capped by calendar oxidation, ANSI-80 pitch elongation %, wire-rope bend fatigue, and multi-bay UHMWPE wear) are synthetic research baselines, not certified maintenance schedules.",
    "Drop-latch arrest (LC-MPG-007) and slab bearing/overturning (LC-MPG-008) are simplified lumped-parameter screens requiring PE structural/geotechnical FEA and physical drop testing before build.",
    "Batch fabrication amortization models shop-floor jig/fixture setup hours only and excludes commercial pricing, sales, insurance, or regulatory costs.",
    "All numeric inputs are synthetic SI targets/assumptions with owner review pending.",
)

_ROOT_REQUIRED_KEYS = frozenset({
    "spdxLicenseIdentifier",
    "schemaVersion",
    "platform",
    "analysisId",
    "analysisType",
    "analysisStatus",
    "acceptanceStatus",
    "reviewStatus",
    "physicalValidationPerformed",
    "fabricationRelease",
    "commercialDistributionInScope",
    "syntheticNotice",
    "unitSystem",
    "coordinateConvention",
    "traceIds",
    "inputs",
})
_INPUT_GROUP_KEYS = frozenset({
    "vehicle",
    "gantryColumn",
    "hydraulicLift",
    "chainHoistComparison",
    "horizontalShuttle",
    "structuralAndSafetyScreens",
    "alternativeActuation",
    "spaceTimeAndBatch",
})
_VEHICLE_KEYS = frozenset({
    "maxVehicleMass_kg",
    "palletSteelMass_kg",
    "dynamicLiftFactor",
    "eccentricLoadFactor",
})
_COLUMN_KEYS = frozenset({
    "outerWidth_m",
    "wallThickness_m",
    "unbracedHeight_m",
    "effectiveLengthFactorK",
    "swayEffectiveLengthFactorK",
    "steelElasticModulus_Pa",
    "steelYieldStrength_Pa",
    "steelDensity_kg_m3",
    "supportingColumnsPerBay",
    "towerOuterWidth_m",
    "towerWallThickness_m",
    "towerHeight_m",
    "towerLevels",
})
_HYDRAULIC_KEYS = frozenset({
    "cylinderCountPerBay",
    "reevingRatio",
    "reevingSheaveEfficiency",
    "cylinderBore_m",
    "cylinderRodDiameter_m",
    "directActingBore_m",
    "directActingRodDiameter_m",
    "cylinderDeadLength_m",
    "liftStroke_m",
    "liftVelocity_mps",
    "electricMotorEfficiency",
    "hydraulicCircuitEfficiency",
    "reservoirFluidVolume_L",
    "sealReplacementStroke_km",
    "fluidChangeInterval_h",
    "cyclesPerDay",
    "activeLiftingBaysSharingHpu",
    "tierClearHeight_m",
    "fluidCalendarOxidationCap_yr",
    "hpuNominalRating_W",
    "sheavePinDiameter_m",
    "sheavePinYieldStrength_Pa",
})
_CHAIN_KEYS = frozenset({
    "hoistChainsPerBay",
    "chainUltimateTensileStrength_N",
    "sprocketPitchRadius_m",
    "sprocketAndGuideEfficiency",
    "gearMotorEfficiency",
    "chainElongationLimit_pct",
    "chainElongationPer10kCycles_pct",
})
_SHUTTLE_KEYS = frozenset({
    "bayShiftDistance_m",
    "shuttleVelocity_mps",
    "shuttleAcceleration_mps2",
    "uhmwpeFrictionCoeff",
    "bareSteelFrictionCoeff",
    "shuttleDriveEfficiency",
    "uhmwpeWearAllowance_mm",
    "uhmwpeWearRate_mm_per_10km",
    "groundShuttlePalletsSharingBays",
    "uhmwpePadAreaPerPallet_m2",
    "uhmwpeAllowableDryPv_MPa_mps",
})
_STRUCTURAL_SAFETY_KEYS = frozenset({
    "palletSpan_m",
    "palletWheelbase_m",
    "palletStringerMomentOfInertia_m4",
    "palletStringerSectionModulus_m3",
    "headerBeamSpan_m",
    "latchFreeDropHeight_m",
    "latchStopStiffness_N_m",
    "latchPawlShearAreaEach_m2",
    "latchPawlYieldStrength_Pa",
    "activeArrestPawlsPerPallet",
    "baseplateWidth_m",
    "concreteAllowableBearing_MPa",
    "lateralSeismicCoeffG",
    "windPressure_Pa",
})
_ALT_ACTUATION_KEYS = frozenset({
    "wireRopesPerBay",
    "wireRopeBreakingLoad_N",
    "winchDrumPitchDiameter_m",
    "winchDrumEfficiency",
    "winchGearMotorEfficiency",
    "screwJacksPerBay",
    "screwMeanDiameter_m",
    "screwLead_m",
    "screwThreadFrictionCoeff",
    "screwMinorDiameter_m",
    "screwGearMotorEfficiency",
})
_SPACETIME_KEYS = frozenset({
    "interlockAndLatchOverhead_s",
    "referenceSurfaceStallPlusAisle_m2",
    "baseSingleUnitShopHours_h",
    "oneTimeJigAndFixtureHours_h",
    "learningCurveFloorFactor",
})
_QTY_KEYS = frozenset({"value", "unit", "provenance"})
_PROVENANCE_KEYS = frozenset({"sourceType", "statement", "cadDerived", "ownerSupplied", "traceIds"})


def _non_empty_ascii(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{label} must be a non-empty string")
    if not value.isascii():
        raise ConfigError(f"{label} must remain pure ASCII")
    return value


def _strict_qty(
    obj: Any,
    label: str,
    expected_unit: str,
    top_trace_ids: set[str],
    *,
    allow_zero: bool = False,
    integer_only: bool = False,
) -> float | int:
    data = _mapping(obj, label)
    _keys(data, set(_QTY_KEYS), set(), label)
    val = data["value"]
    if integer_only:
        if isinstance(val, bool) or not isinstance(val, int):
            raise ConfigError(f"{label}.value must be a strict integer (booleans and fractions rejected)")
        if allow_zero:
            if val < 0:
                raise ConfigError(f"{label}.value must be >= 0")
        elif val <= 0:
            raise ConfigError(f"{label}.value must be >= 1")
        parsed: float | int = val
    else:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ConfigError(f"{label}.value must be a finite number (booleans rejected)")
        num = float(val)
        if not math.isfinite(num):
            raise ConfigError(f"{label}.value must be finite")
        if allow_zero:
            if num < 0.0:
                raise ConfigError(f"{label}.value must be >= 0")
        elif num <= 0.0:
            raise ConfigError(f"{label}.value must be > 0")
        parsed = num

    if data["unit"] != expected_unit:
        raise ConfigError(f"{label}.unit must be {expected_unit!r}")

    prov = _mapping(data["provenance"], f"{label}.provenance")
    _keys(prov, set(_PROVENANCE_KEYS), set(), f"{label}.provenance")
    if prov["sourceType"] != "SYNTHETIC_AGENT_AUTHORED":
        raise ConfigError(f"{label}.provenance.sourceType must be SYNTHETIC_AGENT_AUTHORED")
    _non_empty_ascii(prov["statement"], f"{label}.provenance.statement")
    if prov["cadDerived"] is not False:
        raise ConfigError(f"{label}.provenance.cadDerived must be false")
    if prov["ownerSupplied"] is not False:
        raise ConfigError(f"{label}.provenance.ownerSupplied must be false")
    tids = prov["traceIds"]
    if not isinstance(tids, list) or not tids:
        raise ConfigError(f"{label}.provenance.traceIds must be a non-empty string list")
    for tid in tids:
        tid_s = _non_empty_ascii(tid, f"{label}.provenance.traceIds item")
        if not _TRACE_ID_RE.match(tid_s):
            raise ConfigError(f"{label}.provenance.traceIds contains invalid DI-MPG-* identifier: {tid_s}")
        if tid_s not in top_trace_ids:
            raise ConfigError(f"{label}.provenance.traceIds references undeclared traceId: {tid_s}")
    return parsed


@dataclass(frozen=True)
class MpgMechanicsInput:
    input_sha256: str
    trace_ids: tuple[str, ...]
    # Vehicle & load
    max_vehicle_mass_kg: float
    pallet_steel_mass_kg: float
    dynamic_lift_factor: float
    eccentric_load_factor: float
    # Gantry & tower columns
    col_outer_width_m: float
    col_wall_thickness_m: float
    col_unbraced_height_m: float
    col_effective_k: float
    col_sway_k: float
    steel_e_pa: float
    steel_fy_pa: float
    steel_density_kg_m3: float
    columns_per_bay: int
    tower_outer_width_m: float
    tower_wall_thickness_m: float
    tower_height_m: float
    tower_levels: int
    # Hydraulic lift (2:1 chain-over-sheave baseline + upsized direct-acting comparison)
    cyl_count_per_bay: int
    reeving_ratio: int
    reeving_sheave_eff: float
    cyl_bore_m: float
    cyl_rod_d_m: float
    direct_acting_bore_m: float
    direct_acting_rod_d_m: float
    cyl_dead_length_m: float
    lift_stroke_m: float
    lift_velocity_mps: float
    electric_motor_eff: float
    hydraulic_circuit_eff: float
    hyd_fluid_vol_l: float
    seal_replacement_stroke_km: float
    fluid_change_interval_h: float
    cycles_per_day: int
    active_lifting_bays_sharing_hpu: int
    tier_clear_height_m: float
    fluid_calendar_cap_yr: float
    hpu_nominal_rating_w: float
    sheave_pin_diameter_m: float
    sheave_pin_yield_pa: float
    # Chain hoist comparison
    chains_per_bay: int
    chain_uts_n: float
    sprocket_radius_m: float
    sprocket_eff: float
    chain_gearmotor_eff: float
    chain_elongation_limit_pct: float
    chain_elongation_per_10k_pct: float
    # Horizontal shuttle
    bay_shift_m: float
    shuttle_v_mps: float
    shuttle_a_mps2: float
    mu_uhmwpe: float
    mu_bare_steel: float
    shuttle_drive_eff: float
    uhmwpe_wear_allowance_mm: float
    uhmwpe_wear_rate_mm_per_10km: float
    ground_shuttle_pallets_sharing_bays: int
    uhmwpe_pad_area_m2: float
    uhmwpe_allowable_dry_pv_mpa_mps: float
    # Structural beam, latch arrest (LC-MPG-007) & foundation/overturning (LC-MPG-008)
    pallet_span_m: float
    pallet_wheelbase_m: float
    pallet_stringer_i_m4: float
    pallet_stringer_s_m3: float
    header_beam_span_m: float
    latch_free_drop_m: float
    latch_stop_stiffness_n_m: float
    latch_pawl_shear_area_m2: float
    latch_pawl_yield_pa: float
    active_arrest_pawls: int
    baseplate_width_m: float
    concrete_allowable_bearing_mpa: float
    lateral_seismic_g: float
    wind_pressure_pa: float
    # Alternative actuation trade study (wire-rope winch & trapezoidal screw-jack)
    wire_ropes_per_bay: int
    wire_rope_breaking_n: float
    winch_drum_pitch_d_m: float
    winch_drum_eff: float
    winch_gearmotor_eff: float
    screw_jacks_per_bay: int
    screw_mean_d_m: float
    screw_lead_m: float
    screw_mu_thread: float
    screw_minor_d_m: float
    screw_gearmotor_eff: float
    # Space-time & batch
    interlock_latch_s: float
    ref_surface_stall_m2: float
    base_shop_hours_h: float
    jig_fixture_hours_h: float
    learning_floor: float
    raw_inputs: dict[str, Any]


def load_mpg_mechanics_input(path: str | Path) -> MpgMechanicsInput:
    raw = load_json(path)
    _keys(raw, set(_ROOT_REQUIRED_KEYS), set(), "mpg-mechanics-input")
    _non_empty_ascii(raw["spdxLicenseIdentifier"], "spdxLicenseIdentifier")
    if raw["schemaVersion"] != "1.0.0":
        raise ConfigError("schemaVersion must be 1.0.0")
    if raw["platform"] != "OCE-MPG-01":
        raise ConfigError("platform must be OCE-MPG-01")
    if raw["analysisId"] != MPG_ANALYSIS_ID:
        raise ConfigError(f"analysisId must be {MPG_ANALYSIS_ID}")
    if raw["analysisType"] != MPG_ANALYSIS_TYPE:
        raise ConfigError(f"analysisType must be {MPG_ANALYSIS_TYPE}")
    if raw["analysisStatus"] != MPG_STATUS_ID:
        raise ConfigError(f"analysisStatus must be {MPG_STATUS_ID}")
    if raw["acceptanceStatus"] != "NOT_ASSESSED":
        raise ConfigError("acceptanceStatus must be NOT_ASSESSED")
    if raw["reviewStatus"] != "UNREVIEWED":
        raise ConfigError("reviewStatus must be UNREVIEWED")
    if raw["physicalValidationPerformed"] is not False:
        raise ConfigError("physicalValidationPerformed must be false")
    if raw["fabricationRelease"] is not False:
        raise ConfigError("fabricationRelease must be false")
    if raw["commercialDistributionInScope"] is not False:
        raise ConfigError("commercialDistributionInScope must be false")
    _non_empty_ascii(raw["syntheticNotice"], "syntheticNotice")
    if raw["unitSystem"] != "SI":
        raise ConfigError("unitSystem must be SI")
    _non_empty_ascii(raw["coordinateConvention"], "coordinateConvention")

    tids = raw["traceIds"]
    if not isinstance(tids, list) or not tids:
        raise ConfigError("traceIds must be non-empty DI-MPG-* identifiers")
    top_trace_set: set[str] = set()
    for t in tids:
        ts = _non_empty_ascii(t, "traceIds item")
        if not _TRACE_ID_RE.match(ts):
            raise ConfigError(f"traceIds contains invalid DI-MPG-* identifier: {ts}")
        if ts in top_trace_set:
            raise ConfigError(f"duplicate traceId: {ts}")
        top_trace_set.add(ts)

    inputs = _mapping(raw["inputs"], "inputs")
    _keys(inputs, set(_INPUT_GROUP_KEYS), set(), "inputs")

    veh = _mapping(inputs["vehicle"], "inputs.vehicle")
    col = _mapping(inputs["gantryColumn"], "inputs.gantryColumn")
    hyd = _mapping(inputs["hydraulicLift"], "inputs.hydraulicLift")
    chn = _mapping(inputs["chainHoistComparison"], "inputs.chainHoistComparison")
    sht = _mapping(inputs["horizontalShuttle"], "inputs.horizontalShuttle")
    sss = _mapping(inputs["structuralAndSafetyScreens"], "inputs.structuralAndSafetyScreens")
    alt = _mapping(inputs["alternativeActuation"], "inputs.alternativeActuation")
    stb = _mapping(inputs["spaceTimeAndBatch"], "inputs.spaceTimeAndBatch")

    _keys(veh, set(_VEHICLE_KEYS), set(), "inputs.vehicle")
    _keys(col, set(_COLUMN_KEYS), set(), "inputs.gantryColumn")
    _keys(hyd, set(_HYDRAULIC_KEYS), set(), "inputs.hydraulicLift")
    _keys(chn, set(_CHAIN_KEYS), set(), "inputs.chainHoistComparison")
    _keys(sht, set(_SHUTTLE_KEYS), set(), "inputs.horizontalShuttle")
    _keys(sss, set(_STRUCTURAL_SAFETY_KEYS), set(), "inputs.structuralAndSafetyScreens")
    _keys(alt, set(_ALT_ACTUATION_KEYS), set(), "inputs.alternativeActuation")
    _keys(stb, set(_SPACETIME_KEYS), set(), "inputs.spaceTimeAndBatch")

    max_v = float(_strict_qty(veh["maxVehicleMass_kg"], "vehicle.maxVehicleMass_kg", "kg", top_trace_set))
    pal_m = float(_strict_qty(veh["palletSteelMass_kg"], "vehicle.palletSteelMass_kg", "kg", top_trace_set))
    dyn_f = float(_strict_qty(veh["dynamicLiftFactor"], "vehicle.dynamicLiftFactor", "1", top_trace_set))
    ecc_f = float(_strict_qty(veh["eccentricLoadFactor"], "vehicle.eccentricLoadFactor", "1", top_trace_set))
    if dyn_f < 1.0 or ecc_f < 1.0:
        raise ConfigError("dynamicLiftFactor and eccentricLoadFactor must be >= 1.0")

    b = float(_strict_qty(col["outerWidth_m"], "gantryColumn.outerWidth_m", "m", top_trace_set))
    t = float(_strict_qty(col["wallThickness_m"], "gantryColumn.wallThickness_m", "m", top_trace_set))
    if 2.0 * t >= b:
        raise ConfigError("gantryColumn.wallThickness_m must satisfy 2 * wallThickness_m < outerWidth_m")
    h_col = float(_strict_qty(col["unbracedHeight_m"], "gantryColumn.unbracedHeight_m", "m", top_trace_set))
    k_eff = float(_strict_qty(col["effectiveLengthFactorK"], "gantryColumn.effectiveLengthFactorK", "1", top_trace_set))
    k_sway = float(_strict_qty(col["swayEffectiveLengthFactorK"], "gantryColumn.swayEffectiveLengthFactorK", "1", top_trace_set))
    if k_sway < k_eff:
        raise ConfigError("swayEffectiveLengthFactorK must be >= effectiveLengthFactorK")
    e_pa = float(_strict_qty(col["steelElasticModulus_Pa"], "gantryColumn.steelElasticModulus_Pa", "Pa", top_trace_set))
    fy_pa = float(_strict_qty(col["steelYieldStrength_Pa"], "gantryColumn.steelYieldStrength_Pa", "Pa", top_trace_set))
    rho_steel = float(_strict_qty(col["steelDensity_kg_m3"], "gantryColumn.steelDensity_kg_m3", "kg/m^3", top_trace_set))
    n_col = int(_strict_qty(col["supportingColumnsPerBay"], "gantryColumn.supportingColumnsPerBay", "1", top_trace_set, integer_only=True))
    tw_b = float(_strict_qty(col["towerOuterWidth_m"], "gantryColumn.towerOuterWidth_m", "m", top_trace_set))
    tw_t = float(_strict_qty(col["towerWallThickness_m"], "gantryColumn.towerWallThickness_m", "m", top_trace_set))
    if 2.0 * tw_t >= tw_b:
        raise ConfigError("gantryColumn.towerWallThickness_m must satisfy 2 * towerWallThickness_m < towerOuterWidth_m")
    tw_h = float(_strict_qty(col["towerHeight_m"], "gantryColumn.towerHeight_m", "m", top_trace_set))
    tw_lvl = int(_strict_qty(col["towerLevels"], "gantryColumn.towerLevels", "1", top_trace_set, integer_only=True))
    if tw_lvl < 2:
        raise ConfigError("gantryColumn.towerLevels must be >= 2")

    n_cyl = int(_strict_qty(hyd["cylinderCountPerBay"], "hydraulicLift.cylinderCountPerBay", "1", top_trace_set, integer_only=True))
    reev = int(_strict_qty(hyd["reevingRatio"], "hydraulicLift.reevingRatio", "1", top_trace_set, integer_only=True))
    eta_shv = float(_strict_qty(hyd["reevingSheaveEfficiency"], "hydraulicLift.reevingSheaveEfficiency", "1", top_trace_set))
    if not (0.0 < eta_shv <= 1.0):
        raise ConfigError("reevingSheaveEfficiency must be in (0, 1]")
    bore = float(_strict_qty(hyd["cylinderBore_m"], "hydraulicLift.cylinderBore_m", "m", top_trace_set))
    rod = float(_strict_qty(hyd["cylinderRodDiameter_m"], "hydraulicLift.cylinderRodDiameter_m", "m", top_trace_set))
    if rod >= bore:
        raise ConfigError("cylinderRodDiameter_m must be < cylinderBore_m")
    da_bore = float(_strict_qty(hyd["directActingBore_m"], "hydraulicLift.directActingBore_m", "m", top_trace_set))
    da_rod = float(_strict_qty(hyd["directActingRodDiameter_m"], "hydraulicLift.directActingRodDiameter_m", "m", top_trace_set))
    if da_rod >= da_bore:
        raise ConfigError("directActingRodDiameter_m must be < directActingBore_m")
    dead_l = float(_strict_qty(hyd["cylinderDeadLength_m"], "hydraulicLift.cylinderDeadLength_m", "m", top_trace_set))
    stroke = float(_strict_qty(hyd["liftStroke_m"], "hydraulicLift.liftStroke_m", "m", top_trace_set))
    v_lift = float(_strict_qty(hyd["liftVelocity_mps"], "hydraulicLift.liftVelocity_mps", "m/s", top_trace_set))
    eta_mot = float(_strict_qty(hyd["electricMotorEfficiency"], "hydraulicLift.electricMotorEfficiency", "1", top_trace_set))
    eta_cir = float(_strict_qty(hyd["hydraulicCircuitEfficiency"], "hydraulicLift.hydraulicCircuitEfficiency", "1", top_trace_set))
    if not (0.0 < eta_mot <= 1.0 and 0.0 < eta_cir <= 1.0):
        raise ConfigError("electricMotorEfficiency and hydraulicCircuitEfficiency must be in (0, 1]")
    fluid_l = float(_strict_qty(hyd["reservoirFluidVolume_L"], "hydraulicLift.reservoirFluidVolume_L", "L", top_trace_set))
    seal_km = float(_strict_qty(hyd["sealReplacementStroke_km"], "hydraulicLift.sealReplacementStroke_km", "km", top_trace_set))
    fluid_h = float(_strict_qty(hyd["fluidChangeInterval_h"], "hydraulicLift.fluidChangeInterval_h", "h", top_trace_set))
    cyc_day = int(_strict_qty(hyd["cyclesPerDay"], "hydraulicLift.cyclesPerDay", "1", top_trace_set, integer_only=True))
    hpu_bays = int(_strict_qty(hyd["activeLiftingBaysSharingHpu"], "hydraulicLift.activeLiftingBaysSharingHpu", "1", top_trace_set, integer_only=True))
    tier_clear = float(_strict_qty(hyd["tierClearHeight_m"], "hydraulicLift.tierClearHeight_m", "m", top_trace_set))
    fluid_cap_yr = float(_strict_qty(hyd["fluidCalendarOxidationCap_yr"], "hydraulicLift.fluidCalendarOxidationCap_yr", "yr", top_trace_set))
    hpu_nom_w = float(_strict_qty(hyd["hpuNominalRating_W"], "hydraulicLift.hpuNominalRating_W", "W", top_trace_set))
    pin_d = float(_strict_qty(hyd["sheavePinDiameter_m"], "hydraulicLift.sheavePinDiameter_m", "m", top_trace_set))
    pin_fy = float(_strict_qty(hyd["sheavePinYieldStrength_Pa"], "hydraulicLift.sheavePinYieldStrength_Pa", "Pa", top_trace_set))

    n_chn = int(_strict_qty(chn["hoistChainsPerBay"], "chainHoistComparison.hoistChainsPerBay", "1", top_trace_set, integer_only=True))
    uts = float(_strict_qty(chn["chainUltimateTensileStrength_N"], "chainHoistComparison.chainUltimateTensileStrength_N", "N", top_trace_set))
    r_spr = float(_strict_qty(chn["sprocketPitchRadius_m"], "chainHoistComparison.sprocketPitchRadius_m", "m", top_trace_set))
    eta_spr = float(_strict_qty(chn["sprocketAndGuideEfficiency"], "chainHoistComparison.sprocketAndGuideEfficiency", "1", top_trace_set))
    eta_gm = float(_strict_qty(chn["gearMotorEfficiency"], "chainHoistComparison.gearMotorEfficiency", "1", top_trace_set))
    if not (0.0 < eta_spr <= 1.0 and 0.0 < eta_gm <= 1.0):
        raise ConfigError("chain efficiencies must be in (0, 1]")
    chn_elim = float(_strict_qty(chn["chainElongationLimit_pct"], "chainHoistComparison.chainElongationLimit_pct", "%", top_trace_set))
    chn_rate = float(_strict_qty(chn["chainElongationPer10kCycles_pct"], "chainHoistComparison.chainElongationPer10kCycles_pct", "%", top_trace_set))

    shift_m = float(_strict_qty(sht["bayShiftDistance_m"], "horizontalShuttle.bayShiftDistance_m", "m", top_trace_set))
    v_sht = float(_strict_qty(sht["shuttleVelocity_mps"], "horizontalShuttle.shuttleVelocity_mps", "m/s", top_trace_set))
    a_sht = float(_strict_qty(sht["shuttleAcceleration_mps2"], "horizontalShuttle.shuttleAcceleration_mps2", "m/s^2", top_trace_set))
    mu_u = float(_strict_qty(sht["uhmwpeFrictionCoeff"], "horizontalShuttle.uhmwpeFrictionCoeff", "1", top_trace_set))
    mu_s = float(_strict_qty(sht["bareSteelFrictionCoeff"], "horizontalShuttle.bareSteelFrictionCoeff", "1", top_trace_set))
    eta_sht = float(_strict_qty(sht["shuttleDriveEfficiency"], "horizontalShuttle.shuttleDriveEfficiency", "1", top_trace_set))
    if not (0.0 < eta_sht <= 1.0):
        raise ConfigError("shuttleDriveEfficiency must be in (0, 1]")
    wear_mm = float(_strict_qty(sht["uhmwpeWearAllowance_mm"], "horizontalShuttle.uhmwpeWearAllowance_mm", "mm", top_trace_set))
    wear_rate = float(_strict_qty(sht["uhmwpeWearRate_mm_per_10km"], "horizontalShuttle.uhmwpeWearRate_mm_per_10km", "mm", top_trace_set))
    gnd_shuttles = int(_strict_qty(sht["groundShuttlePalletsSharingBays"], "horizontalShuttle.groundShuttlePalletsSharingBays", "1", top_trace_set, integer_only=True))
    pad_area = float(_strict_qty(sht["uhmwpePadAreaPerPallet_m2"], "horizontalShuttle.uhmwpePadAreaPerPallet_m2", "m^2", top_trace_set))
    pv_lim = float(_strict_qty(sht["uhmwpeAllowableDryPv_MPa_mps"], "horizontalShuttle.uhmwpeAllowableDryPv_MPa_mps", "MPa*m/s", top_trace_set))

    pal_span = float(_strict_qty(sss["palletSpan_m"], "structuralAndSafetyScreens.palletSpan_m", "m", top_trace_set))
    pal_wb = float(_strict_qty(sss["palletWheelbase_m"], "structuralAndSafetyScreens.palletWheelbase_m", "m", top_trace_set))
    if pal_wb >= pal_span:
        raise ConfigError("palletWheelbase_m must be < palletSpan_m")
    pal_i = float(_strict_qty(sss["palletStringerMomentOfInertia_m4"], "structuralAndSafetyScreens.palletStringerMomentOfInertia_m4", "m^4", top_trace_set))
    pal_s = float(_strict_qty(sss["palletStringerSectionModulus_m3"], "structuralAndSafetyScreens.palletStringerSectionModulus_m3", "m^3", top_trace_set))
    hdr_span = float(_strict_qty(sss["headerBeamSpan_m"], "structuralAndSafetyScreens.headerBeamSpan_m", "m", top_trace_set))
    l_drop = float(_strict_qty(sss["latchFreeDropHeight_m"], "structuralAndSafetyScreens.latchFreeDropHeight_m", "m", top_trace_set))
    l_stiff = float(_strict_qty(sss["latchStopStiffness_N_m"], "structuralAndSafetyScreens.latchStopStiffness_N_m", "N/m", top_trace_set))
    l_area = float(_strict_qty(sss["latchPawlShearAreaEach_m2"], "structuralAndSafetyScreens.latchPawlShearAreaEach_m2", "m^2", top_trace_set))
    l_fy = float(_strict_qty(sss["latchPawlYieldStrength_Pa"], "structuralAndSafetyScreens.latchPawlYieldStrength_Pa", "Pa", top_trace_set))
    l_pawls = int(_strict_qty(sss["activeArrestPawlsPerPallet"], "structuralAndSafetyScreens.activeArrestPawlsPerPallet", "1", top_trace_set, integer_only=True))
    bp_w = float(_strict_qty(sss["baseplateWidth_m"], "structuralAndSafetyScreens.baseplateWidth_m", "m", top_trace_set))
    conc_brg = float(_strict_qty(sss["concreteAllowableBearing_MPa"], "structuralAndSafetyScreens.concreteAllowableBearing_MPa", "MPa", top_trace_set))
    seis_g = float(_strict_qty(sss["lateralSeismicCoeffG"], "structuralAndSafetyScreens.lateralSeismicCoeffG", "1", top_trace_set))
    wind_pa = float(_strict_qty(sss["windPressure_Pa"], "structuralAndSafetyScreens.windPressure_Pa", "Pa", top_trace_set))

    wr_n = int(_strict_qty(alt["wireRopesPerBay"], "alternativeActuation.wireRopesPerBay", "1", top_trace_set, integer_only=True))
    wr_brk = float(_strict_qty(alt["wireRopeBreakingLoad_N"], "alternativeActuation.wireRopeBreakingLoad_N", "N", top_trace_set))
    wr_drum = float(_strict_qty(alt["winchDrumPitchDiameter_m"], "alternativeActuation.winchDrumPitchDiameter_m", "m", top_trace_set))
    wr_deff = float(_strict_qty(alt["winchDrumEfficiency"], "alternativeActuation.winchDrumEfficiency", "1", top_trace_set))
    wr_geff = float(_strict_qty(alt["winchGearMotorEfficiency"], "alternativeActuation.winchGearMotorEfficiency", "1", top_trace_set))
    if not (0.0 < wr_deff <= 1.0 and 0.0 < wr_geff <= 1.0):
        raise ConfigError("wire rope winch efficiencies must be in (0, 1]")
    sj_n = int(_strict_qty(alt["screwJacksPerBay"], "alternativeActuation.screwJacksPerBay", "1", top_trace_set, integer_only=True))
    sj_dm = float(_strict_qty(alt["screwMeanDiameter_m"], "alternativeActuation.screwMeanDiameter_m", "m", top_trace_set))
    sj_lead = float(_strict_qty(alt["screwLead_m"], "alternativeActuation.screwLead_m", "m", top_trace_set))
    sj_mu = float(_strict_qty(alt["screwThreadFrictionCoeff"], "alternativeActuation.screwThreadFrictionCoeff", "1", top_trace_set))
    sj_dmin = float(_strict_qty(alt["screwMinorDiameter_m"], "alternativeActuation.screwMinorDiameter_m", "m", top_trace_set))
    if sj_dmin >= sj_dm:
        raise ConfigError("screwMinorDiameter_m must be < screwMeanDiameter_m")
    sj_geff = float(_strict_qty(alt["screwGearMotorEfficiency"], "alternativeActuation.screwGearMotorEfficiency", "1", top_trace_set))
    if not (0.0 < sj_geff <= 1.0):
        raise ConfigError("screwGearMotorEfficiency must be in (0, 1]")

    ov_s = float(_strict_qty(stb["interlockAndLatchOverhead_s"], "spaceTimeAndBatch.interlockAndLatchOverhead_s", "s", top_trace_set, allow_zero=True))
    ref_m2 = float(_strict_qty(stb["referenceSurfaceStallPlusAisle_m2"], "spaceTimeAndBatch.referenceSurfaceStallPlusAisle_m2", "m^2", top_trace_set))
    base_h = float(_strict_qty(stb["baseSingleUnitShopHours_h"], "spaceTimeAndBatch.baseSingleUnitShopHours_h", "h", top_trace_set))
    jig_h = float(_strict_qty(stb["oneTimeJigAndFixtureHours_h"], "spaceTimeAndBatch.oneTimeJigAndFixtureHours_h", "h", top_trace_set, allow_zero=True))
    floor_f = float(_strict_qty(stb["learningCurveFloorFactor"], "spaceTimeAndBatch.learningCurveFloorFactor", "1", top_trace_set))
    if not (0.3 <= floor_f <= 1.0):
        raise ConfigError("learningCurveFloorFactor must be in [0.3, 1.0]")

    canonical_in = json.dumps(raw, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return MpgMechanicsInput(
        input_sha256=hashlib.sha256(canonical_in).hexdigest(),
        trace_ids=tuple(tids),
        max_vehicle_mass_kg=max_v,
        pallet_steel_mass_kg=pal_m,
        dynamic_lift_factor=dyn_f,
        eccentric_load_factor=ecc_f,
        col_outer_width_m=b,
        col_wall_thickness_m=t,
        col_unbraced_height_m=h_col,
        col_effective_k=k_eff,
        col_sway_k=k_sway,
        steel_e_pa=e_pa,
        steel_fy_pa=fy_pa,
        steel_density_kg_m3=rho_steel,
        columns_per_bay=n_col,
        tower_outer_width_m=tw_b,
        tower_wall_thickness_m=tw_t,
        tower_height_m=tw_h,
        tower_levels=tw_lvl,
        cyl_count_per_bay=n_cyl,
        reeving_ratio=reev,
        reeving_sheave_eff=eta_shv,
        cyl_bore_m=bore,
        cyl_rod_d_m=rod,
        direct_acting_bore_m=da_bore,
        direct_acting_rod_d_m=da_rod,
        cyl_dead_length_m=dead_l,
        lift_stroke_m=stroke,
        lift_velocity_mps=v_lift,
        electric_motor_eff=eta_mot,
        hydraulic_circuit_eff=eta_cir,
        hyd_fluid_vol_l=fluid_l,
        seal_replacement_stroke_km=seal_km,
        fluid_change_interval_h=fluid_h,
        cycles_per_day=cyc_day,
        active_lifting_bays_sharing_hpu=hpu_bays,
        tier_clear_height_m=tier_clear,
        fluid_calendar_cap_yr=fluid_cap_yr,
        hpu_nominal_rating_w=hpu_nom_w,
        sheave_pin_diameter_m=pin_d,
        sheave_pin_yield_pa=pin_fy,
        chains_per_bay=n_chn,
        chain_uts_n=uts,
        sprocket_radius_m=r_spr,
        sprocket_eff=eta_spr,
        chain_gearmotor_eff=eta_gm,
        chain_elongation_limit_pct=chn_elim,
        chain_elongation_per_10k_pct=chn_rate,
        bay_shift_m=shift_m,
        shuttle_v_mps=v_sht,
        shuttle_a_mps2=a_sht,
        mu_uhmwpe=mu_u,
        mu_bare_steel=mu_s,
        shuttle_drive_eff=eta_sht,
        uhmwpe_wear_allowance_mm=wear_mm,
        uhmwpe_wear_rate_mm_per_10km=wear_rate,
        ground_shuttle_pallets_sharing_bays=gnd_shuttles,
        uhmwpe_pad_area_m2=pad_area,
        uhmwpe_allowable_dry_pv_mpa_mps=pv_lim,
        pallet_span_m=pal_span,
        pallet_wheelbase_m=pal_wb,
        pallet_stringer_i_m4=pal_i,
        pallet_stringer_s_m3=pal_s,
        header_beam_span_m=hdr_span,
        latch_free_drop_m=l_drop,
        latch_stop_stiffness_n_m=l_stiff,
        latch_pawl_shear_area_m2=l_area,
        latch_pawl_yield_pa=l_fy,
        active_arrest_pawls=l_pawls,
        baseplate_width_m=bp_w,
        concrete_allowable_bearing_mpa=conc_brg,
        lateral_seismic_g=seis_g,
        wind_pressure_pa=wind_pa,
        wire_ropes_per_bay=wr_n,
        wire_rope_breaking_n=wr_brk,
        winch_drum_pitch_d_m=wr_drum,
        winch_drum_eff=wr_deff,
        winch_gearmotor_eff=wr_geff,
        screw_jacks_per_bay=sj_n,
        screw_mean_d_m=sj_dm,
        screw_lead_m=sj_lead,
        screw_mu_thread=sj_mu,
        screw_minor_d_m=sj_dmin,
        screw_gearmotor_eff=sj_geff,
        interlock_latch_s=ov_s,
        ref_surface_stall_m2=ref_m2,
        base_shop_hours_h=base_h,
        jig_fixture_hours_h=jig_h,
        learning_floor=floor_f,
        raw_inputs=inputs,
    )


def _hss_column_case(
    *,
    b: float,
    t: float,
    height_m: float,
    k_factor: float,
    steel_e_pa: float,
    steel_fy_pa: float,
    steel_density_kg_m3: float,
    superimposed_axial_n: float,
    g: float,
) -> dict[str, float]:
    b_in = b - 2.0 * t
    area_m2 = b * b - b_in * b_in
    inertia_m4 = (b ** 4 - b_in ** 4) / 12.0
    r_gyr = math.sqrt(inertia_m4 / area_m2)
    kl = k_factor * height_m
    slenderness = kl / r_gyr
    p_cr = (math.pi ** 2 * steel_e_pa * inertia_m4) / (kl ** 2)
    # AISC E3 / Johnson inelastic-to-elastic flexural buckling curve.
    aisc_limit = 4.71 * math.sqrt(steel_e_pa / steel_fy_pa)
    fe_pa = (math.pi ** 2 * steel_e_pa) / (slenderness ** 2)
    if slenderness <= aisc_limit:
        fcr_pa = (0.658 ** (steel_fy_pa / fe_pa)) * steel_fy_pa
    else:
        fcr_pa = 0.877 * fe_pa
    aisc_pn_n = fcr_pa * area_m2
    self_weight_n = area_m2 * height_m * steel_density_kg_m3 * g
    total_axial_n = superimposed_axial_n + self_weight_n
    stress_pa = total_axial_n / area_m2
    return {
        "sectionArea_m2": round(area_m2, 6),
        "secondMomentOfArea_m4": round(inertia_m4, 8),
        "radiusOfGyration_m": round(r_gyr, 5),
        "effectiveLengthFactorK": round(k_factor, 3),
        "effectiveLength_m": round(kl, 3),
        "slendernessRatio": round(slenderness, 3),
        "selfWeightPerColumn_N": round(self_weight_n, 2),
        "designAxialLoad_N": round(total_axial_n, 2),
        "axialStress_Pa": round(stress_pa, 1),
        "eulerCriticalLoad_N": round(p_cr, 1),
        "eulerBucklingScreenRatio": round(p_cr / total_axial_n, 3),
        "aiscTransitionSlenderness": round(aisc_limit, 3),
        "aiscCriticalStress_Pa": round(fcr_pa, 1),
        "aiscCriticalLoad_N": round(aisc_pn_n, 1),
        "aiscBucklingScreenRatio": round(aisc_pn_n / total_axial_n, 3),
        "grossYieldScreenRatio": round(steel_fy_pa / stress_pa, 3),
    }


def _evaluate_hydraulic_topology(
    *,
    label: str,
    reeving_ratio: int,
    sheave_eff: float,
    bore_m: float,
    rod_d_m: float,
    cyl_count: int,
    dead_length_m: float,
    tier_clear_height_m: float,
    lift_stroke_m: float,
    lift_velocity_mps: float,
    static_weight_n: float,
    design_lift_force_n: float,
    eccentric_factor: float,
    motor_eff: float,
    hyd_circuit_eff: float,
    steel_e_pa: float,
    fluid_vol_l: float,
    seal_stroke_km: float,
    fluid_change_h: float,
    fluid_calendar_cap_yr: float,
    active_bays_sharing_hpu: int,
    hpu_nominal_rating_w: float,
    cycles_per_day: int,
    chain_uts_n: float,
    chain_elongation_limit_pct: float,
    chain_elongation_per_10k_pct: float,
    sheave_pin_diameter_m: float,
    sheave_pin_yield_pa: float,
) -> dict[str, Any]:
    cyl_stroke_m = lift_stroke_m / reeving_ratio
    cyl_velocity_mps = lift_velocity_mps / reeving_ratio
    retracted_pin_length_m = cyl_stroke_m + dead_length_m
    extended_pin_length_m = 2.0 * cyl_stroke_m + dead_length_m
    fits_without_pit = retracted_pin_length_m <= tier_clear_height_m + 1e-9

    single_piston_area_m2 = math.pi * (bore_m ** 2) / 4.0
    total_piston_area_m2 = cyl_count * single_piston_area_m2

    # Reeving amplifies total required cylinder force by reeving_ratio / sheave_eff.
    total_cyl_force_sym_n = (design_lift_force_n * reeving_ratio) / sheave_eff
    per_cyl_force_sym_n = total_cyl_force_sym_n / cyl_count
    per_cyl_force_ecc_n = per_cyl_force_sym_n * eccentric_factor

    req_pressure_sym_pa = total_cyl_force_sym_n / total_piston_area_m2
    req_pressure_ecc_pa = per_cyl_force_ecc_n / single_piston_area_m2
    req_flow_m3_s = total_piston_area_m2 * cyl_velocity_mps
    req_flow_lpm = req_flow_m3_s * 60000.0

    # Separated thermal paths (matching AN-HYD-001A conventions):
    # P_useful (load) -> P_hyd_output = P_useful / sheave_eff -> P_shaft = P_hyd_output / hyd_circuit_eff
    # -> P_elec = P_shaft / motor_eff.
    useful_lift_power_w = design_lift_force_n * lift_velocity_mps
    hyd_output_power_w = useful_lift_power_w / sheave_eff
    shaft_input_power_w = hyd_output_power_w / hyd_circuit_eff
    elec_input_power_w = shaft_input_power_w / motor_eff

    lift_time_s = lift_stroke_m / lift_velocity_mps
    elec_energy_per_lift_wh = (elec_input_power_w * lift_time_s) / 3600.0

    motor_heat_lift_kj = ((elec_input_power_w - shaft_input_power_w) * lift_time_s) / 1000.0
    sheave_heat_lift_kj = ((hyd_output_power_w - useful_lift_power_w) * lift_time_s) / 1000.0
    oil_heat_lift_kj = ((shaft_input_power_w - hyd_output_power_w) * lift_time_s) / 1000.0

    # Lowering potential energy dissipated across counterbalance / lowering metering valve into oil.
    lowering_pe_kj = (static_weight_n * lift_stroke_m) / 1000.0
    sheave_heat_lowering_kj = lowering_pe_kj * (1.0 - sheave_eff)
    oil_heat_lowering_kj = lowering_pe_kj * sheave_eff
    total_oil_heat_cycle_kj = oil_heat_lift_kj + oil_heat_lowering_kj
    oil_mass_kg = (fluid_vol_l / 1000.0) * ISO46_OIL_DENSITY_KG_M3
    oil_adiabatic_rise_k = (total_oil_heat_cycle_kj * 1000.0) / (oil_mass_kg * ISO46_OIL_CP_J_KG_K)

    # Extended pin-to-pin rod Euler buckling screen under eccentric governing cylinder load.
    rod_inertia_m4 = math.pi * (rod_d_m ** 4) / 64.0
    rod_p_cr_n = (math.pi ** 2 * steel_e_pa * rod_inertia_m4) / (extended_pin_length_m ** 2)
    rod_buckling_ratio = rod_p_cr_n / per_cyl_force_ecc_n

    # Quantitative wear & maintenance cycle projection (rod stroke-km, 3-bay shared HPU hours, calendar cap).
    rod_travel_per_full_cycle_m = 2.0 * cyl_stroke_m
    seal_life_cycles = (seal_stroke_km * 1000.0) / rod_travel_per_full_cycle_m
    seal_life_years = seal_life_cycles / (cycles_per_day * 365.0)
    single_bay_hpu_hours_yr = (lift_time_s * cycles_per_day * 365.0) / 3600.0
    shared_hpu_hours_yr = single_bay_hpu_hours_yr * active_bays_sharing_hpu
    hours_based_fluid_yr = fluid_change_h / shared_hpu_hours_yr
    effective_fluid_yr = min(hours_based_fluid_yr, fluid_calendar_cap_yr)

    # Multi-bay simultaneous HPU demand and passive 55 L steel reservoir peak-hour thermal balance (20% daily cycles in peak hr).
    sim_elec_w = active_bays_sharing_hpu * elec_input_power_w
    sim_flow_lpm = active_bays_sharing_hpu * req_flow_lpm
    peak_hr_cycles = 0.20 * active_bays_sharing_hpu * cycles_per_day
    peak_hr_oil_heat_w = (peak_hr_cycles * total_oil_heat_cycle_kj * 1000.0) / 3600.0
    reservoir_ss_dt_k = peak_hr_oil_heat_w / RESERVOIR_CONVECTIVE_UA_W_K

    out: dict[str, Any] = {
        "topologyLabel": label,
        "reevingRatio": reeving_ratio,
        "cylinderStroke_m": round(cyl_stroke_m, 4),
        "retractedPinToPinLength_m": round(retracted_pin_length_m, 4),
        "fitsSingleTierWithoutPit": fits_without_pit,
        "extendedPinToPinLength_m": round(extended_pin_length_m, 4),
        "cylinderBore_m": round(bore_m, 4),
        "cylinderRodDiameter_m": round(rod_d_m, 4),
        "totalPistonArea_m2": round(total_piston_area_m2, 8),
        "perCylinderSymmetricForce_N": round(per_cyl_force_sym_n, 2),
        "perCylinderEccentricForce_N": round(per_cyl_force_ecc_n, 2),
        "requiredOperatingPressure_Pa": round(req_pressure_sym_pa, 1),
        "requiredOperatingPressure_MPa": round(req_pressure_sym_pa / 1e6, 3),
        "eccentricPeakPressure_MPa": round(req_pressure_ecc_pa / 1e6, 3),
        "requiredFlow_m3_s": round(req_flow_m3_s, 7),
        "requiredFlow_L_min": round(req_flow_lpm, 2),
        "usefulLiftPower_W": round(useful_lift_power_w, 2),
        "hydraulicShaftInputPower_W": round(shaft_input_power_w, 2),
        "motorElectricalInputPower_W": round(elec_input_power_w, 2),
        "singleTierLiftTime_s": round(lift_time_s, 2),
        "electricalEnergyPerLift_Wh": round(elec_energy_per_lift_wh, 3),
        "electricMotorHeatRejectedLift_kJ": round(motor_heat_lift_kj, 3),
        "sheaveBearingHeatLift_kJ": round(sheave_heat_lift_kj, 3),
        "sheaveBearingHeatLowering_kJ": round(sheave_heat_lowering_kj, 3),
        "oilHeatRejectedLift_kJ": round(oil_heat_lift_kj, 3),
        "loweringPotentialEnergy_kJ": round(lowering_pe_kj, 3),
        "oilHeatRejectedLowering_kJ": round(oil_heat_lowering_kj, 3),
        "oilHeatRejectedPerLift_kJ": round(total_oil_heat_cycle_kj, 3),
        "oilHeatRejectedFullCycle_kJ": round(total_oil_heat_cycle_kj, 3),
        "oilAdiabaticTempRisePerCycle_K": round(oil_adiabatic_rise_k, 3),
        "rodEulerCriticalLoad_N": round(rod_p_cr_n, 1),
        "rodEulerBucklingRatio": round(rod_buckling_ratio, 3),
        "pressurizedHydraulicFluid_L": round(fluid_vol_l, 1),
        "sharedHpuMultiBayScreen": {
            "activeLiftingBaysSharingHpu": active_bays_sharing_hpu,
            "hpuNominalRating_W": round(hpu_nominal_rating_w, 1),
            "simultaneousAllBaysElectricalPower_W": round(sim_elec_w, 2),
            "simultaneousAllBaysFlow_L_min": round(sim_flow_lpm, 2),
            "requiresSequentialBayInterlock": sim_elec_w > hpu_nominal_rating_w,
            "peakHourOilHeatLoad_W": round(peak_hr_oil_heat_w, 2),
            "reservoirSteadyStateTempRise_K": round(reservoir_ss_dt_k, 2),
        },
        "wearAndMaintenanceModel": {
            "rodTravelPerCycle_m": round(rod_travel_per_full_cycle_m, 4),
            "estimatedSealLifeCycles": round(seal_life_cycles, 0),
            "estimatedSealInterval_yr": round(seal_life_years, 2),
            "estimatedHpuRunHoursPerYear_h": round(shared_hpu_hours_yr, 1),
            "hoursBasedFluidServiceInterval_yr": round(hours_based_fluid_yr, 2),
            "calendarFluidOxidationCap_yr": round(fluid_calendar_cap_yr, 2),
            "estimatedFluidServiceInterval_yr": round(effective_fluid_yr, 2),
        },
        "maintenanceFocus": (
            "Rod wiper/piston seal inspection, ISO 46 fluid filtration (3-yr calendar cap), hose age replacement, "
            "2:1 lift-chain elongation gauging, sheave pin lubrication, and drip containment."
            if reeving_ratio > 1
            else "Upsized rod seal/wiper inspection, ISO 46 fluid filtration (3-yr calendar cap), foundation pit drainage, hose age replacement, and drip containment."
        ),
    }
    if reeving_ratio > 1:
        strand_sym_n = design_lift_force_n / (cyl_count * sheave_eff)
        strand_ecc_n = strand_sym_n * eccentric_factor
        pin_double_shear_area_m2 = 2.0 * math.pi * (sheave_pin_diameter_m ** 2) / 4.0
        pin_shear_pa = per_cyl_force_ecc_n / pin_double_shear_area_m2
        pin_shear_yield_pa = 0.577 * sheave_pin_yield_pa
        lift_chain_cycles = (chain_elongation_limit_pct / chain_elongation_per_10k_pct) * 10000.0
        lift_chain_yr = lift_chain_cycles / (cycles_per_day * 365.0)
        out["reevingChainAndSheaveScreen"] = {
            "perStrandSymmetricTension_N": round(strand_sym_n, 2),
            "perStrandEccentricTension_N": round(strand_ecc_n, 2),
            "chainUtsSafetyRatio": round(chain_uts_n / strand_ecc_n, 3),
            "sheavePinDiameter_m": round(sheave_pin_diameter_m, 4),
            "sheavePinDoubleShearLoad_N": round(per_cyl_force_ecc_n, 2),
            "sheavePinShearStress_MPa": round(pin_shear_pa / 1e6, 2),
            "sheavePinShearSafetyRatio": round(pin_shear_yield_pa / pin_shear_pa, 3),
            "estimatedLiftChainLifeCycles": round(lift_chain_cycles, 0),
            "estimatedLiftChainInterval_yr": round(lift_chain_yr, 2),
        }
    return out


def calculate_mpg_mechanics(model: MpgMechanicsInput) -> dict[str, Any]:
    """Run deterministic SI structural, hydraulic vs. chain, shuttle, space-time, and batch-fab screening."""

    g = STANDARD_GRAVITY_MPS2
    total_mass = model.max_vehicle_mass_kg + model.pallet_steel_mass_kg
    static_weight_n = total_mass * g
    design_lift_force_n = static_weight_n * model.dynamic_lift_factor

    # 1. Multi-variant HSS column screens (exterior single-bay, interior 2-bay, sway K=2.0, 4-level tower)
    ext_superimposed_n = (design_lift_force_n * model.eccentric_load_factor) / model.columns_per_bay
    ext_col = _hss_column_case(
        b=model.col_outer_width_m,
        t=model.col_wall_thickness_m,
        height_m=model.col_unbraced_height_m,
        k_factor=model.col_effective_k,
        steel_e_pa=model.steel_e_pa,
        steel_fy_pa=model.steel_fy_pa,
        steel_density_kg_m3=model.steel_density_kg_m3,
        superimposed_axial_n=ext_superimposed_n,
        g=g,
    )
    # Interior column between two adjacent bays carries two half-bays simultaneously
    int_superimposed_n = 2.0 * ext_superimposed_n
    int_col_braced = _hss_column_case(
        b=model.col_outer_width_m,
        t=model.col_wall_thickness_m,
        height_m=model.col_unbraced_height_m,
        k_factor=model.col_effective_k,
        steel_e_pa=model.steel_e_pa,
        steel_fy_pa=model.steel_fy_pa,
        steel_density_kg_m3=model.steel_density_kg_m3,
        superimposed_axial_n=int_superimposed_n,
        g=g,
    )
    int_col_sway = _hss_column_case(
        b=model.col_outer_width_m,
        t=model.col_wall_thickness_m,
        height_m=model.col_unbraced_height_m,
        k_factor=model.col_sway_k,
        steel_e_pa=model.steel_e_pa,
        steel_fy_pa=model.steel_fy_pa,
        steel_density_kg_m3=model.steel_density_kg_m3,
        superimposed_axial_n=int_superimposed_n,
        g=g,
    )
    # 4-level x 2-bay tower interior column: (tower_levels - 1) upper tiers x 2 bays
    upper_tiers = model.tower_levels - 1
    tower_superimposed_n = upper_tiers * 2.0 * ext_superimposed_n
    tower_col_braced = _hss_column_case(
        b=model.tower_outer_width_m,
        t=model.tower_wall_thickness_m,
        height_m=model.tower_height_m,
        k_factor=model.col_effective_k,
        steel_e_pa=model.steel_e_pa,
        steel_fy_pa=model.steel_fy_pa,
        steel_density_kg_m3=model.steel_density_kg_m3,
        superimposed_axial_n=tower_superimposed_n,
        g=g,
    )
    tower_col_sway = _hss_column_case(
        b=model.tower_outer_width_m,
        t=model.tower_wall_thickness_m,
        height_m=model.tower_height_m,
        k_factor=model.col_sway_k,
        steel_e_pa=model.steel_e_pa,
        steel_fy_pa=model.steel_fy_pa,
        steel_density_kg_m3=model.steel_density_kg_m3,
        superimposed_axial_n=tower_superimposed_n,
        g=g,
    )

    gantry_column_screen = {
        **ext_col,
        "interiorTwoBayColumnScreen": int_col_braced,
        "swayK2Sensitivity": int_col_sway,
        "tower4LevelColumnScreen": {
            "upperLoadedTiers": upper_tiers,
            "bracedK1": tower_col_braced,
            "unbracedSwayK2": tower_col_sway,
        },
    }

    # 2. Canonical 2:1 chain-over-sheave hydraulic baseline + upsized direct-acting comparison
    hyd_baseline = _evaluate_hydraulic_topology(
        label="2:1 chain-over-sheave reeved hydraulic cylinders (canonical OCE-MPG-01 baseline)",
        reeving_ratio=model.reeving_ratio,
        sheave_eff=model.reeving_sheave_eff,
        bore_m=model.cyl_bore_m,
        rod_d_m=model.cyl_rod_d_m,
        cyl_count=model.cyl_count_per_bay,
        dead_length_m=model.cyl_dead_length_m,
        tier_clear_height_m=model.tier_clear_height_m,
        lift_stroke_m=model.lift_stroke_m,
        lift_velocity_mps=model.lift_velocity_mps,
        static_weight_n=static_weight_n,
        design_lift_force_n=design_lift_force_n,
        eccentric_factor=model.eccentric_load_factor,
        motor_eff=model.electric_motor_eff,
        hyd_circuit_eff=model.hydraulic_circuit_eff,
        steel_e_pa=model.steel_e_pa,
        fluid_vol_l=model.hyd_fluid_vol_l,
        seal_stroke_km=model.seal_replacement_stroke_km,
        fluid_change_h=model.fluid_change_interval_h,
        fluid_calendar_cap_yr=model.fluid_calendar_cap_yr,
        active_bays_sharing_hpu=model.active_lifting_bays_sharing_hpu,
        hpu_nominal_rating_w=model.hpu_nominal_rating_w,
        cycles_per_day=model.cycles_per_day,
        chain_uts_n=model.chain_uts_n,
        chain_elongation_limit_pct=model.chain_elongation_limit_pct,
        chain_elongation_per_10k_pct=model.chain_elongation_per_10k_pct,
        sheave_pin_diameter_m=model.sheave_pin_diameter_m,
        sheave_pin_yield_pa=model.sheave_pin_yield_pa,
    )
    hyd_direct_upsized = _evaluate_hydraulic_topology(
        label="1:1 direct-acting upsized hydraulic cylinders (>=65 mm rod, 4.40 m extended comparison)",
        reeving_ratio=1,
        sheave_eff=1.0,
        bore_m=model.direct_acting_bore_m,
        rod_d_m=model.direct_acting_rod_d_m,
        cyl_count=model.cyl_count_per_bay,
        dead_length_m=model.cyl_dead_length_m,
        tier_clear_height_m=model.tier_clear_height_m,
        lift_stroke_m=model.lift_stroke_m,
        lift_velocity_mps=model.lift_velocity_mps,
        static_weight_n=static_weight_n,
        design_lift_force_n=design_lift_force_n,
        eccentric_factor=model.eccentric_load_factor,
        motor_eff=model.electric_motor_eff,
        hyd_circuit_eff=model.hydraulic_circuit_eff,
        steel_e_pa=model.steel_e_pa,
        fluid_vol_l=model.hyd_fluid_vol_l,
        seal_stroke_km=model.seal_replacement_stroke_km,
        fluid_change_h=model.fluid_change_interval_h,
        fluid_calendar_cap_yr=model.fluid_calendar_cap_yr,
        active_bays_sharing_hpu=model.active_lifting_bays_sharing_hpu,
        hpu_nominal_rating_w=model.hpu_nominal_rating_w,
        cycles_per_day=model.cycles_per_day,
        chain_uts_n=model.chain_uts_n,
        chain_elongation_limit_pct=model.chain_elongation_limit_pct,
        chain_elongation_per_10k_pct=model.chain_elongation_per_10k_pct,
        sheave_pin_diameter_m=model.sheave_pin_diameter_m,
        sheave_pin_yield_pa=model.sheave_pin_yield_pa,
    )

    # 3. Mechanical roller-chain, wire-rope winch & trapezoidal screw-jack vertical comparisons
    sym_chain_tension_n = design_lift_force_n / (model.chains_per_bay * model.sprocket_eff)
    ecc_chain_tension_n = sym_chain_tension_n * model.eccentric_load_factor
    chain_uts_ratio = model.chain_uts_n / ecc_chain_tension_n
    sprocket_torque_nm = ecc_chain_tension_n * model.sprocket_radius_m
    useful_lift_power_w = design_lift_force_n * model.lift_velocity_mps
    lift_time_s = model.lift_stroke_m / model.lift_velocity_mps
    chain_elec_power_w = useful_lift_power_w / (model.sprocket_eff * model.chain_gearmotor_eff)
    chain_energy_per_lift_wh = (chain_elec_power_w * lift_time_s) / 3600.0
    chain_motor_gearbox_heat_kj = ((chain_elec_power_w - useful_lift_power_w) * lift_time_s) / 1000.0
    chain_life_cycles = (model.chain_elongation_limit_pct / model.chain_elongation_per_10k_pct) * 10000.0
    chain_life_years = chain_life_cycles / (model.cycles_per_day * 365.0)
    chain_lowering_regen_or_brake_kj = (static_weight_n * model.lift_stroke_m * model.sprocket_eff) / 1000.0

    # 3b. Wire-rope grooved-drum winch comparison (6x19 IWRC 12 mm rope, D/d = 20)
    wr_sym_tension_n = design_lift_force_n / (model.wire_ropes_per_bay * model.winch_drum_eff)
    wr_ecc_tension_n = wr_sym_tension_n * model.eccentric_load_factor
    wr_uts_ratio = model.wire_rope_breaking_n / wr_ecc_tension_n
    wr_drum_torque_nm = wr_ecc_tension_n * (model.winch_drum_pitch_d_m / 2.0)
    wr_elec_power_w = useful_lift_power_w / (model.winch_drum_eff * model.winch_gearmotor_eff)
    wr_energy_wh = (wr_elec_power_w * lift_time_s) / 3600.0
    wr_heat_kj = ((wr_elec_power_w - useful_lift_power_w) * lift_time_s) / 1000.0
    wr_d_over_d = model.winch_drum_pitch_d_m / 0.012
    wr_bend_fatigue_cycles = 35000.0 * ((wr_d_over_d / 20.0) ** 2)
    wr_bend_fatigue_yr = wr_bend_fatigue_cycles / (model.cycles_per_day * 365.0)

    # 3c. Self-locking trapezoidal leadscrew jack comparison (Tr50x8, 30 deg included thread flank angle -> alpha_n = 15 deg)
    sj_lead_angle_rad = math.atan(model.screw_lead_m / (math.pi * model.screw_mean_d_m))
    sj_fric_angle_rad = math.atan(model.screw_mu_thread / math.cos(math.radians(15.0)))
    sj_self_locking = sj_fric_angle_rad > sj_lead_angle_rad
    sj_thread_eff = math.tan(sj_lead_angle_rad) / math.tan(sj_lead_angle_rad + sj_fric_angle_rad)
    sj_elec_power_w = useful_lift_power_w / (sj_thread_eff * model.screw_gearmotor_eff)
    sj_energy_wh = (sj_elec_power_w * lift_time_s) / 3600.0
    sj_thread_heat_kj = ((useful_lift_power_w / sj_thread_eff - useful_lift_power_w) * lift_time_s) / 1000.0
    sj_per_screw_ecc_n = (design_lift_force_n * model.eccentric_load_factor) / model.screw_jacks_per_bay
    sj_torque_nm = sj_per_screw_ecc_n * (model.screw_mean_d_m / 2.0) * math.tan(sj_lead_angle_rad + sj_fric_angle_rad)
    sj_i_m4 = math.pi * (model.screw_minor_d_m ** 4) / 64.0
    sj_p_cr_n = (math.pi ** 2 * model.steel_e_pa * sj_i_m4) / (model.lift_stroke_m ** 2)
    sj_buckling_ratio = sj_p_cr_n / sj_per_screw_ecc_n

    # 4. Horizontal pallet shuttle: exact trapezoidal/triangular kinematics & non-regenerative W_pos
    def _shuttle_metrics(mu: float, *, include_wear: bool = False) -> dict[str, Any]:
        d = model.bay_shift_m
        v_cmd = model.shuttle_v_mps
        a = model.shuttle_a_mps2
        d_crit = (v_cmd ** 2) / a
        if d >= d_crit:
            profile_type = "trapezoidal"
            v_peak = v_cmd
            t_acc = v_cmd / a
            d_acc = 0.5 * d_crit
            d_dec = d_acc
            d_cruise = d - d_crit
            t_cruise = d_cruise / v_cmd
            t_shift_s = 2.0 * t_acc + t_cruise
        else:
            profile_type = "triangular"
            v_peak = math.sqrt(a * d)
            t_acc = v_peak / a
            d_acc = 0.5 * d
            d_dec = 0.5 * d
            d_cruise = 0.0
            t_cruise = 0.0
            t_shift_s = 2.0 * t_acc

        f_fric = mu * static_weight_n
        f_accel = total_mass * a
        f_peak = f_fric + f_accel
        p_steady_w = (f_fric * v_peak) / model.shuttle_drive_eff
        p_peak_w = (f_peak * v_peak) / model.shuttle_drive_eff

        # Exact non-regenerative positive mechanical work W_pos across accel, cruise, and decel phases.
        w_accel_j = (f_fric + f_accel) * d_acc
        w_cruise_j = f_fric * d_cruise
        w_decel_j = max(0.0, f_fric - f_accel) * d_dec
        w_pos_j = w_accel_j + w_cruise_j + w_decel_j
        e_shift_wh = (w_pos_j / model.shuttle_drive_eff) / 3600.0

        out: dict[str, Any] = {
            "kinematicProfile": profile_type,
            "peakAchievedVelocity_mps": round(v_peak, 4),
            "frictionCoefficient": round(mu, 4),
            "slidingFrictionForce_N": round(f_fric, 2),
            "accelerationForce_N": round(f_accel, 2),
            "peakDriveForce_N": round(f_peak, 2),
            "steadyMotorElectricalPower_W": round(p_steady_w, 2),
            "peakMotorElectricalPower_W": round(p_peak_w, 2),
            "singleBayShiftTime_s": round(t_shift_s, 2),
            "positiveMechanicalWork_J": round(w_pos_j, 2),
            "energyPerBayShift_Wh": round(e_shift_wh, 3),
        }
        if include_wear:
            slide_life_km = (model.uhmwpe_wear_allowance_mm / model.uhmwpe_wear_rate_mm_per_10km) * 10.0
            slide_life_shifts = (slide_life_km * 1000.0) / d
            slide_life_years = slide_life_shifts / (model.cycles_per_day * 2.0 * 365.0)
            shared_duty_mult = model.active_lifting_bays_sharing_hpu / model.ground_shuttle_pallets_sharing_bays
            center_bay_yr = slide_life_years / shared_duty_mult
            out["wearPadReplacementModel"] = {
                "wearThicknessAllowance_mm": round(model.uhmwpe_wear_allowance_mm, 2),
                "estimatedSlidingDistanceLife_km": round(slide_life_km, 2),
                "estimatedBayShiftsToReplace": round(slide_life_shifts, 0),
                "estimatedWearPadInterval_yr": round(slide_life_years, 2),
                "centerBaySharedDutyMultiplier": round(shared_duty_mult, 3),
                "centerBayGoverningInterval_yr": round(center_bay_yr, 2),
            }
        return out

    uhmwpe_shuttle = _shuttle_metrics(model.mu_uhmwpe, include_wear=True)
    steel_shuttle = _shuttle_metrics(model.mu_bare_steel, include_wear=False)

    # 4b. UHMWPE pad contact pressure & dry PV tribology screen
    uhmwpe_contact_pa = static_weight_n / model.uhmwpe_pad_area_m2
    uhmwpe_contact_mpa = uhmwpe_contact_pa / 1e6
    uhmwpe_pv_mpa_mps = uhmwpe_contact_mpa * uhmwpe_shuttle["peakAchievedVelocity_mps"]
    uhmwpe_tribology_screen = {
        "totalPadContactArea_m2": round(model.uhmwpe_pad_area_m2, 4),
        "padContactPressure_MPa": round(uhmwpe_contact_mpa, 4),
        "pvProduct_MPa_mps": round(uhmwpe_pv_mpa_mps, 4),
        "allowableDryPv_MPa_mps": round(model.uhmwpe_allowable_dry_pv_mpa_mps, 4),
        "pvSafetyMarginRatio": round(model.uhmwpe_allowable_dry_pv_mpa_mps / uhmwpe_pv_mpa_mps, 3),
    }

    # 4c. Pallet deck stringers & overhead header beam bending/deflection (L/360) screen
    p_axle_n = design_lift_force_n / 2.0
    a_axle_m = (model.pallet_span_m - model.pallet_wheelbase_m) / 2.0
    pal_m_max_nm = p_axle_n * a_axle_m
    pal_sigma_pa = pal_m_max_nm / model.pallet_stringer_s_m3
    pal_delta_m = (p_axle_n * a_axle_m * (3.0 * (model.pallet_span_m ** 2) - 4.0 * (a_axle_m ** 2))) / (
        24.0 * model.steel_e_pa * model.pallet_stringer_i_m4
    )
    pal_l360_m = model.pallet_span_m / 360.0

    hdr_b = model.col_outer_width_m
    hdr_t = model.col_wall_thickness_m
    hdr_b_in = hdr_b - 2.0 * hdr_t
    hdr_i_m4 = (hdr_b ** 4 - hdr_b_in ** 4) / 12.0
    hdr_s_m3 = hdr_i_m4 / (hdr_b / 2.0)
    hdr_load_n = (design_lift_force_n * model.eccentric_load_factor) / 2.0
    hdr_m_max_nm = (hdr_load_n * model.header_beam_span_m) / 4.0
    hdr_sigma_pa = hdr_m_max_nm / hdr_s_m3
    hdr_delta_m = (hdr_load_n * (model.header_beam_span_m ** 3)) / (48.0 * model.steel_e_pa * hdr_i_m4)
    hdr_l360_m = model.header_beam_span_m / 360.0

    beam_and_deck_screen = {
        "palletDeckStringers": {
            "span_m": round(model.pallet_span_m, 3),
            "wheelbase_m": round(model.pallet_wheelbase_m, 3),
            "maxBendingMoment_Nm": round(pal_m_max_nm, 2),
            "bendingStress_MPa": round(pal_sigma_pa / 1e6, 2),
            "bendingYieldSafetyRatio": round(model.steel_fy_pa / pal_sigma_pa, 3),
            "midspanDeflection_mm": round(pal_delta_m * 1000.0, 2),
            "lOver360Limit_mm": round(pal_l360_m * 1000.0, 2),
            "deflectionSpanRatio": round(model.pallet_span_m / pal_delta_m, 1),
            "meetsLOver360Screen": pal_delta_m <= pal_l360_m,
        },
        "overheadHeaderBeam": {
            "span_m": round(model.header_beam_span_m, 3),
            "governingMidspanLoad_N": round(hdr_load_n, 2),
            "maxBendingMoment_Nm": round(hdr_m_max_nm, 2),
            "bendingStress_MPa": round(hdr_sigma_pa / 1e6, 2),
            "bendingYieldSafetyRatio": round(model.steel_fy_pa / hdr_sigma_pa, 3),
            "midspanDeflection_mm": round(hdr_delta_m * 1000.0, 2),
            "lOver360Limit_mm": round(hdr_l360_m * 1000.0, 2),
            "deflectionSpanRatio": round(model.header_beam_span_m / hdr_delta_m, 1),
            "meetsLOver360Screen": hdr_delta_m <= hdr_l360_m,
        },
    }

    # 4d. LC-MPG-007 mechanical drop-latch fault-arrest impact & pawl shear screen
    drop_pe_j = static_weight_n * model.latch_free_drop_m
    impact_mult = 1.0 + math.sqrt(1.0 + (2.0 * model.latch_stop_stiffness_n_m * model.latch_free_drop_m) / static_weight_n)
    peak_arrest_n = static_weight_n * impact_mult
    ecc_arrest_n = peak_arrest_n * model.eccentric_load_factor
    total_pawl_shear_area_m2 = model.active_arrest_pawls * model.latch_pawl_shear_area_m2
    pawl_shear_pa = ecc_arrest_n / total_pawl_shear_area_m2
    pawl_shear_yield_pa = 0.577 * model.latch_pawl_yield_pa
    drop_latch_arrest_screen = {
        "loadCaseId": "LC-MPG-007",
        "freeDropHeight_m": round(model.latch_free_drop_m, 4),
        "dropPotentialEnergy_J": round(drop_pe_j, 2),
        "dynamicImpactFactor": round(impact_mult, 3),
        "peakDynamicArrestForce_N": round(peak_arrest_n, 1),
        "eccentricArrestLoad_N": round(ecc_arrest_n, 1),
        "activeArrestPawls": model.active_arrest_pawls,
        "pawlShearStress_MPa": round(pawl_shear_pa / 1e6, 2),
        "pawlShearYield_MPa": round(pawl_shear_yield_pa / 1e6, 2),
        "pawlShearSafetyRatio": round(pawl_shear_yield_pa / pawl_shear_pa, 3),
    }

    # 4e. LC-MPG-008 slab baseplate bearing & wind/seismic overturning + anchor tension screen
    bp_area_m2 = model.baseplate_width_m ** 2
    brg_2l_mpa = (int_col_braced["designAxialLoad_N"] / bp_area_m2) / 1e6
    brg_4l_mpa = (tower_col_braced["designAxialLoad_N"] / bp_area_m2) / 1e6

    def _overturning_case(
        *,
        label: str,
        frame_mass_kg: float,
        loaded_vehicles: int,
        width_m: float,
        depth_m: float,
        height_m: float,
        windward_columns: int,
    ) -> dict[str, Any]:
        total_w_n = (frame_mass_kg + loaded_vehicles * model.max_vehicle_mass_kg) * g
        empty_w_n = frame_mass_kg * g
        cg_z = 0.50 * height_m
        f_seis_n = model.lateral_seismic_g * total_w_n
        f_wind_n = model.wind_pressure_pa * height_m * width_m
        m_ot_loaded_nm = max(f_seis_n * cg_z, f_wind_n * (0.5 * height_m))
        m_stab_loaded_nm = total_w_n * (depth_m / 2.0)
        ot_sf_loaded = m_stab_loaded_nm / m_ot_loaded_nm

        m_ot_empty_wind_nm = f_wind_n * (0.5 * height_m)
        m_stab_empty_nm = empty_w_n * (depth_m / 2.0)
        ot_sf_empty_wind = m_stab_empty_nm / m_ot_empty_wind_nm
        net_uplift_total_n = max(0.0, (m_ot_empty_wind_nm - m_stab_empty_nm) / depth_m)
        anchor_tension_per_col_n = net_uplift_total_n / windward_columns
        return {
            "configurationLabel": label,
            "loadedSeismicBaseShear_N": round(f_seis_n, 1),
            "lateralWindForce_N": round(f_wind_n, 1),
            "loadedOverturningMoment_Nm": round(m_ot_loaded_nm, 1),
            "loadedStabilizingMoment_Nm": round(m_stab_loaded_nm, 1),
            "loadedOverturningSafetyRatio": round(ot_sf_loaded, 3),
            "emptyFrameWindOverturningSafetyRatio": round(ot_sf_empty_wind, 3),
            "emptyWindNetAnchorTensionPerWindwardColumn_N": round(anchor_tension_per_col_n, 1),
            "requiresTensionAnchorsForEmptyWind": anchor_tension_per_col_n > 0.0,
        }

    foundation_and_overturning_screen = {
        "loadCaseId": "LC-MPG-008",
        "baseplateArea_m2": round(bp_area_m2, 4),
        "concreteAllowableBearing_MPa": round(model.concrete_allowable_bearing_mpa, 2),
        "twoLevelInteriorBearingPressure_MPa": round(brg_2l_mpa, 3),
        "twoLevelBearingSafetyRatio": round(model.concrete_allowable_bearing_mpa / brg_2l_mpa, 2),
        "fourLevelTowerInteriorBearingPressure_MPa": round(brg_4l_mpa, 3),
        "fourLevelTowerBearingSafetyRatio": round(model.concrete_allowable_bearing_mpa / brg_4l_mpa, 2),
        "twoLevelOverturning": _overturning_case(
            label="2-Level x 3-Bay Puzzle (H=4.4 m)",
            frame_mass_kg=4952.0,
            loaded_vehicles=5,
            width_m=7.8,
            depth_m=5.2,
            height_m=model.col_unbraced_height_m,
            windward_columns=4,
        ),
        "fourLevelTowerOverturning": _overturning_case(
            label="4-Level x 2-Bay Tower (H=8.4 m)",
            frame_mass_kg=6528.0,
            loaded_vehicles=7,
            width_m=5.2,
            depth_m=5.2,
            height_m=model.tower_height_m,
            windward_columns=3,
        ),
    }

    # 5. Four-configuration OCE-MPG-01 space-time & land-density matrix (analytical upper-tier & shuttle averages)
    # 4-level x 2-bay tower: 6 upper stalls evenly on tiers 1, 2, 3 -> analytical mean tier = (1+2+3)/3 = 2.0,
    # mean lateral shuttle clear-moves across 2-bay puzzle tiers = 1.5 shifts.
    tower_mean_upper_tier = sum(range(1, model.tower_levels)) / max(1, model.tower_levels - 1)
    config_specs = (
        ("APP-MPG-COMPACT-2L3B", "2-Level x 3-Bay Hydraulic/Chain Puzzle", 5, 53.4, 4.4, 1.0, 1.0, 1.0),
        ("APP-MPG-STACKER-2CAR", "Single-Bay 2-Car Hydraulic Stacker", 2, 20.5, 3.9, 0.0, 1.0, 1.0),
        ("APP-MPG-TOWER-4L2B", "4-Level x 2-Bay Vertical Chain Tower", 7, 36.0, 8.4, 1.5, tower_mean_upper_tier, 0.9),
        ("APP-MPG-ALL-CHAIN-2L3B", "2-Level x 3-Bay All-Chain Mechanical", 5, 53.4, 4.65, 1.0, 1.0, 0.88),
    )
    space_time_rows: list[dict[str, Any]] = []
    for app_id, name, stalls, fp_m2, h_m, shuttle_moves, tier_avg, speed_scale in config_specs:
        t_shuttle = shuttle_moves * uhmwpe_shuttle["singleBayShiftTime_s"]
        t_lift = (tier_avg * model.lift_stroke_m) / (model.lift_velocity_mps * speed_scale)
        t_total = model.interlock_latch_s + t_shuttle + t_lift
        density_mult = (stalls * model.ref_surface_stall_m2) / fp_m2
        space_time_rows.append({
            "applicationId": app_id,
            "name": name,
            "stallCount": stalls,
            "footprint_m2": round(fp_m2, 2),
            "height_m": round(h_m, 2),
            "footprintPerVehicle_m2": round(fp_m2 / stalls, 2),
            "landDensityMultiplier": round(density_mult, 3),
            "shuttleTravel_s": round(t_shuttle, 2),
            "verticalTravel_s": round(t_lift, 2),
            "interlockAndLatch_s": round(model.interlock_latch_s, 2),
            "totalRetrievalCycle_s": round(t_total, 2),
        })

    # 6. Pure shop-floor batch fabrication amortization (N = 1, 10, 100 units; zero commercial pricing)
    batch_rows: list[dict[str, Any]] = []
    for n_units in (1, 10, 100):
        jig_per_unit = model.jig_fixture_hours_h / n_units
        repeat_factor = model.learning_floor + (1.0 - model.learning_floor) * (n_units ** -0.22)
        fab_asm_per_unit = model.base_shop_hours_h * repeat_factor
        total_per_unit = jig_per_unit + fab_asm_per_unit
        batch_rows.append({
            "batchUnits": n_units,
            "amortizedJigSetupPerUnit_h": round(jig_per_unit, 2),
            "repeatabilityFactor": round(repeat_factor, 4),
            "shopFabAndAssemblyPerUnit_h": round(fab_asm_per_unit, 2),
            "totalShopHoursPerUnit_h": round(total_per_unit, 2),
            "hoursReductionVsPrototype_pct": round(
                (1.0 - total_per_unit / (model.jig_fixture_hours_h + model.base_shop_hours_h)) * 100.0, 2
            ),
        })

    normalized_input = {
        "maxVehicleMass_kg": model.max_vehicle_mass_kg,
        "palletSteelMass_kg": model.pallet_steel_mass_kg,
        "dynamicLiftFactor": model.dynamic_lift_factor,
        "eccentricLoadFactor": model.eccentric_load_factor,
        "columnOuterWidth_m": model.col_outer_width_m,
        "columnWallThickness_m": model.col_wall_thickness_m,
        "columnUnbracedHeight_m": model.col_unbraced_height_m,
        "columnEffectiveLengthFactorK": model.col_effective_k,
        "columnSwayEffectiveLengthFactorK": model.col_sway_k,
        "supportingColumnsPerBay": model.columns_per_bay,
        "steelYoungsModulus_Pa": model.steel_e_pa,
        "steelYieldStrength_Pa": model.steel_fy_pa,
        "steelDensity_kg_m3": model.steel_density_kg_m3,
        "towerOuterWidth_m": model.tower_outer_width_m,
        "towerWallThickness_m": model.tower_wall_thickness_m,
        "towerHeight_m": model.tower_height_m,
        "towerLevels": model.tower_levels,
        "cylinderCountPerBay": model.cyl_count_per_bay,
        "reevingRatio": model.reeving_ratio,
        "reevingSheaveEfficiency": model.reeving_sheave_eff,
        "cylinderBore_m": model.cyl_bore_m,
        "cylinderRodDiameter_m": model.cyl_rod_d_m,
        "directActingBore_m": model.direct_acting_bore_m,
        "directActingRodDiameter_m": model.direct_acting_rod_d_m,
        "cylinderDeadLength_m": model.cyl_dead_length_m,
        "liftStroke_m": model.lift_stroke_m,
        "liftVelocity_mps": model.lift_velocity_mps,
        "electricMotorEfficiency": model.electric_motor_eff,
        "hydraulicCircuitEfficiency": model.hydraulic_circuit_eff,
        "reservoirFluidVolume_L": model.hyd_fluid_vol_l,
        "sealReplacementStroke_km": model.seal_replacement_stroke_km,
        "fluidChangeInterval_h": model.fluid_change_interval_h,
        "cyclesPerDay": model.cycles_per_day,
        "activeLiftingBaysSharingHpu": model.active_lifting_bays_sharing_hpu,
        "tierClearHeight_m": model.tier_clear_height_m,
        "fluidCalendarOxidationCap_yr": model.fluid_calendar_cap_yr,
        "hpuNominalRating_W": model.hpu_nominal_rating_w,
        "sheavePinDiameter_m": model.sheave_pin_diameter_m,
        "sheavePinYieldStrength_Pa": model.sheave_pin_yield_pa,
        "hoistChainsPerBay": model.chains_per_bay,
        "chainUltimateTensileStrength_N": model.chain_uts_n,
        "sprocketPitchRadius_m": model.sprocket_radius_m,
        "sprocketAndGuideEfficiency": model.sprocket_eff,
        "gearMotorEfficiency": model.chain_gearmotor_eff,
        "chainElongationLimit_pct": model.chain_elongation_limit_pct,
        "chainElongationPer10kCycles_pct": model.chain_elongation_per_10k_pct,
        "bayShiftDistance_m": model.bay_shift_m,
        "shuttleVelocity_mps": model.shuttle_v_mps,
        "shuttleAcceleration_mps2": model.shuttle_a_mps2,
        "uhmwpeFrictionCoeff": model.mu_uhmwpe,
        "bareSteelFrictionCoeff": model.mu_bare_steel,
        "shuttleDriveEfficiency": model.shuttle_drive_eff,
        "uhmwpeWearAllowance_mm": model.uhmwpe_wear_allowance_mm,
        "uhmwpeWearRate_mm_per_10km": model.uhmwpe_wear_rate_mm_per_10km,
        "groundShuttlePalletsSharingBays": model.ground_shuttle_pallets_sharing_bays,
        "uhmwpePadAreaPerPallet_m2": model.uhmwpe_pad_area_m2,
        "uhmwpeAllowableDryPv_MPa_mps": model.uhmwpe_allowable_dry_pv_mpa_mps,
        "palletSpan_m": model.pallet_span_m,
        "palletWheelbase_m": model.pallet_wheelbase_m,
        "palletStringerMomentOfInertia_m4": model.pallet_stringer_i_m4,
        "palletStringerSectionModulus_m3": model.pallet_stringer_s_m3,
        "headerBeamSpan_m": model.header_beam_span_m,
        "latchFreeDropHeight_m": model.latch_free_drop_m,
        "latchStopStiffness_N_m": model.latch_stop_stiffness_n_m,
        "latchPawlShearAreaEach_m2": model.latch_pawl_shear_area_m2,
        "latchPawlYieldStrength_Pa": model.latch_pawl_yield_pa,
        "activeArrestPawlsPerPallet": model.active_arrest_pawls,
        "baseplateWidth_m": model.baseplate_width_m,
        "concreteAllowableBearing_MPa": model.concrete_allowable_bearing_mpa,
        "lateralSeismicCoeffG": model.lateral_seismic_g,
        "windPressure_Pa": model.wind_pressure_pa,
        "wireRopesPerBay": model.wire_ropes_per_bay,
        "wireRopeBreakingLoad_N": model.wire_rope_breaking_n,
        "winchDrumPitchDiameter_m": model.winch_drum_pitch_d_m,
        "winchDrumEfficiency": model.winch_drum_eff,
        "winchGearMotorEfficiency": model.winch_gearmotor_eff,
        "screwJacksPerBay": model.screw_jacks_per_bay,
        "screwMeanDiameter_m": model.screw_mean_d_m,
        "screwLead_m": model.screw_lead_m,
        "screwThreadFrictionCoeff": model.screw_mu_thread,
        "screwMinorDiameter_m": model.screw_minor_d_m,
        "screwGearMotorEfficiency": model.screw_gearmotor_eff,
        "interlockAndLatchOverhead_s": model.interlock_latch_s,
        "referenceSurfaceStallPlusAisle_m2": model.ref_surface_stall_m2,
        "baseSingleUnitShopHours_h": model.base_shop_hours_h,
        "oneTimeJigAndFixtureHours_h": model.jig_fixture_hours_h,
        "learningCurveFloorFactor": model.learning_floor,
    }

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_ANALYSIS_ID,
        "analysisType": MPG_ANALYSIS_TYPE,
        "analysisStatus": MPG_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "unitSystem": "SI",
        "inputSha256": model.input_sha256,
        "traceIds": list(model.trace_ids),
        "normalizedInput": normalized_input,
        "results": {
            "liftLoad": {
                "totalLiftedMass_kg": round(total_mass, 4),
                "staticWeight_N": round(static_weight_n, 4),
                "designLiftForce_N": round(design_lift_force_n, 4),
                "eccentricDesignLiftForce_N": round(design_lift_force_n * model.eccentric_load_factor, 4),
            },
            "gantryColumnScreen": gantry_column_screen,
            "hydraulicLift": hyd_baseline,
            "directActingHydraulicComparison": hyd_direct_upsized,
            "chainHoistComparison": {
                "perChainSymmetricTension_N": round(sym_chain_tension_n, 2),
                "perChainDynamicTension_N": round(ecc_chain_tension_n, 2),
                "ultimateTensileSafetyRatio": round(chain_uts_ratio, 3),
                "sprocketTorquePerChain_Nm": round(sprocket_torque_nm, 2),
                "motorElectricalInputPower_W": round(chain_elec_power_w, 2),
                "electricalEnergyPerLift_Wh": round(chain_energy_per_lift_wh, 3),
                "electricMotorAndGearboxHeatLift_kJ": round(chain_motor_gearbox_heat_kj, 3),
                "loweringBrakeHeatOrRegenPotential_kJ": round(chain_lowering_regen_or_brake_kj, 3),
                "hydraulicToChainPowerRatio": round(
                    hyd_baseline["motorElectricalInputPower_W"] / chain_elec_power_w, 4
                ),
                "pressurizedHydraulicFluid_L": 0.0,
                "wearAndMaintenanceModel": {
                    "elongationLimit_pct": round(model.chain_elongation_limit_pct, 2),
                    "elongationPer10kCycles_pct": round(model.chain_elongation_per_10k_pct, 3),
                    "estimatedChainLifeCycles": round(chain_life_cycles, 0),
                    "estimatedChainReplacementInterval_yr": round(chain_life_years, 2),
                },
                "maintenanceFocus": (
                    "Zero fluid leaks/seals; requires scheduled ANSI-80 chain pitch-elongation gauging "
                    "(2.0% limit), tensioner adjustment, and sprocket lubrication."
                ),
            },
            "wireRopeWinchComparison": {
                "perRopeSymmetricTension_N": round(wr_sym_tension_n, 2),
                "perRopeEccentricTension_N": round(wr_ecc_tension_n, 2),
                "ropeUtsSafetyRatio": round(wr_uts_ratio, 3),
                "drumPitchDiameter_m": round(model.winch_drum_pitch_d_m, 4),
                "drumToRopeDiameterRatio": round(wr_d_over_d, 1),
                "drumTorquePerRope_Nm": round(wr_drum_torque_nm, 2),
                "motorElectricalInputPower_W": round(wr_elec_power_w, 2),
                "electricalEnergyPerLift_Wh": round(wr_energy_wh, 3),
                "driveHeatRejectedLift_kJ": round(wr_heat_kj, 3),
                "pressurizedHydraulicFluid_L": 0.0,
                "estimatedBendFatigueCycles": round(wr_bend_fatigue_cycles, 0),
                "estimatedRopeReplacementInterval_yr": round(wr_bend_fatigue_yr, 2),
                "maintenanceFocus": (
                    "Zero fluid; requires scheduled 6x19 IWRC broken-wire inspection, drum groove wear check, "
                    "and fleet-angle alignment."
                ),
            },
            "trapezoidalScrewJackComparison": {
                "leadAngle_deg": round(math.degrees(sj_lead_angle_rad), 3),
                "effectiveFrictionAngle_deg": round(math.degrees(sj_fric_angle_rad), 3),
                "selfLocking": sj_self_locking,
                "threadEfficiency": round(sj_thread_eff, 4),
                "perScrewEccentricLoad_N": round(sj_per_screw_ecc_n, 2),
                "torquePerScrew_Nm": round(sj_torque_nm, 2),
                "motorElectricalInputPower_W": round(sj_elec_power_w, 2),
                "electricalEnergyPerLift_Wh": round(sj_energy_wh, 3),
                "threadFrictionHeatLift_kJ": round(sj_thread_heat_kj, 3),
                "screwEulerCriticalLoad_N": round(sj_p_cr_n, 1),
                "screwEulerBucklingRatio": round(sj_buckling_ratio, 3),
                "pressurizedHydraulicFluid_L": 0.0,
                "maintenanceFocus": (
                    "Inherently self-locking with zero hydraulic fluid, but ~3.1x electrical motor power and high "
                    "bronze-nut friction heat require grease lubrication and nut-wear gauging."
                ),
            },
            "beamAndDeckScreen": beam_and_deck_screen,
            "uhmwpeTribologyScreen": uhmwpe_tribology_screen,
            "dropLatchArrestScreen": drop_latch_arrest_screen,
            "foundationAndOverturningScreen": foundation_and_overturning_screen,
            "horizontalShuttle": {
                "uhmwpePolymerGuides": uhmwpe_shuttle,
                "bareSteelComparison": steel_shuttle,
                "frictionForceReduction_pct": round(
                    (1.0 - uhmwpe_shuttle["slidingFrictionForce_N"] / steel_shuttle["slidingFrictionForce_N"]) * 100.0, 2
                ),
            },
            "configurationSpaceTime": space_time_rows,
            "batchFabricationAmortization": batch_rows,
        },
        "exclusions": list(MPG_EXCLUSIONS),
        "limitations": list(MPG_LIMITATIONS),
        "notice": (
            "CONCEPT ONLY (AGENT_AUTHORED_UNREVIEWED): Synthetic SI screening mechanics for OCE-MPG-01 "
            "engineering research and theoretical creation; not a structural design, lifting rating, "
            "or authorization to fabricate or operate equipment."
        ),
    }


def mpg_mechanics_result_json(result: dict[str, Any]) -> str:
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    if not text.isascii():
        raise ConfigError("MPG mechanics result JSON must remain pure ASCII")
    return text


__all__ = [
    "MPG_ANALYSIS_ID",
    "MPG_ANALYSIS_TYPE",
    "MPG_INPUT_REL",
    "MpgMechanicsInput",
    "calculate_mpg_mechanics",
    "load_mpg_mechanics_input",
    "mpg_mechanics_result_json",
]

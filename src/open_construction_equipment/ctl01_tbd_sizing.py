# SPDX-License-Identifier: Apache-2.0
"""Deterministic, unreviewed synthetic TBD analytical sizing screens for OCE-CTL-01.

Closes the analytical engineering gap for four blocking OCE-CTL-01 TBD design
inputs while preserving OCE's Phase 0 epistemic honesty wall (all physical
release rows in ``hardware/ctl01/design-inputs.json`` remain ``status: "TBD"``
and all load-case rows remain ``TBD``):

  - AN-BRK-001A (``brk001``): Spring-applied service, parking, and emergency
    brake sizing on 15% ODD grade with single-brake fault and T4 stop screen
    (traces ``DI-BRK-001``).
  - AN-STR-001A (``str001``): Chassis HSS main-rail, twin lift-arm boom,
    fillet-weld throat shear, and Class 10.9 bolted undercarriage joint screen
    (traces ``DI-STR-001`` and ``DI-FST-001``).
  - AN-HYD-002A (``hyd002``): Pump displacement, pressure/relief hierarchy,
    4:1 hose burst ratio, Darcy-Weisbach line velocity/drop, counterbalance
    load-holding, and hose-burst descent screen (traces ``DI-HYD-002`` and
    ``DI-HYD-003``).
  - AN-THM-001A (``thm001``): Coupled hot-ambient cooling package conductance,
    fan parasitic draw, peak burst thermal margin, and cold-soak LFP pre-charge
    warmup screen (traces ``DI-THM-001``).

Every result remains ``AGENT_AUTHORED_UNREVIEWED``, ``acceptanceStatus:
"NOT_ASSESSED"``, ``reviewStatus: "UNREVIEWED"``, and
``physicalValidationPerformed: false``.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import stat
from typing import Any

from .acms_io import resolve_confined_file
from .config import ConfigError, _keys, _mapping, load_json
from .engineering import (
    ANALYSIS_STATUS_ID,
    STANDARD_GRAVITY_MPS2,
    EngineeringValue,
    _finite,
    _normalized_quantity,
    analysis_result_json,
    write_analysis_result,
)
from .engineering_cases import _check_envelope, _input_sha256, _quantity


def _product(name: str, *values: float) -> float:
    acc = 1.0
    for val in values:
        acc = _finite(acc * _finite(val, name), name)
    return acc


def _sum(name: str, *values: float) -> float:
    acc = 0.0
    for val in values:
        acc = _finite(acc + _finite(val, name), name)
    return acc


def _quotient(name: str, numerator: float, denominator: float) -> float:
    top = _finite(numerator, f"{name} numerator")
    bottom = _finite(denominator, f"{name} denominator")
    if bottom == 0.0:
        raise ConfigError(f"{name} denominator must be nonzero")
    return _finite(top / bottom, name)

CANDIDATE_DESIGN_INPUT_STATUS = "PROPOSED_UNREVIEWED_CANDIDATE_TBD_UNRELEASED"

BRK001_ANALYSIS_ID = "AN-BRK-001A"
BRK001_ANALYSIS_TYPE = "SPRING_APPLIED_SERVICE_PARKING_EMERGENCY_BRAKE_SIZING"
BRK001_COORDINATE_CONVENTION = "grade_fraction_positive_downhill_torque_si_nm"
BRK001_TRACE_IDS = (
    "LC-002",
    "LC-003",
    "DI-BRK-001",
    "DI-MASS-001",
    "DI-ROC-001",
    "DI-SPD-001",
    "SR-002",
    "SR-003",
    "SR-004",
    "HZ-001",
    "HZ-002",
    "IF-MEC-001",
    "IF-HV-002",
    "IF-SAF-002",
)
BRK001_EXCLUSIONS = (
    "regenerative braking credit for static parking or emergency holding (excluded per SR-003)",
    "friction-pad wet contamination fade, thermal soak across repeated stops, and disc warping",
    "spring-brake hydraulic/electromagnetic release delay dispersion and mechanical wear adjustment",
    "track-ground grouser shear deformation, loose gravel slip, and cross-slope combined steering",
    "certified braking standards compliance (ISO 10265 / ISO 3450) and physical brake dynamometer tests",
)
BRK001_LIMITATIONS = (
    "Rigid-body longitudinal braking equilibrium on a planar ramp with constant friction torque.",
    "Gearbox mechanical efficiency is applied conservatively to brake holding and dynamic torque so gearbox drag is never credited toward stopping.",
    "Single-brake fault holding and downhill stopping are reported explicitly without clamping runaway results.",
    "All values remain AGENT_AUTHORED_UNREVIEWED candidates; DI-BRK-001 in hardware/ctl01/design-inputs.json remains TBD.",
)

STR001_ANALYSIS_ID = "AN-STR-001A"
STR001_ANALYSIS_TYPE = "CHASSIS_LIFT_ARM_HSS_WELD_AND_FASTENER_SCREEN"
STR001_COORDINATE_CONVENTION = "hss_beam_euler_bernoulli_si_m_pa_n"
STR001_TRACE_IDS = (
    "LC-001",
    "LC-004",
    "LC-009",
    "LC-010",
    "DI-STR-001",
    "DI-FST-001",
    "DI-MASS-001",
    "DI-ROC-001",
    "SR-006",
    "SR-019",
    "SR-020",
    "SR-026",
    "HZ-003",
    "HZ-005",
    "HZ-014",
    "HZ-020",
    "IF-MEC-001",
    "IF-MEC-002",
    "IF-MEC-005",
)
STR001_EXCLUSIONS = (
    "3D nonlinear solid/shell FEA, stress concentrations at pin bosses, and local plate web crippling",
    "cyclic weld S-N fatigue life, residual welding stresses, and fracture toughness testing",
    "qualified welding procedure specifications (WPS/PQR) and NDT inspection acceptance criteria (SR-020)",
    "calibrated fastener torque-tension testing, thread friction scatter, and bolt reuse limits",
    "ROPS/FOPS protective structure evaluation (DI-STR-002 remains TBD) and physical proof loading",
)
STR001_LIMITATIONS = (
    "First-order Euler-Bernoulli hollow-box beam bending, average web shear, von Mises stress, and Euler strut buckling screen only.",
    "Chassis rails use a conservative simply supported center-load bending model; lift arms use a twin-cantilever tip-load model.",
    "Fillet weld throat shear is screened against 0.30 * F_EXX and Class 10.9 undercarriage bolts against slip friction without claiming WPS/PQR or torque release.",
    "All values remain AGENT_AUTHORED_UNREVIEWED candidates; DI-STR-001, DI-FST-001, and LC-001/004/009/010 remain TBD.",
)

HYD002_ANALYSIS_ID = "AN-HYD-002A"
HYD002_ANALYSIS_TYPE = "HYDRAULIC_PRESSURE_RELIEF_LOAD_HOLDING_AND_HOSE_SCREEN"
HYD002_COORDINATE_CONVENTION = "steady_pipe_flow_and_orifice_hydraulics_si_pa_m3s"
HYD002_TRACE_IDS = (
    "LC-004",
    "DI-HYD-001",
    "DI-HYD-002",
    "DI-HYD-003",
    "DI-HYD-P001",
    "DI-ROC-001",
    "SR-005",
    "SR-006",
    "SR-011",
    "SR-014",
    "SR-015",
    "HZ-003",
    "HZ-010",
    "HZ-011",
    "IF-HV-003",
    "IF-HYD-001",
    "IF-HYD-002",
    "IF-HYD-003",
)
HYD002_EXCLUSIONS = (
    "water-hammer pressure transients, relief-valve dynamic overshoot, and spool metering chatter",
    "suction pump NPSH cavitation testing across cold-start oil viscosity extremes",
    "hose impulse fatigue qualification, bend-radius routing, abrasion sleeving, and fitting crimping",
    "particle-counter cleanliness verification and fluid flushing sign-off (DI-HYD-003 remains TBD)",
    "physical proof-pressure testing and hose-burst load-descent demonstration (SR-005, SR-014)",
)
HYD002_LIMITATIONS = (
    "Steady-state incompressible ISO VG 46 Darcy-Weisbach line loss (laminar 64/Re or Blasius 0.3164*Re^-0.25) and sharp-edged orifice descent screen.",
    "Requires strict pressure hierarchy P_operating < P_relief_cracking < P_relief_full_flow <= P_hose_working.",
    "Counterbalance holding setting and hose-burst descent rate are conceptual sizing screens, not valve certifications.",
    "All values remain AGENT_AUTHORED_UNREVIEWED candidates; DI-HYD-002 and DI-HYD-003 remain TBD.",
)

THM001_ANALYSIS_ID = "AN-THM-001A"
THM001_ANALYSIS_TYPE = "AMBIENT_COOLING_PACKAGE_AND_COLD_SOAK_ENVELOPE_SCREEN"
THM001_COORDINATE_CONVENTION = "steady_and_lumped_thermal_balance_si_degc_w_k"
THM001_TRACE_IDS = (
    "DI-THM-001",
    "DI-BAT-V001",
    "DI-BAT-E001",
    "DI-BAT-C001",
    "DI-TRAC-P001",
    "DI-HYD-P001",
    "SR-010",
    "SR-013",
    "SR-025",
    "HZ-008",
    "HZ-019",
    "IF-HV-001",
    "IF-HV-002",
    "IF-HV-003",
    "IF-HYD-001",
    "IF-THM-001",
)
THM001_EXCLUSIONS = (
    "3D CFD enclosure airflow maldistribution, radiator fin fouling by mud/dust, and solar radiation load",
    "cell-to-cell thermal gradients, module coolant plate pressure drop, and thermal-runaway propagation",
    "altitude air-density derating and transient fan-curve stall modeling",
    "BMS cold-charge interlock firmware qualification and environmental chamber testing",
)
THM001_LIMITATIONS = (
    "Steady-state overall heat-transfer conductance (UA) screen at worst-case hot ambient paired with a lumped adiabatic peak-burst excursion check.",
    "Passive/forced ambient-air cooling requires every subsystem temperature ceiling strictly above maxHotAmbient_degC.",
    "Cold-soak warmup assumes an adiabatic pack thermal mass with zero ambient convective loss during preheat (lower bound on warmup time).",
    "All values remain AGENT_AUTHORED_UNREVIEWED candidates; DI-THM-001 remains TBD.",
)

CTL01_TBD_CASE_SPECS: dict[str, dict[str, str]] = {
    "brk001": {
        "analysis_id": BRK001_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-brk001.json",
        "default_output_dir": "builds/analysis/brk001",
        "schema_input": "schemas/analysis-brk001-input.schema.json",
        "schema_result": "schemas/analysis-brk001-result.schema.json",
        "doc_rel": "hardware/ctl01/analysis/AN-BRK-001A-brake-architecture-sizing.md",
        "target_design_inputs": "DI-BRK-001",
    },
    "str001": {
        "analysis_id": STR001_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-str001.json",
        "default_output_dir": "builds/analysis/str001",
        "schema_input": "schemas/analysis-str001-input.schema.json",
        "schema_result": "schemas/analysis-str001-result.schema.json",
        "doc_rel": "hardware/ctl01/analysis/AN-STR-001A-chassis-structure-weld-screen.md",
        "target_design_inputs": "DI-STR-001,DI-FST-001",
    },
    "hyd002": {
        "analysis_id": HYD002_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-hyd002.json",
        "default_output_dir": "builds/analysis/hyd002",
        "schema_input": "schemas/analysis-hyd002-input.schema.json",
        "schema_result": "schemas/analysis-hyd002-result.schema.json",
        "doc_rel": "hardware/ctl01/analysis/AN-HYD-002A-pressure-relief-hose-sizing.md",
        "target_design_inputs": "DI-HYD-002,DI-HYD-003",
    },
    "thm001": {
        "analysis_id": THM001_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-thm001.json",
        "default_output_dir": "builds/analysis/thm001",
        "schema_input": "schemas/analysis-thm001-input.schema.json",
        "schema_result": "schemas/analysis-thm001-result.schema.json",
        "doc_rel": "hardware/ctl01/analysis/AN-THM-001A-cooling-package-ambient-envelope.md",
        "target_design_inputs": "DI-THM-001",
    },
}


@dataclass(frozen=True)
class BrakeSizingInput:
    analysis_id: str
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    gross_loaded_mass_kg: EngineeringValue
    nominal_travel_speed_mps: EngineeringValue
    max_odd_grade_fraction: EngineeringValue
    sprocket_pitch_radius_m: EngineeringValue
    final_drive_gear_ratio: EngineeringValue
    gearbox_mechanical_efficiency: EngineeringValue
    brake_count: EngineeringValue
    per_brake_rated_static_torque_nm: EngineeringValue
    per_brake_dynamic_friction_torque_nm: EngineeringValue
    protective_response_time_s: EngineeringValue
    t4_usable_clearance_m: EngineeringValue
    track_ground_adhesion_coeff: EngineeringValue
    brake_thermal_mass_j_per_k: EngineeringValue


@dataclass(frozen=True)
class StructureWeldScreenInput:
    analysis_id: str
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    chassis_outer_height_m: EngineeringValue
    chassis_outer_width_m: EngineeringValue
    chassis_wall_thickness_m: EngineeringValue
    chassis_span_m: EngineeringValue
    chassis_rail_count: EngineeringValue
    boom_outer_height_m: EngineeringValue
    boom_outer_width_m: EngineeringValue
    boom_wall_thickness_m: EngineeringValue
    boom_arm_length_m: EngineeringValue
    boom_arm_count: EngineeringValue
    yield_strength_pa: EngineeringValue
    elastic_modulus_pa: EngineeringValue
    static_gross_mass_kg: EngineeringValue
    rated_tip_load_kg: EngineeringValue
    dynamic_shock_factor: EngineeringValue
    hydraulic_stall_tip_force_n: EngineeringValue
    boom_axial_compression_n: EngineeringValue
    weld_leg_size_m: EngineeringValue
    weld_effective_length_per_joint_m: EngineeringValue
    electrode_ultimate_strength_pa: EngineeringValue
    bolt_count_per_side: EngineeringValue
    bolt_tensile_stress_area_m2: EngineeringValue
    bolt_proof_strength_pa: EngineeringValue
    bolt_preload_fraction: EngineeringValue
    bolt_slip_friction_coeff: EngineeringValue
    track_ground_adhesion_coeff: EngineeringValue


@dataclass(frozen=True)
class HydraulicReliefHoseInput:
    analysis_id: str
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    pump_motor_power_w: EngineeringValue
    pump_speed_rev_s: EngineeringValue
    pump_volumetric_efficiency: EngineeringValue
    pump_overall_efficiency: EngineeringValue
    nominal_operating_pressure_pa: EngineeringValue
    relief_cracking_pressure_pa: EngineeringValue
    full_flow_relief_pressure_pa: EngineeringValue
    hose_rated_working_pressure_pa: EngineeringValue
    hose_min_burst_pressure_pa: EngineeringValue
    cylinder_count: EngineeringValue
    cylinder_bore_diameter_m: EngineeringValue
    cylinder_rod_diameter_m: EngineeringValue
    max_load_induced_pressure_pa: EngineeringValue
    counterbalance_ratio: EngineeringValue
    fault_orifice_area_m2: EngineeringValue
    orifice_discharge_coeff: EngineeringValue
    suction_hose_id_m: EngineeringValue
    suction_hose_length_m: EngineeringValue
    pressure_hose_id_m: EngineeringValue
    pressure_hose_length_m: EngineeringValue
    return_hose_id_m: EngineeringValue
    return_hose_length_m: EngineeringValue
    fluid_density_kg_m3: EngineeringValue
    fluid_kinematic_viscosity_m2_s: EngineeringValue


@dataclass(frozen=True)
class ThermalEnvelopeInput:
    analysis_id: str
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    min_cold_ambient_degc: EngineeringValue
    max_hot_ambient_degc: EngineeringValue
    battery_joule_loss_cont_w: EngineeringValue
    battery_joule_loss_peak_w: EngineeringValue
    peak_burst_duration_s: EngineeringValue
    traction_drive_loss_cont_w: EngineeringValue
    hydraulic_oil_loss_cont_w: EngineeringValue
    max_battery_cell_cont_degc: EngineeringValue
    battery_derate_threshold_degc: EngineeringValue
    max_drive_coolant_degc: EngineeringValue
    max_hydraulic_oil_degc: EngineeringValue
    cooling_air_delta_t_k: EngineeringValue
    air_specific_heat_j_kgk: EngineeringValue
    air_density_kg_m3: EngineeringValue
    fan_pressure_rise_pa: EngineeringValue
    fan_total_efficiency: EngineeringValue
    pack_thermal_capacitance_j_k: EngineeringValue
    cold_soak_heater_power_w: EngineeringValue
    lfp_charge_lockout_degc: EngineeringValue
    cold_warmup_target_degc: EngineeringValue


def parse_brk001_input(data: dict[str, Any]) -> BrakeSizingInput:
    notice, inputs = _check_envelope(
        data,
        analysis_id=BRK001_ANALYSIS_ID,
        analysis_type=BRK001_ANALYSIS_TYPE,
        coordinate_convention=BRK001_COORDINATE_CONVENTION,
        expected_trace_ids=BRK001_TRACE_IDS,
    )
    _keys(inputs, {"vehicle", "drivetrain", "brakes"}, set(), "inputs")
    vehicle = _mapping(inputs["vehicle"], "inputs.vehicle")
    _keys(vehicle, {"grossLoadedMass_kg", "nominalTravelSpeed_mps", "maxOddGradeFraction"}, set(), "inputs.vehicle")
    drivetrain = _mapping(inputs["drivetrain"], "inputs.drivetrain")
    _keys(
        drivetrain,
        {"sprocketPitchRadius_m", "finalDriveGearRatio", "gearboxMechanicalEfficiency"},
        set(),
        "inputs.drivetrain",
    )
    brakes = _mapping(inputs["brakes"], "inputs.brakes")
    _keys(
        brakes,
        {
            "brakeCount",
            "perBrakeRatedStaticTorque_Nm",
            "perBrakeDynamicFrictionTorque_Nm",
            "protectiveResponseTime_s",
            "t4UsableClearance_m",
            "trackGroundAdhesionCoeff",
            "brakeThermalMass_J_per_K",
        },
        set(),
        "inputs.brakes",
    )
    return BrakeSizingInput(
        analysis_id=BRK001_ANALYSIS_ID,
        trace_ids=BRK001_TRACE_IDS,
        synthetic_notice=notice,
        gross_loaded_mass_kg=_quantity(vehicle["grossLoadedMass_kg"], "inputs.vehicle.grossLoadedMass_kg", "kg", BRK001_TRACE_IDS, low=0.0, strict_low=True),
        nominal_travel_speed_mps=_quantity(vehicle["nominalTravelSpeed_mps"], "inputs.vehicle.nominalTravelSpeed_mps", "m/s", BRK001_TRACE_IDS, low=0.0),
        max_odd_grade_fraction=_quantity(vehicle["maxOddGradeFraction"], "inputs.vehicle.maxOddGradeFraction", "1", BRK001_TRACE_IDS, low=0.0, high=1.0),
        sprocket_pitch_radius_m=_quantity(drivetrain["sprocketPitchRadius_m"], "inputs.drivetrain.sprocketPitchRadius_m", "m", BRK001_TRACE_IDS, low=0.0, strict_low=True),
        final_drive_gear_ratio=_quantity(drivetrain["finalDriveGearRatio"], "inputs.drivetrain.finalDriveGearRatio", "1", BRK001_TRACE_IDS, low=0.0, strict_low=True),
        gearbox_mechanical_efficiency=_quantity(drivetrain["gearboxMechanicalEfficiency"], "inputs.drivetrain.gearboxMechanicalEfficiency", "1", BRK001_TRACE_IDS, low=0.0, high=1.0, strict_low=True),
        brake_count=_quantity(brakes["brakeCount"], "inputs.brakes.brakeCount", "1", BRK001_TRACE_IDS, low=2.0, integer=True),
        per_brake_rated_static_torque_nm=_quantity(brakes["perBrakeRatedStaticTorque_Nm"], "inputs.brakes.perBrakeRatedStaticTorque_Nm", "N*m", BRK001_TRACE_IDS, low=0.0, strict_low=True),
        per_brake_dynamic_friction_torque_nm=_quantity(brakes["perBrakeDynamicFrictionTorque_Nm"], "inputs.brakes.perBrakeDynamicFrictionTorque_Nm", "N*m", BRK001_TRACE_IDS, low=0.0, strict_low=True),
        protective_response_time_s=_quantity(brakes["protectiveResponseTime_s"], "inputs.brakes.protectiveResponseTime_s", "s", BRK001_TRACE_IDS, low=0.0),
        t4_usable_clearance_m=_quantity(brakes["t4UsableClearance_m"], "inputs.brakes.t4UsableClearance_m", "m", BRK001_TRACE_IDS, low=0.0, strict_low=True),
        track_ground_adhesion_coeff=_quantity(brakes["trackGroundAdhesionCoeff"], "inputs.brakes.trackGroundAdhesionCoeff", "1", BRK001_TRACE_IDS, low=0.0, strict_low=True),
        brake_thermal_mass_j_per_k=_quantity(brakes["brakeThermalMass_J_per_K"], "inputs.brakes.brakeThermalMass_J_per_K", "J/K", BRK001_TRACE_IDS, low=0.0, strict_low=True),
    )


_MAX_JSON_INPUT_BYTES = 16 * 1024 * 1024


def _load_regular_json(path: str | Path, *, max_bytes: int = _MAX_JSON_INPUT_BYTES) -> dict[str, Any]:
    target = Path(path)
    try:
        st = os.lstat(target)
    except OSError as exc:
        raise ConfigError(f"cannot stat JSON input {target}: {exc}") from exc
    if stat.S_ISLNK(st.st_mode):
        raise ConfigError(f"refusing symlink JSON input: {target}")
    if not stat.S_ISREG(st.st_mode):
        raise ConfigError(f"refusing non-regular JSON input: {target}")
    if st.st_size > max_bytes:
        raise ConfigError(f"JSON input {target} exceeds {max_bytes} byte safety cap")
    return load_json(target)


def _normalized_int_quantity(item: EngineeringValue) -> dict[str, Any]:
    out = _normalized_quantity(item)
    out["value"] = int(round(item.value))
    return out


def load_brk001_input(path: str | Path) -> BrakeSizingInput:
    return parse_brk001_input(_load_regular_json(path))


def calculate_brake_architecture_sizing(model: BrakeSizingInput) -> dict[str, Any]:
    normalized = {
        "vehicle": {
            "grossLoadedMass_kg": _normalized_quantity(model.gross_loaded_mass_kg),
            "nominalTravelSpeed_mps": _normalized_quantity(model.nominal_travel_speed_mps),
            "maxOddGradeFraction": _normalized_quantity(model.max_odd_grade_fraction),
        },
        "drivetrain": {
            "sprocketPitchRadius_m": _normalized_quantity(model.sprocket_pitch_radius_m),
            "finalDriveGearRatio": _normalized_quantity(model.final_drive_gear_ratio),
            "gearboxMechanicalEfficiency": _normalized_quantity(model.gearbox_mechanical_efficiency),
        },
        "brakes": {
            "brakeCount": _normalized_int_quantity(model.brake_count),
            "perBrakeRatedStaticTorque_Nm": _normalized_quantity(model.per_brake_rated_static_torque_nm),
            "perBrakeDynamicFrictionTorque_Nm": _normalized_quantity(model.per_brake_dynamic_friction_torque_nm),
            "protectiveResponseTime_s": _normalized_quantity(model.protective_response_time_s),
            "t4UsableClearance_m": _normalized_quantity(model.t4_usable_clearance_m),
            "trackGroundAdhesionCoeff": _normalized_quantity(model.track_ground_adhesion_coeff),
            "brakeThermalMass_J_per_K": _normalized_quantity(model.brake_thermal_mass_j_per_k),
        },
    }
    m = model.gross_loaded_mass_kg.value
    v0 = model.nominal_travel_speed_mps.value
    grade = model.max_odd_grade_fraction.value
    r_s = model.sprocket_pitch_radius_m.value
    ratio = model.final_drive_gear_ratio.value
    eta = model.gearbox_mechanical_efficiency.value
    n_brk = int(model.brake_count.value)
    t_stat = model.per_brake_rated_static_torque_nm.value
    t_dyn = model.per_brake_dynamic_friction_torque_nm.value
    t_resp = model.protective_response_time_s.value
    t4_clear = model.t4_usable_clearance_m.value
    mu = model.track_ground_adhesion_coeff.value
    c_th = model.brake_thermal_mass_j_per_k.value

    theta = _finite(math.atan(grade), "grade angle")
    sin_t = _finite(math.sin(theta), "sin grade")
    cos_t = _finite(math.cos(theta), "cos grade")
    weight = _product("weight", m, STANDARD_GRAVITY_MPS2)
    f_grade = _product("downhill grade force", weight, sin_t)
    f_normal = _product("normal force", weight, cos_t)
    f_adhesion_max = _product("adhesion force bound", mu, f_normal)

    req_sprocket_torque = _product("required sprocket holding torque", f_grade, r_s)
    req_total_motor_torque = _quotient("required total motor shaft torque", req_sprocket_torque, _product("effective gear ratio", ratio, eta))

    per_brake_sprocket_static = _product("per-brake static sprocket torque", t_stat, ratio, eta)
    per_brake_ground_static = _quotient("per-brake static ground force", per_brake_sprocket_static, r_s)
    total_static_mech_force = _product("total static mechanical holding force", float(n_brk), per_brake_ground_static)
    single_fault_static_mech_force = _product("single-fault static mechanical holding force", float(n_brk - 1), per_brake_ground_static)
    single_fault_adhesion_max = _quotient(
        "single-fault track adhesion bound",
        _product("(n-1)*adhesion", float(n_brk - 1), f_adhesion_max),
        float(n_brk),
    )
    total_static_ground_force = min(total_static_mech_force, f_adhesion_max)
    single_fault_static_ground_force = min(single_fault_static_mech_force, single_fault_adhesion_max)

    if f_grade == 0.0:
        dual_hold_sf: float | None = None
        single_fault_hold_sf: float | None = None
        dual_hold_met = True
        single_fault_hold_met = True
    else:
        dual_hold_sf = _quotient("dual static hold safety factor", total_static_ground_force, f_grade)
        single_fault_hold_sf = _quotient("single-fault static hold safety factor", single_fault_static_ground_force, f_grade)
        dual_hold_met = dual_hold_sf >= 1.5
        single_fault_hold_met = single_fault_hold_sf >= 1.0

    per_brake_ground_dyn = _quotient("per-brake dynamic ground force", _product("per-brake dynamic sprocket torque", t_dyn, ratio, eta), r_s)
    total_dyn_mech_force = _product("total dynamic mechanical force", float(n_brk), per_brake_ground_dyn)
    single_fault_dyn_mech_force = _product("single-fault dynamic mechanical force", float(n_brk - 1), per_brake_ground_dyn)

    eff_dyn_force_level = min(total_dyn_mech_force, _product("level adhesion", mu, weight))
    eff_dyn_force_down = min(total_dyn_mech_force, f_adhesion_max)
    eff_dyn_force_single_down = min(single_fault_dyn_mech_force, single_fault_adhesion_max)

    decel_level = _quotient("level deceleration", eff_dyn_force_level, m)
    decel_down = _quotient("downhill net deceleration", _sum("downhill net force", eff_dyn_force_down, -f_grade), m)
    decel_single_down = _quotient("single-fault downhill net deceleration", _sum("single-fault downhill net force", eff_dyn_force_single_down, -f_grade), m)

    reaction_dist = _product("reaction distance", v0, t_resp)
    level_brake_dist = _quotient("level braking distance", _product("v0^2", v0, v0), _product("2*a_level", 2.0, decel_level)) if v0 > 0.0 else 0.0
    level_stop_dist = _sum("level stopping distance", reaction_dist, level_brake_dist)

    if decel_down > 0.0:
        down_brake_dist: float | None = _quotient("downhill braking distance", _product("v0^2", v0, v0), _product("2*a_down", 2.0, decel_down)) if v0 > 0.0 else 0.0
        down_stop_dist: float | None = _sum("downhill stopping distance", reaction_dist, down_brake_dist)
        t4_margin_m: float | None = _sum("t4 clearance margin", t4_clear, -down_stop_dist)
        t4_met = down_stop_dist <= t4_clear
        stop_energy_j: float | None = _sum(
            "downhill stop energy",
            _product("kinetic energy", 0.5, m, v0, v0),
            _product("grade potential energy", f_grade, down_brake_dist),
        )
        pad_temp_rise_k: float | None = _quotient("pad adiabatic temperature rise", stop_energy_j, c_th)
    else:
        down_brake_dist = None
        down_stop_dist = None
        t4_margin_m = None
        t4_met = False
        stop_energy_j = None
        pad_temp_rise_k = None

    if decel_single_down > 0.0:
        single_down_brake_dist = _quotient("single-fault downhill braking distance", _product("v0^2", v0, v0), _product("2*a_single", 2.0, decel_single_down)) if v0 > 0.0 else 0.0
        single_down_stop_dist: float | None = _sum("single-fault downhill stopping distance", reaction_dist, single_down_brake_dist)
    else:
        single_down_stop_dist = None

    return {
        "analysisId": model.analysis_id,
        "analysisType": BRK001_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "gravity_mps2": STANDARD_GRAVITY_MPS2,
            "coordinateConvention": BRK001_COORDINATE_CONVENTION,
            "regenExcludedFromHolding": True,
            "gearboxEfficiencyAppliedConservatively": True,
        },
        "results": {
            "gradeAngle_rad": theta,
            "downhillGradeForce_N": f_grade,
            "normalForceOnGrade_N": f_normal,
            "maxAdhesionForceOnGrade_N": f_adhesion_max,
            "staticHolding": {
                "requiredSprocketTorque_Nm": req_sprocket_torque,
                "requiredTotalMotorShaftTorque_Nm": req_total_motor_torque,
                "dualBrakeGroundHoldingForce_N": total_static_ground_force,
                "singleFaultGroundHoldingForce_N": single_fault_static_ground_force,
                "dualBrakeHoldingSafetyFactor": dual_hold_sf,
                "singleFaultHoldingSafetyFactor": single_fault_hold_sf,
                "meetsDualHoldingTarget1p5": dual_hold_met,
                "meetsSingleFaultHoldingTarget1p0": single_fault_hold_met,
                "regenExcludedFromHolding": True,
            },
            "dynamicStopping": {
                "totalMechanicalBrakingForce_N": total_dyn_mech_force,
                "adhesionLimitedOnGrade": total_dyn_mech_force > f_adhesion_max,
                "levelDeceleration_mps2": decel_level,
                "levelStoppingDistance_m": level_stop_dist,
                "downhillNetDeceleration_mps2": decel_down,
                "downhillDecelerationPositive": decel_down > 0.0,
                "downhillBrakingDistance_m": down_brake_dist,
                "downhillStoppingDistance_m": down_stop_dist,
                "t4UsableClearance_m": t4_clear,
                "t4ClearanceMargin_m": t4_margin_m,
                "t4ClearanceMet": t4_met,
                "singleFaultDownhillNetDeceleration_mps2": decel_single_down,
                "singleFaultDownhillStoppingDistance_m": single_down_stop_dist,
            },
            "thermalEnergy": {
                "downhillStopEnergy_J": stop_energy_j,
                "adiabaticSingleStopTempRise_K": pad_temp_rise_k,
            },
            "proposedUnreviewedCandidate": {
                "targetDesignInputId": "DI-BRK-001",
                "candidateDesignInputStatus": CANDIDATE_DESIGN_INPUT_STATUS,
                "architectureSummary": (
                    f"{n_brk}x spring-applied fail-safe motor-shaft holding/emergency brakes "
                    f"({t_stat:g} N*m static / {t_dyn:g} N*m dynamic each, regen excluded from holding)"
                ),
            },
        },
        "exclusions": list(BRK001_EXCLUSIONS),
        "limitations": list(BRK001_LIMITATIONS),
    }


def _hss_section_properties(h: float, b: float, t: float, label: str) -> dict[str, float]:
    if 2.0 * t >= h or 2.0 * t >= b:
        raise ConfigError(f"{label}: wall thickness 2*t must be strictly less than both outer height and outer width")
    hi = h - 2.0 * t
    bi = b - 2.0 * t
    area = _sum(f"{label} area", _product(f"{label} b*h", b, h), -_product(f"{label} bi*hi", bi, hi))
    ix = _quotient(
        f"{label} Ix",
        _sum(f"{label} bh^3-bihi^3", _product(f"{label} bh^3", b, h, h, h), -_product(f"{label} bihi^3", bi, hi, hi, hi)),
        12.0,
    )
    iy = _quotient(
        f"{label} Iy",
        _sum(f"{label} hb^3-hibi^3", _product(f"{label} hb^3", h, b, b, b), -_product(f"{label} hibi^3", hi, bi, bi, bi)),
        12.0,
    )
    sx = _quotient(f"{label} Sx", ix, h / 2.0)
    aw = _product(f"{label} web shear area", 2.0, t, hi)
    i_min = min(ix, iy)
    r_min = _finite(math.sqrt(_quotient(f"{label} r_min^2", i_min, area)), f"{label} r_min")
    return {"area_m2": area, "Ix_m4": ix, "Iy_m4": iy, "Sx_m3": sx, "webShearArea_m2": aw, "Imin_m4": i_min, "rMin_m": r_min}


def parse_str001_input(data: dict[str, Any]) -> StructureWeldScreenInput:
    notice, inputs = _check_envelope(
        data,
        analysis_id=STR001_ANALYSIS_ID,
        analysis_type=STR001_ANALYSIS_TYPE,
        coordinate_convention=STR001_COORDINATE_CONVENTION,
        expected_trace_ids=STR001_TRACE_IDS,
    )
    _keys(inputs, {"chassisRail", "liftBoom", "material", "loads", "weld", "bolts"}, set(), "inputs")
    ch = _mapping(inputs["chassisRail"], "inputs.chassisRail")
    _keys(ch, {"outerHeight_m", "outerWidth_m", "wallThickness_m", "span_m", "railCount"}, set(), "inputs.chassisRail")
    bm = _mapping(inputs["liftBoom"], "inputs.liftBoom")
    _keys(bm, {"outerHeight_m", "outerWidth_m", "wallThickness_m", "armLength_m", "armCount"}, set(), "inputs.liftBoom")
    mat = _mapping(inputs["material"], "inputs.material")
    _keys(mat, {"yieldStrength_Pa", "elasticModulus_Pa"}, set(), "inputs.material")
    lds = _mapping(inputs["loads"], "inputs.loads")
    _keys(
        lds,
        {"staticGrossMass_kg", "ratedTipLoad_kg", "dynamicShockFactor", "hydraulicStallTipForce_N", "boomAxialCompression_N", "trackGroundAdhesionCoeff"},
        set(),
        "inputs.loads",
    )
    wld = _mapping(inputs["weld"], "inputs.weld")
    _keys(wld, {"legSize_m", "effectiveLengthPerJoint_m", "electrodeUltimateStrength_Pa"}, set(), "inputs.weld")
    blt = _mapping(inputs["bolts"], "inputs.bolts")
    _keys(blt, {"boltCountPerSide", "tensileStressArea_m2", "proofStrength_Pa", "preloadFraction", "slipFrictionCoeff"}, set(), "inputs.bolts")

    model = StructureWeldScreenInput(
        analysis_id=STR001_ANALYSIS_ID,
        trace_ids=STR001_TRACE_IDS,
        synthetic_notice=notice,
        chassis_outer_height_m=_quantity(ch["outerHeight_m"], "inputs.chassisRail.outerHeight_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        chassis_outer_width_m=_quantity(ch["outerWidth_m"], "inputs.chassisRail.outerWidth_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        chassis_wall_thickness_m=_quantity(ch["wallThickness_m"], "inputs.chassisRail.wallThickness_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        chassis_span_m=_quantity(ch["span_m"], "inputs.chassisRail.span_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        chassis_rail_count=_quantity(ch["railCount"], "inputs.chassisRail.railCount", "1", STR001_TRACE_IDS, low=1.0, integer=True),
        boom_outer_height_m=_quantity(bm["outerHeight_m"], "inputs.liftBoom.outerHeight_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        boom_outer_width_m=_quantity(bm["outerWidth_m"], "inputs.liftBoom.outerWidth_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        boom_wall_thickness_m=_quantity(bm["wallThickness_m"], "inputs.liftBoom.wallThickness_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        boom_arm_length_m=_quantity(bm["armLength_m"], "inputs.liftBoom.armLength_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        boom_arm_count=_quantity(bm["armCount"], "inputs.liftBoom.armCount", "1", STR001_TRACE_IDS, low=1.0, integer=True),
        yield_strength_pa=_quantity(mat["yieldStrength_Pa"], "inputs.material.yieldStrength_Pa", "Pa", STR001_TRACE_IDS, low=0.0, strict_low=True),
        elastic_modulus_pa=_quantity(mat["elasticModulus_Pa"], "inputs.material.elasticModulus_Pa", "Pa", STR001_TRACE_IDS, low=0.0, strict_low=True),
        static_gross_mass_kg=_quantity(lds["staticGrossMass_kg"], "inputs.loads.staticGrossMass_kg", "kg", STR001_TRACE_IDS, low=0.0, strict_low=True),
        rated_tip_load_kg=_quantity(lds["ratedTipLoad_kg"], "inputs.loads.ratedTipLoad_kg", "kg", STR001_TRACE_IDS, low=0.0, strict_low=True),
        dynamic_shock_factor=_quantity(lds["dynamicShockFactor"], "inputs.loads.dynamicShockFactor", "1", STR001_TRACE_IDS, low=1.0),
        hydraulic_stall_tip_force_n=_quantity(lds["hydraulicStallTipForce_N"], "inputs.loads.hydraulicStallTipForce_N", "N", STR001_TRACE_IDS, low=0.0, strict_low=True),
        boom_axial_compression_n=_quantity(lds["boomAxialCompression_N"], "inputs.loads.boomAxialCompression_N", "N", STR001_TRACE_IDS, low=0.0, strict_low=True),
        track_ground_adhesion_coeff=_quantity(lds["trackGroundAdhesionCoeff"], "inputs.loads.trackGroundAdhesionCoeff", "1", STR001_TRACE_IDS, low=0.0, strict_low=True),
        weld_leg_size_m=_quantity(wld["legSize_m"], "inputs.weld.legSize_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        weld_effective_length_per_joint_m=_quantity(wld["effectiveLengthPerJoint_m"], "inputs.weld.effectiveLengthPerJoint_m", "m", STR001_TRACE_IDS, low=0.0, strict_low=True),
        electrode_ultimate_strength_pa=_quantity(wld["electrodeUltimateStrength_Pa"], "inputs.weld.electrodeUltimateStrength_Pa", "Pa", STR001_TRACE_IDS, low=0.0, strict_low=True),
        bolt_count_per_side=_quantity(blt["boltCountPerSide"], "inputs.bolts.boltCountPerSide", "1", STR001_TRACE_IDS, low=1.0, integer=True),
        bolt_tensile_stress_area_m2=_quantity(blt["tensileStressArea_m2"], "inputs.bolts.tensileStressArea_m2", "m^2", STR001_TRACE_IDS, low=0.0, strict_low=True),
        bolt_proof_strength_pa=_quantity(blt["proofStrength_Pa"], "inputs.bolts.proofStrength_Pa", "Pa", STR001_TRACE_IDS, low=0.0, strict_low=True),
        bolt_preload_fraction=_quantity(blt["preloadFraction"], "inputs.bolts.preloadFraction", "1", STR001_TRACE_IDS, low=0.0, high=1.0, strict_low=True),
        bolt_slip_friction_coeff=_quantity(blt["slipFrictionCoeff"], "inputs.bolts.slipFrictionCoeff", "1", STR001_TRACE_IDS, low=0.0, strict_low=True),
    )
    _hss_section_properties(model.chassis_outer_height_m.value, model.chassis_outer_width_m.value, model.chassis_wall_thickness_m.value, "chassisRail")
    _hss_section_properties(model.boom_outer_height_m.value, model.boom_outer_width_m.value, model.boom_wall_thickness_m.value, "liftBoom")
    return model


def load_str001_input(path: str | Path) -> StructureWeldScreenInput:
    return parse_str001_input(_load_regular_json(path))


def calculate_chassis_structure_weld_screen(model: StructureWeldScreenInput) -> dict[str, Any]:
    normalized = {
        "chassisRail": {
            "outerHeight_m": _normalized_quantity(model.chassis_outer_height_m),
            "outerWidth_m": _normalized_quantity(model.chassis_outer_width_m),
            "wallThickness_m": _normalized_quantity(model.chassis_wall_thickness_m),
            "span_m": _normalized_quantity(model.chassis_span_m),
            "railCount": _normalized_int_quantity(model.chassis_rail_count),
        },
        "liftBoom": {
            "outerHeight_m": _normalized_quantity(model.boom_outer_height_m),
            "outerWidth_m": _normalized_quantity(model.boom_outer_width_m),
            "wallThickness_m": _normalized_quantity(model.boom_wall_thickness_m),
            "armLength_m": _normalized_quantity(model.boom_arm_length_m),
            "armCount": _normalized_int_quantity(model.boom_arm_count),
        },
        "material": {
            "yieldStrength_Pa": _normalized_quantity(model.yield_strength_pa),
            "elasticModulus_Pa": _normalized_quantity(model.elastic_modulus_pa),
        },
        "loads": {
            "staticGrossMass_kg": _normalized_quantity(model.static_gross_mass_kg),
            "ratedTipLoad_kg": _normalized_quantity(model.rated_tip_load_kg),
            "dynamicShockFactor": _normalized_quantity(model.dynamic_shock_factor),
            "hydraulicStallTipForce_N": _normalized_quantity(model.hydraulic_stall_tip_force_n),
            "boomAxialCompression_N": _normalized_quantity(model.boom_axial_compression_n),
            "trackGroundAdhesionCoeff": _normalized_quantity(model.track_ground_adhesion_coeff),
        },
        "weld": {
            "legSize_m": _normalized_quantity(model.weld_leg_size_m),
            "effectiveLengthPerJoint_m": _normalized_quantity(model.weld_effective_length_per_joint_m),
            "electrodeUltimateStrength_Pa": _normalized_quantity(model.electrode_ultimate_strength_pa),
        },
        "bolts": {
            "boltCountPerSide": _normalized_int_quantity(model.bolt_count_per_side),
            "tensileStressArea_m2": _normalized_quantity(model.bolt_tensile_stress_area_m2),
            "proofStrength_Pa": _normalized_quantity(model.bolt_proof_strength_pa),
            "preloadFraction": _normalized_quantity(model.bolt_preload_fraction),
            "slipFrictionCoeff": _normalized_quantity(model.bolt_slip_friction_coeff),
        },
    }
    ch_sec = _hss_section_properties(model.chassis_outer_height_m.value, model.chassis_outer_width_m.value, model.chassis_wall_thickness_m.value, "chassisRail")
    bm_sec = _hss_section_properties(model.boom_outer_height_m.value, model.boom_outer_width_m.value, model.boom_wall_thickness_m.value, "liftBoom")

    fy = model.yield_strength_pa.value
    emod = model.elastic_modulus_pa.value
    shock = model.dynamic_shock_factor.value
    gross_w = _product("static gross weight", model.static_gross_mass_kg.value, STANDARD_GRAVITY_MPS2)
    dyn_gross_w = _product("dynamic gross load", gross_w, shock)
    per_rail_load = _quotient("per-rail load", dyn_gross_w, model.chassis_rail_count.value)
    ch_moment = _quotient("chassis bending moment", _product("W*L", per_rail_load, model.chassis_span_m.value), 4.0)
    ch_shear = _quotient("chassis shear", per_rail_load, 2.0)
    ch_sigma = _quotient("chassis bending stress", ch_moment, ch_sec["Sx_m3"])
    ch_tau = _quotient("chassis web shear stress", ch_shear, ch_sec["webShearArea_m2"])
    ch_vm = _finite(math.hypot(ch_sigma, math.sqrt(3.0) * ch_tau), "chassis von Mises stress")
    ch_util = _quotient("chassis yield utilization", ch_vm, fy)

    tip_dyn_w = _product("dynamic tip weight", model.rated_tip_load_kg.value, STANDARD_GRAVITY_MPS2, shock)
    gov_tip_total = max(tip_dyn_w, model.hydraulic_stall_tip_force_n.value)
    per_arm_tip = _quotient("per-arm governing tip force", gov_tip_total, model.boom_arm_count.value)
    bm_len = model.boom_arm_length_m.value
    bm_moment = _product("boom cantilever moment", per_arm_tip, bm_len)
    bm_sigma = _quotient("boom bending stress", bm_moment, bm_sec["Sx_m3"])
    bm_tau = _quotient("boom web shear stress", per_arm_tip, bm_sec["webShearArea_m2"])
    bm_vm = _finite(math.hypot(bm_sigma, math.sqrt(3.0) * bm_tau), "boom von Mises stress")
    bm_util = _quotient("boom yield utilization", bm_vm, fy)
    bm_defl = _quotient("boom elastic tip deflection", _product("F*L^3", per_arm_tip, bm_len, bm_len, bm_len), _product("3*E*Ix", 3.0, emod, bm_sec["Ix_m4"]))
    bm_defl_limit = _quotient("L/360 deflection limit", bm_len, 360.0)
    bm_defl_ratio = _quotient("deflection ratio to L/360", bm_defl, bm_defl_limit)

    # Fixed-free cantilever effective length factor K = 2.0 (consistent with M = F*L, delta = F*L^3 / 3EI)
    eff_bm_len = _product("cantilever effective length K*L", 2.0, bm_len)
    euler_pcr = _quotient(
        "boom Euler critical buckling load",
        _product("pi^2*E*Imin", math.pi * math.pi, emod, bm_sec["Imin_m4"]),
        _product("(K*L)^2", eff_bm_len, eff_bm_len),
    )
    per_arm_axial = _quotient("per-arm axial compression", model.boom_axial_compression_n.value, model.boom_arm_count.value)
    euler_sf = _quotient("boom Euler buckling factor", euler_pcr, per_arm_axial)

    throat = _product("fillet weld throat", math.sqrt(0.5), model.weld_leg_size_m.value)
    weld_area = _product("fillet weld throat area", throat, model.weld_effective_length_per_joint_m.value)
    weld_force = _finite(math.hypot(per_arm_tip, per_arm_axial), "joint resultant weld demand")
    weld_shear_pa = _quotient("fillet weld shear stress", weld_force, weld_area)
    weld_allow_pa = _product("allowable fillet weld shear", 0.30, model.electrode_ultimate_strength_pa.value)
    weld_util = _quotient("weld shear utilization", weld_shear_pa, weld_allow_pa)

    per_bolt_preload = _product(
        "per-bolt preload",
        model.bolt_preload_fraction.value,
        model.bolt_proof_strength_pa.value,
        model.bolt_tensile_stress_area_m2.value,
    )
    side_clamp_force = _product("side bolt-group clamp force", model.bolt_count_per_side.value, per_bolt_preload)
    side_slip_capacity = _product("side slip-critical capacity", side_clamp_force, model.bolt_slip_friction_coeff.value)
    side_traction_shear = _quotient(
        "per-side traction shear demand",
        _product("gross adhesion traction force", model.track_ground_adhesion_coeff.value, dyn_gross_w),
        2.0,
    )
    bolt_slip_sf = _quotient("bolt-group slip safety factor", side_slip_capacity, side_traction_shear)

    return {
        "analysisId": model.analysis_id,
        "analysisType": STR001_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "gravity_mps2": STANDARD_GRAVITY_MPS2,
            "coordinateConvention": STR001_COORDINATE_CONVENTION,
            "wpsPqrStatus": "TBD",
            "fastenerTorqueStatus": "TBD",
        },
        "results": {
            "chassisRails": {
                "section": ch_sec,
                "perRailDynamicLoad_N": per_rail_load,
                "peakBendingMoment_Nm": ch_moment,
                "peakShearForce_N": ch_shear,
                "bendingStress_Pa": ch_sigma,
                "webShearStress_Pa": ch_tau,
                "vonMisesStress_Pa": ch_vm,
                "yieldUtilization": ch_util,
                "withinElasticYield": ch_util < 1.0,
            },
            "liftBoom": {
                "section": bm_sec,
                "governingTotalTipForce_N": gov_tip_total,
                "perArmTipForce_N": per_arm_tip,
                "peakCantileverMoment_Nm": bm_moment,
                "bendingStress_Pa": bm_sigma,
                "webShearStress_Pa": bm_tau,
                "vonMisesStress_Pa": bm_vm,
                "yieldUtilization": bm_util,
                "withinElasticYield": bm_util < 1.0,
                "elasticTipDeflection_m": bm_defl,
                "lOver360Limit_m": bm_defl_limit,
                "deflectionToLOver360Ratio": bm_defl_ratio,
                "eulerCriticalBucklingLoad_N": euler_pcr,
                "eulerBucklingSafetyFactor": euler_sf,
            },
            "filletWeldScreen": {
                "effectiveThroat_m": throat,
                "throatArea_m2": weld_area,
                "resultantJointDemand_N": weld_force,
                "throatShearStress_Pa": weld_shear_pa,
                "allowableShearStress_Pa": weld_allow_pa,
                "weldUtilization": weld_util,
                "wpsPqrStatus": "TBD",
            },
            "boltedJointScreen": {
                "perBoltPreload_N": per_bolt_preload,
                "sideGroupClampForce_N": side_clamp_force,
                "sideSlipCapacity_N": side_slip_capacity,
                "sideTractionShearDemand_N": side_traction_shear,
                "slipSafetyFactor": bolt_slip_sf,
                "fastenerTorqueStatus": "TBD",
            },
            "proposedUnreviewedCandidate": {
                "targetDesignInputIds": ["DI-STR-001", "DI-FST-001"],
                "candidateDesignInputStatus": CANDIDATE_DESIGN_INPUT_STATUS,
                "architectureSummary": (
                    f"{int(round(model.chassis_rail_count.value))}x HSS {model.chassis_outer_height_m.value * 1000.0:g}x"
                    f"{model.chassis_outer_width_m.value * 1000.0:g}x{model.chassis_wall_thickness_m.value * 1000.0:g} mm "
                    f"(Fy={fy / 1e6:g} MPa) chassis rails, {int(round(model.boom_arm_count.value))}x HSS "
                    f"{model.boom_outer_height_m.value * 1000.0:g}x{model.boom_outer_width_m.value * 1000.0:g}x"
                    f"{model.boom_wall_thickness_m.value * 1000.0:g} mm boom arms, {model.weld_leg_size_m.value * 1000.0:g} mm "
                    f"(Fexx={model.electrode_ultimate_strength_pa.value / 1e6:g} MPa) fillet welds, and "
                    f"{int(round(model.bolt_count_per_side.value))}x/side (Sp={model.bolt_proof_strength_pa.value / 1e6:g} MPa, "
                    f"At={model.bolt_tensile_stress_area_m2.value * 1e6:g} mm^2) undercarriage bolts (WPS/torques TBD)"
                ),
            },
        },
        "exclusions": list(STR001_EXCLUSIONS),
        "limitations": list(STR001_LIMITATIONS),
    }


def _line_hydraulics(flow_m3_s: float, diameter_m: float, length_m: float, rho: float, nu: float, max_vel_mps: float, label: str) -> dict[str, Any]:
    area = _finite(0.25 * math.pi * diameter_m * diameter_m, f"{label} area")
    vel = _quotient(f"{label} velocity", flow_m3_s, area)
    reynolds = _quotient(f"{label} Reynolds number", _product("v*d", vel, diameter_m), nu)
    if reynolds < 2300.0:
        regime = "laminar"
        fric = _quotient(f"{label} laminar friction factor", 64.0, reynolds)
    else:
        regime = "turbulent_blasius"
        fric = _finite(0.3164 * (reynolds ** -0.25), f"{label} Blasius friction factor")
    dp = _finite(fric * (length_m / diameter_m) * (0.5 * rho * vel * vel), f"{label} Darcy-Weisbach pressure drop")
    return {
        "innerDiameter_m": diameter_m,
        "length_m": length_m,
        "velocity_mps": vel,
        "recommendedMaxVelocity_mps": max_vel_mps,
        "withinVelocityLimit": vel <= max_vel_mps,
        "reynoldsNumber": reynolds,
        "flowRegime": regime,
        "frictionFactor": fric,
        "pressureDrop_Pa": dp,
    }


def parse_hyd002_input(data: dict[str, Any]) -> HydraulicReliefHoseInput:
    notice, inputs = _check_envelope(
        data,
        analysis_id=HYD002_ANALYSIS_ID,
        analysis_type=HYD002_ANALYSIS_TYPE,
        coordinate_convention=HYD002_COORDINATE_CONVENTION,
        expected_trace_ids=HYD002_TRACE_IDS,
    )
    _keys(inputs, {"pump", "pressures", "loadHolding", "hoses", "fluid"}, set(), "inputs")
    pmp = _mapping(inputs["pump"], "inputs.pump")
    _keys(pmp, {"motorPower_W", "speed_rev_s", "volumetricEfficiency", "overallEfficiency"}, set(), "inputs.pump")
    prs = _mapping(inputs["pressures"], "inputs.pressures")
    _keys(
        prs,
        {"nominalOperating_Pa", "reliefCracking_Pa", "fullFlowRelief_Pa", "hoseRatedWorking_Pa", "hoseMinBurst_Pa"},
        set(),
        "inputs.pressures",
    )
    lh = _mapping(inputs["loadHolding"], "inputs.loadHolding")
    _keys(
        lh,
        {"cylinderCount", "boreDiameter_m", "rodDiameter_m", "maxLoadInducedPressure_Pa", "counterbalanceRatio", "faultOrificeArea_m2", "orificeDischargeCoeff"},
        set(),
        "inputs.loadHolding",
    )
    hs = _mapping(inputs["hoses"], "inputs.hoses")
    _keys(
        hs,
        {"suctionId_m", "suctionLength_m", "pressureId_m", "pressureLength_m", "returnId_m", "returnLength_m"},
        set(),
        "inputs.hoses",
    )
    fl = _mapping(inputs["fluid"], "inputs.fluid")
    _keys(fl, {"density_kg_m3", "kinematicViscosity_m2_s"}, set(), "inputs.fluid")

    model = HydraulicReliefHoseInput(
        analysis_id=HYD002_ANALYSIS_ID,
        trace_ids=HYD002_TRACE_IDS,
        synthetic_notice=notice,
        pump_motor_power_w=_quantity(pmp["motorPower_W"], "inputs.pump.motorPower_W", "W", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        pump_speed_rev_s=_quantity(pmp["speed_rev_s"], "inputs.pump.speed_rev_s", "1/s", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        pump_volumetric_efficiency=_quantity(pmp["volumetricEfficiency"], "inputs.pump.volumetricEfficiency", "1", HYD002_TRACE_IDS, low=0.0, high=1.0, strict_low=True),
        pump_overall_efficiency=_quantity(pmp["overallEfficiency"], "inputs.pump.overallEfficiency", "1", HYD002_TRACE_IDS, low=0.0, high=1.0, strict_low=True),
        nominal_operating_pressure_pa=_quantity(prs["nominalOperating_Pa"], "inputs.pressures.nominalOperating_Pa", "Pa", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        relief_cracking_pressure_pa=_quantity(prs["reliefCracking_Pa"], "inputs.pressures.reliefCracking_Pa", "Pa", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        full_flow_relief_pressure_pa=_quantity(prs["fullFlowRelief_Pa"], "inputs.pressures.fullFlowRelief_Pa", "Pa", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        hose_rated_working_pressure_pa=_quantity(prs["hoseRatedWorking_Pa"], "inputs.pressures.hoseRatedWorking_Pa", "Pa", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        hose_min_burst_pressure_pa=_quantity(prs["hoseMinBurst_Pa"], "inputs.pressures.hoseMinBurst_Pa", "Pa", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        cylinder_count=_quantity(lh["cylinderCount"], "inputs.loadHolding.cylinderCount", "1", HYD002_TRACE_IDS, low=1.0, integer=True),
        cylinder_bore_diameter_m=_quantity(lh["boreDiameter_m"], "inputs.loadHolding.boreDiameter_m", "m", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        cylinder_rod_diameter_m=_quantity(lh["rodDiameter_m"], "inputs.loadHolding.rodDiameter_m", "m", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        max_load_induced_pressure_pa=_quantity(lh["maxLoadInducedPressure_Pa"], "inputs.loadHolding.maxLoadInducedPressure_Pa", "Pa", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        counterbalance_ratio=_quantity(lh["counterbalanceRatio"], "inputs.loadHolding.counterbalanceRatio", "1", HYD002_TRACE_IDS, low=1.0, strict_low=True),
        fault_orifice_area_m2=_quantity(lh["faultOrificeArea_m2"], "inputs.loadHolding.faultOrificeArea_m2", "m^2", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        orifice_discharge_coeff=_quantity(lh["orificeDischargeCoeff"], "inputs.loadHolding.orificeDischargeCoeff", "1", HYD002_TRACE_IDS, low=0.0, high=1.0, strict_low=True),
        suction_hose_id_m=_quantity(hs["suctionId_m"], "inputs.hoses.suctionId_m", "m", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        suction_hose_length_m=_quantity(hs["suctionLength_m"], "inputs.hoses.suctionLength_m", "m", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        pressure_hose_id_m=_quantity(hs["pressureId_m"], "inputs.hoses.pressureId_m", "m", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        pressure_hose_length_m=_quantity(hs["pressureLength_m"], "inputs.hoses.pressureLength_m", "m", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        return_hose_id_m=_quantity(hs["returnId_m"], "inputs.hoses.returnId_m", "m", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        return_hose_length_m=_quantity(hs["returnLength_m"], "inputs.hoses.returnLength_m", "m", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        fluid_density_kg_m3=_quantity(fl["density_kg_m3"], "inputs.fluid.density_kg_m3", "kg/m^3", HYD002_TRACE_IDS, low=0.0, strict_low=True),
        fluid_kinematic_viscosity_m2_s=_quantity(fl["kinematicViscosity_m2_s"], "inputs.fluid.kinematicViscosity_m2_s", "m^2/s", HYD002_TRACE_IDS, low=0.0, strict_low=True),
    )
    if model.pump_overall_efficiency.value > model.pump_volumetric_efficiency.value:
        raise ConfigError(
            "inputs.pump.overallEfficiency must be <= volumetricEfficiency (eta_overall = eta_vol * eta_hm)"
        )
    if not (
        model.nominal_operating_pressure_pa.value
        < model.relief_cracking_pressure_pa.value
        < model.full_flow_relief_pressure_pa.value
        <= model.hose_rated_working_pressure_pa.value
    ):
        raise ConfigError(
            "inputs.pressures must satisfy nominalOperating_Pa < reliefCracking_Pa < fullFlowRelief_Pa <= hoseRatedWorking_Pa"
        )
    if model.hose_min_burst_pressure_pa.value <= model.hose_rated_working_pressure_pa.value:
        raise ConfigError("inputs.pressures.hoseMinBurst_Pa must exceed hoseRatedWorking_Pa")
    if model.cylinder_rod_diameter_m.value >= model.cylinder_bore_diameter_m.value:
        raise ConfigError("inputs.loadHolding.rodDiameter_m must be strictly less than boreDiameter_m")
    if model.max_load_induced_pressure_pa.value >= model.relief_cracking_pressure_pa.value:
        raise ConfigError("inputs.loadHolding.maxLoadInducedPressure_Pa must be strictly less than reliefCracking_Pa")
    return model


def load_hyd002_input(path: str | Path) -> HydraulicReliefHoseInput:
    return parse_hyd002_input(_load_regular_json(path))


def calculate_hydraulic_relief_hose_sizing(model: HydraulicReliefHoseInput) -> dict[str, Any]:
    normalized = {
        "pump": {
            "motorPower_W": _normalized_quantity(model.pump_motor_power_w),
            "speed_rev_s": _normalized_quantity(model.pump_speed_rev_s),
            "volumetricEfficiency": _normalized_quantity(model.pump_volumetric_efficiency),
            "overallEfficiency": _normalized_quantity(model.pump_overall_efficiency),
        },
        "pressures": {
            "nominalOperating_Pa": _normalized_quantity(model.nominal_operating_pressure_pa),
            "reliefCracking_Pa": _normalized_quantity(model.relief_cracking_pressure_pa),
            "fullFlowRelief_Pa": _normalized_quantity(model.full_flow_relief_pressure_pa),
            "hoseRatedWorking_Pa": _normalized_quantity(model.hose_rated_working_pressure_pa),
            "hoseMinBurst_Pa": _normalized_quantity(model.hose_min_burst_pressure_pa),
        },
        "loadHolding": {
            "cylinderCount": _normalized_int_quantity(model.cylinder_count),
            "boreDiameter_m": _normalized_quantity(model.cylinder_bore_diameter_m),
            "rodDiameter_m": _normalized_quantity(model.cylinder_rod_diameter_m),
            "maxLoadInducedPressure_Pa": _normalized_quantity(model.max_load_induced_pressure_pa),
            "counterbalanceRatio": _normalized_quantity(model.counterbalance_ratio),
            "faultOrificeArea_m2": _normalized_quantity(model.fault_orifice_area_m2),
            "orificeDischargeCoeff": _normalized_quantity(model.orifice_discharge_coeff),
        },
        "hoses": {
            "suctionId_m": _normalized_quantity(model.suction_hose_id_m),
            "suctionLength_m": _normalized_quantity(model.suction_hose_length_m),
            "pressureId_m": _normalized_quantity(model.pressure_hose_id_m),
            "pressureLength_m": _normalized_quantity(model.pressure_hose_length_m),
            "returnId_m": _normalized_quantity(model.return_hose_id_m),
            "returnLength_m": _normalized_quantity(model.return_hose_length_m),
        },
        "fluid": {
            "density_kg_m3": _normalized_quantity(model.fluid_density_kg_m3),
            "kinematicViscosity_m2_s": _normalized_quantity(model.fluid_kinematic_viscosity_m2_s),
        },
    }
    p_hyd = _product("hydraulic output power", model.pump_motor_power_w.value, model.pump_overall_efficiency.value)
    q_m3_s = _quotient("delivered pump flow", p_hyd, model.nominal_operating_pressure_pa.value)
    q_lpm = _product("delivered flow L/min", q_m3_s, 60000.0)
    disp_m3_rev = _quotient("pump displacement", q_m3_s, _product("speed*eta_v", model.pump_speed_rev_s.value, model.pump_volumetric_efficiency.value))
    disp_cc_rev = _product("pump displacement cm^3/rev", disp_m3_rev, 1.0e6)

    burst_ratio_full_relief = _quotient("hose burst ratio to full-flow relief", model.hose_min_burst_pressure_pa.value, model.full_flow_relief_pressure_pa.value)
    burst_ratio_working = _quotient("hose burst ratio to working pressure", model.hose_min_burst_pressure_pa.value, model.hose_rated_working_pressure_pa.value)

    rho = model.fluid_density_kg_m3.value
    nu = model.fluid_kinematic_viscosity_m2_s.value
    suction = _line_hydraulics(q_m3_s, model.suction_hose_id_m.value, model.suction_hose_length_m.value, rho, nu, 1.2, "suction")
    pressure = _line_hydraulics(q_m3_s, model.pressure_hose_id_m.value, model.pressure_hose_length_m.value, rho, nu, 5.0, "pressure")
    ret = _line_hydraulics(q_m3_s, model.return_hose_id_m.value, model.return_hose_length_m.value, rho, nu, 2.5, "return")
    total_line_dp = _sum("total line pressure drop", suction["pressureDrop_Pa"], pressure["pressureDrop_Pa"], ret["pressureDrop_Pa"])

    cb_setting_pa = _product("counterbalance valve setting", model.counterbalance_ratio.value, model.max_load_induced_pressure_pa.value)
    cb_margin_below_crack_pa = _sum("counterbalance margin below relief crack", model.relief_cracking_pressure_pa.value, -cb_setting_pa)
    cap_area = _product(
        "cylinder cap area",
        0.25,
        math.pi,
        model.cylinder_bore_diameter_m.value,
        model.cylinder_bore_diameter_m.value,
    )
    total_cap_area = _product("total cylinder cap area", model.cylinder_count.value, cap_area)
    orifice_flow_m3_s = _finite(
        model.orifice_discharge_coeff.value
        * model.fault_orifice_area_m2.value
        * math.sqrt(_quotient("2*P_load/rho", 2.0 * model.max_load_induced_pressure_pa.value, rho)),
        "hose-burst orifice flow",
    )
    descent_vel_mps = _quotient("bounded hose-burst descent velocity", orifice_flow_m3_s, total_cap_area)

    return {
        "analysisId": model.analysis_id,
        "analysisType": HYD002_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "coordinateConvention": HYD002_COORDINATE_CONVENTION,
            "pressureHierarchyVerified": True,
            "cleanlinessCandidateCode": "ISO 4406 18/16/13 (unreviewed candidate; DI-HYD-003 remains TBD)",
        },
        "results": {
            "pumpSizing": {
                "hydraulicOutputPower_W": p_hyd,
                "deliveredFlow_m3_s": q_m3_s,
                "deliveredFlow_L_per_min": q_lpm,
                "geometricDisplacement_m3_rev": disp_m3_rev,
                "geometricDisplacement_cm3_rev": disp_cc_rev,
            },
            "pressureAndBurst": {
                "hoseBurstSafetyFactorVsFullRelief": burst_ratio_full_relief,
                "hoseBurstSafetyFactorVsWorking": burst_ratio_working,
                "meetsFourToOneBurstRatio": burst_ratio_full_relief >= 4.0 and burst_ratio_working >= 4.0,
            },
            "hoseLines": {
                "suction": suction,
                "pressure": pressure,
                "return": ret,
                "totalLinePressureDrop_Pa": total_line_dp,
                "allLinesWithinVelocityLimits": (
                    suction["withinVelocityLimit"] and pressure["withinVelocityLimit"] and ret["withinVelocityLimit"]
                ),
            },
            "loadHoldingAndFaultDescent": {
                "counterbalanceSetting_Pa": cb_setting_pa,
                "marginBelowReliefCracking_Pa": cb_margin_below_crack_pa,
                "counterbalanceBelowReliefCrack": cb_margin_below_crack_pa > 0.0,
                "faultOrificeFlow_m3_s": orifice_flow_m3_s,
                "boundedHoseBurstDescentVelocity_mps": descent_vel_mps,
            },
            "proposedUnreviewedCandidate": {
                "targetDesignInputIds": ["DI-HYD-002", "DI-HYD-003"],
                "candidateDesignInputStatus": CANDIDATE_DESIGN_INPUT_STATUS,
                "architectureSummary": (
                    f"{disp_cc_rev:.2f} cm^3/rev pump ({q_lpm:.1f} L/min @ {model.nominal_operating_pressure_pa.value / 1e6:g} MPa), "
                    f"{model.relief_cracking_pressure_pa.value / 1e6:g}/{model.full_flow_relief_pressure_pa.value / 1e6:g} MPa relief, "
                    f"{cb_setting_pa / 1e6:.2f} MPa counterbalance, "
                    f"{burst_ratio_working:.2f}:1 working / {burst_ratio_full_relief:.2f}:1 relief burst hoses "
                    f"({'meets >=4:1' if (burst_ratio_full_relief >= 4.0 and burst_ratio_working >= 4.0) else 'BELOW 4:1'}), "
                    "ISO 4406 18/16/13 cleanliness target (unreleased)"
                ),
            },
        },
        "exclusions": list(HYD002_EXCLUSIONS),
        "limitations": list(HYD002_LIMITATIONS),
    }


def parse_thm001_input(data: dict[str, Any]) -> ThermalEnvelopeInput:
    notice, inputs = _check_envelope(
        data,
        analysis_id=THM001_ANALYSIS_ID,
        analysis_type=THM001_ANALYSIS_TYPE,
        coordinate_convention=THM001_COORDINATE_CONVENTION,
        expected_trace_ids=THM001_TRACE_IDS,
    )
    _keys(inputs, {"ambient", "heatLoads", "limits", "coolingPackage", "coldSoak"}, set(), "inputs")
    amb = _mapping(inputs["ambient"], "inputs.ambient")
    _keys(amb, {"minColdAmbient_degC", "maxHotAmbient_degC"}, set(), "inputs.ambient")
    hl = _mapping(inputs["heatLoads"], "inputs.heatLoads")
    _keys(
        hl,
        {"batteryJouleLossCont_W", "batteryJouleLossPeak_W", "peakBurstDuration_s", "tractionDriveLossCont_W", "hydraulicOilLossCont_W"},
        set(),
        "inputs.heatLoads",
    )
    lim = _mapping(inputs["limits"], "inputs.limits")
    _keys(lim, {"maxBatteryCellCont_degC", "batteryDerateThreshold_degC", "maxDriveCoolant_degC", "maxHydraulicOil_degC"}, set(), "inputs.limits")
    cp = _mapping(inputs["coolingPackage"], "inputs.coolingPackage")
    _keys(cp, {"coolingAirDeltaT_K", "airSpecificHeat_J_kgK", "airDensity_kg_m3", "fanPressureRise_Pa", "fanTotalEfficiency"}, set(), "inputs.coolingPackage")
    cs = _mapping(inputs["coldSoak"], "inputs.coldSoak")
    _keys(cs, {"packThermalCapacitance_J_K", "coldSoakHeaterPower_W", "lfpChargeLockout_degC", "coldWarmupTarget_degC"}, set(), "inputs.coldSoak")

    model = ThermalEnvelopeInput(
        analysis_id=THM001_ANALYSIS_ID,
        trace_ids=THM001_TRACE_IDS,
        synthetic_notice=notice,
        min_cold_ambient_degc=_quantity(amb["minColdAmbient_degC"], "inputs.ambient.minColdAmbient_degC", "degC", THM001_TRACE_IDS, low=-60.0, high=60.0),
        max_hot_ambient_degc=_quantity(amb["maxHotAmbient_degC"], "inputs.ambient.maxHotAmbient_degC", "degC", THM001_TRACE_IDS, low=-40.0, high=70.0),
        battery_joule_loss_cont_w=_quantity(hl["batteryJouleLossCont_W"], "inputs.heatLoads.batteryJouleLossCont_W", "W", THM001_TRACE_IDS, low=0.0, strict_low=True),
        battery_joule_loss_peak_w=_quantity(hl["batteryJouleLossPeak_W"], "inputs.heatLoads.batteryJouleLossPeak_W", "W", THM001_TRACE_IDS, low=0.0, strict_low=True),
        peak_burst_duration_s=_quantity(hl["peakBurstDuration_s"], "inputs.heatLoads.peakBurstDuration_s", "s", THM001_TRACE_IDS, low=0.0, strict_low=True),
        traction_drive_loss_cont_w=_quantity(hl["tractionDriveLossCont_W"], "inputs.heatLoads.tractionDriveLossCont_W", "W", THM001_TRACE_IDS, low=0.0, strict_low=True),
        hydraulic_oil_loss_cont_w=_quantity(hl["hydraulicOilLossCont_W"], "inputs.heatLoads.hydraulicOilLossCont_W", "W", THM001_TRACE_IDS, low=0.0, strict_low=True),
        max_battery_cell_cont_degc=_quantity(lim["maxBatteryCellCont_degC"], "inputs.limits.maxBatteryCellCont_degC", "degC", THM001_TRACE_IDS, low=0.0, high=80.0),
        battery_derate_threshold_degc=_quantity(lim["batteryDerateThreshold_degC"], "inputs.limits.batteryDerateThreshold_degC", "degC", THM001_TRACE_IDS, low=0.0, high=85.0),
        max_drive_coolant_degc=_quantity(lim["maxDriveCoolant_degC"], "inputs.limits.maxDriveCoolant_degC", "degC", THM001_TRACE_IDS, low=0.0, high=120.0),
        max_hydraulic_oil_degc=_quantity(lim["maxHydraulicOil_degC"], "inputs.limits.maxHydraulicOil_degC", "degC", THM001_TRACE_IDS, low=0.0, high=120.0),
        cooling_air_delta_t_k=_quantity(cp["coolingAirDeltaT_K"], "inputs.coolingPackage.coolingAirDeltaT_K", "K", THM001_TRACE_IDS, low=0.0, strict_low=True),
        air_specific_heat_j_kgk=_quantity(cp["airSpecificHeat_J_kgK"], "inputs.coolingPackage.airSpecificHeat_J_kgK", "J/(kg*K)", THM001_TRACE_IDS, low=0.0, strict_low=True),
        air_density_kg_m3=_quantity(cp["airDensity_kg_m3"], "inputs.coolingPackage.airDensity_kg_m3", "kg/m^3", THM001_TRACE_IDS, low=0.0, strict_low=True),
        fan_pressure_rise_pa=_quantity(cp["fanPressureRise_Pa"], "inputs.coolingPackage.fanPressureRise_Pa", "Pa", THM001_TRACE_IDS, low=0.0, strict_low=True),
        fan_total_efficiency=_quantity(cp["fanTotalEfficiency"], "inputs.coolingPackage.fanTotalEfficiency", "1", THM001_TRACE_IDS, low=0.0, high=1.0, strict_low=True),
        pack_thermal_capacitance_j_k=_quantity(cs["packThermalCapacitance_J_K"], "inputs.coldSoak.packThermalCapacitance_J_K", "J/K", THM001_TRACE_IDS, low=0.0, strict_low=True),
        cold_soak_heater_power_w=_quantity(cs["coldSoakHeaterPower_W"], "inputs.coldSoak.coldSoakHeaterPower_W", "W", THM001_TRACE_IDS, low=0.0, strict_low=True),
        lfp_charge_lockout_degc=_quantity(cs["lfpChargeLockout_degC"], "inputs.coldSoak.lfpChargeLockout_degC", "degC", THM001_TRACE_IDS, low=-10.0, high=20.0),
        cold_warmup_target_degc=_quantity(cs["coldWarmupTarget_degC"], "inputs.coldSoak.coldWarmupTarget_degC", "degC", THM001_TRACE_IDS, low=-5.0, high=35.0),
    )
    if model.min_cold_ambient_degc.value >= model.max_hot_ambient_degc.value:
        raise ConfigError("inputs.ambient.minColdAmbient_degC must be strictly less than maxHotAmbient_degC")
    t_amb = model.max_hot_ambient_degc.value
    for name, ceil in (
        ("maxBatteryCellCont_degC", model.max_battery_cell_cont_degc.value),
        ("maxDriveCoolant_degC", model.max_drive_coolant_degc.value),
        ("maxHydraulicOil_degC", model.max_hydraulic_oil_degc.value),
    ):
        if ceil <= t_amb:
            raise ConfigError(f"inputs.limits.{name} ({ceil}) must strictly exceed maxHotAmbient_degC ({t_amb}) for air-cooled heat rejection")
    min_approach = min(
        model.max_battery_cell_cont_degc.value,
        model.max_drive_coolant_degc.value,
        model.max_hydraulic_oil_degc.value,
    ) - t_amb
    if model.cooling_air_delta_t_k.value >= min_approach:
        raise ConfigError(
            f"inputs.coolingPackage.coolingAirDeltaT_K ({model.cooling_air_delta_t_k.value}) must be strictly less than "
            f"minimum subsystem hot-ambient approach ({min_approach} K) to keep exit air below every fluid/cell ceiling"
        )
    if model.battery_derate_threshold_degc.value <= model.max_battery_cell_cont_degc.value:
        raise ConfigError("inputs.limits.batteryDerateThreshold_degC must exceed maxBatteryCellCont_degC")
    if model.battery_joule_loss_peak_w.value < model.battery_joule_loss_cont_w.value:
        raise ConfigError("inputs.heatLoads.batteryJouleLossPeak_W must be >= batteryJouleLossCont_W")
    if model.cold_warmup_target_degc.value <= model.lfp_charge_lockout_degc.value:
        raise ConfigError("inputs.coldSoak.coldWarmupTarget_degC must exceed lfpChargeLockout_degC")
    if model.cold_warmup_target_degc.value <= model.min_cold_ambient_degc.value:
        raise ConfigError("inputs.coldSoak.coldWarmupTarget_degC must exceed minColdAmbient_degC")
    return model


def load_thm001_input(path: str | Path) -> ThermalEnvelopeInput:
    return parse_thm001_input(_load_regular_json(path))


def calculate_cooling_package_envelope(model: ThermalEnvelopeInput) -> dict[str, Any]:
    normalized = {
        "ambient": {
            "minColdAmbient_degC": _normalized_quantity(model.min_cold_ambient_degc),
            "maxHotAmbient_degC": _normalized_quantity(model.max_hot_ambient_degc),
        },
        "heatLoads": {
            "batteryJouleLossCont_W": _normalized_quantity(model.battery_joule_loss_cont_w),
            "batteryJouleLossPeak_W": _normalized_quantity(model.battery_joule_loss_peak_w),
            "peakBurstDuration_s": _normalized_quantity(model.peak_burst_duration_s),
            "tractionDriveLossCont_W": _normalized_quantity(model.traction_drive_loss_cont_w),
            "hydraulicOilLossCont_W": _normalized_quantity(model.hydraulic_oil_loss_cont_w),
        },
        "limits": {
            "maxBatteryCellCont_degC": _normalized_quantity(model.max_battery_cell_cont_degc),
            "batteryDerateThreshold_degC": _normalized_quantity(model.battery_derate_threshold_degc),
            "maxDriveCoolant_degC": _normalized_quantity(model.max_drive_coolant_degc),
            "maxHydraulicOil_degC": _normalized_quantity(model.max_hydraulic_oil_degc),
        },
        "coolingPackage": {
            "coolingAirDeltaT_K": _normalized_quantity(model.cooling_air_delta_t_k),
            "airSpecificHeat_J_kgK": _normalized_quantity(model.air_specific_heat_j_kgk),
            "airDensity_kg_m3": _normalized_quantity(model.air_density_kg_m3),
            "fanPressureRise_Pa": _normalized_quantity(model.fan_pressure_rise_pa),
            "fanTotalEfficiency": _normalized_quantity(model.fan_total_efficiency),
        },
        "coldSoak": {
            "packThermalCapacitance_J_K": _normalized_quantity(model.pack_thermal_capacitance_j_k),
            "coldSoakHeaterPower_W": _normalized_quantity(model.cold_soak_heater_power_w),
            "lfpChargeLockout_degC": _normalized_quantity(model.lfp_charge_lockout_degc),
            "coldWarmupTarget_degC": _normalized_quantity(model.cold_warmup_target_degc),
        },
    }
    t_amb = model.max_hot_ambient_degc.value
    q_bat = model.battery_joule_loss_cont_w.value
    q_drv = model.traction_drive_loss_cont_w.value
    q_hyd = model.hydraulic_oil_loss_cont_w.value
    q_tot = _sum("total continuous heat rejection", q_bat, q_drv, q_hyd)

    # Exact LMTD against isothermal hot-side ceiling and air stream rising by coolingAirDeltaT_K
    dt_air = model.cooling_air_delta_t_k.value

    def _lmtd(t_hot: float, label: str) -> float:
        dt1 = _sum(f"{label} inlet approach", t_hot, -t_amb)
        dt2 = _sum(f"{label} outlet approach", dt1, -dt_air)
        return _quotient(f"{label} LMTD", dt_air, _finite(math.log(_quotient(f"{label} dT ratio", dt1, dt2)), f"{label} ln(dt1/dt2)"))

    ua_bat = _quotient("battery cooler UA", q_bat, _lmtd(model.max_battery_cell_cont_degc.value, "battery"))
    ua_drv = _quotient("drive cooler UA", q_drv, _lmtd(model.max_drive_coolant_degc.value, "drive"))
    ua_hyd = _quotient("hydraulic cooler UA", q_hyd, _lmtd(model.max_hydraulic_oil_degc.value, "hydraulic"))

    m_dot_air = _quotient(
        "cooling air mass flow",
        q_tot,
        _product("cp*dT", model.air_specific_heat_j_kgk.value, model.cooling_air_delta_t_k.value),
    )
    v_dot_air = _quotient("cooling air volumetric flow", m_dot_air, model.air_density_kg_m3.value)
    fan_shaft_w = _product("fan aerodynamic power", v_dot_air, model.fan_pressure_rise_pa.value)
    fan_elec_w = _quotient("fan electrical parasitic power", fan_shaft_w, model.fan_total_efficiency.value)

    excess_peak_w = _sum("peak excess battery loss", model.battery_joule_loss_peak_w.value, -q_bat)
    peak_burst_rise_k = _quotient(
        "battery peak burst adiabatic rise",
        _product("excess*duration", excess_peak_w, model.peak_burst_duration_s.value),
        model.pack_thermal_capacitance_j_k.value,
    )
    peak_cell_temp_degc = _sum("projected peak battery cell temperature", model.max_battery_cell_cont_degc.value, peak_burst_rise_k)
    margin_to_derate_k = _sum("margin to battery derate threshold", model.battery_derate_threshold_degc.value, -peak_cell_temp_degc)

    cold_delta_k = _sum("cold soak warmup delta T", model.cold_warmup_target_degc.value, -model.min_cold_ambient_degc.value)
    warmup_energy_j = _product("cold soak warmup energy", model.pack_thermal_capacitance_j_k.value, cold_delta_k)
    warmup_time_s = _quotient("cold soak warmup time", warmup_energy_j, model.cold_soak_heater_power_w.value)

    return {
        "analysisId": model.analysis_id,
        "analysisType": THM001_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "coordinateConvention": THM001_COORDINATE_CONVENTION,
            "chargeInhibitedBelowLockoutTemp": True,
        },
        "results": {
            "hotAmbientCooling": {
                "totalContinuousHeatRejection_W": q_tot,
                "requiredBatteryUA_W_per_K": ua_bat,
                "requiredDriveUA_W_per_K": ua_drv,
                "requiredHydraulicOilUA_W_per_K": ua_hyd,
                "coolingAirMassFlow_kg_s": m_dot_air,
                "coolingAirVolumetricFlow_m3_s": v_dot_air,
                "fanAerodynamicPower_W": fan_shaft_w,
                "fanElectricalParasiticPower_W": fan_elec_w,
            },
            "peakBurstMargin": {
                "excessBatteryHeat_W": excess_peak_w,
                "adiabaticBurstTempRise_K": peak_burst_rise_k,
                "projectedPeakBatteryTemp_degC": peak_cell_temp_degc,
                "marginToDerateThreshold_K": margin_to_derate_k,
                "withinDerateThreshold": margin_to_derate_k >= 0.0,
            },
            "coldSoakPreheat": {
                "warmupDeltaT_K": cold_delta_k,
                "warmupEnergy_J": warmup_energy_j,
                "warmupDuration_s": warmup_time_s,
                "chargeInhibitedBelowZeroC": model.lfp_charge_lockout_degc.value >= 0.0,
            },
            "proposedUnreviewedCandidate": {
                "targetDesignInputId": "DI-THM-001",
                "candidateDesignInputStatus": CANDIDATE_DESIGN_INPUT_STATUS,
                "architectureSummary": (
                    f"{model.min_cold_ambient_degc.value:g} to +{t_amb:g} degC ambient envelope; "
                    f"{q_tot / 1000.0:.2f} kW continuous rejection ({v_dot_air:.3f} m^3/s air, {fan_elec_w:.0f} W fan); "
                    f"{model.cold_soak_heater_power_w.value:g} W LFP preheat with {model.lfp_charge_lockout_degc.value:g} degC charge lockout (unreleased)"
                ),
            },
        },
        "exclusions": list(THM001_EXCLUSIONS),
        "limitations": list(THM001_LIMITATIONS),
    }


def run_ctl01_tbd_sizing_case(case: str, input_path: str | Path) -> dict[str, Any]:
    if case == "brk001":
        return calculate_brake_architecture_sizing(load_brk001_input(input_path))
    if case == "str001":
        return calculate_chassis_structure_weld_screen(load_str001_input(input_path))
    if case == "hyd002":
        return calculate_hydraulic_relief_hose_sizing(load_hyd002_input(input_path))
    if case == "thm001":
        return calculate_cooling_package_envelope(load_thm001_input(input_path))
    raise ConfigError(f"unsupported OCE-CTL-01 TBD sizing case: {case}")


def run_all_ctl01_tbd_sizing_cases(data_root: str | Path) -> dict[str, dict[str, Any]]:
    root = Path(data_root)
    out: dict[str, dict[str, Any]] = {}
    for case, spec in CTL01_TBD_CASE_SPECS.items():
        confined = resolve_confined_file(root, spec["default_input"], missing_ok=False)
        assert confined is not None
        out[case] = run_ctl01_tbd_sizing_case(case, confined)
    return out


def evaluate_redundant_3circuit_braking(
    *,
    speed_mps: float,
    grade_fraction: float = 0.15,
    per_circuit_decel_mps2: float = 1.75,
    circuit_count: int = 3,
    response_time_s: float = 0.10,
    t4_clearance_m: float = 1.20,
    adhesion_coeff: float = 0.65,
) -> dict[str, Any]:
    """Evaluate N-circuit independent spring-applied braking with N-1 single-fault survival.

    Uses physically conservative freewheel acceleration during protective response latency:
    ``v1 = v0 + g*sin(theta)*t_resp``, ``d = v0*t_resp + 0.5*g*sin(theta)*t_resp^2 + v1^2 / (2*a_net)``.
    """
    if isinstance(circuit_count, bool) or not isinstance(circuit_count, int) or circuit_count < 2:
        raise ConfigError("circuit_count must be an integer >= 2 for single-fault braking redundancy")
    for label, val, strict_pos in (
        ("speed_mps", speed_mps, True),
        ("grade_fraction", grade_fraction, False),
        ("per_circuit_decel_mps2", per_circuit_decel_mps2, True),
        ("response_time_s", response_time_s, False),
        ("t4_clearance_m", t4_clearance_m, True),
        ("adhesion_coeff", adhesion_coeff, True),
    ):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise ConfigError(f"{label} must be a finite real number")
        if strict_pos and float(val) <= 0.0:
            raise ConfigError(f"{label} must be strictly positive")
        if not strict_pos and float(val) < 0.0:
            raise ConfigError(f"{label} must be non-negative")
    theta = _finite(math.atan(grade_fraction), "grade angle")
    g_sin = _product("g*sin(theta)", STANDARD_GRAVITY_MPS2, math.sin(theta))
    g_cos = _product("g*cos(theta)", STANDARD_GRAVITY_MPS2, math.cos(theta))
    adhesion_cap = _product("mu*g*cos(theta)", adhesion_coeff, g_cos)
    nominal_decel = min(_product("N*a_c", float(circuit_count), per_circuit_decel_mps2), adhesion_cap)
    single_fault_decel = min(_product("(N-1)*a_c", float(circuit_count - 1), per_circuit_decel_mps2), adhesion_cap)
    net_nominal = _sum("net nominal decel", nominal_decel, -g_sin)
    net_single_fault = _sum("net single-fault decel", single_fault_decel, -g_sin)
    # Freewheel acceleration during response latency before brakes clamp
    v_after_resp = _sum("v1", speed_mps, _product("g_sin*t_r", g_sin, response_time_s))
    d_resp = _sum(
        "d_resp",
        _product("v0*t_r", speed_mps, response_time_s),
        _product("0.5*g_sin*t_r^2", 0.5, g_sin, response_time_s, response_time_s),
    )
    stop_nominal = (
        _sum("nominal stop", d_resp, _quotient("v1^2/2a", _product("v1^2", v_after_resp, v_after_resp), _product("2a", 2.0, net_nominal)))
        if net_nominal > 0.0
        else None
    )
    stop_single_fault = (
        _sum("single-fault stop", d_resp, _quotient("v1^2/2a", _product("v1^2", v_after_resp, v_after_resp), _product("2a", 2.0, net_single_fault)))
        if net_single_fault > 0.0
        else None
    )
    mu_req_single_fault = _quotient("mu required single-fault", single_fault_decel, g_cos)
    return {
        "speed_mps": float(speed_mps),
        "speedAfterResponseLatency_mps": v_after_resp,
        "gradeFraction": float(grade_fraction),
        "circuitCount": circuit_count,
        "perCircuitDecel_mps2": float(per_circuit_decel_mps2),
        "adhesionCap_mps2": adhesion_cap,
        "nominalDecel_mps2": nominal_decel,
        "singleFaultDecel_mps2": single_fault_decel,
        "netDownhillSingleFaultDecel_mps2": net_single_fault,
        "nominalStoppingDistance_m": stop_nominal,
        "singleFaultStoppingDistance_m": stop_single_fault,
        "requiredFrictionCoeffSingleFault": mu_req_single_fault,
        "t4UsableClearance_m": float(t4_clearance_m),
        "meetsSingleFaultT4Clearance": stop_single_fault is not None and stop_single_fault <= float(t4_clearance_m),
    }


def evaluate_aux_hydraulic_work_circuit(
    *,
    aux_flow_lpm: float = 45.0,
    aux_pressure_pa: float = 21.0e6,
    overall_efficiency: float = 0.85,
    electric_pto_power_w: float = 15000.0,
) -> dict[str, Any]:
    """Size an auxiliary high-flow hydraulic + electric PTO circuit closing ENG-C01."""
    for label, val in (
        ("aux_flow_lpm", aux_flow_lpm),
        ("aux_pressure_pa", aux_pressure_pa),
        ("overall_efficiency", overall_efficiency),
        ("electric_pto_power_w", electric_pto_power_w),
    ):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise ConfigError(f"{label} must be a finite real number")
    if aux_flow_lpm <= 0.0 or aux_pressure_pa <= 0.0 or not (0.0 < overall_efficiency <= 1.0) or electric_pto_power_w <= 0.0:
        raise ConfigError("auxiliary work circuit parameters must be positive with efficiency in (0, 1]")
    q_m3_s = _quotient("aux flow m^3/s", aux_flow_lpm, 60000.0)
    hyd_w = _product("aux hydraulic power", q_m3_s, aux_pressure_pa)
    elec_w = _quotient("aux electric input", hyd_w, overall_efficiency)
    return {
        "auxFlow_L_per_min": float(aux_flow_lpm),
        "auxFlow_m3_s": q_m3_s,
        "auxReliefPressure_Pa": float(aux_pressure_pa),
        "auxHydraulicPower_W": hyd_w,
        "auxElectricalInputPower_W": elec_w,
        "electricPtoPower_W": float(electric_pto_power_w),
        "supportsRotaryImplements": True,
    }


__all__ = [
    "BRK001_ANALYSIS_ID",
    "BRK001_TRACE_IDS",
    "CANDIDATE_DESIGN_INPUT_STATUS",
    "CTL01_TBD_CASE_SPECS",
    "HYD002_ANALYSIS_ID",
    "HYD002_TRACE_IDS",
    "STR001_ANALYSIS_ID",
    "STR001_TRACE_IDS",
    "THM001_ANALYSIS_ID",
    "THM001_TRACE_IDS",
    "BrakeSizingInput",
    "HydraulicReliefHoseInput",
    "StructureWeldScreenInput",
    "ThermalEnvelopeInput",
    "analysis_result_json",
    "calculate_brake_architecture_sizing",
    "calculate_chassis_structure_weld_screen",
    "calculate_cooling_package_envelope",
    "calculate_hydraulic_relief_hose_sizing",
    "evaluate_aux_hydraulic_work_circuit",
    "evaluate_redundant_3circuit_braking",
    "load_brk001_input",
    "load_hyd002_input",
    "load_str001_input",
    "load_thm001_input",
    "parse_brk001_input",
    "parse_hyd002_input",
    "parse_str001_input",
    "parse_thm001_input",
    "run_all_ctl01_tbd_sizing_cases",
    "run_ctl01_tbd_sizing_case",
    "write_analysis_result",
]

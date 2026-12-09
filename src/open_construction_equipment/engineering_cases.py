# SPDX-License-Identifier: Apache-2.0
"""Deterministic, unreviewed synthetic concept analyses for OCE-CTL-01.

Extends `oce analyze` beyond AN-LC-001A with four unreviewed synthetic concept
calculations:
  - AN-LC-002A: Forward braking and dynamic longitudinal load transfer
  - AN-LC-003A: Cross-slope and single-drive asymmetric traction fault
  - AN-HYD-001A: Hydraulic concept power, force, and thermal screen
  - AN-ELC-001A: 96 V / 30 kWh LFP electrical-thermal screen

Every result remains AGENT_AUTHORED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, and physicalValidationPerformed=false. None of these
calculations is a structural FEA, stability rating, thermal certification,
protection-setting release, or authorization to build or operate hardware.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from .config import ConfigError, _keys, _mapping, _number, _string, load_json
from .engineering import (
    ANALYSIS_ID as LC001_ANALYSIS_ID,
    ANALYSIS_STATUS_ID,
    STANDARD_GRAVITY_MPS2,
    EngineeringValue,
    ValueProvenance,
    _finite,
    _normalized_quantity,
    _product,
    _sum,
    analysis_result_json,
    calculate_static_longitudinal,
    load_analysis_input,
    write_analysis_result,
)

LC002_ANALYSIS_ID = "AN-LC-002A"
LC002_ANALYSIS_TYPE = "DYNAMIC_FORWARD_BRAKING_LOAD_TRANSFER"
LC002_TRACE_IDS = (
    "LC-002",
    "DI-MASS-001",
    "DI-ROC-001",
    "DI-SPD-001",
    "DI-BRK-001",
    "SR-003",
    "SR-006",
    "HZ-002",
    "HZ-005",
    "IF-MEC-001",
    "IF-MEC-002",
    "IF-MEC-003",
    "IF-MEC-004",
    "IF-HV-002",
)
LC002_EXCLUSIONS = (
    "cross-slope lateral load transfer and steering dynamics",
    "suspension pitch compliance and track-ground pressure distribution",
    "brake actuation ramp-up hydraulic or electromagnetic lag",
    "brake pad thermal fade and regenerative power-limit clipping",
    "dynamic impact bounce and attachment slosh or swing",
    "structural strength deflection buckling and fatigue",
    "rated operating capacity and standards braking test compliance",
    "physical validation and operational release",
)
LC002_LIMITATIONS = (
    "Two-dimensional rigid-body longitudinal equilibrium on a rigid planar support line only.",
    "Kinematic stopping distances at the supplied deceleration are reported separately from the adhesion-limited deceleration bound without clamping.",
    "Dynamic support reactions are algebraic resultants; negative rear reaction indicates loss of rear contact in the simplified model, not an operational test verdict.",
    "Inputs are synthetic SI values and unreviewed; results carry no physical-evidence status.",
)

LC003_ANALYSIS_ID = "AN-LC-003A"
LC003_ANALYSIS_TYPE = "CROSS_SLOPE_AND_SINGLE_DRIVE_ASYMMETRIC_TRACTION_FAULT"
LC003_TRACE_IDS = (
    "LC-003",
    "DI-MASS-001",
    "DI-ROC-001",
    "DI-ENV-W001",
    "DI-TRAC-P001",
    "DI-DRV-001",
    "SR-002",
    "SR-004",
    "SR-006",
    "HZ-001",
    "HZ-002",
    "HZ-005",
    "IF-MEC-001",
    "IF-HV-002",
    "IF-SAF-002",
)
LC003_EXCLUSIONS = (
    "skid-steer track-ground scrub resistance",
    "transient yaw inertia roll inertia and coupled multibody steering trajectory",
    "soil shear deformation sinkage grouser slip and uneven terrain contact",
    "traction-inverter fault detection latency and protective contactor timing",
    "structural chassis torsion undercarriage shock and weld fatigue",
    "ROPS FOPS protective structure evaluation and rollover standards",
    "physical validation and operational release",
)
LC003_LIMITATIONS = (
    "Quasi-static rigid-body slope screening paired with a static track-force couple about the vertical axis.",
    "Asymmetric yaw moment uses the explicit track-support half-span lever arm and excludes skid-steer track-ground scrub resistance.",
    "Faulted track force is signed so zero freewheel, positive reduced drive, and negative locked-drag braking are represented explicitly.",
    "Inputs are synthetic SI values and unreviewed; results carry no physical-evidence status.",
)

HYD001_ANALYSIS_ID = "AN-HYD-001A"
HYD001_ANALYSIS_TYPE = "HYDRAULIC_CONCEPT_POWER_FORCE_THERMAL_SCREEN"
HYD001_TRACE_IDS = (
    "LC-004",
    "DI-HYD-P001",
    "DI-HYD-001",
    "DI-HYD-002",
    "DI-HYD-003",
    "DI-THM-001",
    "SR-005",
    "SR-006",
    "SR-014",
    "SR-015",
    "SR-025",
    "HZ-003",
    "HZ-010",
    "HZ-011",
    "HZ-019",
    "IF-HV-003",
    "IF-HYD-001",
    "IF-HYD-002",
    "IF-HYD-003",
    "IF-THM-001",
)
HYD001_EXCLUSIONS = (
    "lift-arm structural FEA pin bearing stress and weld fatigue",
    "cylinder rod buckling seal friction and cushioning end-stop shocks",
    "valve spool metering dynamics load-holding check-valve failure and hose burst rating",
    "suction cavitation NPSH fluid cleanliness and viscosity-temperature variation",
    "released relief pressure settings proof-test pressures and hose specifications (all TBD)",
    "physical validation and operational release",
)
HYD001_LIMITATIONS = (
    "Steady-state concept energy balance and lumped-capacitance oil heat screen only.",
    "Delivered pump flow is defined directly from pump outlet hydraulic power divided by operating pressure so volumetric efficiency is not double-counted.",
    "Electric motor and inverter heat loss is separated from hydraulic oil heat load.",
    "Links LC-004 only as a partial unreviewed hydraulic screen; lift-arm structural FEA is not performed and LC-004 status remains TBD.",
)

ELC001_ANALYSIS_ID = "AN-ELC-001A"
ELC001_ANALYSIS_TYPE = "LFP_PACK_ELECTRICAL_THERMAL_SCREEN"
ELC001_TRACE_IDS = (
    "DI-BAT-V001",
    "DI-BAT-E001",
    "DI-BAT-C001",
    "DI-TRAC-P001",
    "DI-HYD-P001",
    "DI-THM-001",
    "SR-010",
    "SR-011",
    "SR-012",
    "SR-013",
    "SR-025",
    "HZ-007",
    "HZ-008",
    "HZ-009",
    "HZ-019",
    "IF-HV-001",
    "IF-HV-002",
    "IF-HV-003",
    "IF-HV-004",
    "IF-THM-001",
)
ELC001_EXCLUSIONS = (
    "cell-to-cell imbalance state-of-charge OCV curves and temperature-dependent impedance",
    "short-circuit fault current fuse I2t coordination and contactor arc-flash or weld behavior",
    "insulation resistance creepage clearance HVIL timing and dielectric withstand",
    "BMS protection thresholds charger handshake and physical protection settings (all TBD)",
    "thermal runaway propagation venting and fire containment",
    "physical validation and operational release",
)
ELC001_LIMITATIONS = (
    "Lumped constant-resistance Thevenin screen using the lower stable physical quadratic root for constant-power DC load current.",
    "Precharge resistor energy uses the exact finite-fraction RC integral rather than the asymptotic infinite-time limit.",
    "Passive bleed discharge time returns 0.0 s when the safe voltage threshold equals or exceeds initial bus voltage.",
    "All physical protection settings, fuses, contactors, and thermal limits remain TBD; inputs are synthetic SI values and unreviewed.",
)

ANALYSIS_CASE_SPECS: dict[str, dict[str, str]] = {
    "lc001": {
        "analysis_id": LC001_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-lc001.json",
        "default_output_dir": "builds/analysis/lc001",
    },
    "lc002": {
        "analysis_id": LC002_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-lc002.json",
        "default_output_dir": "builds/analysis/lc002",
    },
    "lc003": {
        "analysis_id": LC003_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-lc003.json",
        "default_output_dir": "builds/analysis/lc003",
    },
    "hydraulic": {
        "analysis_id": HYD001_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-hyd001.json",
        "default_output_dir": "builds/analysis/hydraulic",
    },
    "electrical-thermal": {
        "analysis_id": ELC001_ANALYSIS_ID,
        "default_input": "examples/analysis/synthetic-elc001.json",
        "default_output_dir": "builds/analysis/electrical-thermal",
    },
}


@dataclass(frozen=True)
class PointMass2D:
    """Point mass with longitudinal x and vertical z coordinates."""

    mass: EngineeringValue
    cg_x: EngineeringValue
    cg_z: EngineeringValue


@dataclass(frozen=True)
class PointMass3D:
    """Point mass with x, y, and z coordinates."""

    mass: EngineeringValue
    cg_x: EngineeringValue
    cg_y: EngineeringValue
    cg_z: EngineeringValue


@dataclass(frozen=True)
class ForwardBrakingInput:
    """Immutable, strictly validated input for AN-LC-002A."""

    analysis_id: str
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    machine: PointMass2D
    attachment: PointMass2D
    payload: PointMass2D
    rear_support_x: EngineeringValue
    front_support_x: EngineeringValue
    initial_speed_mps: EngineeringValue
    supplied_deceleration_mps2: EngineeringValue
    reaction_time_s: EngineeringValue
    adhesion_coefficient: EngineeringValue
    grade_angle_rad: EngineeringValue


@dataclass(frozen=True)
class CrossSlopeFaultInput:
    """Immutable, strictly validated input for AN-LC-003A."""

    analysis_id: str
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    machine: PointMass3D
    attachment: PointMass3D
    payload: PointMass3D
    rear_support_x: EngineeringValue
    front_support_x: EngineeringValue
    track_support_half_span_y: EngineeringValue
    longitudinal_pitch_rad: EngineeringValue
    cross_slope_roll_rad: EngineeringValue
    lateral_adhesion_coefficient: EngineeringValue
    active_track_force_n: EngineeringValue
    faulted_track_force_n: EngineeringValue


@dataclass(frozen=True)
class HydraulicScreenInput:
    """Immutable, strictly validated input for AN-HYD-001A."""

    analysis_id: str
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    electrical_input_power_w: EngineeringValue
    motor_inverter_efficiency: EngineeringValue
    pump_volumetric_efficiency: EngineeringValue
    pump_mechanical_efficiency: EngineeringValue
    operating_pressure_pa: EngineeringValue
    relief_pressure_pa: EngineeringValue
    circuit_pressure_drop_pa: EngineeringValue
    cylinder_count: EngineeringValue
    bore_diameter_m: EngineeringValue
    rod_diameter_m: EngineeringValue
    stroke_length_m: EngineeringValue
    hydraulic_duty_factor: EngineeringValue
    oil_volume_m3: EngineeringValue
    oil_density_kg_m3: EngineeringValue
    oil_specific_heat_j_kgk: EngineeringValue
    ambient_temperature_c: EngineeringValue
    cooler_rejection_capacity_w: EngineeringValue
    continuous_duration_s: EngineeringValue


@dataclass(frozen=True)
class ElectricalThermalInput:
    """Immutable, strictly validated input for AN-ELC-001A."""

    analysis_id: str
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    open_circuit_voltage_v: EngineeringValue
    nominal_energy_j: EngineeringValue
    internal_resistance_ohm: EngineeringValue
    pack_thermal_mass_j_k: EngineeringValue
    ambient_temperature_c: EngineeringValue
    continuous_load_power_w: EngineeringValue
    peak_load_power_w: EngineeringValue
    continuous_duration_s: EngineeringValue
    bus_capacitance_f: EngineeringValue
    precharge_resistance_ohm: EngineeringValue
    precharge_target_fraction: EngineeringValue
    bleed_resistance_ohm: EngineeringValue
    initial_bus_voltage_v: EngineeringValue
    safe_voltage_threshold_v: EngineeringValue


def _checked_divide(numerator: float, denominator: float, name: str) -> float:
    top = _finite(numerator, f"{name} numerator")
    bottom = _finite(denominator, f"{name} denominator")
    if bottom == 0.0:
        raise ConfigError(f"{name} denominator must be nonzero")
    return _finite(top / bottom, name)


def _provenance_for(value: Any, name: str, allowed_trace_ids: tuple[str, ...]) -> ValueProvenance:
    data = _mapping(value, f"{name}.provenance")
    _keys(data, {"sourceType", "statement", "cadDerived", "ownerSupplied", "traceIds"}, set(), f"{name}.provenance")
    if data["sourceType"] != "SYNTHETIC_AGENT_AUTHORED":
        raise ConfigError(f"{name}.provenance.sourceType must be SYNTHETIC_AGENT_AUTHORED")
    if data["cadDerived"] is not False or data["ownerSupplied"] is not False:
        raise ConfigError(f"{name}.provenance must explicitly deny CAD derivation and owner supply")
    raw_ids = data["traceIds"]
    if not isinstance(raw_ids, list) or not raw_ids:
        raise ConfigError(f"{name}.provenance.traceIds must be a non-empty array")
    trace_ids: list[str] = []
    allowed_set = set(allowed_trace_ids)
    for index, trace_id in enumerate(raw_ids):
        if not isinstance(trace_id, str) or trace_id not in allowed_set:
            raise ConfigError(f"{name}.provenance.traceIds[{index}] is not a recognized analysis trace ID")
        if trace_id in trace_ids:
            raise ConfigError(f"{name}.provenance.traceIds contains duplicate {trace_id}")
        trace_ids.append(trace_id)
    return ValueProvenance(
        "SYNTHETIC_AGENT_AUTHORED",
        _string(data, "statement", f"{name}.provenance"),
        False,
        False,
        tuple(trace_ids),
    )


def _quantity(
    value: Any,
    name: str,
    unit: str,
    allowed_trace_ids: tuple[str, ...],
    *,
    low: float | None = None,
    high: float | None = None,
    strict_low: bool = False,
    strict_high: bool = False,
    integer: bool = False,
) -> EngineeringValue:
    data = _mapping(value, name)
    _keys(data, {"value", "unit", "provenance"}, set(), name)
    raw = data.get("value")
    if integer:
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise ConfigError(f"{name}.value must be an integer")
    number = _number(data, "value", name, low, high, strict_low=strict_low)
    if strict_high and high is not None and number >= high:
        raise ConfigError(f"{name}.value must be < {high}")
    if data["unit"] != unit:
        raise ConfigError(f"{name}.unit must be {unit}; no units conversion is performed")
    return EngineeringValue(number, unit, _provenance_for(data["provenance"], name, allowed_trace_ids))


def _check_envelope(
    data: dict[str, Any],
    *,
    analysis_id: str,
    analysis_type: str,
    coordinate_convention: str,
    expected_trace_ids: tuple[str, ...],
) -> tuple[str, dict[str, Any]]:
    required = {
        "spdxLicenseIdentifier", "schemaVersion", "platform", "analysisId", "analysisType",
        "analysisStatus", "acceptanceStatus", "reviewStatus", "physicalValidationPerformed",
        "syntheticNotice", "unitSystem", "coordinateConvention", "traceIds", "inputs",
    }
    _keys(data, required, set(), "engineering analysis")
    constants = {
        "spdxLicenseIdentifier": "CERN-OHL-S-2.0",
        "schemaVersion": "1.0.0",
        "platform": "OCE-CTL-01",
        "analysisId": analysis_id,
        "analysisType": analysis_type,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "unitSystem": "SI",
        "coordinateConvention": coordinate_convention,
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"engineering analysis.{key} must be {expected}")
    if data["physicalValidationPerformed"] is not False:
        raise ConfigError("engineering analysis.physicalValidationPerformed must be false")
    trace_ids = data["traceIds"]
    if not isinstance(trace_ids, list) or any(not isinstance(item, str) for item in trace_ids):
        raise ConfigError("engineering analysis.traceIds must be an array of strings")
    if tuple(trace_ids) != expected_trace_ids:
        raise ConfigError(
            f"engineering analysis.traceIds must exactly contain the stable {analysis_id} IDs in canonical order"
        )
    synthetic_notice = _string(data, "syntheticNotice", "engineering analysis")
    inputs = _mapping(data["inputs"], "inputs")
    return synthetic_notice, inputs


def _input_sha256(normalized: dict[str, Any]) -> str:
    canonical = json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _point_mass_2d(
    value: Any, name: str, allowed_trace_ids: tuple[str, ...], *, mass_positive: bool = False,
) -> PointMass2D:
    data = _mapping(value, name)
    _keys(data, {"mass_kg", "cgX_m", "cgZ_m"}, set(), name)
    return PointMass2D(
        _quantity(data["mass_kg"], f"{name}.mass_kg", "kg", allowed_trace_ids, low=0.0, strict_low=mass_positive),
        _quantity(data["cgX_m"], f"{name}.cgX_m", "m", allowed_trace_ids),
        _quantity(data["cgZ_m"], f"{name}.cgZ_m", "m", allowed_trace_ids, low=0.0, strict_low=True),
    )


def _normalized_point_mass_2d(point: PointMass2D) -> dict[str, Any]:
    return {
        "mass_kg": _normalized_quantity(point.mass),
        "cgX_m": _normalized_quantity(point.cg_x),
        "cgZ_m": _normalized_quantity(point.cg_z),
    }


def parse_lc002_input(data: dict[str, Any]) -> ForwardBrakingInput:
    """Strictly validate one AN-LC-002A forward braking JSON object."""

    notice, inputs = _check_envelope(
        data,
        analysis_id=LC002_ANALYSIS_ID,
        analysis_type=LC002_ANALYSIS_TYPE,
        coordinate_convention="x_forward_z_up_m_front_x_greater_than_rear_x",
        expected_trace_ids=LC002_TRACE_IDS,
    )
    _keys(inputs, {"machine", "attachment", "payload", "supports", "braking"}, set(), "inputs")
    supports = _mapping(inputs["supports"], "inputs.supports")
    _keys(supports, {"rearX_m", "frontX_m"}, set(), "inputs.supports")
    braking = _mapping(inputs["braking"], "inputs.braking")
    _keys(
        braking,
        {"initialSpeed_mps", "suppliedDeceleration_mps2", "reactionTime_s", "adhesionCoefficient", "gradeAngle_rad"},
        set(),
        "inputs.braking",
    )
    half_pi = math.pi / 2.0
    model = ForwardBrakingInput(
        analysis_id=LC002_ANALYSIS_ID,
        trace_ids=LC002_TRACE_IDS,
        synthetic_notice=notice,
        machine=_point_mass_2d(inputs["machine"], "inputs.machine", LC002_TRACE_IDS, mass_positive=True),
        attachment=_point_mass_2d(inputs["attachment"], "inputs.attachment", LC002_TRACE_IDS),
        payload=_point_mass_2d(inputs["payload"], "inputs.payload", LC002_TRACE_IDS),
        rear_support_x=_quantity(supports["rearX_m"], "inputs.supports.rearX_m", "m", LC002_TRACE_IDS),
        front_support_x=_quantity(supports["frontX_m"], "inputs.supports.frontX_m", "m", LC002_TRACE_IDS),
        initial_speed_mps=_quantity(braking["initialSpeed_mps"], "inputs.braking.initialSpeed_mps", "m/s", LC002_TRACE_IDS, low=0.0),
        supplied_deceleration_mps2=_quantity(
            braking["suppliedDeceleration_mps2"], "inputs.braking.suppliedDeceleration_mps2", "m/s^2",
            LC002_TRACE_IDS, low=0.0, strict_low=True,
        ),
        reaction_time_s=_quantity(braking["reactionTime_s"], "inputs.braking.reactionTime_s", "s", LC002_TRACE_IDS, low=0.0),
        adhesion_coefficient=_quantity(
            braking["adhesionCoefficient"], "inputs.braking.adhesionCoefficient", "1",
            LC002_TRACE_IDS, low=0.0, strict_low=True,
        ),
        grade_angle_rad=_quantity(
            braking["gradeAngle_rad"], "inputs.braking.gradeAngle_rad", "rad",
            LC002_TRACE_IDS, low=-half_pi, high=half_pi, strict_low=True, strict_high=True,
        ),
    )
    if model.front_support_x.value <= model.rear_support_x.value:
        raise ConfigError("inputs.supports.frontX_m.value must be greater than rearX_m.value")
    return model


def load_lc002_input(path: str | Path) -> ForwardBrakingInput:
    return parse_lc002_input(load_json(path))


def normalized_lc002_input(model: ForwardBrakingInput) -> dict[str, Any]:
    return {
        "spdxLicenseIdentifier": "CERN-OHL-S-2.0",
        "schemaVersion": "1.0.0",
        "platform": "OCE-CTL-01",
        "analysisId": model.analysis_id,
        "analysisType": LC002_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "syntheticNotice": model.synthetic_notice,
        "unitSystem": "SI",
        "coordinateConvention": "x_forward_z_up_m_front_x_greater_than_rear_x",
        "traceIds": list(model.trace_ids),
        "inputs": {
            "machine": _normalized_point_mass_2d(model.machine),
            "attachment": _normalized_point_mass_2d(model.attachment),
            "payload": _normalized_point_mass_2d(model.payload),
            "supports": {
                "rearX_m": _normalized_quantity(model.rear_support_x),
                "frontX_m": _normalized_quantity(model.front_support_x),
            },
            "braking": {
                "initialSpeed_mps": _normalized_quantity(model.initial_speed_mps),
                "suppliedDeceleration_mps2": _normalized_quantity(model.supplied_deceleration_mps2),
                "reactionTime_s": _normalized_quantity(model.reaction_time_s),
                "adhesionCoefficient": _normalized_quantity(model.adhesion_coefficient),
                "gradeAngle_rad": _normalized_quantity(model.grade_angle_rad),
            },
        },
    }


def calculate_forward_braking(model: ForwardBrakingInput) -> dict[str, Any]:
    """Calculate unreviewed AN-LC-002A forward braking and dynamic load transfer."""

    points = (model.machine, model.attachment, model.payload)
    masses = tuple(point.mass.value for point in points)
    total_mass = _sum(masses, "total mass")
    if total_mass <= 0.0:
        raise ConfigError("total mass must be positive")
    cg_x = _checked_divide(
        _sum(tuple(_product(p.mass.value, p.cg_x.value, "x mass moment") for p in points), "x mass moment"),
        total_mass, "combined cg x",
    )
    cg_z = _checked_divide(
        _sum(tuple(_product(p.mass.value, p.cg_z.value, "z mass moment") for p in points), "z mass moment"),
        total_mass, "combined cg z",
    )
    rear_x, front_x = model.rear_support_x.value, model.front_support_x.value
    span = _finite(front_x - rear_x, "support span")
    g = STANDARD_GRAVITY_MPS2
    theta = model.grade_angle_rad.value
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    v0 = model.initial_speed_mps.value
    a_sup = model.supplied_deceleration_mps2.value
    t_react = model.reaction_time_s.value
    mu = model.adhesion_coefficient.value

    normal_total = _product(_product(total_mass, g, "weight"), cos_t, "normal total force")
    grade_parallel = _product(_product(total_mass, g, "weight"), sin_t, "grade parallel force")
    static_front_reaction = _checked_divide(
        _sum((
            _product(normal_total, cg_x - rear_x, "static front numerator"),
            -_product(grade_parallel, cg_z, "grade pitch moment"),
        ), "static front moment"),
        span, "static front support reaction",
    )
    static_rear_reaction = _checked_divide(
        _sum((
            _product(normal_total, front_x - cg_x, "static rear numerator"),
            _product(grade_parallel, cg_z, "grade pitch moment"),
        ), "static rear moment"),
        span, "static rear support reaction",
    )

    dynamic_transfer = _checked_divide(
        _product(_product(total_mass, a_sup, "braking inertial force"), cg_z, "braking pitch moment"),
        span, "dynamic normal load transfer",
    )
    dynamic_front_reaction = _sum((static_front_reaction, dynamic_transfer), "dynamic front support reaction")
    dynamic_rear_reaction = _sum((static_rear_reaction, -dynamic_transfer), "dynamic rear support reaction")
    dynamic_front_margin = _product(dynamic_rear_reaction, span, "dynamic front moment margin")

    required_braking_force = _sum(
        (_product(total_mass, a_sup, "inertial force"), -grade_parallel),
        "required ground braking force",
    )
    max_adhesion_force = _product(mu, normal_total, "maximum adhesion braking force")
    adhesion_utilization = _checked_divide(required_braking_force, max_adhesion_force, "adhesion utilization")
    adhesion_decel_bound = _product(g, _sum((_product(mu, cos_t, "mu cos"), sin_t), "adhesion decel factor"), "adhesion deceleration bound")
    adhesion_exceeded = required_braking_force > max_adhesion_force

    reaction_distance = _product(v0, t_react, "reaction travel distance")
    supplied_braking_distance = _checked_divide(_product(v0, v0, "v0 squared"), _product(2.0, a_sup, "2a"), "supplied braking distance")
    supplied_total_distance = _sum((reaction_distance, supplied_braking_distance), "supplied total stopping distance")
    supplied_braking_time = _checked_divide(v0, a_sup, "supplied braking time")
    supplied_total_time = _sum((t_react, supplied_braking_time), "supplied total stopping time")

    adhesion_braking_distance: float | None = None
    adhesion_total_distance: float | None = None
    adhesion_stopping_reason: str | None = None
    if adhesion_decel_bound > 0.0:
        adhesion_braking_distance = _checked_divide(
            _product(v0, v0, "v0 squared"), _product(2.0, adhesion_decel_bound, "2 a_adhesion"),
            "adhesion-limited braking distance",
        )
        adhesion_total_distance = _sum((reaction_distance, adhesion_braking_distance), "adhesion-limited total stopping distance")
    else:
        adhesion_stopping_reason = (
            "Downhill grade exceeds friction angle (adhesion-limited deceleration bound is non-positive); "
            "no finite adhesion-limited stopping distance exists."
        )

    zero_rear_candidate = _product(
        g,
        _sum((_checked_divide(_product(front_x - cg_x, cos_t, "front arm cos"), cg_z, "front arm ratio"), sin_t), "zero rear factor"),
        "zero rear reaction deceleration bound",
    )
    zero_rear_bound: float | None = None
    zero_rear_reason: str | None = None
    if zero_rear_candidate > 0.0:
        zero_rear_bound = zero_rear_candidate
    else:
        zero_rear_reason = (
            "Static rear support reaction is already zero or negative at the supplied CG and grade; "
            "no positive braking deceleration bound exists."
        )

    normalized = normalized_lc002_input(model)
    return {
        "analysisId": model.analysis_id,
        "analysisType": LC002_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "gravity_mps2": g,
            "coordinateConvention": "x_forward_z_up_m_front_x_greater_than_rear_x",
            "gradeSignConvention": "positive_rad_nose_uphill_negative_rad_nose_downhill",
            "kinematicSeparationNote": "Supplied-deceleration kinematics are computed independently from adhesion-limited deceleration bounds without clamping.",
        },
        "results": {
            "totalMass_kg": total_mass,
            "combinedCgX_m": cg_x,
            "combinedCgZ_m": cg_z,
            "supportSpan_m": span,
            "totalNormalForce_N": normal_total,
            "staticSupportReactions_N": {
                "front": static_front_reaction,
                "rear": static_rear_reaction,
            },
            "dynamicLoadTransfer_N": dynamic_transfer,
            "dynamicSupportReactions_N": {
                "front": dynamic_front_reaction,
                "rear": dynamic_rear_reaction,
            },
            "dynamicFrontMomentMargin_Nm": dynamic_front_margin,
            "rearSupportContactRetained": dynamic_rear_reaction >= 0.0,
            "brakingAndAdhesion": {
                "requiredGroundBrakingForce_N": required_braking_force,
                "maxAdhesionBrakingForce_N": max_adhesion_force,
                "adhesionUtilization": adhesion_utilization,
                "adhesionLimitedDecelerationBound_mps2": adhesion_decel_bound,
                "adhesionBoundExceeded": adhesion_exceeded,
            },
            "kinematicsAtSuppliedDeceleration": {
                "suppliedDeceleration_mps2": a_sup,
                "reactionDistance_m": reaction_distance,
                "brakingDistance_m": supplied_braking_distance,
                "totalStoppingDistance_m": supplied_total_distance,
                "brakingTime_s": supplied_braking_time,
                "totalStoppingTime_s": supplied_total_time,
            },
            "kinematicsAtAdhesionBound": {
                "adhesionLimitedDecelerationBound_mps2": adhesion_decel_bound,
                "brakingDistance_m": adhesion_braking_distance,
                "totalStoppingDistance_m": adhesion_total_distance,
                "reason": adhesion_stopping_reason,
            },
            "zeroRearReactionDecelerationBound": {
                "condition": "DYNAMIC_REAR_SUPPORT_REACTION_EQUALS_ZERO",
                "deceleration_mps2": zero_rear_bound,
                "reason": zero_rear_reason,
            },
        },
        "exclusions": list(LC002_EXCLUSIONS),
        "limitations": list(LC002_LIMITATIONS),
    }


def _point_mass_3d(
    value: Any, name: str, allowed_trace_ids: tuple[str, ...], *, mass_positive: bool = False,
) -> PointMass3D:
    data = _mapping(value, name)
    _keys(data, {"mass_kg", "cgX_m", "cgY_m", "cgZ_m"}, set(), name)
    return PointMass3D(
        _quantity(data["mass_kg"], f"{name}.mass_kg", "kg", allowed_trace_ids, low=0.0, strict_low=mass_positive),
        _quantity(data["cgX_m"], f"{name}.cgX_m", "m", allowed_trace_ids),
        _quantity(data["cgY_m"], f"{name}.cgY_m", "m", allowed_trace_ids),
        _quantity(data["cgZ_m"], f"{name}.cgZ_m", "m", allowed_trace_ids, low=0.0, strict_low=True),
    )


def _normalized_point_mass_3d(point: PointMass3D) -> dict[str, Any]:
    return {
        "mass_kg": _normalized_quantity(point.mass),
        "cgX_m": _normalized_quantity(point.cg_x),
        "cgY_m": _normalized_quantity(point.cg_y),
        "cgZ_m": _normalized_quantity(point.cg_z),
    }


def parse_lc003_input(data: dict[str, Any]) -> CrossSlopeFaultInput:
    """Strictly validate one AN-LC-003A cross-slope and traction-fault JSON object."""

    notice, inputs = _check_envelope(
        data,
        analysis_id=LC003_ANALYSIS_ID,
        analysis_type=LC003_ANALYSIS_TYPE,
        coordinate_convention="x_forward_y_left_z_up_m_right_handed",
        expected_trace_ids=LC003_TRACE_IDS,
    )
    _keys(inputs, {"machine", "attachment", "payload", "supports", "slope", "tractionFault"}, set(), "inputs")
    supports = _mapping(inputs["supports"], "inputs.supports")
    _keys(supports, {"rearX_m", "frontX_m", "trackSupportHalfSpanY_m"}, set(), "inputs.supports")
    slope = _mapping(inputs["slope"], "inputs.slope")
    _keys(
        slope,
        {"longitudinalPitchAngle_rad", "crossSlopeRollAngle_rad", "lateralAdhesionCoefficient"},
        set(),
        "inputs.slope",
    )
    fault = _mapping(inputs["tractionFault"], "inputs.tractionFault")
    _keys(fault, {"activeTrackForce_N", "faultedTrackForce_N"}, set(), "inputs.tractionFault")
    half_pi = math.pi / 2.0
    model = CrossSlopeFaultInput(
        analysis_id=LC003_ANALYSIS_ID,
        trace_ids=LC003_TRACE_IDS,
        synthetic_notice=notice,
        machine=_point_mass_3d(inputs["machine"], "inputs.machine", LC003_TRACE_IDS, mass_positive=True),
        attachment=_point_mass_3d(inputs["attachment"], "inputs.attachment", LC003_TRACE_IDS),
        payload=_point_mass_3d(inputs["payload"], "inputs.payload", LC003_TRACE_IDS),
        rear_support_x=_quantity(supports["rearX_m"], "inputs.supports.rearX_m", "m", LC003_TRACE_IDS),
        front_support_x=_quantity(supports["frontX_m"], "inputs.supports.frontX_m", "m", LC003_TRACE_IDS),
        track_support_half_span_y=_quantity(
            supports["trackSupportHalfSpanY_m"], "inputs.supports.trackSupportHalfSpanY_m", "m",
            LC003_TRACE_IDS, low=0.0, strict_low=True,
        ),
        longitudinal_pitch_rad=_quantity(
            slope["longitudinalPitchAngle_rad"], "inputs.slope.longitudinalPitchAngle_rad", "rad",
            LC003_TRACE_IDS, low=-half_pi, high=half_pi, strict_low=True, strict_high=True,
        ),
        cross_slope_roll_rad=_quantity(
            slope["crossSlopeRollAngle_rad"], "inputs.slope.crossSlopeRollAngle_rad", "rad",
            LC003_TRACE_IDS, low=-half_pi, high=half_pi, strict_low=True, strict_high=True,
        ),
        lateral_adhesion_coefficient=_quantity(
            slope["lateralAdhesionCoefficient"], "inputs.slope.lateralAdhesionCoefficient", "1",
            LC003_TRACE_IDS, low=0.0, strict_low=True,
        ),
        active_track_force_n=_quantity(
            fault["activeTrackForce_N"], "inputs.tractionFault.activeTrackForce_N", "N", LC003_TRACE_IDS,
        ),
        faulted_track_force_n=_quantity(
            fault["faultedTrackForce_N"], "inputs.tractionFault.faultedTrackForce_N", "N", LC003_TRACE_IDS,
        ),
    )
    if model.front_support_x.value <= model.rear_support_x.value:
        raise ConfigError("inputs.supports.frontX_m.value must be greater than rearX_m.value")
    return model


def load_lc003_input(path: str | Path) -> CrossSlopeFaultInput:
    return parse_lc003_input(load_json(path))


def normalized_lc003_input(model: CrossSlopeFaultInput) -> dict[str, Any]:
    return {
        "spdxLicenseIdentifier": "CERN-OHL-S-2.0",
        "schemaVersion": "1.0.0",
        "platform": "OCE-CTL-01",
        "analysisId": model.analysis_id,
        "analysisType": LC003_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "syntheticNotice": model.synthetic_notice,
        "unitSystem": "SI",
        "coordinateConvention": "x_forward_y_left_z_up_m_right_handed",
        "traceIds": list(model.trace_ids),
        "inputs": {
            "machine": _normalized_point_mass_3d(model.machine),
            "attachment": _normalized_point_mass_3d(model.attachment),
            "payload": _normalized_point_mass_3d(model.payload),
            "supports": {
                "rearX_m": _normalized_quantity(model.rear_support_x),
                "frontX_m": _normalized_quantity(model.front_support_x),
                "trackSupportHalfSpanY_m": _normalized_quantity(model.track_support_half_span_y),
            },
            "slope": {
                "longitudinalPitchAngle_rad": _normalized_quantity(model.longitudinal_pitch_rad),
                "crossSlopeRollAngle_rad": _normalized_quantity(model.cross_slope_roll_rad),
                "lateralAdhesionCoefficient": _normalized_quantity(model.lateral_adhesion_coefficient),
            },
            "tractionFault": {
                "activeTrackForce_N": _normalized_quantity(model.active_track_force_n),
                "faultedTrackForce_N": _normalized_quantity(model.faulted_track_force_n),
            },
        },
    }


def calculate_cross_slope_fault(model: CrossSlopeFaultInput) -> dict[str, Any]:
    """Calculate unreviewed AN-LC-003A combined slope tip-margin and asymmetric yaw moment."""

    points = (model.machine, model.attachment, model.payload)
    masses = tuple(point.mass.value for point in points)
    total_mass = _sum(masses, "total mass")
    if total_mass <= 0.0:
        raise ConfigError("total mass must be positive")
    cg_x = _checked_divide(
        _sum(tuple(_product(p.mass.value, p.cg_x.value, "x mass moment") for p in points), "x mass moment"),
        total_mass, "combined cg x",
    )
    cg_y = _checked_divide(
        _sum(tuple(_product(p.mass.value, p.cg_y.value, "y mass moment") for p in points), "y mass moment"),
        total_mass, "combined cg y",
    )
    cg_z = _checked_divide(
        _sum(tuple(_product(p.mass.value, p.cg_z.value, "z mass moment") for p in points), "z mass moment"),
        total_mass, "combined cg z",
    )
    rear_x, front_x = model.rear_support_x.value, model.front_support_x.value
    span_x = _finite(front_x - rear_x, "longitudinal support span")
    half_y = model.track_support_half_span_y.value
    span_y = _product(2.0, half_y, "track support span")
    g = STANDARD_GRAVITY_MPS2
    pitch = model.longitudinal_pitch_rad.value
    roll = model.cross_slope_roll_rad.value
    mu_lat = model.lateral_adhesion_coefficient.value

    weight = _product(total_mass, g, "weight")
    cos_p, sin_p = math.cos(pitch), math.sin(pitch)
    cos_r, sin_r = math.cos(roll), math.sin(roll)
    normal_force = _product(weight, _product(cos_p, cos_r, "cos pitch cos roll"), "normal ground force")
    long_gravity_aft = _product(weight, sin_p, "longitudinal slope gravity force")
    lat_gravity_downhill = _product(weight, _product(cos_p, sin_r, "cos pitch sin roll"), "lateral slope gravity force")

    # Project body-frame gravity resultant from (cg_x, cg_y, cg_z) to z = 0 support plane.
    resultant_x = _sum((cg_x, -_checked_divide(_product(cg_z, sin_p, "z sin pitch"), _product(cos_p, cos_r, "cos_p cos_r"), "resultant x shift")), "resultant x")
    resultant_y = _sum((cg_y, -_checked_divide(_product(cg_z, sin_r, "z sin roll"), cos_r, "resultant y shift")), "resultant y")

    front_margin = _product(normal_force, _finite(front_x - resultant_x, "front margin arm"), "front tip moment margin")
    rear_margin = _product(normal_force, _finite(resultant_x - rear_x, "rear margin arm"), "rear tip moment margin")
    left_margin = _product(normal_force, _finite(half_y - resultant_y, "left margin arm"), "left tip moment margin")
    right_margin = _product(normal_force, _finite(half_y + resultant_y, "right margin arm"), "right tip moment margin")

    left_reaction = _checked_divide(_product(normal_force, _finite(half_y + resultant_y, "left load arm"), "left load num"), span_y, "left track reaction")
    right_reaction = _checked_divide(_product(normal_force, _finite(half_y - resultant_y, "right load arm"), "right load num"), span_y, "right track reaction")

    lateral_adhesion_max = _product(mu_lat, normal_force, "max lateral adhesion force")
    lateral_sliding_utilization = _checked_divide(abs(lat_gravity_downhill), lateral_adhesion_max, "lateral sliding utilization")

    downhill_zero_roll_rad: float | None = None
    if half_y + cg_y > 0.0:
        downhill_zero_roll_rad = _finite(math.atan(_checked_divide(half_y + cg_y, cg_z, "downhill roll ratio")), "downhill zero roll angle")
    uphill_zero_roll_rad: float | None = None
    if half_y - cg_y > 0.0:
        uphill_zero_roll_rad = _finite(math.atan(_checked_divide(half_y - cg_y, cg_z, "uphill roll ratio")), "uphill zero roll angle")

    f_active = model.active_track_force_n.value
    f_faulted = model.faulted_track_force_n.value
    net_long_force = _sum((f_active, f_faulted), "net longitudinal traction force")
    force_asymmetry = _sum((f_active, -f_faulted), "track force asymmetry")
    # Active track lies at +half_y (left), faulted track lies at -half_y (right).
    # Yaw moment about +z (positive CCW / left turn): M_z = -y_active * F_active - y_faulted * F_faulted = half_y * (F_faulted - F_active).
    yaw_moment = _product(half_y, _sum((f_faulted, -f_active), "faulted minus active force"), "asymmetric yaw moment")
    yaw_moment_magnitude = _finite(abs(yaw_moment), "asymmetric yaw moment magnitude")
    fault_mode = (
        "LOCKED_DRAG_BRAKING" if f_faulted < 0.0
        else ("FREEWHEEL_ZERO_FORCE" if f_faulted == 0.0 else "REDUCED_OR_POSITIVE_DRIVE")
    )

    within_rect = (rear_x <= resultant_x <= front_x) and (-half_y <= resultant_y <= half_y)
    center_x = _checked_divide(_sum((front_x, rear_x), "support x sum"), 2.0, "support x center")
    norm_x = _checked_divide(_finite(resultant_x - center_x, "dx center"), _checked_divide(span_x, 2.0, "half span x"), "normalized x offset")
    norm_y = _checked_divide(resultant_y, half_y, "normalized y offset")

    normalized = normalized_lc003_input(model)
    return {
        "analysisId": model.analysis_id,
        "analysisType": LC003_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "gravity_mps2": g,
            "coordinateConvention": "x_forward_y_left_z_up_m_right_handed",
            "slopeConvention": "positive_pitch_nose_uphill_positive_roll_left_uphill",
            "trackForceConvention": "active_track_at_plus_half_span_y_faulted_track_at_minus_half_span_y_positive_x_forward_positive_z_yaw_ccw",
            "scrubResistanceIncluded": False,
        },
        "results": {
            "totalMass_kg": total_mass,
            "combinedCg_m": {"x": cg_x, "y": cg_y, "z": cg_z},
            "supportGeometry_m": {
                "longitudinalSpan": span_x,
                "trackSupportHalfSpanY": half_y,
                "trackSupportSpanY": span_y,
            },
            "slopeForces_N": {
                "normalToGround": normal_force,
                "longitudinalAftGravity": long_gravity_aft,
                "lateralDownhillGravity": lat_gravity_downhill,
                "maxLateralAdhesion": lateral_adhesion_max,
                "lateralSlidingUtilization": lateral_sliding_utilization,
            },
            "groundResultant_m": {
                "x": resultant_x,
                "y": resultant_y,
                "normalizedLongitudinalOffset": norm_x,
                "normalizedLateralOffset": norm_y,
                "withinSupportRectangle": within_rect,
            },
            "lateralTrackReactions_N": {
                "leftUphillAtPlusY": left_reaction,
                "rightDownhillAtMinusY": right_reaction,
            },
            "tipMomentMargins_Nm": {
                "front": front_margin,
                "rear": rear_margin,
                "left": left_margin,
                "right": right_margin,
                "minimumLongitudinal": min(front_margin, rear_margin),
                "minimumLateral": min(left_margin, right_margin),
                "minimumCombined": min(front_margin, rear_margin, left_margin, right_margin),
            },
            "staticLateralZeroMarginRollBound_rad": {
                "downhillRightEdge": downhill_zero_roll_rad,
                "uphillLeftEdge": uphill_zero_roll_rad,
            },
            "asymmetricTractionFault": {
                "faultedTrackMode": fault_mode,
                "leverArmY_m": half_y,
                "activeTrackForce_N": f_active,
                "faultedTrackForce_N": f_faulted,
                "netLongitudinalTractionForce_N": net_long_force,
                "trackForceAsymmetry_N": force_asymmetry,
                "asymmetricYawMoment_Nm": yaw_moment,
                "asymmetricYawMomentMagnitude_Nm": yaw_moment_magnitude,
                "scrubResistanceExcluded": True,
            },
        },
        "exclusions": list(LC003_EXCLUSIONS),
        "limitations": list(LC003_LIMITATIONS),
    }


def parse_hydraulic_input(data: dict[str, Any]) -> HydraulicScreenInput:
    """Strictly validate one AN-HYD-001A hydraulic concept screen JSON object."""

    notice, inputs = _check_envelope(
        data,
        analysis_id=HYD001_ANALYSIS_ID,
        analysis_type=HYD001_ANALYSIS_TYPE,
        coordinate_convention="scalar_si_hydraulic_power_force_thermal",
        expected_trace_ids=HYD001_TRACE_IDS,
    )
    _keys(inputs, {"pumpDrive", "liftCylinder", "thermal"}, set(), "inputs")
    pump = _mapping(inputs["pumpDrive"], "inputs.pumpDrive")
    _keys(
        pump,
        {
            "electricalInputPower_W", "motorInverterEfficiency", "pumpVolumetricEfficiency",
            "pumpMechanicalEfficiency", "operatingPressure_Pa", "reliefPressure_Pa", "circuitPressureDrop_Pa",
        },
        set(),
        "inputs.pumpDrive",
    )
    cyl = _mapping(inputs["liftCylinder"], "inputs.liftCylinder")
    _keys(cyl, {"cylinderCount", "boreDiameter_m", "rodDiameter_m", "strokeLength_m"}, set(), "inputs.liftCylinder")
    therm = _mapping(inputs["thermal"], "inputs.thermal")
    _keys(
        therm,
        {
            "hydraulicDutyFactor", "oilVolume_m3", "oilDensity_kg_m3", "oilSpecificHeat_J_kgK",
            "ambientTemperature_C", "coolerRejectionCapacity_W", "continuousDuration_s",
        },
        set(),
        "inputs.thermal",
    )
    model = HydraulicScreenInput(
        analysis_id=HYD001_ANALYSIS_ID,
        trace_ids=HYD001_TRACE_IDS,
        synthetic_notice=notice,
        electrical_input_power_w=_quantity(
            pump["electricalInputPower_W"], "inputs.pumpDrive.electricalInputPower_W", "W",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        motor_inverter_efficiency=_quantity(
            pump["motorInverterEfficiency"], "inputs.pumpDrive.motorInverterEfficiency", "1",
            HYD001_TRACE_IDS, low=0.0, high=1.0, strict_low=True,
        ),
        pump_volumetric_efficiency=_quantity(
            pump["pumpVolumetricEfficiency"], "inputs.pumpDrive.pumpVolumetricEfficiency", "1",
            HYD001_TRACE_IDS, low=0.0, high=1.0, strict_low=True,
        ),
        pump_mechanical_efficiency=_quantity(
            pump["pumpMechanicalEfficiency"], "inputs.pumpDrive.pumpMechanicalEfficiency", "1",
            HYD001_TRACE_IDS, low=0.0, high=1.0, strict_low=True,
        ),
        operating_pressure_pa=_quantity(
            pump["operatingPressure_Pa"], "inputs.pumpDrive.operatingPressure_Pa", "Pa",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        relief_pressure_pa=_quantity(
            pump["reliefPressure_Pa"], "inputs.pumpDrive.reliefPressure_Pa", "Pa",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        circuit_pressure_drop_pa=_quantity(
            pump["circuitPressureDrop_Pa"], "inputs.pumpDrive.circuitPressureDrop_Pa", "Pa",
            HYD001_TRACE_IDS, low=0.0,
        ),
        cylinder_count=_quantity(
            cyl["cylinderCount"], "inputs.liftCylinder.cylinderCount", "1",
            HYD001_TRACE_IDS, low=1.0, integer=True,
        ),
        bore_diameter_m=_quantity(
            cyl["boreDiameter_m"], "inputs.liftCylinder.boreDiameter_m", "m",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        rod_diameter_m=_quantity(
            cyl["rodDiameter_m"], "inputs.liftCylinder.rodDiameter_m", "m",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        stroke_length_m=_quantity(
            cyl["strokeLength_m"], "inputs.liftCylinder.strokeLength_m", "m",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        hydraulic_duty_factor=_quantity(
            therm["hydraulicDutyFactor"], "inputs.thermal.hydraulicDutyFactor", "1",
            HYD001_TRACE_IDS, low=0.0, high=1.0, strict_low=True,
        ),
        oil_volume_m3=_quantity(
            therm["oilVolume_m3"], "inputs.thermal.oilVolume_m3", "m^3",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        oil_density_kg_m3=_quantity(
            therm["oilDensity_kg_m3"], "inputs.thermal.oilDensity_kg_m3", "kg/m^3",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        oil_specific_heat_j_kgk=_quantity(
            therm["oilSpecificHeat_J_kgK"], "inputs.thermal.oilSpecificHeat_J_kgK", "J/(kg*K)",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        ambient_temperature_c=_quantity(
            therm["ambientTemperature_C"], "inputs.thermal.ambientTemperature_C", "degC",
            HYD001_TRACE_IDS, low=-273.15, strict_low=True,
        ),
        cooler_rejection_capacity_w=_quantity(
            therm["coolerRejectionCapacity_W"], "inputs.thermal.coolerRejectionCapacity_W", "W",
            HYD001_TRACE_IDS, low=0.0,
        ),
        continuous_duration_s=_quantity(
            therm["continuousDuration_s"], "inputs.thermal.continuousDuration_s", "s",
            HYD001_TRACE_IDS, low=0.0, strict_low=True,
        ),
    )
    if model.relief_pressure_pa.value < model.operating_pressure_pa.value:
        raise ConfigError("inputs.pumpDrive.reliefPressure_Pa must be >= operatingPressure_Pa")
    if model.circuit_pressure_drop_pa.value >= model.operating_pressure_pa.value:
        raise ConfigError("inputs.pumpDrive.circuitPressureDrop_Pa must be < operatingPressure_Pa")
    if model.rod_diameter_m.value >= model.bore_diameter_m.value:
        raise ConfigError("inputs.liftCylinder.rodDiameter_m must be < boreDiameter_m")
    return model


def load_hydraulic_input(path: str | Path) -> HydraulicScreenInput:
    return parse_hydraulic_input(load_json(path))


def normalized_hydraulic_input(model: HydraulicScreenInput) -> dict[str, Any]:
    cyl_count_dict = _normalized_quantity(model.cylinder_count)
    cyl_count_dict["value"] = int(model.cylinder_count.value)
    return {
        "spdxLicenseIdentifier": "CERN-OHL-S-2.0",
        "schemaVersion": "1.0.0",
        "platform": "OCE-CTL-01",
        "analysisId": model.analysis_id,
        "analysisType": HYD001_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "syntheticNotice": model.synthetic_notice,
        "unitSystem": "SI",
        "coordinateConvention": "scalar_si_hydraulic_power_force_thermal",
        "traceIds": list(model.trace_ids),
        "inputs": {
            "pumpDrive": {
                "electricalInputPower_W": _normalized_quantity(model.electrical_input_power_w),
                "motorInverterEfficiency": _normalized_quantity(model.motor_inverter_efficiency),
                "pumpVolumetricEfficiency": _normalized_quantity(model.pump_volumetric_efficiency),
                "pumpMechanicalEfficiency": _normalized_quantity(model.pump_mechanical_efficiency),
                "operatingPressure_Pa": _normalized_quantity(model.operating_pressure_pa),
                "reliefPressure_Pa": _normalized_quantity(model.relief_pressure_pa),
                "circuitPressureDrop_Pa": _normalized_quantity(model.circuit_pressure_drop_pa),
            },
            "liftCylinder": {
                "cylinderCount": cyl_count_dict,
                "boreDiameter_m": _normalized_quantity(model.bore_diameter_m),
                "rodDiameter_m": _normalized_quantity(model.rod_diameter_m),
                "strokeLength_m": _normalized_quantity(model.stroke_length_m),
            },
            "thermal": {
                "hydraulicDutyFactor": _normalized_quantity(model.hydraulic_duty_factor),
                "oilVolume_m3": _normalized_quantity(model.oil_volume_m3),
                "oilDensity_kg_m3": _normalized_quantity(model.oil_density_kg_m3),
                "oilSpecificHeat_J_kgK": _normalized_quantity(model.oil_specific_heat_j_kgk),
                "ambientTemperature_C": _normalized_quantity(model.ambient_temperature_c),
                "coolerRejectionCapacity_W": _normalized_quantity(model.cooler_rejection_capacity_w),
                "continuousDuration_s": _normalized_quantity(model.continuous_duration_s),
            },
        },
    }


def calculate_hydraulic_screen(model: HydraulicScreenInput) -> dict[str, Any]:
    """Calculate unreviewed AN-HYD-001A pump flow, cylinder envelope, and separated thermal screen."""

    p_elec = model.electrical_input_power_w.value
    eta_m = model.motor_inverter_efficiency.value
    eta_v = model.pump_volumetric_efficiency.value
    eta_mech = model.pump_mechanical_efficiency.value
    p_op = model.operating_pressure_pa.value
    p_rel = model.relief_pressure_pa.value
    dp_ckt = model.circuit_pressure_drop_pa.value

    # Electric motor / inverter stage (heat separated from hydraulic oil).
    p_shaft = _product(p_elec, eta_m, "pump shaft power")
    q_motor = max(0.0, _sum((p_elec, -p_shaft), "electric motor heat loss"))

    # Pump stage: total efficiency = eta_v * eta_mech; delivered flow is P_hyd_outlet / p_op
    # so volumetric efficiency is accounted for exactly once.
    eta_pump_total = _product(eta_v, eta_mech, "total pump efficiency")
    p_hyd_outlet = _product(p_shaft, eta_pump_total, "pump outlet hydraulic power")
    q_delivered = _checked_divide(p_hyd_outlet, p_op, "delivered pump flow")
    q_theoretical = _checked_divide(q_delivered, eta_v, "theoretical zero-slip pump flow")
    q_slip = max(0.0, _sum((q_theoretical, -q_delivered), "internal pump slip flow"))

    q_pump_mech = max(0.0, _product(p_shaft, _sum((1.0, -eta_mech), "1 - eta_mech"), "pump mechanical loss"))
    q_pump_vol = max(0.0, _product(p_op, q_slip, "pump volumetric slip loss"))
    q_pump_total = max(0.0, _sum((p_shaft, -p_hyd_outlet), "pump oil heat loss"))

    # Circuit line/valve drop stage (heat into hydraulic oil).
    p_cyl_op = _sum((p_op, -dp_ckt), "effective cylinder operating pressure")
    p_cyl_useful = _product(p_cyl_op, q_delivered, "useful cylinder hydraulic power")
    q_circuit_oil = max(0.0, _sum((p_hyd_outlet, -p_cyl_useful), "circuit throttling oil heat loss"))
    q_oil_peak = max(0.0, _sum((q_pump_total, q_circuit_oil), "peak hydraulic oil heat load"))
    power_closure_residual = _sum((p_elec, -q_motor, -q_oil_peak, -p_cyl_useful), "hydraulic power closure residual")

    # Concept cylinder force and flow envelopes.
    n_cyl = int(model.cylinder_count.value)
    bore = model.bore_diameter_m.value
    rod = model.rod_diameter_m.value
    stroke = model.stroke_length_m.value
    area_cap_one = _product(math.pi / 4.0, _product(bore, bore, "bore squared"), "single cap area")
    area_rod_one = _product(
        math.pi / 4.0,
        _sum((_product(bore, bore, "bore squared"), -_product(rod, rod, "rod squared")), "bore^2 - rod^2"),
        "single annular rod area",
    )
    area_cap_total = _product(float(n_cyl), area_cap_one, "total cap area")
    area_rod_total = _product(float(n_cyl), area_rod_one, "total rod area")

    force_ext_op = _product(p_cyl_op, area_cap_total, "operating extend force")
    force_ret_op = _product(p_cyl_op, area_rod_total, "operating retract force")
    force_ext_stall = _product(p_rel, area_cap_total, "relief stall extend force")
    force_ret_stall = _product(p_rel, area_rod_total, "relief stall retract force")

    speed_ext = _checked_divide(q_delivered, area_cap_total, "extend speed")
    speed_ret = _checked_divide(q_delivered, area_rod_total, "retract speed")
    time_ext = _checked_divide(stroke, speed_ext, "extend stroke time")
    time_ret = _checked_divide(stroke, speed_ret, "retract stroke time")

    # Separated thermal screen.
    duty = model.hydraulic_duty_factor.value
    q_oil_avg = _product(duty, q_oil_peak, "duty-averaged oil heat load")
    q_motor_avg = _product(duty, q_motor, "duty-averaged electric motor heat loss")
    oil_mass = _product(model.oil_density_kg_m3.value, model.oil_volume_m3.value, "hydraulic oil mass")
    oil_thermal_cap = _product(oil_mass, model.oil_specific_heat_j_kgk.value, "oil thermal capacitance")
    cooler_w = model.cooler_rejection_capacity_w.value
    duration_s = model.continuous_duration_s.value
    net_oil_heat_w = _sum((q_oil_avg, -cooler_w), "net oil heat balance")
    adiabatic_rise_k = _checked_divide(_product(q_oil_avg, duration_s, "adiabatic oil heat energy"), oil_thermal_cap, "adiabatic oil temp rise")
    net_rise_k = _checked_divide(_product(max(0.0, net_oil_heat_w), duration_s, "net oil heat energy"), oil_thermal_cap, "net oil temp rise")
    projected_oil_temp_c = _sum((model.ambient_temperature_c.value, net_rise_k), "projected oil temperature")

    normalized = normalized_hydraulic_input(model)
    return {
        "analysisId": model.analysis_id,
        "analysisType": HYD001_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "deliveredFlowDefinition": "deliveredPumpFlow_m3_s = (electricalInputPower_W * motorInverterEfficiency * pumpVolumetricEfficiency * pumpMechanicalEfficiency) / operatingPressure_Pa; volumetric efficiency is applied once.",
            "heatSeparationNote": "Electric motor/inverter loss is accounted separately from hydraulic oil loss (pump mechanical + pump slip + circuit throttling).",
            "lc004LinkageBoundary": "Partial unreviewed hydraulic stall/power screen only; no lift-arm structural FEA performed; LC-004 status remains TBD.",
        },
        "results": {
            "powerAndFlow": {
                "electricalInputPower_W": p_elec,
                "pumpShaftPower_W": p_shaft,
                "totalPumpEfficiency": eta_pump_total,
                "pumpOutletHydraulicPower_W": p_hyd_outlet,
                "effectiveCylinderPressure_Pa": p_cyl_op,
                "usefulCylinderPower_W": p_cyl_useful,
                "deliveredPumpFlow_m3_s": q_delivered,
                "theoreticalZeroSlipFlow_m3_s": q_theoretical,
                "internalPumpSlipFlow_m3_s": q_slip,
                "powerClosureResidual_W": power_closure_residual,
            },
            "cylinderEnvelope": {
                "cylinderCount": n_cyl,
                "singleCapArea_m2": area_cap_one,
                "singleRodAnnularArea_m2": area_rod_one,
                "totalCapArea_m2": area_cap_total,
                "totalRodAnnularArea_m2": area_rod_total,
                "operatingExtendForce_N": force_ext_op,
                "operatingRetractForce_N": force_ret_op,
                "reliefStallExtendForce_N": force_ext_stall,
                "reliefStallRetractForce_N": force_ret_stall,
                "extendSpeed_mps": speed_ext,
                "retractSpeed_mps": speed_ret,
                "extendStrokeTime_s": time_ext,
                "retractStrokeTime_s": time_ret,
            },
            "thermalSeparation": {
                "electricMotorHeatLossPeak_W": q_motor,
                "electricMotorHeatLossDutyAveraged_W": q_motor_avg,
                "pumpMechanicalOilHeatLoss_W": q_pump_mech,
                "pumpVolumetricSlipOilHeatLoss_W": q_pump_vol,
                "circuitThrottlingOilHeatLoss_W": q_circuit_oil,
                "hydraulicOilHeatLoadPeak_W": q_oil_peak,
                "hydraulicOilHeatLoadDutyAveraged_W": q_oil_avg,
                "reliefStallOilHeatLoad_W": p_shaft,
                "oilMass_kg": oil_mass,
                "oilThermalCapacitance_J_K": oil_thermal_cap,
                "coolerRejectionCapacity_W": cooler_w,
                "netOilHeatBalance_W": net_oil_heat_w,
                "coolerCapacityMeetsModeledDutyOilHeat": q_oil_avg <= cooler_w,
                "adiabaticOilTemperatureRise_K": adiabatic_rise_k,
                "netOilTemperatureRise_K": net_rise_k,
                "projectedOilTemperature_C": projected_oil_temp_c,
            },
        },
        "exclusions": list(HYD001_EXCLUSIONS),
        "limitations": list(HYD001_LIMITATIONS),
    }


def parse_electrical_thermal_input(data: dict[str, Any]) -> ElectricalThermalInput:
    """Strictly validate one AN-ELC-001A 96 V / 30 kWh LFP electrical-thermal JSON object."""

    notice, inputs = _check_envelope(
        data,
        analysis_id=ELC001_ANALYSIS_ID,
        analysis_type=ELC001_ANALYSIS_TYPE,
        coordinate_convention="scalar_si_electrical_thermal_rc_network",
        expected_trace_ids=ELC001_TRACE_IDS,
    )
    _keys(inputs, {"pack", "load", "prechargeAndBleed"}, set(), "inputs")
    pack = _mapping(inputs["pack"], "inputs.pack")
    _keys(
        pack,
        {"openCircuitVoltage_V", "nominalEnergy_J", "internalResistance_Ohm", "packThermalMass_J_K", "ambientTemperature_C"},
        set(),
        "inputs.pack",
    )
    load = _mapping(inputs["load"], "inputs.load")
    _keys(load, {"continuousLoadPower_W", "peakLoadPower_W", "continuousDuration_s"}, set(), "inputs.load")
    pb = _mapping(inputs["prechargeAndBleed"], "inputs.prechargeAndBleed")
    _keys(
        pb,
        {
            "busCapacitance_F", "prechargeResistance_Ohm", "prechargeTargetFraction",
            "bleedResistance_Ohm", "initialBusVoltage_V", "safeVoltageThreshold_V",
        },
        set(),
        "inputs.prechargeAndBleed",
    )
    model = ElectricalThermalInput(
        analysis_id=ELC001_ANALYSIS_ID,
        trace_ids=ELC001_TRACE_IDS,
        synthetic_notice=notice,
        open_circuit_voltage_v=_quantity(
            pack["openCircuitVoltage_V"], "inputs.pack.openCircuitVoltage_V", "V",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        nominal_energy_j=_quantity(
            pack["nominalEnergy_J"], "inputs.pack.nominalEnergy_J", "J",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        internal_resistance_ohm=_quantity(
            pack["internalResistance_Ohm"], "inputs.pack.internalResistance_Ohm", "Ohm",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        pack_thermal_mass_j_k=_quantity(
            pack["packThermalMass_J_K"], "inputs.pack.packThermalMass_J_K", "J/K",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        ambient_temperature_c=_quantity(
            pack["ambientTemperature_C"], "inputs.pack.ambientTemperature_C", "degC",
            ELC001_TRACE_IDS, low=-273.15, strict_low=True,
        ),
        continuous_load_power_w=_quantity(
            load["continuousLoadPower_W"], "inputs.load.continuousLoadPower_W", "W",
            ELC001_TRACE_IDS, low=0.0,
        ),
        peak_load_power_w=_quantity(
            load["peakLoadPower_W"], "inputs.load.peakLoadPower_W", "W",
            ELC001_TRACE_IDS, low=0.0,
        ),
        continuous_duration_s=_quantity(
            load["continuousDuration_s"], "inputs.load.continuousDuration_s", "s",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        bus_capacitance_f=_quantity(
            pb["busCapacitance_F"], "inputs.prechargeAndBleed.busCapacitance_F", "F",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        precharge_resistance_ohm=_quantity(
            pb["prechargeResistance_Ohm"], "inputs.prechargeAndBleed.prechargeResistance_Ohm", "Ohm",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        precharge_target_fraction=_quantity(
            pb["prechargeTargetFraction"], "inputs.prechargeAndBleed.prechargeTargetFraction", "1",
            ELC001_TRACE_IDS, low=0.0, high=1.0, strict_low=True, strict_high=True,
        ),
        bleed_resistance_ohm=_quantity(
            pb["bleedResistance_Ohm"], "inputs.prechargeAndBleed.bleedResistance_Ohm", "Ohm",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        initial_bus_voltage_v=_quantity(
            pb["initialBusVoltage_V"], "inputs.prechargeAndBleed.initialBusVoltage_V", "V",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
        safe_voltage_threshold_v=_quantity(
            pb["safeVoltageThreshold_V"], "inputs.prechargeAndBleed.safeVoltageThreshold_V", "V",
            ELC001_TRACE_IDS, low=0.0, strict_low=True,
        ),
    )
    if model.peak_load_power_w.value < model.continuous_load_power_w.value:
        raise ConfigError("inputs.load.peakLoadPower_W must be >= continuousLoadPower_W")
    return model


def load_electrical_thermal_input(path: str | Path) -> ElectricalThermalInput:
    return parse_electrical_thermal_input(load_json(path))


def normalized_electrical_thermal_input(model: ElectricalThermalInput) -> dict[str, Any]:
    return {
        "spdxLicenseIdentifier": "CERN-OHL-S-2.0",
        "schemaVersion": "1.0.0",
        "platform": "OCE-CTL-01",
        "analysisId": model.analysis_id,
        "analysisType": ELC001_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "syntheticNotice": model.synthetic_notice,
        "unitSystem": "SI",
        "coordinateConvention": "scalar_si_electrical_thermal_rc_network",
        "traceIds": list(model.trace_ids),
        "inputs": {
            "pack": {
                "openCircuitVoltage_V": _normalized_quantity(model.open_circuit_voltage_v),
                "nominalEnergy_J": _normalized_quantity(model.nominal_energy_j),
                "internalResistance_Ohm": _normalized_quantity(model.internal_resistance_ohm),
                "packThermalMass_J_K": _normalized_quantity(model.pack_thermal_mass_j_k),
                "ambientTemperature_C": _normalized_quantity(model.ambient_temperature_c),
            },
            "load": {
                "continuousLoadPower_W": _normalized_quantity(model.continuous_load_power_w),
                "peakLoadPower_W": _normalized_quantity(model.peak_load_power_w),
                "continuousDuration_s": _normalized_quantity(model.continuous_duration_s),
            },
            "prechargeAndBleed": {
                "busCapacitance_F": _normalized_quantity(model.bus_capacitance_f),
                "prechargeResistance_Ohm": _normalized_quantity(model.precharge_resistance_ohm),
                "prechargeTargetFraction": _normalized_quantity(model.precharge_target_fraction),
                "bleedResistance_Ohm": _normalized_quantity(model.bleed_resistance_ohm),
                "initialBusVoltage_V": _normalized_quantity(model.initial_bus_voltage_v),
                "safeVoltageThreshold_V": _normalized_quantity(model.safe_voltage_threshold_v),
            },
        },
    }


def _solve_pack_load_point(
    v_oc: float, r_int: float, nominal_energy_j: float, power_w: float, label: str,
) -> dict[str, Any]:
    """Select the lower stable physical quadratic root for constant-power load current."""

    v_oc_sq = _product(v_oc, v_oc, f"{label} V_oc squared")
    four_r_p = _product(_product(4.0, r_int, "4 R_int"), power_w, f"{label} 4 R P")
    discriminant = _sum((v_oc_sq, -four_r_p), f"{label} quadratic discriminant")
    if discriminant < 0.0:
        max_power = _checked_divide(v_oc_sq, _product(4.0, r_int, "4 R_int"), "max power transfer")
        raise ConfigError(
            f"{label} load power {power_w} W exceeds maximum resistive power transfer limit {max_power:.6f} W"
        )
    sqrt_disc = math.sqrt(discriminant)
    # Numerically stable Citardauq form of the lower physical root (V_oc - sqrt(disc)) / (2 R_int):
    # I = 2 P / (V_oc + sqrt(disc)). Exact 0.0 at P = 0 and avoids cancellation at low load.
    # Clamp 1-ULP floating-point overshoot at the exact maximum-power boundary (disc == 0).
    max_lower_current_a = _checked_divide(v_oc, _product(2.0, r_int, "2 R_int"), f"{label} max lower-root current")
    current_a = min(
        max_lower_current_a,
        _checked_divide(_product(2.0, power_w, f"{label} 2P"), _sum((v_oc, sqrt_disc), f"{label} denom"), f"{label} current"),
    )
    half_v_oc = _product(0.5, v_oc, f"{label} half V_oc")
    voltage_drop_v = min(half_v_oc, _product(current_a, r_int, f"{label} resistive voltage drop"))
    terminal_v = max(half_v_oc, _sum((v_oc, -voltage_drop_v), f"{label} terminal voltage"))
    voltage_drop_fraction = min(0.5, _checked_divide(voltage_drop_v, v_oc, f"{label} voltage drop fraction"))
    joule_heat_w = _product(_product(current_a, current_a, f"{label} I squared"), r_int, f"{label} I2R heat")
    c_rate = _checked_divide(_product(_product(3600.0, current_a, "3600 I"), v_oc, "3600 I V_oc"), nominal_energy_j, f"{label} C-rate")
    efficiency = (
        min(1.0, max(0.5, _checked_divide(terminal_v, v_oc, f"{label} electrical efficiency")))
        if power_w > 0.0
        else 1.0
    )
    return {
        "loadPower_W": power_w,
        "packCurrent_A": current_a,
        "terminalVoltage_V": terminal_v,
        "resistiveVoltageDrop_V": voltage_drop_v,
        "voltageDropFraction": voltage_drop_fraction,
        "jouleHeat_W": joule_heat_w,
        "cRate_per_h": c_rate,
        "dischargeElectricalEfficiency": efficiency,
    }


def calculate_electrical_thermal_screen(model: ElectricalThermalInput) -> dict[str, Any]:
    """Calculate unreviewed AN-ELC-001A pack current, I2R heat, exact precharge energy, and bleed time."""

    v_oc = model.open_circuit_voltage_v.value
    e_nom_j = model.nominal_energy_j.value
    r_int = model.internal_resistance_ohm.value
    c_th = model.pack_thermal_mass_j_k.value
    t_amb = model.ambient_temperature_c.value
    p_cont = model.continuous_load_power_w.value
    p_peak = model.peak_load_power_w.value
    t_cont = model.continuous_duration_s.value

    max_power_w = _checked_divide(_product(v_oc, v_oc, "V_oc squared"), _product(4.0, r_int, "4 R_int"), "maximum transferable power")
    nominal_capacity_c = _checked_divide(e_nom_j, v_oc, "nominal charge capacity C")
    nominal_capacity_ah = _checked_divide(nominal_capacity_c, 3600.0, "nominal capacity Ah")

    cont = _solve_pack_load_point(v_oc, r_int, e_nom_j, p_cont, "continuous")
    peak = _solve_pack_load_point(v_oc, r_int, e_nom_j, p_peak, "peak")

    cont_joule_energy_j = _product(cont["jouleHeat_W"], t_cont, "continuous Joule heat energy")
    adiabatic_temp_rise_k = _checked_divide(cont_joule_energy_j, c_th, "adiabatic pack temperature rise")
    adiabatic_final_temp_c = _sum((t_amb, adiabatic_temp_rise_k), "adiabatic final pack temperature")
    chemical_power_cont_w = _sum((p_cont, cont["jouleHeat_W"]), "continuous chemical pack power")
    chemical_energy_drawn_j = _product(chemical_power_cont_w, t_cont, "continuous chemical energy drawn")
    nominal_energy_fraction_drawn = _checked_divide(chemical_energy_drawn_j, e_nom_j, "nominal energy fraction drawn")

    # Exact finite-fraction RC precharge screen (0 < f < 1).
    c_bus = model.bus_capacitance_f.value
    r_pre = model.precharge_resistance_ohm.value
    f_pre = model.precharge_target_fraction.value
    tau_pre = _product(r_pre, c_bus, "precharge time constant")
    precharge_time_s = _product(-tau_pre, math.log(1.0 - f_pre), "precharge duration")
    half_c_v2 = _product(0.5, _product(c_bus, _product(v_oc, v_oc, "V_oc squared"), "C V^2"), "0.5 C V^2")
    exact_resistor_factor = _product(f_pre, _sum((2.0, -f_pre), "2 - f"), "f(2 - f)")
    precharge_resistor_energy_j = _product(half_c_v2, exact_resistor_factor, "exact finite-fraction precharge resistor energy")
    precharge_capacitor_energy_j = _product(half_c_v2, _product(f_pre, f_pre, "f squared"), "precharge capacitor stored energy")
    precharge_source_energy_j = _product(_product(c_bus, _product(v_oc, v_oc, "V_oc squared"), "C V^2"), f_pre, "precharge source energy")
    precharge_energy_closure_j = _sum(
        (precharge_source_energy_j, -precharge_resistor_energy_j, -precharge_capacitor_energy_j),
        "precharge energy closure residual",
    )
    precharge_peak_current_a = _checked_divide(v_oc, r_pre, "precharge peak inrush current")
    precharge_peak_power_w = _checked_divide(_product(v_oc, v_oc, "V_oc squared"), r_pre, "precharge peak resistor power")

    # Passive bleed discharge screen with explicit V_safe >= V_init guard.
    r_bleed = model.bleed_resistance_ohm.value
    v_init = model.initial_bus_voltage_v.value
    v_safe = model.safe_voltage_threshold_v.value
    tau_bleed = _product(r_bleed, c_bus, "bleed time constant")
    already_safe = v_safe >= v_init
    if already_safe:
        bleed_time_s = 0.0
        bleed_energy_j = 0.0
    else:
        bleed_time_s = _product(tau_bleed, math.log(_checked_divide(v_init, v_safe, "bleed voltage ratio")), "bleed discharge time")
        bleed_energy_j = _product(
            0.5,
            _product(c_bus, _sum((_product(v_init, v_init, "V_init squared"), -_product(v_safe, v_safe, "V_safe squared")), "V_init^2 - V_safe^2"), "C dV^2"),
            "bleed resistor energy",
        )
    bleed_initial_current_a = _checked_divide(v_init, r_bleed, "initial bleed current")
    bleed_initial_power_w = _checked_divide(_product(v_init, v_init, "V_init squared"), r_bleed, "initial bleed power")

    normalized = normalized_electrical_thermal_input(model)
    return {
        "analysisId": model.analysis_id,
        "analysisType": ELC001_ANALYSIS_TYPE,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "currentRootConvention": "lower_stable_physical_quadratic_root_I_equals_2P_over_Voc_plus_sqrt_Voc2_minus_4RP",
            "prechargeEnergyFormula": "exact_finite_fraction_E_R_equals_0.5_C_Voc2_f_times_2_minus_f",
            "bleedThresholdGuard": "returns_0.0_s_when_safeVoltageThreshold_V_gte_initialBusVoltage_V",
            "physicalProtectionSettingsStatus": "TBD",
        },
        "results": {
            "packBaseline": {
                "nominalCapacity_C": nominal_capacity_c,
                "nominalCapacity_Ah": nominal_capacity_ah,
                "maximumResistivePowerTransfer_W": max_power_w,
            },
            "continuousLoad": cont,
            "peakLoad": peak,
            "continuousThermalScreen": {
                "duration_s": t_cont,
                "jouleHeatEnergy_J": cont_joule_energy_j,
                "adiabaticTemperatureRise_K": adiabatic_temp_rise_k,
                "adiabaticFinalTemperature_C": adiabatic_final_temp_c,
                "chemicalEnergyDrawn_J": chemical_energy_drawn_j,
                "nominalEnergyFractionDrawn": nominal_energy_fraction_drawn,
            },
            "precharge": {
                "timeConstant_s": tau_pre,
                "targetVoltage_V": _product(f_pre, v_oc, "precharge target voltage"),
                "prechargeTime_s": precharge_time_s,
                "exactResistorEnergy_J": precharge_resistor_energy_j,
                "capacitorStoredEnergy_J": precharge_capacitor_energy_j,
                "sourceDeliveredEnergy_J": precharge_source_energy_j,
                "energyClosureResidual_J": precharge_energy_closure_j,
                "peakInrushCurrent_A": precharge_peak_current_a,
                "peakResistorPower_W": precharge_peak_power_w,
            },
            "bleedDischarge": {
                "timeConstant_s": tau_bleed,
                "alreadyAtOrBelowThreshold": already_safe,
                "dischargeTime_s": bleed_time_s,
                "resistorEnergyDissipated_J": bleed_energy_j,
                "initialBleedCurrent_A": bleed_initial_current_a,
                "initialBleedPower_W": bleed_initial_power_w,
            },
            "protectionSettingsStatus": "TBD",
        },
        "exclusions": list(ELC001_EXCLUSIONS),
        "limitations": list(ELC001_LIMITATIONS),
    }


def run_analysis_case(case: str, input_path: str | Path) -> dict[str, Any]:
    """Load and compute one strict OCE-CTL-01 analysis case, failing closed on mismatch."""

    if case == "lc001":
        return calculate_static_longitudinal(load_analysis_input(input_path))
    if case == "lc002":
        return calculate_forward_braking(load_lc002_input(input_path))
    if case == "lc003":
        return calculate_cross_slope_fault(load_lc003_input(input_path))
    if case == "hydraulic":
        return calculate_hydraulic_screen(load_hydraulic_input(input_path))
    if case == "electrical-thermal":
        return calculate_electrical_thermal_screen(load_electrical_thermal_input(input_path))
    raise ConfigError(f"unsupported analysis case: {case}")


__all__ = [
    "ANALYSIS_CASE_SPECS",
    "CrossSlopeFaultInput",
    "ELC001_ANALYSIS_ID",
    "ELC001_ANALYSIS_TYPE",
    "ELC001_EXCLUSIONS",
    "ELC001_LIMITATIONS",
    "ELC001_TRACE_IDS",
    "ElectricalThermalInput",
    "ForwardBrakingInput",
    "HYD001_ANALYSIS_ID",
    "HYD001_ANALYSIS_TYPE",
    "HYD001_EXCLUSIONS",
    "HYD001_LIMITATIONS",
    "HYD001_TRACE_IDS",
    "HydraulicScreenInput",
    "LC002_ANALYSIS_ID",
    "LC002_ANALYSIS_TYPE",
    "LC002_EXCLUSIONS",
    "LC002_LIMITATIONS",
    "LC002_TRACE_IDS",
    "LC003_ANALYSIS_ID",
    "LC003_ANALYSIS_TYPE",
    "LC003_EXCLUSIONS",
    "LC003_LIMITATIONS",
    "LC003_TRACE_IDS",
    "PointMass2D",
    "PointMass3D",
    "analysis_result_json",
    "calculate_cross_slope_fault",
    "calculate_electrical_thermal_screen",
    "calculate_forward_braking",
    "calculate_hydraulic_screen",
    "load_electrical_thermal_input",
    "load_hydraulic_input",
    "load_lc002_input",
    "load_lc003_input",
    "normalized_electrical_thermal_input",
    "normalized_hydraulic_input",
    "normalized_lc002_input",
    "normalized_lc003_input",
    "parse_electrical_thermal_input",
    "parse_hydraulic_input",
    "parse_lc002_input",
    "parse_lc003_input",
    "run_analysis_case",
    "write_analysis_result",
]

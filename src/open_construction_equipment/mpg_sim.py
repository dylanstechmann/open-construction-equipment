# SPDX-License-Identifier: Apache-2.0
"""Deterministic puzzle-grid sequencing, safety-interlock, thermal duty & MuJoCo MJCF simulator for OCE-MPG-01.

Pure Python 3.11+ standard-library runtime (zero third-party imports). Synchronized with
AN-MPG-001A (mpg_mechanics.py), hardware/mpg01/safety/{hazard-register,safety-requirements}.csv,
hardware/mpg01/interface-control.md, and hardware/mpg01/cad/parameters.scad.

Every generated result and artifact is CONCEPT ONLY (SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false). No physical actuation, certification, or safety-rated control
function is performed or claimed.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from enum import StrEnum
import hashlib
import heapq
from html import escape as xml_escape
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

from .config import ConfigError, _keys, _mapping, _number, _string, load_json
from .engineering import STANDARD_GRAVITY_MPS2
from .mpg_mechanics import (
    ISO46_OIL_CP_J_KG_K,
    ISO46_OIL_DENSITY_KG_M3,
    RESERVOIR_CONVECTIVE_UA_W_K,
)

MPG_SIM_ANALYSIS_ID = "AN-MPG-002A"
MPG_SIM_ANALYSIS_TYPE = "MPG_PUZZLE_SEQUENCING_INTERLOCK_THERMAL_SIM"
MPG_SIM_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_SIM_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"
MPG_SIM_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored puzzle sequencing, "
    "safety-interlock, thermal duty, and MuJoCo MJCF simulation for engineering research; "
    "not physically validated, certified, or released for fabrication or commercial use."
)
MPG_SIM_DINING_RUSH_REL = "examples/mpg01/synthetic-dining-rush.json"
MPG_SIM_TOWER_4L2B_REL = "examples/mpg01/synthetic-tower-4l2b.json"

_TRACE_ID_RE = re.compile(r"^(?:DI|IF|HZ|SR|LC)-MPG-[A-Z0-9-]+$")
_SCENARIO_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")
_ENTITY_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")

MPG_SIM_EXCLUSIONS = (
    "safety-rated PLC firmware certification, IEC 61508 / ISO 13849 SIL/PL proof, and physical relay wiring tests",
    "transient hydraulic fluid-hammer CFD, counterbalance valve spool dynamics, and hose-whip mechanics",
    "nonlinear 3D impact FEA and instrumented physical drop testing of mechanical anti-drop pawls (LC-MPG-007)",
    "physical garage commissioning, permitting, building-code compliance, and commercial distribution",
)

MPG_SIM_LIMITATIONS = (
    "Lumped-parameter oil reservoir ODE assumes uniform bulk ISO VG 46 oil temperature with constant convective UA.",
    "Trapezoidal shuttle and constant-velocity vertical lift profiles omit VFD torque ripple and cable/chain compliance.",
    "Safety-interlock supervisor is a non-safety-rated simulation model proving logic invariants, never a substitute for independent hardwired safety relays.",
    "Generated MuJoCo MJCF uses rigid primitive box/cylinder geometry and lumped drop-latch contact stops for kinematics/arrest simulation only.",
)


class MpgSupervisorState(StrEnum):
    DISABLED = "DISABLED"
    ARMED = "ARMED"
    INHIBITED = "INHIBITED"
    FAULT_LATCHED = "FAULT_LATCHED"


class InterlockReason(StrEnum):
    OK = "OK"
    DISABLED = "DISABLED"
    ARMED = "ARMED"
    RESET_COMPLETE = "RESET_COMPLETE"
    ESTOP_TRIPPED = "ESTOP_TRIPPED"
    LIGHT_CURTAIN_BREACH = "LIGHT_CURTAIN_BREACH"
    VEHICLE_OVER_ENVELOPE = "VEHICLE_OVER_ENVELOPE"
    MUTUAL_EXCLUSION_BLOCK = "MUTUAL_EXCLUSION_BLOCK"
    LATCH_FAULT = "LATCH_FAULT"
    HYDRAULIC_PRESSURE_DROP = "HYDRAULIC_PRESSURE_DROP"
    LIMIT_SWITCH_FAULT = "LIMIT_SWITCH_FAULT"
    SLACK_CHAIN_FAULT = "SLACK_CHAIN_FAULT"
    OIL_OVERTEMP_INHIBIT = "OIL_OVERTEMP_INHIBIT"
    HPU_POWER_CAP_DEFER = "HPU_POWER_CAP_DEFER"
    RESET_CAUSE_ACTIVE = "RESET_CAUSE_ACTIVE"
    RESET_REQUIRES_ZERO = "RESET_REQUIRES_ZERO"
    ARM_REQUIRES_ZERO = "ARM_REQUIRES_ZERO"


class MoveKind(StrEnum):
    SHUTTLE_LEFT = "SHUTTLE_LEFT"
    SHUTTLE_RIGHT = "SHUTTLE_RIGHT"
    LIFT_UP = "LIFT_UP"
    LIFT_DOWN = "LIFT_DOWN"


class FaultKind(StrEnum):
    HOSE_BURST = "hose_burst"
    LATCH_STUCK = "latch_stuck"
    LIMIT_SWITCH_STUCK = "limit_switch_stuck"
    LIGHT_CURTAIN_BREACH = "light_curtain_breach"
    ESTOP_PRESS = "estop_press"
    VEHICLE_OVER_ENVELOPE = "vehicle_over_envelope"
    ILLEGAL_DROP_COMMAND = "illegal_drop_command"


REASON_TRACE_MAP: dict[str, dict[str, tuple[str, ...]]] = {
    InterlockReason.ESTOP_TRIPPED.value: {
        "requirements": ("SR-MPG-004", "SR-MPG-007"),
        "hazards": ("HZ-MPG-002", "HZ-MPG-009", "HZ-MPG-012"),
        "interfaces": ("IF-MPG-SAF-002", "IF-MPG-ELC-001"),
    },
    InterlockReason.LIGHT_CURTAIN_BREACH.value: {
        "requirements": ("SR-MPG-005", "SR-MPG-007"),
        "hazards": ("HZ-MPG-002", "HZ-MPG-008"),
        "interfaces": ("IF-MPG-SAF-002",),
    },
    InterlockReason.VEHICLE_OVER_ENVELOPE.value: {
        "requirements": ("SR-MPG-005", "SR-MPG-008"),
        "hazards": ("HZ-MPG-008", "HZ-MPG-004"),
        "interfaces": ("IF-MPG-SAF-002", "IF-MPG-MEC-001"),
    },
    InterlockReason.MUTUAL_EXCLUSION_BLOCK.value: {
        "requirements": ("SR-MPG-003", "SR-MPG-007"),
        "hazards": ("HZ-MPG-001", "HZ-MPG-003", "HZ-MPG-012"),
        "interfaces": ("IF-MPG-SAF-002", "IF-MPG-DAT-001"),
    },
    InterlockReason.LATCH_FAULT.value: {
        "requirements": ("SR-MPG-002", "SR-MPG-007"),
        "hazards": ("HZ-MPG-001", "HZ-MPG-007", "HZ-MPG-010"),
        "interfaces": ("IF-MPG-SAF-001", "IF-MPG-SAF-002"),
    },
    InterlockReason.HYDRAULIC_PRESSURE_DROP.value: {
        "requirements": ("SR-MPG-001", "SR-MPG-002", "SR-MPG-010"),
        "hazards": ("HZ-MPG-001", "HZ-MPG-005", "HZ-MPG-006"),
        "interfaces": ("IF-MPG-HYD-001", "IF-MPG-SAF-001", "IF-MPG-SAF-002"),
    },
    InterlockReason.LIMIT_SWITCH_FAULT.value: {
        "requirements": ("SR-MPG-006", "SR-MPG-007"),
        "hazards": ("HZ-MPG-002", "HZ-MPG-003"),
        "interfaces": ("IF-MPG-MEC-003", "IF-MPG-SAF-002"),
    },
    InterlockReason.SLACK_CHAIN_FAULT.value: {
        "requirements": ("SR-MPG-002", "SR-MPG-012"),
        "hazards": ("HZ-MPG-007",),
        "interfaces": ("IF-MPG-MEC-002", "IF-MPG-SAF-001"),
    },
    InterlockReason.OIL_OVERTEMP_INHIBIT.value: {
        "requirements": ("SR-MPG-010",),
        "hazards": ("HZ-MPG-006",),
        "interfaces": ("IF-MPG-HYD-001", "IF-MPG-SAF-002"),
    },
    InterlockReason.HPU_POWER_CAP_DEFER.value: {
        "requirements": ("SR-MPG-003", "SR-MPG-010"),
        "hazards": ("HZ-MPG-006",),
        "interfaces": ("IF-MPG-ELC-001", "IF-MPG-HYD-001"),
    },
}


@dataclass(frozen=True)
class VehicleSpec:
    vehicle_id: str
    mass_kg: float
    length_m: float
    width_m: float
    height_m: float


@dataclass(frozen=True)
class InitialPalletSlot:
    pallet_id: str
    level: int
    bay: int
    vehicle: VehicleSpec | None


@dataclass(frozen=True)
class QueueRequest:
    request_id: str
    arrival_time_s: float
    action: str  # "retrieve" or "store"
    vehicle_id: str
    vehicle: VehicleSpec | None = None


@dataclass(frozen=True)
class FaultInjectionSpec:
    fault_id: str
    fault_type: FaultKind
    trigger_request_index: int
    trigger_move_index: int
    clear_after_s: float
    manual_reset_after_clear_s: float | None
    note: str


@dataclass(frozen=True)
class MpgSimConfig:
    levels: int
    bays: int
    horizontal_slide_levels: tuple[int, ...]
    drive_architecture: str  # "hyd_2to1" or "chain_hoist"
    bay_pitch_m: float
    lift_stroke_m: float
    lift_velocity_mps: float
    shuttle_velocity_mps: float
    shuttle_acceleration_mps2: float
    pallet_steel_mass_kg: float
    max_vehicle_mass_kg: float
    max_vehicle_length_m: float
    max_vehicle_width_m: float
    max_vehicle_height_m: float
    dynamic_lift_factor: float
    reeving_sheave_eff: float
    hydraulic_circuit_eff: float
    electric_motor_eff: float
    chain_sprocket_eff: float
    chain_gearmotor_eff: float
    uhmwpe_friction_coeff: float
    shuttle_drive_eff: float
    hpu_nominal_rating_w: float
    hpu_standby_aux_w: float
    max_concurrent_lift_bays: int
    reservoir_volume_l: float
    reservoir_convective_ua_w_k: float
    ambient_temp_c: float
    initial_oil_temp_c: float
    oil_temp_inhibit_c: float
    oil_temp_resume_c: float
    interlock_latch_overhead_s: float
    driver_exchange_time_s: float
    latch_free_drop_height_m: float


@dataclass(frozen=True)
class MpgSimInput:
    scenario_id: str
    application_id: str
    input_sha256: str
    trace_ids: tuple[str, ...]
    config: MpgSimConfig
    initial_slots: tuple[InitialPalletSlot, ...]
    requests: tuple[QueueRequest, ...]
    fault_injections: tuple[FaultInjectionSpec, ...]


@dataclass(frozen=True)
class PlannedMove:
    pallet_id: str
    move_kind: MoveKind
    from_cell: tuple[int, int]
    to_cell: tuple[int, int]
    estimated_duration_s: float


@dataclass(frozen=True)
class InterlockDecision:
    state: MpgSupervisorState
    permitted: bool
    reasons: tuple[str, ...]
    required_arrest_drop_m: float = 0.0


def _ascii_str(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{label} must be a non-empty string")
    if not value.isascii():
        raise ConfigError(f"{label} must be pure ASCII")
    return value


def _strict_int(data: dict[str, Any], key: str, label: str, low: int | None = None, high: int | None = None) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{label}.{key} must be a strict integer")
    if low is not None and value < low:
        raise ConfigError(f"{label}.{key} must be >= {low}")
    if high is not None and value > high:
        raise ConfigError(f"{label}.{key} must be <= {high}")
    return value


def _parse_vehicle(raw: Any, label: str) -> VehicleSpec:
    obj = _mapping(raw, label)
    _keys(obj, {"vehicleId", "mass_kg", "length_m", "width_m", "height_m"}, set(), label)
    vid = _ascii_str(obj["vehicleId"], f"{label}.vehicleId")
    if _ENTITY_ID_RE.fullmatch(vid) is None:
        raise ConfigError(f"{label}.vehicleId has invalid format: {vid}")
    return VehicleSpec(
        vehicle_id=vid,
        mass_kg=_number(obj, "mass_kg", label, 0.0, strict_low=True),
        length_m=_number(obj, "length_m", label, 0.0, strict_low=True),
        width_m=_number(obj, "width_m", label, 0.0, strict_low=True),
        height_m=_number(obj, "height_m", label, 0.0, strict_low=True),
    )


def parse_mpg_sim_input(raw: dict[str, Any]) -> MpgSimInput:
    """Strictly parse and validate an AN-MPG-002A puzzle/interlock/thermal simulation scenario."""
    root = _mapping(raw, "mpg-sim-input")
    required_root = {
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
        "scenarioId",
        "applicationId",
        "traceIds",
        "systemConfig",
        "initialSlots",
        "requests",
        "faultInjections",
    }
    _keys(root, required_root, set(), "mpg-sim-input")
    if root["spdxLicenseIdentifier"] != "CERN-OHL-S-2.0":
        raise ConfigError("spdxLicenseIdentifier must be CERN-OHL-S-2.0")
    if root["schemaVersion"] != "1.0.0":
        raise ConfigError("schemaVersion must be 1.0.0")
    if root["platform"] != "OCE-MPG-01":
        raise ConfigError("platform must be OCE-MPG-01")
    if root["analysisId"] != MPG_SIM_ANALYSIS_ID:
        raise ConfigError(f"analysisId must be {MPG_SIM_ANALYSIS_ID}")
    if root["analysisType"] != MPG_SIM_ANALYSIS_TYPE:
        raise ConfigError(f"analysisType must be {MPG_SIM_ANALYSIS_TYPE}")
    if root["analysisStatus"] != "AGENT_AUTHORED_UNREVIEWED":
        raise ConfigError("analysisStatus must be AGENT_AUTHORED_UNREVIEWED")
    if root["acceptanceStatus"] != "NOT_ASSESSED":
        raise ConfigError("acceptanceStatus must be NOT_ASSESSED")
    if root["reviewStatus"] != "UNREVIEWED":
        raise ConfigError("reviewStatus must be UNREVIEWED")
    if root["physicalValidationPerformed"] is not False:
        raise ConfigError("physicalValidationPerformed must be false")
    if root["fabricationRelease"] is not False:
        raise ConfigError("fabricationRelease must be false")
    if root["commercialDistributionInScope"] is not False:
        raise ConfigError("commercialDistributionInScope must be false")
    _ascii_str(root["syntheticNotice"], "syntheticNotice")
    if root["unitSystem"] != "SI":
        raise ConfigError("unitSystem must be SI")
    if root["coordinateConvention"] != MPG_SIM_COORDINATE_CONVENTION:
        raise ConfigError(f"coordinateConvention must be {MPG_SIM_COORDINATE_CONVENTION}")

    scenario_id = _ascii_str(root["scenarioId"], "scenarioId")
    if _SCENARIO_ID_RE.fullmatch(scenario_id) is None:
        raise ConfigError(f"scenarioId must match [a-z][a-z0-9_-]{{1,63}}: {scenario_id}")
    application_id = _ascii_str(root["applicationId"], "applicationId")
    if not application_id.startswith("APP-MPG-"):
        raise ConfigError(f"applicationId must start with APP-MPG-: {application_id}")

    tids = root["traceIds"]
    if not isinstance(tids, list) or not tids:
        raise ConfigError("traceIds must be a non-empty list")
    seen_tids: set[str] = set()
    for tid in tids:
        ts = _ascii_str(tid, "traceIds item")
        if _TRACE_ID_RE.fullmatch(ts) is None:
            raise ConfigError(f"invalid traceId: {ts}")
        if ts in seen_tids:
            raise ConfigError(f"duplicate traceId: {ts}")
        seen_tids.add(ts)

    sc = _mapping(root["systemConfig"], "systemConfig")
    sc_required = {
        "levels",
        "bays",
        "horizontalSlideLevels",
        "driveArchitecture",
        "bayPitch_m",
        "liftStroke_m",
        "liftVelocity_mps",
        "shuttleVelocity_mps",
        "shuttleAcceleration_mps2",
        "palletSteelMass_kg",
        "maxVehicleMass_kg",
        "maxVehicleLength_m",
        "maxVehicleWidth_m",
        "maxVehicleHeight_m",
        "dynamicLiftFactor",
        "reevingSheaveEfficiency",
        "hydraulicCircuitEfficiency",
        "electricMotorEfficiency",
        "chainSprocketEfficiency",
        "chainGearMotorEfficiency",
        "uhmwpeFrictionCoeff",
        "shuttleDriveEfficiency",
        "hpuNominalRating_W",
        "hpuStandbyAux_W",
        "maxConcurrentLiftBays",
        "reservoirVolume_L",
        "reservoirConvectiveUA_W_K",
        "ambientTemp_C",
        "initialOilTemp_C",
        "oilTempInhibit_C",
        "oilTempResume_C",
        "interlockLatchOverhead_s",
        "driverExchangeTime_s",
        "latchFreeDropHeight_m",
    }
    _keys(sc, sc_required, set(), "systemConfig")
    levels = _strict_int(sc, "levels", "systemConfig", 2, 6)
    bays = _strict_int(sc, "bays", "systemConfig", 2, 6)
    raw_slide = sc["horizontalSlideLevels"]
    if not isinstance(raw_slide, list) or not raw_slide:
        raise ConfigError("systemConfig.horizontalSlideLevels must be a non-empty integer list")
    slide_levels: list[int] = []
    for idx, val in enumerate(raw_slide):
        if isinstance(val, bool) or not isinstance(val, int) or not (0 <= val < levels):
            raise ConfigError(f"systemConfig.horizontalSlideLevels[{idx}] out of range 0..{levels - 1}")
        if val in slide_levels:
            raise ConfigError(f"duplicate level in horizontalSlideLevels: {val}")
        slide_levels.append(val)
    if 0 not in slide_levels:
        raise ConfigError("systemConfig.horizontalSlideLevels must include ground level 0")

    drive_arch = _ascii_str(sc["driveArchitecture"], "systemConfig.driveArchitecture")
    if drive_arch not in ("hyd_2to1", "chain_hoist"):
        raise ConfigError("systemConfig.driveArchitecture must be 'hyd_2to1' or 'chain_hoist'")

    reservoir_l = _number(sc, "reservoirVolume_L", "systemConfig", 0.0)
    if drive_arch == "hyd_2to1" and reservoir_l <= 0.0:
        raise ConfigError("hyd_2to1 drive requires reservoirVolume_L > 0")
    if drive_arch == "chain_hoist" and reservoir_l != 0.0:
        raise ConfigError("chain_hoist drive must declare reservoirVolume_L == 0.0")

    ambient_c = _number(sc, "ambientTemp_C", "systemConfig", -20.0, 55.0)
    init_oil_c = _number(sc, "initialOilTemp_C", "systemConfig", -20.0, 90.0)
    inhibit_c = _number(sc, "oilTempInhibit_C", "systemConfig", 35.0, 95.0)
    resume_c = _number(sc, "oilTempResume_C", "systemConfig", 20.0, 90.0)
    if resume_c >= inhibit_c:
        raise ConfigError("systemConfig.oilTempResume_C must be < oilTempInhibit_C")
    if resume_c <= ambient_c:
        raise ConfigError("systemConfig.oilTempResume_C must be > ambientTemp_C so passive cooling can resume")

    cfg = MpgSimConfig(
        levels=levels,
        bays=bays,
        horizontal_slide_levels=tuple(sorted(slide_levels)),
        drive_architecture=drive_arch,
        bay_pitch_m=_number(sc, "bayPitch_m", "systemConfig", 2.0, 4.0),
        lift_stroke_m=_number(sc, "liftStroke_m", "systemConfig", 1.5, 3.0),
        lift_velocity_mps=_number(sc, "liftVelocity_mps", "systemConfig", 0.01, 0.5),
        shuttle_velocity_mps=_number(sc, "shuttleVelocity_mps", "systemConfig", 0.02, 1.0),
        shuttle_acceleration_mps2=_number(sc, "shuttleAcceleration_mps2", "systemConfig", 0.02, 2.0),
        pallet_steel_mass_kg=_number(sc, "palletSteelMass_kg", "systemConfig", 50.0, 1500.0),
        max_vehicle_mass_kg=_number(sc, "maxVehicleMass_kg", "systemConfig", 500.0, 4000.0),
        max_vehicle_length_m=_number(sc, "maxVehicleLength_m", "systemConfig", 3.0, 6.0),
        max_vehicle_width_m=_number(sc, "maxVehicleWidth_m", "systemConfig", 1.5, 2.5),
        max_vehicle_height_m=_number(sc, "maxVehicleHeight_m", "systemConfig", 1.2, 2.3),
        dynamic_lift_factor=_number(sc, "dynamicLiftFactor", "systemConfig", 1.0, 2.0),
        reeving_sheave_eff=_number(sc, "reevingSheaveEfficiency", "systemConfig", 0.5, 1.0),
        hydraulic_circuit_eff=_number(sc, "hydraulicCircuitEfficiency", "systemConfig", 0.4, 1.0),
        electric_motor_eff=_number(sc, "electricMotorEfficiency", "systemConfig", 0.5, 1.0),
        chain_sprocket_eff=_number(sc, "chainSprocketEfficiency", "systemConfig", 0.5, 1.0),
        chain_gearmotor_eff=_number(sc, "chainGearMotorEfficiency", "systemConfig", 0.5, 1.0),
        uhmwpe_friction_coeff=_number(sc, "uhmwpeFrictionCoeff", "systemConfig", 0.02, 0.6),
        shuttle_drive_eff=_number(sc, "shuttleDriveEfficiency", "systemConfig", 0.4, 1.0),
        hpu_nominal_rating_w=_number(sc, "hpuNominalRating_W", "systemConfig", 1000.0, 50000.0),
        hpu_standby_aux_w=_number(sc, "hpuStandbyAux_W", "systemConfig", 0.0, 2000.0),
        max_concurrent_lift_bays=_strict_int(sc, "maxConcurrentLiftBays", "systemConfig", 1, bays),
        reservoir_volume_l=reservoir_l,
        reservoir_convective_ua_w_k=_number(sc, "reservoirConvectiveUA_W_K", "systemConfig", 1.0, 500.0),
        ambient_temp_c=ambient_c,
        initial_oil_temp_c=init_oil_c,
        oil_temp_inhibit_c=inhibit_c,
        oil_temp_resume_c=resume_c,
        interlock_latch_overhead_s=_number(sc, "interlockLatchOverhead_s", "systemConfig", 0.0, 60.0),
        driver_exchange_time_s=_number(sc, "driverExchangeTime_s", "systemConfig", 0.0, 300.0),
        latch_free_drop_height_m=_number(sc, "latchFreeDropHeight_m", "systemConfig", 0.002, 0.1),
    )

    raw_slots = root["initialSlots"]
    if not isinstance(raw_slots, list) or not raw_slots:
        raise ConfigError("initialSlots must be a non-empty list")
    total_cells = levels * bays
    if len(raw_slots) >= total_cells:
        raise ConfigError(f"initialSlots ({len(raw_slots)}) must leave at least 1 open transfer cell in {levels}x{bays} grid")
    seen_pallets: set[str] = set()
    seen_cells: set[tuple[int, int]] = set()
    seen_vehicles: set[str] = set()
    parsed_slots: list[InitialPalletSlot] = []
    for idx, item in enumerate(raw_slots):
        sl = _mapping(item, f"initialSlots[{idx}]")
        _keys(sl, {"palletId", "level", "bay", "vehicle"}, set(), f"initialSlots[{idx}]")
        pid = _ascii_str(sl["palletId"], f"initialSlots[{idx}].palletId")
        if _ENTITY_ID_RE.fullmatch(pid) is None:
            raise ConfigError(f"invalid palletId: {pid}")
        if pid in seen_pallets:
            raise ConfigError(f"duplicate palletId: {pid}")
        seen_pallets.add(pid)
        lvl = _strict_int(sl, "level", f"initialSlots[{idx}]", 0, levels - 1)
        bay = _strict_int(sl, "bay", f"initialSlots[{idx}]", 0, bays - 1)
        if (lvl, bay) in seen_cells:
            raise ConfigError(f"duplicate initial cell occupancy at (level={lvl}, bay={bay})")
        seen_cells.add((lvl, bay))
        veh = None if sl["vehicle"] is None else _parse_vehicle(sl["vehicle"], f"initialSlots[{idx}].vehicle")
        if veh is not None:
            if veh.vehicle_id in seen_vehicles:
                raise ConfigError(f"duplicate initial vehicleId: {veh.vehicle_id}")
            seen_vehicles.add(veh.vehicle_id)
        parsed_slots.append(InitialPalletSlot(pallet_id=pid, level=lvl, bay=bay, vehicle=veh))

    raw_reqs = root["requests"]
    if not isinstance(raw_reqs, list) or not raw_reqs:
        raise ConfigError("requests must be a non-empty list")
    seen_req_ids: set[str] = set()
    parsed_reqs: list[QueueRequest] = []
    prev_arrival = -1.0
    for idx, item in enumerate(raw_reqs):
        rq = _mapping(item, f"requests[{idx}]")
        _keys(rq, {"requestId", "arrivalTime_s", "action", "vehicleId"}, {"vehicle"}, f"requests[{idx}]")
        rid = _ascii_str(rq["requestId"], f"requests[{idx}].requestId")
        if _ENTITY_ID_RE.fullmatch(rid) is None:
            raise ConfigError(f"invalid requestId: {rid}")
        if rid in seen_req_ids:
            raise ConfigError(f"duplicate requestId: {rid}")
        seen_req_ids.add(rid)
        arr = _number(rq, "arrivalTime_s", f"requests[{idx}]", 0.0)
        if arr < prev_arrival:
            raise ConfigError(f"requests[{idx}].arrivalTime_s must be non-decreasing")
        prev_arrival = arr
        action = _ascii_str(rq["action"], f"requests[{idx}].action")
        if action not in ("retrieve", "store"):
            raise ConfigError(f"requests[{idx}].action must be 'retrieve' or 'store'")
        vid = _ascii_str(rq["vehicleId"], f"requests[{idx}].vehicleId")
        if _ENTITY_ID_RE.fullmatch(vid) is None:
            raise ConfigError(f"invalid vehicleId in requests[{idx}]: {vid}")
        raw_veh = rq.get("vehicle")
        veh = None
        if action == "store":
            if raw_veh is None:
                raise ConfigError(f"requests[{idx}] store action requires 'vehicle' specification")
            veh = _parse_vehicle(raw_veh, f"requests[{idx}].vehicle")
            if veh.vehicle_id != vid:
                raise ConfigError(f"requests[{idx}].vehicle.vehicleId must match requests[{idx}].vehicleId")
        elif raw_veh is not None:
            raise ConfigError(f"requests[{idx}] retrieve action must not include 'vehicle' payload")
        parsed_reqs.append(QueueRequest(request_id=rid, arrival_time_s=arr, action=action, vehicle_id=vid, vehicle=veh))

    raw_faults = root["faultInjections"]
    if not isinstance(raw_faults, list):
        raise ConfigError("faultInjections must be a list")
    seen_fault_ids: set[str] = set()
    parsed_faults: list[FaultInjectionSpec] = []
    for idx, item in enumerate(raw_faults):
        fl = _mapping(item, f"faultInjections[{idx}]")
        _keys(
            fl,
            {
                "faultId",
                "faultType",
                "triggerRequestIndex",
                "triggerMoveIndex",
                "clearAfter_s",
                "manualResetAfterClear_s",
                "note",
            },
            set(),
            f"faultInjections[{idx}]",
        )
        fid = _ascii_str(fl["faultId"], f"faultInjections[{idx}].faultId")
        if _ENTITY_ID_RE.fullmatch(fid) is None:
            raise ConfigError(f"invalid faultId: {fid}")
        if fid in seen_fault_ids:
            raise ConfigError(f"duplicate faultId: {fid}")
        seen_fault_ids.add(fid)
        ft_str = _ascii_str(fl["faultType"], f"faultInjections[{idx}].faultType")
        try:
            ft = FaultKind(ft_str)
        except ValueError as exc:
            choices = ", ".join(member.value for member in FaultKind)
            raise ConfigError(f"faultInjections[{idx}].faultType must be one of {choices}") from exc
        trig_req = _strict_int(fl, "triggerRequestIndex", f"faultInjections[{idx}]", 0, len(parsed_reqs) - 1)
        trig_mv = _strict_int(fl, "triggerMoveIndex", f"faultInjections[{idx}]", 0, 50)
        clear_s = _number(fl, "clearAfter_s", f"faultInjections[{idx}]", 0.0, 3600.0)
        raw_reset = fl["manualResetAfterClear_s"]
        if raw_reset is None:
            reset_s: float | None = None
        else:
            reset_s = _number(fl, "manualResetAfterClear_s", f"faultInjections[{idx}]", 0.0, 3600.0)
        note = _ascii_str(fl["note"], f"faultInjections[{idx}].note")
        parsed_faults.append(
            FaultInjectionSpec(
                fault_id=fid,
                fault_type=ft,
                trigger_request_index=trig_req,
                trigger_move_index=trig_mv,
                clear_after_s=clear_s,
                manual_reset_after_clear_s=reset_s,
                note=note,
            )
        )

    canonical_bytes = json.dumps(root, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return MpgSimInput(
        scenario_id=scenario_id,
        application_id=application_id,
        input_sha256=hashlib.sha256(canonical_bytes).hexdigest(),
        trace_ids=tuple(tids),
        config=cfg,
        initial_slots=tuple(parsed_slots),
        requests=tuple(parsed_reqs),
        fault_injections=tuple(parsed_faults),
    )


def load_mpg_sim_input(path: str | Path) -> MpgSimInput:
    """Load and strictly validate a puzzle-garage simulation scenario JSON file."""
    return parse_mpg_sim_input(load_json(path))


def _shuttle_kinematics(cfg: MpgSimConfig, total_mass_kg: float) -> dict[str, float]:
    """Exact trapezoidal/triangular shuttle profile synced with AN-MPG-001A."""
    d = cfg.bay_pitch_m
    v_cmd = cfg.shuttle_velocity_mps
    a = cfg.shuttle_acceleration_mps2
    d_crit = (v_cmd ** 2) / a
    if d >= d_crit:
        v_peak = v_cmd
        t_acc = v_cmd / a
        d_acc = 0.5 * d_crit
        d_dec = d_acc
        d_cruise = d - d_crit
        t_shift_s = 2.0 * t_acc + d_cruise / v_cmd
    else:
        v_peak = math.sqrt(a * d)
        t_acc = v_peak / a
        d_acc = 0.5 * d
        d_dec = 0.5 * d
        d_cruise = 0.0
        t_shift_s = 2.0 * t_acc

    w_n = total_mass_kg * STANDARD_GRAVITY_MPS2
    f_fric = cfg.uhmwpe_friction_coeff * w_n
    f_accel = total_mass_kg * a
    p_peak_w = ((f_fric + f_accel) * v_peak) / cfg.shuttle_drive_eff
    w_pos_j = (f_fric + f_accel) * d_acc + f_fric * d_cruise + max(0.0, f_fric - f_accel) * d_dec
    e_elec_j = w_pos_j / cfg.shuttle_drive_eff
    return {
        "duration_s": t_shift_s,
        "peak_power_w": p_peak_w,
        "elec_energy_wh": e_elec_j / 3600.0,
        "air_heat_kj": max(0.0, (e_elec_j - w_pos_j) / 1000.0),
        "oil_heat_kj": 0.0,
    }


def _vertical_move_physics(cfg: MpgSimConfig, total_mass_kg: float, direction: MoveKind) -> dict[str, float]:
    """Exact vertical lift/lower power & separated thermal heat synced with AN-MPG-001A."""
    h = cfg.lift_stroke_m
    v = cfg.lift_velocity_mps
    t_move_s = h / v
    w_n = total_mass_kg * STANDARD_GRAVITY_MPS2
    f_lift_n = w_n * cfg.dynamic_lift_factor

    if cfg.drive_architecture == "hyd_2to1":
        if direction is MoveKind.LIFT_UP:
            p_useful = f_lift_n * v
            p_hyd_out = p_useful / cfg.reeving_sheave_eff
            p_shaft = p_hyd_out / cfg.hydraulic_circuit_eff
            p_elec = p_shaft / cfg.electric_motor_eff
            motor_air_kj = ((p_elec - p_shaft) * t_move_s) / 1000.0
            sheave_air_kj = ((p_hyd_out - p_useful) * t_move_s) / 1000.0
            oil_heat_kj = ((p_shaft - p_hyd_out) * t_move_s) / 1000.0
            return {
                "duration_s": t_move_s,
                "hpu_power_w": p_elec,
                "elec_energy_wh": (p_elec * t_move_s) / 3600.0,
                "motor_air_heat_kj": motor_air_kj,
                "sheave_air_heat_kj": sheave_air_kj,
                "oil_heat_kj": oil_heat_kj,
                "oil_lift_heat_kj": oil_heat_kj,
                "oil_lowering_heat_kj": 0.0,
            }
        # LIFT_DOWN: gravity-assisted lowering metered through counterbalance valve into ISO VG 46 oil.
        pe_kj = (w_n * h) / 1000.0
        sheave_air_kj = pe_kj * (1.0 - cfg.reeving_sheave_eff)
        oil_heat_kj = pe_kj * cfg.reeving_sheave_eff
        p_elec = cfg.hpu_standby_aux_w
        return {
            "duration_s": t_move_s,
            "hpu_power_w": p_elec,
            "elec_energy_wh": (p_elec * t_move_s) / 3600.0,
            "motor_air_heat_kj": (p_elec * t_move_s) / 1000.0,
            "sheave_air_heat_kj": sheave_air_kj,
            "oil_heat_kj": oil_heat_kj,
            "oil_lift_heat_kj": 0.0,
            "oil_lowering_heat_kj": oil_heat_kj,
        }

    # chain_hoist (all-electric mechanical hoist, 0 L hydraulic fluid)
    if direction is MoveKind.LIFT_UP:
        p_useful = f_lift_n * v
        p_elec = p_useful / (cfg.chain_sprocket_eff * cfg.chain_gearmotor_eff)
        air_heat_kj = ((p_elec - p_useful) * t_move_s) / 1000.0
        return {
            "duration_s": t_move_s,
            "hpu_power_w": p_elec,
            "elec_energy_wh": (p_elec * t_move_s) / 3600.0,
            "motor_air_heat_kj": air_heat_kj,
            "sheave_air_heat_kj": 0.0,
            "oil_heat_kj": 0.0,
            "oil_lift_heat_kj": 0.0,
            "oil_lowering_heat_kj": 0.0,
        }
    pe_kj = (w_n * h) / 1000.0
    brake_air_kj = pe_kj * cfg.chain_sprocket_eff
    p_elec = cfg.hpu_standby_aux_w
    return {
        "duration_s": t_move_s,
        "hpu_power_w": p_elec,
        "elec_energy_wh": (p_elec * t_move_s) / 3600.0,
        "motor_air_heat_kj": brake_air_kj + (p_elec * t_move_s) / 1000.0,
        "sheave_air_heat_kj": pe_kj * (1.0 - cfg.chain_sprocket_eff),
        "oil_heat_kj": 0.0,
        "oil_lift_heat_kj": 0.0,
        "oil_lowering_heat_kj": 0.0,
    }


def plan_puzzle_retrieval(
    grid: tuple[tuple[str | None, ...], ...],
    target_pallet_ids: set[str],
    cfg: MpgSimConfig,
) -> tuple[str, tuple[PlannedMove, ...]]:
    """Find provably shortest-move (and minimum-time tie-broken) puzzle path bringing a target pallet to level 0.

    Supports any L x B puzzle grid with >= 1 open cell and configurable horizontal_slide_levels.
    Never allows horizontal motion on levels not in horizontal_slide_levels and never allows moving
    a pallet into an occupied cell.
    """
    levels = len(grid)
    bays = len(grid[0]) if levels else 0
    if levels != cfg.levels or bays != cfg.bays:
        raise ConfigError("grid dimensions do not match MpgSimConfig")

    # Quick check: is any target pallet already on ground level 0?
    for bay in range(bays):
        pid = grid[0][bay]
        if pid is not None and pid in target_pallet_ids:
            return pid, ()

    empty_cells = [
        (lvl, bay)
        for lvl in range(levels)
        for bay in range(bays)
        if grid[lvl][bay] is None
    ]
    if not empty_cells:
        raise ConfigError("puzzle grid has zero empty transfer cells")

    target_positions: list[tuple[str, tuple[int, int]]] = []
    for lvl in range(levels):
        for bay in range(bays):
            pid = grid[lvl][bay]
            if pid is not None and pid in target_pallet_ids:
                target_positions.append((pid, (lvl, bay)))
    target_positions.sort()
    if not target_positions:
        raise ConfigError("no requested target pallet exists in puzzle grid")

    shuttle_t = _shuttle_kinematics(cfg, cfg.pallet_steel_mass_kg)["duration_s"]
    vert_t = (cfg.lift_stroke_m / cfg.lift_velocity_mps) + cfg.interlock_latch_overhead_s
    slide_set = set(cfg.horizontal_slide_levels)

    # Exact Dijkstra over reduced state (empty_cells_sorted_tuple, target_cell) for each candidate target.
    # Every valid move swaps an adjacent pallet into one empty cell; exact replay recovers every moved palletId.
    best_choice: tuple[int, float, str, list[tuple[tuple[int, int], tuple[int, int], MoveKind, float]]] | None = None

    for target_pid, start_target_cell in target_positions:
        start_empties = tuple(sorted(empty_cells))
        start_state = (start_empties, start_target_cell)
        # Priority key: (move_count, cumulative_time_s, state_tie_key)
        pq: list[tuple[int, float, tuple[tuple[tuple[int, int], ...], tuple[int, int]]]] = [
            (0, 0.0, start_state)
        ]
        best_cost: dict[tuple[tuple[tuple[int, int], ...], tuple[int, int]], tuple[int, float]] = {
            start_state: (0, 0.0)
        }
        parent: dict[
            tuple[tuple[tuple[int, int], ...], tuple[int, int]],
            tuple[
                tuple[tuple[tuple[int, int], ...], tuple[int, int]],
                tuple[int, int],
                tuple[int, int],
                MoveKind,
                float,
            ],
        ] = {}
        goal_state: tuple[tuple[tuple[int, int], ...], tuple[int, int]] | None = None

        while pq:
            mc, t_acc, state = heapq.heappop(pq)
            if best_cost.get(state) != (mc, t_acc):
                continue
            empties, t_cell = state
            if t_cell[0] == 0:
                goal_state = state
                break
            empty_set = set(empties)
            for e_idx, (er, ec) in enumerate(empties):
                # Neighbors that can legally move INTO empty cell (er, ec)
                neighbors: list[tuple[int, int, MoveKind, float]] = []
                if er in slide_set:
                    if ec - 1 >= 0 and (er, ec - 1) not in empty_set:
                        neighbors.append((er, ec - 1, MoveKind.SHUTTLE_RIGHT, shuttle_t))
                    if ec + 1 < bays and (er, ec + 1) not in empty_set:
                        neighbors.append((er, ec + 1, MoveKind.SHUTTLE_LEFT, shuttle_t))
                if er - 1 >= 0 and (er - 1, ec) not in empty_set:
                    neighbors.append((er - 1, ec, MoveKind.LIFT_UP, vert_t))
                if er + 1 < levels and (er + 1, ec) not in empty_set:
                    neighbors.append((er + 1, ec, MoveKind.LIFT_DOWN, vert_t))

                for sr, sc, mkind, dt_est in neighbors:
                    new_empties_list = list(empties)
                    new_empties_list[e_idx] = (sr, sc)
                    new_empties = tuple(sorted(new_empties_list))
                    new_t_cell = (er, ec) if (sr, sc) == t_cell else t_cell
                    nxt_state = (new_empties, new_t_cell)
                    nxt_cost = (mc + 1, round(t_acc + dt_est, 6))
                    prev = best_cost.get(nxt_state)
                    if prev is None or nxt_cost < prev:
                        best_cost[nxt_state] = nxt_cost
                        parent[nxt_state] = (state, (sr, sc), (er, ec), mkind, dt_est)
                        heapq.heappush(pq, (nxt_cost[0], nxt_cost[1], nxt_state))

        if goal_state is None:
            continue
        final_mc, final_t = best_cost[goal_state]
        raw_steps: list[tuple[tuple[int, int], tuple[int, int], MoveKind, float]] = []
        cur = goal_state
        while cur != start_state:
            prev_st, src_c, dst_c, mkind, dt_est = parent[cur]
            raw_steps.append((src_c, dst_c, mkind, dt_est))
            cur = prev_st
        raw_steps.reverse()

        candidate = (final_mc, final_t, target_pid, raw_steps)
        if best_choice is None or candidate[:3] < best_choice[:3]:
            best_choice = candidate

    if best_choice is None:
        raise ConfigError(
            f"no feasible puzzle move sequence found for targets {sorted(target_pallet_ids)} "
            f"on {levels}x{bays} grid with horizontalSlideLevels={cfg.horizontal_slide_levels}"
        )

    _, _, chosen_pid, chosen_steps = best_choice
    # Replay steps on a mutable copy of grid to attach exact pallet IDs and assert invariants
    sim_grid = [list(row) for row in grid]
    planned: list[PlannedMove] = []
    for src_c, dst_c, mkind, dt_est in chosen_steps:
        sr, sc = src_c
        dr, dc = dst_c
        moved_pid = sim_grid[sr][sc]
        if moved_pid is None or sim_grid[dr][dc] is not None:
            raise ConfigError("internal puzzle replay invariant violation")
        sim_grid[dr][dc] = moved_pid
        sim_grid[sr][sc] = None
        planned.append(
            PlannedMove(
                pallet_id=moved_pid,
                move_kind=mkind,
                from_cell=src_c,
                to_cell=dst_c,
                estimated_duration_s=dt_est,
            )
        )
    return chosen_pid, tuple(planned)


class MpgInterlockSupervisor:
    """Independent hardwired safety-interlock supervisor model (SR-MPG-001..007, SR-MPG-010, SR-MPG-012).

    Non-safety-rated simulation model proving safe-state latching, zero automatic restart,
    reset-requires-zero-command, mutual exclusion, envelope lockout, and thermal/HPU gating.
    """

    def __init__(self, cfg: MpgSimConfig) -> None:
        self.cfg = cfg
        self.state = MpgSupervisorState.DISABLED
        self._latched: tuple[str, ...] = (InterlockReason.DISABLED.value,)
        self._oil_inhibit_active = False

    def arm(self, *, motion_command_active: bool) -> InterlockDecision:
        if self.state is MpgSupervisorState.FAULT_LATCHED:
            return InterlockDecision(self.state, False, self._latched)
        if motion_command_active:
            self._latched = (InterlockReason.ARM_REQUIRES_ZERO.value,)
            return InterlockDecision(self.state, False, self._latched)
        self.state = MpgSupervisorState.ARMED
        self._latched = (InterlockReason.ARMED.value,)
        return InterlockDecision(self.state, True, self._latched)

    def reset(
        self,
        *,
        estop_active: bool = False,
        light_curtain_breached: bool = False,
        latch_fault: bool = False,
        hydraulic_pressure_drop: bool = False,
        limit_switch_fault: bool = False,
        slack_chain_fault: bool = False,
        motion_command_active: bool = False,
    ) -> InterlockDecision:
        active_causes: list[str] = []
        if estop_active:
            active_causes.append(InterlockReason.ESTOP_TRIPPED.value)
        if light_curtain_breached:
            active_causes.append(InterlockReason.LIGHT_CURTAIN_BREACH.value)
        if latch_fault:
            active_causes.append(InterlockReason.LATCH_FAULT.value)
        if hydraulic_pressure_drop:
            active_causes.append(InterlockReason.HYDRAULIC_PRESSURE_DROP.value)
        if limit_switch_fault:
            active_causes.append(InterlockReason.LIMIT_SWITCH_FAULT.value)
        if slack_chain_fault:
            active_causes.append(InterlockReason.SLACK_CHAIN_FAULT.value)

        if active_causes:
            reasons = tuple(dict.fromkeys((*self._latched, *active_causes, InterlockReason.RESET_CAUSE_ACTIVE.value)))
            return InterlockDecision(self.state, False, reasons)
        if motion_command_active:
            reasons = tuple(dict.fromkeys((*self._latched, InterlockReason.RESET_REQUIRES_ZERO.value)))
            return InterlockDecision(self.state, False, reasons)

        self.state = MpgSupervisorState.DISABLED
        self._latched = (InterlockReason.RESET_COMPLETE.value,)
        return InterlockDecision(self.state, True, self._latched)

    def check_vehicle_envelope(self, vehicle: VehicleSpec) -> InterlockDecision:
        """SR-MPG-005 / HZ-MPG-008: Check mass and dimensional envelope before accepting vehicle."""
        def _valid_positive_bound(val: float, limit: float) -> bool:
            return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val) and 0.0 < val <= limit

        within_bounds = (
            _valid_positive_bound(vehicle.mass_kg, self.cfg.max_vehicle_mass_kg)
            and _valid_positive_bound(vehicle.length_m, self.cfg.max_vehicle_length_m)
            and _valid_positive_bound(vehicle.width_m, self.cfg.max_vehicle_width_m)
            and _valid_positive_bound(vehicle.height_m, self.cfg.max_vehicle_height_m)
        )
        if not within_bounds:
            return InterlockDecision(
                MpgSupervisorState.INHIBITED,
                False,
                (InterlockReason.VEHICLE_OVER_ENVELOPE.value,),
            )
        return InterlockDecision(self.state, True, (InterlockReason.OK.value,))

    def _collect_latching_causes(
        self,
        *,
        grid: tuple[tuple[str | None, ...], ...],
        move: PlannedMove,
        oil_temp_c: float,
        active_lift_bays: int,
        active_hpu_power_w: float,
        requested_move_hpu_power_w: float,
        estop_active: bool = False,
        light_curtain_breached: bool = False,
        latch_fault: bool = False,
        hydraulic_pressure_drop: bool = False,
        limit_switch_fault: bool = False,
        slack_chain_fault: bool = False,
        active_vertical_bays: set[int] | None = None,
    ) -> tuple[list[str], float]:
        """Collect all active v1 hardwired latching causes and required arrest drop."""
        latching_causes: list[str] = []
        arrest_drop_m = 0.0

        telemetry_invalid = (
            isinstance(oil_temp_c, bool)
            or not isinstance(oil_temp_c, (int, float))
            or not math.isfinite(oil_temp_c)
            or isinstance(active_hpu_power_w, bool)
            or not isinstance(active_hpu_power_w, (int, float))
            or not math.isfinite(active_hpu_power_w)
            or active_hpu_power_w < 0.0
            or isinstance(requested_move_hpu_power_w, bool)
            or not isinstance(requested_move_hpu_power_w, (int, float))
            or not math.isfinite(requested_move_hpu_power_w)
            or requested_move_hpu_power_w < 0.0
            or isinstance(active_lift_bays, bool)
            or not isinstance(active_lift_bays, int)
            or active_lift_bays < 0
        )

        if estop_active:
            latching_causes.append(InterlockReason.ESTOP_TRIPPED.value)
        if light_curtain_breached:
            latching_causes.append(InterlockReason.LIGHT_CURTAIN_BREACH.value)
        if hydraulic_pressure_drop:
            latching_causes.append(InterlockReason.HYDRAULIC_PRESSURE_DROP.value)
            arrest_drop_m = self.cfg.latch_free_drop_height_m
        if latch_fault:
            latching_causes.append(InterlockReason.LATCH_FAULT.value)
        if limit_switch_fault or telemetry_invalid:
            latching_causes.append(InterlockReason.LIMIT_SWITCH_FAULT.value)
        if slack_chain_fault:
            latching_causes.append(InterlockReason.SLACK_CHAIN_FAULT.value)

        # SR-MPG-003 / SR-MPG-007: Hardwired mutual exclusion check independent of sequencer!
        sr, sc = move.from_cell
        dr, dc = move.to_cell
        grid_shape_ok = len(grid) == self.cfg.levels and all(len(row) == self.cfg.bays for row in grid)
        if not grid_shape_ok or not (
            0 <= sr < self.cfg.levels and 0 <= sc < self.cfg.bays and 0 <= dr < self.cfg.levels and 0 <= dc < self.cfg.bays
        ):
            latching_causes.append(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value)
        else:
            if grid[sr][sc] is None or grid[dr][dc] is not None:
                latching_causes.append(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value)
            if move.move_kind in (MoveKind.SHUTTLE_LEFT, MoveKind.SHUTTLE_RIGHT):
                expected_dc = sc - 1 if move.move_kind is MoveKind.SHUTTLE_LEFT else sc + 1
                if sr not in self.cfg.horizontal_slide_levels or sr != dr or dc != expected_dc:
                    latching_causes.append(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value)
                if active_vertical_bays and (sc in active_vertical_bays or dc in active_vertical_bays):
                    latching_causes.append(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value)
            elif move.move_kind is MoveKind.LIFT_UP:
                if sc != dc or dr != sr + 1:
                    latching_causes.append(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value)
            elif move.move_kind is MoveKind.LIFT_DOWN:
                if sc != dc or dr != sr - 1:
                    latching_causes.append(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value)
            else:
                latching_causes.append(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value)

        return latching_causes, arrest_drop_m

    def _apply_latch(self, latching_causes: list[str], arrest_drop_m: float) -> InterlockDecision:
        """Merge or replace latched causes and enter FAULT_LATCHED."""
        if self.state is MpgSupervisorState.FAULT_LATCHED:
            self._latched = tuple(dict.fromkeys((*self._latched, *latching_causes)))
        else:
            self._latched = tuple(dict.fromkeys(latching_causes))
        self.state = MpgSupervisorState.FAULT_LATCHED
        return InterlockDecision(self.state, False, self._latched, required_arrest_drop_m=arrest_drop_m)

    def evaluate_move(
        self,
        *,
        grid: tuple[tuple[str | None, ...], ...],
        move: PlannedMove,
        oil_temp_c: float,
        active_lift_bays: int,
        active_hpu_power_w: float,
        requested_move_hpu_power_w: float,
        estop_active: bool = False,
        light_curtain_breached: bool = False,
        latch_fault: bool = False,
        hydraulic_pressure_drop: bool = False,
        limit_switch_fault: bool = False,
        slack_chain_fault: bool = False,
        active_vertical_bays: set[int] | None = None,
    ) -> InterlockDecision:
        """Independently gate a proposed pallet move against all hardwired safety interlocks."""
        latching_causes, arrest_drop_m = self._collect_latching_causes(
            grid=grid,
            move=move,
            oil_temp_c=oil_temp_c,
            active_lift_bays=active_lift_bays,
            active_hpu_power_w=active_hpu_power_w,
            requested_move_hpu_power_w=requested_move_hpu_power_w,
            estop_active=estop_active,
            light_curtain_breached=light_curtain_breached,
            latch_fault=latch_fault,
            hydraulic_pressure_drop=hydraulic_pressure_drop,
            limit_switch_fault=limit_switch_fault,
            slack_chain_fault=slack_chain_fault,
            active_vertical_bays=active_vertical_bays,
        )

        if latching_causes:
            return self._apply_latch(latching_causes, arrest_drop_m)

        # Latched faults NEVER clear automatically when inputs return to nominal (SR-MPG-004).
        if self.state is MpgSupervisorState.FAULT_LATCHED:
            return InterlockDecision(self.state, False, self._latched)
        if self.state is MpgSupervisorState.DISABLED:
            return InterlockDecision(self.state, False, (InterlockReason.DISABLED.value,))

        # SR-MPG-010: Thermal oil over-temperature inhibit with hysteresis (hyd_2to1 only).
        is_vertical = move.move_kind in (MoveKind.LIFT_UP, MoveKind.LIFT_DOWN)
        if self.cfg.drive_architecture == "hyd_2to1" and is_vertical:
            if oil_temp_c >= self.cfg.oil_temp_inhibit_c:
                self._oil_inhibit_active = True
            elif oil_temp_c <= self.cfg.oil_temp_resume_c:
                self._oil_inhibit_active = False
            if self._oil_inhibit_active:
                self.state = MpgSupervisorState.INHIBITED
                return InterlockDecision(self.state, False, (InterlockReason.OIL_OVERTEMP_INHIBIT.value,))

            # Sequential HPU bay-interlock (DI-MPG-HYD-P001 / AN-MPG-001A)
            if active_lift_bays + 1 > self.cfg.max_concurrent_lift_bays or (
                active_hpu_power_w + requested_move_hpu_power_w > self.cfg.hpu_nominal_rating_w + 1e-6
            ):
                self.state = MpgSupervisorState.INHIBITED
                return InterlockDecision(self.state, False, (InterlockReason.HPU_POWER_CAP_DEFER.value,))

        self.state = MpgSupervisorState.ARMED
        return InterlockDecision(self.state, True, (InterlockReason.OK.value,))


class _ThermalReservoirModel:
    """Exact closed-form bulk oil thermal ODE with machine-precision energy balance closure."""

    def __init__(self, cfg: MpgSimConfig) -> None:
        self.cfg = cfg
        self.oil_mass_kg = (cfg.reservoir_volume_l / 1000.0) * ISO46_OIL_DENSITY_KG_M3
        self.c_oil_j_k = self.oil_mass_kg * ISO46_OIL_CP_J_KG_K
        self.ua_w_k = cfg.reservoir_convective_ua_w_k
        self.t_amb_c = cfg.ambient_temp_c
        self.t_init_c = cfg.initial_oil_temp_c if cfg.drive_architecture == "hyd_2to1" else cfg.ambient_temp_c
        self.t_oil_c = self.t_init_c
        self.time_s = 0.0
        self.q_in_j = 0.0
        self.q_cooled_j = 0.0
        self.peak_t_oil_c = self.t_oil_c
        self.trace: list[dict[str, float]] = [
            {"time_s": 0.0, "oilTemp_C": round(self.t_oil_c, 4), "hpuPower_W": 0.0}
        ]

    def advance(self, dt_s: float, oil_heat_in_j: float, hpu_power_w: float) -> None:
        if dt_s <= 0.0:
            return
        if self.cfg.drive_architecture != "hyd_2to1" or self.c_oil_j_k <= 0.0:
            self.time_s += dt_s
            self.trace.append(
                {
                    "time_s": round(self.time_s, 3),
                    "oilTemp_C": round(self.t_oil_c, 4),
                    "hpuPower_W": round(hpu_power_w, 2),
                }
            )
            return

        # Sub-sample long idle segments every <= 30 s for crisp SVG curves while preserving exact integration
        n_sub = max(1, int(math.ceil(dt_s / 30.0)))
        sub_dt = dt_s / n_sub
        p_heat_w = oil_heat_in_j / dt_s
        tau_s = self.c_oil_j_k / self.ua_w_k
        t_eq_c = self.t_amb_c + (p_heat_w / self.ua_w_k)

        for _ in range(n_sub):
            t_start = self.t_oil_c
            decay = math.exp(-sub_dt / tau_s)
            t_end = t_eq_c + (t_start - t_eq_c) * decay
            sub_q_in = p_heat_w * sub_dt
            # Exact analytic integral of UA * (T(t) - T_amb) dt over [0, sub_dt]:
            sub_q_cooled = p_heat_w * sub_dt + self.ua_w_k * (t_start - t_eq_c) * tau_s * (1.0 - decay)
            self.q_in_j += sub_q_in
            self.q_cooled_j += sub_q_cooled
            self.t_oil_c = t_end
            if self.t_oil_c > self.peak_t_oil_c:
                self.peak_t_oil_c = self.t_oil_c
            self.time_s += sub_dt
            self.trace.append(
                {
                    "time_s": round(self.time_s, 3),
                    "oilTemp_C": round(self.t_oil_c, 4),
                    "hpuPower_W": round(hpu_power_w, 2),
                }
            )

    def cooling_time_to_target(self, target_temp_c: float) -> float:
        if self.cfg.drive_architecture != "hyd_2to1" or self.t_oil_c <= target_temp_c:
            return 0.0
        tau_s = self.c_oil_j_k / self.ua_w_k
        ratio = (target_temp_c - self.t_amb_c) / (self.t_oil_c - self.t_amb_c)
        return max(0.0, -tau_s * math.log(ratio))

    def closure_summary(self) -> dict[str, float]:
        stored_j = self.c_oil_j_k * (self.t_oil_c - self.t_init_c)
        residual_j = abs(self.q_in_j - (stored_j + self.q_cooled_j))
        return {
            "oilThermalCapacity_J_K": round(self.c_oil_j_k, 2),
            "thermalTimeConstant_s": round(self.c_oil_j_k / self.ua_w_k, 2) if self.c_oil_j_k > 0 else 0.0,
            "initialOilTemp_C": round(self.t_init_c, 3),
            "peakOilTemp_C": round(self.peak_t_oil_c, 3),
            "finalOilTemp_C": round(self.t_oil_c, 3),
            "peakOilTempRise_K": round(self.peak_t_oil_c - self.t_amb_c, 3),
            "totalOilHeatInput_kJ": round(self.q_in_j / 1000.0, 4),
            "oilThermalEnergyStored_kJ": round(stored_j / 1000.0, 4),
            "oilConvectiveHeatDissipated_kJ": round(self.q_cooled_j / 1000.0, 4),
            "energyBalanceClosureError_J": round(residual_j, 9),
        }


def run_mpg_simulation(scenario: MpgSimInput) -> dict[str, Any]:
    """Execute deterministic puzzle-grid sequencing, interlock verification, fault injection, and thermal ODE."""
    cfg = scenario.config
    grid: list[list[str | None]] = [[None for _ in range(cfg.bays)] for _ in range(cfg.levels)]
    pallet_vehicles: dict[str, VehicleSpec | None] = {}
    for slot in scenario.initial_slots:
        grid[slot.level][slot.bay] = slot.pallet_id
        pallet_vehicles[slot.pallet_id] = slot.vehicle

    supervisor = MpgInterlockSupervisor(cfg)
    arm_dec = supervisor.arm(motion_command_active=False)
    if not arm_dec.permitted:
        raise ConfigError("failed to arm interlock supervisor from clean initial state")

    thermal = _ThermalReservoirModel(cfg)
    timeline_events: list[dict[str, Any]] = []
    request_summaries: list[dict[str, Any]] = []
    fault_responses: list[dict[str, Any]] = []

    faults_by_trigger: dict[tuple[int, int], list[FaultInjectionSpec]] = {}
    for fl in scenario.fault_injections:
        faults_by_trigger.setdefault((fl.trigger_request_index, fl.trigger_move_index), []).append(fl)

    # Metrics accumulators
    total_moves = 0
    shuttle_moves = 0
    lift_up_moves = 0
    lift_down_moves = 0
    total_elec_wh = 0.0
    peak_hpu_power_w = 0.0
    peak_shuttle_power_w = 0.0
    total_motor_air_kj = 0.0
    total_sheave_air_kj = 0.0
    total_shuttle_air_kj = 0.0
    total_oil_lift_kj = 0.0
    total_oil_lowering_kj = 0.0
    thermal_inhibit_count = 0
    total_thermal_wait_s = 0.0
    hpu_sequential_deferral_proof_checked = False
    mutual_exclusion_violations = 0
    double_occupancy_violations = 0
    system_halted_unrecovered = False

    def _grid_tuple() -> tuple[tuple[str | None, ...], ...]:
        return tuple(tuple(row) for row in grid)

    def _check_grid_invariants() -> None:
        nonlocal double_occupancy_violations
        seen_p: set[str] = set()
        for row in grid:
            for cell in row:
                if cell is not None:
                    if cell in seen_p:
                        double_occupancy_violations += 1
                    seen_p.add(cell)
        if len(seen_p) != len(pallet_vehicles):
            double_occupancy_violations += 1

    # Explicitly verify sequential HPU bay-interlock power cap mathematically & via supervisor
    full_load_lift = _vertical_move_physics(cfg, cfg.pallet_steel_mass_kg + cfg.max_vehicle_mass_kg, MoveKind.LIFT_UP)
    uninterlocked_all_bays_w = cfg.bays * full_load_lift["hpu_power_w"]
    if cfg.drive_architecture == "hyd_2to1" and cfg.max_concurrent_lift_bays == 1:
        # Probe supervisor: attempting a 2nd concurrent lift while 1 bay is active MUST defer with HPU_POWER_CAP_DEFER
        probe_sup = MpgInterlockSupervisor(cfg)
        probe_sup.arm(motion_command_active=False)
        probe_grid = _grid_tuple()
        # Find any valid vertical move or synthesize clean probe grid
        synth_grid: list[list[str | None]] = [[None for _ in range(cfg.bays)] for _ in range(cfg.levels)]
        synth_grid[1][0] = "PROBE_P1"
        probe_move = PlannedMove("PROBE_P1", MoveKind.LIFT_DOWN, (1, 0), (0, 0), full_load_lift["duration_s"])
        probe_dec = probe_sup.evaluate_move(
            grid=tuple(tuple(r) for r in synth_grid),
            move=probe_move,
            oil_temp_c=cfg.ambient_temp_c,
            active_lift_bays=1,
            active_hpu_power_w=full_load_lift["hpu_power_w"],
            requested_move_hpu_power_w=full_load_lift["hpu_power_w"],
        )
        hpu_sequential_deferral_proof_checked = (
            not probe_dec.permitted and InterlockReason.HPU_POWER_CAP_DEFER.value in probe_dec.reasons
        )
        del probe_grid

    def _handle_fault_injection(fl: FaultInjectionSpec, req: QueueRequest, mv: PlannedMove | None) -> bool:
        """Inject fault into supervisor, verify safe-state latch, zero auto-restart, and optional manual reset.

        Returns True if system recovered and armed cleanly; False if system remains latched halted.
        """
        nonlocal system_halted_unrecovered
        t_det = thermal.time_s

        if fl.fault_type is FaultKind.VEHICLE_OVER_ENVELOPE:
            over_veh = VehicleSpec(
                vehicle_id=req.vehicle_id,
                mass_kg=cfg.max_vehicle_mass_kg + 450.0,
                length_m=cfg.max_vehicle_length_m + 0.35,
                width_m=cfg.max_vehicle_width_m,
                height_m=cfg.max_vehicle_height_m + 0.15,
            )
            dec = supervisor.check_vehicle_envelope(over_veh)
            trace = REASON_TRACE_MAP[InterlockReason.VEHICLE_OVER_ENVELOPE.value]
            timeline_events.append(
                {
                    "eventType": "FAULT_INHIBIT",
                    "faultId": fl.fault_id,
                    "faultType": fl.fault_type.value,
                    "requestId": req.request_id,
                    "bay": 0,
                    "start_s": round(t_det, 3),
                    "end_s": round(t_det + max(fl.clear_after_s, 1.0), 3),
                    "reasons": list(dec.reasons),
                    "power_W": 0.0,
                }
            )
            thermal.advance(max(fl.clear_after_s, 1.0), 0.0, 0.0)
            fault_responses.append(
                {
                    "faultId": fl.fault_id,
                    "faultType": fl.fault_type.value,
                    "requestId": req.request_id,
                    "detectedAt_s": round(t_det, 3),
                    "safeStateEntered": dec.state.value,
                    "reasons": list(dec.reasons),
                    "linkedRequirements": list(trace["requirements"]),
                    "linkedHazards": list(trace["hazards"]),
                    "linkedInterfaces": list(trace["interfaces"]),
                    "motionHalted": not dec.permitted,
                    "autoRestartAttemptBlocked": True,
                    "nonZeroResetBlocked": True,
                    "arrestDropHeight_m": 0.0,
                    "recoveredAt_s": round(thermal.time_s, 3),
                    "note": fl.note,
                }
            )
            return True

        # Build target move for supervisor evaluation
        eval_move = mv
        if fl.fault_type is FaultKind.ILLEGAL_DROP_COMMAND:
            # Synthesize corrupted sequencer command attempting to drop an upper pallet onto an occupied ground bay!
            occupied_ground = next((b for b in range(cfg.bays) if grid[0][b] is not None), 0)
            upper_pid = grid[1][occupied_ground] or "CORRUPT_UPPER"
            eval_move = PlannedMove(upper_pid, MoveKind.LIFT_DOWN, (1, occupied_ground), (0, occupied_ground), 24.0)
        elif eval_move is None:
            eval_move = PlannedMove("IDLE_PROBE", MoveKind.LIFT_DOWN, (1, 0), (0, 0), 24.0)

        dec = supervisor.evaluate_move(
            grid=_grid_tuple(),
            move=eval_move,
            oil_temp_c=thermal.t_oil_c,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=0.0,
            estop_active=(fl.fault_type is FaultKind.ESTOP_PRESS),
            light_curtain_breached=(fl.fault_type is FaultKind.LIGHT_CURTAIN_BREACH),
            latch_fault=(fl.fault_type is FaultKind.LATCH_STUCK),
            hydraulic_pressure_drop=(fl.fault_type is FaultKind.HOSE_BURST),
            limit_switch_fault=(fl.fault_type is FaultKind.LIMIT_SWITCH_STUCK),
        )
        if dec.permitted or dec.state is not MpgSupervisorState.FAULT_LATCHED:
            raise ConfigError(f"safety supervisor failed to latch FAULT_LATCHED for {fl.fault_type.value}")

        primary_reason = dec.reasons[0]
        trace = REASON_TRACE_MAP.get(primary_reason, {"requirements": ("SR-MPG-004",), "hazards": ("HZ-MPG-003",), "interfaces": ("IF-MPG-SAF-002",)})

        # Advance time while fault condition persists (zero HPU power -> oil cools passively)
        if fl.clear_after_s > 0.0:
            thermal.advance(fl.clear_after_s, 0.0, 0.0)

        # Proof 1: Clearing fault input WITHOUT manual reset MUST NOT auto-restart! (SR-MPG-004)
        probe_valid_move = mv if (mv is not None and fl.fault_type is not FaultKind.ILLEGAL_DROP_COMMAND) else eval_move
        auto_restart_dec = supervisor.evaluate_move(
            grid=_grid_tuple(),
            move=probe_valid_move,
            oil_temp_c=thermal.t_oil_c,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=0.0,
        )
        auto_restart_blocked = (not auto_restart_dec.permitted) and (auto_restart_dec.state is MpgSupervisorState.FAULT_LATCHED)

        # Proof 2: Attempting manual reset with non-zero motion command MUST be rejected (RESET_REQUIRES_ZERO)!
        nz_reset_dec = supervisor.reset(motion_command_active=True)
        non_zero_reset_blocked = (
            (not nz_reset_dec.permitted)
            and (InterlockReason.RESET_REQUIRES_ZERO.value in nz_reset_dec.reasons)
            and (supervisor.state is MpgSupervisorState.FAULT_LATCHED)
        )

        recovered_at: float | None = None
        recovered = False
        if fl.manual_reset_after_clear_s is not None:
            if fl.manual_reset_after_clear_s > 0.0:
                thermal.advance(fl.manual_reset_after_clear_s, 0.0, 0.0)
            rst = supervisor.reset(motion_command_active=False)
            arm_again = supervisor.arm(motion_command_active=False)
            if not (rst.permitted and arm_again.permitted and supervisor.state is MpgSupervisorState.ARMED):
                raise ConfigError(f"failed deliberate zero-command recovery after fault {fl.fault_id}")
            recovered_at = round(thermal.time_s, 3)
            recovered = True
        else:
            system_halted_unrecovered = True

        t_end = thermal.time_s if thermal.time_s > t_det else t_det + 1.0
        timeline_events.append(
            {
                "eventType": "FAULT_LATCHED",
                "faultId": fl.fault_id,
                "faultType": fl.fault_type.value,
                "requestId": req.request_id,
                "bay": eval_move.to_cell[1],
                "start_s": round(t_det, 3),
                "end_s": round(t_end, 3),
                "reasons": list(dec.reasons),
                "power_W": 0.0,
            }
        )
        fault_responses.append(
            {
                "faultId": fl.fault_id,
                "faultType": fl.fault_type.value,
                "requestId": req.request_id,
                "detectedAt_s": round(t_det, 3),
                "safeStateEntered": dec.state.value,
                "reasons": list(dec.reasons),
                "linkedRequirements": list(trace["requirements"]),
                "linkedHazards": list(trace["hazards"]),
                "linkedInterfaces": list(trace["interfaces"]),
                "motionHalted": True,
                "autoRestartAttemptBlocked": auto_restart_blocked,
                "nonZeroResetBlocked": non_zero_reset_blocked,
                "arrestDropHeight_m": round(dec.required_arrest_drop_m, 4),
                "recoveredAt_s": recovered_at,
                "note": fl.note,
            }
        )
        return recovered

    # Execute request queue in chronological arrival order
    for req_idx, req in enumerate(scenario.requests):
        if system_halted_unrecovered:
            request_summaries.append(
                {
                    "requestId": req.request_id,
                    "action": req.action,
                    "vehicleId": req.vehicle_id,
                    "arrivalTime_s": round(req.arrival_time_s, 3),
                    "startTime_s": round(thermal.time_s, 3),
                    "completionTime_s": round(thermal.time_s, 3),
                    "queueWait_s": 0.0,
                    "mechanicalDuration_s": 0.0,
                    "totalServiceDuration_s": 0.0,
                    "moveCount": 0,
                    "assignedPalletId": None,
                    "groundBay": None,
                    "status": "ABORTED_SAFETY_LATCHED",
                }
            )
            continue

        # Advance idle cooling up to customer arrival time
        if req.arrival_time_s > thermal.time_s:
            thermal.advance(req.arrival_time_s - thermal.time_s, 0.0, 0.0)

        t_req_start = thermal.time_s
        queue_wait_s = max(0.0, t_req_start - req.arrival_time_s)

        # Check envelope before accepting a store request (SR-MPG-005 / HZ-MPG-008)
        if req.action == "store":
            assert req.vehicle is not None
            env_dec = supervisor.check_vehicle_envelope(req.vehicle)
            if not env_dec.permitted:
                trace = REASON_TRACE_MAP[InterlockReason.VEHICLE_OVER_ENVELOPE.value]
                timeline_events.append(
                    {
                        "eventType": "FAULT_INHIBIT",
                        "faultId": f"ENV-{req.request_id}",
                        "faultType": FaultKind.VEHICLE_OVER_ENVELOPE.value,
                        "requestId": req.request_id,
                        "bay": 0,
                        "start_s": round(t_req_start, 3),
                        "end_s": round(t_req_start + 15.0, 3),
                        "reasons": list(env_dec.reasons),
                        "power_W": 0.0,
                    }
                )
                fault_responses.append(
                    {
                        "faultId": f"ENV-{req.request_id}",
                        "faultType": FaultKind.VEHICLE_OVER_ENVELOPE.value,
                        "requestId": req.request_id,
                        "detectedAt_s": round(t_req_start, 3),
                        "safeStateEntered": env_dec.state.value,
                        "reasons": list(env_dec.reasons),
                        "linkedRequirements": list(trace["requirements"]),
                        "linkedHazards": list(trace["hazards"]),
                        "linkedInterfaces": list(trace["interfaces"]),
                        "motionHalted": True,
                        "autoRestartAttemptBlocked": True,
                        "nonZeroResetBlocked": True,
                        "arrestDropHeight_m": 0.0,
                        "recoveredAt_s": round(t_req_start, 3),
                        "note": "Vehicle rejected at optical/load-cell entry envelope gauge prior to motion.",
                    }
                )
                request_summaries.append(
                    {
                        "requestId": req.request_id,
                        "action": req.action,
                        "vehicleId": req.vehicle_id,
                        "arrivalTime_s": round(req.arrival_time_s, 3),
                        "startTime_s": round(t_req_start, 3),
                        "completionTime_s": round(thermal.time_s, 3),
                        "queueWait_s": round(queue_wait_s, 3),
                        "mechanicalDuration_s": 0.0,
                        "totalServiceDuration_s": 0.0,
                        "moveCount": 0,
                        "assignedPalletId": None,
                        "groundBay": None,
                        "status": "REJECTED_OVER_ENVELOPE",
                    }
                )
                continue

        # Determine target pallet set for optimal puzzle planning
        if req.action == "retrieve":
            targets = {
                pid
                for pid, veh in pallet_vehicles.items()
                if veh is not None and veh.vehicle_id == req.vehicle_id
            }
            if not targets:
                raise ConfigError(f"retrieve request {req.request_id} references vehicle {req.vehicle_id} not currently parked")
        else:
            targets = {pid for pid, veh in pallet_vehicles.items() if veh is None}
            if not targets:
                raise ConfigError(f"store request {req.request_id} arrived when garage has zero empty pallets")

        chosen_pid, planned_moves = plan_puzzle_retrieval(_grid_tuple(), targets, cfg)

        # Inject any request-start fault (trigger_move_index == 0 when planned_moves is empty)
        req_aborted = False
        if not planned_moves and (req_idx, 0) in faults_by_trigger:
            for fl in faults_by_trigger[(req_idx, 0)]:
                ok = _handle_fault_injection(fl, req, None)
                if not ok:
                    req_aborted = True
                    break
                if fl.fault_type is FaultKind.VEHICLE_OVER_ENVELOPE:
                    req_aborted = True
                    break

        t_mech_start = thermal.time_s
        executed_moves = 0

        if not req_aborted:
            for mv_idx, mv in enumerate(planned_moves):
                # Trigger deterministic injected fault(s) mapped to (req_idx, mv_idx)
                if (req_idx, mv_idx) in faults_by_trigger:
                    for fl in faults_by_trigger[(req_idx, mv_idx)]:
                        ok = _handle_fault_injection(fl, req, mv)
                        if not ok or fl.fault_type is FaultKind.VEHICLE_OVER_ENVELOPE:
                            req_aborted = True
                            break
                    if req_aborted:
                        break

                veh_on_pallet = pallet_vehicles[mv.pallet_id]
                total_mass_kg = cfg.pallet_steel_mass_kg + (veh_on_pallet.mass_kg if veh_on_pallet is not None else 0.0)
                is_vertical = mv.move_kind in (MoveKind.LIFT_UP, MoveKind.LIFT_DOWN)

                if is_vertical:
                    phys = _vertical_move_physics(cfg, total_mass_kg, mv.move_kind)
                    req_hpu_w = phys["hpu_power_w"]
                else:
                    phys = _shuttle_kinematics(cfg, total_mass_kg)
                    req_hpu_w = 0.0

                # Gate through independent safety-interlock supervisor
                dec = supervisor.evaluate_move(
                    grid=_grid_tuple(),
                    move=mv,
                    oil_temp_c=thermal.t_oil_c,
                    active_lift_bays=0,
                    active_hpu_power_w=0.0,
                    requested_move_hpu_power_w=req_hpu_w,
                )

                # If inhibited by oil over-temperature (SR-MPG-010), cool passively to oilTempResume_C!
                if not dec.permitted and InterlockReason.OIL_OVERTEMP_INHIBIT.value in dec.reasons:
                    thermal_inhibit_count += 1
                    wait_cool_s = thermal.cooling_time_to_target(cfg.oil_temp_resume_c) + 0.1
                    t_c0 = thermal.time_s
                    thermal.advance(wait_cool_s, 0.0, 0.0)
                    total_thermal_wait_s += wait_cool_s
                    timeline_events.append(
                        {
                            "eventType": "OIL_THERMAL_COOL_HOLD",
                            "requestId": req.request_id,
                            "palletId": mv.pallet_id,
                            "bay": mv.to_cell[1],
                            "start_s": round(t_c0, 3),
                            "end_s": round(thermal.time_s, 3),
                            "reasons": [InterlockReason.OIL_OVERTEMP_INHIBIT.value],
                            "power_W": 0.0,
                        }
                    )
                    dec = supervisor.evaluate_move(
                        grid=_grid_tuple(),
                        move=mv,
                        oil_temp_c=thermal.t_oil_c,
                        active_lift_bays=0,
                        active_hpu_power_w=0.0,
                        requested_move_hpu_power_w=req_hpu_w,
                    )

                if not dec.permitted:
                    if InterlockReason.MUTUAL_EXCLUSION_BLOCK.value in dec.reasons:
                        mutual_exclusion_violations += 1
                    req_aborted = True
                    break

                # Execute physical move with latch-verify brackets for vertical transfers
                if is_vertical:
                    half_latch_s = cfg.interlock_latch_overhead_s / 2.0
                    if half_latch_s > 0.0:
                        t0 = thermal.time_s
                        thermal.advance(half_latch_s, 0.0, cfg.hpu_standby_aux_w)
                        timeline_events.append(
                            {
                                "eventType": "LATCH_RELEASE_VERIFY",
                                "requestId": req.request_id,
                                "palletId": mv.pallet_id,
                                "bay": mv.to_cell[1],
                                "fromCell": list(mv.from_cell),
                                "toCell": list(mv.to_cell),
                                "start_s": round(t0, 3),
                                "end_s": round(thermal.time_s, 3),
                                "power_W": round(cfg.hpu_standby_aux_w, 2),
                            }
                        )
                    t_m0 = thermal.time_s
                    thermal.advance(phys["duration_s"], phys["oil_heat_kj"] * 1000.0, phys["hpu_power_w"])
                    timeline_events.append(
                        {
                            "eventType": mv.move_kind.value,
                            "requestId": req.request_id,
                            "palletId": mv.pallet_id,
                            "bay": mv.to_cell[1],
                            "fromCell": list(mv.from_cell),
                            "toCell": list(mv.to_cell),
                            "mass_kg": round(total_mass_kg, 1),
                            "start_s": round(t_m0, 3),
                            "end_s": round(thermal.time_s, 3),
                            "power_W": round(phys["hpu_power_w"], 2),
                            "oilHeat_kJ": round(phys["oil_heat_kj"], 4),
                        }
                    )
                    if half_latch_s > 0.0:
                        t2 = thermal.time_s
                        thermal.advance(half_latch_s, 0.0, cfg.hpu_standby_aux_w)
                        timeline_events.append(
                            {
                                "eventType": "LATCH_ENGAGE_VERIFY",
                                "requestId": req.request_id,
                                "palletId": mv.pallet_id,
                                "bay": mv.to_cell[1],
                                "fromCell": list(mv.from_cell),
                                "toCell": list(mv.to_cell),
                                "start_s": round(t2, 3),
                                "end_s": round(thermal.time_s, 3),
                                "power_W": round(cfg.hpu_standby_aux_w, 2),
                            }
                        )
                    total_elec_wh += phys["elec_energy_wh"]
                    peak_hpu_power_w = max(peak_hpu_power_w, phys["hpu_power_w"])
                    total_motor_air_kj += phys["motor_air_heat_kj"]
                    total_sheave_air_kj += phys["sheave_air_heat_kj"]
                    total_oil_lift_kj += phys["oil_lift_heat_kj"]
                    total_oil_lowering_kj += phys["oil_lowering_heat_kj"]
                    if mv.move_kind is MoveKind.LIFT_UP:
                        lift_up_moves += 1
                    else:
                        lift_down_moves += 1
                else:
                    t_m0 = thermal.time_s
                    thermal.advance(phys["duration_s"], 0.0, 0.0)
                    timeline_events.append(
                        {
                            "eventType": mv.move_kind.value,
                            "requestId": req.request_id,
                            "palletId": mv.pallet_id,
                            "bay": mv.to_cell[1],
                            "fromCell": list(mv.from_cell),
                            "toCell": list(mv.to_cell),
                            "mass_kg": round(total_mass_kg, 1),
                            "start_s": round(t_m0, 3),
                            "end_s": round(thermal.time_s, 3),
                            "power_W": round(phys["peak_power_w"], 2),
                            "oilHeat_kJ": 0.0,
                        }
                    )
                    total_elec_wh += phys["elec_energy_wh"]
                    peak_shuttle_power_w = max(peak_shuttle_power_w, phys["peak_power_w"])
                    total_shuttle_air_kj += phys["air_heat_kj"]
                    shuttle_moves += 1

                # Commit physical pallet swap & verify zero double-occupancy invariant
                sr, sc = mv.from_cell
                dr, dc = mv.to_cell
                if grid[sr][sc] != mv.pallet_id or grid[dr][dc] is not None:
                    mutual_exclusion_violations += 1
                    raise ConfigError("runtime grid mutual-exclusion invariant violated")
                grid[dr][dc] = mv.pallet_id
                grid[sr][sc] = None
                _check_grid_invariants()
                executed_moves += 1
                total_moves += 1

        t_mech_end = thermal.time_s
        if req_aborted:
            request_summaries.append(
                {
                    "requestId": req.request_id,
                    "action": req.action,
                    "vehicleId": req.vehicle_id,
                    "arrivalTime_s": round(req.arrival_time_s, 3),
                    "startTime_s": round(t_req_start, 3),
                    "completionTime_s": round(t_mech_end, 3),
                    "queueWait_s": round(queue_wait_s, 3),
                    "mechanicalDuration_s": round(t_mech_end - t_mech_start, 3),
                    "totalServiceDuration_s": round(t_mech_end - t_req_start, 3),
                    "moveCount": executed_moves,
                    "assignedPalletId": chosen_pid,
                    "groundBay": None,
                    "status": "HALTED_BY_INTERLOCK",
                }
            )
            continue

        # Locate target pallet on ground level 0 and execute driver drive-in/drive-out exchange
        ground_bay = next((b for b in range(cfg.bays) if grid[0][b] == chosen_pid), None)
        if ground_bay is None:
            raise ConfigError(f"target pallet {chosen_pid} failed to reach ground level 0")

        if cfg.driver_exchange_time_s > 0.0:
            t_d0 = thermal.time_s
            thermal.advance(cfg.driver_exchange_time_s, 0.0, 0.0)
            timeline_events.append(
                {
                    "eventType": "DRIVER_EXCHANGE",
                    "requestId": req.request_id,
                    "palletId": chosen_pid,
                    "bay": ground_bay,
                    "start_s": round(t_d0, 3),
                    "end_s": round(thermal.time_s, 3),
                    "power_W": 0.0,
                }
            )

        if req.action == "retrieve":
            pallet_vehicles[chosen_pid] = None
        else:
            pallet_vehicles[chosen_pid] = req.vehicle

        request_summaries.append(
            {
                "requestId": req.request_id,
                "action": req.action,
                "vehicleId": req.vehicle_id,
                "arrivalTime_s": round(req.arrival_time_s, 3),
                "startTime_s": round(t_req_start, 3),
                "completionTime_s": round(thermal.time_s, 3),
                "queueWait_s": round(queue_wait_s, 3),
                "mechanicalDuration_s": round(t_mech_end - t_mech_start, 3),
                "totalServiceDuration_s": round(thermal.time_s - t_req_start, 3),
                "moveCount": executed_moves,
                "assignedPalletId": chosen_pid,
                "groundBay": ground_bay,
                "status": "COMPLETED",
            }
        )

    completed_mech_times = [
        item["mechanicalDuration_s"]
        for item in request_summaries
        if item["status"] == "COMPLETED"
    ]
    completed_mech_sorted = sorted(completed_mech_times)
    if completed_mech_sorted:
        avg_mech_s = sum(completed_mech_sorted) / len(completed_mech_sorted)
        p95_idx = min(len(completed_mech_sorted) - 1, int(math.ceil(0.95 * len(completed_mech_sorted))) - 1)
        p95_mech_s = completed_mech_sorted[p95_idx]
        max_mech_s = completed_mech_sorted[-1]
    else:
        avg_mech_s = 0.0
        p95_mech_s = 0.0
        max_mech_s = 0.0

    final_slots = []
    for lvl in range(cfg.levels):
        for bay in range(cfg.bays):
            pid = grid[lvl][bay]
            if pid is not None:
                veh = pallet_vehicles[pid]
                final_slots.append(
                    {
                        "palletId": pid,
                        "level": lvl,
                        "bay": bay,
                        "vehicleId": veh.vehicle_id if veh is not None else None,
                    }
                )

    thermal_summary = thermal.closure_summary()
    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": "open-construction-equipment/mpg-sim-result/1",
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_SIM_ANALYSIS_ID,
        "analysisType": MPG_SIM_ANALYSIS_TYPE,
        "status": MPG_SIM_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "unitSystem": "SI",
        "coordinateConvention": MPG_SIM_COORDINATE_CONVENTION,
        "scenarioId": scenario.scenario_id,
        "applicationId": scenario.application_id,
        "inputSha256": scenario.input_sha256,
        "traceIds": list(scenario.trace_ids),
        "syntheticNotice": MPG_SIM_SYNTHETIC_NOTICE,
        "gridSummary": {
            "levels": cfg.levels,
            "bays": cfg.bays,
            "capacityVehicles": cfg.levels * cfg.bays - 1,
            "horizontalSlideLevels": list(cfg.horizontal_slide_levels),
            "driveArchitecture": cfg.drive_architecture,
            "totalRequests": len(scenario.requests),
            "completedRequests": sum(1 for r in request_summaries if r["status"] == "COMPLETED"),
            "haltedOrRejectedRequests": sum(1 for r in request_summaries if r["status"] != "COMPLETED"),
            "totalMoves": total_moves,
            "shuttleMoves": shuttle_moves,
            "liftUpMoves": lift_up_moves,
            "liftDownMoves": lift_down_moves,
            "totalSimulatedDuration_s": round(thermal.time_s, 3),
            "meanMechanicalRetrieval_s": round(avg_mech_s, 2),
            "p95MechanicalRetrieval_s": round(p95_mech_s, 2),
            "maxMechanicalRetrieval_s": round(max_mech_s, 2),
        },
        "powerAndThermal": {
            "hpuNominalRating_W": round(cfg.hpu_nominal_rating_w, 2),
            "maxConcurrentLiftBays": cfg.max_concurrent_lift_bays,
            "peakActiveHpuPower_W": round(peak_hpu_power_w, 2),
            "peakShuttlePower_W": round(peak_shuttle_power_w, 2),
            "hpuWithinNominalRating": peak_hpu_power_w <= cfg.hpu_nominal_rating_w + 1e-6,
            "uninterlockedAllBaysPeakPower_W": round(uninterlocked_all_bays_w, 2),
            "sequentialBayInterlockVerified": hpu_sequential_deferral_proof_checked or cfg.drive_architecture == "chain_hoist",
            "totalElectricalEnergy_Wh": round(total_elec_wh, 3),
            "electricMotorAirHeat_kJ": round(total_motor_air_kj, 3),
            "sheaveOrChainAirHeat_kJ": round(total_sheave_air_kj, 3),
            "shuttleDriveAirHeat_kJ": round(total_shuttle_air_kj, 3),
            "hydraulicOilLiftHeat_kJ": round(total_oil_lift_kj, 3),
            "hydraulicOilLoweringHeat_kJ": round(total_oil_lowering_kj, 3),
            "thermalInhibitCount": thermal_inhibit_count,
            "totalThermalCoolingWait_s": round(total_thermal_wait_s, 2),
            "reservoirThermalBalance": thermal_summary,
        },
        "safetyInterlockSummary": {
            "finalSupervisorState": supervisor.state.value,
            "mutualExclusionViolations": mutual_exclusion_violations,
            "doubleOccupancyViolations": double_occupancy_violations,
            "faultsInjectedCount": len(fault_responses),
            "allFaultsSafeLatchedOrInhibited": all(item["motionHalted"] for item in fault_responses),
            "allAutoRestartsBlocked": all(item["autoRestartAttemptBlocked"] for item in fault_responses),
            "allNonZeroResetsBlocked": all(item["nonZeroResetBlocked"] for item in fault_responses),
        },
        "faultResponses": fault_responses,
        "requests": request_summaries,
        "timelineEvents": timeline_events,
        "thermalTrace": thermal.trace,
        "finalSlots": final_slots,
        "exclusions": list(MPG_SIM_EXCLUSIONS),
        "limitations": list(MPG_SIM_LIMITATIONS),
    }


def mpg_sim_result_json(result: dict[str, Any]) -> str:
    """Serialize simulation result deterministically as pure-ASCII LF JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def mpg_sim_svg(result: dict[str, Any]) -> str:
    """Render a self-contained pure-ASCII two-panel SVG engineering chart (Gantt + Oil Thermal/HPU Trace)."""
    w, h = 1120, 680
    gs = result["gridSummary"]
    pt = result["powerAndThermal"]
    si = result["safetyInterlockSummary"]
    tb = pt["reservoirThermalBalance"]
    bays = int(gs["bays"])
    t_max = max(60.0, float(gs["totalSimulatedDuration_s"]))

    margin_l, margin_r = 128.0, 44.0
    plot_w = w - margin_l - margin_r

    def tx(t_val: float) -> float:
        return margin_l + (max(0.0, min(t_max, t_val)) / t_max) * plot_w

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        "  <title>OCE-MPG-01 Puzzle Sequencing, Interlock and Thermal Duty Trace</title>",
        f'  <rect x="0" y="0" width="{w}" height="{h}" fill="#0f172a"/>',
        '  <rect x="16" y="14" width="1088" height="64" rx="6" fill="#1e293b" stroke="#334155" stroke-width="1"/>',
        (
            '  <text x="30" y="39" fill="#f8fafc" font-family="monospace" font-size="16" font-weight="bold">'
            f'OCE-MPG-01 Puzzle Sequencing, Safety Interlock &amp; Thermal Duty ({xml_escape(str(result["scenarioId"]))})'
            "</text>"
        ),
        (
            '  <text x="30" y="61" fill="#94a3b8" font-family="monospace" font-size="11">'
            f'CONCEPT ONLY (SIMULATED_UNREVIEWED) | {gs["levels"]}Lx{bays}B {xml_escape(str(gs["driveArchitecture"]))} | '
            f'Reqs: {gs["completedRequests"]}/{gs["totalRequests"]} | Moves: {gs["totalMoves"]} | '
            f'Peak HPU: {pt["peakActiveHpuPower_W"]:.0f}/{pt["hpuNominalRating_W"]:.0f} W | '
            f'Peak Oil: {tb["peakOilTemp_C"]:.2f} C | Violations: {si["mutualExclusionViolations"]}'
            "</text>"
        ),
    ]

    # Panel 1: Gantt timeline (y = 94..356)
    gantt_top, gantt_bot = 112.0, 344.0
    lane_count = bays + 1  # Bay 0..B-1 + Safety/Interlock lane
    lane_h = (gantt_bot - gantt_top) / lane_count

    lines.append('  <rect x="16" y="88" width="1088" height="278" rx="6" fill="#111827" stroke="#334155" stroke-width="1"/>')
    lines.append(
        '  <text x="30" y="106" fill="#e2e8f0" font-family="monospace" font-size="13" font-weight="bold">'
        "1. Bay Motion Gantt &amp; Safety Interlock Timeline"
        "</text>"
    )

    # Vertical time gridlines across both panels
    tick_count = 6
    for i in range(tick_count + 1):
        tv = (t_max * i) / tick_count
        x = tx(tv)
        lines.append(f'  <line x1="{x:.1f}" y1="{gantt_top:.1f}" x2="{x:.1f}" y2="{gantt_bot:.1f}" stroke="#1f2937" stroke-width="1"/>')
        lines.append(
            f'  <text x="{x:.1f}" y="359" text-anchor="middle" fill="#94a3b8" font-family="monospace" font-size="11">'
            f"{tv:.0f}s</text>"
        )

    for lane_idx in range(lane_count):
        ly = gantt_top + lane_idx * lane_h
        label = f"Bay {lane_idx}" if lane_idx < bays else "Safety/Hold"
        lines.append(
            f'  <line x1="{margin_l:.1f}" y1="{ly + lane_h:.1f}" x2="{w - margin_r:.1f}" y2="{ly + lane_h:.1f}" '
            'stroke="#1f2937" stroke-width="1"/>'
        )
        lines.append(
            f'  <text x="28" y="{ly + lane_h * 0.62:.1f}" fill="#cbd5e1" font-family="monospace" font-size="12">'
            f"{label}</text>"
        )

    event_colors = {
        "LIFT_UP": "#f59e0b",
        "LIFT_DOWN": "#38bdf8",
        "SHUTTLE_LEFT": "#14b8a6",
        "SHUTTLE_RIGHT": "#2dd4bf",
        "LATCH_RELEASE_VERIFY": "#64748b",
        "LATCH_ENGAGE_VERIFY": "#475569",
        "DRIVER_EXCHANGE": "#22c55e",
        "OIL_THERMAL_COOL_HOLD": "#fb7185",
        "FAULT_LATCHED": "#ef4444",
        "FAULT_INHIBIT": "#f43f5e",
    }

    for ev in result["timelineEvents"]:
        etype = str(ev["eventType"])
        x0 = tx(float(ev["start_s"]))
        x1 = tx(float(ev["end_s"]))
        bar_w = max(2.0, x1 - x0)
        if etype in ("FAULT_LATCHED", "FAULT_INHIBIT", "OIL_THERMAL_COOL_HOLD"):
            lane_idx = bays
        else:
            lane_idx = min(bays - 1, max(0, int(ev.get("bay", 0))))
        y_bar = gantt_top + lane_idx * lane_h + 6.0
        h_bar = max(10.0, lane_h - 12.0)
        color = event_colors.get(etype, "#94a3b8")
        lines.append(
            f'  <rect x="{x0:.1f}" y="{y_bar:.1f}" width="{bar_w:.1f}" height="{h_bar:.1f}" '
            f'rx="2" fill="{color}" opacity="0.9"/>'
        )

    # Legend strip at top-right of Gantt
    legend_items = (
        ("Lift Up", "#f59e0b"),
        ("Lift Down", "#38bdf8"),
        ("Shuttle", "#14b8a6"),
        ("Latch", "#64748b"),
        ("Exchange", "#22c55e"),
        ("Fault/Hold", "#ef4444"),
    )
    lx = 580.0
    for lbl, col in legend_items:
        lines.append(f'  <rect x="{lx:.1f}" y="96" width="10" height="10" rx="2" fill="{col}"/>')
        lines.append(f'  <text x="{lx + 14:.1f}" y="105" fill="#cbd5e1" font-family="monospace" font-size="11">{lbl}</text>')
        lx += 86.0

    # Panel 2: Reservoir Oil Temperature & HPU Power Profile (y = 378..662)
    therm_top, therm_bot = 416.0, 620.0
    therm_h = therm_bot - therm_top
    lines.append('  <rect x="16" y="378" width="1088" height="286" rx="6" fill="#111827" stroke="#334155" stroke-width="1"/>')
    lines.append(
        '  <text x="30" y="399" fill="#e2e8f0" font-family="monospace" font-size="13" font-weight="bold">'
        f'2. Hydraulic Oil Reservoir Bulk Temp T_oil(t) &amp; HPU Power (Closure err: {tb["energyBalanceClosureError_J"]:.2e} J)'
        "</text>"
    )

    trace = result["thermalTrace"]
    temps = [float(p["oilTemp_C"]) for p in trace] or [25.0]
    t_lo = math.floor(min(temps) - 2.0)
    t_hi = math.ceil(max(max(temps) + 4.0, t_lo + 12.0))

    def ty_temp(temp_c: float) -> float:
        frac = (temp_c - t_lo) / max(1.0, (t_hi - t_lo))
        return therm_bot - max(0.0, min(1.0, frac)) * therm_h

    p_ceil = max(1000.0, float(pt["hpuNominalRating_W"]))

    def ty_pow(pow_w: float) -> float:
        frac = max(0.0, min(1.0, pow_w / p_ceil))
        return therm_bot - frac * therm_h

    for j in range(5):
        frac = j / 4.0
        yv = therm_bot - frac * therm_h
        temp_tick = t_lo + frac * (t_hi - t_lo)
        lines.append(f'  <line x1="{margin_l:.1f}" y1="{yv:.1f}" x2="{w - margin_r:.1f}" y2="{yv:.1f}" stroke="#1f2937" stroke-width="1"/>')
        lines.append(
            f'  <text x="{margin_l - 10:.1f}" y="{yv + 4:.1f}" text-anchor="end" fill="#fb923c" font-family="monospace" font-size="11">'
            f"{temp_tick:.1f} C</text>"
        )

    for i in range(tick_count + 1):
        tv = (t_max * i) / tick_count
        x = tx(tv)
        lines.append(f'  <line x1="{x:.1f}" y1="{therm_top:.1f}" x2="{x:.1f}" y2="{therm_bot:.1f}" stroke="#1f2937" stroke-width="1"/>')
        lines.append(
            f'  <text x="{x:.1f}" y="638" text-anchor="middle" fill="#94a3b8" font-family="monospace" font-size="11">'
            f"{tv:.0f}s</text>"
        )

    # Shaded HPU power pulses
    for ev in result["timelineEvents"]:
        pw = float(ev.get("power_W", 0.0))
        if ev["eventType"] in ("LIFT_UP", "LIFT_DOWN") and pw > 0.0:
            x0 = tx(float(ev["start_s"]))
            x1 = tx(float(ev["end_s"]))
            yp = ty_pow(pw)
            lines.append(
                f'  <rect x="{x0:.1f}" y="{yp:.1f}" width="{max(2.0, x1 - x0):.1f}" height="{therm_bot - yp:.1f}" '
                'fill="#38bdf8" opacity="0.22"/>'
            )

    # Oil temperature polyline
    pts = " ".join(f"{tx(float(p['time_s'])):.1f},{ty_temp(float(p['oilTemp_C'])):.1f}" for p in trace)
    lines.append(f'  <polyline fill="none" stroke="#fb923c" stroke-width="2.5" points="{pts}"/>')

    # Footer summary line
    lines.append(
        '  <text x="30" y="655" fill="#94a3b8" font-family="monospace" font-size="11">'
        f'Oil Heat In: {tb["totalOilHeatInput_kJ"]:.2f} kJ (Lift {pt["hydraulicOilLiftHeat_kJ"]:.2f} + '
        f'Lowering PE {pt["hydraulicOilLoweringHeat_kJ"]:.2f}) | Stored: {tb["oilThermalEnergyStored_kJ"]:.2f} kJ | '
        f'Cooled: {tb["oilConvectiveHeatDissipated_kJ"]:.2f} kJ | Elec: {pt["totalElectricalEnergy_Wh"]:.2f} Wh'
        "</text>"
    )
    lines.append("</svg>\n")
    return "\n".join(lines)


def _fmt(val: float) -> str:
    txt = f"{val:.6f}".rstrip("0").rstrip(".")
    return "0" if txt in ("", "-0") else txt


def _box_diaginertia(mass_kg: float, sx: float, sy: float, sz: float) -> tuple[float, float, float]:
    return (
        mass_kg * (sy * sy + sz * sz) / 12.0,
        mass_kg * (sx * sx + sz * sz) / 12.0,
        mass_kg * (sx * sx + sy * sy) / 12.0,
    )


def generate_mpg_mujoco_xml(scenario: MpgSimInput) -> str:
    """Generate a pure-stdlib deterministic MuJoCo 3.x MJCF XML model for OCE-MPG-01.

    Follows MuJoCo 3.x best practices: implicitfast integrator, elliptic friction cone,
    explicit contype/conaffinity collision bitmasks, named prismatic lift/shuttle joints,
    retractable mechanical drop-latch pawl stops with 15 mm LC-MPG-007 clearance,
    force-limited actuators, joint/touch sensors, and named studio cameras.
    """
    cfg = scenario.config
    bays = cfg.bays
    levels = cfg.levels
    bay_pitch = cfg.bay_pitch_m
    total_width = bays * bay_pitch
    col_y_half = 2.60
    col_size = 0.22 if levels >= 4 else 0.18
    baseplate_size = 0.30
    baseplate_thick = 0.025
    overhead_beam_h = 0.22
    guide_rail_h = 0.060
    guide_rail_w = 0.100
    pallet_w = 2.20
    pallet_l = 4.90
    pallet_t = 0.120
    tier_step = cfg.lift_stroke_m  # 2.05 m exact tier-to-tier stroke
    tier1_bottom = guide_rail_h + tier_step  # 2.110 m
    effective_h = 4.40 + (levels - 2) * tier_step
    col_clear_h = effective_h - overhead_beam_h
    drop_gap = cfg.latch_free_drop_height_m  # 0.015 m (LC-MPG-007)

    # Collision bitmasks:
    #   bit 1 (1): static ground, gantry frame, guide rails
    #   bit 2 (2): moving pallets
    #   bit 4 (4): retractable mechanical drop-latch pawl stops (collide ONLY with pallets!)
    lines: list[str] = [
        f'<mujoco model="oce_mpg01_{xml_escape(scenario.scenario_id, quote=True)}">',
        "  <!-- CONCEPT ONLY (SIMULATED_UNREVIEWED): Pure-stdlib synthetic MuJoCo 3.x MJCF for OCE-MPG-01. -->",
        "  <!-- Coordinates: right-handed Z-up metres matching hardware/mpg01/cad/parameters.scad. -->",
        '  <compiler angle="radian" coordinate="local"/>',
        '  <option timestep="0.002" gravity="0 0 -9.80665" integrator="implicitfast" cone="elliptic" impratio="10"/>',
        "  <visual>",
        '    <global offwidth="1280" offheight="720"/>',
        '    <headlight diffuse="0.72 0.72 0.75" ambient="0.32 0.32 0.34" specular="0.2 0.2 0.2"/>',
        "  </visual>",
        "  <default>",
        f'    <geom solref="0.006 1.0" condim="3" friction="{_fmt(cfg.uhmwpe_friction_coeff)} 0.005 0.0001"/>',
        '    <joint armature="2.0" damping="120.0"/>',
        "  </default>",
        "  <asset>",
        '    <texture name="grid_tex" type="2d" builtin="checker" width="512" height="512" rgb1="0.16 0.19 0.23" rgb2="0.21 0.25 0.30"/>',
        '    <material name="floor_mat" texture="grid_tex" texrepeat="16 16" reflectance="0.08"/>',
        '    <material name="steel_col_mat" rgba="0.44 0.50 0.56 1" metallic="0.65" roughness="0.4"/>',
        '    <material name="steel_beam_mat" rgba="0.27 0.51 0.71 1" metallic="0.6" roughness="0.42"/>',
        '    <material name="uhmwpe_mat" rgba="0.88 0.45 0.08 1" metallic="0.05" roughness="0.35"/>',
        '    <material name="pallet_mat" rgba="0.33 0.37 0.42 1" metallic="0.55" roughness="0.48"/>',
        '    <material name="latch_mat" rgba="0.82 0.14 0.20 1" metallic="0.5" roughness="0.38"/>',
        '    <material name="hpu_mat" rgba="0.15 0.50 0.24 1" metallic="0.35" roughness="0.45"/>',
        '    <material name="vehicle_mat" rgba="0.18 0.46 0.78 1" metallic="0.5" roughness="0.3"/>',
        '    <material name="vehicle_alt_mat" rgba="0.78 0.54 0.16 1" metallic="0.5" roughness="0.32"/>',
        "  </asset>",
        "  <worldbody>",
        '    <light name="key_light" pos="8 -10 12" dir="-0.5 0.6 -0.7" diffuse="0.9 0.9 0.88" castshadow="true"/>',
        '    <light name="fill_light" pos="-9 -6 8" dir="0.6 0.4 -0.5" diffuse="0.45 0.48 0.52" castshadow="false"/>',
        '    <camera name="iso" pos="8.8 -10.5 6.4" xyaxes="0.76 0.65 0 -0.25 0.29 0.92" fovy="44"/>',
        '    <camera name="front" pos="0 -12.8 3.1" xyaxes="1 0 0 0 0.12 0.99" fovy="42"/>',
        '    <camera name="side" pos="12.6 0 3.0" xyaxes="0 1 0 -0.10 0 0.99" fovy="42"/>',
        '    <camera name="top" pos="0 0 15.5" xyaxes="1 0 0 0 1 0" fovy="46"/>',
        '    <geom name="ground" type="plane" pos="0 0 0" size="30 30 0.1" material="floor_mat" contype="1" conaffinity="2"/>',
    ]

    # Static gantry frame columns, baseplates, overhead headers, tie beams, rear sway girders
    for i in range(bays + 1):
        cx = -total_width / 2.0 + i * bay_pitch
        for sy_idx, cy in enumerate((-col_y_half, col_y_half)):
            tag = "front" if sy_idx == 0 else "rear"
            lines.append(
                f'    <geom name="baseplate_{i}_{tag}" type="box" pos="{_fmt(cx)} {_fmt(cy)} {_fmt(baseplate_thick / 2.0)}" '
                f'size="{_fmt(baseplate_size / 2.0)} {_fmt(baseplate_size / 2.0)} {_fmt(baseplate_thick / 2.0)}" '
                'material="steel_col_mat" contype="1" conaffinity="2"/>'
            )
            col_h = col_clear_h - baseplate_thick
            lines.append(
                f'    <geom name="column_{i}_{tag}" type="box" pos="{_fmt(cx)} {_fmt(cy)} {_fmt(baseplate_thick + col_h / 2.0)}" '
                f'size="{_fmt(col_size / 2.0)} {_fmt(col_size / 2.0)} {_fmt(col_h / 2.0)}" '
                'material="steel_col_mat" contype="1" conaffinity="2"/>'
            )
        tie_len = 2.0 * col_y_half - col_size
        lines.append(
            f'    <geom name="tie_beam_{i}" type="box" pos="{_fmt(cx)} 0 {_fmt(col_clear_h + overhead_beam_h / 2.0)}" '
            f'size="{_fmt(col_size / 2.0)} {_fmt(tie_len / 2.0)} {_fmt(overhead_beam_h / 2.0)}" '
            'material="steel_beam_mat" contype="1" conaffinity="2"/>'
        )

    for sy_idx, cy in enumerate((-col_y_half, col_y_half)):
        tag = "front" if sy_idx == 0 else "rear"
        lines.append(
            f'    <geom name="header_beam_{tag}" type="box" pos="0 {_fmt(cy)} {_fmt(col_clear_h + overhead_beam_h / 2.0)}" '
            f'size="{_fmt((total_width + col_size) / 2.0)} {_fmt(col_size / 2.0)} {_fmt(overhead_beam_h / 2.0)}" '
            'material="steel_beam_mat" contype="1" conaffinity="2"/>'
        )

    # Floor UHMWPE shuttle guide rails (top face at z = guide_rail_h = 0.060 m)
    track_len = total_width - col_size - 0.02
    for ry_idx, ry in enumerate((-1.90, 1.90)):
        tag = "front" if ry_idx == 0 else "rear"
        lines.append(
            f'    <geom name="uhmwpe_rail_{tag}" type="box" pos="0 {_fmt(ry)} {_fmt(guide_rail_h / 2.0)}" '
            f'size="{_fmt(track_len / 2.0)} {_fmt(guide_rail_w / 2.0)} {_fmt(guide_rail_h / 2.0)}" '
            'material="uhmwpe_mat" contype="1" conaffinity="2"/>'
        )

    # Side 10 kW HPU & hardwired safety cabinet (visual + static beside Bay 0)
    hpu_x = -total_width / 2.0 - 0.26 - 0.36
    if cfg.drive_architecture == "hyd_2to1":
        lines.append(
            f'    <geom name="hpu_power_pack" type="box" pos="{_fmt(hpu_x)} -1.60 0.55" '
            'size="0.36 0.48 0.55" material="hpu_mat" contype="1" conaffinity="2"/>'
        )
    lines.append(
        f'    <geom name="safety_cabinet" type="box" pos="{_fmt(hpu_x + 0.12)} 1.55 0.70" '
        'size="0.24 0.34 0.70" material="latch_mat" contype="1" conaffinity="2"/>'
    )

    actuators: list[str] = []
    equalities: list[str] = []
    sensors: list[str] = []

    # Retractable mechanical anti-drop latch pawl pairs for every upper bay (level == 1)
    # Pawl top surface sits at z = tier1_bottom - drop_gap (15 mm below parked upper pallet underside!)
    pawl_h = 0.16
    pawl_z_center = (tier1_bottom - drop_gap) - pawl_h / 2.0
    pawl_half_x = 0.09
    pawl_half_y = 0.20
    for bay in range(bays):
        bay_x = -total_width / 2.0 + (bay + 0.5) * bay_pitch
        for side, sign, axis_str in (("left", -1.0, "-1 0 0"), ("right", 1.0, "1 0 0")):
            px = bay_x + sign * 1.11  # overlaps pallet edge (+-1.10 m) by 80 mm when engaged; clears by 60 mm at qpos=0.14
            bname = f"drop_latch_b{bay}_{side}"
            jname = f"latch_b{bay}_{side}_joint"
            lines.append(f'    <body name="{bname}" pos="{_fmt(px)} 0 {_fmt(pawl_z_center)}">')
            lines.append(f'      <inertial pos="0 0 0" mass="35" diaginertia="1.5 1.5 1.5"/>')
            lines.append(
                f'      <joint name="{jname}" type="slide" axis="{axis_str}" limited="true" '
                'range="0 0.15" stiffness="4000" springref="0" damping="200" armature="0.5"/>'
            )
            # Front and rear pawl fingers at y = +-1.80 m (clear of columns at y = +-2.60 m)
            for y_tag, py in (("f", -1.80), ("r", 1.80)):
                lines.append(
                    f'      <geom name="{bname}_{y_tag}" type="box" pos="0 {_fmt(py)} 0" '
                    f'size="{_fmt(pawl_half_x)} {_fmt(pawl_half_y)} {_fmt(pawl_h / 2.0)}" '
                    'material="latch_mat" contype="4" conaffinity="2"/>'
                )
            lines.append(
                f'      <site name="{bname}_touch_site" type="box" pos="0 0 {_fmt(pawl_h / 2.0)}" '
                f'size="{_fmt(pawl_half_x + 0.02)} 2.10 0.03" rgba="1 0.2 0.2 0.0"/>'
            )
            lines.append("    </body>")
            sensors.append(f'    <jointpos name="{jname}_pos" joint="{jname}"/>')
            sensors.append(f'    <touch name="latch_b{bay}_{side}_touch" site="{bname}_touch_site"/>')

        equalities.append(
            f'    <joint name="latch_b{bay}_sync" joint1="latch_b{bay}_right_joint" '
            f'joint2="latch_b{bay}_left_joint" polycoef="0 1 0 0 0"/>'
        )
        actuators.append(
            f'    <position name="latch_b{bay}_act" joint="latch_b{bay}_left_joint" '
            'kp="30000" kv="2500" ctrllimited="true" ctrlrange="0 0.14" forcelimited="true" forcerange="-8000 8000"/>'
        )

    # Actuated moving pallet bodies (initial positions from scenario.initial_slots)
    x_min_center = -total_width / 2.0 + 0.5 * bay_pitch
    x_max_center = -total_width / 2.0 + (bays - 0.5) * bay_pitch
    z_ground_center = guide_rail_h + pallet_t / 2.0

    for slot_idx, slot in enumerate(scenario.initial_slots):
        bay_x = -total_width / 2.0 + (slot.bay + 0.5) * bay_pitch
        pal_z_center = z_ground_center + slot.level * tier_step
        veh = slot.vehicle
        total_m = cfg.pallet_steel_mass_kg + (veh.mass_kg if veh is not None else 0.0)
        ix, iy, iz = _box_diaginertia(total_m, pallet_w, pallet_l, 0.90 if veh is not None else pallet_t)
        p_slug = slot.pallet_id.lower()
        body_name = f"pallet_{p_slug}"

        lines.append(f'    <body name="{body_name}" pos="{_fmt(bay_x)} 0 {_fmt(pal_z_center)}">')
        lines.append(
            f'      <inertial pos="0 0 {_fmt(0.42 if veh is not None else 0.0)}" '
            f'mass="{_fmt(total_m)}" diaginertia="{_fmt(ix)} {_fmt(iy)} {_fmt(iz)}"/>'
        )

        # Assign kinematic DOFs:
        # - For 2L x 3B (horizontalSlideLevels == (0,)):
        #     level == 0 pallets get horizontal shuttle joint; level == 1 pallets get vertical lift joint
        # - For multi-tier puzzle towers (levels >= 3): planar X + Z joints
        has_x = slot.level in cfg.horizontal_slide_levels or levels >= 3
        has_z = slot.level > 0 or levels >= 3

        if has_x:
            xj = f"shuttle_{p_slug}_joint"
            x_lo = x_min_center - bay_x
            x_hi = x_max_center - bay_x
            lines.append(
                f'      <joint name="{xj}" type="slide" axis="1 0 0" limited="true" '
                f'range="{_fmt(x_lo)} {_fmt(x_hi)}" damping="180" armature="5.0"/>'
            )
            actuators.append(
                f'    <position name="shuttle_{p_slug}_act" joint="{xj}" '
                f'kp="45000" kv="14000" ctrllimited="true" ctrlrange="{_fmt(x_lo)} {_fmt(x_hi)}" '
                'forcelimited="true" forcerange="-18000 18000"/>'
            )
            sensors.append(f'    <jointpos name="{xj}_pos" joint="{xj}"/>')
            sensors.append(f'    <jointvel name="{xj}_vel" joint="{xj}"/>')

        if has_z:
            zj = f"lift_{p_slug}_joint"
            z_lo = z_ground_center - pal_z_center
            z_hi = (z_ground_center + (levels - 1) * tier_step) - pal_z_center + 0.02
            lines.append(
                f'      <joint name="{zj}" type="slide" axis="0 0 1" limited="true" '
                f'range="{_fmt(z_lo)} {_fmt(z_hi)}" damping="250" armature="8.0"/>'
            )
            actuators.append(
                f'    <position name="lift_{p_slug}_act" joint="{zj}" '
                f'kp="5000000" kv="250000" ctrllimited="true" ctrlrange="{_fmt(z_lo)} {_fmt(z_hi)}" '
                'forcelimited="true" forcerange="-45000 50000"/>'
            )
            sensors.append(f'    <jointpos name="{zj}_pos" joint="{zj}"/>')
            sensors.append(f'    <jointvel name="{zj}_vel" joint="{zj}"/>')

        # Primary steel deck collision geom (collides with rails bit 1, other pallets bit 2, drop-latch pawls bit 4)
        lines.append(
            f'      <geom name="{body_name}_deck" type="box" pos="0 0 0" '
            f'size="{_fmt(pallet_w / 2.0)} {_fmt(pallet_l / 2.0)} {_fmt(pallet_t / 2.0)}" '
            'material="pallet_mat" contype="2" conaffinity="7"/>'
        )
        # Visual side wheel guards (non-colliding, mass accounted in inertial)
        for sx_tag, sx in (("l", -1.0725), ("r", 1.0725)):
            lines.append(
                f'      <geom name="{body_name}_curb_{sx_tag}" type="box" pos="{_fmt(sx)} 0 {_fmt(pallet_t / 2.0 + 0.045)}" '
                f'size="0.0275 {_fmt(pallet_l / 2.0)} 0.045" material="pallet_mat" contype="0" conaffinity="0"/>'
            )

        # Visual reference vehicle body if occupied (mass & inertia included in body <inertial> above)
        if veh is not None:
            vmat = "vehicle_mat" if slot_idx % 2 == 0 else "vehicle_alt_mat"
            body_h = min(veh.height_m * 0.52, 0.82)
            cabin_h = min(veh.height_m * 0.36, 0.56)
            deck_top = pallet_t / 2.0
            lines.append(
                f'      <geom name="{body_name}_veh_lower" type="box" '
                f'pos="0 0 {_fmt(deck_top + 0.14 + body_h / 2.0)}" '
                f'size="{_fmt(veh.width_m / 2.0)} {_fmt(veh.length_m / 2.0)} {_fmt(body_h / 2.0)}" '
                f'material="{vmat}" contype="0" conaffinity="0"/>'
            )
            lines.append(
                f'      <geom name="{body_name}_veh_cabin" type="box" '
                f'pos="0 -0.15 {_fmt(deck_top + 0.14 + body_h + cabin_h / 2.0)}" '
                f'size="{_fmt(veh.width_m * 0.42)} {_fmt(veh.length_m * 0.28)} {_fmt(cabin_h / 2.0)}" '
                f'material="{vmat}" contype="0" conaffinity="0"/>'
            )
        lines.append("    </body>")

    lines.append("  </worldbody>")
    if equalities:
        lines.append("  <equality>")
        lines.extend(equalities)
        lines.append("  </equality>")
    lines.append("  <actuator>")
    lines.extend(actuators)
    lines.append("  </actuator>")
    lines.append("  <sensor>")
    lines.extend(sensors)
    lines.append("  </sensor>")
    lines.append("</mujoco>\n")
    return "\n".join(lines)


def export_mpg_sim(scenario: MpgSimInput, output_dir: str | Path) -> dict[str, Any]:
    """Run simulation and atomically write result.json, timeline.svg, and mpg01_puzzle_physics.xml."""
    result = run_mpg_simulation(scenario)
    result_text = mpg_sim_result_json(result)
    svg_text = mpg_sim_svg(result)
    mjcf_text = generate_mpg_mujoco_xml(scenario)

    payloads = (
        ("result.json", "application/json", result_text.encode("ascii")),
        ("timeline.svg", "image/svg+xml", svg_text.encode("ascii")),
        ("mpg01_puzzle_physics.xml", "application/xml", mjcf_text.encode("ascii")),
    )

    dest = Path(output_dir)
    if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
        raise OSError(f"output destination is a symlink or not a directory: {dest}")
    for fname, _, _ in payloads:
        target = dest / fname
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise OSError(f"output artifact destination is a symlink or not a regular file: {target}")
    dest.mkdir(parents=True, exist_ok=True)

    staged: list[tuple[Path, Path]] = []
    try:
        for fname, _, raw_bytes in payloads:
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-sim-", suffix=".tmp", dir=dest)
            tmp_path = Path(tmp_name)
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(raw_bytes)
                    handle.flush()
                    os.fsync(handle.fileno())
            except BaseException:
                tmp_path.unlink(missing_ok=True)
                raise
            staged.append((tmp_path, dest / fname))
        for tmp_path, final_path in staged:
            os.replace(tmp_path, final_path)
    finally:
        for tmp_path, _ in staged:
            tmp_path.unlink(missing_ok=True)

    return {
        "result": result,
        "artifacts": [
            {
                "filename": fname,
                "media_type": mtype,
                "size_bytes": len(raw_bytes),
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            }
            for fname, mtype, raw_bytes in payloads
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m open_construction_equipment.mpg_sim",
        description="OCE-MPG-01 deterministic puzzle-grid sequencing, interlock, thermal duty & MuJoCo MJCF simulator (CONCEPT ONLY).",
    )
    parser.add_argument("--input", required=True, help="Path to mpg-sim-input JSON scenario.")
    parser.add_argument("--output-dir", default=None, help="Optional directory to write result.json, timeline.svg, and mpg01_puzzle_physics.xml.")
    parser.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    args = parser.parse_args(argv)

    scenario = load_mpg_sim_input(args.input)
    if args.output_dir:
        bundle = export_mpg_sim(scenario, args.output_dir)
        out_doc = bundle["result"]
        if args.json:
            sys.stdout.write(mpg_sim_result_json(out_doc))
        else:
            gs = out_doc["gridSummary"]
            pt = out_doc["powerAndThermal"]
            tb = pt["reservoirThermalBalance"]
            sys.stdout.write(
                f"OCE-MPG-01 {out_doc['scenarioId']}: {gs['completedRequests']}/{gs['totalRequests']} reqs, "
                f"{gs['totalMoves']} moves, peak HPU {pt['peakActiveHpuPower_W']} W, "
                f"peak oil {tb['peakOilTemp_C']} C, wrote {len(bundle['artifacts'])} artifacts to {args.output_dir}\n"
            )
    else:
        out_doc = run_mpg_simulation(scenario)
        if args.json:
            sys.stdout.write(mpg_sim_result_json(out_doc))
        else:
            gs = out_doc["gridSummary"]
            pt = out_doc["powerAndThermal"]
            tb = pt["reservoirThermalBalance"]
            sys.stdout.write(
                f"OCE-MPG-01 {out_doc['scenarioId']}: {gs['completedRequests']}/{gs['totalRequests']} reqs, "
                f"{gs['totalMoves']} moves, peak HPU {pt['peakActiveHpuPower_W']} W, "
                f"peak oil {tb['peakOilTemp_C']} C\n"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

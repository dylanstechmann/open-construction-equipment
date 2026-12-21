# SPDX-License-Identifier: Apache-2.0
"""Deterministic electrical power, VFD/hard-stop, ISO 13855 light-curtain, sensor & safety-chain screen for OCE-MPG-01 (AN-MPG-005A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Derives governing mechanical,
hydraulic, shuttle, and cycle-duty parameters live from AN-MPG-001A (mpg_mechanics.py) and AN-MPG-003A
(mpg_detail.py) so electrical feeders, VFD braking/bleed timing, mechanical hard stops, ISO 13855
curtain setback, hardwired dual-channel safety-relay screens, and the 24-sensor validity matrix stay
numerically synchronized across IF-MPG-ELC-001, IF-MPG-ELC-002, IF-MPG-DAT-001, IF-MPG-SAF-001, and
IF-MPG-SAF-002.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false, and protectionSettingsStatus=TBD.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from html import escape as xml_escape
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

from .acms_io import check_anchored_parent_symlinks
from .config import ConfigError, _keys, _mapping, load_json
from .engineering import STANDARD_GRAVITY_MPS2
from .geohazard_rural import reject_private_location_data
from .mpg_detail import calculate_mpg_detail
from .mpg_mechanics import MpgMechanicsInput, calculate_mpg_mechanics

MPG_ELECTRICAL_ANALYSIS_ID = "AN-MPG-005A"
MPG_ELECTRICAL_ANALYSIS_TYPE = "MPG_ELECTRICAL_VFD_HARDSTOP_SENSOR_SAFETY_CHAIN_SCREEN"
MPG_ELECTRICAL_SCHEMA = "open-construction-equipment/mpg-electrical-result/1"
MPG_ELECTRICAL_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_ELECTRICAL_INPUT_REL = "examples/analysis/synthetic-mpg005-electrical.json"
MPG_ELECTRICAL_DRAWING_FILE = "DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg"
MPG_ELECTRICAL_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"
_SVG_HEADER = '<?xml version="1.0" encoding="ASCII"?>\n'
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR FABRICATION OR CERTIFICATION"

MPG_ELECTRICAL_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored electrical feeder, VFD braking/bleed, "
    "mechanical hard-stop, ISO 13855 light-curtain setback, dual-channel safety-relay, and 24-sensor "
    "validity concept screen for OCE-MPG-01; all protection settings, breaker trips, and PL/SIL "
    "certifications remain TBD, unmeasured, and unreleased."
)

MPG_ELECTRICAL_EXCLUSIONS = (
    "certified NEC / IEC 60204-1 / NFPA 79 panel short-circuit, arc-flash, and selective-coordination engineering",
    "IEC 61508 / ISO 13849 functional-safety PL/SIL validation, FMEDA, and accredited safety-relay certification",
    "physical timed stopping-distance testing under ISO 13855 and optical light-curtain beam-pattern certification",
    "physical VFD braking-resistor thermal chamber testing, EMC/RFI emissions compliance, and hard-stop crash tests",
    "permitting, electrical inspection sign-off, commissioning release, and commercial distribution",
)

MPG_ELECTRICAL_LIMITATIONS = (
    "All electrical, VFD, brake, hard-stop, light-curtain, and B10d inputs are synthetic concept screening values; protectionSettingsStatus remains TBD.",
    "Voltage-drop calculations use resistive 75 C annealed copper screening without cable reactance, ambient derating, or conduit fill factors.",
    "Hard-stop runaway impact assumes uniform elastomer buffer efficiency plus nameplate stall thrust without nonlinear structural FEA.",
    "Single-channel MTTFd, diagnostic coverage, and CCF figures are concept-level reliability arithmetic only and never constitute ISO 13849 certification.",
)

_TRACE_ID_RE = re.compile(r"^(?:DI|IF|HZ|SR|LC)-MPG-[A-Z0-9-]+$")
_ROOT_KEYS = (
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
    "protectionSettingsStatus",
    "syntheticNotice",
    "unitSystem",
    "coordinateConvention",
    "traceIds",
    "inputs",
)
_GROUP_KEYS = ("supply", "vfdAndHardStop", "safetyChainAndCurtain", "sensorDiagnostics")
_SUPPLY_KEYS = (
    "lineToLineVoltage_V",
    "supplyFrequency_Hz",
    "feederLength_m",
    "feederCopperArea_mm2",
    "hpuBranchLength_m",
    "hpuBranchCopperArea_mm2",
    "shuttleBranchLength_m",
    "shuttleBranchCopperArea_mm2",
    "copperResistivity75C_Ohm_m",
    "hpuPowerFactor",
    "shuttlePowerFactor",
    "auxControlLoad_W",
    "auxControlVoltage_V",
    "auxPsuRating_A",
    "hpuInrushDolMultiplier",
    "hpuInrushSoftStartMultiplier",
    "peBondMaxResistance_Ohm",
)
_VFD_KEYS = (
    "shuttleMotorNominalPower_W",
    "vfdDcBusNominal_V",
    "vfdDcBusChopperThreshold_V",
    "vfdDcBusCapacitance_uF",
    "vfdBleedResistance_kOhm",
    "vfdSafeTouchVoltage_V",
    "brakingResistor_Ohm",
    "brakingResistorContinuousRating_W",
    "lowFrictionFaultMu",
    "runawaySpeedFactor",
    "hardStopBufferStroke_m",
    "hardStopBufferEfficiency",
    "hardStopAnchorCount",
    "hardStopAnchorTensileArea_mm2",
    "hardStopAnchorUltimate_MPa",
    "floorSlopeTolerance_deg",
    "holdingBrakeStaticTorque_Nm",
)
_SAFETY_KEYS = (
    "curtainBeamResolution_mm",
    "curtainResponseTime_ms",
    "safetyRelayResponseTime_ms",
    "contactorDropTime_ms",
    "shuttleBrakeEngageTime_ms",
    "hydraulicValveCloseTime_ms",
    "entryApronSetback_mm",
    "approachSpeedK_mm_s",
    "vehicleEnvelopeLength_m",
    "vehicleEnvelopeWidth_m",
    "vehicleEnvelopeHeight_m",
    "loadCellAccuracy_pct",
    "safetyRelayB10dCycles",
    "contactorB10dCycles",
    "diagnosticCoverageAvg_pct",
    "commonCauseFailureScore",
)
_SENSOR_KEYS = (
    "debounceWindow_ms",
    "watchdogMarginFactor",
    "latchSwitchesCount",
    "liftEndSwitchesCount",
    "shuttleEndSwitchesCount",
    "slackChainSwitchesCount",
)


def _non_empty_ascii(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{label} must be a non-empty string")
    if not value.isascii():
        raise ConfigError(f"{label} must be pure ASCII")
    return value


def _strict_qty(
    obj: Any,
    label: str,
    expected_unit: str,
    top_trace_set: set[str],
    *,
    allow_zero: bool = False,
    integer_only: bool = False,
    max_val: float | None = None,
) -> float | int:
    mapping = _mapping(obj, label)
    _keys(mapping, {"value", "unit", "provenance"}, set(), label)
    unit = _non_empty_ascii(mapping["unit"], f"{label}.unit")
    if unit != expected_unit:
        raise ConfigError(f"{label}.unit must be {expected_unit!r}, got {unit!r}")
    val = mapping["value"]
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ConfigError(f"{label}.value must be a finite number")
    if integer_only and not isinstance(val, int):
        raise ConfigError(f"{label}.value must be an integer")
    try:
        fval = float(val)
    except OverflowError as exc:
        raise ConfigError(f"{label}.value is out of float range") from exc
    if not math.isfinite(fval):
        raise ConfigError(f"{label}.value must be finite")
    if allow_zero:
        if fval < 0.0:
            raise ConfigError(f"{label}.value must be >= 0")
    elif fval <= 0.0:
        raise ConfigError(f"{label}.value must be > 0")
    if max_val is not None and fval > max_val:
        raise ConfigError(f"{label}.value must be <= {max_val}")

    prov = _mapping(mapping["provenance"], f"{label}.provenance")
    _keys(prov, {"sourceType", "statement", "cadDerived", "ownerSupplied", "traceIds"}, set(), f"{label}.provenance")
    if prov["sourceType"] != "SYNTHETIC_AGENT_AUTHORED":
        raise ConfigError(f"{label}.provenance.sourceType must be SYNTHETIC_AGENT_AUTHORED")
    _non_empty_ascii(prov["statement"], f"{label}.provenance.statement")
    if prov["cadDerived"] is not False:
        raise ConfigError(f"{label}.provenance.cadDerived must be false")
    if prov["ownerSupplied"] is not False:
        raise ConfigError(f"{label}.provenance.ownerSupplied must be false")
    ptids = prov["traceIds"]
    if not isinstance(ptids, list) or not ptids:
        raise ConfigError(f"{label}.provenance.traceIds must be a non-empty list")
    seen_p: set[str] = set()
    for tid in ptids:
        ts = _non_empty_ascii(tid, f"{label}.provenance.traceIds item")
        if ts in seen_p:
            raise ConfigError(f"{label}.provenance.traceIds has duplicate {ts}")
        if ts not in top_trace_set:
            raise ConfigError(f"{label}.provenance.traceIds references undeclared traceId: {ts}")
        seen_p.add(ts)
    return int(val) if integer_only else fval


@dataclass(frozen=True)
class MpgElectricalInput:
    input_sha256: str
    trace_ids: tuple[str, ...]
    # Supply
    line_to_line_voltage_v: float
    supply_frequency_hz: float
    feeder_length_m: float
    feeder_copper_area_mm2: float
    hpu_branch_length_m: float
    hpu_branch_copper_area_mm2: float
    shuttle_branch_length_m: float
    shuttle_branch_copper_area_mm2: float
    copper_resistivity_75c_ohm_m: float
    hpu_power_factor: float
    shuttle_power_factor: float
    aux_control_load_w: float
    aux_control_voltage_v: float
    aux_psu_rating_a: float
    hpu_inrush_dol_mult: float
    hpu_inrush_soft_start_mult: float
    pe_bond_max_resistance_ohm: float
    # VFD & hard stop
    shuttle_motor_nominal_power_w: float
    vfd_dc_bus_nominal_v: float
    vfd_dc_bus_chopper_v: float
    vfd_dc_bus_cap_uf: float
    vfd_bleed_res_kohm: float
    vfd_safe_touch_voltage_v: float
    braking_resistor_ohm: float
    braking_resistor_cont_w: float
    low_friction_fault_mu: float
    runaway_speed_factor: float
    hard_stop_buffer_stroke_m: float
    hard_stop_buffer_eff: float
    hard_stop_anchor_count: int
    hard_stop_anchor_area_mm2: float
    hard_stop_anchor_fu_mpa: float
    floor_slope_tolerance_deg: float
    holding_brake_static_torque_nm: float
    # Safety chain & light curtain
    curtain_beam_resolution_mm: float
    curtain_response_ms: float
    safety_relay_response_ms: float
    contactor_drop_ms: float
    shuttle_brake_engage_ms: float
    hydraulic_valve_close_ms: float
    entry_apron_setback_mm: float
    approach_speed_k_mm_s: float
    vehicle_envelope_length_m: float
    vehicle_envelope_width_m: float
    vehicle_envelope_height_m: float
    load_cell_accuracy_pct: float
    safety_relay_b10d_cycles: int
    contactor_b10d_cycles: int
    diagnostic_coverage_avg_pct: float
    common_cause_failure_score: int
    # Sensor diagnostics
    debounce_window_ms: float
    watchdog_margin_factor: float
    latch_switches_count: int
    lift_end_switches_count: int
    shuttle_end_switches_count: int
    slack_chain_switches_count: int


def load_mpg_electrical_input(path: str | Path) -> MpgElectricalInput:
    """Strictly load and validate an AN-MPG-005A electrical/safety input JSON file."""
    raw = load_json(path)
    doc = _mapping(raw, "mpg-electrical-input")
    # Scan every key/value for private location data while avoiding a false-positive key match on
    # the canonical analysis envelope key "coordinateConvention" (still scanning its string value).
    reject_private_location_data(
        {k: v for k, v in doc.items() if k != "coordinateConvention"},
        "mpg-electrical-input",
    )
    if "coordinateConvention" in doc:
        reject_private_location_data(doc["coordinateConvention"], "mpg-electrical-input.coordinateConvention")
    _keys(doc, set(_ROOT_KEYS), set(), "mpg-electrical-input")
    if raw["spdxLicenseIdentifier"] != "CERN-OHL-S-2.0":
        raise ConfigError("spdxLicenseIdentifier must be CERN-OHL-S-2.0")
    if raw["schemaVersion"] != "1.0.0":
        raise ConfigError("schemaVersion must be 1.0.0")
    if raw["platform"] != "OCE-MPG-01":
        raise ConfigError("platform must be OCE-MPG-01")
    if raw["analysisId"] != MPG_ELECTRICAL_ANALYSIS_ID:
        raise ConfigError(f"analysisId must be {MPG_ELECTRICAL_ANALYSIS_ID}")
    if raw["analysisType"] != MPG_ELECTRICAL_ANALYSIS_TYPE:
        raise ConfigError(f"analysisType must be {MPG_ELECTRICAL_ANALYSIS_TYPE}")
    if raw["analysisStatus"] != "AGENT_AUTHORED_UNREVIEWED":
        raise ConfigError("analysisStatus must be AGENT_AUTHORED_UNREVIEWED")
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
    if raw["protectionSettingsStatus"] != "TBD":
        raise ConfigError("protectionSettingsStatus must be TBD")
    _non_empty_ascii(raw["syntheticNotice"], "syntheticNotice")
    if raw["unitSystem"] != "SI":
        raise ConfigError("unitSystem must be SI")
    if raw["coordinateConvention"] != MPG_ELECTRICAL_COORDINATE_CONVENTION:
        raise ConfigError(f"coordinateConvention must be {MPG_ELECTRICAL_COORDINATE_CONVENTION}")

    tids = raw["traceIds"]
    if not isinstance(tids, list) or not tids:
        raise ConfigError("traceIds must be a non-empty list")
    top_trace_set: set[str] = set()
    for t in tids:
        ts = _non_empty_ascii(t, "traceIds item")
        if not _TRACE_ID_RE.match(ts):
            raise ConfigError(f"traceIds contains invalid OCE-MPG-01 register ID: {ts}")
        if ts in top_trace_set:
            raise ConfigError(f"duplicate traceId: {ts}")
        top_trace_set.add(ts)

    inputs = _mapping(raw["inputs"], "inputs")
    _keys(inputs, set(_GROUP_KEYS), set(), "inputs")
    sup = _mapping(inputs["supply"], "inputs.supply")
    vfd = _mapping(inputs["vfdAndHardStop"], "inputs.vfdAndHardStop")
    saf = _mapping(inputs["safetyChainAndCurtain"], "inputs.safetyChainAndCurtain")
    sen = _mapping(inputs["sensorDiagnostics"], "inputs.sensorDiagnostics")
    _keys(sup, set(_SUPPLY_KEYS), set(), "inputs.supply")
    _keys(vfd, set(_VFD_KEYS), set(), "inputs.vfdAndHardStop")
    _keys(saf, set(_SAFETY_KEYS), set(), "inputs.safetyChainAndCurtain")
    _keys(sen, set(_SENSOR_KEYS), set(), "inputs.sensorDiagnostics")

    v_ll = float(_strict_qty(sup["lineToLineVoltage_V"], "supply.lineToLineVoltage_V", "V", top_trace_set))
    f_hz = float(_strict_qty(sup["supplyFrequency_Hz"], "supply.supplyFrequency_Hz", "Hz", top_trace_set))
    l_fdr = float(_strict_qty(sup["feederLength_m"], "supply.feederLength_m", "m", top_trace_set))
    a_fdr = float(_strict_qty(sup["feederCopperArea_mm2"], "supply.feederCopperArea_mm2", "mm^2", top_trace_set))
    l_hpu = float(_strict_qty(sup["hpuBranchLength_m"], "supply.hpuBranchLength_m", "m", top_trace_set))
    a_hpu = float(_strict_qty(sup["hpuBranchCopperArea_mm2"], "supply.hpuBranchCopperArea_mm2", "mm^2", top_trace_set))
    l_sht = float(_strict_qty(sup["shuttleBranchLength_m"], "supply.shuttleBranchLength_m", "m", top_trace_set))
    a_sht = float(_strict_qty(sup["shuttleBranchCopperArea_mm2"], "supply.shuttleBranchCopperArea_mm2", "mm^2", top_trace_set))
    rho_cu = float(_strict_qty(sup["copperResistivity75C_Ohm_m"], "supply.copperResistivity75C_Ohm_m", "Ohm*m", top_trace_set))
    pf_hpu = float(_strict_qty(sup["hpuPowerFactor"], "supply.hpuPowerFactor", "1", top_trace_set, max_val=1.0))
    pf_sht = float(_strict_qty(sup["shuttlePowerFactor"], "supply.shuttlePowerFactor", "1", top_trace_set, max_val=1.0))
    p_aux = float(_strict_qty(sup["auxControlLoad_W"], "supply.auxControlLoad_W", "W", top_trace_set))
    v_aux = float(_strict_qty(sup["auxControlVoltage_V"], "supply.auxControlVoltage_V", "V", top_trace_set))
    i_psu = float(_strict_qty(sup["auxPsuRating_A"], "supply.auxPsuRating_A", "A", top_trace_set))
    k_dol = float(_strict_qty(sup["hpuInrushDolMultiplier"], "supply.hpuInrushDolMultiplier", "1", top_trace_set))
    k_soft = float(_strict_qty(sup["hpuInrushSoftStartMultiplier"], "supply.hpuInrushSoftStartMultiplier", "1", top_trace_set))
    if k_dol < k_soft:
        raise ConfigError("hpuInrushDolMultiplier must be >= hpuInrushSoftStartMultiplier")
    r_pe = float(_strict_qty(sup["peBondMaxResistance_Ohm"], "supply.peBondMaxResistance_Ohm", "Ohm", top_trace_set))

    p_sht_nom = float(_strict_qty(vfd["shuttleMotorNominalPower_W"], "vfdAndHardStop.shuttleMotorNominalPower_W", "W", top_trace_set))
    v_dc_nom = float(_strict_qty(vfd["vfdDcBusNominal_V"], "vfdAndHardStop.vfdDcBusNominal_V", "V", top_trace_set))
    v_dc_chop = float(_strict_qty(vfd["vfdDcBusChopperThreshold_V"], "vfdAndHardStop.vfdDcBusChopperThreshold_V", "V", top_trace_set))
    if v_dc_chop < v_dc_nom:
        raise ConfigError("vfdDcBusChopperThreshold_V must be >= vfdDcBusNominal_V")
    c_dc_uf = float(_strict_qty(vfd["vfdDcBusCapacitance_uF"], "vfdAndHardStop.vfdDcBusCapacitance_uF", "uF", top_trace_set))
    r_bleed_kohm = float(_strict_qty(vfd["vfdBleedResistance_kOhm"], "vfdAndHardStop.vfdBleedResistance_kOhm", "kOhm", top_trace_set))
    v_safe = float(_strict_qty(vfd["vfdSafeTouchVoltage_V"], "vfdAndHardStop.vfdSafeTouchVoltage_V", "V", top_trace_set))
    r_brk = float(_strict_qty(vfd["brakingResistor_Ohm"], "vfdAndHardStop.brakingResistor_Ohm", "Ohm", top_trace_set))
    p_brk_w = float(_strict_qty(vfd["brakingResistorContinuousRating_W"], "vfdAndHardStop.brakingResistorContinuousRating_W", "W", top_trace_set))
    mu_fault = float(_strict_qty(vfd["lowFrictionFaultMu"], "vfdAndHardStop.lowFrictionFaultMu", "1", top_trace_set, max_val=1.0))
    k_run = float(_strict_qty(vfd["runawaySpeedFactor"], "vfdAndHardStop.runawaySpeedFactor", "1", top_trace_set))
    if k_run < 1.0:
        raise ConfigError("runawaySpeedFactor must be >= 1.0")
    s_buf = float(_strict_qty(vfd["hardStopBufferStroke_m"], "vfdAndHardStop.hardStopBufferStroke_m", "m", top_trace_set))
    eta_buf = float(_strict_qty(vfd["hardStopBufferEfficiency"], "vfdAndHardStop.hardStopBufferEfficiency", "1", top_trace_set, max_val=1.0))
    n_anc = int(_strict_qty(vfd["hardStopAnchorCount"], "vfdAndHardStop.hardStopAnchorCount", "1", top_trace_set, integer_only=True))
    a_anc = float(_strict_qty(vfd["hardStopAnchorTensileArea_mm2"], "vfdAndHardStop.hardStopAnchorTensileArea_mm2", "mm^2", top_trace_set))
    fu_anc = float(_strict_qty(vfd["hardStopAnchorUltimate_MPa"], "vfdAndHardStop.hardStopAnchorUltimate_MPa", "MPa", top_trace_set))
    slope_deg = float(_strict_qty(vfd["floorSlopeTolerance_deg"], "vfdAndHardStop.floorSlopeTolerance_deg", "deg", top_trace_set, allow_zero=True, max_val=15.0))
    t_hold = float(_strict_qty(vfd["holdingBrakeStaticTorque_Nm"], "vfdAndHardStop.holdingBrakeStaticTorque_Nm", "N*m", top_trace_set))

    d_beam = float(_strict_qty(saf["curtainBeamResolution_mm"], "safetyChainAndCurtain.curtainBeamResolution_mm", "mm", top_trace_set))
    t_curt = float(_strict_qty(saf["curtainResponseTime_ms"], "safetyChainAndCurtain.curtainResponseTime_ms", "ms", top_trace_set))
    t_rel = float(_strict_qty(saf["safetyRelayResponseTime_ms"], "safetyChainAndCurtain.safetyRelayResponseTime_ms", "ms", top_trace_set))
    t_cont = float(_strict_qty(saf["contactorDropTime_ms"], "safetyChainAndCurtain.contactorDropTime_ms", "ms", top_trace_set))
    t_sbrk = float(_strict_qty(saf["shuttleBrakeEngageTime_ms"], "safetyChainAndCurtain.shuttleBrakeEngageTime_ms", "ms", top_trace_set))
    t_hvlv = float(_strict_qty(saf["hydraulicValveCloseTime_ms"], "safetyChainAndCurtain.hydraulicValveCloseTime_ms", "ms", top_trace_set))
    apron_mm = float(_strict_qty(saf["entryApronSetback_mm"], "safetyChainAndCurtain.entryApronSetback_mm", "mm", top_trace_set))
    k_app = float(_strict_qty(saf["approachSpeedK_mm_s"], "safetyChainAndCurtain.approachSpeedK_mm_s", "mm/s", top_trace_set))
    veh_l = float(_strict_qty(saf["vehicleEnvelopeLength_m"], "safetyChainAndCurtain.vehicleEnvelopeLength_m", "m", top_trace_set))
    veh_w = float(_strict_qty(saf["vehicleEnvelopeWidth_m"], "safetyChainAndCurtain.vehicleEnvelopeWidth_m", "m", top_trace_set))
    veh_h = float(_strict_qty(saf["vehicleEnvelopeHeight_m"], "safetyChainAndCurtain.vehicleEnvelopeHeight_m", "m", top_trace_set))
    lc_acc = float(_strict_qty(saf["loadCellAccuracy_pct"], "safetyChainAndCurtain.loadCellAccuracy_pct", "%", top_trace_set, max_val=25.0))
    b10d_rel = int(_strict_qty(saf["safetyRelayB10dCycles"], "safetyChainAndCurtain.safetyRelayB10dCycles", "1", top_trace_set, integer_only=True))
    b10d_cont = int(_strict_qty(saf["contactorB10dCycles"], "safetyChainAndCurtain.contactorB10dCycles", "1", top_trace_set, integer_only=True))
    dc_avg = float(_strict_qty(saf["diagnosticCoverageAvg_pct"], "safetyChainAndCurtain.diagnosticCoverageAvg_pct", "%", top_trace_set, allow_zero=True, max_val=100.0))
    ccf_score = int(_strict_qty(saf["commonCauseFailureScore"], "safetyChainAndCurtain.commonCauseFailureScore", "1", top_trace_set, integer_only=True, max_val=100))

    t_deb = float(_strict_qty(sen["debounceWindow_ms"], "sensorDiagnostics.debounceWindow_ms", "ms", top_trace_set))
    wd_fac = float(_strict_qty(sen["watchdogMarginFactor"], "sensorDiagnostics.watchdogMarginFactor", "1", top_trace_set))
    if wd_fac < 1.0:
        raise ConfigError("watchdogMarginFactor must be >= 1.0")
    n_lat = int(_strict_qty(sen["latchSwitchesCount"], "sensorDiagnostics.latchSwitchesCount", "1", top_trace_set, integer_only=True))
    n_lft = int(_strict_qty(sen["liftEndSwitchesCount"], "sensorDiagnostics.liftEndSwitchesCount", "1", top_trace_set, integer_only=True))
    n_sht = int(_strict_qty(sen["shuttleEndSwitchesCount"], "sensorDiagnostics.shuttleEndSwitchesCount", "1", top_trace_set, integer_only=True))
    n_slk = int(_strict_qty(sen["slackChainSwitchesCount"], "sensorDiagnostics.slackChainSwitchesCount", "1", top_trace_set, integer_only=True))

    canonical = json.dumps(raw, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return MpgElectricalInput(
        input_sha256=hashlib.sha256(canonical).hexdigest(),
        trace_ids=tuple(tids),
        line_to_line_voltage_v=v_ll,
        supply_frequency_hz=f_hz,
        feeder_length_m=l_fdr,
        feeder_copper_area_mm2=a_fdr,
        hpu_branch_length_m=l_hpu,
        hpu_branch_copper_area_mm2=a_hpu,
        shuttle_branch_length_m=l_sht,
        shuttle_branch_copper_area_mm2=a_sht,
        copper_resistivity_75c_ohm_m=rho_cu,
        hpu_power_factor=pf_hpu,
        shuttle_power_factor=pf_sht,
        aux_control_load_w=p_aux,
        aux_control_voltage_v=v_aux,
        aux_psu_rating_a=i_psu,
        hpu_inrush_dol_mult=k_dol,
        hpu_inrush_soft_start_mult=k_soft,
        pe_bond_max_resistance_ohm=r_pe,
        shuttle_motor_nominal_power_w=p_sht_nom,
        vfd_dc_bus_nominal_v=v_dc_nom,
        vfd_dc_bus_chopper_v=v_dc_chop,
        vfd_dc_bus_cap_uf=c_dc_uf,
        vfd_bleed_res_kohm=r_bleed_kohm,
        vfd_safe_touch_voltage_v=v_safe,
        braking_resistor_ohm=r_brk,
        braking_resistor_cont_w=p_brk_w,
        low_friction_fault_mu=mu_fault,
        runaway_speed_factor=k_run,
        hard_stop_buffer_stroke_m=s_buf,
        hard_stop_buffer_eff=eta_buf,
        hard_stop_anchor_count=n_anc,
        hard_stop_anchor_area_mm2=a_anc,
        hard_stop_anchor_fu_mpa=fu_anc,
        floor_slope_tolerance_deg=slope_deg,
        holding_brake_static_torque_nm=t_hold,
        curtain_beam_resolution_mm=d_beam,
        curtain_response_ms=t_curt,
        safety_relay_response_ms=t_rel,
        contactor_drop_ms=t_cont,
        shuttle_brake_engage_ms=t_sbrk,
        hydraulic_valve_close_ms=t_hvlv,
        entry_apron_setback_mm=apron_mm,
        approach_speed_k_mm_s=k_app,
        vehicle_envelope_length_m=veh_l,
        vehicle_envelope_width_m=veh_w,
        vehicle_envelope_height_m=veh_h,
        load_cell_accuracy_pct=lc_acc,
        safety_relay_b10d_cycles=b10d_rel,
        contactor_b10d_cycles=b10d_cont,
        diagnostic_coverage_avg_pct=dc_avg,
        common_cause_failure_score=ccf_score,
        debounce_window_ms=t_deb,
        watchdog_margin_factor=wd_fac,
        latch_switches_count=n_lat,
        lift_end_switches_count=n_lft,
        shuttle_end_switches_count=n_sht,
        slack_chain_switches_count=n_slk,
    )


def iso13855_intrusion_mm(beam_resolution_mm: float) -> tuple[float, str]:
    """Piecewise ISO 13855-style conceptual intrusion distance C(d) in mm."""
    if not math.isfinite(beam_resolution_mm) or beam_resolution_mm <= 0.0:
        raise ConfigError("curtainBeamResolution_mm must be finite and > 0")
    if beam_resolution_mm <= 14.0:
        return (0.0, "FINGER_LE_14MM")
    if beam_resolution_mm <= 40.0:
        return (8.0 * (beam_resolution_mm - 14.0), "HAND_14_TO_40MM")
    return (850.0, "ARM_GT_40MM")


def _dc_bus_bleed_time_s(v_init_v: float, v_safe_v: float, r_kohm: float, c_uf: float) -> float:
    if v_safe_v >= v_init_v:
        return 0.0
    rc_s = (r_kohm * 1_000.0) * (c_uf * 1e-6)
    return rc_s * math.log(v_init_v / v_safe_v)


def _three_phase_vdrop_pct(current_a: float, length_m: float, area_mm2: float, rho_ohm_m: float, v_ll: float) -> float:
    area_m2 = area_mm2 * 1e-6
    dv_v = math.sqrt(3.0) * current_a * length_m * (rho_ohm_m / area_m2)
    return 100.0 * dv_v / v_ll


def calculate_mpg_electrical(mech_model: MpgMechanicsInput, elec_model: MpgElectricalInput) -> dict[str, Any]:
    """Compute deterministic SI electrical, VFD/hard-stop, ISO 13855 curtain, safety-chain, and 24-sensor screens."""
    g = STANDARD_GRAVITY_MPS2
    mech = calculate_mpg_mechanics(mech_model)
    detail = calculate_mpg_detail(mech_model)
    mr = mech["results"]
    hl = mr["hydraulicLift"]
    hs = mr["horizontalShuttle"]["uhmwpePolymerGuides"]

    # 1. Mains feeder, motor branches, voltage drop & VFD DC-bus bleed (IF-MPG-ELC-001, HZ-MPG-009, SR-MPG-011)
    sqrt3_v = math.sqrt(3.0) * elec_model.line_to_line_voltage_v
    hpu_nameplate_el_w = mech_model.hpu_nominal_rating_w / mech_model.electric_motor_eff
    hpu_one_bay_el_w = float(hl["motorElectricalInputPower_W"])
    i_hpu_flc = hpu_nameplate_el_w / (sqrt3_v * elec_model.hpu_power_factor)
    i_hpu_dol = i_hpu_flc * elec_model.hpu_inrush_dol_mult
    i_hpu_soft = i_hpu_flc * elec_model.hpu_inrush_soft_start_mult

    # Shuttle nameplate electrical draw (assuming motor efficiency ~0.85 conceptual or mech_model.electric_motor_eff)
    shuttle_nameplate_el_w = elec_model.shuttle_motor_nominal_power_w / mech_model.electric_motor_eff
    i_shuttle_flc = shuttle_nameplate_el_w / (sqrt3_v * elec_model.shuttle_power_factor)
    shuttle_op_peak_w = float(hs["peakMotorElectricalPower_W"])

    aux_bus_i = elec_model.aux_control_load_w / elec_model.aux_control_voltage_v
    aux_headroom_pct = 100.0 * (elec_model.aux_psu_rating_a - aux_bus_i) / elec_model.aux_psu_rating_a
    # 1-phase/3-phase equivalent supply current for aux load on 400 V bus (conservative pf=0.90)
    i_aux_mains = elec_model.aux_control_load_w / (sqrt3_v * 0.90)

    # Connected nameplate (10 kW HPU + 2x 2.2 kW shuttles + aux) vs sequential interlock peak (HPU + 1 shuttle + aux)
    connected_total_w = hpu_nameplate_el_w + 2.0 * shuttle_nameplate_el_w + elec_model.aux_control_load_w
    seq_peak_w = hpu_nameplate_el_w + shuttle_nameplate_el_w + elec_model.aux_control_load_w
    seq_peak_i = i_hpu_flc + i_shuttle_flc + i_aux_mains

    fdr_vdrop_pct = _three_phase_vdrop_pct(
        seq_peak_i,
        elec_model.feeder_length_m,
        elec_model.feeder_copper_area_mm2,
        elec_model.copper_resistivity_75c_ohm_m,
        elec_model.line_to_line_voltage_v,
    )
    hpu_br_vdrop_pct = _three_phase_vdrop_pct(
        i_hpu_flc,
        elec_model.hpu_branch_length_m,
        elec_model.hpu_branch_copper_area_mm2,
        elec_model.copper_resistivity_75c_ohm_m,
        elec_model.line_to_line_voltage_v,
    )
    sht_br_vdrop_pct = _three_phase_vdrop_pct(
        i_shuttle_flc,
        elec_model.shuttle_branch_length_m,
        elec_model.shuttle_branch_copper_area_mm2,
        elec_model.copper_resistivity_75c_ohm_m,
        elec_model.line_to_line_voltage_v,
    )
    hpu_tot_vdrop = fdr_vdrop_pct + hpu_br_vdrop_pct
    sht_tot_vdrop = fdr_vdrop_pct + sht_br_vdrop_pct
    bleed_nom_s = _dc_bus_bleed_time_s(
        elec_model.vfd_dc_bus_nominal_v,
        elec_model.vfd_safe_touch_voltage_v,
        elec_model.vfd_bleed_res_kohm,
        elec_model.vfd_dc_bus_cap_uf,
    )
    bleed_chop_s = _dc_bus_bleed_time_s(
        elec_model.vfd_dc_bus_chopper_v,
        elec_model.vfd_safe_touch_voltage_v,
        elec_model.vfd_bleed_res_kohm,
        elec_model.vfd_dc_bus_cap_uf,
    )

    # 2. Shuttle VFD braking resistor, holding brake & mechanical hard-stop crash screen (IF-MPG-ELC-002, SR-MPG-006)
    m_loaded = mech_model.max_vehicle_mass_kg + mech_model.pallet_steel_mass_kg
    v_nom = mech_model.shuttle_v_mps
    v_run = v_nom * elec_model.runaway_speed_factor
    ek_nom_j = 0.5 * m_loaded * (v_nom ** 2)
    ek_run_j = 0.5 * m_loaded * (v_run ** 2)
    a_fric_uhmwpe = mech_model.mu_uhmwpe * g
    a_fric_fault = elec_model.low_friction_fault_mu * g
    # Under emergency deceleration at 2.0 * a_shuttle on contaminated low-friction rail:
    a_emerg = 2.0 * mech_model.shuttle_a_mps2
    f_brk_net = max(0.0, m_loaded * (a_emerg - a_fric_fault))
    p_brk_emerg_w = f_brk_net * v_nom * mech_model.shuttle_drive_eff
    p_res_peak_w = (elec_model.vfd_dc_bus_chopper_v ** 2) / elec_model.braking_resistor_ohm
    shift_time_s = float(hs["singleBayShiftTime_s"])
    # Conservative cycle-average braking energy across full kinetic dump once per shift
    p_res_avg_w = ek_nom_j / shift_time_s
    res_util_pct = 100.0 * p_res_avg_w / elec_model.braking_resistor_cont_w

    slope_rad = math.radians(elec_model.floor_slope_tolerance_deg)
    f_slope_n = m_loaded * g * math.sin(slope_rad)
    t_slope_nm = f_slope_n * mech_model.sprocket_radius_m
    peak_drive_force_n = float(hs["peakDriveForce_N"])
    t_drive_nm = peak_drive_force_n * mech_model.sprocket_radius_m
    brake_slope_sf = elec_model.holding_brake_static_torque_nm / max(t_slope_nm, 1e-6)
    brake_drive_ratio = elec_model.holding_brake_static_torque_nm / t_drive_nm

    # Runaway VFD hard-stop arrest (energy over elastomer buffer + nameplate motor stall thrust)
    f_stall_n = (elec_model.shuttle_motor_nominal_power_w * mech_model.shuttle_drive_eff) / v_nom
    f_buf_peak_n = ek_run_j / (elec_model.hard_stop_buffer_eff * elec_model.hard_stop_buffer_stroke_m)
    f_hardstop_peak_n = f_buf_peak_n + f_stall_n
    # Nominal single-shear capacity per bolt: 0.45 * Fu * At (consistent with AISC J3 screening)
    shear_cap_each_n = 0.45 * (elec_model.hard_stop_anchor_fu_mpa * 1e6) * (elec_model.hard_stop_anchor_area_mm2 * 1e-6)
    shear_cap_tot_n = elec_model.hard_stop_anchor_count * shear_cap_each_n
    hardstop_shear_sf = shear_cap_tot_n / f_hardstop_peak_n

    # 3. ISO 13855 light-curtain setback & vehicle envelope gate (IF-MPG-SAF-002, HZ-MPG-002, SR-MPG-005)
    c_mm, c_regime = iso13855_intrusion_mm(elec_model.curtain_beam_resolution_mm)
    base_chain_ms = (
        elec_model.curtain_response_ms
        + elec_model.safety_relay_response_ms
        + elec_model.contactor_drop_ms
    )
    t_stop_shuttle_ms = base_chain_ms + elec_model.shuttle_brake_engage_ms
    t_stop_lift_ms = base_chain_ms + elec_model.hydraulic_valve_close_ms
    s_shuttle_mm = elec_model.approach_speed_k_mm_s * (t_stop_shuttle_ms / 1000.0) + c_mm
    s_lift_mm = elec_model.approach_speed_k_mm_s * (t_stop_lift_ms / 1000.0) + c_mm
    s_gov_mm = max(s_shuttle_mm, s_lift_mm)
    setback_margin_mm = elec_model.entry_apron_setback_mm - s_gov_mm
    # Worst-case E-stop overtravel distance before full stop (constant-speed reaction + ramp stop)
    shuttle_overtravel_mm = (
        v_nom * (base_chain_ms / 1000.0) + 0.5 * v_nom * (elec_model.shuttle_brake_engage_ms / 1000.0)
    ) * 1000.0
    lift_overtravel_mm = (
        mech_model.lift_velocity_mps * (base_chain_ms / 1000.0)
        + 0.5 * mech_model.lift_velocity_mps * (elec_model.hydraulic_valve_close_ms / 1000.0)
    ) * 1000.0
    conservative_mass_trip_kg = mech_model.max_vehicle_mass_kg * (1.0 - elec_model.load_cell_accuracy_pct / 100.0)

    # 4. Dual-channel hardwired safety-relay reliability concept screen (IF-MPG-SAF-001, SR-MPG-004, SR-MPG-007)
    # 2 demands per retrieval cycle (entry/exit + latch/interlock check) across 365 days
    n_op_yr = float(mech_model.cycles_per_day) * 2.0 * 365.0
    mttfd_relay_yr = elec_model.safety_relay_b10d_cycles / (0.1 * n_op_yr)
    mttfd_contactor_yr = elec_model.contactor_b10d_cycles / (0.1 * n_op_yr)
    # Series combination per channel (1 safety relay + 1 series contactor per channel)
    mttfd_ch_uncapped = 1.0 / ((1.0 / mttfd_relay_yr) + (1.0 / mttfd_contactor_yr))
    mttfd_ch_capped = min(100.0, mttfd_ch_uncapped)

    # 5. 24-sensor validity, debounce & discordance matrix (IF-MPG-DAT-001, BOM-MPG-SEN-001, BOM-MPG-SAF-001)
    bom_sen_total = (
        elec_model.latch_switches_count
        + elec_model.lift_end_switches_count
        + elec_model.shuttle_end_switches_count
        + elec_model.slack_chain_switches_count
    )
    lift_time_s = float(hl["singleTierLiftTime_s"])
    lift_watchdog_s = lift_time_s * elec_model.watchdog_margin_factor
    shuttle_watchdog_s = shift_time_s * elec_model.watchdog_margin_factor
    pawl_lock_ms = float(detail["dropLatchDetail"]["fullStrokeLockTime_ms"])
    sensor_groups = [
        {
            "groupId": "SEN-GRP-01",
            "bomItemId": "BOM-MPG-SEN-001",
            "countInBomSen001": elec_model.latch_switches_count,
            "sensorRole": "Positive mechanical drop-latch engaged switches (4 corners x 3 upper stalls)",
            "signalType": "24 V DC NC positive-opening limit switch",
            "debounce_ms": round(elec_model.debounce_window_ms, 2),
            "discordanceRule": (
                f"Any corner switch fails to confirm locked within {round(pawl_lock_ms * 2.5, 1)} ms "
                "after solenoid de-energization or disagrees across 4 corners"
            ),
            "latchedInterlockReason": "LATCH_FAULT",
            "linkedRequirements": ["SR-MPG-002", "SR-MPG-003"],
            "linkedInterfaces": ["IF-MPG-DAT-001", "IF-MPG-SAF-001"],
        },
        {
            "groupId": "SEN-GRP-02",
            "bomItemId": "BOM-MPG-SEN-001",
            "countInBomSen001": elec_model.lift_end_switches_count,
            "sensorRole": "Vertical lift upper and lower home end-of-travel switches (2 x 3 upper bays)",
            "signalType": "24 V DC inductive proximity + positive-opening over-travel limit",
            "debounce_ms": round(elec_model.debounce_window_ms, 2),
            "discordanceRule": (
                f"Upper and lower switches simultaneously active, or bay fails to reach target within "
                f"{round(lift_watchdog_s, 2)} s watchdog"
            ),
            "latchedInterlockReason": "LIMIT_SWITCH_FAULT",
            "linkedRequirements": ["SR-MPG-003", "SR-MPG-007"],
            "linkedInterfaces": ["IF-MPG-DAT-001", "IF-MPG-MEC-002"],
        },
        {
            "groupId": "SEN-GRP-03",
            "bomItemId": "BOM-MPG-SEN-001",
            "countInBomSen001": elec_model.shuttle_end_switches_count,
            "sensorRole": "Horizontal shuttle dual end-of-travel limit switches (2 ends x 2 loops)",
            "signalType": "24 V DC dual-stage end-of-travel + hardwired over-travel cut-out",
            "debounce_ms": round(elec_model.debounce_window_ms, 2),
            "discordanceRule": (
                f"Left and right end limits simultaneously active, or shift exceeds {round(shuttle_watchdog_s, 2)} s "
                "watchdog before target confirmation"
            ),
            "latchedInterlockReason": "LIMIT_SWITCH_FAULT",
            "linkedRequirements": ["SR-MPG-003", "SR-MPG-006"],
            "linkedInterfaces": ["IF-MPG-DAT-001", "IF-MPG-ELC-002"],
        },
        {
            "groupId": "SEN-GRP-04",
            "bomItemId": "BOM-MPG-SEN-001",
            "countInBomSen001": elec_model.slack_chain_switches_count,
            "sensorRole": "Slack-chain detection switches (2:1 lift reeving + horizontal shuttle loop)",
            "signalType": "24 V DC spring-idler NC positive-opening switch",
            "debounce_ms": 0.0,
            "discordanceRule": "Zero-debounce direct hardwired drop when chain tension <= 150 N or idler travel >= 12 mm",
            "latchedInterlockReason": "SLACK_CHAIN_FAULT",
            "linkedRequirements": ["SR-MPG-012"],
            "linkedInterfaces": ["IF-MPG-DAT-001", "IF-MPG-SAF-001"],
        },
        {
            "groupId": "SEN-GRP-05",
            "bomItemId": "BOM-MPG-SAF-001",
            "countInBomSen001": 0,
            "sensorRole": "Entry optical light curtains & vehicle envelope / gross-weight gate",
            "signalType": "Dual-channel OSSD safety curtain + photo-eye envelope + gross load cells",
            "debounce_ms": 0.0,
            "discordanceRule": (
                f"OSSD channel mismatch > {round(elec_model.curtain_response_ms, 1)} ms, person breach, "
                f"envelope > {elec_model.vehicle_envelope_length_m:.2f}x{elec_model.vehicle_envelope_width_m:.2f}x"
                f"{elec_model.vehicle_envelope_height_m:.2f} m, or mass > {round(conservative_mass_trip_kg, 1)} kg"
            ),
            "latchedInterlockReason": "LIGHT_CURTAIN_BREACH",
            "linkedRequirements": ["SR-MPG-005", "SR-MPG-007"],
            "linkedInterfaces": ["IF-MPG-SAF-002"],
        },
        {
            "groupId": "SEN-GRP-06",
            "bomItemId": "BOM-MPG-SAF-001",
            "countInBomSen001": 0,
            "sensorRole": "Hardwired dual-channel E-stop loop & HPU 65 C oil thermal switch",
            "signalType": "24 V DC redundant NC E-stop chain + bimetallic NC reservoir thermal switch",
            "debounce_ms": 0.0,
            "discordanceRule": "Dual-channel E-stop discrepancy, KM1/KM2 EDM feedback weld fault, or reservoir oil >= 65 C",
            "latchedInterlockReason": "ESTOP_TRIPPED",
            "linkedRequirements": ["SR-MPG-004", "SR-MPG-010"],
            "linkedInterfaces": ["IF-MPG-SAF-001", "IF-MPG-HYD-001"],
        },
    ]

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_ELECTRICAL_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_ELECTRICAL_ANALYSIS_ID,
        "analysisType": MPG_ELECTRICAL_ANALYSIS_TYPE,
        "status": MPG_ELECTRICAL_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "protectionSettingsStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_ELECTRICAL_COORDINATE_CONVENTION,
        "mechanicsInputSha256": mech_model.input_sha256,
        "electricalInputSha256": elec_model.input_sha256,
        "traceIds": list(elec_model.trace_ids),
        "syntheticNotice": MPG_ELECTRICAL_SYNTHETIC_NOTICE,
        "mainsAndPowerDistribution": {
            "lineToLineVoltage_V": round(elec_model.line_to_line_voltage_v, 2),
            "supplyFrequency_Hz": round(elec_model.supply_frequency_hz, 2),
            "hpuNameplateElectricalInput_W": round(hpu_nameplate_el_w, 2),
            "hpuOneBayActiveElectrical_W": round(hpu_one_bay_el_w, 2),
            "hpuFullLoadCurrent_A": round(i_hpu_flc, 2),
            "hpuDolInrushCurrent_A": round(i_hpu_dol, 2),
            "hpuSoftStartInrushCurrent_A": round(i_hpu_soft, 2),
            "shuttleNameplateFullLoadCurrent_A": round(i_shuttle_flc, 2),
            "shuttleOperationalPeakElectrical_W": round(shuttle_op_peak_w, 2),
            "auxControlLoad_W": round(elec_model.aux_control_load_w, 2),
            "auxControlBusCurrent_A": round(aux_bus_i, 2),
            "auxPsuRating_A": round(elec_model.aux_psu_rating_a, 2),
            "auxPsuHeadroom_pct": round(aux_headroom_pct, 2),
            "connectedNameplateTotalPower_W": round(connected_total_w, 2),
            "sequentialInterlockPeakPower_W": round(seq_peak_w, 2),
            "sequentialInterlockPeakCurrent_A": round(seq_peak_i, 2),
            "feederVoltageDrop_pct": round(fdr_vdrop_pct, 3),
            "hpuBranchVoltageDrop_pct": round(hpu_br_vdrop_pct, 3),
            "hpuTotalVoltageDrop_pct": round(hpu_tot_vdrop, 3),
            "shuttleBranchVoltageDrop_pct": round(sht_br_vdrop_pct, 3),
            "shuttleTotalVoltageDrop_pct": round(sht_tot_vdrop, 3),
            "withinFivePctTotalDropScreen": bool(max(hpu_tot_vdrop, sht_tot_vdrop) <= 5.0),
            "peBondMaxResistanceTarget_Ohm": round(elec_model.pe_bond_max_resistance_ohm, 3),
            "vfdDcBusBleedNominalTime_s": round(bleed_nom_s, 2),
            "vfdDcBusBleedChopperTime_s": round(bleed_chop_s, 2),
            "vfdSafeTouchVoltage_V": round(elec_model.vfd_safe_touch_voltage_v, 2),
            "lockableMainsDisconnectRequired": True,
            "protectionSettingsStatus": "TBD",
        },
        "vfdBrakingAndHardStop": {
            "loadedPalletMass_kg": round(m_loaded, 2),
            "nominalShuttleVelocity_mps": round(v_nom, 4),
            "runawayShuttleVelocity_mps": round(v_run, 4),
            "nominalKineticEnergy_J": round(ek_nom_j, 3),
            "runawayKineticEnergy_J": round(ek_run_j, 3),
            "uhmwpeFrictionDecel_mps2": round(a_fric_uhmwpe, 3),
            "lowFrictionFaultDecel_mps2": round(a_fric_fault, 3),
            "lowFrictionEmergencyBrakingPower_W": round(p_brk_emerg_w, 2),
            "brakingResistor_Ohm": round(elec_model.braking_resistor_ohm, 2),
            "brakingResistorChopperPeakPower_W": round(p_res_peak_w, 2),
            "brakingResistorAverageCyclePower_W": round(p_res_avg_w, 3),
            "brakingResistorThermalUtilization_pct": round(res_util_pct, 3),
            "floorSlopeTolerance_deg": round(elec_model.floor_slope_tolerance_deg, 2),
            "slopeHoldingForce_N": round(f_slope_n, 2),
            "slopeHoldingSprocketTorque_Nm": round(t_slope_nm, 2),
            "peakShuttleDriveSprocketTorque_Nm": round(t_drive_nm, 2),
            "holdingBrakeStaticTorque_Nm": round(elec_model.holding_brake_static_torque_nm, 2),
            "holdingBrakeSlopeSafetyRatio": round(brake_slope_sf, 2),
            "holdingBrakeDriveTorqueRatio": round(brake_drive_ratio, 2),
            "motorStallThrustEstimate_N": round(f_stall_n, 2),
            "hardStopBufferStroke_mm": round(elec_model.hard_stop_buffer_stroke_m * 1000.0, 2),
            "hardStopPeakArrestForce_N": round(f_hardstop_peak_n, 2),
            "hardStopAnchorSpec": (
                f"{elec_model.hard_stop_anchor_count}x M16 Class 8.8 "
                f"(At={elec_model.hard_stop_anchor_area_mm2:.0f} mm2, Fu={elec_model.hard_stop_anchor_fu_mpa:.0f} MPa)"
            ),
            "hardStopTotalNominalShearCapacity_N": round(shear_cap_tot_n, 2),
            "hardStopAnchorShearSafetyRatio": round(hardstop_shear_sf, 2),
            "hardStopMeetsMinShearScreen": bool(hardstop_shear_sf >= 3.0),
        },
        "lightCurtainAndEnvelopeSafety": {
            "approachSpeedK_mm_s": round(elec_model.approach_speed_k_mm_s, 1),
            "curtainBeamResolution_mm": round(elec_model.curtain_beam_resolution_mm, 2),
            "intrusionRegime": c_regime,
            "intrusionDistanceC_mm": round(c_mm, 2),
            "shuttleStopTimeBudget_ms": round(t_stop_shuttle_ms, 2),
            "liftStopTimeBudget_ms": round(t_stop_lift_ms, 2),
            "requiredShuttleSetback_mm": round(s_shuttle_mm, 2),
            "requiredLiftSetback_mm": round(s_lift_mm, 2),
            "governingRequiredSetback_mm": round(s_gov_mm, 2),
            "entryApronSetback_mm": round(elec_model.entry_apron_setback_mm, 2),
            "setbackMargin_mm": round(setback_margin_mm, 2),
            "meetsSetbackScreen": bool(setback_margin_mm >= 0.0),
            "shuttleEstopOvertravel_mm": round(shuttle_overtravel_mm, 2),
            "liftEstopOvertravel_mm": round(lift_overtravel_mm, 2),
            "vehicleEnvelopeLimits_m": {
                "length_m": round(elec_model.vehicle_envelope_length_m, 3),
                "width_m": round(elec_model.vehicle_envelope_width_m, 3),
                "height_m": round(elec_model.vehicle_envelope_height_m, 3),
            },
            "grossMassLockoutTarget_kg": round(mech_model.max_vehicle_mass_kg, 2),
            "grossMassConservativeTrip_kg": round(conservative_mass_trip_kg, 2),
        },
        "hardwiredSafetyChain": {
            "architectureSummary": (
                "Dual-channel positively-guided safety relay monitoring dual-channel E-stops, OSSD light curtains, "
                "and slack-chain switches, driving redundant series power contactors KM1/KM2 with EDM feedback and "
                "manual zero-command reset; sequencing PLC isolated behind read-only galvanic telemetry barrier."
            ),
            "channelCount": 2,
            "seriesContactors": ["KM1_PRIMARY_ACTUATOR_ENABLE", "KM2_REDUNDANT_ACTUATOR_ENABLE"],
            "edmFeedbackMonitored": True,
            "zeroAutoRestartEnforced": True,
            "manualZeroCommandResetRequired": True,
            "plcGalvanicReadOnlyBoundary": True,
            "annualDemandCycles": round(n_op_yr, 1),
            "singleChannelMttfdUncapped_yr": round(mttfd_ch_uncapped, 2),
            "singleChannelMttfdCapped_yr": round(mttfd_ch_capped, 2),
            "diagnosticCoverageAvg_pct": round(elec_model.diagnostic_coverage_avg_pct, 1),
            "commonCauseFailureScore": elec_model.common_cause_failure_score,
            "meetsConceptualCcfFloor": bool(elec_model.common_cause_failure_score >= 65),
            "certificationStatus": "CONCEPT_SCREEN_NOT_CERTIFIED_PL_SIL",
            "protectionSettingsStatus": "TBD",
        },
        "sensorValidityMatrix": {
            "bomSensorItemId": "BOM-MPG-SEN-001",
            "bomSensorTotalCount": bom_sen_total,
            "safetyKitItemId": "BOM-MPG-SAF-001",
            "debounceWindow_ms": round(elec_model.debounce_window_ms, 2),
            "liftWatchdogTimeout_s": round(lift_watchdog_s, 2),
            "shuttleWatchdogTimeout_s": round(shuttle_watchdog_s, 2),
            "groups": sensor_groups,
        },
        "drawingFiles": [MPG_ELECTRICAL_DRAWING_FILE],
        "exclusions": list(MPG_ELECTRICAL_EXCLUSIONS),
        "limitations": list(MPG_ELECTRICAL_LIMITATIONS),
    }


def mpg_electrical_result_json(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def render_mpg_electrical_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render deterministic pure-ASCII 3-panel SVG DWG-MPG-05 using Explorer-whitelisted primitives."""
    mains = result["mainsAndPowerDistribution"]
    vfd = result["vfdBrakingAndHardStop"]
    lc = result["lightCurtainAndEnvelopeSafety"]
    sc = result["hardwiredSafetyChain"]
    sm = result["sensorValidityMatrix"]
    setback_color = "#15803d" if lc["meetsSetbackScreen"] else "#dc2626"
    setback_sign = "&gt;=" if lc["meetsSetbackScreen"] else "&lt;"

    header = _SVG_HEADER if standalone else ""
    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    svg = (
        f'{header}'
        f'<svg{ns} viewBox="0 0 1120 720" width="1120" height="720">\n'
        f'  <title>DWG-MPG-05 OCE-MPG-01 Electrical Power, Hardwired Safety Chain and ISO 13855 Curtain Zone</title>\n'
        f'  <rect x="0" y="0" width="1120" height="720" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <rect x="0" y="0" width="1120" height="34" fill="#7f1d1d"/>\n'
        f'  <text x="560" y="22" font-size="13" font-weight="bold" fill="#ffffff" text-anchor="middle">{_BANNER}</text>\n'
        f'  <text x="20" y="58" font-size="16" font-weight="bold" fill="#0f172a">'
        f'DWG-MPG-05: OCE-MPG-01 ELECTRICAL POWER, HARDWIRED SAFETY CHAIN &amp; ISO 13855 CURTAIN ZONE ({MPG_ELECTRICAL_ANALYSIS_ID})</text>\n'
        f'  <text x="20" y="78" font-size="11" fill="#475569">'
        f'Interfaces: IF-MPG-ELC-001/002, IF-MPG-DAT-001, IF-MPG-SAF-001/002 | Protection Settings: TBD | Certification: NOT CERTIFIED PL/SIL</text>\n'
        # Panel A: Mains Power & VFD Distribution
        f'  <rect x="20" y="96" width="525" height="295" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="34" y="118" font-size="13" font-weight="bold" fill="#1e293b">'
        f'PANEL A: IF-MPG-ELC-001/002 MAINS, CONTACTORS &amp; VFD POWER</text>\n'
        f'  <rect x="36" y="134" width="128" height="44" fill="#fef3c7" stroke="#b45309" stroke-width="1.5" rx="3"/>\n'
        f'  <text x="100" y="153" font-size="10" font-weight="bold" fill="#92400e" text-anchor="middle">LOCKABLE MAINS</text>\n'
        f'  <text x="100" y="169" font-size="10" fill="#78350f" text-anchor="middle">{mains["lineToLineVoltage_V"]:.0f}V 3-PH {mains["supplyFrequency_Hz"]:.0f}Hz</text>\n'
        f'  <line x1="164" y1="156" x2="206" y2="156" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <rect x="206" y="134" width="136" height="44" fill="#fee2e2" stroke="#dc2626" stroke-width="1.5" rx="3"/>\n'
        f'  <text x="274" y="153" font-size="10" font-weight="bold" fill="#991b1b" text-anchor="middle">KM1 + KM2 SERIES</text>\n'
        f'  <text x="274" y="169" font-size="10" fill="#7f1d1d" text-anchor="middle">SAFETY CONTACTORS</text>\n'
        f'  <line x1="342" y1="156" x2="386" y2="156" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <line x1="364" y1="156" x2="364" y2="278" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <line x1="364" y1="216" x2="386" y2="216" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <line x1="364" y1="278" x2="386" y2="278" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <rect x="386" y="134" width="144" height="44" fill="#dbeafe" stroke="#1d4ed8" stroke-width="1.5" rx="3"/>\n'
        f'  <text x="458" y="153" font-size="10" font-weight="bold" fill="#1e3a8a" text-anchor="middle">10 kW HPU (1 BAY)</text>\n'
        f'  <text x="458" y="169" font-size="10" fill="#1e40af" text-anchor="middle">FLC {mains["hpuFullLoadCurrent_A"]:.1f}A | dV {mains["hpuTotalVoltageDrop_pct"]:.2f}%</text>\n'
        f'  <rect x="386" y="194" width="144" height="48" fill="#e0e7ff" stroke="#4338ca" stroke-width="1.5" rx="3"/>\n'
        f'  <text x="458" y="212" font-size="10" font-weight="bold" fill="#312e81" text-anchor="middle">2x 2.2 kW SHUTTLE VFD</text>\n'
        f'  <text x="458" y="227" font-size="9" fill="#3730a3" text-anchor="middle">Rbrk {vfd["brakingResistor_Ohm"]:.0f} Ohm | Bleed {mains["vfdDcBusBleedChopperTime_s"]:.1f}s</text>\n'
        f'  <text x="458" y="238" font-size="9" fill="#3730a3" text-anchor="middle">Brake {vfd["holdingBrakeStaticTorque_Nm"]:.0f} Nm (SF {vfd["holdingBrakeSlopeSafetyRatio"]:.1f}x)</text>\n'
        f'  <rect x="386" y="256" width="144" height="44" fill="#dcfce7" stroke="#15803d" stroke-width="1.5" rx="3"/>\n'
        f'  <text x="458" y="275" font-size="10" font-weight="bold" fill="#14532d" text-anchor="middle">24V DC SELV PSU</text>\n'
        f'  <text x="458" y="291" font-size="10" fill="#166534" text-anchor="middle">{mains["auxControlBusCurrent_A"]:.1f}A / {mains["auxPsuRating_A"]:.0f}A ({mains["auxPsuHeadroom_pct"]:.0f}% spare)</text>\n'
        f'  <rect x="36" y="206" width="306" height="94" fill="#f8fafc" stroke="#64748b" stroke-width="1" rx="3"/>\n'
        f'  <text x="48" y="226" font-size="10" font-weight="bold" fill="#0f172a">FEEDER, INRUSH &amp; LOTO BLEED SCREEN (TBD)</text>\n'
        f'  <text x="48" y="244" font-size="10" fill="#1e293b">Seq Peak: {mains["sequentialInterlockPeakPower_W"]/1000.0:.2f} kW ({mains["sequentialInterlockPeakCurrent_A"]:.1f} A) vs Conn {mains["connectedNameplateTotalPower_W"]/1000.0:.2f} kW</text>\n'
        f'  <text x="48" y="260" font-size="10" fill="#1e293b">HPU Inrush: DOL {mains["hpuDolInrushCurrent_A"]:.1f} A vs Soft-Start {mains["hpuSoftStartInrushCurrent_A"]:.1f} A</text>\n'
        f'  <text x="48" y="276" font-size="10" fill="#1e293b">VFD Bleed to {mains["vfdSafeTouchVoltage_V"]:.0f} V: {mains["vfdDcBusBleedNominalTime_s"]:.1f} s nom / {mains["vfdDcBusBleedChopperTime_s"]:.1f} s peak</text>\n'
        f'  <text x="48" y="292" font-size="10" fill="#1e293b">PE Ground Bond Screen: &lt;= {mains["peBondMaxResistanceTarget_Ohm"]:.2f} Ohm (SR-MPG-011)</text>\n'
        f'  <line x1="36" y1="322" x2="530" y2="322" stroke="#15803d" stroke-width="2" stroke-dasharray="6,3"/>\n'
        f'  <text x="36" y="340" font-size="10" font-weight="bold" fill="#15803d">PROTECTIVE EARTH (PE) CONTINUITY BOND BUS (GANTRY + HPU + CABINET)</text>\n'
        f'  <text x="36" y="362" font-size="10" fill="#475569">Hard-Stop Runaway ({vfd["runawayShuttleVelocity_mps"]:.2f} m/s): F_peak {vfd["hardStopPeakArrestForce_N"]/1000.0:.2f} kN | Anchor SF {vfd["hardStopAnchorShearSafetyRatio"]:.1f}x ({xml_escape(vfd["hardStopAnchorSpec"])})</text>\n'
        f'  <text x="36" y="378" font-size="10" fill="#7f1d1d">All breaker, overload, and cable ratings remain TBD pending PE/electrical sign-off.</text>\n'
        # Panel B: Dual-Channel Hardwired Safety Chain
        f'  <rect x="560" y="96" width="540" height="295" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="574" y="118" font-size="13" font-weight="bold" fill="#1e293b">'
        f'PANEL B: IF-MPG-SAF-001/002 HARDWIRED DUAL-CHANNEL SAFETY CHAIN</text>\n'
        f'  <rect x="576" y="136" width="145" height="126" fill="#fef2f2" stroke="#dc2626" stroke-width="1.5" rx="3"/>\n'
        f'  <text x="648" y="154" font-size="10" font-weight="bold" fill="#991b1b" text-anchor="middle">PROTECTIVE INPUTS</text>\n'
        f'  <text x="584" y="172" font-size="10" fill="#7f1d1d">- Dual-Ch E-Stop (NC)</text>\n'
        f'  <text x="584" y="188" font-size="10" fill="#7f1d1d">- OSSD Light Curtain</text>\n'
        f'  <text x="584" y="204" font-size="10" fill="#7f1d1d">- Envelope + Load Cell</text>\n'
        f'  <text x="584" y="220" font-size="10" fill="#7f1d1d">- 2x Slack-Chain NC</text>\n'
        f'  <text x="584" y="236" font-size="10" fill="#7f1d1d">- 65 C Oil Thermal NC</text>\n'
        f'  <text x="584" y="252" font-size="10" fill="#7f1d1d">- Zero-Cmd Manual Reset</text>\n'
        f'  <line x1="721" y1="176" x2="762" y2="176" stroke="#dc2626" stroke-width="2"/>\n'
        f'  <line x1="721" y1="218" x2="762" y2="218" stroke="#dc2626" stroke-width="2"/>\n'
        f'  <text x="741" y="170" font-size="9" fill="#991b1b" text-anchor="middle">CH A</text>\n'
        f'  <text x="741" y="212" font-size="9" fill="#991b1b" text-anchor="middle">CH B</text>\n'
        f'  <rect x="762" y="136" width="150" height="126" fill="#fee2e2" stroke="#991b1b" stroke-width="2" rx="3"/>\n'
        f'  <text x="837" y="156" font-size="10" font-weight="bold" fill="#7f1d1d" text-anchor="middle">SAFETY RELAY</text>\n'
        f'  <text x="837" y="172" font-size="10" fill="#7f1d1d" text-anchor="middle">2-CHANNEL + EDM</text>\n'
        f'  <text x="837" y="192" font-size="9" fill="#991b1b" text-anchor="middle">MTTFd(ch): {sc["singleChannelMttfdCapped_yr"]:.0f} yr cap</text>\n'
        f'  <text x="837" y="208" font-size="9" fill="#991b1b" text-anchor="middle">DCavg: {sc["diagnosticCoverageAvg_pct"]:.0f}% | CCF: {sc["commonCauseFailureScore"]}</text>\n'
        f'  <text x="837" y="226" font-size="9" font-weight="bold" fill="#7f1d1d" text-anchor="middle">ZERO AUTO-RESTART</text>\n'
        f'  <text x="837" y="244" font-size="9" fill="#7f1d1d" text-anchor="middle">(SR-MPG-004 / NOT PL/SIL)</text>\n'
        f'  <line x1="912" y1="176" x2="948" y2="176" stroke="#dc2626" stroke-width="2"/>\n'
        f'  <line x1="912" y1="218" x2="948" y2="218" stroke="#dc2626" stroke-width="2"/>\n'
        f'  <rect x="948" y="136" width="138" height="126" fill="#fff7ed" stroke="#c2410c" stroke-width="1.5" rx="3"/>\n'
        f'  <text x="1017" y="156" font-size="10" font-weight="bold" fill="#9a3412" text-anchor="middle">ACTUATOR INHIBIT</text>\n'
        f'  <text x="956" y="176" font-size="10" fill="#7c2d12">- Drop KM1 &amp; KM2</text>\n'
        f'  <text x="956" y="194" font-size="10" fill="#7c2d12">- Close CBV Pilots</text>\n'
        f'  <text x="956" y="212" font-size="10" fill="#7c2d12">- Engage Holding Brake</text>\n'
        f'  <text x="956" y="230" font-size="10" fill="#7c2d12">- De-energize Latches</text>\n'
        f'  <text x="956" y="248" font-size="10" fill="#7c2d12">- EDM Feedback Loop</text>\n'
        # Galvanic boundary to non-safety PLC
        f'  <line x1="576" y1="286" x2="1086" y2="286" stroke="#0f172a" stroke-width="2" stroke-dasharray="6,4"/>\n'
        f'  <text x="831" y="280" font-size="9" font-weight="bold" fill="#0f172a" text-anchor="middle">'
        f'GALVANIC READ-ONLY BOUNDARY (SR-MPG-007: SOFTWARE CANNOT BYPASS HARDWIRED SAFETY)</text>\n'
        f'  <rect x="576" y="300" width="510" height="76" fill="#f1f5f9" stroke="#475569" stroke-width="1.2" rx="3"/>\n'
        f'  <text x="588" y="320" font-size="10" font-weight="bold" fill="#0f172a">'
        f'IF-MPG-DAT-001 SEQUENCING PLC &amp; 24-SENSOR VALIDITY ({sm["bomSensorItemId"]}: {sm["bomSensorTotalCount"]} SENSORS)</text>\n'
        f'  <text x="588" y="338" font-size="10" fill="#334155">'
        f'12 Drop-Latch NC + 6 Lift End + 4 Shuttle End + 2 Slack-Chain | Debounce {sm["debounceWindow_ms"]:.0f} ms</text>\n'
        f'  <text x="588" y="354" font-size="10" fill="#334155">'
        f'Watchdogs: Lift {sm["liftWatchdogTimeout_s"]:.2f} s / Shuttle {sm["shuttleWatchdogTimeout_s"]:.2f} s | Parity: firmware/mpg01/interlock_gate.hpp</text>\n'
        f'  <text x="588" y="370" font-size="10" fill="#64748b">'
        f'Non-safety-rated sequencing control only; read-only telemetry to research/simulation software.</text>\n'
        # Panel C: Bay Entry ISO 13855 Light-Curtain Setback & Hard-Stop Plan
        f'  <rect x="20" y="408" width="1080" height="292" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="34" y="430" font-size="13" font-weight="bold" fill="#1e293b">'
        f'PANEL C: SR-MPG-005 / SR-MPG-006 BAY ENTRY ISO 13855 LIGHT-CURTAIN SETBACK &amp; SHUTTLE HARD-STOP PLAN</text>\n'
        # Plan sketch of 3 bays on left half of Panel C
        f'  <rect x="56" y="454" width="490" height="196" fill="#f8fafc" stroke="#94a3b8" stroke-width="1.2"/>\n'
        f'  <rect x="76" y="474" width="142" height="130" fill="#e2e8f0" stroke="#475569" stroke-width="1.5"/>\n'
        f'  <text x="147" y="534" font-size="10" font-weight="bold" fill="#334155" text-anchor="middle">BAY 0 (OPEN LANE)</text>\n'
        f'  <text x="147" y="550" font-size="9" fill="#475569" text-anchor="middle">TRANSFER ZONE</text>\n'
        f'  <rect x="230" y="474" width="142" height="130" fill="#dbeafe" stroke="#1d4ed8" stroke-width="1.5"/>\n'
        f'  <text x="301" y="534" font-size="10" font-weight="bold" fill="#1e3a8a" text-anchor="middle">BAY 1 PALLET</text>\n'
        f'  <text x="301" y="550" font-size="9" fill="#1e40af" text-anchor="middle">{lc["vehicleEnvelopeLimits_m"]["length_m"]:.2f}x{lc["vehicleEnvelopeLimits_m"]["width_m"]:.2f}x{lc["vehicleEnvelopeLimits_m"]["height_m"]:.2f} m</text>\n'
        f'  <rect x="384" y="474" width="142" height="130" fill="#dbeafe" stroke="#1d4ed8" stroke-width="1.5"/>\n'
        f'  <text x="455" y="534" font-size="10" font-weight="bold" fill="#1e3a8a" text-anchor="middle">BAY 2 PALLET</text>\n'
        f'  <text x="455" y="550" font-size="9" fill="#1e40af" text-anchor="middle">Mass &lt;= {lc["grossMassConservativeTrip_kg"]:.0f} kg trip</text>\n'
        # Hard stops on left and right of shuttle rail
        f'  <polygon points="64,530 76,530 76,554 64,554" fill="#ea580c" stroke="#7c2d12"/>\n'
        f'  <polygon points="526,530 538,530 538,554 526,554" fill="#ea580c" stroke="#7c2d12"/>\n'
        f'  <text x="301" y="467" font-size="9" font-weight="bold" fill="#c2410c" text-anchor="middle">ORANGE: BOLTED ELASTOMER HARD STOPS (25 mm) + DUAL END-OF-TRAVEL SWITCHES</text>\n'
        # Light curtain line at entry apron
        f'  <line x1="66" y1="636" x2="536" y2="636" stroke="#dc2626" stroke-width="3" stroke-dasharray="8,4"/>\n'
        f'  <circle cx="66" cy="636" r="5" fill="#dc2626"/>\n'
        f'  <circle cx="536" cy="636" r="5" fill="#dc2626"/>\n'
        f'  <line x1="210" y1="604" x2="210" y2="636" stroke="#0f172a" stroke-width="1.5"/>\n'
        f'  <text x="301" y="625" font-size="10" font-weight="bold" fill="#dc2626" text-anchor="middle">'
        f'ENTRY LIGHT CURTAIN (d={lc["curtainBeamResolution_mm"]:.0f} mm) | Apron {lc["entryApronSetback_mm"]:.0f} mm {setback_sign} S={lc["governingRequiredSetback_mm"]:.1f} mm</text>\n'
        # Right half of Panel C: Quantitative ISO 13855 & Stopping Budget readout
        f'  <rect x="570" y="454" width="510" height="226" fill="#f8fafc" stroke="#475569" stroke-width="1.2" rx="3"/>\n'
        f'  <text x="584" y="476" font-size="11" font-weight="bold" fill="#0f172a">ISO 13855 STOPPING-TIME &amp; SETBACK SCREEN (UNREVIEWED)</text>\n'
        f'  <text x="584" y="498" font-size="10" fill="#1e293b">'
        f'Formula: S = K * T_stop + C(d) | K = {lc["approachSpeedK_mm_s"]:.0f} mm/s | Regime: {lc["intrusionRegime"]} (C = {lc["intrusionDistanceC_mm"]:.1f} mm)</text>\n'
        f'  <text x="584" y="518" font-size="10" fill="#1e293b">'
        f'Shuttle Stop Budget T_stop: {lc["shuttleStopTimeBudget_ms"]:.1f} ms -&gt; S_shuttle = {lc["requiredShuttleSetback_mm"]:.1f} mm (overtravel {lc["shuttleEstopOvertravel_mm"]:.1f} mm)</text>\n'
        f'  <text x="584" y="538" font-size="10" fill="#1e293b">'
        f'Lift Stop Budget T_stop:    {lc["liftStopTimeBudget_ms"]:.1f} ms -&gt; S_lift    = {lc["requiredLiftSetback_mm"]:.1f} mm (overtravel {lc["liftEstopOvertravel_mm"]:.1f} mm)</text>\n'
        f'  <text x="584" y="560" font-size="11" font-weight="bold" fill="{setback_color}">'
        f'Governing Setback Margin: {lc["setbackMargin_mm"]:+.1f} mm (Apron {lc["entryApronSetback_mm"]:.1f} mm vs Req {lc["governingRequiredSetback_mm"]:.1f} mm)</text>\n'
        f'  <text x="584" y="584" font-size="10" fill="#1e293b">'
        f'Vehicle Optical Envelope: {lc["vehicleEnvelopeLimits_m"]["length_m"]:.2f} m L x {lc["vehicleEnvelopeLimits_m"]["width_m"]:.2f} m W x {lc["vehicleEnvelopeLimits_m"]["height_m"]:.2f} m H (SR-MPG-005)</text>\n'
        f'  <text x="584" y="604" font-size="10" fill="#1e293b">'
        f'Load-Cell Gross Lockout: {lc["grossMassConservativeTrip_kg"]:.1f} kg conservative trip for {lc["grossMassLockoutTarget_kg"]:.0f} kg target</text>\n'
        f'  <text x="584" y="626" font-size="10" fill="#1e293b">'
        f'VFD Braking Resistor: {vfd["brakingResistor_Ohm"]:.0f} Ohm, avg {vfd["brakingResistorAverageCyclePower_W"]:.2f} W ({vfd["brakingResistorThermalUtilization_pct"]:.2f}% of cont rating)</text>\n'
        f'  <text x="584" y="646" font-size="10" fill="#1e293b">'
        f'Low-Friction Fault (mu={vfd["lowFrictionFaultDecel_mps2"]/STANDARD_GRAVITY_MPS2:.2f}): emerg braking {vfd["lowFrictionEmergencyBrakingPower_W"]:.1f} W</text>\n'
        f'  <text x="584" y="668" font-size="10" fill="#7f1d1d">'
        f'Physical timed stopping test &amp; qualified functional-safety audit required before any hardware use.</text>\n'
        f'</svg>\n'
    )
    if not svg.isascii():
        raise ValueError("DWG-MPG-05 SVG must remain pure ASCII")
    return svg


def export_mpg_electrical(
    mech_model: MpgMechanicsInput,
    elec_model: MpgElectricalInput,
    output_dir: str | Path,
) -> tuple[dict[str, Any], Path, Path]:
    """Atomically write result.json and DWG-MPG-05 SVG after rejecting symlinks."""
    dest = Path(output_dir)
    check_anchored_parent_symlinks(dest)

    result = calculate_mpg_electrical(mech_model, elec_model)
    result_text = mpg_electrical_result_json(result)
    svg_text = render_mpg_electrical_drawing(result, standalone=True)
    payloads = (
        ("result.json", result_text.encode("ascii")),
        (MPG_ELECTRICAL_DRAWING_FILE, svg_text.encode("ascii")),
    )
    if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
        raise OSError(f"output destination is a symlink or not a directory: {dest}")
    for fname, _ in payloads:
        target = dest / fname
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise OSError(f"output artifact destination is a symlink or not a regular file: {target}")
    dest.mkdir(parents=True, exist_ok=True)

    staged: list[tuple[Path, Path]] = []
    try:
        for fname, raw_bytes in payloads:
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-elec-", suffix=".tmp", dir=dest)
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

    return result, dest / "result.json", dest / MPG_ELECTRICAL_DRAWING_FILE


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["mpg-electrical", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: Apache-2.0
"""Deterministic roller-chain fatigue (DI-MPG-CHN-001) & proof-bench suite (AN-MPG-004A) for OCE-MPG-01.

Pure Python 3.11+ standard-library runtime (zero third-party imports). Derives base vehicle/pallet
loads, ANSI-80 tensile/wear baselines, drop-latch spring timing, pawl shear-yield margins, and
hydraulic counterbalance-valve / hose-burst bounds directly from AN-MPG-001A (mpg_mechanics.py)
and AN-MPG-003A (mpg_detail.py).

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false, and
commercialDistributionInScope=false. Bundled bench records are synthetic analyzer self-test
fixtures (SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE), never physical test evidence.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
import hashlib
from html import escape as xml_escape
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from .acms_io import check_anchored_parent_symlinks
from .config import ConfigError, _keys, _mapping, load_json
from .engineering import STANDARD_GRAVITY_MPS2
from .geohazard_rural import reject_private_location_data
from .mpg_detail import calculate_mpg_detail
from .mpg_mechanics import (
    MpgMechanicsInput,
    calculate_mpg_mechanics,
)

MPG_BENCH_ANALYSIS_ID = "AN-MPG-004A"
MPG_BENCH_ANALYSIS_TYPE = "MPG_CHAIN_FATIGUE_AND_PROOF_BENCH_SCREEN"
MPG_BENCH_SCHEMA = "open-construction-equipment/mpg-bench-result/1"
MPG_BENCH_INPUT_SCHEMA = "open-construction-equipment/mpg-bench-input/1"
MPG_BENCH_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_BENCH_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"
MPG_BENCH_RECORDS_REL = "examples/mpg01/synthetic-bench-runs.json"
MPG_BENCH_DRAWING_FILE = "DWG-MPG-04-proof-bench-and-chain-gauge.svg"
MPG_BENCH_SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
MPG_BENCH_USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"
_SVG_HEADER = '<?xml version="1.0" encoding="ASCII"?>\n'
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR FABRICATION OR CERTIFICATION"

MPG_BENCH_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored ANSI #80 roller-chain S-N fatigue, "
    "wear-gauge, and LC-MPG-007/IF-MPG-HYD-001 proof-bench concept screen for OCE-MPG-01; "
    "bundled run records are synthetic analyzer self-test data, never physical validation, "
    "PE-signed engineering, certification, or fabrication release."
)

MPG_BENCH_TRACE_IDS = (
    "DI-MPG-PAY-001",
    "DI-MPG-HYD-P001",
    "DI-MPG-SHUT-P001",
    "DI-MPG-ACT-001",
    "DI-MPG-SAF-001",
    "DI-MPG-STR-001",
    "DI-MPG-HYD-002",
    "DI-MPG-CHN-001",
    "IF-MPG-MEC-002",
    "IF-MPG-MEC-003",
    "IF-MPG-HYD-001",
    "IF-MPG-DAT-001",
    "IF-MPG-SAF-001",
    "IF-MPG-SAF-002",
    "HZ-MPG-001",
    "HZ-MPG-005",
    "HZ-MPG-006",
    "HZ-MPG-007",
    "HZ-MPG-009",
    "HZ-MPG-010",
    "SR-MPG-001",
    "SR-MPG-002",
    "SR-MPG-004",
    "SR-MPG-007",
    "SR-MPG-010",
    "SR-MPG-012",
    "SR-MPG-013",
    "SR-MPG-014",
    "LC-MPG-001",
    "LC-MPG-004",
    "LC-MPG-007",
)

MPG_BENCH_EXCLUSIONS = (
    "certified ANSI/ASME B29.1 manufacturer roller-chain catalog fatigue curves and metallurgy lot testing",
    "physical instrumented drop-latch arrest testing, cold-grease tribology certification, and non-destructive post-arrest inspection",
    "physical hydraulic counterbalance-valve spool dynamics, hose-whip restraint testing, and pressure-vessel certification",
    "IEC 61508 / ISO 13849 safety-relay performance-level validation, permitting, and commercial distribution",
)

MPG_BENCH_LIMITATIONS = (
    "Goodman-adjusted Basquin roller-chain link-plate S-N parameters (Fe = 0.14*UTS at 1e7 cycles, b = 3.5) are synthetic research screening values, not certified chain vendor fatigue data.",
    "Bundled examples/mpg01/synthetic-bench-runs.json records are synthetic analyzer self-test inputs (SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE) proving gate math and never constitute physical proof-bench evidence.",
    "Proof-bench frame sizing assumes pinned-pinned twin columns from the mechanics input and lumped-parameter arrest impact without nonlinear 3D finite-element contact analysis.",
    "DI-MPG-CHN-001 remains status=TBD in hardware/mpg01/design-inputs.json pending qualified mechanical engineering review and physical bench verification.",
)

# Orthogonal L9(3^4) array for Phase 1 LC-MPG-007 drop-latch arrest & cold-grease verification
BENCH_L9_ARRAY: tuple[tuple[int, int, int, int], ...] = (
    (0, 0, 0, 0),
    (0, 1, 1, 1),
    (0, 2, 2, 2),
    (1, 0, 1, 2),
    (1, 1, 2, 0),
    (1, 2, 0, 1),
    (2, 0, 2, 1),
    (2, 1, 0, 2),
    (2, 2, 1, 0),
)

BENCH_PHASE1_FACTORS: tuple[tuple[str, str, tuple[float, float, float]], ...] = (
    ("payloadMass_kg", "kg", (380.0, 1480.0, 2580.0)),
    ("freeDropAirGap_mm", "mm", (15.0, 20.0, 25.0)),
    ("ambientGreaseTemp_C", "C", (-10.0, 20.0, 50.0)),
    ("lateralEccentricityFactor", "1", (1.00, 1.08, 1.15)),
)
BENCH_PHASE1_REPLICATES = 3

BENCH_PHASE2_SPECS: tuple[dict[str, Any], ...] = (
    {"runId": "HYD-H1", "subtest": "static_hold", "payloadMass_kg": 2580.0, "oilTemp_C": 20.0, "loadFactor": 1.00},
    {"runId": "HYD-H2", "subtest": "static_hold", "payloadMass_kg": 3225.0, "oilTemp_C": 60.0, "loadFactor": 1.25},
    {"runId": "HYD-H3", "subtest": "hose_burst", "payloadMass_kg": 380.0, "oilTemp_C": 20.0, "lateralEccentricityFactor": 1.00},
    {"runId": "HYD-H4", "subtest": "hose_burst", "payloadMass_kg": 1480.0, "oilTemp_C": 20.0, "lateralEccentricityFactor": 1.00},
    {"runId": "HYD-H5", "subtest": "hose_burst", "payloadMass_kg": 2580.0, "oilTemp_C": 45.0, "lateralEccentricityFactor": 1.00},
    {"runId": "HYD-H6", "subtest": "hose_burst", "payloadMass_kg": 2580.0, "oilTemp_C": 60.0, "lateralEccentricityFactor": 1.15},
)

BENCH_PHASE3_SPECS: tuple[dict[str, Any], ...] = (
    {"runId": "CHN-C1", "referenceElongation_pct": 0.00},
    {"runId": "CHN-C2", "referenceElongation_pct": 1.00},
    {"runId": "CHN-C3", "referenceElongation_pct": 1.50},
    {"runId": "CHN-C4", "referenceElongation_pct": 2.05},
)

MPG_BENCH_GATE_NAMES = (
    "pawlLockBeforeGravityDrop",
    "latchArrestLoadAndYieldMargin",
    "cbvZeroCreepHolding",
    "hoseBurstBoundedDescent",
    "slackChainFaultLatchLatency",
    "chainPitchElongationGauge",
    "zeroUncommandedRestart",
)

# ANSI #80 (ISO 16A) single-strand synthetic screening constants
ANSI80_PITCH_M = 0.0254
ANSI80_ROLLER_DIAMETER_M = 0.01588
ANSI80_PIN_DIAMETER_M = 0.00792
ANSI80_BUSHING_LENGTH_M = 0.0238
ANSI80_LINEAR_MASS_KG_M = 2.60
SPROCKET_NOMINAL_TEETH = 20
SPROCKET_COMPARISON_TEETH = 15
VERTICAL_CHAIN_PRELOAD_N = 450.0
SHUTTLE_CHAIN_PRELOAD_N = 1200.0
GOODMAN_ENDURANCE_FRACTION_UTS = 0.14
BASQUIN_REF_CYCLES = 1.0e7
BASQUIN_SLOPE_EXPONENT = 3.5
SLACK_SWITCH_TENSION_TRIP_N = 150.0
SLACK_SWITCH_IDLER_TRAVEL_MM = 12.0
MAX_SLACK_FAULT_LATENCY_MS = 25.0
MAX_CBV_CREEP_MM_PER_H = 0.50
CBV_PRESSURE_TOLERANCE_FRAC = 0.05
MAX_HOSE_BURST_SPILL_ML = 50.0
MAX_PAWL_PERMANENT_SET_MM = 0.10
MAX_GAUGE_ERROR_MM = 0.10
GAUGE_PITCH_COUNT = 10
GAUGE_NOMINAL_10P_MM = GAUGE_PITCH_COUNT * ANSI80_PITCH_M * 1000.0  # 254.00 mm
GAUGE_WARNING_PCT = 1.50

_ROOT_REQUIRED_KEYS = frozenset({
    "spdxLicenseIdentifier",
    "schema",
    "schemaVersion",
    "platform",
    "analysisId",
    "dataProvenance",
    "physicalValidationPerformed",
    "syntheticNotice",
    "runs",
})
_PHASE1_KEYS = frozenset({
    "phase",
    "runId",
    "replicate",
    "payloadMass_kg",
    "freeDropAirGap_mm",
    "ambientGreaseTemp_C",
    "lateralEccentricityFactor",
    "pawlFullLockTime_ms",
    "pawlEngagedSwitchConfirmed",
    "peakPawlArrestLoad_N",
    "residualPermanentSet_mm",
    "autoRestartBlocked",
    "nonZeroResetBlocked",
})
_PHASE2_HOLD_KEYS = frozenset({
    "phase",
    "subtest",
    "runId",
    "payloadMass_kg",
    "oilTemp_C",
    "loadFactor",
    "cbvCreep_mm_per_h",
    "cbvReliefPressure_MPa",
    "hoseBurstPeakDescent_mps",
    "arrestDrop_mm",
    "spilledOil_mL",
    "autoRestartBlocked",
    "nonZeroResetBlocked",
})
_PHASE2_BURST_KEYS = frozenset({
    "phase",
    "subtest",
    "runId",
    "payloadMass_kg",
    "oilTemp_C",
    "lateralEccentricityFactor",
    "cbvCreep_mm_per_h",
    "cbvReliefPressure_MPa",
    "hoseBurstPeakDescent_mps",
    "arrestDrop_mm",
    "spilledOil_mL",
    "autoRestartBlocked",
    "nonZeroResetBlocked",
})
_PHASE3_KEYS = frozenset({
    "phase",
    "runId",
    "referenceElongation_pct",
    "slackSwitchTrip_ms",
    "safetyRelayLatched",
    "measuredTenPitch_mm",
    "retireFlagged",
    "autoRestartBlocked",
    "nonZeroResetBlocked",
})


def _finite(val: Any, label: str, *, positive: bool = False, non_negative: bool = False) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ConfigError(f"{label} must be a finite real number")
    try:
        out = float(val)
    except OverflowError as exc:
        raise ConfigError(f"{label} must be finite") from exc
    if not math.isfinite(out):
        raise ConfigError(f"{label} must be finite")
    if positive and out <= 0.0:
        raise ConfigError(f"{label} must be > 0")
    if non_negative and out < 0.0:
        raise ConfigError(f"{label} must be >= 0")
    return out


def _strict_bool(val: Any, label: str) -> bool:
    if not isinstance(val, bool):
        raise ConfigError(f"{label} must be a boolean")
    return val


def _strict_int(val: Any, label: str, *, minimum: int = 1) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < minimum:
        raise ConfigError(f"{label} must be an integer >= {minimum}")
    return val


def _non_empty_ascii(val: Any, label: str) -> str:
    if not isinstance(val, str) or not val.strip() or not val.isascii():
        raise ConfigError(f"{label} must be a non-empty pure ASCII string")
    return val


def _r(value: float, digits: int = 4) -> float:
    return round(value, digits) + 0.0


def _goodman_basquin_life(f_max_n: float, f_min_n: float, f_uts_n: float) -> dict[str, float]:
    f_a = 0.5 * (f_max_n - f_min_n)
    f_m = 0.5 * (f_max_n + f_min_n)
    goodman_denom = 1.0 - (f_m / f_uts_n)
    if f_max_n >= f_uts_n or goodman_denom <= 0.0 or f_a <= 0.0:
        raise ConfigError("chain tension exceeds static ultimate tensile boundary")
    f_eq = f_a / goodman_denom
    f_ae = GOODMAN_ENDURANCE_FRACTION_UTS * f_uts_n
    n_fatigue = BASQUIN_REF_CYCLES * ((f_ae / f_eq) ** BASQUIN_SLOPE_EXPONENT)
    return {
        "alternatingTension_N": _r(f_a, 2),
        "meanTension_N": _r(f_m, 2),
        "goodmanEquivalentAlternating_N": _r(f_eq, 2),
        "syntheticEnduranceRef_N": _r(f_ae, 2),
        "basquinFatigueLife_cycles": _r(n_fatigue, 1),
    }


def calculate_chain_fatigue_screen(
    model: MpgMechanicsInput,
    mech: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute deterministic SI ANSI #80 roller-chain fatigue, sprocket & wear-gauge screen (DI-MPG-CHN-001)."""
    g = STANDARD_GRAVITY_MPS2
    if mech is None:
        mech = calculate_mpg_mechanics(model)

    total_mass_kg = model.max_vehicle_mass_kg + model.pallet_steel_mass_kg
    static_weight_n = total_mass_kg * g
    f_uts_n = model.chain_uts_n
    a_proj_m2 = ANSI80_PIN_DIAMETER_M * ANSI80_BUSHING_LENGTH_M

    # Sprocket pitch geometry & polygonal (chordal) speed variation
    r_nom_m = ANSI80_PITCH_M / (2.0 * math.sin(math.pi / SPROCKET_NOMINAL_TEETH))
    r_cmp_m = ANSI80_PITCH_M / (2.0 * math.sin(math.pi / SPROCKET_COMPARISON_TEETH))
    chordal_nom_pct = (1.0 - math.cos(math.pi / SPROCKET_NOMINAL_TEETH)) * 100.0
    chordal_cmp_pct = (1.0 - math.cos(math.pi / SPROCKET_COMPARISON_TEETH)) * 100.0

    # Shared wear-elongation retirement baseline synced identically to AN-MPG-001A
    n_wear_cycles = (model.chain_elongation_limit_pct / model.chain_elongation_per_10k_pct) * 10000.0
    annual_cycles_per_bay = float(model.cycles_per_day) * 365.0
    wear_life_yr = n_wear_cycles / annual_cycles_per_bay

    # 1. Vertical 2:1 lift chain duty (BOM-MPG-LFT-001)
    f_vert_static_n = static_weight_n / float(model.chains_per_bay)
    f_vert_peak_n = (
        f_vert_static_n * model.dynamic_lift_factor * model.eccentric_load_factor
    ) / model.reeving_sheave_eff
    vert_p_brg_mpa = (f_vert_peak_n / a_proj_m2) / 1.0e6
    vert_pv_mpa_mps = vert_p_brg_mpa * model.lift_velocity_mps
    vert_sn = _goodman_basquin_life(f_vert_peak_n, VERTICAL_CHAIN_PRELOAD_N, f_uts_n)
    vert_n_fat = vert_sn["basquinFatigueLife_cycles"]
    vert_fat_yr = vert_n_fat / annual_cycles_per_bay
    vert_gov = "WEAR_ELONGATION_GOVERNS" if n_wear_cycles < vert_n_fat else "LINK_PLATE_FATIGUE_GOVERNS"

    # 2. Horizontal shuttle loop duty (BOM-MPG-SHT-001)
    # Upstream gearmotor efficiency losses do not increase roller-chain span tension; pull force
    # comes directly from AN-MPG-001A UHMWPE sliding friction + inertial acceleration peakDriveForce_N.
    f_shut_pull_n = float(mech["results"]["horizontalShuttle"]["uhmwpePolymerGuides"]["peakDriveForce_N"])
    f_shut_tight_n = SHUTTLE_CHAIN_PRELOAD_N + f_shut_pull_n
    shut_sag_mm = (
        (ANSI80_LINEAR_MASS_KG_M * g * (model.bay_shift_m ** 2)) / (8.0 * SHUTTLE_CHAIN_PRELOAD_N)
    ) * 1000.0
    shut_max_sag_mm = 0.015 * model.bay_shift_m * 1000.0
    shut_sn = _goodman_basquin_life(f_shut_tight_n, SHUTTLE_CHAIN_PRELOAD_N, f_uts_n)
    shut_n_fat = shut_sn["basquinFatigueLife_cycles"]
    shut_fat_yr = shut_n_fat / annual_cycles_per_bay
    shut_gov = "WEAR_ELONGATION_GOVERNS" if n_wear_cycles < shut_n_fat else "LINK_PLATE_FATIGUE_GOVERNS"

    # 3. 10-pitch wear gauge & slack-chain fault switch criteria (SR-MPG-012)
    warn_10p_mm = GAUGE_NOMINAL_10P_MM * (1.0 + GAUGE_WARNING_PCT / 100.0)
    retire_10p_mm = GAUGE_NOMINAL_10P_MM * (1.0 + model.chain_elongation_limit_pct / 100.0)
    climb_onset_pct = 3.0

    return {
        "traceId": "DI-MPG-CHN-001",
        "requirementIds": ["SR-MPG-002", "SR-MPG-012"],
        "chainDesignation": "ANSI #80 (ISO 16A) single-strand roller chain",
        "chainGeometry": {
            "pitch_mm": _r(ANSI80_PITCH_M * 1000.0, 2),
            "rollerDiameter_mm": _r(ANSI80_ROLLER_DIAMETER_M * 1000.0, 2),
            "pinDiameter_mm": _r(ANSI80_PIN_DIAMETER_M * 1000.0, 2),
            "bushingLength_mm": _r(ANSI80_BUSHING_LENGTH_M * 1000.0, 2),
            "projectedBearingArea_mm2": _r(a_proj_m2 * 1.0e6, 3),
            "linearMass_kg_m": ANSI80_LINEAR_MASS_KG_M,
            "ultimateTensileStrength_N": _r(f_uts_n, 1),
        },
        "sprocketAndChordalAction": {
            "nominalToothCount": SPROCKET_NOMINAL_TEETH,
            "nominalPitchRadius_m": _r(r_nom_m, 6),
            "nominalChordalSpeedVariation_pct": _r(chordal_nom_pct, 3),
            "comparisonToothCount": SPROCKET_COMPARISON_TEETH,
            "comparisonPitchRadius_m": _r(r_cmp_m, 6),
            "comparisonChordalSpeedVariation_pct": _r(chordal_cmp_pct, 3),
            "minimumRecommendedTeeth": 19,
        },
        "verticalLiftChain": {
            "linkedBomId": "BOM-MPG-LFT-001",
            "chainsPerBay": model.chains_per_bay,
            "staticTensionPerChain_N": _r(f_vert_static_n, 2),
            "peakDynamicEccentricTension_N": _r(f_vert_peak_n, 2),
            "tensionerPreload_N": VERTICAL_CHAIN_PRELOAD_N,
            "staticSafetyFactor": _r(f_uts_n / f_vert_static_n, 2),
            "peakDynamicEccentricSafetyFactor": _r(f_uts_n / f_vert_peak_n, 2),
            "pinBushingBearingPressure_MPa": _r(vert_p_brg_mpa, 2),
            "pinBushingPv_MPa_mps": _r(vert_pv_mpa_mps, 3),
            "fatigueModel": vert_sn,
            "fatigueLife_yr": _r(vert_fat_yr, 2),
            "wearRetirementLimit_pct": _r(model.chain_elongation_limit_pct, 2),
            "wearRetirementLife_cycles": _r(n_wear_cycles, 1),
            "wearRetirementLife_yr": _r(wear_life_yr, 2),
            "fatigueToWearLifeRatio": _r(vert_n_fat / n_wear_cycles, 2),
            "governingRetirementMode": vert_gov,
        },
        "horizontalShuttleChain": {
            "linkedBomId": "BOM-MPG-SHT-001",
            "tensionerPreload_N": SHUTTLE_CHAIN_PRELOAD_N,
            "palletPullForce_N": _r(f_shut_pull_n, 2),
            "tightSidePeakTension_N": _r(f_shut_tight_n, 2),
            "tightSideSafetyFactor": _r(f_uts_n / f_shut_tight_n, 2),
            "spanLength_m": _r(model.bay_shift_m, 3),
            "catenarySag_mm": _r(shut_sag_mm, 2),
            "maxAllowableCatenarySag_mm": _r(shut_max_sag_mm, 2),
            "withinCatenarySagLimit": shut_sag_mm <= shut_max_sag_mm,
            "fatigueModel": shut_sn,
            "fatigueLife_yr": _r(shut_fat_yr, 2),
            "wearRetirementLife_cycles": _r(n_wear_cycles, 1),
            "wearRetirementLife_yr": _r(wear_life_yr, 2),
            "fatigueToWearLifeRatio": _r(shut_n_fat / n_wear_cycles, 2),
            "governingRetirementMode": shut_gov,
        },
        "wearGaugeAndSlackSwitch": {
            "gaugePitchCount": GAUGE_PITCH_COUNT,
            "nominalTenPitchLength_mm": _r(GAUGE_NOMINAL_10P_MM, 2),
            "warningThreshold_pct": GAUGE_WARNING_PCT,
            "warningTenPitchLength_mm": _r(warn_10p_mm, 2),
            "retireThreshold_pct": _r(model.chain_elongation_limit_pct, 2),
            "retireTenPitchLength_mm": _r(retire_10p_mm, 2),
            "toothPitchClimbOnset_pct": climb_onset_pct,
            "pitchClimbSafetyMargin_pct": _r(climb_onset_pct - model.chain_elongation_limit_pct, 2),
            "slackSwitchTensionTrip_N": SLACK_SWITCH_TENSION_TRIP_N,
            "slackSwitchIdlerTravel_mm": SLACK_SWITCH_IDLER_TRAVEL_MM,
            "maxSlackFaultLatchLatency_ms": MAX_SLACK_FAULT_LATENCY_MS,
        },
    }


def _expected_pawl_arrest_load_n(
    payload_mass_kg: float,
    air_gap_mm: float,
    eccentric_factor: float,
    model: MpgMechanicsInput,
) -> float:
    w_n = payload_mass_kg * STANDARD_GRAVITY_MPS2
    h_m = air_gap_mm / 1000.0
    k_n_m = model.latch_stop_stiffness_n_m
    f_total_n = w_n * (1.0 + math.sqrt(1.0 + (2.0 * k_n_m * h_m) / w_n))
    return (f_total_n * eccentric_factor) / float(model.active_arrest_pawls)


def solve_mpg_bench_mechanics(
    model: MpgMechanicsInput,
    mech: dict[str, Any] | None = None,
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Size the instrumented LC-MPG-007 & IF-MPG-HYD-001 proof-bench test frame and acceptance ceilings."""
    g = STANDARD_GRAVITY_MPS2
    if mech is None:
        mech = calculate_mpg_mechanics(model)
    if detail is None:
        detail = calculate_mpg_detail(model)

    nom_mass_kg = model.max_vehicle_mass_kg + model.pallet_steel_mass_kg
    proof_factor = 1.25
    proof_mass_kg = nom_mass_kg * proof_factor

    # Twin HSS 180x180x9.5 mm bench columns (2.60 m height) matching gantry section
    b_o = model.col_outer_width_m
    b_i = b_o - 2.0 * model.col_wall_thickness_m
    col_area_m2 = (b_o ** 2) - (b_i ** 2)
    col_ix_m4 = ((b_o ** 4) - (b_i ** 4)) / 12.0
    bench_height_m = 2.60
    p_euler_col_n = (math.pi ** 2) * model.steel_e_pa * col_ix_m4 / (bench_height_m ** 2)

    # Worst-case Phase-1 over-drop (25 mm, 2580 kg, 1.15 eccentric) per-pawl arrest load
    pawl_arrest_15mm_n = _expected_pawl_arrest_load_n(nom_mass_kg, 15.0, model.eccentric_load_factor, model)
    pawl_arrest_20mm_n = _expected_pawl_arrest_load_n(nom_mass_kg, 20.0, model.eccentric_load_factor, model)
    pawl_arrest_25mm_n = _expected_pawl_arrest_load_n(nom_mass_kg, 25.0, model.eccentric_load_factor, model)

    # Gate 2 shear-yield SF >= 2.0 ceiling derived strictly from model.latch_pawl_yield_pa (450 MPa)
    pawl_shear_yield_cap_n = 0.577 * model.latch_pawl_yield_pa * model.latch_pawl_shear_area_m2
    pawl_shear_sf2_ceiling_n = 0.5 * pawl_shear_yield_cap_n
    pin_d_m = float(detail["dropLatchDetail"]["pivotPinDiameter_mm"]) / 1000.0
    pin_double_shear_cap_n = 0.577 * model.latch_pawl_yield_pa * (2.0 * math.pi * (pin_d_m ** 2) / 4.0)
    pin_double_shear_sf2_ceiling_n = 0.5 * pin_double_shear_cap_n

    # Bench column peak axial check under 25 mm eccentric arrest load
    bench_col_stress_mpa = (pawl_arrest_25mm_n / col_area_m2) / 1.0e6
    bench_col_yield_sf = (model.steel_fy_pa / 1.0e6) / bench_col_stress_mpa
    bench_col_euler_sf = p_euler_col_n / pawl_arrest_25mm_n

    dl = detail["dropLatchDetail"]
    hm = detail["hydraulicManifold"]
    phase1_drop_times_ms = [
        _r(math.sqrt(2.0 * (gap_mm / 1000.0) / g) * 1000.0, 2)
        for gap_mm in BENCH_PHASE1_FACTORS[1][2]
    ]

    return {
        "loadCaseIds": ["LC-MPG-007", "LC-MPG-001", "LC-MPG-004"],
        "interfaceIds": ["IF-MPG-MEC-002", "IF-MPG-HYD-001", "IF-MPG-SAF-001", "IF-MPG-SAF-002"],
        "nominalCarriageMass_kg": _r(nom_mass_kg, 1),
        "proofOverloadFactor": proof_factor,
        "proofCarriageMass_kg": _r(proof_mass_kg, 1),
        "testFrameColumnSpec": f"Twin HSS {round(b_o * 1000.0):.0f}x{round(b_o * 1000.0):.0f}x{round(model.col_wall_thickness_m * 1000.0, 1)} mm, H={bench_height_m:.2f} m",
        "benchColumnPeakArrestStress_MPa": _r(bench_col_stress_mpa, 2),
        "benchColumnYieldSafetyRatio": _r(bench_col_yield_sf, 2),
        "benchColumnEulerSafetyRatio": _r(bench_col_euler_sf, 2),
        "expectedEccentricPawlArrest15mm_N": _r(pawl_arrest_15mm_n, 1),
        "expectedEccentricPawlArrest20mm_N": _r(pawl_arrest_20mm_n, 1),
        "expectedEccentricPawlArrest25mm_N": _r(pawl_arrest_25mm_n, 1),
        "pawlYieldStrength_MPa": _r(model.latch_pawl_yield_pa / 1.0e6, 1),
        "pawlShearYieldCapacity_N": _r(pawl_shear_yield_cap_n, 1),
        "pawlShearYieldCeilingSF2_N": _r(pawl_shear_sf2_ceiling_n, 1),
        "pivotPinDoubleShearCeilingSF2_N": _r(pin_double_shear_sf2_ceiling_n, 1),
        "nominalEdgeCaptureTime_ms": float(dl["edgeCaptureEngagementTime_ms"]),
        "nominalFullStrokeLockTime_ms": float(dl["fullStrokeLockTime_ms"]),
        "operational15mmFreeDropTime_ms": float(dl["gravityFreeDropTime_ms"]),
        "phase1FreeDropTimes_ms": phase1_drop_times_ms,
        "cbvCrackingSetting_MPa": float(hm["counterbalanceCrackingSetting_MPa"]),
        "primaryReliefSetting_MPa": float(hm["primaryReliefSetting_MPa"]),
        "hoseBurstMaxDescentVelocity_mps": float(hm["hoseBurstBoundedDescentVelocity_mps"]),
        "secondaryDripPanMinimumVolume_L": float(hm["secondaryDripPanMinimumVolume_L"]),
        "quickDumpValveMaxOpeningTime_ms": 15.0,
        "instrumentationRequirements": {
            "daqMinSampleRate_Hz": 1000,
            "arrestLoadCellRating_N": 150000.0,
            "lvdtResolution_mm": 0.05,
            "pressureTransducerRating_MPa": 40.0,
            "highSpeedOpticalPawlGateRequired": True,
        },
    }


def _canonical_matrix_lookup() -> dict[str, dict[str, Any]]:
    lookup: dict[str, dict[str, Any]] = {}
    for row_idx, levels in enumerate(BENCH_L9_ARRAY, start=1):
        mass = BENCH_PHASE1_FACTORS[0][2][levels[0]]
        gap = BENCH_PHASE1_FACTORS[1][2][levels[1]]
        temp = BENCH_PHASE1_FACTORS[2][2][levels[2]]
        ecc = BENCH_PHASE1_FACTORS[3][2][levels[3]]
        for rep in range(1, BENCH_PHASE1_REPLICATES + 1):
            run_id = f"DL-R{row_idx}-{rep}"
            lookup[run_id] = {
                "phase": "DROP_LATCH_L9",
                "runId": run_id,
                "replicate": rep,
                "payloadMass_kg": mass,
                "freeDropAirGap_mm": gap,
                "ambientGreaseTemp_C": temp,
                "lateralEccentricityFactor": ecc,
            }
    for spec in BENCH_PHASE2_SPECS:
        lookup[spec["runId"]] = {"phase": "HYD_CBV_BURST", **spec}
    for spec in BENCH_PHASE3_SPECS:
        lookup[spec["runId"]] = {"phase": "CHAIN_SLACK_GAUGE", **spec}
    return lookup


def build_mpg_bench_test_matrix() -> dict[str, Any]:
    """Return canonical 3-phase, 37-run proof-bench matrix for OCE-MPG-01."""
    phase1_conditions = []
    for row_idx, levels in enumerate(BENCH_L9_ARRAY, start=1):
        phase1_conditions.append({
            "conditionId": f"DL-R{row_idx}",
            "replicates": BENCH_PHASE1_REPLICATES,
            "payloadMass_kg": BENCH_PHASE1_FACTORS[0][2][levels[0]],
            "freeDropAirGap_mm": BENCH_PHASE1_FACTORS[1][2][levels[1]],
            "ambientGreaseTemp_C": BENCH_PHASE1_FACTORS[2][2][levels[2]],
            "lateralEccentricityFactor": BENCH_PHASE1_FACTORS[3][2][levels[3]],
        })
    p1_count = len(phase1_conditions) * BENCH_PHASE1_REPLICATES
    p2_count = len(BENCH_PHASE2_SPECS)
    p3_count = len(BENCH_PHASE3_SPECS)
    return {
        "phase1ArrayId": "L9(3^4)",
        "phase1Factors": [
            {"name": name, "unit": unit, "levels": list(levels)}
            for name, unit, levels in BENCH_PHASE1_FACTORS
        ],
        "phase1ReplicatesPerCondition": BENCH_PHASE1_REPLICATES,
        "phase1Conditions": phase1_conditions,
        "phase1DropLatchCount": p1_count,
        "phase2HydCbvBurstSpecs": [dict(spec) for spec in BENCH_PHASE2_SPECS],
        "phase2HydCbvBurstCount": p2_count,
        "phase3ChainSlackGaugeSpecs": [dict(spec) for spec in BENCH_PHASE3_SPECS],
        "phase3ChainSlackGaugeCount": p3_count,
        "faultTriggeringRunCount": p1_count + 4 + p3_count,
        "totalRequiredRuns": p1_count + p2_count + p3_count,
    }


def parse_mpg_bench_records(raw: Any) -> dict[str, Any]:
    """Strictly parse and privacy-screen an AN-MPG-004A proof-bench run-record document."""
    reject_private_location_data(raw, "mpg-bench-records")
    doc = _mapping(raw, "mpg-bench-records")
    _keys(doc, set(_ROOT_REQUIRED_KEYS), set(), "mpg-bench-records")

    spdx = _non_empty_ascii(doc["spdxLicenseIdentifier"], "spdxLicenseIdentifier")
    if spdx not in ("CERN-OHL-S-2.0", "Apache-2.0", "CC-BY-SA-4.0"):
        raise ConfigError(f"unsupported spdxLicenseIdentifier: {spdx}")
    if doc["schema"] != MPG_BENCH_INPUT_SCHEMA:
        raise ConfigError(f"schema must be {MPG_BENCH_INPUT_SCHEMA!r}")
    if doc["schemaVersion"] != "1.0.0":
        raise ConfigError("schemaVersion must be '1.0.0'")
    if doc["platform"] != "OCE-MPG-01":
        raise ConfigError("platform must be 'OCE-MPG-01'")
    if doc["analysisId"] != MPG_BENCH_ANALYSIS_ID:
        raise ConfigError(f"analysisId must be {MPG_BENCH_ANALYSIS_ID!r}")
    prov = _non_empty_ascii(doc["dataProvenance"], "dataProvenance")
    if prov not in (MPG_BENCH_SYNTHETIC_PROVENANCE, MPG_BENCH_USER_PROVENANCE):
        raise ConfigError("unsupported dataProvenance")
    if doc["physicalValidationPerformed"] is not False:
        raise ConfigError("physicalValidationPerformed must remain false")
    notice = _non_empty_ascii(doc["syntheticNotice"], "syntheticNotice")

    runs_raw = doc["runs"]
    if not isinstance(runs_raw, list) or not runs_raw:
        raise ConfigError("runs must be a non-empty array")

    canonical = _canonical_matrix_lookup()
    seen_ids: set[str] = set()
    parsed_runs: list[dict[str, Any]] = []

    for idx, item in enumerate(runs_raw):
        label = f"runs[{idx}]"
        row = _mapping(item, label)
        run_id = _non_empty_ascii(row.get("runId"), f"{label}.runId")
        if run_id in seen_ids:
            raise ConfigError(f"duplicate bench runId: {run_id}")
        if run_id not in canonical:
            raise ConfigError(f"unknown bench runId {run_id!r}; not in canonical 37-run matrix")
        seen_ids.add(run_id)
        expected = canonical[run_id]
        phase = _non_empty_ascii(row.get("phase"), f"{label}.phase")
        if phase != expected["phase"]:
            raise ConfigError(f"{run_id}: phase {phase!r} does not match expected {expected['phase']!r}")

        if phase == "DROP_LATCH_L9":
            _keys(row, set(_PHASE1_KEYS), set(), label)
            rep = _strict_int(row["replicate"], f"{run_id}.replicate", minimum=1)
            if rep != expected["replicate"]:
                raise ConfigError(f"{run_id}: replicate {rep} != expected {expected['replicate']}")
            for fac in ("payloadMass_kg", "freeDropAirGap_mm", "ambientGreaseTemp_C", "lateralEccentricityFactor"):
                val = _finite(row[fac], f"{run_id}.{fac}")
                if not math.isclose(val, expected[fac], rel_tol=0.0, abs_tol=1e-9):
                    raise ConfigError(f"{run_id}: {fac}={val} does not match canonical L9 level {expected[fac]}")
            parsed_runs.append({
                "phase": phase,
                "runId": run_id,
                "replicate": rep,
                "payloadMass_kg": expected["payloadMass_kg"],
                "freeDropAirGap_mm": expected["freeDropAirGap_mm"],
                "ambientGreaseTemp_C": expected["ambientGreaseTemp_C"],
                "lateralEccentricityFactor": expected["lateralEccentricityFactor"],
                "pawlFullLockTime_ms": _finite(row["pawlFullLockTime_ms"], f"{run_id}.pawlFullLockTime_ms", positive=True),
                "pawlEngagedSwitchConfirmed": _strict_bool(row["pawlEngagedSwitchConfirmed"], f"{run_id}.pawlEngagedSwitchConfirmed"),
                "peakPawlArrestLoad_N": _finite(row["peakPawlArrestLoad_N"], f"{run_id}.peakPawlArrestLoad_N", non_negative=True),
                "residualPermanentSet_mm": _finite(row["residualPermanentSet_mm"], f"{run_id}.residualPermanentSet_mm", non_negative=True),
                "autoRestartBlocked": _strict_bool(row["autoRestartBlocked"], f"{run_id}.autoRestartBlocked"),
                "nonZeroResetBlocked": _strict_bool(row["nonZeroResetBlocked"], f"{run_id}.nonZeroResetBlocked"),
            })
        elif phase == "HYD_CBV_BURST":
            subtest = _non_empty_ascii(row.get("subtest"), f"{run_id}.subtest")
            if subtest != expected["subtest"]:
                raise ConfigError(f"{run_id}: subtest {subtest!r} != expected {expected['subtest']!r}")
            if subtest == "static_hold":
                _keys(row, set(_PHASE2_HOLD_KEYS), set(), label)
                for fac in ("payloadMass_kg", "oilTemp_C", "loadFactor"):
                    val = _finite(row[fac], f"{run_id}.{fac}")
                    if not math.isclose(val, expected[fac], rel_tol=0.0, abs_tol=1e-9):
                        raise ConfigError(f"{run_id}: {fac}={val} != canonical {expected[fac]}")
                for null_field in (
                    "hoseBurstPeakDescent_mps",
                    "arrestDrop_mm",
                    "spilledOil_mL",
                    "autoRestartBlocked",
                    "nonZeroResetBlocked",
                ):
                    if row[null_field] is not None:
                        raise ConfigError(f"{run_id}: static_hold field {null_field} must be null")
                parsed_runs.append({
                    "phase": phase,
                    "subtest": subtest,
                    "runId": run_id,
                    "payloadMass_kg": expected["payloadMass_kg"],
                    "oilTemp_C": expected["oilTemp_C"],
                    "loadFactor": expected["loadFactor"],
                    "cbvCreep_mm_per_h": _finite(row["cbvCreep_mm_per_h"], f"{run_id}.cbvCreep_mm_per_h", non_negative=True),
                    "cbvReliefPressure_MPa": _finite(row["cbvReliefPressure_MPa"], f"{run_id}.cbvReliefPressure_MPa", positive=True),
                    "hoseBurstPeakDescent_mps": None,
                    "arrestDrop_mm": None,
                    "spilledOil_mL": None,
                    "autoRestartBlocked": None,
                    "nonZeroResetBlocked": None,
                })
            else:
                _keys(row, set(_PHASE2_BURST_KEYS), set(), label)
                for fac in ("payloadMass_kg", "oilTemp_C", "lateralEccentricityFactor"):
                    val = _finite(row[fac], f"{run_id}.{fac}")
                    if not math.isclose(val, expected[fac], rel_tol=0.0, abs_tol=1e-9):
                        raise ConfigError(f"{run_id}: {fac}={val} != canonical {expected[fac]}")
                for null_field in ("cbvCreep_mm_per_h", "cbvReliefPressure_MPa"):
                    if row[null_field] is not None:
                        raise ConfigError(f"{run_id}: hose_burst field {null_field} must be null")
                parsed_runs.append({
                    "phase": phase,
                    "subtest": subtest,
                    "runId": run_id,
                    "payloadMass_kg": expected["payloadMass_kg"],
                    "oilTemp_C": expected["oilTemp_C"],
                    "lateralEccentricityFactor": expected["lateralEccentricityFactor"],
                    "cbvCreep_mm_per_h": None,
                    "cbvReliefPressure_MPa": None,
                    "hoseBurstPeakDescent_mps": _finite(row["hoseBurstPeakDescent_mps"], f"{run_id}.hoseBurstPeakDescent_mps", non_negative=True),
                    "arrestDrop_mm": _finite(row["arrestDrop_mm"], f"{run_id}.arrestDrop_mm", non_negative=True),
                    "spilledOil_mL": _finite(row["spilledOil_mL"], f"{run_id}.spilledOil_mL", non_negative=True),
                    "autoRestartBlocked": _strict_bool(row["autoRestartBlocked"], f"{run_id}.autoRestartBlocked"),
                    "nonZeroResetBlocked": _strict_bool(row["nonZeroResetBlocked"], f"{run_id}.nonZeroResetBlocked"),
                })
        else:  # CHAIN_SLACK_GAUGE
            _keys(row, set(_PHASE3_KEYS), set(), label)
            ref_pct = _finite(row["referenceElongation_pct"], f"{run_id}.referenceElongation_pct", non_negative=True)
            if not math.isclose(ref_pct, expected["referenceElongation_pct"], rel_tol=0.0, abs_tol=1e-9):
                raise ConfigError(f"{run_id}: referenceElongation_pct={ref_pct} != canonical {expected['referenceElongation_pct']}")
            parsed_runs.append({
                "phase": phase,
                "runId": run_id,
                "referenceElongation_pct": expected["referenceElongation_pct"],
                "slackSwitchTrip_ms": _finite(row["slackSwitchTrip_ms"], f"{run_id}.slackSwitchTrip_ms", positive=True),
                "safetyRelayLatched": _strict_bool(row["safetyRelayLatched"], f"{run_id}.safetyRelayLatched"),
                "measuredTenPitch_mm": _finite(row["measuredTenPitch_mm"], f"{run_id}.measuredTenPitch_mm", positive=True),
                "retireFlagged": _strict_bool(row["retireFlagged"], f"{run_id}.retireFlagged"),
                "autoRestartBlocked": _strict_bool(row["autoRestartBlocked"], f"{run_id}.autoRestartBlocked"),
                "nonZeroResetBlocked": _strict_bool(row["nonZeroResetBlocked"], f"{run_id}.nonZeroResetBlocked"),
            })

    canonical_json = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "spdxLicenseIdentifier": spdx,
        "dataProvenance": prov,
        "syntheticNotice": notice,
        "recordsSha256": hashlib.sha256(canonical_json).hexdigest(),
        "runs": sorted(parsed_runs, key=lambda r: r["runId"]),
    }


def load_mpg_bench_records(path: str | Path) -> dict[str, Any]:
    return parse_mpg_bench_records(load_json(path))


def _check(
    run: dict[str, Any],
    field: str,
    operator: str,
    limit: float | bool | list[float],
    unit: str | None = None,
) -> dict[str, Any]:
    """Grade one reading and retain the comparison that determined its outcome."""
    observed = run[field]
    if operator == "<":
        passed = observed < limit
    elif operator == "<=":
        passed = observed <= limit
    elif operator == "==":
        passed = observed == limit
    elif operator == "betweenInclusive":
        passed = limit[0] <= observed <= limit[1]
    else:
        raise ValueError(f"unsupported bench comparison: {operator}")
    return {
        "runId": run["runId"], "field": field, "observed": observed,
        "operator": operator, "limit": limit, "unit": unit, "passed": passed,
    }


def _interval(center: Decimal, tolerance: Decimal) -> list[float]:
    # Construct endpoints from the decimal specifications, then compare the
    # supplied float directly. Subtracting two readings can reject exact limits.
    return [float(center - tolerance), float(center + tolerance)]


def _gauge_interval(reference_pct: float) -> list[float]:
    length = Decimal(str(GAUGE_NOMINAL_10P_MM)) * (1 + Decimal(str(reference_pct)) / 100)
    return _interval(length, Decimal(str(MAX_GAUGE_ERROR_MM)))


def _drop_time_ms(run: dict[str, Any]) -> float:
    return math.sqrt(2.0 * (run["freeDropAirGap_mm"] / 1000.0) / STANDARD_GRAVITY_MPS2) * 1000.0


def analyze_mpg_bench_records(
    parsed_records: dict[str, Any],
    model: MpgMechanicsInput,
    detail: dict[str, Any] | None = None,
    bench: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate proof-bench run records against all 7 deterministic acceptance gates."""
    if bench is None:
        bench = solve_mpg_bench_mechanics(model, detail=detail)
    canonical = _canonical_matrix_lookup()
    by_id = {r["runId"]: r for r in parsed_records["runs"]}
    missing_ids = sorted(set(canonical) - set(by_id))

    p1_expected = [rid for rid, spec in canonical.items() if spec["phase"] == "DROP_LATCH_L9"]
    p2_hold_expected = [rid for rid, spec in canonical.items() if spec.get("subtest") == "static_hold"]
    p2_burst_expected = [rid for rid, spec in canonical.items() if spec.get("subtest") == "hose_burst"]
    p3_expected = [rid for rid, spec in canonical.items() if spec["phase"] == "CHAIN_SLACK_GAUGE"]
    fault_expected = p1_expected + p2_burst_expected + p3_expected

    def supplied(ids: list[str]) -> list[dict[str, Any]]:
        return [by_id[rid] for rid in ids if rid in by_id]

    p1_runs = supplied(p1_expected)
    p2_hold_runs = supplied(p2_hold_expected)
    p2_burst_runs = supplied(p2_burst_expected)
    p3_runs = supplied(p3_expected)

    target = Decimal(str(bench["cbvCrackingSetting_MPa"]))
    pressure_range = _interval(target, target * Decimal(str(CBV_PRESSURE_TOLERANCE_FRAC)))
    max_arrest_drop_mm = float(Decimal(str(model.latch_free_drop_m)) * 1000)

    def grade(
        expected: list[str],
        evaluate: Callable[[dict[str, Any]], tuple[dict[str, Any], ...]],
    ) -> dict[str, Any]:
        checks = [check for run in supplied(expected) for check in evaluate(run)]
        missing = [rid for rid in expected if rid not in by_id]
        return {
            "runsRequired": len(expected),
            "runsSupplied": len(expected) - len(missing),
            "missingRunIds": missing,
            "failedRunIds": sorted({c["runId"] for c in checks if not c["passed"]}),
            "checks": checks,
        }

    diagnostics = {
        "pawlLockBeforeGravityDrop": grade(p1_expected, lambda r: (
            _check(r, "pawlEngagedSwitchConfirmed", "==", True),
            _check(r, "pawlFullLockTime_ms", "<", _drop_time_ms(r), "ms"),
        )),
        "latchArrestLoadAndYieldMargin": grade(p1_expected, lambda r: (
            _check(r, "peakPawlArrestLoad_N", "<=", bench["pawlShearYieldCeilingSF2_N"], "N"),
            _check(r, "residualPermanentSet_mm", "<=", MAX_PAWL_PERMANENT_SET_MM, "mm"),
        )),
        "cbvZeroCreepHolding": grade(p2_hold_expected, lambda r: (
            _check(r, "cbvCreep_mm_per_h", "<=", MAX_CBV_CREEP_MM_PER_H, "mm/h"),
            _check(r, "cbvReliefPressure_MPa", "betweenInclusive", pressure_range, "MPa"),
        )),
        "hoseBurstBoundedDescent": grade(p2_burst_expected, lambda r: (
            _check(r, "hoseBurstPeakDescent_mps", "<=", bench["hoseBurstMaxDescentVelocity_mps"], "m/s"),
            _check(r, "arrestDrop_mm", "<=", max_arrest_drop_mm, "mm"),
            _check(r, "spilledOil_mL", "<=", MAX_HOSE_BURST_SPILL_ML, "mL"),
        )),
        "slackChainFaultLatchLatency": grade(p3_expected, lambda r: (
            _check(r, "slackSwitchTrip_ms", "<=", MAX_SLACK_FAULT_LATENCY_MS, "ms"),
            _check(r, "safetyRelayLatched", "==", True),
        )),
        "chainPitchElongationGauge": grade(p3_expected, lambda r: (
            _check(r, "measuredTenPitch_mm", "betweenInclusive", _gauge_interval(r["referenceElongation_pct"]), "mm"),
            _check(r, "retireFlagged", "==", r["referenceElongation_pct"] >= model.chain_elongation_limit_pct),
        )),
        "zeroUncommandedRestart": grade(fault_expected, lambda r: (
            _check(r, "autoRestartBlocked", "==", True),
            _check(r, "nonZeroResetBlocked", "==", True),
        )),
    }
    # A known violation takes precedence even when other runs are missing.
    gate_status = {
        name: "FAIL" if info["failedRunIds"] else "INSUFFICIENT" if info["missingRunIds"] else "PASS"
        for name, info in diagnostics.items()
    }

    p1_summary = {
        "runsSupplied": len(p1_runs),
        "runsRequired": len(p1_expected),
        "maxPawlFullLockTime_ms": _r(max(r["pawlFullLockTime_ms"] for r in p1_runs), 2) if p1_runs else None,
        "minTimeMarginBeforeGravityDrop_ms": (
            _r(
                min(
                    _drop_time_ms(r) - r["pawlFullLockTime_ms"]
                    for r in p1_runs
                ),
                2,
            )
            if p1_runs
            else None
        ),
        "maxPeakPawlArrestLoad_N": _r(max(r["peakPawlArrestLoad_N"] for r in p1_runs), 1) if p1_runs else None,
        "maxResidualPermanentSet_mm": _r(max(r["residualPermanentSet_mm"] for r in p1_runs), 3) if p1_runs else None,
    }
    p2_summary = {
        "staticHoldRunsSupplied": len(p2_hold_runs),
        "staticHoldRunsRequired": len(p2_hold_expected),
        "hoseBurstRunsSupplied": len(p2_burst_runs),
        "hoseBurstRunsRequired": len(p2_burst_expected),
        "maxCbvCreep_mm_per_h": _r(max(r["cbvCreep_mm_per_h"] for r in p2_hold_runs), 3) if p2_hold_runs else None,
        "maxHoseBurstDescent_mps": (
            _r(max(r["hoseBurstPeakDescent_mps"] for r in p2_burst_runs), 4) if p2_burst_runs else None
        ),
        "maxHoseBurstArrestDrop_mm": _r(max(r["arrestDrop_mm"] for r in p2_burst_runs), 2) if p2_burst_runs else None,
        "maxSpilledOil_mL": _r(max(r["spilledOil_mL"] for r in p2_burst_runs), 2) if p2_burst_runs else None,
    }
    p3_summary = {
        "runsSupplied": len(p3_runs),
        "runsRequired": len(p3_expected),
        "maxSlackSwitchTrip_ms": _r(max(r["slackSwitchTrip_ms"] for r in p3_runs), 2) if p3_runs else None,
        "maxGaugeAbsoluteError_mm": (
            _r(
                max(
                    abs(r["measuredTenPitch_mm"] - GAUGE_NOMINAL_10P_MM * (1.0 + r["referenceElongation_pct"] / 100.0))
                    for r in p3_runs
                ),
                3,
            )
            if p3_runs
            else None
        ),
    }

    return {
        "dataProvenance": parsed_records["dataProvenance"],
        "recordsSha256": parsed_records["recordsSha256"],
        "runsSupplied": len(by_id),
        "runsRequired": len(canonical),
        "allRequiredMatrixRunsPresent": len(missing_ids) == 0,
        "missingRunIds": missing_ids,
        "phaseSummaries": {
            "phase1DropLatch": p1_summary,
            "phase2HydCbvBurst": p2_summary,
            "phase3ChainSlackGauge": p3_summary,
        },
        "gateStatus": gate_status,
        "gateDiagnostics": diagnostics,
        "allGatesPass": all(gate_status[name] == "PASS" for name in MPG_BENCH_GATE_NAMES),
    }


def calculate_mpg_bench(
    model: MpgMechanicsInput,
    parsed_records: dict[str, Any],
) -> dict[str, Any]:
    """Run complete deterministic AN-MPG-004A roller-chain fatigue & proof-bench evaluation."""
    mech = calculate_mpg_mechanics(model)
    detail = calculate_mpg_detail(model)
    chain = calculate_chain_fatigue_screen(model, mech=mech)
    bench = solve_mpg_bench_mechanics(model, mech=mech, detail=detail)
    matrix = build_mpg_bench_test_matrix()
    analysis = analyze_mpg_bench_records(parsed_records, model, detail=detail, bench=bench)
    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_BENCH_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_BENCH_ANALYSIS_ID,
        "analysisType": MPG_BENCH_ANALYSIS_TYPE,
        "status": MPG_BENCH_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "unitSystem": "SI",
        "coordinateConvention": MPG_BENCH_COORDINATE_CONVENTION,
        "mechanicsInputSha256": model.input_sha256,
        "traceIds": list(MPG_BENCH_TRACE_IDS),
        "syntheticNotice": MPG_BENCH_SYNTHETIC_NOTICE,
        "chainFatigueAndWear": chain,
        "benchRigMechanics": bench,
        "testMatrix": matrix,
        "recordAnalysis": analysis,
        "drawingFiles": [MPG_BENCH_DRAWING_FILE],
        "exclusions": list(MPG_BENCH_EXCLUSIONS),
        "limitations": list(MPG_BENCH_LIMITATIONS),
    }


def mpg_bench_result_json(result: dict[str, Any]) -> str:
    text = json.dumps(result, indent=2, sort_keys=False, ensure_ascii=True, allow_nan=False) + "\n"
    if not text.isascii():
        raise ValueError("AN-MPG-004A JSON result must remain pure ASCII")
    return text


def governing_chain_life(chain: dict[str, Any]) -> tuple[float, float]:
    """Return cycles and years for the limiting mode selected by the fatigue screen."""
    if chain["governingRetirementMode"] == "LINK_PLATE_FATIGUE_GOVERNS":
        return chain["fatigueModel"]["basquinFatigueLife_cycles"], chain["fatigueLife_yr"]
    return chain["wearRetirementLife_cycles"], chain["wearRetirementLife_yr"]


def render_mpg_bench_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render deterministic 3-panel pure-ASCII SVG drawing DWG-MPG-04-proof-bench-and-chain-gauge.svg."""
    ch = result["chainFatigueAndWear"]
    vert = ch["verticalLiftChain"]
    shut = ch["horizontalShuttleChain"]
    life_cycles, life_years = governing_chain_life(vert)
    sag_sign = "&lt;=" if shut["withinCatenarySagLimit"] else "&gt;"
    gauge = ch["wearGaugeAndSlackSwitch"]
    spr = ch["sprocketAndChordalAction"]
    bm = result["benchRigMechanics"]
    ra = result["recordAnalysis"]
    gs = ra["gateStatus"]
    instr = bm["instrumentationRequirements"]
    op_drop_mm = round(0.5 * STANDARD_GRAVITY_MPS2 * ((bm["operational15mmFreeDropTime_ms"] / 1000.0) ** 2) * 1000.0, 1)
    col_label = bm["testFrameColumnSpec"].split(",")[0].replace("Twin ", "")

    header = _SVG_HEADER if standalone else ""
    gate_rows: list[str] = []
    for idx, gname in enumerate(MPG_BENCH_GATE_NAMES):
        y = 485 + idx * 24
        st = gs[gname]
        color = "#15803d" if st == "PASS" else ("#b45309" if st == "INSUFFICIENT" else "#b91c1c")
        gate_rows.append(
            f'  <text x="640" y="{y}" font-size="11" fill="#0f172a">{xml_escape(gname)}</text>\n'
            f'  <rect x="900" y="{y - 12}" width="110" height="17" rx="3" fill="{color}"/>\n'
            f'  <text x="955" y="{y}" font-size="10" font-weight="bold" fill="#ffffff" text-anchor="middle">{xml_escape(st)}</text>'
        )
    gates_svg = "\n".join(gate_rows)

    svg = (
        f'{header}'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 720" width="1120" height="720" '
        f'font-family="monospace">\n'
        f'  <rect x="0" y="0" width="1120" height="720" fill="#f8fafc"/>\n'
        f'  <rect x="16" y="14" width="1088" height="34" fill="#7f1d1d" rx="4"/>\n'
        f'  <text x="560" y="36" font-size="13" font-weight="bold" fill="#ffffff" text-anchor="middle">'
        f'{xml_escape(_BANNER)}</text>\n'
        f'  <text x="20" y="70" font-size="16" font-weight="bold" fill="#0f172a">'
        f'DWG-MPG-04: OCE-MPG-01 Proof Bench (LC-MPG-007 / IF-MPG-HYD-001) &amp; ANSI #80 Chain Gauge (DI-MPG-CHN-001)</text>\n'
        f'  <text x="20" y="88" font-size="11" fill="#475569">'
        f'Analysis: {xml_escape(result["analysisId"])} | Provenance: {xml_escape(ra["dataProvenance"])} | '
        f'Runs: {ra["runsSupplied"]}/{ra["runsRequired"]} | physicalValidationPerformed=false</text>\n'
        # Panel A: Drop-Latch & Hose-Burst Proof Bench
        f'  <rect x="20" y="102" width="585" height="598" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="34" y="124" font-size="13" font-weight="bold" fill="#1e293b">'
        f'PANEL A: LC-MPG-007 &amp; IF-MPG-HYD-001 INSTRUMENTED PROOF BENCH</text>\n'
        # Twin HSS 180 columns
        f'  <rect x="95" y="160" width="28" height="400" fill="#cbd5e1" stroke="#0f172a" stroke-width="1.5"/>\n'
        f'  <rect x="335" y="160" width="28" height="400" fill="#cbd5e1" stroke="#0f172a" stroke-width="1.5"/>\n'
        f'  <rect x="85" y="146" width="288" height="22" fill="#94a3b8" stroke="#0f172a" stroke-width="1.5"/>\n'
        f'  <rect x="75" y="560" width="308" height="18" fill="#64748b" stroke="#0f172a" stroke-width="1.5"/>\n'
        # 2:1 Reeved Cylinder + CBV + Quick-Dump Valve
        f'  <rect x="214" y="168" width="30" height="130" fill="#dbeafe" stroke="#1d4ed8" stroke-width="1.5"/>\n'
        f'  <line x1="229" y1="298" x2="229" y2="355" stroke="#1d4ed8" stroke-width="4"/>\n'
        f'  <circle cx="229" cy="355" r="14" fill="#fef08a" stroke="#854d0e" stroke-width="1.5"/>\n'
        f'  <text x="229" y="236" font-size="9" fill="#1e3a8a" text-anchor="middle">2:1</text>\n'
        # Test carriage and drop latches
        f'  <rect x="135" y="380" width="188" height="42" fill="#e2e8f0" stroke="#0f172a" stroke-width="1.5"/>\n'
        f'  <text x="229" y="405" font-size="11" font-weight="bold" fill="#0f172a" text-anchor="middle">'
        f'TEST CARRIAGE (380-3225 kg)</text>\n'
        f'  <polygon points="123,418 143,418 143,432 123,426" fill="#dc2626" stroke="#7f1d1d"/>\n'
        f'  <polygon points="335,418 315,418 315,432 335,426" fill="#dc2626" stroke="#7f1d1d"/>\n'
        # Drip pan (60.5 L)
        f'  <rect x="105" y="532" width="248" height="28" fill="#fef3c7" stroke="#b45309" stroke-width="1.5"/>\n'
        f'  <text x="229" y="550" font-size="10" fill="#92400e" text-anchor="middle">'
        f'SECONDARY DRIP PAN &gt;= {bm["secondaryDripPanMinimumVolume_L"]:.1f} L (110% HPU)</text>\n'
        # HPU + Quick-dump burst simulator box
        f'  <rect x="410" y="210" width="170" height="86" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.5" rx="3"/>\n'
        f'  <text x="495" y="230" font-size="10" font-weight="bold" fill="#1e3a8a" text-anchor="middle">IF-MPG-HYD-001 RIG</text>\n'
        f'  <text x="420" y="248" font-size="10" fill="#1e293b">CBV crack: {bm["cbvCrackingSetting_MPa"]:.2f} MPa</text>\n'
        f'  <text x="420" y="264" font-size="10" fill="#1e293b">Burst &lt;= {bm["hoseBurstMaxDescentVelocity_mps"]:.3f} m/s</text>\n'
        f'  <text x="420" y="280" font-size="10" fill="#1e293b">Dump valve &lt;= {bm["quickDumpValveMaxOpeningTime_ms"]:.0f} ms</text>\n'
        f'  <line x1="244" y1="250" x2="410" y2="250" stroke="#1d4ed8" stroke-width="2" stroke-dasharray="5,3"/>\n'
        # Instrumentation callout box
        f'  <rect x="410" y="320" width="170" height="148" fill="#f8fafc" stroke="#475569" stroke-width="1.2" rx="3"/>\n'
        f'  <text x="495" y="340" font-size="10" font-weight="bold" fill="#0f172a" text-anchor="middle">INSTRUMENTATION</text>\n'
        f'  <text x="420" y="358" font-size="10" fill="#1e293b">DAQ: &gt;= {instr["daqMinSampleRate_Hz"]} Hz</text>\n'
        f'  <text x="420" y="374" font-size="10" fill="#1e293b">Load cell: {instr["arrestLoadCellRating_N"] / 1000.0:.0f} kN</text>\n'
        f'  <text x="420" y="390" font-size="10" fill="#1e293b">LVDT: +/- {instr["lvdtResolution_mm"]:.2f} mm</text>\n'
        f'  <text x="420" y="406" font-size="10" fill="#1e293b">Pressure: {instr["pressureTransducerRating_MPa"]:.0f} MPa</text>\n'
        f'  <text x="420" y="422" font-size="10" fill="#1e293b">Optical pawl gate</text>\n'
        f'  <text x="420" y="438" font-size="10" fill="#1e293b">Gaps: 15/20/25 mm</text>\n'
        f'  <text x="420" y="454" font-size="10" fill="#1e293b">Temp: -10/20/50 C</text>\n'
        # Key mechanics footer inside Panel A
        f'  <text x="34" y="608" font-size="11" fill="#0f172a">'
        f'Pawl lock (nom): {bm["nominalFullStrokeLockTime_ms"]:.2f} ms vs {op_drop_mm:.1f} mm free drop: {bm["operational15mmFreeDropTime_ms"]:.2f} ms</text>\n'
        f'  <text x="34" y="628" font-size="11" fill="#0f172a">'
        f'Expected eccentric arrest (15/25 mm): {bm["expectedEccentricPawlArrest15mm_N"]:.0f} / {bm["expectedEccentricPawlArrest25mm_N"]:.0f} N/pawl</text>\n'
        f'  <text x="34" y="648" font-size="11" fill="#0f172a">'
        f'Gate 2 ceiling ({bm["pawlYieldStrength_MPa"]:.0f} MPa, SF&gt;=2.0): {bm["pawlShearYieldCeilingSF2_N"]:.1f} N/pawl</text>\n'
        f'  <text x="34" y="668" font-size="11" fill="#0f172a">'
        f'Bench {xml_escape(col_label)} col yield SF: {bm["benchColumnYieldSafetyRatio"]:.2f} | Euler SF: {bm["benchColumnEulerSafetyRatio"]:.2f}</text>\n'
        f'  <text x="34" y="688" font-size="10" fill="#64748b">'
        f'Phase 1 L9: 27 runs | Phase 2 CBV/Burst: 6 runs | Phase 3 Chain: 4 runs (Total 37)</text>\n'
        # Panel B: ANSI #80 Chain 10-Pitch Wear Gauge & Slack-Chain Switch
        f'  <rect x="620" y="102" width="484" height="295" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="634" y="124" font-size="13" font-weight="bold" fill="#1e293b">'
        f'PANEL B: DI-MPG-CHN-001 ANSI #80 WEAR GAUGE &amp; SLACK SWITCH</text>\n'
        # Visual 10-pitch bar
        f'  <rect x="640" y="144" width="380" height="22" fill="#e2e8f0" stroke="#0f172a" stroke-width="1.2"/>\n'
        f'  <rect x="640" y="144" width="330" height="22" fill="#bbf7d0" stroke="#15803d"/>\n'
        f'  <rect x="970" y="144" width="25" height="22" fill="#fde68a" stroke="#b45309"/>\n'
        f'  <rect x="995" y="144" width="25" height="22" fill="#fecaca" stroke="#b91c1c"/>\n'
        f'  <text x="640" y="182" font-size="10" fill="#0f172a">Nom 10P: {gauge["nominalTenPitchLength_mm"]:.2f} mm</text>\n'
        f'  <text x="805" y="182" font-size="10" fill="#92400e">Warn {gauge["warningThreshold_pct"]:.1f}%: {gauge["warningTenPitchLength_mm"]:.2f} mm</text>\n'
        f'  <text x="958" y="182" font-size="10" fill="#991b1b">NO-GO {gauge["retireThreshold_pct"]:.1f}%: {gauge["retireTenPitchLength_mm"]:.2f} mm</text>\n'
        f'  <text x="636" y="212" font-size="11" fill="#0f172a">'
        f'Vertical Lift Chain: F_stat={vert["staticTensionPerChain_N"]:.1f} N, F_peak={vert["peakDynamicEccentricTension_N"]:.1f} N (SF {vert["peakDynamicEccentricSafetyFactor"]:.2f})</text>\n'
        f'  <text x="636" y="232" font-size="11" fill="#0f172a">'
        f'Pin-Bushing Pressure: {vert["pinBushingBearingPressure_MPa"]:.2f} MPa | PV: {vert["pinBushingPv_MPa_mps"]:.3f} MPa*m/s</text>\n'
        f'  <text x="636" y="252" font-size="11" fill="#0f172a">'
        f'Shuttle Loop: F_pre={shut["tensionerPreload_N"]:.0f} N + F_pull={shut["palletPullForce_N"]:.1f} N = {shut["tightSidePeakTension_N"]:.1f} N (SF {shut["tightSideSafetyFactor"]:.2f})</text>\n'
        f'  <text x="636" y="272" font-size="11" fill="#0f172a">'
        f'Shuttle Catenary Sag: {shut["catenarySag_mm"]:.2f} mm {sag_sign} {shut["maxAllowableCatenarySag_mm"]:.2f} mm (1.5% of {shut["spanLength_m"]:.1f} m)</text>\n'
        f'  <text x="636" y="292" font-size="11" fill="#0f172a">'
        f'Sprocket Z={spr["nominalToothCount"]}: chordal {spr["nominalChordalSpeedVariation_pct"]:.3f}% (vs Z={spr["comparisonToothCount"]}: {spr["comparisonChordalSpeedVariation_pct"]:.3f}%)</text>\n'
        f'  <text x="636" y="312" font-size="11" fill="#0f172a">'
        f'Lift: {xml_escape(vert["governingRetirementMode"])} ({life_cycles:.0f} cyc / {life_years:.2f} yr)</text>\n'
        f'  <text x="636" y="332" font-size="11" fill="#0f172a">'
        f'Fatigue/Wear Ratio: {vert["fatigueToWearLifeRatio"]:.1f}x | Pitch-climb margin: {gauge["pitchClimbSafetyMargin_pct"]:.2f}%</text>\n'
        f'  <text x="636" y="352" font-size="11" fill="#0f172a">'
        f'Slack-Chain Switch (SR-MPG-012): trip &lt;= {gauge["slackSwitchTensionTrip_N"]:.0f} N / {gauge["slackSwitchIdlerTravel_mm"]:.0f} mm, &lt;= {gauge["maxSlackFaultLatchLatency_ms"]:.0f} ms</text>\n'
        f'  <text x="636" y="376" font-size="10" fill="#64748b">'
        f'DI-MPG-CHN-001 remains TBD. Vendor data and physical tests pending.</text>\n'
        # Panel C: 7-Gate Summary Table
        f'  <rect x="620" y="410" width="484" height="290" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="634" y="432" font-size="13" font-weight="bold" fill="#1e293b">'
        f'PANEL C: AN-MPG-004A 7-GATE ANALYZER SUMMARY</text>\n'
        f'  <text x="634" y="454" font-size="11" fill="#475569">'
        f'All Required Runs Present: {str(ra["allRequiredMatrixRunsPresent"]).lower()} | '
        f'All Gates Pass: {str(ra["allGatesPass"]).lower()}</text>\n'
        f'{gates_svg}\n'
        f'  <text x="636" y="676" font-size="10" fill="#7f1d1d">'
        f'Gates assess supplied records only. No physical validation or release.</text>\n'
        f'</svg>\n'
    )
    if not svg.isascii():
        raise ValueError("DWG-MPG-04 SVG must remain pure ASCII")
    return svg


def export_mpg_bench(
    model: MpgMechanicsInput,
    parsed_records: dict[str, Any],
    output_dir: str | Path,
) -> tuple[dict[str, Any], Path, Path]:
    """Stage the JSON, SVG and offline report together, then replace each file atomically."""
    from .mpg_bench_report import render_bench_report

    dest = Path(output_dir)
    check_anchored_parent_symlinks(dest)

    result = calculate_mpg_bench(model, parsed_records)
    result_text = mpg_bench_result_json(result)
    drawing = render_mpg_bench_drawing(result, standalone=False)
    svg_text = _SVG_HEADER + drawing

    payloads = (
        ("result.json", result_text.encode("ascii")),
        (MPG_BENCH_DRAWING_FILE, svg_text.encode("ascii")),
        ("report.html", render_bench_report(result, drawing).encode("ascii")),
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
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-bench-", suffix=".tmp", dir=dest)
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

    return result, dest / "result.json", dest / MPG_BENCH_DRAWING_FILE


def main(argv: list[str] | None = None) -> int:
    """Use the same input defaults, diagnostics and exit codes as the installed CLI."""
    from .cli import main as cli_main

    return cli_main(["mpg-bench", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    raise SystemExit(main())

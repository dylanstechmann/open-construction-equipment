# SPDX-License-Identifier: Apache-2.0
"""Deterministic dual-cylinder lift sync, guide-shoe binding & eccentric pallet grillage screen for OCE-MPG-01 (AN-MPG-007A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Evaluates:
  1. 4-wheel eccentric vehicle pallet grillage & asymmetric load-split screen (DI-MPG-PAY-001, HZ-MPG-008):
     - Exact static 4-wheel force & moment equilibrium across 4 realistic parking profiles
       (symmetric baseline cross-checking AN-MPG-001A, front-heavy ICE offset, rear-heavy EV offset,
       and extreme curb-hug mispark).
     - Exact closed-form Euler-Bernoulli simply-supported beam superposition (2 arbitrary point loads
       + uniform pallet steel self-weight) with bisection root-finding for global maximum deflection,
       flexural stress, L/360 screen, transverse cross-rib check, and heavy-side load factor vs. 1.15x.
  2. Coupled 2:1 dual-cylinder hydraulic flow-divider synchronization ODE & guide-shoe binding screen
     (HZ-MPG-005, DI-MPG-HYD-002, IF-MPG-HYD-001, IF-MPG-MEC-002, FMEA-MPG-04):
     - Fixed-step RK4 integration combining rotary gear flow-divider split error, viscosity-dependent
       ISO VG 46 Poiseuille bypass leakage (20 C to 65 C), aerated oil bulk-modulus compressibility,
       and coupled guide-rail racking drag once pallet skew exceeds passive guide clearance.
     - Single-side hose-burst transient arrest combining CBV seating delay, AN-MPG-005A safety-relay
       lift stop overtravel, AN-MPG-003A bounded 0.028 m/s CBV descent, and LC-MPG-007 pawl arrest.
     - Exact geometric self-locking / drawer-wedging stability envelope B = mu * W_guide / H_shoe >= 1.0
       across carriage heights (0.30..1.10 m) and friction regimes (cam rollers to seized dry steel).
  3. Vehicle wheel-chock roll-over retention & anchor shear screen (HZ-MPG-008, IF-MPG-MEC-003, SR-MPG-005):
     - Exact rigid-wheel tip-over mechanics (h_chock vs. R_tire and deck tilt alpha) comparing 50 mm
       vs. 90 mm (CAD-matched) stops against normal/emergency shuttle braking, 0.25 g seismic, and
       AN-MPG-005A 1.5x runaway hard-stop crash deceleration, plus 2x M12 Class 8.8 anchor shear.
  4. Pure-ASCII 3-panel engineering drawing DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false, hydraulicSyncDesignStatus=TBD, and palletStructuralStatus=TBD.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape as xml_escape
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from .acms_io import check_anchored_parent_symlinks
from .config import ConfigError
from .engineering import STANDARD_GRAVITY_MPS2
from .mpg_mechanics import MpgMechanicsInput, calculate_mpg_mechanics

MPG_LIFT_SYNC_ANALYSIS_ID = "AN-MPG-007A"
MPG_LIFT_SYNC_ANALYSIS_TYPE = "MPG_LIFT_SYNC_GUIDE_BINDING_AND_PALLET_GRILLAGE_SCREEN"
MPG_LIFT_SYNC_SCHEMA = "open-construction-equipment/mpg-lift-sync-result/1"
MPG_LIFT_SYNC_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_LIFT_SYNC_DRAWING_FILE = "DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg"
MPG_LIFT_SYNC_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"

_SVG_HEADER = '<?xml version="1.0" encoding="ASCII"?>\n'
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR FABRICATION OR STRUCTURAL RELEASE"

# Geometry & subsystem parameters synchronized with hardware/mpg01/cad/parameters.scad, AN-MPG-003A, and AN-MPG-005A.
PALLET_WIDTH_M = 2.200
WHEEL_GUARD_THICK_M = 0.055
STRINGER_SPACING_M = PALLET_WIDTH_M - WHEEL_GUARD_THICK_M  # 2.145 m center-to-center side stringers
BAY_PITCH_M = 2.600
CLEAR_GUIDE_SPAN_M = BAY_PITCH_M - 0.180  # 2.420 m clear bay between 180 mm HSS columns
RECOMMENDED_SHOE_SPACING_M = 0.900
GUIDE_CLEARANCE_PER_SIDE_M = 0.003  # 3.0 mm nominal radial clearance per side
SKEW_PROXIMITY_TRIP_MM = 25.0  # hardwired dual-side skew inhibit setpoint
PAWL_NOSE_OVERLAP_MM = 80.0  # matched to parameters.scad pawl_overlap_mm & AN-MPG-003A

# Transverse wheel-tray deck cross-rib baseline (C100x50x6 mm structural channel spanning stringer spacing).
CROSS_RIB_I_M4 = 1.98e-6
CROSS_RIB_S_M3 = 3.96e-5
CROSS_RIB_EFFECTIVE_SHARING = 2.0  # tire patch shared conservatively across 2 adjacent cross-ribs

# Hydraulic fluid & rotary gear flow-divider parameters (ISO VG 46, aerated bulk modulus, AN-MPG-003A/005A sync).
ISO46_REF_TEMP_C = 40.0
ISO46_REF_VISCOSITY_CST = 46.0
ISO46_ANDRADE_B_K = 3450.0  # calibrated to ISO VG 46 VI~100 (~97.5 cSt @ 20 C, 46.0 @ 40 C, 20.4 @ 65 C)
EFFECTIVE_OIL_BULK_MODULUS_PA = 1.2e9
BRANCH_HOSE_VOLUME_M3 = 0.0015  # 1.5 L pressurized hose/manifold volume per cylinder branch
FLOW_DIVIDER_LEAK_COEFF_REF_M3_S_PA = 3.0e-12  # ~0.18 L/min per MPa inter-port dP at 40 C
CARRIAGE_RACKING_STIFFNESS_N_M = 4.0e5  # effective elastic lateral guide-pad/bracket stiffness after clearance take-up
CBV_SEATING_DELAY_S = 0.040
SAFETY_RELAY_BASE_CHAIN_S = 0.059  # AN-MPG-005A: 14 ms curtain + 20 ms relay + 25 ms contactor
HYD_VALVE_CLOSE_S = 0.030  # AN-MPG-005A: 89 ms total lift stop time
HOSE_BURST_BOUNDED_VEL_MPS = 0.028  # AN-MPG-003A bounded CBV orifice descent

# AN-MPG-005A shuttle runaway hard-stop crash constants (for wheel-chock crash deceleration sync).
SHUTTLE_MOTOR_NOMINAL_W = 2200.0
SHUTTLE_RUNAWAY_FACTOR = 1.5
HARD_STOP_BUFFER_STROKE_M = 0.025
HARD_STOP_BUFFER_EFF = 0.70

# Wheel-chock bolted retention baseline (2x M12 Class 8.8 bolts per wheel stop).
CHOCK_BOLT_COUNT_PER_STOP = 2
CHOCK_BOLT_AREA_M2 = 84.3e-6
CHOCK_BOLT_FU_PA = 800.0e6

MPG_LIFT_SYNC_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-ENV-D001",
    "DI-MPG-ENV-L001",
    "DI-MPG-PAY-001",
    "DI-MPG-ACT-001",
    "DI-MPG-SAF-001",
    "DI-MPG-STR-001",
    "DI-MPG-HYD-002",
    "HZ-MPG-001",
    "HZ-MPG-005",
    "HZ-MPG-008",
    "IF-MPG-MEC-002",
    "IF-MPG-MEC-003",
    "IF-MPG-HYD-001",
    "LC-MPG-003",
    "LC-MPG-006",
    "LC-MPG-007",
    "LC-MPG-008",
    "SR-MPG-001",
    "SR-MPG-002",
    "SR-MPG-005",
    "SR-MPG-006",
    "SR-MPG-008",
    "SR-MPG-010",
)

MPG_LIFT_SYNC_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored dual-cylinder lift synchronization ODE, "
    "vertical guide-shoe self-locking binding envelope, 4-wheel eccentric pallet grillage, and wheel-chock "
    "roll-over retention screen for OCE-MPG-01 (AN-MPG-007A); DI-MPG-HYD-002 and DI-MPG-STR-001 remain TBD, "
    "unmeasured, unreviewed, and unreleased."
)

MPG_LIFT_SYNC_EXCLUSIONS = (
    "3D shell/solid finite-element plate buckling, weld fatigue, and torsional warping of welded wheel-tray pallets",
    "CFD spool dynamics, fluid cavitation, air entrainment hysteresis, and manufacturer rotary flow-divider bench curves",
    "nonlinear dynamic tire sidewall deformation, wet-tire/ice friction variability, and full-vehicle crash testing",
    "physical synchronized-lift skew injection trials, guide-carriage bind testing, and PE structural/hydraulic sign-off",
    "fabrication release, functional-safety certification, permitting, and commercial distribution",
)

MPG_LIFT_SYNC_LIMITATIONS = (
    "Pallet side-stringer analysis models two independent simply-supported Euler-Bernoulli box stringers with transverse lever-arm wheel distribution and conservative 2-rib deck sharing, neglecting deck membrane torsion stiffness.",
    "Rotary gear flow-divider slip uses laminar Poiseuille viscosity scaling with an Andrade ISO VG 46 curve (46 cSt @ 40 C) and linearized post-clearance guide racking stiffness; real spool/gear clearances require supplier test curves.",
    "Single-side hose-burst transient assumes conservative unretarded gravity drop during the 40 ms CBV seating window followed by bounded 0.028 m/s orifice descent onto the 15 mm LC-MPG-007 pawl air gap.",
    "Wheel-chock roll-over mechanics model a rigid circular tire against a square-edge rigid stop with parking brake unengaged (worst-case neutral-parked vehicle); real tire flattening slightly reduces effective climb margin.",
)


@dataclass(frozen=True)
class VehicleLoadProfile:
    case_id: str
    label: str
    front_axle_fraction: float
    wheelbase_m: float
    track_width_m: float
    lateral_offset_m: float
    longitudinal_offset_m: float


VEHICLE_LOAD_PROFILES: tuple[VehicleLoadProfile, ...] = (
    VehicleLoadProfile(
        case_id="BASELINE_SYMMETRIC",
        label="Symmetric centered reference (50/50 axle, dx=0, dy=0)",
        front_axle_fraction=0.50,
        wheelbase_m=2.70,
        track_width_m=1.60,
        lateral_offset_m=0.00,
        longitudinal_offset_m=0.00,
    ),
    VehicleLoadProfile(
        case_id="FRONT_HEAVY_ICE_OFFSET",
        label="Front-heavy ICE offset (60/40 axle, dx=+150 mm, dy=+200 mm)",
        front_axle_fraction=0.60,
        wheelbase_m=2.70,
        track_width_m=1.60,
        lateral_offset_m=0.15,
        longitudinal_offset_m=0.20,
    ),
    VehicleLoadProfile(
        case_id="REAR_HEAVY_EV_OFFSET",
        label="Rear-heavy EV battery pack offset (46/54 axle, dx=-150 mm, dy=-250 mm)",
        front_axle_fraction=0.46,
        wheelbase_m=2.85,
        track_width_m=1.64,
        lateral_offset_m=-0.15,
        longitudinal_offset_m=-0.25,
    ),
    VehicleLoadProfile(
        case_id="EXTREME_CURB_HUG_MISPARK",
        label="Extreme curb-hug mispark (62/38 axle, dx=+220 mm, dy=+300 mm)",
        front_axle_fraction=0.62,
        wheelbase_m=2.55,
        track_width_m=1.56,
        lateral_offset_m=0.22,
        longitudinal_offset_m=0.30,
    ),
)


def iso46_kinematic_viscosity_cst(temp_c: float) -> float:
    """Return synthetic ISO VG 46 kinematic viscosity (cSt) via Andrade exponential fit (46 cSt at 40 C)."""
    if not math.isfinite(temp_c) or temp_c < -30.0 or temp_c > 140.0:
        raise ConfigError(f"oil temperature out of valid screening bounds [-30, 140] C: {temp_c}")
    t_k = temp_c + 273.15
    t_ref_k = ISO46_REF_TEMP_C + 273.15
    return ISO46_REF_VISCOSITY_CST * math.exp(ISO46_ANDRADE_B_K * ((1.0 / t_k) - (1.0 / t_ref_k)))


def solve_simply_supported_beam(
    span_m: float,
    ei_nm2: float,
    point_loads: tuple[tuple[float, float], ...],
    uniform_load_n_m: float = 0.0,
) -> dict[str, float]:
    """Exact closed-form Euler-Bernoulli simply-supported beam solver for arbitrary point loads + uniform load.

    Args:
        span_m: Clear beam span L (m).
        ei_nm2: Flexural rigidity E * I (N*m^2).
        point_loads: Sequence of (position_y_m, force_n) pairs with 0 < y < span_m and force_n >= 0.
        uniform_load_n_m: Downward uniform distributed load w (N/m, >= 0).

    Returns:
        Dict with exact reactions, peak shear, peak moment (+ location), peak deflection (+ location),
        and static force/moment equilibrium residuals.
    """
    if span_m <= 0.0 or ei_nm2 <= 0.0 or uniform_load_n_m < 0.0:
        raise ConfigError("beam span, EI must be > 0 and uniform load >= 0")
    sorted_loads = sorted(point_loads, key=lambda pair: pair[0])
    for pos, force in sorted_loads:
        if not (0.0 < pos < span_m) or force < 0.0:
            raise ConfigError(f"invalid beam point load ({pos}, {force}) on span {span_m}")

    # Reactions from exact static equilibrium
    r_rear = 0.5 * uniform_load_n_m * span_m
    r_front = 0.5 * uniform_load_n_m * span_m
    total_applied = uniform_load_n_m * span_m
    total_moment_about_0 = uniform_load_n_m * span_m * (0.5 * span_m)
    for pos, force in sorted_loads:
        r_rear += force * (span_m - pos) / span_m
        r_front += force * pos / span_m
        total_applied += force
        total_moment_about_0 += force * pos

    force_residual_n = abs((r_rear + r_front) - total_applied)
    moment_residual_nm = abs((r_front * span_m) - total_moment_about_0)

    def moment_at(y: float) -> float:
        m_val = r_rear * y - 0.5 * uniform_load_n_m * (y ** 2)
        for pos, force in sorted_loads:
            if y > pos:
                m_val -= force * (y - pos)
        return m_val

    def deflection_at(y: float) -> float:
        delta = (
            uniform_load_n_m * y * (span_m ** 3 - 2.0 * span_m * (y ** 2) + y ** 3)
            / (24.0 * ei_nm2)
        )
        for pos, force in sorted_loads:
            b = span_m - pos
            if y <= pos:
                delta += (force * b * y * (span_m ** 2 - b ** 2 - y ** 2)) / (6.0 * ei_nm2 * span_m)
            else:
                u = span_m - y
                delta += (force * pos * u * (span_m ** 2 - pos ** 2 - u ** 2)) / (6.0 * ei_nm2 * span_m)
        return delta

    def slope_at(y: float) -> float:
        slope = (
            uniform_load_n_m * (span_m ** 3 - 6.0 * span_m * (y ** 2) + 4.0 * (y ** 3))
            / (24.0 * ei_nm2)
        )
        for pos, force in sorted_loads:
            b = span_m - pos
            if y <= pos:
                slope += (force * b * (span_m ** 2 - b ** 2 - 3.0 * (y ** 2))) / (6.0 * ei_nm2 * span_m)
            else:
                u = span_m - y
                slope -= (force * pos * (span_m ** 2 - pos ** 2 - 3.0 * (u ** 2))) / (6.0 * ei_nm2 * span_m)
        return slope

    # Candidate positions for exact maximum moment: every load point plus any zero-shear root within each segment
    breakpoints = [0.0, *(pos for pos, _ in sorted_loads), span_m]
    candidates: list[float] = [pos for pos, _ in sorted_loads]
    if uniform_load_n_m > 0.0:
        cum_p = 0.0
        for idx in range(len(breakpoints) - 1):
            y_lo = breakpoints[idx]
            y_hi = breakpoints[idx + 1]
            y_zero_v = (r_rear - cum_p) / uniform_load_n_m
            if y_lo <= y_zero_v <= y_hi:
                candidates.append(y_zero_v)
            if idx < len(sorted_loads):
                cum_p += sorted_loads[idx][1]
    elif not candidates:
        candidates.append(0.5 * span_m)

    max_m_nm = 0.0
    max_m_y = 0.5 * span_m
    for y_cand in candidates:
        m_cand = moment_at(y_cand)
        if m_cand > max_m_nm:
            max_m_nm = m_cand
            max_m_y = y_cand

    # Exact global maximum deflection via bisection on strictly decreasing slope_at(y) = 0
    lo, hi = 0.0, span_m
    if total_applied > 0.0:
        for _ in range(64):
            mid = 0.5 * (lo + hi)
            if slope_at(mid) > 0.0:
                lo = mid
            else:
                hi = mid
        y_max_delta = 0.5 * (lo + hi)
        max_delta_m = deflection_at(y_max_delta)
    else:
        y_max_delta = 0.5 * span_m
        max_delta_m = 0.0

    return {
        "reactionRear_N": r_rear,
        "reactionFront_N": r_front,
        "maxShear_N": max(abs(r_rear), abs(r_front)),
        "maxMoment_Nm": max_m_nm,
        "maxMomentLocation_m": max_m_y,
        "maxDeflection_m": max_delta_m,
        "maxDeflectionLocation_m": y_max_delta,
        "forceEquilibriumResidual_N": force_residual_n,
        "momentEquilibriumResidual_Nm": moment_residual_nm,
    }


def evaluate_guide_binding_index(mu_guide: float, guide_span_m: float, shoe_spacing_m: float) -> dict[str, Any]:
    """Evaluate exact geometric drawer-jam / self-locking criterion B = mu * W_guide / H_shoe."""
    if mu_guide <= 0.0 or guide_span_m <= 0.0 or shoe_spacing_m <= 0.0:
        raise ConfigError("mu_guide, guide_span_m, and shoe_spacing_m must be strictly positive")
    binding_index = (mu_guide * guide_span_m) / shoe_spacing_m
    h_crit_m = mu_guide * guide_span_m
    return {
        "frictionCoefficient": round(mu_guide, 4),
        "guideSpan_m": round(guide_span_m, 4),
        "shoeSpacing_m": round(shoe_spacing_m, 4),
        "criticalMinShoeSpacing_m": round(h_crit_m, 4),
        "bindingIndex": round(binding_index, 4),
        "antiJamSafetyRatio": round(1.0 / binding_index, 4),
        "selfLocksInSingleSideJam": binding_index >= 1.0,
    }


def wheel_chock_climb_g(chock_height_m: float, tire_radius_m: float, deck_tilt_rad: float = 0.0) -> tuple[float, float]:
    """Return exact (horizontal_g, deck_parallel_g) incipient wheel-over-chock acceleration ratios.

    For a rigid tire of radius R resting against a rigid stop of height h (0 < h < R) on a deck tilted
    downhill toward the stop by angle alpha >= 0:
      beta = arccos(1 - h / R),  tan(beta) = sqrt(2*R*h - h^2) / (R - h)
      a_horiz_crit / g = tan(beta - alpha)   (global horizontal inertial load, e.g. seismic)
      a_deck_crit  / g = cos(alpha)*tan(beta) - sin(alpha)  (deck-parallel braking / crash load)
    """
    if not (0.0 < chock_height_m < tire_radius_m):
        raise ConfigError(f"chock_height_m ({chock_height_m}) must satisfy 0 < h < tire_radius_m ({tire_radius_m})")
    if not math.isfinite(deck_tilt_rad) or deck_tilt_rad < 0.0 or deck_tilt_rad >= math.pi / 2.0:
        raise ConfigError(f"deck_tilt_rad ({deck_tilt_rad}) must lie in [0, pi/2)")
    beta = math.acos(1.0 - (chock_height_m / tire_radius_m))
    tan_beta = math.sqrt(2.0 * tire_radius_m * chock_height_m - chock_height_m ** 2) / (tire_radius_m - chock_height_m)
    a_horiz_g = math.tan(beta - deck_tilt_rad) if beta > deck_tilt_rad else 0.0
    a_deck_g = max(0.0, math.cos(deck_tilt_rad) * tan_beta - math.sin(deck_tilt_rad))
    return a_horiz_g, a_deck_g


def _evaluate_pallet_grillage(model: MpgMechanicsInput, mech: dict[str, Any]) -> dict[str, Any]:
    g = STANDARD_GRAVITY_MPS2
    span_m = model.pallet_span_m
    w_s = STRINGER_SPACING_M
    i_side = 0.5 * model.pallet_stringer_i_m4
    s_side = 0.5 * model.pallet_stringer_s_m3
    ei_side = model.steel_e_pa * i_side
    l360_mm = (span_m / 360.0) * 1000.0

    # Exact cross-check against AN-MPG-001A symmetric lumped two-point beam formula
    total_mass_kg = model.max_vehicle_mass_kg + model.pallet_steel_mass_kg
    design_lift_n = total_mass_kg * g * model.dynamic_lift_factor
    a_sym = 0.5 * (span_m - model.pallet_wheelbase_m)
    xchk_beam = solve_simply_supported_beam(
        span_m=span_m,
        ei_nm2=model.steel_e_pa * model.pallet_stringer_i_m4,
        point_loads=((a_sym, 0.5 * design_lift_n), (span_m - a_sym, 0.5 * design_lift_n)),
        uniform_load_n_m=0.0,
    )
    ref_pal = mech["results"]["beamAndDeckScreen"]["palletDeckStringers"]
    ref_m_nm = (0.5 * design_lift_n) * a_sym
    ref_delta_m = (
        (0.5 * design_lift_n) * a_sym * (3.0 * (span_m ** 2) - 4.0 * (a_sym ** 2))
        / (24.0 * model.steel_e_pa * model.pallet_stringer_i_m4)
    )
    rel_err_m = abs(xchk_beam["maxMoment_Nm"] - ref_m_nm) / ref_m_nm
    rel_err_d = abs(xchk_beam["maxDeflection_m"] - ref_delta_m) / ref_delta_m

    cases_out: dict[str, Any] = {}
    max_eq_force_res_n = 0.0
    max_eq_moment_res_nm = 0.0
    gov_side_factor = 0.0
    gov_side_case = ""
    gov_deflection_mm = 0.0
    gov_deflection_case = ""
    gov_stress_mpa = 0.0
    gov_wheel_dyn_n = 0.0

    w_veh_static = model.max_vehicle_mass_kg * g
    w_pal_static = model.pallet_steel_mass_kg * g
    w_tot_static = w_veh_static + w_pal_static
    kd = model.dynamic_lift_factor

    for prof in VEHICLE_LOAD_PROFILES:
        y_rear = 0.5 * span_m + prof.longitudinal_offset_m - 0.5 * prof.wheelbase_m
        y_front = 0.5 * span_m + prof.longitudinal_offset_m + 0.5 * prof.wheelbase_m
        x_left = prof.lateral_offset_m - 0.5 * prof.track_width_m
        x_right = prof.lateral_offset_m + 0.5 * prof.track_width_m
        if not (0.0 < y_rear < y_front < span_m):
            raise ConfigError(f"{prof.case_id}: axles [{y_rear}, {y_front}] outside pallet span {span_m}")
        if not (-0.5 * w_s < x_left < x_right < 0.5 * w_s):
            raise ConfigError(f"{prof.case_id}: tires [{x_left}, {x_right}] outside stringer width {w_s}")

        f_front_axle = w_veh_static * prof.front_axle_fraction
        f_rear_axle = w_veh_static * (1.0 - prof.front_axle_fraction)
        wheel_fl = 0.5 * f_front_axle
        wheel_fr = 0.5 * f_front_axle
        wheel_rl = 0.5 * f_rear_axle
        wheel_rr = 0.5 * f_rear_axle

        # Transverse lever-arm transfer of each tire onto left (-w_s/2) and right (+w_s/2) side stringers
        frac_r_from_left_tire = 0.5 + (x_left / w_s)
        frac_r_from_right_tire = 0.5 + (x_right / w_s)
        p_front_right_st = wheel_fl * frac_r_from_left_tire + wheel_fr * frac_r_from_right_tire
        p_front_left_st = f_front_axle - p_front_right_st
        p_rear_right_st = wheel_rl * frac_r_from_left_tire + wheel_rr * frac_r_from_right_tire
        p_rear_left_st = f_rear_axle - p_rear_right_st

        # Verify exact transverse equilibrium about x = 0
        trans_force_res = abs((p_front_left_st + p_front_right_st + p_rear_left_st + p_rear_right_st) - w_veh_static)
        trans_moment_res = abs(
            (p_front_right_st + p_rear_right_st - p_front_left_st - p_rear_left_st) * (0.5 * w_s)
            - w_veh_static * prof.lateral_offset_m
        )

        # Solve both side stringers under dynamic lift load (kd = 1.25) + distributed steel self-weight
        w_self_dyn_per_side = (0.5 * w_pal_static * kd) / span_m
        sol_left = solve_simply_supported_beam(
            span_m=span_m,
            ei_nm2=ei_side,
            point_loads=((y_rear, p_rear_left_st * kd), (y_front, p_front_left_st * kd)),
            uniform_load_n_m=w_self_dyn_per_side,
        )
        sol_right = solve_simply_supported_beam(
            span_m=span_m,
            ei_nm2=ei_side,
            point_loads=((y_rear, p_rear_right_st * kd), (y_front, p_front_right_st * kd)),
            uniform_load_n_m=w_self_dyn_per_side,
        )

        # Total static and dynamic lift load per side (including half pallet self-weight)
        left_static_n = p_front_left_st + p_rear_left_st + 0.5 * w_pal_static
        right_static_n = p_front_right_st + p_rear_right_st + 0.5 * w_pal_static
        heavy_static_n = max(left_static_n, right_static_n)
        light_static_n = min(left_static_n, right_static_n)
        heavy_side_label = "right" if right_static_n >= left_static_n else "left"
        eff_side_factor = heavy_static_n / (0.5 * w_tot_static)

        # Governing stringer metrics
        gov_sol = sol_right if sol_right["maxMoment_Nm"] >= sol_left["maxMoment_Nm"] else sol_left
        gov_sigma_mpa = (gov_sol["maxMoment_Nm"] / s_side) / 1e6
        gov_delta_mm = gov_sol["maxDeflection_m"] * 1000.0
        l_over_delta = (span_m / gov_sol["maxDeflection_m"]) if gov_sol["maxDeflection_m"] > 0.0 else 1e9
        max_corner_reaction_n = max(
            sol_left["reactionFront_N"],
            sol_left["reactionRear_N"],
            sol_right["reactionFront_N"],
            sol_right["reactionRear_N"],
        )
        corner_ecc_ratio = max_corner_reaction_n / (0.25 * design_lift_n)

        eq_f_res = max(
            trans_force_res,
            sol_left["forceEquilibriumResidual_N"],
            sol_right["forceEquilibriumResidual_N"],
            abs((left_static_n + right_static_n) - w_tot_static),
        )
        eq_m_res = max(
            trans_moment_res,
            sol_left["momentEquilibriumResidual_Nm"],
            sol_right["momentEquilibriumResidual_Nm"],
        )
        max_eq_force_res_n = max(max_eq_force_res_n, eq_f_res)
        max_eq_moment_res_nm = max(max_eq_moment_res_nm, eq_m_res)

        if eff_side_factor > gov_side_factor:
            gov_side_factor = eff_side_factor
            gov_side_case = prof.case_id
        if gov_delta_mm > gov_deflection_mm:
            gov_deflection_mm = gov_delta_mm
            gov_deflection_case = prof.case_id
        gov_stress_mpa = max(gov_stress_mpa, gov_sigma_mpa)
        gov_wheel_dyn_n = max(gov_wheel_dyn_n, max(wheel_fl, wheel_fr, wheel_rl, wheel_rr) * kd)

        cases_out[prof.case_id] = {
            "label": prof.label,
            "frontAxleFraction": prof.front_axle_fraction,
            "wheelbase_m": prof.wheelbase_m,
            "trackWidth_m": prof.track_width_m,
            "lateralOffset_m": prof.lateral_offset_m,
            "longitudinalOffset_m": prof.longitudinal_offset_m,
            "wheelPositions_m": {
                "rearAxleY_m": round(y_rear, 4),
                "frontAxleY_m": round(y_front, 4),
                "leftTireX_m": round(x_left, 4),
                "rightTireX_m": round(x_right, 4),
            },
            "wheelStaticLoads_N": {
                "frontLeft": round(wheel_fl, 2),
                "frontRight": round(wheel_fr, 2),
                "rearLeft": round(wheel_rl, 2),
                "rearRight": round(wheel_rr, 2),
            },
            "leftSideTotalStaticLoad_N": round(left_static_n, 2),
            "rightSideTotalStaticLoad_N": round(right_static_n, 2),
            "heavySide": heavy_side_label,
            "heavySideStaticLoad_N": round(heavy_static_n, 2),
            "lightSideStaticLoad_N": round(light_static_n, 2),
            "heavySideLoadShare_pct": round(100.0 * heavy_static_n / w_tot_static, 3),
            "effectiveSideEccentricityFactor": round(eff_side_factor, 4),
            "exceedsAnMpg001aScalar115": eff_side_factor > model.eccentric_load_factor,
            "governingCornerDynamicReaction_N": round(max_corner_reaction_n, 2),
            "cornerEccentricityRatio": round(corner_ecc_ratio, 4),
            "governingStringerDynamicMoment_Nm": round(gov_sol["maxMoment_Nm"], 2),
            "governingStringerBendingStress_MPa": round(gov_sigma_mpa, 2),
            "governingStringerYieldSafetyRatio": round((model.steel_fy_pa / 1e6) / gov_sigma_mpa, 3),
            "governingStringerMaxDeflection_mm": round(gov_delta_mm, 3),
            "governingStringerSpanOverDeflection": round(l_over_delta, 1),
            "meetsLOver360Screen": gov_delta_mm <= l360_mm,
            "forceEquilibriumResidual_N": float(f"{eq_f_res:.3e}"),
            "momentEquilibriumResidual_Nm": float(f"{eq_m_res:.3e}"),
        }

    # Transverse wheel-tray deck cross-rib screen (governing wheel patch split across 2 adjacent C100x50x6 ribs)
    # Worst-case tire placement near quarter/mid-span of transverse rib spanning STRINGER_SPACING_M
    rib_wheel_load_n = gov_wheel_dyn_n / CROSS_RIB_EFFECTIVE_SHARING
    # Two-wheel axle cross-rib load for extreme lateral curb-hug mispark
    ext_prof = VEHICLE_LOAD_PROFILES[-1]
    a_rib_l = (0.5 * w_s) + (ext_prof.lateral_offset_m - 0.5 * ext_prof.track_width_m)
    a_rib_r = (0.5 * w_s) + (ext_prof.lateral_offset_m + 0.5 * ext_prof.track_width_m)
    rib_sol = solve_simply_supported_beam(
        span_m=w_s,
        ei_nm2=model.steel_e_pa * CROSS_RIB_I_M4,
        point_loads=((a_rib_l, rib_wheel_load_n), (a_rib_r, rib_wheel_load_n)),
        uniform_load_n_m=0.0,
    )
    rib_sigma_mpa = (rib_sol["maxMoment_Nm"] / CROSS_RIB_S_M3) / 1e6
    rib_delta_mm = rib_sol["maxDeflection_m"] * 1000.0
    rib_l360_mm = (w_s / 360.0) * 1000.0

    return {
        "palletClearSpan_m": round(span_m, 4),
        "stringerCenterSpacing_m": round(w_s, 4),
        "perSideStringerInertia_m4": i_side,
        "perSideStringerSectionModulus_m3": s_side,
        "lOver360DeflectionLimit_mm": round(l360_mm, 3),
        "anMpg001aScalarEccentricFactor": model.eccentric_load_factor,
        "anMpg001aSymmetricCrossCheck": {
            "anMpg001aMaxMoment_Nm": round(ref_m_nm, 2),
            "grillageSolverMaxMoment_Nm": round(xchk_beam["maxMoment_Nm"], 2),
            "momentRelativeError": float(f"{rel_err_m:.3e}"),
            "anMpg001aDeflection_mm": float(ref_pal["midspanDeflection_mm"]),
            "grillageSolverDeflection_mm": round(xchk_beam["maxDeflection_m"] * 1000.0, 3),
            "deflectionRelativeError": float(f"{rel_err_d:.3e}"),
            "exactAnalyticalAgreement": (rel_err_m < 1e-11 and rel_err_d < 1e-11),
        },
        "summary": {
            "allEquilibriumResidualsVerified": (max_eq_force_res_n < 1e-7 and max_eq_moment_res_nm < 1e-7),
            "maxForceEquilibriumResidual_N": float(f"{max_eq_force_res_n:.3e}"),
            "maxMomentEquilibriumResidual_Nm": float(f"{max_eq_moment_res_nm:.3e}"),
            "governingSideEccentricityCase": gov_side_case,
            "governingSideEccentricityFactor": round(gov_side_factor, 4),
            "anyCaseExceedsScalar115": gov_side_factor > model.eccentric_load_factor,
            "governingDeflectionCase": gov_deflection_case,
            "governingStringerDeflection_mm": round(gov_deflection_mm, 3),
            "governingStringerStress_MPa": round(gov_stress_mpa, 2),
            "allCasesMeetLOver360": all(c["meetsLOver360Screen"] for c in cases_out.values()),
        },
        "cases": cases_out,
        "transverseDeckCrossRibScreen": {
            "sectionLabel": "C100x50x6 structural channel (2-rib wheel patch sharing)",
            "ribSpan_m": round(w_s, 4),
            "governingWheelLoadPerRib_N": round(rib_wheel_load_n, 2),
            "maxBendingMoment_Nm": round(rib_sol["maxMoment_Nm"], 2),
            "maxBendingStress_MPa": round(rib_sigma_mpa, 2),
            "yieldSafetyRatio": round((model.steel_fy_pa / 1e6) / rib_sigma_mpa, 3),
            "maxDeflection_mm": round(rib_delta_mm, 3),
            "lOver360Limit_mm": round(rib_l360_mm, 3),
            "meetsLOver360Screen": rib_delta_mm <= rib_l360_mm,
        },
    }


def integrate_dual_cylinder_skew_rk4(
    *,
    heavy_static_load_n: float,
    light_static_load_n: float,
    cyl_bore_m: float,
    cyl_stroke_m: float,
    reeving_ratio: int,
    sheave_eff: float,
    lift_velocity_mps: float,
    divider_error_pct: float,
    oil_temp_c: float,
    guide_mu: float,
    primary_relief_pa: float = 6.0e6,
    guide_span_m: float = CLEAR_GUIDE_SPAN_M,
    shoe_spacing_m: float = RECOMMENDED_SHOE_SPACING_M,
    clearance_per_side_m: float = GUIDE_CLEARANCE_PER_SIDE_M,
    skew_trip_mm: float = SKEW_PROXIMITY_TRIP_MM,
    dt_s: float = 0.05,
) -> dict[str, Any]:
    """Deterministic RK4 integration of paired 2:1 hydraulic cylinder lift skew with Poiseuille slip, relief clamp & guide drag."""
    if dt_s <= 0.0 or cyl_stroke_m <= 0.0 or lift_velocity_mps <= 0.0 or primary_relief_pa <= 0.0:
        raise ConfigError("RK4 step size, stroke, lift velocity, and relief setting must be positive")
    a_bore = math.pi * (cyl_bore_m ** 2) / 4.0
    v_cyl_nom = lift_velocity_mps / float(reeving_ratio)
    q_side_nom = a_bore * v_cyl_nom
    eps = divider_error_pct / 100.0
    # Worst-case pairing: fixed divider error delivers slightly less flow to the heavier side
    q_heavy_div = q_side_nom * (1.0 - 0.5 * eps)
    q_light_div = q_side_nom * (1.0 + 0.5 * eps)

    visc_cst = iso46_kinematic_viscosity_cst(oil_temp_c)
    c_leak = FLOW_DIVIDER_LEAK_COEFF_REF_M3_S_PA * (ISO46_REF_VISCOSITY_CST / visc_cst)
    dz_free_m = (2.0 * clearance_per_side_m * guide_span_m) / shoe_spacing_m

    def _instantaneous_state(z_h: float, z_l: float) -> tuple[float, float, float, float, float, float, bool]:
        # Base cylinder forces before guide drag
        f_cyl_h0 = (heavy_static_load_n * reeving_ratio) / sheave_eff
        f_cyl_l0 = (light_static_load_n * reeving_ratio) / sheave_eff
        p_h = min(primary_relief_pa, f_cyl_h0 / a_bore)
        p_l = min(primary_relief_pa, f_cyl_l0 / a_bore)

        # Bulk-modulus elastic differential compression of oil column + branch hose
        comp_h = reeving_ratio * (p_h / EFFECTIVE_OIL_BULK_MODULUS_PA) * ((a_bore * max(z_h, 0.0) + BRANCH_HOSE_VOLUME_M3) / a_bore)
        comp_l = reeving_ratio * (p_l / EFFECTIVE_OIL_BULK_MODULUS_PA) * ((a_bore * max(z_l, 0.0) + BRANCH_HOSE_VOLUME_M3) / a_bore)
        dz_raw = (reeving_ratio * z_l - comp_l) - (reeving_ratio * z_h - comp_h)

        # Fixed-point iterations for coupled post-clearance guide-shoe contact drag -> dP feedback
        guide_normal_n = 0.0
        guide_drag_n = 0.0
        relief_open = False
        for _ in range(3):
            if abs(dz_raw) > dz_free_m:
                excess = abs(dz_raw) - dz_free_m
                # Racking reaction normal force across vertical shoe wheelbase H_shoe
                guide_normal_n = (CARRIAGE_RACKING_STIFFNESS_N_M * excess) * (shoe_spacing_m / guide_span_m)
                guide_drag_n = 2.0 * guide_mu * guide_normal_n
            else:
                guide_normal_n = 0.0
                guide_drag_n = 0.0
            # Drag resists the lagging heavy side upward motion and increases its pressure differential
            f_cyl_h = ((heavy_static_load_n + guide_drag_n) * reeving_ratio) / sheave_eff
            f_cyl_l = (max(0.0, light_static_load_n - 0.5 * guide_drag_n) * reeving_ratio) / sheave_eff
            p_h_raw = f_cyl_h / a_bore
            relief_open = p_h_raw >= primary_relief_pa
            p_h = min(primary_relief_pa, p_h_raw)
            p_l = min(primary_relief_pa, f_cyl_l / a_bore)
            comp_h = reeving_ratio * (p_h / EFFECTIVE_OIL_BULK_MODULUS_PA) * ((a_bore * max(z_h, 0.0) + BRANCH_HOSE_VOLUME_M3) / a_bore)
            comp_l = reeving_ratio * (p_l / EFFECTIVE_OIL_BULK_MODULUS_PA) * ((a_bore * max(z_l, 0.0) + BRANCH_HOSE_VOLUME_M3) / a_bore)
            dz_raw = (reeving_ratio * z_l - comp_l) - (reeving_ratio * z_h - comp_h)

        dp_pa = max(0.0, p_h - p_l)
        q_slip = min(0.25 * q_side_nom, c_leak * dp_pa)
        # If heavy-side demand reaches primary HPU relief setting, heavy side stalls while light side creeps until trip
        vz_h = 0.0 if relief_open else max(0.0, (q_heavy_div - q_slip) / a_bore)
        vz_l = max(0.0, (q_light_div + q_slip) / a_bore)
        return vz_h, vz_l, dz_raw, dp_pa, guide_normal_n, guide_drag_n, relief_open

    t_total = cyl_stroke_m / v_cyl_nom
    n_steps = int(round(t_total / dt_s))
    actual_dt = t_total / float(n_steps)

    z_h = 0.0
    z_l = 0.0
    t_now = 0.0
    trip_time_s: float | None = None
    trip_skew_mm: float | None = None
    max_dp_mpa = 0.0
    max_guide_normal_n = 0.0
    max_guide_drag_n = 0.0
    any_relief_open = False
    trace_pts: list[dict[str, float]] = []
    sample_stride = max(1, n_steps // 24)

    for step in range(n_steps + 1):
        vz_h, vz_l, dz_m, dp_pa, g_norm, g_drag, rel_open = _instantaneous_state(z_h, z_l)
        dz_mm = abs(dz_m) * 1000.0
        max_dp_mpa = max(max_dp_mpa, dp_pa / 1e6)
        max_guide_normal_n = max(max_guide_normal_n, g_norm)
        max_guide_drag_n = max(max_guide_drag_n, g_drag)
        any_relief_open = any_relief_open or rel_open
        if trip_time_s is None and dz_mm >= skew_trip_mm:
            trip_time_s = t_now
            trip_skew_mm = dz_mm
        if step % sample_stride == 0 or step == n_steps:
            trace_pts.append({"time_s": round(t_now, 2), "palletSkew_mm": round(dz_mm, 3)})
        if step == n_steps:
            break
        # Classical RK4 step
        k1_h, k1_l = vz_h, vz_l
        k2_h, k2_l, *_ = _instantaneous_state(z_h + 0.5 * actual_dt * k1_h, z_l + 0.5 * actual_dt * k1_l)
        k3_h, k3_l, *_ = _instantaneous_state(z_h + 0.5 * actual_dt * k2_h, z_l + 0.5 * actual_dt * k2_l)
        k4_h, k4_l, *_ = _instantaneous_state(z_h + actual_dt * k3_h, z_l + actual_dt * k3_l)
        z_h += (actual_dt / 6.0) * (k1_h + 2.0 * k2_h + 2.0 * k3_h + k4_h)
        z_l += (actual_dt / 6.0) * (k1_l + 2.0 * k2_l + 2.0 * k3_l + k4_l)
        t_now += actual_dt

    _, _, final_dz_m, _, _, _, _ = _instantaneous_state(z_h, z_l)
    unprotected_skew_mm = abs(final_dz_m) * 1000.0
    # Protected skew: if hardwired skew switch trips, include AN-MPG-005A 89 ms lift stop overtravel differential
    if trip_time_s is not None and trip_skew_mm is not None:
        stop_overtravel_mm = lift_velocity_mps * (SAFETY_RELAY_BASE_CHAIN_S + 0.5 * HYD_VALVE_CLOSE_S) * 1000.0
        protected_skew_mm = trip_skew_mm + (eps + 0.05) * stop_overtravel_mm
    else:
        protected_skew_mm = unprotected_skew_mm

    tilt_unprot_deg = math.degrees(math.atan2(unprotected_skew_mm / 1000.0, guide_span_m))
    tilt_prot_deg = math.degrees(math.atan2(protected_skew_mm / 1000.0, guide_span_m))

    return {
        "oilTemp_C": round(oil_temp_c, 1),
        "oilKinematicViscosity_cSt": round(visc_cst, 2),
        "dividerNominalError_pct": round(divider_error_pct, 2),
        "guideFrictionCoeff": round(guide_mu, 4),
        "primaryReliefSetting_MPa": round(primary_relief_pa / 1e6, 2),
        "reliefValveActivatedIfUnprotected": any_relief_open,
        "integrationStep_s": round(actual_dt, 5),
        "liftDuration_s": round(t_total, 2),
        "maxPressureDifferential_MPa": round(max_dp_mpa, 4),
        "unprotectedEndOfStrokeSkew_mm": round(unprotected_skew_mm, 3),
        "unprotectedTiltAngle_deg": round(tilt_unprot_deg, 4),
        "exceedsPassiveGuideClearance": unprotected_skew_mm > (dz_free_m * 1000.0),
        "triggersSkewProximityTrip": trip_time_s is not None,
        "skewTripTime_s": round(trip_time_s, 2) if trip_time_s is not None else None,
        "protectedMaxSkew_mm": round(protected_skew_mm, 3),
        "protectedTiltAngle_deg": round(tilt_prot_deg, 4),
        "maxGuideShoeNormalForce_N": round(max_guide_normal_n, 1),
        "maxGuideFrictionDrag_N": round(max_guide_drag_n, 1),
        "traceSamples": trace_pts,
    }


def _evaluate_lift_sync_and_binding(model: MpgMechanicsInput, mech: dict[str, Any], grillage: dict[str, Any]) -> dict[str, Any]:
    g = STANDARD_GRAVITY_MPS2
    hyd_r = mech["results"]["hydraulicLift"]
    p_sym_mpa = float(hyd_r["requiredOperatingPressure_MPa"])
    p_ecc_mpa = float(hyd_r["eccentricPeakPressure_MPa"])
    # Synced exactly to AN-MPG-003A primary relief setting formula
    primary_relief_pa = max(p_ecc_mpa * 1.25, p_sym_mpa * 1.35) * 1e6
    cyl_stroke_m = model.lift_stroke_m / float(model.reeving_ratio)
    dz_free_mm = ((2.0 * GUIDE_CLEARANCE_PER_SIDE_M * CLEAR_GUIDE_SPAN_M) / RECOMMENDED_SHOE_SPACING_M) * 1000.0
    theta_free_mrad = (2.0 * GUIDE_CLEARANCE_PER_SIDE_M / RECOMMENDED_SHOE_SPACING_M) * 1000.0

    c_sym = grillage["cases"]["BASELINE_SYMMETRIC"]
    c_ev = grillage["cases"]["REAR_HEAVY_EV_OFFSET"]
    c_ext = grillage["cases"]["EXTREME_CURB_HUG_MISPARK"]

    sc_nom = integrate_dual_cylinder_skew_rk4(
        heavy_static_load_n=float(c_sym["heavySideStaticLoad_N"]),
        light_static_load_n=float(c_sym["lightSideStaticLoad_N"]),
        cyl_bore_m=model.cyl_bore_m,
        cyl_stroke_m=cyl_stroke_m,
        reeving_ratio=model.reeving_ratio,
        sheave_eff=model.reeving_sheave_eff,
        lift_velocity_mps=model.lift_velocity_mps,
        divider_error_pct=2.0,
        oil_temp_c=20.0,
        guide_mu=0.03,
        primary_relief_pa=primary_relief_pa,
    )
    sc_hot_ev = integrate_dual_cylinder_skew_rk4(
        heavy_static_load_n=float(c_ev["heavySideStaticLoad_N"]),
        light_static_load_n=float(c_ev["lightSideStaticLoad_N"]),
        cyl_bore_m=model.cyl_bore_m,
        cyl_stroke_m=cyl_stroke_m,
        reeving_ratio=model.reeving_ratio,
        sheave_eff=model.reeving_sheave_eff,
        lift_velocity_mps=model.lift_velocity_mps,
        divider_error_pct=2.0,
        oil_temp_c=65.0,
        guide_mu=0.03,
        primary_relief_pa=primary_relief_pa,
    )
    sc_worn = integrate_dual_cylinder_skew_rk4(
        heavy_static_load_n=float(c_ext["heavySideStaticLoad_N"]),
        light_static_load_n=float(c_ext["lightSideStaticLoad_N"]),
        cyl_bore_m=model.cyl_bore_m,
        cyl_stroke_m=cyl_stroke_m,
        reeving_ratio=model.reeving_ratio,
        sheave_eff=model.reeving_sheave_eff,
        lift_velocity_mps=model.lift_velocity_mps,
        divider_error_pct=5.0,
        oil_temp_c=65.0,
        guide_mu=0.10,
        primary_relief_pa=primary_relief_pa,
    )

    # Single-side hose-burst transient arrest screen (heavy side fails mid-lift)
    cbv_drop_mm = 0.5 * g * (CBV_SEATING_DELAY_S ** 2) * 1000.0
    opp_overtravel_mm = (
        model.lift_velocity_mps * SAFETY_RELAY_BASE_CHAIN_S
        + 0.5 * model.lift_velocity_mps * HYD_VALVE_CLOSE_S
    ) * 1000.0
    pawl_air_gap_mm = model.latch_free_drop_m * 1000.0
    cbv_bleed_time_s = model.latch_free_drop_m / HOSE_BURST_BOUNDED_VEL_MPS
    burst_total_skew_mm = cbv_drop_mm + opp_overtravel_mm + pawl_air_gap_mm
    burst_tilt_rad = math.atan2(burst_total_skew_mm / 1000.0, CLEAR_GUIDE_SPAN_M)
    burst_racking_shift_mm = RECOMMENDED_SHOE_SPACING_M * math.sin(burst_tilt_rad) * 1000.0
    remaining_pawl_overlap_mm = PAWL_NOSE_OVERLAP_MM - burst_racking_shift_mm

    hose_burst_transient = {
        "cbvSeatingDelay_ms": round(CBV_SEATING_DELAY_S * 1000.0, 1),
        "cbvSeatingFreeDrop_mm": round(cbv_drop_mm, 3),
        "oppositeCylinderStopTime_ms": round((SAFETY_RELAY_BASE_CHAIN_S + HYD_VALVE_CLOSE_S) * 1000.0, 1),
        "oppositeCylinderOvertravel_mm": round(opp_overtravel_mm, 3),
        "pawlAirGapDescent_mm": round(pawl_air_gap_mm, 2),
        "boundedCbvDescentVelocity_mps": HOSE_BURST_BOUNDED_VEL_MPS,
        "cbvBleedTimeToPawlArrest_s": round(cbv_bleed_time_s, 3),
        "worstCaseTransientSkew_mm": round(burst_total_skew_mm, 3),
        "worstCaseTransientTilt_deg": round(math.degrees(burst_tilt_rad), 4),
        "horizontalCarriageRackingShift_mm": round(burst_racking_shift_mm, 3),
        "nominalPawlNoseOverlap_mm": PAWL_NOSE_OVERLAP_MM,
        "remainingPawlOverlapMargin_mm": round(remaining_pawl_overlap_mm, 3),
        "maintainsPositivePawlEngagement": remaining_pawl_overlap_mm >= 40.0,
    }

    # Self-locking / drawer-wedging stability matrix across carriage heights and friction regimes
    friction_regimes = (
        ("camFollowerRoller", "Sealed cam-follower steel roller (normal)", 0.03),
        ("uhmwpeCleanDry", "UHMWPE-on-steel wear pad (clean dry)", 0.10),
        ("uhmwpeWornDusty", "UHMWPE-on-steel wear pad (worn/dusty)", 0.15),
        ("seizedRollerDrySteel", "Seized roller / dry unlubricated steel fallback", 0.30),
    )
    shoe_heights = (0.30, 0.60, 0.90, 1.10)
    matrix_rows: list[dict[str, Any]] = []
    for h_m in shoe_heights:
        for reg_key, reg_label, mu_val in friction_regimes:
            res_b = evaluate_guide_binding_index(mu_val, CLEAR_GUIDE_SPAN_M, h_m)
            matrix_rows.append(
                {
                    "shoeSpacing_m": h_m,
                    "regimeId": reg_key,
                    "regimeLabel": reg_label,
                    **{k: v for k, v in res_b.items() if k != "shoeSpacing_m"},
                }
            )

    rec_seized = evaluate_guide_binding_index(0.30, CLEAR_GUIDE_SPAN_M, RECOMMENDED_SHOE_SPACING_M)
    short_seized = evaluate_guide_binding_index(0.30, CLEAR_GUIDE_SPAN_M, 0.30)

    return {
        "clearGuideSpan_m": round(CLEAR_GUIDE_SPAN_M, 4),
        "recommendedShoeSpacing_m": RECOMMENDED_SHOE_SPACING_M,
        "guideClearancePerSide_mm": round(GUIDE_CLEARANCE_PER_SIDE_M * 1000.0, 2),
        "passiveFreeTilt_mrad": round(theta_free_mrad, 3),
        "passiveFreeSkewBeforeGuideContact_mm": round(dz_free_mm, 3),
        "hardwiredSkewTripSetpoint_mm": SKEW_PROXIMITY_TRIP_MM,
        "syncScenarios": {
            "NOMINAL_SYMMETRIC_20C": sc_nom,
            "ECCENTRIC_EV_HOT_65C": sc_hot_ev,
            "EXTREME_MISPARK_WORN_DIVIDER_5PCT": sc_worn,
        },
        "hoseBurstTransientScreen": hose_burst_transient,
        "guideShoeBindingScreen": {
            "criticalHeightFormula": "H_shoe_crit = mu_guide * W_guide (binding index B = mu_guide * W_guide / H_shoe >= 1.0 self-locks)",
            "criticalMinHeightByRegime_m": {
                reg_key: round(mu_val * CLEAR_GUIDE_SPAN_M, 4) for reg_key, _, mu_val in friction_regimes
            },
            "recommendedHeightNonLockingUnderSeizedRoller": not rec_seized["selfLocksInSingleSideJam"],
            "recommendedHeightSeizedRollerBindingIndex": rec_seized["bindingIndex"],
            "short300mmCarriageSeizedRollerSelfLocks": short_seized["selfLocksInSingleSideJam"],
            "matrix": matrix_rows,
        },
    }


def _evaluate_wheel_chock_retention(model: MpgMechanicsInput, max_tilt_deg: float) -> dict[str, Any]:
    g = STANDARD_GRAVITY_MPS2
    m_loaded = model.max_vehicle_mass_kg + model.pallet_steel_mass_kg
    v_nom = model.shuttle_v_mps
    v_run = v_nom * SHUTTLE_RUNAWAY_FACTOR
    ek_run_j = 0.5 * m_loaded * (v_run ** 2)
    f_stall_n = (SHUTTLE_MOTOR_NOMINAL_W * model.shuttle_drive_eff) / v_nom
    f_buf_peak_n = ek_run_j / (HARD_STOP_BUFFER_EFF * HARD_STOP_BUFFER_STROKE_M)
    f_hardstop_peak_n = f_buf_peak_n + f_stall_n
    a_crash_mps2 = f_hardstop_peak_n / m_loaded
    a_crash_g = a_crash_mps2 / g

    a_norm_g = model.shuttle_a_mps2 / g
    a_emerg_g = (2.0 * model.shuttle_a_mps2) / g
    a_seismic_g = model.lateral_seismic_g
    tilt_rad = math.radians(max_tilt_deg)

    tire_classes = (
        ("COMPACT_R300", "Compact tire (600 mm OD, R=300 mm)", 0.30),
        ("SEDAN_EV_R340", "Midsize sedan / EV tire (680 mm OD, R=340 mm)", 0.34),
        ("SUV_R380", "SUV / crossover tire (760 mm OD, R=380 mm)", 0.38),
    )
    chock_heights_mm = (50.0, 90.0)

    evaluations: list[dict[str, Any]] = []
    for h_mm in chock_heights_mm:
        h_m = h_mm / 1000.0
        for t_id, t_label, r_m in tire_classes:
            h_flat, d_flat = wheel_chock_climb_g(h_m, r_m, 0.0)
            h_tilt, d_tilt = wheel_chock_climb_g(h_m, r_m, tilt_rad)
            evaluations.append(
                {
                    "chockHeight_mm": h_mm,
                    "tireClassId": t_id,
                    "tireLabel": t_label,
                    "tireRadius_m": r_m,
                    "flatDeckClimb_g": round(d_flat, 4),
                    "skewedDeckHorizontalClimb_g": round(h_tilt, 4),
                    "skewedDeckParallelClimb_g": round(d_tilt, 4),
                    "seismicSafetyRatio": round(h_tilt / a_seismic_g, 3),
                    "runawayCrashSafetyRatio": round(d_tilt / a_crash_g, 3),
                    "retainsUnderSeismic": h_tilt >= a_seismic_g,
                    "retainsUnderRunawayCrash": d_tilt >= a_crash_g,
                }
            )

    # Governing bolted wheel-stop anchor shear check (worst single-axle front 62% vehicle weight arresting crash)
    # Two front wheel stops arrest the full neutral-parked 2200 kg vehicle horizontally at peak a_crash
    f_per_stop_crash_n = 0.5 * model.max_vehicle_mass_kg * a_crash_mps2 * model.eccentric_load_factor
    bolt_vn_each_n = 0.45 * CHOCK_BOLT_FU_PA * CHOCK_BOLT_AREA_M2
    stop_shear_cap_n = CHOCK_BOLT_COUNT_PER_STOP * bolt_vn_each_n
    stop_shear_sf = stop_shear_cap_n / f_per_stop_crash_n

    suv_50 = next(e for e in evaluations if e["chockHeight_mm"] == 50.0 and e["tireClassId"] == "SUV_R380")
    suv_90 = next(e for e in evaluations if e["chockHeight_mm"] == 90.0 and e["tireClassId"] == "SUV_R380")

    return {
        "evaluationDeckTilt_deg": round(max_tilt_deg, 4),
        "demandAccelerations_g": {
            "shuttleNormalBraking_g": round(a_norm_g, 4),
            "shuttleEmergencyBraking_g": round(a_emerg_g, 4),
            "seismicLcMpg008_g": round(a_seismic_g, 4),
            "runawayHardStopCrashAnMpg005a_g": round(a_crash_g, 4),
        },
        "hardStopCrashForceSynced_N": round(f_hardstop_peak_n, 2),
        "evaluations": evaluations,
        "summary": {
            "lowProfile50mmFailsSuvRunawayCrash": not suv_50["retainsUnderRunawayCrash"],
            "cadMatched90mmRetainsAllTiresUnderCrash": all(
                e["retainsUnderRunawayCrash"] for e in evaluations if e["chockHeight_mm"] == 90.0
            ),
            "cadMatched90mmSuvCrashSafetyRatio": suv_90["runawayCrashSafetyRatio"],
            "cadMatched90mmSuvSeismicSafetyRatio": suv_90["seismicSafetyRatio"],
        },
        "boltedChockAnchorScreen": {
            "boltSpec": "2x M12 Class 8.8 shear bolts per wheel stop",
            "governingStopShearDemand_N": round(f_per_stop_crash_n, 1),
            "totalNominalShearCapacity_N": round(stop_shear_cap_n, 1),
            "shearSafetyRatio": round(stop_shear_sf, 2),
            "meetsMinShearScreen": stop_shear_sf >= 2.0,
        },
    }


def calculate_mpg_lift_sync(model: MpgMechanicsInput) -> dict[str, Any]:
    """Compute complete AN-MPG-007A lift sync, guide binding, eccentric grillage & wheel-chock screen."""
    mech = calculate_mpg_mechanics(model)
    grillage = _evaluate_pallet_grillage(model, mech)
    lift_sync = _evaluate_lift_sync_and_binding(model, mech, grillage)

    # Use worst protected/transient tilt angle as conservative deck tilt for wheel-chock roll-over screen
    max_tilt_deg = max(
        float(lift_sync["hoseBurstTransientScreen"]["worstCaseTransientTilt_deg"]),
        float(lift_sync["syncScenarios"]["EXTREME_MISPARK_WORN_DIVIDER_5PCT"]["protectedTiltAngle_deg"]),
    )
    wheel_chock = _evaluate_wheel_chock_retention(model, max_tilt_deg)

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_LIFT_SYNC_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_LIFT_SYNC_ANALYSIS_ID,
        "analysisType": MPG_LIFT_SYNC_ANALYSIS_TYPE,
        "status": MPG_LIFT_SYNC_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "hydraulicSyncDesignStatus": "TBD",
        "palletStructuralStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_LIFT_SYNC_COORDINATE_CONVENTION,
        "mechanicsInputSha256": model.input_sha256,
        "traceIds": list(MPG_LIFT_SYNC_TRACE_IDS),
        "syntheticNotice": MPG_LIFT_SYNC_SYNTHETIC_NOTICE,
        "palletGrillageScreen": grillage,
        "dualCylinderSyncAndBinding": lift_sync,
        "wheelChockRetentionScreen": wheel_chock,
        "drawingFiles": [MPG_LIFT_SYNC_DRAWING_FILE],
        "exclusions": list(MPG_LIFT_SYNC_EXCLUSIONS),
        "limitations": list(MPG_LIFT_SYNC_LIMITATIONS),
    }


def mpg_lift_sync_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-007A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_mpg_lift_sync_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render deterministic pure-ASCII 3-panel engineering drawing DWG-MPG-07 using Explorer-whitelisted SVG tags."""
    pg = result["palletGrillageScreen"]
    ls = result["dualCylinderSyncAndBinding"]
    wc = result["wheelChockRetentionScreen"]

    w_svg, h_svg = 1260, 560
    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    parts: list[str] = []
    if standalone:
        parts.append(_SVG_HEADER)
    parts.append(
        f'<svg{ns} viewBox="0 0 {w_svg} {h_svg}" width="{w_svg}" height="{h_svg}" '
        f'role="img" font-family="monospace" '
        f'aria-label="DWG-MPG-07 OCE-MPG-01 Pallet Grillage, Dual-Cylinder Lift Sync and Wheel-Chock Screen">'
    )

    # Background + Header Banner
    parts.append(f'<rect x="0" y="0" width="{w_svg}" height="{h_svg}" fill="#f8fafc"/>')
    parts.append(f'<rect x="0" y="0" width="{w_svg}" height="46" fill="#0f172a"/>')
    parts.append(
        '<text x="16" y="19" font-size="13" font-weight="bold" fill="#ffffff">'
        'DWG-MPG-07 | OCE-MPG-01 PALLET GRILLAGE, DUAL-CYLINDER LIFT SYNC &amp; WHEEL-CHOCK SCREEN (AN-MPG-007A)'
        "</text>"
    )
    parts.append(f'<text x="16" y="36" font-size="10" fill="#cbd5e1">{xml_escape(_BANNER)}</text>')

    # ---------------- PANEL A: 4-Wheel Eccentric Pallet Grillage & L/360 Deflection ----------------
    ax, ay, aw, ah = 14, 58, 404, 486
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{ax + 10}" y="{ay + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL A: 4-WHEEL ECCENTRIC PALLET GRILLAGE (DI-MPG-PAY-001)</text>')

    # Top half of Panel A: Plan schematic of 4.90 x 2.20 m pallet showing Extreme Curb-Hug Mispark
    ext = pg["cases"]["EXTREME_CURB_HUG_MISPARK"]
    sym = pg["cases"]["BASELINE_SYMMETRIC"]
    px0, py0, pw_px, ph_px = ax + 34, ay + 48, 336, 152
    parts.append(f'<rect x="{px0}" y="{py0}" width="{pw_px}" height="{ph_px}" fill="#f1f5f9" stroke="#334155" stroke-width="1.5"/>')
    # Paired curb-integrated side stringers (top = left, bottom = right in plan view: Y along X-screen, X along Y-screen)
    parts.append(f'<rect x="{px0}" y="{py0}" width="{pw_px}" height="10" fill="#475569"/>')
    parts.append(f'<rect x="{px0}" y="{py0 + ph_px - 10}" width="{pw_px}" height="10" fill="#b45309"/>')
    # Centerline dashed
    cy_mid = py0 + ph_px * 0.5
    parts.append(f'<line x1="{px0}" y1="{cy_mid:.1f}" x2="{px0 + pw_px}" y2="{cy_mid:.1f}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="4,3"/>')
    # Plot 4 wheels for EXTREME_CURB_HUG_MISPARK
    span_m = float(pg["palletClearSpan_m"])
    w_s = float(pg["stringerCenterSpacing_m"])
    wp = ext["wheelPositions_m"]
    for wy_m, wx_m, wlbl in (
        (wp["rearAxleY_m"], wp["leftTireX_m"], "RL"),
        (wp["rearAxleY_m"], wp["rightTireX_m"], "RR"),
        (wp["frontAxleY_m"], wp["leftTireX_m"], "FL"),
        (wp["frontAxleY_m"], wp["rightTireX_m"], "FR"),
    ):
        sx = px0 + (wy_m / span_m) * pw_px
        sy = cy_mid + (wx_m / PALLET_WIDTH_M) * ph_px
        parts.append(f'<rect x="{sx - 13:.1f}" y="{sy - 6:.1f}" width="26" height="12" rx="2" fill="#0f766e" stroke="#0f172a" stroke-width="1"/>')
        parts.append(f'<text x="{sx:.1f}" y="{sy + 3:.1f}" text-anchor="middle" font-size="7.5" font-weight="bold" fill="#ffffff">{wlbl}</text>')
    # Lift support attachment triangles at corners
    for cx_pt in (px0 + 4, px0 + pw_px - 4):
        for cy_pt in (py0 + 5, py0 + ph_px - 5):
            parts.append(f'<circle cx="{cx_pt}" cy="{cy_pt}" r="3.5" fill="#1d4ed8"/>')

    parts.append(f'<text x="{px0}" y="{py0 - 6}" font-size="8.5" fill="#475569">EXTREME CURB-HUG (62/38, dx=+220 mm, dy=+300 mm) | Span {span_m:.2f} m x {PALLET_WIDTH_M:.2f} m</text>')
    parts.append(
        f'<text x="{px0}" y="{py0 + ph_px + 14}" font-size="9.5" fill="#334155">'
        f'Heavy Side ({ext["heavySide"].upper()}): {ext["heavySideLoadShare_pct"]:.2f}% '
        f'({ext["effectiveSideEccentricityFactor"]:.3f}x vs 1.15x scalar)'
        "</text>"
    )
    parts.append(
        f'<text x="{px0}" y="{py0 + ph_px + 28}" font-size="8.5" fill="#475569">'
        f'AN-MPG-001A exact cross-check err: M={pg["anMpg001aSymmetricCrossCheck"]["momentRelativeError"]:.1e}, '
        f'd={pg["anMpg001aSymmetricCrossCheck"]["deflectionRelativeError"]:.1e}'
        "</text>"
    )

    # Bottom half of Panel A: Deflection & Side Factor Bar Chart across 4 Cases
    by0 = ay + 258
    parts.append(f'<text x="{ax + 14}" y="{by0}" font-size="11" font-weight="bold" fill="#0f172a">Stringer Deflection vs. L/360 ({pg["lOver360DeflectionLimit_mm"]:.2f} mm) &amp; Side Factor</text>')
    bar_x0 = ax + 146
    bar_w_max = 175.0
    d_scale_max = 22.0
    l360_x = bar_x0 + (float(pg["lOver360DeflectionLimit_mm"]) / d_scale_max) * bar_w_max
    parts.append(f'<line x1="{l360_x:.1f}" y1="{by0 + 10}" x2="{l360_x:.1f}" y2="{by0 + 144}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{l360_x:.1f}" y="{by0 + 156}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#b91c1c">L/360={pg["lOver360DeflectionLimit_mm"]:.1f}mm</text>')

    case_order = (
        ("BASELINE_SYMMETRIC", "Sym 50/50"),
        ("FRONT_HEAVY_ICE_OFFSET", "ICE 60/40 +150"),
        ("REAR_HEAVY_EV_OFFSET", "EV 46/54 -150"),
        ("EXTREME_CURB_HUG_MISPARK", "Curb-Hug +220"),
    )
    for idx, (cid, short_lbl) in enumerate(case_order):
        c = pg["cases"][cid]
        ry = by0 + 18 + idx * 30
        d_mm = float(c["governingStringerMaxDeflection_mm"])
        bw = min(bar_w_max, (d_mm / d_scale_max) * bar_w_max)
        fill_col = "#b45309" if c["exceedsAnMpg001aScalar115"] else "#0284c7"
        parts.append(f'<text x="{ax + 14}" y="{ry + 12}" font-size="9.5" fill="#334155">{short_lbl}</text>')
        parts.append(f'<rect x="{bar_x0}" y="{ry}" width="{bw:.1f}" height="16" rx="2" fill="{fill_col}"/>')
        parts.append(
            f'<text x="{bar_x0 + bw + 5:.1f}" y="{ry + 12}" font-size="8.5" fill="#475569">'
            f'{d_mm:.2f} mm | {c["effectiveSideEccentricityFactor"]:.3f}x</text>'
        )

    rib = pg["transverseDeckCrossRibScreen"]
    parts.append(
        f'<text x="{ax + 14}" y="{ay + ah - 34}" font-size="9.5" fill="#334155">'
        f'Cross-Rib ({rib["ribSpan_m"]:.2f} m): {rib["maxBendingStress_MPa"]:.1f} MPa '
        f'(SF {rib["yieldSafetyRatio"]:.2f}), d={rib["maxDeflection_mm"]:.2f}/{rib["lOver360Limit_mm"]:.2f} mm'
        "</text>"
    )
    parts.append(
        f'<text x="{ax + 14}" y="{ay + ah - 16}" font-size="9" font-weight="bold" fill="#b45309">'
        f'Finding: Curb-hug ({ext["effectiveSideEccentricityFactor"]:.3f}x) exceeds 1.15x scalar -> curbs + PE FEA required'
        "</text>"
    )

    # ---------------- PANEL B: Dual-Cylinder Skew ODE & Guide-Shoe Anti-Jam Envelope ----------------
    bx, by, bw_p, bh_p = 428, 58, 404, 486
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="{bh_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{bx + 10}" y="{by + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL B: LIFT SYNC SKEW ODE &amp; GUIDE-SHOE BINDING (HZ-MPG-005)</text>')

    # Top plot: Skew dz(t) vs Lift Time (0..24.12 s, 0..120 mm)
    gx0, gy0, gw, gh = bx + 48, by + 44, 336, 152
    parts.append(f'<rect x="{gx0}" y="{gy0}" width="{gw}" height="{gh}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')
    t_max = float(ls["syncScenarios"]["NOMINAL_SYMMETRIC_20C"]["liftDuration_s"])
    dz_max_plot = 150.0

    def _pt_skew(t_val: float, dz_val: float) -> tuple[float, float]:
        px = gx0 + (min(t_val, t_max) / t_max) * gw
        py = gy0 + gh - (min(dz_val, dz_max_plot) / dz_max_plot) * gh
        return px, py

    # Threshold reference lines: passive clearance & hardwired skew trip
    dz_free = float(ls["passiveFreeSkewBeforeGuideContact_mm"])
    dz_trip = float(ls["hardwiredSkewTripSetpoint_mm"])
    for ref_val, ref_col, ref_lbl, lbl_dy in (
        (dz_free, "#0284c7", f"Guide contact {dz_free:.1f} mm", 10.0),
        (dz_trip, "#dc2626", f"Skew switch trip {dz_trip:.0f} mm", -3.5),
    ):
        _, ry = _pt_skew(0.0, ref_val)
        parts.append(f'<line x1="{gx0}" y1="{ry:.1f}" x2="{gx0 + gw}" y2="{ry:.1f}" stroke="{ref_col}" stroke-width="1" stroke-dasharray="4,3"/>')
        parts.append(f'<text x="{gx0 + 4}" y="{ry + lbl_dy:.1f}" font-size="8" font-weight="bold" fill="{ref_col}">{ref_lbl}</text>')

    # Plot 3 RK4 skew curves
    curves = (
        ("NOMINAL_SYMMETRIC_20C", "#0f766e", "Nom 2% 20C"),
        ("ECCENTRIC_EV_HOT_65C", "#d97706", "EV 2% 65C"),
        ("EXTREME_MISPARK_WORN_DIVIDER_5PCT", "#b91c1c", "Worn 5% 65C"),
    )
    for skey, col, lbl in curves:
        sc = ls["syncScenarios"][skey]
        pts_str = " ".join(
            f"{_pt_skew(pt['time_s'], pt['palletSkew_mm'])[0]:.1f},{_pt_skew(pt['time_s'], pt['palletSkew_mm'])[1]:.1f}"
            for pt in sc["traceSamples"]
        )
        parts.append(f'<polyline points="{pts_str}" fill="none" stroke="{col}" stroke-width="2"/>')
        end_x, end_y = _pt_skew(sc["traceSamples"][-1]["time_s"], sc["traceSamples"][-1]["palletSkew_mm"])
        parts.append(f'<circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="3" fill="{col}"/>')
    parts.append(f'<text x="{gx0}" y="{gy0 - 5}" font-size="8.5" fill="#475569">Unprotected Pallet Skew dz(t) [mm] vs. Lift Time (0..{t_max:.1f} s)</text>')
    parts.append(f'<text x="{gx0 - 4}" y="{gy0 + 8}" text-anchor="end" font-size="8.5" fill="#475569">150+</text>')
    parts.append(f'<text x="{gx0 - 4}" y="{gy0 + gh}" text-anchor="end" font-size="8.5" fill="#475569">0</text>')
    parts.append(f'<text x="{gx0 + gw}" y="{gy0 + gh + 12}" text-anchor="end" font-size="8.5" fill="#475569">{t_max:.1f} s</text>')
    # Compact legend
    ly = gy0 + gh + 24
    for i_leg, (skey, col, lbl) in enumerate(curves):
        sc = ls["syncScenarios"][skey]
        lx = bx + 14 + i_leg * 130
        parts.append(f'<rect x="{lx}" y="{ly - 8}" width="10" height="4" fill="{col}"/>')
        parts.append(f'<text x="{lx + 14}" y="{ly - 3}" font-size="8.5" fill="#475569">{lbl}: {sc["unprotectedEndOfStrokeSkew_mm"]:.1f}mm</text>')

    # Bottom plot of Panel B: Drawer-Jam Stability Map (B = mu * W_guide / H_shoe)
    jy0 = by + 258
    parts.append(f'<text x="{bx + 14}" y="{jy0}" font-size="11" font-weight="bold" fill="#0f172a">Vertical Guide-Shoe Drawer-Jam Boundary (B = mu * W / H)</text>')
    jx0, jw, jh = bx + 48, 336, 134
    parts.append(f'<rect x="{jx0}" y="{jy0 + 12}" width="{jw}" height="{jh}" fill="#f0fdf4" stroke="#94a3b8" stroke-width="1"/>')
    # Shade red self-locking jam region H < mu * W_guide (X = mu in [0, 0.35], Y = H_shoe in [0, 1.20 m])
    mu_max, h_max = 0.35, 1.20
    # Corner points of jam triangle: (0,0) -> (0.35, 0) -> (0.35, 0.35*2.42=0.847)
    h_at_mumax = mu_max * CLEAR_GUIDE_SPAN_M
    jam_y_top = jy0 + 12 + jh - (h_at_mumax / h_max) * jh
    jam_poly = f"{jx0},{jy0 + 12 + jh} {jx0 + jw},{jy0 + 12 + jh} {jx0 + jw},{jam_y_top:.1f}"
    parts.append(f'<polygon points="{jam_poly}" fill="#fee2e2" stroke="#dc2626" stroke-width="1.5"/>')
    parts.append(f'<text x="{jx0 + jw - 8}" y="{jy0 + 12 + jh - 14}" text-anchor="end" font-size="9" font-weight="bold" fill="#b91c1c">SELF-LOCK JAM (B &gt;= 1.0)</text>')
    parts.append(f'<text x="{jx0 + 8}" y="{jy0 + 28}" font-size="9" font-weight="bold" fill="#15803d">NON-LOCKING SAFE ZONE (B &lt; 1.0)</text>')

    # Plot H_shoe = 0.90 m design line and key operating points
    h90_y = jy0 + 12 + jh - (RECOMMENDED_SHOE_SPACING_M / h_max) * jh
    parts.append(f'<line x1="{jx0}" y1="{h90_y:.1f}" x2="{jx0 + jw}" y2="{h90_y:.1f}" stroke="#1d4ed8" stroke-width="1.3" stroke-dasharray="5,3"/>')
    parts.append(f'<text x="{jx0 + 6}" y="{h90_y - 4:.1f}" font-size="8.5" font-weight="bold" fill="#1d4ed8">H_shoe = 0.90 m (B=0.807 even if roller seizes at mu=0.30)</text>')
    for mu_pt, h_pt, pt_col, pt_lbl in (
        (0.03, 0.90, "#15803d", "Roller"),
        (0.10, 0.90, "#0284c7", "UHMWPE"),
        (0.30, 0.90, "#d97706", "Seized 0.9m"),
        (0.30, 0.30, "#b91c1c", "Jam 0.3m"),
    ):
        px = jx0 + (mu_pt / mu_max) * jw
        py = jy0 + 12 + jh - (h_pt / h_max) * jh
        parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{pt_col}" stroke="#0f172a" stroke-width="0.8"/>')
        parts.append(f'<text x="{px + 6 if mu_pt < 0.2 else px - 6:.1f}" y="{py + 3:.1f}" text-anchor="{"start" if mu_pt < 0.2 else "end"}" font-size="8.5" fill="#475569">{pt_lbl}</text>')
    parts.append(f'<text x="{jx0 - 4}" y="{jy0 + 20}" text-anchor="end" font-size="8.5" fill="#475569">1.2m</text>')
    parts.append(f'<text x="{jx0 - 4}" y="{jy0 + 12 + jh}" text-anchor="end" font-size="8.5" fill="#475569">0m</text>')
    parts.append(f'<text x="{jx0 + jw}" y="{jy0 + 12 + jh + 12}" text-anchor="end" font-size="8.5" fill="#475569">mu = 0.35</text>')

    hb = ls["hoseBurstTransientScreen"]
    parts.append(
        f'<text x="{bx + 14}" y="{by + bh_p - 34}" font-size="9.5" fill="#334155">'
        f'Hose-Burst Arrest: skew={hb["worstCaseTransientSkew_mm"]:.2f} mm ({hb["worstCaseTransientTilt_deg"]:.2f} deg), '
        f'pawl margin={hb["remainingPawlOverlapMargin_mm"]:.1f} mm'
        "</text>"
    )
    parts.append(
        f'<text x="{bx + 14}" y="{by + bh_p - 16}" font-size="9" font-weight="bold" fill="#15803d">'
        f'Requires: H_shoe &gt;= 0.90 m cam rollers + 25 mm skew switch + bottom re-sync relief'
        "</text>"
    )

    # ---------------- PANEL C: Wheel-Chock Roll-Over Retention Envelope ----------------
    cx, cy, cw_p, ch_p = 842, 58, 404, 486
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="{ch_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{cx + 10}" y="{cy + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL C: WHEEL-CHOCK ROLL-OVER RETENTION (HZ-MPG-008)</text>')

    # Top diagram: Wheel-against-chock free-body schematic
    wx_c, wy_c, r_draw = cx + 120, cy + 122, 54
    deck_y = wy_c + r_draw
    parts.append(f'<line x1="{cx + 30}" y1="{deck_y}" x2="{cx + 374}" y2="{deck_y}" stroke="#334155" stroke-width="2"/>')
    parts.append(f'<circle cx="{wx_c}" cy="{wy_c}" r="{r_draw}" fill="#e2e8f0" stroke="#0f172a" stroke-width="2"/>')
    parts.append(f'<circle cx="{wx_c}" cy="{wy_c}" r="8" fill="#475569"/>')
    # 90 mm chock triangle/block at contact corner
    h_draw = 18
    xc_draw = math.sqrt(max(1.0, r_draw ** 2 - (r_draw - h_draw) ** 2))
    chock_x = wx_c + xc_draw
    parts.append(f'<rect x="{chock_x:.1f}" y="{deck_y - h_draw}" width="32" height="{h_draw}" fill="#b45309" stroke="#0f172a" stroke-width="1.2"/>')
    # Lever arm lines from chock corner to wheel center
    parts.append(f'<line x1="{chock_x:.1f}" y1="{deck_y - h_draw}" x2="{wx_c}" y2="{wy_c}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="3,2"/>')
    parts.append(f'<line x1="{wx_c}" y1="{wy_c}" x2="{wx_c + 44}" y2="{wy_c}" stroke="#1d4ed8" stroke-width="2"/>')
    parts.append(f'<text x="{wx_c + 48}" y="{wy_c + 3}" font-size="9" font-weight="bold" fill="#1d4ed8">F_h = m*a</text>')
    parts.append(f'<text x="{chock_x + 38:.1f}" y="{deck_y - 6}" font-size="8.5" fill="#475569">h_chock (50 vs 90 mm)</text>')
    parts.append(f'<text x="{cx + 220}" y="{cy + 62}" font-size="9.5" fill="#334155">tan(beta) = sqrt(2Rh - h^2)/(R - h)</text>')
    parts.append(f'<text x="{cx + 220}" y="{cy + 78}" font-size="8.5" fill="#475569">Deck tilt: {wc["evaluationDeckTilt_deg"]:.2f} deg (burst skew)</text>')
    parts.append(f'<text x="{cx + 220}" y="{cy + 94}" font-size="8.5" fill="#475569">Neutral-parked (zero brake torque)</text>')
    anch = wc["boltedChockAnchorScreen"]
    parts.append(
        f'<text x="{cx + 220}" y="{cy + 110}" font-size="8.5" fill="#475569">'
        f'2x M12 8.8: SF = {anch["shearSafetyRatio"]:.2f}x'
        "</text>"
    )

    # Bottom plot: Grouped bar chart of Critical Roll-Over Acceleration (g) for 50 mm vs 90 mm across 3 tires
    wy0 = cy + 228
    parts.append(f'<text x="{cx + 14}" y="{wy0}" font-size="11" font-weight="bold" fill="#0f172a">Roll-Over Threshold [g] vs. Seismic &amp; 1.5x Crash Demands</text>')
    px_c, py_c, pw_c, ph_c = cx + 48, wy0 + 14, 336, 172
    parts.append(f'<rect x="{px_c}" y="{py_c}" width="{pw_c}" height="{ph_c}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')
    g_max = 1.20
    dem = wc["demandAccelerations_g"]
    for dval, dcol, dlbl in (
        (float(dem["seismicLcMpg008_g"]), "#0284c7", f"Seismic {dem['seismicLcMpg008_g']:.2f} g"),
        (float(dem["runawayHardStopCrashAnMpg005a_g"]), "#dc2626", f"1.5x Hard-Stop Crash {dem['runawayHardStopCrashAnMpg005a_g']:.3f} g"),
    ):
        dy_line = py_c + ph_c - (dval / g_max) * ph_c
        parts.append(f'<line x1="{px_c}" y1="{dy_line:.1f}" x2="{px_c + pw_c}" y2="{dy_line:.1f}" stroke="{dcol}" stroke-width="1.3" stroke-dasharray="4,2"/>')
        parts.append(f'<text x="{px_c + pw_c - 4}" y="{dy_line - 3:.1f}" text-anchor="end" font-size="8" font-weight="bold" fill="{dcol}">{dlbl}</text>')

    tire_groups = (
        ("COMPACT_R300", "Compact R300"),
        ("SEDAN_EV_R340", "Sedan/EV R340"),
        ("SUV_R380", "SUV R380"),
    )
    for g_idx, (tid, tshort) in enumerate(tire_groups):
        gx_grp = px_c + 26 + g_idx * 106
        e50 = next(e for e in wc["evaluations"] if e["chockHeight_mm"] == 50.0 and e["tireClassId"] == tid)
        e90 = next(e for e in wc["evaluations"] if e["chockHeight_mm"] == 90.0 and e["tireClassId"] == tid)
        for b_idx, (ev, bcol, tag) in enumerate(((e50, "#ea580c", "50mm"), (e90, "#15803d", "90mm"))):
            val_g = float(ev["skewedDeckParallelClimb_g"])
            bh_bar = min(ph_c, (val_g / g_max) * ph_c)
            bx_bar = gx_grp + b_idx * 34
            by_bar = py_c + ph_c - bh_bar
            parts.append(f'<rect x="{bx_bar}" y="{by_bar:.1f}" width="28" height="{bh_bar:.1f}" rx="2" fill="{bcol}"/>')
            parts.append(f'<text x="{bx_bar + 14}" y="{by_bar - 3:.1f}" text-anchor="middle" font-size="8.5" fill="#475569">{val_g:.2f}g</text>')
        parts.append(f'<text x="{gx_grp + 31}" y="{py_c + ph_c + 13}" text-anchor="middle" font-size="8.5" fill="#475569">{tshort}</text>')
    parts.append(f'<text x="{px_c - 4}" y="{py_c + 8}" text-anchor="end" font-size="8.5" fill="#475569">1.2g</text>')
    parts.append(f'<text x="{px_c - 4}" y="{py_c + ph_c}" text-anchor="end" font-size="8.5" fill="#475569">0g</text>')

    wcs = wc["summary"]
    parts.append(
        f'<text x="{cx + 14}" y="{cy + ch_p - 34}" font-size="9" font-weight="bold" fill="#b91c1c">'
        f'50 mm chock FAILS SUV 1.5x crash ({next(e for e in wc["evaluations"] if e["chockHeight_mm"]==50.0 and e["tireClassId"]=="SUV_R380")["skewedDeckParallelClimb_g"]:.3f}g &lt; {dem["runawayHardStopCrashAnMpg005a_g"]:.3f}g)'
        "</text>"
    )
    parts.append(
        f'<text x="{cx + 14}" y="{cy + ch_p - 16}" font-size="9" font-weight="bold" fill="#15803d">'
        f'90 mm CAD chock retains all tires: SUV crash SF={wcs["cadMatched90mmSuvCrashSafetyRatio"]:.2f}x, seismic SF={wcs["cadMatched90mmSuvSeismicSafetyRatio"]:.2f}x'
        "</text>"
    )

    parts.append("</svg>")
    out = "\n".join(parts) + "\n"
    if not out.isascii():
        raise ConfigError("DWG-MPG-07 output must remain strictly pure ASCII")
    return out


def export_mpg_lift_sync(model: MpgMechanicsInput, output_dir: str | Path) -> tuple[dict[str, Any], Path, Path]:
    """Compute AN-MPG-007A and atomically emit result.json + DWG-MPG-07 SVG after rejecting symlinks."""
    dest = Path(output_dir)
    check_anchored_parent_symlinks(dest)

    result = calculate_mpg_lift_sync(model)
    result_text = mpg_lift_sync_result_json(result)
    svg_text = render_mpg_lift_sync_drawing(result, standalone=True)
    payloads = (
        ("result.json", result_text.encode("ascii")),
        (MPG_LIFT_SYNC_DRAWING_FILE, svg_text.encode("ascii")),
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
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-lift-sync-", suffix=".tmp", dir=dest)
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

    return result, dest / "result.json", dest / MPG_LIFT_SYNC_DRAWING_FILE


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["mpg-lift-sync", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    raise SystemExit(main())

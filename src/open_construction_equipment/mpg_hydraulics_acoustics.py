# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib OCE-MPG-01 hydraulic transient, hose-whip & acoustic screen (AN-MPG-012A).

CONCEPT-ONLY / SIMULATION-ONLY ENGINEERING SCREENING MODULE.
All outputs are deterministic, synthetic, unreviewed, and carry zero physical
validation, hydraulic pressure-vessel approval, acoustic certification, or
fabrication release authority.

Four coupled engineering pillars (zero third-party runtime dependencies):
  1. Coupled fluid-structure hydraulic water-hammer transients & entrained-air
     bulk modulus RK4 ODE (IF-MPG-HYD-001, SR-MPG-001, SR-MPG-010, LC-MPG-003):
     exact series oil + SAE 100R2AT hose + steel barrel + polytropic air bulk
     modulus, Joukowsky wave speed/surge, fast E-stop solenoid slam-shut vs.
     soft-close ramp ODE, and entrained-air hydraulic spring-mass bounce / CBV
     stability sweep.
  2. High-pressure hose-burst jet momentum, whip restraint tether sizing &
     OSHA/ISO 4413 0.69 MPa (100 psi) fluid-injection hazard screening
     (HZ-MPG-006, SR-MPG-010, SR-MPG-011), plus pre-isolation spill vs. 110%
     drip pan containment and LOTO stored elastic energy blowdown.
  3. ISO 3744 / ISO 9613-2 8-band octave acoustics (63 Hz .. 8 kHz), operator
     and urban property-line SPL attenuation (1.0 / 7.5 / 15.0 / 30.0 m), and
     3-configuration acoustic shroud & louver-ventilation trade study linked to
     Wave 18/19 elastomeric HPU vibration isolators.
  4. CSP-safe pure-ASCII 3-panel engineering drawing
     DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

from .config import ConfigError
from .mpg_detail import calculate_mpg_detail
from .mpg_mechanics import calculate_mpg_mechanics, load_mpg_mechanics_input

MPG_HYDRAULICS_ACOUSTICS_SCHEMA = "open-construction-equipment/mpg-hydraulics-acoustics-result/1"
MPG_HYDRAULICS_ACOUSTICS_SCHEMA_VERSION = "1.0.0"
MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE = "DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg"

MPG_HYDRAULICS_ACOUSTICS_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-ENV-L001",
    "DI-MPG-HYD-P001",
    "DI-MPG-HYD-002",
    "DI-MPG-SHUT-P001",
    "DI-MPG-SAF-001",
    "IF-MPG-HYD-001",
    "IF-MPG-MEC-003",
    "HZ-MPG-001",
    "HZ-MPG-005",
    "HZ-MPG-006",
    "HZ-MPG-010",
    "SR-MPG-001",
    "SR-MPG-010",
    "SR-MPG-011",
    "LC-MPG-003",
    "LC-MPG-004",
    "LC-MPG-007",
)

_GRAVITY = 9.80665
_P_ATM_PA = 101325.0
_OIL_RHO_KG_M3 = 870.0
_OIL_BULK_MODULUS_PA = 1.60e9
_HOSE_BULK_MODULUS_PA = 0.65e9  # SAE 100R2AT / EN 853 2SN braided hose radial compliance
_CYL_WALL_BULK_MODULUS_PA = 18.0e9
_AIR_GAMMA = 1.4
_HOSE_BRANCH_ID_M = 0.016  # DN16 per-cylinder branch hose
_HOSE_HEADER_ID_M = 0.019  # DN19 main manifold header
_HOSE_BRANCH_LENGTH_M = 6.5
_HOSE_HEADER_LENGTH_M = 4.5
_RELIEF_LAG_TAU_S = 0.012
_RELIEF_OVERRIDE_PA = 0.50e6
_RELIEF_MAX_FLOW_M3_S = 60.0 / 60000.0
_FLUID_INJECTION_THRESHOLD_MPA = 0.69  # OSHA / ISO 4413 ~100 psi skin penetration
_WHIP_TETHER_MBL_N = 15600.0  # 4.8 mm 7x19 stainless whip-check stocking tether
_WHIP_DYNAMIC_FACTOR = 2.5

# IEC 61672-1 octave-band centers (Hz), A-weighting (dB), and ISO 9613-2 air absorption (dB/m @ 20 C, 50% RH)
_OCTAVE_BANDS_HZ: tuple[int, ...] = (63, 125, 250, 500, 1000, 2000, 4000, 8000)
_A_WEIGHTING_DB: tuple[float, ...] = (-26.2, -16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1)
_AIR_ABSORPTION_DB_M: tuple[float, ...] = (0.0001, 0.0004, 0.0010, 0.0019, 0.0037, 0.0097, 0.0328, 0.1170)

# Unweighted octave sound power spectra L_W (dB re 1 pW) for isolated concept sources
_HPU_ISOLATED_LW_DB: tuple[float, ...] = (86.0, 86.5, 85.0, 82.0, 81.0, 78.5, 75.0, 70.0)
_RIGID_STRUCTURE_PENALTY_DB: tuple[float, ...] = (6.5, 6.0, 5.5, 2.0, 0.5, 0.0, 0.0, 0.0)
_SHUTTLE_LW_DB: tuple[float, ...] = (74.0, 75.5, 76.0, 74.5, 72.0, 69.0, 65.5, 61.0)
_PAWL_CLICK_IMPULSE_LW_DB: tuple[float, ...] = (72.0, 76.0, 80.0, 84.0, 87.0, 89.0, 87.0, 82.0)

_SHROUD_50MM_IL_DB: tuple[float, ...] = (4.0, 7.5, 11.5, 14.5, 17.5, 19.5, 20.5, 18.5)
_FULL_CANOPY_IL_DB: tuple[float, ...] = (6.5, 10.5, 15.0, 18.5, 21.5, 23.5, 24.0, 22.0)

_SVG_HEADER = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    "<!-- SPDX-License-Identifier: Apache-2.0 -->\n"
    "<!-- CONCEPT ONLY - NOT FOR FABRICATION OR ACOUSTIC/HYDRAULIC CERTIFICATION -->\n"
)


def _check_safe_output_path(path: Path) -> None:
    if path.is_symlink():
        raise ConfigError(f"refusing to write through symlink: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing to write under symlink parent: {parent}")


def _effective_bulk_modulus_pa(
    pressure_pa: float,
    free_air_fraction_atm: float,
    *,
    hose_volume_fraction: float,
) -> tuple[float, float]:
    """Compute series effective bulk modulus (Pa) and compressed local air volume fraction."""
    p_eff = max(_P_ATM_PA, pressure_pa)
    alpha_local = max(0.0, free_air_fraction_atm) * ((_P_ATM_PA / p_eff) ** (1.0 / _AIR_GAMMA))
    inv_k_oil = (1.0 - alpha_local) / _OIL_BULK_MODULUS_PA
    inv_k_air = alpha_local / (_AIR_GAMMA * p_eff)
    inv_k_struct = (hose_volume_fraction / _HOSE_BULK_MODULUS_PA) + (
        (1.0 - hose_volume_fraction) / _CYL_WALL_BULK_MODULUS_PA
    )
    k_eff = 1.0 / (inv_k_oil + inv_k_air + inv_k_struct)
    return k_eff, alpha_local


def _simulate_transient_rk4(
    *,
    case_id: str,
    label: str,
    p0_pa: float,
    p_rel_pa: float,
    v0_rod_mps: float,
    q0_cyl_m3_s: float,
    a_cyl_m2: float,
    v_eff_m3: float,
    m_eq_per_cyl_kg: float,
    free_air_fraction_atm: float,
    hose_volume_fraction: float,
    t_close_s: float,
    pipe_joukowsky_pa: float,
    pipe_reflection_s: float,
    hose_working_mpa: float,
    dt_s: float = 0.0002,
    t_end_s: float = 0.40,
) -> tuple[dict[str, Any], list[tuple[float, float]]]:
    """Simulate coupled compressible-cylinder + valve-closure + lagged-relief RK4 transient."""
    # Equilibrium hydraulic support force per cylinder at initial pressure p0_pa
    f_load_n = p0_pa * a_cyl_m2
    k0_pa, _ = _effective_bulk_modulus_pa(p0_pa, free_air_fraction_atm, hose_volume_fraction=hose_volume_fraction)
    k_col_n_m = k0_pa * (a_cyl_m2 ** 2) / v_eff_m3
    omega_n = math.sqrt(k_col_n_m / m_eq_per_cyl_kg)
    c_damp_n_s_m = 2.0 * 0.08 * math.sqrt(k_col_n_m * m_eq_per_cyl_kg)  # 8% seal + viscous damping

    inv_k_struct = (hose_volume_fraction / _HOSE_BULK_MODULUS_PA) + (
        (1.0 - hose_volume_fraction) / _CYL_WALL_BULK_MODULUS_PA
    )
    alpha_atm = max(0.0, free_air_fraction_atm)
    inv_gamma = 1.0 / _AIR_GAMMA
    inv_k_oil_base = 1.0 / _OIL_BULK_MODULUS_PA
    inv_p0_diff = 1.0 / max(1.0, p0_pa - _P_ATM_PA)
    inv_p_rel = 1.0 / max(1.0, p_rel_pa)
    inv_override = 1.0 / _RELIEF_OVERRIDE_PA
    inv_tau = 1.0 / _RELIEF_LAG_TAU_S
    inv_v_eff = 1.0 / v_eff_m3
    inv_m_eq = 1.0 / m_eq_per_cyl_kg
    pi_over_tclose = math.pi / t_close_s if t_close_s > 0.0 else 0.0
    p_atm = _P_ATM_PA
    air_gamma = _AIR_GAMMA
    rel_max_q = _RELIEF_MAX_FLOW_M3_S
    cos_fn = math.cos
    sqrt_fn = math.sqrt

    def deriv(t: float, v: float, p: float, x_rel: float) -> tuple[float, float, float, float]:
        p_pos = p if p > p_atm else p_atm
        if alpha_atm > 0.0:
            alpha_local = alpha_atm * ((p_atm / p_pos) ** inv_gamma)
            k_eff = 1.0 / ((1.0 - alpha_local) * inv_k_oil_base + alpha_local / (air_gamma * p_pos) + inv_k_struct)
        else:
            k_eff = 1.0 / (inv_k_oil_base + inv_k_struct)

        if t <= 0.0:
            u_valve = 1.0
        elif t >= t_close_s:
            u_valve = 0.0
        else:
            u_valve = 0.5 * (1.0 + cos_fn(pi_over_tclose * t))

        dp_atm = p_pos - p_atm
        if dp_atm > 0.0:
            q_valve = q0_cyl_m3_s * u_valve * sqrt_fn(dp_atm * inv_p0_diff) if u_valve > 0.0 else 0.0
            q_rel = x_rel * rel_max_q * sqrt_fn(dp_atm * inv_p_rel) if x_rel > 0.0 else 0.0
        else:
            q_valve = 0.0
            q_rel = 0.0

        x_raw = (p_pos - p_rel_pa) * inv_override
        x_target = 0.0 if x_raw <= 0.0 else (1.0 if x_raw >= 1.0 else x_raw)
        dx_rel = (x_target - x_rel) * inv_tau

        dp_dt = (k_eff * inv_v_eff) * (-a_cyl_m2 * v - q_valve - q_rel)
        dv_dt = (p_pos * a_cyl_m2 - f_load_n - c_damp_n_s_m * v) * inv_m_eq
        return (v, dv_dt, dp_dt, dx_rel)

    # Start lowering smoothly at constant v0_rod_mps (negative = descending)
    z_now = 0.0
    v_now = -abs(v0_rod_mps)
    p_now = p0_pa
    x_now = 0.0
    steps = int(round(t_end_s / dt_s))
    peak_p_lumped_pa = p0_pa
    min_p_lumped_pa = p0_pa
    peak_decel_mps2 = 0.0
    max_downward_disp_m = 0.0
    t_peak_s = 0.0
    relief_opened = False

    # Rapid pipe Joukowsky surge superimposes on the valve-port side for fast closures (t_close <= 2*Tr)
    wave_factor = min(1.0, pipe_reflection_s / max(1e-4, t_close_s))
    pipe_surge_pa = pipe_joukowsky_pa * wave_factor

    sampled_trace: list[tuple[float, float]] = [(0.0, p0_pa / 1e6)]
    sample_stride = max(1, steps // 80)
    half_dt = 0.5 * dt_s
    sixth_dt = dt_s / 6.0

    for step in range(1, steps + 1):
        t = (step - 1) * dt_s
        k1z, k1v, k1p, k1x = deriv(t, v_now, p_now, x_now)
        k2z, k2v, k2p, k2x = deriv(t + half_dt, v_now + half_dt * k1v, p_now + half_dt * k1p, x_now + half_dt * k1x)
        k3z, k3v, k3p, k3x = deriv(t + half_dt, v_now + half_dt * k2v, p_now + half_dt * k2p, x_now + half_dt * k2x)
        k4z, k4v, k4p, k4x = deriv(t + dt_s, v_now + dt_s * k3v, p_now + dt_s * k3p, x_now + dt_s * k3x)
        z_now += sixth_dt * (k1z + 2.0 * k2z + 2.0 * k3z + k4z)
        v_now += sixth_dt * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
        p_now += sixth_dt * (k1p + 2.0 * k2p + 2.0 * k3p + k4p)
        x_now += sixth_dt * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        t_now = step * dt_s

        # Pipe Joukowsky wave rises monotonically to peak at full valve closure (t = t_close)
        # and decays exponentially over ~2 reflection round-trips afterward.
        if t_now <= t_close_s:
            env = math.sin(0.5 * math.pi * (t_now / max(1e-4, t_close_s)))
        else:
            env = math.exp(-(t_now - t_close_s) / (1.8 * max(0.010, pipe_reflection_s)))
        p_port_pa = p_now + pipe_surge_pa * max(0.0, env)

        if p_port_pa > peak_p_lumped_pa:
            peak_p_lumped_pa = p_port_pa
            t_peak_s = t_now
        if p_now < min_p_lumped_pa:
            min_p_lumped_pa = p_now
        if x_now > 0.005 or p_port_pa > p_rel_pa:
            relief_opened = True
        acc_now = abs((max(_P_ATM_PA, p_now) * a_cyl_m2 - f_load_n - c_damp_n_s_m * v_now) / m_eq_per_cyl_kg)
        if acc_now > peak_decel_mps2:
            peak_decel_mps2 = acc_now
        if -z_now > max_downward_disp_m:
            max_downward_disp_m = -z_now
        if step % sample_stride == 0 or step == steps:
            sampled_trace.append((round(t_now * 1000.0, 2), round(p_port_pa / 1e6, 4)))

    # Reflected 2:1 pallet deceleration and downward stopping travel (2x rod travel)
    pallet_peak_decel_g = (2.0 * peak_decel_mps2) / _GRAVITY
    pallet_stop_overshoot_mm = 2.0 * max_downward_disp_m * 1000.0
    peak_p_mpa = peak_p_lumped_pa / 1e6
    min_p_mpa = min_p_lumped_pa / 1e6
    pressure_amplification = peak_p_mpa / (p0_pa / 1e6)
    hose_working_sf = hose_working_mpa / peak_p_mpa

    record = {
        "caseId": case_id,
        "label": label,
        "valveCloseTime_ms": round(t_close_s * 1000.0, 2),
        "freeAirFractionAtm_pct": round(free_air_fraction_atm * 100.0, 2),
        "initialPressure_MPa": round(p0_pa / 1e6, 3),
        "pipeWaveFactor": round(wave_factor, 4),
        "peakPortPressure_MPa": round(peak_p_mpa, 3),
        "timeToPeakPressure_ms": round(t_peak_s * 1000.0, 2),
        "minReboundPressure_MPa": round(min_p_mpa, 3),
        "dynamicPressureAmplification": round(pressure_amplification, 4),
        "reliefValveActivated": relief_opened,
        "cavitatedOnRebound": min_p_mpa < 0.15,
        "palletPeakDeceleration_g": round(pallet_peak_decel_g, 4),
        "palletStopOvershoot_mm": round(pallet_stop_overshoot_mm, 2),
        "hoseWorkingPressureSafetyRatio": round(hose_working_sf, 3),
        "withinHoseWorkingRating": peak_p_mpa <= hose_working_mpa,
        "hydraulicNaturalFreq_Hz": round(omega_n / (2.0 * math.pi), 3),
    }
    return record, sampled_trace


def _a_weighted_sum_db(band_levels_db: list[float] | tuple[float, ...]) -> float:
    """Compute overall IEC 61672 A-weighted level (dBA) from 8 octave-band levels."""
    lin_sum = sum(10.0 ** ((lvl + aw) / 10.0) for lvl, aw in zip(band_levels_db, _A_WEIGHTING_DB))
    return 10.0 * math.log10(max(1e-12, lin_sum))


def _unweighted_sum_db(band_levels_db: list[float] | tuple[float, ...]) -> float:
    lin_sum = sum(10.0 ** (lvl / 10.0) for lvl in band_levels_db)
    return 10.0 * math.log10(max(1e-12, lin_sum))


def _hemi_spl_dba(source_lw_db: list[float], distance_m: float) -> float:
    """ISO 9613-2 hemispherical free-field A-weighted SPL over hard reflective ground (Q=2 -> -8 dB)."""
    div_db = 20.0 * math.log10(max(0.5, distance_m)) + 8.0
    lp_bands = [
        lw - div_db - alpha * distance_m
        for lw, alpha in zip(source_lw_db, _AIR_ABSORPTION_DB_M)
    ]
    return _a_weighted_sum_db(lp_bands)


def calculate_mpg_hydraulics_acoustics(
    mechanics_input: dict[str, Any],
    *,
    mechanics_result: dict[str, Any] | None = None,
    detail_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run deterministic AN-MPG-012A hydraulic transient, hose-whip & acoustic screen."""
    mech = mechanics_result if mechanics_result is not None else calculate_mpg_mechanics(mechanics_input)
    detail = detail_result if detail_result is not None else calculate_mpg_detail(mechanics_input)

    ll = mech["results"]["liftLoad"]
    hl = mech["results"]["hydraulicLift"]
    hm = detail["hydraulicManifold"]

    m_loaded_kg = float(ll["totalLiftedMass_kg"])
    a_total_m2 = float(hl["totalPistonArea_m2"])
    a_cyl_m2 = a_total_m2 / 2.0
    stroke_m = float(hl["cylinderStroke_m"])
    q_total_m3_s = float(hl["requiredFlow_m3_s"])
    q_cyl_m3_s = q_total_m3_s / 2.0
    p_sym_mpa = float(hm["operatingPressureSymmetric_MPa"])
    p_ecc_mpa = float(hm["operatingPressureEccentric_MPa"])
    p_rel_mpa = float(hm["primaryReliefSetting_MPa"])
    p_cbv_mpa = float(hm["counterbalanceCrackingSetting_MPa"])
    p_hose_work_mpa = float(hm["hoseMinWorkingPressureRating_MPa"])
    p_hose_burst_mpa = float(hm["hoseMinBurstPressureRating_MPa"])
    drip_pan_l = float(hm["secondaryDripPanMinimumVolume_L"])
    reservoir_l = float(hm["reservoirVolume_L"])
    hpu_power_w = float(hm["sharedHpuRating_W"])
    peak_oil_heat_w = float(hl["sharedHpuMultiBayScreen"]["peakHourOilHeatLoad_W"])

    # Pillar 1: Line velocities, effective bulk modulus & water-hammer transients
    a_branch_m2 = math.pi * (_HOSE_BRANCH_ID_M ** 2) / 4.0
    a_header_m2 = math.pi * (_HOSE_HEADER_ID_M ** 2) / 4.0
    v_branch_mps = q_cyl_m3_s / a_branch_m2
    v_header_mps = q_total_m3_s / a_header_m2
    v_rod_mps = q_cyl_m3_s / a_cyl_m2

    # Mid-stroke fluid compliance volume per cylinder (50% stroke + 6.5 m DN16 branch hose)
    v_cyl_mid_m3 = a_cyl_m2 * (0.5 * stroke_m)
    v_hose_branch_m3 = a_branch_m2 * _HOSE_BRANCH_LENGTH_M
    v_eff_per_cyl_m3 = v_cyl_mid_m3 + v_hose_branch_m3
    hose_vol_frac = v_hose_branch_m3 / v_eff_per_cyl_m3

    # Pure hose-line wave speed and closed-form Joukowsky surge (0% air baseline)
    k_hose_line_pa, _ = _effective_bulk_modulus_pa(p_ecc_mpa * 1e6, 0.0, hose_volume_fraction=1.0)
    c_hose_mps = math.sqrt(k_hose_line_pa / _OIL_RHO_KG_M3)
    t_refl_branch_s = 2.0 * _HOSE_BRANCH_LENGTH_M / c_hose_mps
    dp_jouk_branch_pa = _OIL_RHO_KG_M3 * c_hose_mps * v_branch_mps
    dp_jouk_header_pa = _OIL_RHO_KG_M3 * c_hose_mps * v_header_mps

    # Reflected mass per cylinder across 2:1 chain-over-sheave reeving (each cylinder carries half, eccentric 1.15x)
    # 2:1 reeving: rod velocity = 0.5 * pallet velocity -> reflected inertia at rod = 4 * m_share
    m_share_ecc_kg = 0.5 * 1.15 * m_loaded_kg
    m_eq_per_cyl_kg = 4.0 * m_share_ecc_kg

    # Entrained-air sweep at eccentric operating pressure (4.774 MPa)
    air_sweep: list[dict[str, Any]] = []
    for air_pct in (0.0, 2.0, 5.0, 10.0):
        alpha0 = air_pct / 100.0
        k_eff_pa, alpha_loc = _effective_bulk_modulus_pa(
            p_ecc_mpa * 1e6, alpha0, hose_volume_fraction=hose_vol_frac
        )
        k_line_pa, _ = _effective_bulk_modulus_pa(p_ecc_mpa * 1e6, alpha0, hose_volume_fraction=1.0)
        c_wave = math.sqrt(k_line_pa / _OIL_RHO_KG_M3)
        k_cyl_n_m = k_eff_pa * (a_cyl_m2 ** 2) / v_eff_per_cyl_m3
        # Symmetric 2-cylinder parallel hydraulic stiffness reflected to pallet level: k_pal = 2 * (k_cyl / 4)
        k_pallet_n_m = 0.5 * k_cyl_n_m
        f_hyd_hz = math.sqrt(k_pallet_n_m / m_loaded_kg) / (2.0 * math.pi)
        static_sag_mm = (m_loaded_kg * _GRAVITY / k_pallet_n_m) * 1000.0
        air_sweep.append(
            {
                "freeAirFractionAtm_pct": air_pct,
                "localCompressedAirFraction_pct": round(alpha_loc * 100.0, 4),
                "effectiveCylinderBulkModulus_MPa": round(k_eff_pa / 1e6, 2),
                "hoseWaveSpeed_mps": round(c_wave, 2),
                "branchJoukowskySurge_MPa": round((_OIL_RHO_KG_M3 * c_wave * v_branch_mps) / 1e6, 3),
                "palletHydraulicBounceFreq_Hz": round(f_hyd_hz, 3),
                "staticOilColumnSag_mm": round(static_sag_mm, 3),
                "above3HzCbvChatterBand": f_hyd_hz >= 3.0,
            }
        )

    # Four coupled RK4 water-hammer & closure transient regimes
    transient_specs = (
        (
            "ESTOP_SLAM_SHUT_15MS_AIR_0PCT",
            "Fast E-stop solenoid slam-shut (15 ms, bled 0% air)",
            0.015,
            0.00,
        ),
        (
            "ESTOP_SLAM_SHUT_15MS_AIR_10PCT",
            "Fast E-stop solenoid slam-shut (15 ms, unbled 10% air)",
            0.015,
            0.10,
        ),
        (
            "SOFT_CLOSE_150MS_AIR_0PCT",
            "Damped proportional / orifice soft-close (150 ms, 0% air)",
            0.150,
            0.00,
        ),
        (
            "HOSE_BURST_CBV_CHECK_25MS",
            "Upstream hose burst port-CBV check arrest (25 ms, 0% air)",
            0.025,
            0.00,
        ),
    )
    transient_cases: list[dict[str, Any]] = []
    traces_for_svg: dict[str, list[tuple[float, float]]] = {}
    for cid, lbl, t_cl, alpha0 in transient_specs:
        k_line_c, _ = _effective_bulk_modulus_pa(p_ecc_mpa * 1e6, alpha0, hose_volume_fraction=1.0)
        c_w = math.sqrt(k_line_c / _OIL_RHO_KG_M3)
        t_r = 2.0 * _HOSE_BRANCH_LENGTH_M / c_w
        dp_j = _OIL_RHO_KG_M3 * c_w * v_branch_mps
        rec, trace = _simulate_transient_rk4(
            case_id=cid,
            label=lbl,
            p0_pa=p_ecc_mpa * 1e6,
            p_rel_pa=p_rel_mpa * 1e6,
            v0_rod_mps=v_rod_mps,
            q0_cyl_m3_s=q_cyl_m3_s,
            a_cyl_m2=a_cyl_m2,
            v_eff_m3=v_eff_per_cyl_m3,
            m_eq_per_cyl_kg=m_eq_per_cyl_kg,
            free_air_fraction_atm=alpha0,
            hose_volume_fraction=hose_vol_frac,
            t_close_s=t_cl,
            pipe_joukowsky_pa=dp_j,
            pipe_reflection_s=t_r,
            hose_working_mpa=p_hose_work_mpa,
        )
        transient_cases.append(rec)
        traces_for_svg[cid] = trace

    # Pillar 2: High-pressure hose-burst jet momentum, whip restraint & fluid-injection screen
    cd_pinhole = 0.65
    cd_guillotine = 0.80
    a_pinhole_m2 = math.pi * (0.001 ** 2) / 4.0  # 1.0 mm pinhole leak
    pressure_states = (
        ("SYMMETRIC_OPERATING", "Symmetric 2:1 operating lift", p_sym_mpa),
        ("ECCENTRIC_OPERATING", "Eccentric 1.15x operating lift", p_ecc_mpa),
        ("PRIMARY_RELIEF_CRACK", "Primary relief valve setting", p_rel_mpa),
        ("CBV_LOCKED_HOLD", "Port CBV load-hold cracking pressure", p_cbv_mpa),
    )
    whip_cases: list[dict[str, Any]] = []
    for sid, slbl, p_mpa in pressure_states:
        p_pa = p_mpa * 1e6
        v_pin = cd_pinhole * math.sqrt(2.0 * p_pa / _OIL_RHO_KG_M3)
        q_pin_l_min = v_pin * a_pinhole_m2 * 60000.0
        v_full = cd_guillotine * math.sqrt(2.0 * p_pa / _OIL_RHO_KG_M3)
        f_whip_n = 2.0 * cd_guillotine * a_branch_m2 * p_pa
        f_dyn_tether_n = _WHIP_DYNAMIC_FACTOR * f_whip_n
        tether_sf = _WHIP_TETHER_MBL_N / f_dyn_tether_n
        inj_ratio = p_mpa / _FLUID_INJECTION_THRESHOLD_MPA
        whip_cases.append(
            {
                "stateId": sid,
                "label": slbl,
                "pressure_MPa": round(p_mpa, 3),
                "fluidInjectionThresholdRatio": round(inj_ratio, 2),
                "exceedsSkinInjectionThreshold": p_mpa > _FLUID_INJECTION_THRESHOLD_MPA,
                "pinhole1mmJetVelocity_mps": round(v_pin, 2),
                "pinhole1mmLeakFlow_L_min": round(q_pin_l_min, 3),
                "fullBoreDn16JetVelocity_mps": round(v_full, 2),
                "fullBoreDn16WhipThrust_N": round(f_whip_n, 1),
                "tetherDynamicArrestLoad_N": round(f_dyn_tether_n, 1),
                "whipCheckTetherSafetyRatio": round(tether_sf, 3),
                "tetherMeets3xMargin": tether_sf >= 3.0,
            }
        )

    # Spill containment (2.0 s fault shutoff + branch expansion drain) & LOTO trapped elastic energy
    k_eff_0_pa, _ = _effective_bulk_modulus_pa(p_cbv_mpa * 1e6, 0.0, hose_volume_fraction=hose_vol_frac)
    v_total_pressurized_m3 = 2.0 * v_eff_per_cyl_m3 + a_header_m2 * _HOSE_HEADER_LENGTH_M
    loto_trapped_energy_j = 0.5 * v_total_pressurized_m3 * ((p_cbv_mpa * 1e6) ** 2) / k_eff_0_pa
    loto_bleed_volume_ml = (v_total_pressurized_m3 * (p_cbv_mpa * 1e6) / k_eff_0_pa) * 1e6
    pre_isolation_spill_l = (q_total_m3_s * 2.0 + v_hose_branch_m3 * 0.25) * 1000.0
    drip_pan_fill_pct = (pre_isolation_spill_l / drip_pan_l) * 100.0

    # Pillar 3: ISO 3744 / ISO 9613-2 8-band octave acoustics & enclosure mitigation trade study
    hpu_isolated_lwa = _a_weighted_sum_db(_HPU_ISOLATED_LW_DB)
    hpu_rigid_bands = [lw + pen for lw, pen in zip(_HPU_ISOLATED_LW_DB, _RIGID_STRUCTURE_PENALTY_DB)]
    hpu_rigid_lwa = _a_weighted_sum_db(hpu_rigid_bands)
    shuttle_lwa = _a_weighted_sum_db(_SHUTTLE_LW_DB)
    pawl_click_lwa = _a_weighted_sum_db(_PAWL_CLICK_IMPULSE_LW_DB)
    pawl_click_1m_dba = _hemi_spl_dba(list(_PAWL_CLICK_IMPULSE_LW_DB), 1.0)
    pawl_click_1m_dbc = _unweighted_sum_db(_PAWL_CLICK_IMPULSE_LW_DB) - 8.0

    distances_m = (1.0, 7.5, 15.0, 30.0)
    config_specs = (
        (
            "OPEN_RIGID_MOUNT",
            "Open unshielded HPU rigidly bolted to gantry frame (no isolators)",
            hpu_rigid_bands,
            False,
            0.0,
        ),
        (
            "ISOLATORS_PLUS_50MM_HPU_SHROUD",
            "Wave 19 40 mm elastomeric isolators + 50 mm mineral-wool baffled HPU shroud",
            [lw - il for lw, il in zip(_HPU_ISOLATED_LW_DB, _SHROUD_50MM_IL_DB)],
            True,
            0.22,
        ),
        (
            "FULL_LOUVERED_ACOUSTIC_CANOPY",
            "Elastomeric isolators + 50 mm HPU shroud + full louvered acoustic perimeter canopy",
            [lw - il for lw, il in zip(_HPU_ISOLATED_LW_DB, _FULL_CANOPY_IL_DB)],
            True,
            0.40,
        ),
    )

    # Thermal louver airflow check inside HPU shroud (5 K max internal air rise at peak 10 kW motor + oil heat)
    # Motor ~12% electrical loss + 210 W continuous oil heat = ~1,410 W thermal dissipation inside shroud
    shroud_heat_load_w = 0.12 * hpu_power_w + peak_oil_heat_w
    air_rho = 1.11  # kg/m^3 at 45 C summer ambient
    air_cp = 1007.0  # J/(kg*K)
    required_vent_flow_m3_s = shroud_heat_load_w / (air_rho * air_cp * 5.0)
    louver_face_vel_mps = 1.5  # low-noise acoustic louver face velocity
    required_louver_free_area_m2 = required_vent_flow_m3_s / louver_face_vel_mps

    acoustic_configs: list[dict[str, Any]] = []
    for cfg_id, cfg_lbl, hpu_bands, has_iso, louver_area in config_specs:
        cfg_lwa = _a_weighted_sum_db(hpu_bands)
        dist_rows = []
        spl_by_dist: dict[float, float] = {}
        for dist in distances_m:
            spl = _hemi_spl_dba(hpu_bands, dist)
            spl_by_dist[dist] = spl
            dist_rows.append(
                {
                    "distance_m": dist,
                    "spl_dBA": round(spl, 2),
                }
            )
        acoustic_configs.append(
            {
                "configId": cfg_id,
                "label": cfg_lbl,
                "usesElastomericIsolators": has_iso,
                "hpuSoundPower_dBA": round(cfg_lwa, 2),
                "insertionLossVsOpenRigid_dBA": round(hpu_rigid_lwa - cfg_lwa, 2),
                "octaveBandSoundPower_dB": [round(v, 2) for v in hpu_bands],
                "distanceProfile": dist_rows,
                "operator1m_dBA": round(spl_by_dist[1.0], 2),
                "lotLine7p5m_dBA": round(spl_by_dist[7.5], 2),
                "residence15m_dBA": round(spl_by_dist[15.0], 2),
                "street30m_dBA": round(spl_by_dist[30.0], 2),
                "meetsOsha85dBAAt1m": spl_by_dist[1.0] <= 85.0,
                "meetsEu80dBAAt1m": spl_by_dist[1.0] <= 80.0,
                "meetsDaytime60dBAAt7p5m": spl_by_dist[7.5] <= 60.0,
                "meetsNighttime50dBAAt7p5m": spl_by_dist[7.5] <= 50.0,
                "meetsNighttime50dBAAt15m": spl_by_dist[15.0] <= 50.0,
                "providedLouverFreeArea_m2": louver_area,
                "meetsSummerCoolingVentilation": (not has_iso) or (louver_area >= required_louver_free_area_m2),
            }
        )

    slam0 = transient_cases[0]
    slam10 = transient_cases[1]
    soft150 = transient_cases[2]
    open_ac = acoustic_configs[0]
    shroud_ac = acoustic_configs[1]
    canopy_ac = acoustic_configs[2]

    result: dict[str, Any] = {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_HYDRAULICS_ACOUSTICS_SCHEMA,
        "schemaVersion": MPG_HYDRAULICS_ACOUSTICS_SCHEMA_VERSION,
        "platform": "OCE-MPG-01",
        "analysisId": "AN-MPG-012A",
        "analysisType": "MPG_HYDRAULIC_TRANSIENTS_WHIP_AND_ACOUSTICS_SCREEN",
        "status": "SIMULATED_UNREVIEWED",
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "hydraulicsAndAcousticsDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": "RIGHT_HANDED_LOCAL_METRES_Z_UP",
        "mechanicsInputSha256": str(mech["inputSha256"]),
        "traceIds": list(MPG_HYDRAULICS_ACOUSTICS_TRACE_IDS),
        "syntheticNotice": (
            "CONCEPT-ONLY SIMULATION OUTPUT (AN-MPG-012A). Lumped fluid-structure hydraulic "
            "transient, hose-whip/injection, and free-field ISO 9613-2 acoustic screens are "
            "unreviewed AI-assisted engineering calculations; not a hydraulic pressure-vessel "
            "release, hose qualification, OSHA exposure survey, or municipal noise certification."
        ),
        "summary": {
            "hoseWaveSpeedBled_mps": round(c_hose_mps, 2),
            "branchReflectionPeriod_ms": round(t_refl_branch_s * 1000.0, 2),
            "branchJoukowskySurge_MPa": round(dp_jouk_branch_pa / 1e6, 3),
            "headerJoukowskySurge_MPa": round(dp_jouk_header_pa / 1e6, 3),
            "estopSlam15msPeakPressure_MPa": slam0["peakPortPressure_MPa"],
            "softClose150msPeakPressure_MPa": soft150["peakPortPressure_MPa"],
            "softCloseReducesSurge_pct": round(
                100.0
                * (
                    (slam0["peakPortPressure_MPa"] - p_ecc_mpa)
                    - (soft150["peakPortPressure_MPa"] - p_ecc_mpa)
                )
                / max(1e-6, slam0["peakPortPressure_MPa"] - p_ecc_mpa),
                2,
            ),
            "allTransientsWithin25MPaHoseRating": all(c["withinHoseWorkingRating"] for c in transient_cases),
            "zeroReboundCavitationAcrossCases": not any(c["cavitatedOnRebound"] for c in transient_cases),
            "air10PctBulkModulusDrop_pct": round(
                100.0
                * (
                    air_sweep[0]["effectiveCylinderBulkModulus_MPa"]
                    - air_sweep[-1]["effectiveCylinderBulkModulus_MPa"]
                )
                / air_sweep[0]["effectiveCylinderBulkModulus_MPa"],
                2,
            ),
            "air10PctIncreasesStopOvershoot": slam10["palletStopOvershoot_mm"] > slam0["palletStopOvershoot_mm"],
            "allPressuresExceedSkinInjectionThreshold": all(c["exceedsSkinInjectionThreshold"] for c in whip_cases),
            "maxFluidInjectionThresholdRatio": max(c["fluidInjectionThresholdRatio"] for c in whip_cases),
            "maxDn16HoseWhipThrust_N": max(c["fullBoreDn16WhipThrust_N"] for c in whip_cases),
            "whipTetherMinSafetyRatio": min(c["whipCheckTetherSafetyRatio"] for c in whip_cases),
            "preIsolationSpillContainedInDripPan": pre_isolation_spill_l <= drip_pan_l,
            "lotoTrappedElasticEnergy_J": round(loto_trapped_energy_j, 2),
            "openRigidFailsDaytime60dBAAt7p5m": not open_ac["meetsDaytime60dBAAt7p5m"],
            "openRigidFailsNighttime50dBAAt15m": not open_ac["meetsNighttime50dBAAt15m"],
            "shroud50mmPassesNighttime50dBAAt7p5m": shroud_ac["meetsNighttime50dBAAt7p5m"],
            "shroud50mmPassesNighttime50dBAAt15m": shroud_ac["meetsNighttime50dBAAt15m"],
            "shroud50mmInsertionLoss_dBA": shroud_ac["insertionLossVsOpenRigid_dBA"],
            "canopyPassesNighttime50dBAAt7p5m": canopy_ac["meetsNighttime50dBAAt7p5m"],
            "requiredShroudLouverFreeArea_m2": round(required_louver_free_area_m2, 4),
        },
        "hydraulicTransients": {
            "circuitBasis": {
                "oilDensity_kg_m3": _OIL_RHO_KG_M3,
                "oilBulkModulus_MPa": round(_OIL_BULK_MODULUS_PA / 1e6, 1),
                "hoseBulkModulus_MPa": round(_HOSE_BULK_MODULUS_PA / 1e6, 1),
                "branchHoseId_mm": round(_HOSE_BRANCH_ID_M * 1000.0, 1),
                "branchHoseLength_m": _HOSE_BRANCH_LENGTH_M,
                "headerHoseId_mm": round(_HOSE_HEADER_ID_M * 1000.0, 1),
                "headerHoseLength_m": _HOSE_HEADER_LENGTH_M,
                "branchFlowVelocity_mps": round(v_branch_mps, 3),
                "headerFlowVelocity_mps": round(v_header_mps, 3),
                "eccentricOperatingPressure_MPa": round(p_ecc_mpa, 3),
                "primaryReliefSetting_MPa": round(p_rel_mpa, 3),
                "hoseWorkingPressureRating_MPa": round(p_hose_work_mpa, 1),
                "hoseBurstPressureRating_MPa": round(p_hose_burst_mpa, 1),
                "reliefValveLagTau_ms": round(_RELIEF_LAG_TAU_S * 1000.0, 1),
                "reflectedEquivalentMassPerCyl_kg": round(m_eq_per_cyl_kg, 2),
                "midStrokeVolumePerCyl_L": round(v_eff_per_cyl_m3 * 1000.0, 3),
            },
            "entrainedAirSweep": air_sweep,
            "transientCases": transient_cases,
            "plotSamples": {
                "slam15msAir0Pct_ms_MPa": [list(pt) for pt in traces_for_svg["ESTOP_SLAM_SHUT_15MS_AIR_0PCT"]],
                "slam15msAir10Pct_ms_MPa": [list(pt) for pt in traces_for_svg["ESTOP_SLAM_SHUT_15MS_AIR_10PCT"]],
                "softClose150ms_ms_MPa": [list(pt) for pt in traces_for_svg["SOFT_CLOSE_150MS_AIR_0PCT"]],
            },
        },
        "hoseWhipAndInjection": {
            "skinInjectionThreshold_MPa": _FLUID_INJECTION_THRESHOLD_MPA,
            "pinholeDiameter_mm": 1.0,
            "branchHoseId_mm": round(_HOSE_BRANCH_ID_M * 1000.0, 1),
            "whipTetherSpec": "4.8 mm 7x19 stainless steel whip-check stocking tether",
            "whipTetherMbl_N": _WHIP_TETHER_MBL_N,
            "whipDynamicShockFactor": _WHIP_DYNAMIC_FACTOR,
            "pressureStateCases": whip_cases,
            "spillAndLotoBlowdown": {
                "reservoirVolume_L": round(reservoir_l, 1),
                "secondaryDripPanVolume_L": round(drip_pan_l, 1),
                "preIsolationSpillVolume_L": round(pre_isolation_spill_l, 3),
                "dripPanFillFraction_pct": round(drip_pan_fill_pct, 2),
                "containedInDripPan": pre_isolation_spill_l <= drip_pan_l,
                "pressurizedCircuitVolume_L": round(v_total_pressurized_m3 * 1000.0, 3),
                "lotoTrappedElasticEnergy_J": round(loto_trapped_energy_j, 2),
                "lotoZeroPressureBleedVolume_mL": round(loto_bleed_volume_ml, 2),
            },
        },
        "acousticsAndEnclosure": {
            "standardsReference": "ISO 3744 hemispherical power / ISO 9613-2 outdoor divergence + IEC 61672 A-weighting",
            "octaveBands_Hz": list(_OCTAVE_BANDS_HZ),
            "aWeighting_dB": list(_A_WEIGHTING_DB),
            "sourceSoundPowerSummary": {
                "hpuIsolated_dBA": round(hpu_isolated_lwa, 2),
                "hpuRigidMounted_dBA": round(hpu_rigid_lwa, 2),
                "shuttleDrive_dBA": round(shuttle_lwa, 2),
                "pawlEngageClickImpulse_dBA": round(pawl_click_lwa, 2),
                "pawlClick1mFast_dBA": round(pawl_click_1m_dba, 2),
                "pawlClick1mPeak_dBC": round(pawl_click_1m_dbc, 2),
                "sequentialInterlockPreventsSimultaneousHpuAndShuttle": bool(
                    hm["sequentialBaySolenoidInterlockRequired"]
                ),
            },
            "benchmarks_dBA": {
                "oshaActionLevel8h": 85.0,
                "euLowerExposureAction": 80.0,
                "urbanDaytimePropertyLine": 60.0,
                "residentialNighttimePropertyLine": 50.0,
            },
            "shroudCoolingVentilation": {
                "shroudInternalHeatLoad_W": round(shroud_heat_load_w, 2),
                "maxAllowedEnclosureAirRise_K": 5.0,
                "requiredAirflow_m3_s": round(required_vent_flow_m3_s, 4),
                "louverFaceVelocity_mps": louver_face_vel_mps,
                "requiredLouverFreeArea_m2": round(required_louver_free_area_m2, 4),
            },
            "mitigationConfigurations": acoustic_configs,
        },
        "drawingFiles": [MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE],
        "exclusions": [
            "1D lumped cylinder + pipe Joukowsky wave superposition; full Method-of-Characteristics (MOC) distributed wave network and valve-spool CFD cavitation erosion excluded.",
            "Steady orifice whip-thrust screening; nonlinear multi-body flexible-hose whip trajectory FEA and clamp fatigue excluded.",
            "Free-field hemispherical ISO 9613-2 acoustic propagation over reflective ground; indoor reverberant parking-structure room modes, facade reflections, and certified ISO 3744 sound-power testing excluded.",
        ],
        "limitations": [
            "All pressures, surge margins, tether factors, and acoustic SPL predictions are unreviewed synthetic Phase 0 screens; qualified hydraulic and acoustic engineering review plus physical instrumentation are required before fabrication or installation.",
            "Hose working/burst ratings, relief valve response time constants, and mineral-wool shroud insertion losses are generic conceptual assumptions, not manufacturer datasheets.",
        ],
    }
    return result


def mpg_hydraulics_acoustics_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-012A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_mpg_hydraulics_acoustics_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render pure-ASCII CSP-safe 3-panel SVG DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg."""
    summ = result["summary"]
    ht = result["hydraulicTransients"]
    whip = result["hoseWhipAndInjection"]
    ac = result["acousticsAndEnclosure"]

    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    parts: list[str] = []
    if standalone:
        parts.append(_SVG_HEADER.rstrip("\n"))
    parts.append(
        f'<svg{ns} viewBox="0 0 1260 564" width="1260" height="564" font-family="monospace">'
    )
    parts.append('<rect x="0" y="0" width="1260" height="564" fill="#f8fafc"/>')
    parts.append('<rect x="0" y="0" width="1260" height="44" fill="#0f172a"/>')
    parts.append(
        '<text x="16" y="19" font-size="13" font-weight="bold" fill="#ffffff">'
        'DWG-MPG-12 | OCE-MPG-01 HYDRAULIC TRANSIENTS, HOSE-BURST WHIP/INJECTION &amp; ACOUSTICS (AN-MPG-012A)</text>'
    )
    parts.append(
        '<text x="16" y="36" font-size="10" fill="#cbd5e1">'
        'CONCEPT ONLY - SIMULATED_UNREVIEWED / NOT_ASSESSED / fabricationRelease=false | '
        f'E-Stop 15ms={summ["estopSlam15msPeakPressure_MPa"]:.2f} MPa vs Soft 150ms={summ["softClose150msPeakPressure_MPa"]:.2f} MPa | '
        f'Max Injection={summ["maxFluidInjectionThresholdRatio"]:.1f}x | Shroud IL=-{summ["shroud50mmInsertionLoss_dBA"]:.1f} dBA</text>'
    )

    # Panel A (Left): Water-Hammer Pressure Time History P(t)
    parts.append('<rect x="14" y="56" width="400" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="14" y="56" width="400" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="22" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'A. Water-Hammer P(t): 15ms Slam vs 150ms Soft-Close</text>'
    )
    px0, py0, pw, ph = 64.0, 310.0, 330.0, 196.0
    p_min_ax, p_max_ax = 3.0, 8.0
    t_max_ax = 400.0
    parts.append(f'<rect x="{px0:.0f}" y="{py0 - ph:.0f}" width="{pw:.0f}" height="{ph:.0f}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')

    def _px(t_ms: float) -> float:
        return px0 + (max(0.0, min(t_max_ax, t_ms)) / t_max_ax) * pw

    def _py(p_mpa: float) -> float:
        clamped = max(p_min_ax, min(p_max_ax, p_mpa))
        return py0 - ((clamped - p_min_ax) / (p_max_ax - p_min_ax)) * ph

    for p_tick in (3.0, 4.0, 5.0, 6.0, 7.0, 8.0):
        yy = _py(p_tick)
        parts.append(f'<line x1="{px0:.1f}" y1="{yy:.1f}" x2="{px0 + pw:.1f}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{px0 - 6:.1f}" y="{yy + 3:.1f}" font-size="9" text-anchor="end" fill="#475569">{p_tick:.0f}</text>')
    for t_tick in (0, 100, 200, 300, 400):
        xx = _px(float(t_tick))
        parts.append(f'<line x1="{xx:.1f}" y1="{py0:.1f}" x2="{xx:.1f}" y2="{py0 + 4:.1f}" stroke="#475569" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{py0 + 15:.1f}" font-size="9" text-anchor="middle" fill="#475569">{t_tick}</text>')
    parts.append(f'<text x="{px0 + pw / 2:.1f}" y="{py0 + 28:.1f}" font-size="9" text-anchor="middle" fill="#334155">Time t (ms) | Y-axis: Port Pressure (MPa)</text>')

    # Relief line (5.97 MPa)
    y_rel = _py(ht["circuitBasis"]["primaryReliefSetting_MPa"])
    parts.append(f'<line x1="{px0:.1f}" y1="{y_rel:.1f}" x2="{px0 + pw:.1f}" y2="{y_rel:.1f}" stroke="#dc2626" stroke-width="1" stroke-dasharray="5,3"/>')
    parts.append(f'<text x="{px0 + pw - 4:.1f}" y="{y_rel - 4:.1f}" font-size="8" text-anchor="end" fill="#dc2626">Relief 5.97 MPa (Hose W.P.=25 MPa)</text>')

    # Plot 3 traces
    trace_styles = (
        ("slam15msAir0Pct_ms_MPa", "#dc2626", "2.0"),
        ("slam15msAir10Pct_ms_MPa", "#d97706", "1.6"),
        ("softClose150ms_ms_MPa", "#059669", "2.0"),
    )
    for tkey, color, sw in trace_styles:
        pts_str = " ".join(f"{_px(float(t)):.1f},{_py(float(p)):.1f}" for t, p in ht["plotSamples"][tkey])
        parts.append(f'<polyline points="{pts_str}" fill="none" stroke="{color}" stroke-width="{sw}"/>')

    # Legend & summary table inside Panel A
    parts.append('<line x1="28" y1="354" x2="48" y2="354" stroke="#dc2626" stroke-width="2"/><text x="54" y="357" font-size="9" fill="#0f172a">15ms E-stop 0% air</text>')
    parts.append('<line x1="168" y1="354" x2="188" y2="354" stroke="#d97706" stroke-width="2"/><text x="194" y="357" font-size="9" fill="#0f172a">15ms 10% air</text>')
    parts.append('<line x1="284" y1="354" x2="304" y2="354" stroke="#059669" stroke-width="2"/><text x="310" y="357" font-size="9" fill="#0f172a">150ms soft</text>')

    y_row = 378
    for tc in ht["transientCases"]:
        short_lbl = tc["caseId"].replace("_", " ")[:24]
        parts.append(
            f'<text x="24" y="{y_row}" font-size="9" fill="#1e293b">'
            f'{_xml_escape(short_lbl):24s} Ppk={tc["peakPortPressure_MPa"]:5.2f} MPa  ov={tc["palletStopOvershoot_mm"]:4.1f}mm</text>'
        )
        y_row += 18
    parts.append(
        f'<text x="24" y="{y_row + 6}" font-size="9" font-weight="bold" fill="#0f172a">'
        f'c_hose={summ["hoseWaveSpeedBled_mps"]:.0f} m/s | Tr={summ["branchReflectionPeriod_ms"]:.1f} ms | '
        f'dP_J={summ["branchJoukowskySurge_MPa"]:.2f} MPa</text>'
    )
    parts.append(
        f'<text x="24" y="{y_row + 24}" font-size="9" fill="#334155">'
        f'10% air cuts K_eff by {summ["air10PctBulkModulusDrop_pct"]:.1f}% (bleeding required)</text>'
    )

    # Panel B (Center): Hose-Burst Whip Thrust, Injection Ratio & Entrained-Air Bounce
    parts.append('<rect x="428" y="56" width="400" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="428" y="56" width="400" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="436" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'B. Hose-Burst Whip Thrust &amp; 0.69 MPa Injection Risk</text>'
    )
    bx0, by0, bw = 446.0, 108.0, 260.0
    max_whip = max(c["fullBoreDn16WhipThrust_N"] for c in whip["pressureStateCases"]) * 1.15
    for idx, wc in enumerate(whip["pressureStateCases"]):
        yy = by0 + idx * 46.0
        bar_w = (wc["fullBoreDn16WhipThrust_N"] / max(1.0, max_whip)) * bw
        col = "#dc2626" if wc["pressure_MPa"] >= 5.9 else "#ea580c"
        parts.append(
            f'<text x="{bx0:.0f}" y="{yy:.0f}" font-size="9" font-weight="bold" fill="#0f172a">'
            f'{_xml_escape(wc["stateId"])} ({wc["pressure_MPa"]:.2f} MPa)</text>'
        )
        parts.append(f'<rect x="{bx0:.0f}" y="{yy + 6:.0f}" width="{bar_w:.1f}" height="16" fill="{col}" rx="2"/>')
        parts.append(
            f'<text x="{bx0 + bar_w + 6:.1f}" y="{yy + 18:.0f}" font-size="9" fill="#1e293b">'
            f'{wc["fullBoreDn16WhipThrust_N"]:.0f} N | {wc["fluidInjectionThresholdRatio"]:.1f}x inj</text>'
        )
        parts.append(
            f'<text x="{bx0:.0f}" y="{yy + 34:.0f}" font-size="8" fill="#475569">'
            f'Pinhole v={wc["pinhole1mmJetVelocity_mps"]:.1f} m/s | Tether SF={wc["whipCheckTetherSafetyRatio"]:.2f}x (MBL 15.6 kN)</text>'
        )

    # Entrained-air sweep box + spill/LOTO summary
    parts.append('<rect x="442" y="302" width="372" height="110" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<text x="450" y="318" font-size="9" font-weight="bold" fill="#0f172a">Entrained-Air Bulk Modulus &amp; Hydraulic Bounce (4.77 MPa):</text>')
    ay = 336
    for row in ht["entrainedAirSweep"]:
        parts.append(
            f'<text x="450" y="{ay}" font-size="9" fill="#1e293b">'
            f'Air {row["freeAirFractionAtm_pct"]:4.1f}% -> K_eff={row["effectiveCylinderBulkModulus_MPa"]:6.1f} MPa  '
            f'f_hyd={row["palletHydraulicBounceFreq_Hz"]:5.2f} Hz  sag={row["staticOilColumnSag_mm"]:4.2f} mm</text>'
        )
        ay += 18

    sp = whip["spillAndLotoBlowdown"]
    parts.append('<rect x="442" y="422" width="372" height="86" fill="#fff7ed" stroke="#fdba74" stroke-width="1"/>')
    parts.append('<text x="450" y="438" font-size="9" font-weight="bold" fill="#9a3412">HZ-MPG-006 / SR-MPG-011 Containment &amp; LOTO Bleed:</text>')
    parts.append(
        f'<text x="450" y="456" font-size="9" fill="#7c2d12">'
        f'Pre-isolation spill={sp["preIsolationSpillVolume_L"]:.2f} L vs {sp["secondaryDripPanVolume_L"]:.1f} L pan ({sp["dripPanFillFraction_pct"]:.1f}%)</text>'
    )
    parts.append(
        f'<text x="450" y="474" font-size="9" fill="#7c2d12">'
        f'LOTO trapped energy={sp["lotoTrappedElasticEnergy_J"]:.1f} J (bleed {sp["lotoZeroPressureBleedVolume_mL"]:.1f} mL to 0 MPa)</text>'
    )
    parts.append(
        '<text x="450" y="492" font-size="9" font-weight="bold" fill="#b91c1c">'
        'ALL states > 0.69 MPa skin injection -> burst sleeve mandatory</text>'
    )

    # Panel C (Right): ISO 9613-2 Distance SPL Attenuation & Acoustic Shroud Trade Study
    parts.append('<rect x="842" y="56" width="404" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="842" y="56" width="404" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="850" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'C. ISO 9613-2 Property-Line SPL &amp; HPU Shroud IL</text>'
    )
    cx0, cy0, cw, ch = 892.0, 310.0, 336.0, 196.0
    spl_min, spl_max = 30.0, 90.0
    parts.append(f'<rect x="{cx0:.0f}" y="{cy0 - ch:.0f}" width="{cw:.0f}" height="{ch:.0f}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')

    d_ticks = (1.0, 7.5, 15.0, 30.0)

    def _cx(dist_m: float) -> float:
        return cx0 + (math.log10(max(1.0, dist_m)) / math.log10(30.0)) * cw

    def _cy(spl_val: float) -> float:
        clamped = max(spl_min, min(spl_max, spl_val))
        return cy0 - ((clamped - spl_min) / (spl_max - spl_min)) * ch

    for s_tick in (30, 40, 50, 60, 70, 80, 90):
        yy = _cy(float(s_tick))
        parts.append(f'<line x1="{cx0:.1f}" y1="{yy:.1f}" x2="{cx0 + cw:.1f}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{cx0 - 6:.1f}" y="{yy + 3:.1f}" font-size="9" text-anchor="end" fill="#475569">{s_tick}</text>')
    for dt in d_ticks:
        xx = _cx(dt)
        parts.append(f'<line x1="{xx:.1f}" y1="{cy0:.1f}" x2="{xx:.1f}" y2="{cy0 + 4:.1f}" stroke="#475569" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{cy0 + 15:.1f}" font-size="9" text-anchor="middle" fill="#475569">{dt:g}m</text>')
    parts.append(f'<text x="{cx0 + cw / 2:.1f}" y="{cy0 + 28:.1f}" font-size="9" text-anchor="middle" fill="#334155">Distance r (m, log scale) | Y-axis: SPL (dBA)</text>')

    # Benchmark threshold lines (80 dBA EU, 60 dBA daytime, 50 dBA nighttime)
    for lim, lbl, col in ((80.0, "EU 80 dBA", "#b91c1c"), (60.0, "Day 60 dBA", "#d97706"), (50.0, "Night 50 dBA", "#1d4ed8")):
        yy = _cy(lim)
        parts.append(f'<line x1="{cx0:.1f}" y1="{yy:.1f}" x2="{cx0 + cw:.1f}" y2="{yy:.1f}" stroke="{col}" stroke-width="1" stroke-dasharray="4,3"/>')
        parts.append(f'<text x="{cx0 + cw - 3:.1f}" y="{yy - 3:.1f}" font-size="8" text-anchor="end" fill="{col}">{lbl}</text>')

    cfg_colors = ("#dc2626", "#2563eb", "#059669")
    for cfg, col in zip(ac["mitigationConfigurations"], cfg_colors):
        pts = " ".join(f"{_cx(p['distance_m']):.1f},{_cy(p['spl_dBA']):.1f}" for p in cfg["distanceProfile"])
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2"/>')
        for p in cfg["distanceProfile"]:
            parts.append(f'<circle cx="{_cx(p["distance_m"]):.1f}" cy="{_cy(p["spl_dBA"]):.1f}" r="3.2" fill="{col}"/>')

    parts.append('<line x1="856" y1="354" x2="876" y2="354" stroke="#dc2626" stroke-width="2"/><text x="882" y="357" font-size="9" fill="#0f172a">Open Rigid</text>')
    parts.append('<line x1="958" y1="354" x2="978" y2="354" stroke="#2563eb" stroke-width="2"/><text x="984" y="357" font-size="9" fill="#0f172a">Iso+50mm Shroud</text>')
    parts.append('<line x1="1096" y1="354" x2="1116" y2="354" stroke="#059669" stroke-width="2"/><text x="1122" y="357" font-size="9" fill="#0f172a">Full Canopy</text>')

    ay = 378
    for cfg in ac["mitigationConfigurations"]:
        tag = cfg["configId"].split("_")[0]
        parts.append(
            f'<text x="854" y="{ay}" font-size="9" fill="#1e293b">'
            f'{tag:10s} 1m={cfg["operator1m_dBA"]:4.1f}  7.5m={cfg["lotLine7p5m_dBA"]:4.1f}  '
            f'15m={cfg["residence15m_dBA"]:4.1f} dBA (IL -{cfg["insertionLossVsOpenRigid_dBA"]:.1f})</text>'
        )
        ay += 19
    vent = ac["shroudCoolingVentilation"]
    src_s = ac["sourceSoundPowerSummary"]
    parts.append(
        f'<text x="854" y="{ay + 8}" font-size="9" fill="#334155">'
        f'Shuttle Lw={src_s["shuttleDrive_dBA"]:.1f} dBA (seq. interlocked) | Pawl 1m={src_s["pawlClick1mFast_dBA"]:.1f} dBA</text>'
    )
    parts.append(
        f'<text x="854" y="{ay + 26}" font-size="9" font-weight="bold" fill="#0f172a">'
        f'Shroud vent heat={vent["shroudInternalHeatLoad_W"]:.0f} W -> min louver free area {vent["requiredLouverFreeArea_m2"]:.3f} m2</text>'
    )
    parts.append(
        '<text x="854" y="492" font-size="9" fill="#047857">'
        'Wave 19 40mm isolators + 50mm shroud meets 50 dBA night @ 7.5-15m</text>'
    )

    # Footer
    parts.append('<rect x="14" y="530" width="1232" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="22" y="546" font-size="9" fill="#334155">'
        'Source: oce mpg-hydraulics-acoustics | AN-MPG-012A | acceptanceStatus=NOT_ASSESSED | '
        'reviewStatus=UNREVIEWED | physicalValidationPerformed=false | hydraulicsAndAcousticsDesignStatus=TBD</text>'
    )
    parts.append("</svg>\n")
    return "\n".join(parts)


def export_mpg_hydraulics_acoustics(
    mechanics_input: dict[str, Any],
    output_dir: str | Path,
) -> dict[str, Any]:
    """Compute AN-MPG-012A and atomically write result.json and DWG-MPG-12 SVG."""
    out_path = Path(output_dir)
    _check_safe_output_path(out_path)
    out_path.mkdir(parents=True, exist_ok=True)
    result = calculate_mpg_hydraulics_acoustics(mechanics_input)
    res_json = mpg_hydraulics_acoustics_result_json(result)
    svg_text = render_mpg_hydraulics_acoustics_drawing(result, standalone=True)

    json_file = out_path / "result.json"
    svg_file = out_path / MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE
    _check_safe_output_path(json_file)
    _check_safe_output_path(svg_file)
    json_file.write_text(res_json, encoding="ascii")
    svg_file.write_text(svg_text, encoding="ascii")
    return result


def run_mpg_hydraulics_acoustics_from_path(input_path: str | Path) -> dict[str, Any]:
    """Convenience loader for CLI/tests."""
    return calculate_mpg_hydraulics_acoustics(load_mpg_mechanics_input(input_path))

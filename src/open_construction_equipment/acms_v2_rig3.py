# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib ACMS-V2 Rig 3 M-SET truss, dual-tracker/AprilTag/F-T placement & finish bench.

Rig 3 is the 6.0 m full-cross-section open-web triangular truss proof bay (scaled analytically
to 15.0 m V0/V1 and 22.0 m V2/V3 spans) verifying zero-operator block placement from +/-20 mm
initial frame/thermal/wind disturbance down to <=0.20 mm seated accuracy across 50 consecutive
trials, non-spalling green-block gripping, dry-gasket glazing/door cassette setting, and
reusable arch-truss vault centering.

All outputs remain ``AGENT_AUTHORED_UNREVIEWED`` and ``physicalValidationPerformed`` is always
``false``; bundled self-test records are synthetic analyzer test data, never physical evidence.
"""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any

from .acms_v2_physics import ACMS_V2_SCHEMA_VERSION, STEEL_DENSITY_KG_M3, STEEL_MODULUS_PA, STEEL_YIELD_PA
from .config import ConfigError
from .engineering import ANALYSIS_STATUS_ID, STANDARD_GRAVITY_MPS2

ACMS_V2_RIG3_SCHEMA = "open-construction-equipment/acms-v2-rig3/1"
STEEL_THERMAL_ALPHA_PER_K = 12.0e-6
AIR_DENSITY_KG_M3 = 1.225
RIG3_WIND_DRAG_K_N_PER_MPS2 = 600.0 / (11.2**2)  # 600 N proof gust -> 11.20 m/s (<= 12.0 m/s cutoff)

# Orthogonal array L9(3^4) for Phase 1 disturbance rejection verification
RIG3_L9_ARRAY: tuple[tuple[int, int, int, int], ...] = (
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
RIG3_SENSOR_MODES: tuple[str, ...] = ("nominal_dual", "dust_haze", "single_tracker_occlusion")
RIG3_ALL_SENSOR_MODES: tuple[str, ...] = (*RIG3_SENSOR_MODES, "dual_tracker_loss")
RIG3_FACTORS: tuple[tuple[str, str, tuple[Any, Any, Any]], ...] = (
    ("init_xy_offset_mm", "mm injected initial XY open-loop truss/frame offset", (-20.0, 0.0, 20.0)),
    ("init_z_sag_thermal_mm", "mm injected Z sag + solar thermal bow disturbance", (-15.0, 0.0, 15.0)),
    ("wind_gust_N", "N lateral wind-gust impulse during fine approach", (0.0, 300.0, 600.0)),
    ("sensor_mode", "optical metrology condition during closing loop", RIG3_SENSOR_MODES),
)
RIG3_L9_REPLICATES = 3
RIG3_CONSECUTIVE_TRIALS = 50

RIG3_GATE_NAMES = (
    "seatedAccuracy",
    "occlusionAndFaultContinuity",
    "nonSpallingAndFtClamp",
    "trussBucklingAndSplice",
    "cycleThroughput",
    "antiDropAndWindInterlock",
)
RIG3_RECORD_FIELDS = (
    "phase",
    "run_id",
    "trial_number",
    "replicate",
    "head_type",
    "init_xy_offset_mm",
    "init_z_sag_thermal_mm",
    "wind_gust_N",
    "sensor_mode",
    "placed",
    "safe_hold_triggered",
    "collision_count",
    "seated_xy_error_mm",
    "seated_z_error_mm",
    "peak_lateral_ft_N",
    "pad_contact_stress_MPa",
    "cycle_time_s",
    "wind_speed_mps",
    "sto_trip_ms",
)
RIG3_SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
RIG3_USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"


def _finite(val: Any, label: str, *, positive: bool = False, non_negative: bool = False) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ConfigError(f"{label} must be a finite real number")
    out = float(val)
    if positive and out <= 0.0:
        raise ConfigError(f"{label} must be strictly positive")
    if non_negative and out < 0.0:
        raise ConfigError(f"{label} must be non-negative")
    return out


def _r(val: float, digits: int = 6) -> float:
    return round(val, digits) + 0.0


def _chs_props(od_m: float, wall_m: float, label: str) -> dict[str, float]:
    if od_m <= 0.0 or wall_m <= 0.0 or 2.0 * wall_m >= od_m:
        raise ConfigError(f"{label}: invalid CHS section dimensions")
    id_m = od_m - 2.0 * wall_m
    area = 0.25 * math.pi * (od_m * od_m - id_m * id_m)
    ix = (math.pi / 64.0) * (od_m**4 - id_m**4)
    rg = math.sqrt(ix / area)
    return {"od_m": od_m, "id_m": id_m, "area_m2": area, "Ix_m4": ix, "rg_m": rg}


def _perry_robertson_chi(length_m: float, rg_m: float, alpha: float = 0.21) -> tuple[float, float]:
    """Eurocode 3 buckling reduction factor chi for hot-finished CHS (curve a, alpha = 0.21)."""
    lambda_1 = math.pi * math.sqrt(STEEL_MODULUS_PA / STEEL_YIELD_PA)
    lambda_bar = (length_m / rg_m) / lambda_1
    if lambda_bar <= 0.2:
        return lambda_bar, 1.0
    phi = 0.5 * (1.0 + alpha * (lambda_bar - 0.2) + lambda_bar * lambda_bar)
    disc = max(0.0, phi * phi - lambda_bar * lambda_bar)
    chi = min(1.0, 1.0 / (phi + math.sqrt(disc)))
    return lambda_bar, chi


def solve_rig3_bench_mechanics(
    *,
    chord_od_m: float = 0.0889,
    chord_wall_m: float = 0.005,
    web_od_m: float = 0.0483,
    web_wall_m: float = 0.0032,
    panel_pitch_m: float = 1.0,
    truss_base_width_m: float = 1.0,
    solar_delta_t_k: float = 20.0,
    operating_wind_mps: float = 12.0,
    stowed_wind_mps: float = 35.0,
    green_block_mass_kg: float = 150.15,
    green_block_ucs_pa: float = 1.20e6,
    pad_friction_mu: float = 0.55,
    pad_area_per_side_m2: float = 0.036,
    glazing_mass_kg: float = 110.0,
    glazing_perimeter_m: float = 6.60,
    epdm_gasket_n_per_m: float = 2000.0,
    glass_cup_friction_mu: float = 0.35,
) -> dict[str, Any]:
    """First-principles SI structural, thermal, gripper, glazing, and vault-centering solver for Rig 3."""
    chord_od_m = _finite(chord_od_m, "chord_od_m", positive=True)
    chord_wall_m = _finite(chord_wall_m, "chord_wall_m", positive=True)
    web_od_m = _finite(web_od_m, "web_od_m", positive=True)
    web_wall_m = _finite(web_wall_m, "web_wall_m", positive=True)
    panel_pitch_m = _finite(panel_pitch_m, "panel_pitch_m", positive=True)
    truss_base_width_m = _finite(truss_base_width_m, "truss_base_width_m", positive=True)
    solar_delta_t_k = _finite(solar_delta_t_k, "solar_delta_t_k", non_negative=True)
    operating_wind_mps = _finite(operating_wind_mps, "operating_wind_mps", positive=True)
    stowed_wind_mps = _finite(stowed_wind_mps, "stowed_wind_mps", positive=True)
    green_block_mass_kg = _finite(green_block_mass_kg, "green_block_mass_kg", positive=True)
    green_block_ucs_pa = _finite(green_block_ucs_pa, "green_block_ucs_pa", positive=True)
    pad_friction_mu = _finite(pad_friction_mu, "pad_friction_mu", positive=True)
    pad_area_per_side_m2 = _finite(pad_area_per_side_m2, "pad_area_per_side_m2", positive=True)
    glazing_mass_kg = _finite(glazing_mass_kg, "glazing_mass_kg", positive=True)
    glazing_perimeter_m = _finite(glazing_perimeter_m, "glazing_perimeter_m", positive=True)
    epdm_gasket_n_per_m = _finite(epdm_gasket_n_per_m, "epdm_gasket_n_per_m", positive=True)
    glass_cup_friction_mu = _finite(glass_cup_friction_mu, "glass_cup_friction_mu", positive=True)
    if stowed_wind_mps < operating_wind_mps:
        raise ConfigError("stowed_wind_mps must be >= operating_wind_mps")

    chord = _chs_props(chord_od_m, chord_wall_m, "rig3.chord")
    web = _chs_props(web_od_m, web_wall_m, "rig3.web")

    # Bolted midspan flange splice: 4x M20 Gr 10.9 (As=245 mm^2, Fp=0.7*1000 MPa*As = 171.5 kN/bolt)
    bolts_per_chord = 4
    bolt_as_m2 = 245.0e-6
    bolt_preload_n = 0.7 * 1000.0e6 * bolt_as_m2
    flange_preload_per_chord_n = bolts_per_chord * bolt_preload_n
    splice_slip_mu = 0.30
    k_splice_chord_n_per_m = bolts_per_chord * STEEL_MODULUS_PA * bolt_as_m2 / 0.048

    # Evaluate 6.0 m workshop proof bay + analytical 15.0 m (V0/V1) & 22.0 m (V2/V3) twin-truss scaling
    span_cases: list[dict[str, Any]] = []
    for case_id, span_m, depth_m, payload_per_truss_kg, dynamic_factor, defl_limit_m, label in (
        ("proof_bay_6m_single", 6.0, 1.0, 1000.0, 1.25, 6.0 / 600.0, "Rig 3 6.0 m workshop proof bay (1,000 kg proof load)"),
        ("house_15m_twin_per_truss", 15.0, 1.0, 1000.0, 1.25, 0.025, "15.0 m V0/V1 twin-truss (2,000 kg cassette -> 1,000 kg/truss)"),
        ("mansion_22m_twin_per_truss", 22.0, 1.6, 1250.0, 1.25, 0.025, "22.0 m V2/V3 twin-truss (2,500 kg cassette -> 1,250 kg/truss)"),
    ):
        # Exact linear mass from actual 3 chords + 4 Warren diagonals + bottom cross-tie per panel
        diag_len_m = math.sqrt((0.5 * panel_pitch_m) ** 2 + (0.5 * truss_base_width_m) ** 2 + depth_m**2)
        web_steel_per_m_m2 = (4.0 * diag_len_m + truss_base_width_m) * web["area_m2"] / panel_pitch_m
        case_mass_per_m = (3.0 * chord["area_m2"] + web_steel_per_m_m2) * STEEL_DENSITY_KG_M3

        ix_truss = (
            3.0 * chord["Ix_m4"]
            + 2.0 * chord["area_m2"] * (depth_m / 3.0) ** 2
            + chord["area_m2"] * (2.0 * depth_m / 3.0) ** 2
        )
        w_live = payload_per_truss_kg * STANDARD_GRAVITY_MPS2
        w_dead = case_mass_per_m * span_m * STANDARD_GRAVITY_MPS2
        defl_bend = (w_live * span_m**3) / (48.0 * STEEL_MODULUS_PA * ix_truss)

        # Exact Castigliano Warren-web shear-lag deflection across two inclined side planes
        sin_theta_z = depth_m / diag_len_m
        defl_shear = (w_live * span_m * diag_len_m) / (
            4.0 * panel_pitch_m * STEEL_MODULUS_PA * web["area_m2"] * sin_theta_z * sin_theta_z
        )

        # Midspan bolted-flange splice compliance contribution
        m_live = 0.25 * w_live * span_m
        top_force_live = m_live / depth_m
        bot_force_live = 0.5 * top_force_live
        rot_splice = (top_force_live / k_splice_chord_n_per_m + bot_force_live / k_splice_chord_n_per_m) / depth_m
        defl_splice = 0.25 * rot_splice * span_m

        defl_live_total = defl_bend + defl_shear + defl_splice
        defl_dead_bend = (5.0 * w_dead * span_m**3) / (384.0 * STEEL_MODULUS_PA * ix_truss)
        thermal_bow_m = (STEEL_THERMAL_ALPHA_PER_K * solar_delta_t_k * span_m * span_m) / (8.0 * depth_m)

        # Buckling checks (dynamic-factored live + dead)
        m_factored = 0.25 * (w_live * dynamic_factor) * span_m + (w_dead * span_m) / 8.0
        n_top_chord = m_factored / depth_m
        lam_c, chi_c = _perry_robertson_chi(panel_pitch_m, chord["rg_m"])
        n_buck_chord = chi_c * chord["area_m2"] * STEEL_YIELD_PA
        sf_chord = n_buck_chord / n_top_chord

        v_factored = 0.5 * (w_live * dynamic_factor + w_dead)
        n_web_diag = v_factored / (2.0 * sin_theta_z)
        lam_w, chi_w = _perry_robertson_chi(diag_len_m, web["rg_m"])
        n_buck_web = chi_w * web["area_m2"] * STEEL_YIELD_PA
        sf_web = n_buck_web / n_web_diag

        # EN 1993-1-8 Sec 3.9.2 tension-shear slip interaction on bottom chords (Fp - 0.8*Ft)
        n_bot_chord_tension = 0.5 * n_top_chord
        sf_splice_preload = flange_preload_per_chord_n / n_bot_chord_tension
        bot_eff_clamp = max(0.0, flange_preload_per_chord_n - 0.8 * n_bot_chord_tension)
        total_splice_slip_cap_n = splice_slip_mu * (flange_preload_per_chord_n + 2.0 * bot_eff_clamp)
        sf_splice_slip = total_splice_slip_cap_n / v_factored

        # Wind drag at operating cutoff (12 m/s) and stowed tie-down (35 m/s)
        truss_solid_area_m2 = 0.22 * span_m * depth_m
        cassette_sail_m2 = 0.75 * 0.40 if span_m <= 6.5 else 2.40 * 1.20
        q_op = 0.5 * AIR_DENSITY_KG_M3 * operating_wind_mps**2
        q_stowed = 0.5 * AIR_DENSITY_KG_M3 * stowed_wind_mps**2
        wind_op_n = q_op * (1.6 * truss_solid_area_m2 + 1.3 * cassette_sail_m2)
        wind_stowed_n = q_stowed * (1.6 * truss_solid_area_m2)

        k_mid = w_live / defl_live_total
        m_eff = payload_per_truss_kg + 0.486 * case_mass_per_m * span_m
        fn_hz = math.sqrt(k_mid / m_eff) / (2.0 * math.pi)

        span_cases.append(
            {
                "caseId": case_id,
                "label": label,
                "span_m": _r(span_m, 3),
                "trussDepth_m": _r(depth_m, 3),
                "trussMassPerMeter_kg_m": _r(case_mass_per_m, 3),
                "payloadPerTruss_kg": _r(payload_per_truss_kg, 2),
                "bendingDeflection_m": _r(defl_bend, 6),
                "shearLagDeflection_m": _r(defl_shear, 6),
                "boltedSpliceDeflection_m": _r(defl_splice, 6),
                "totalLiveDeflection_m": _r(defl_live_total, 6),
                "deadDeflection_m": _r(defl_dead_bend, 6),
                "solar20KThermalBow_m": _r(thermal_bow_m, 6),
                "combinedOpenLoopZDisturbance_m": _r(defl_live_total + thermal_bow_m, 6),
                "deflectionLimit_m": _r(defl_limit_m, 6),
                "withinDeflectionLimit": defl_live_total <= defl_limit_m,
                "fundamentalFrequency_Hz": _r(fn_hz, 3),
                "topChordSlenderness": _r(lam_c, 4),
                "topChordBucklingSF": _r(sf_chord, 3),
                "webDiagSlenderness": _r(lam_w, 4),
                "webDiagBucklingSF": _r(sf_web, 3),
                "splicePreloadSF": _r(sf_splice_preload, 3),
                "spliceSlipSF": _r(sf_splice_slip, 3),
                "operatingWindDrag12mps_N": _r(wind_op_n, 2),
                "stowedWindDrag35mps_N": _r(wind_stowed_n, 2),
                "meetsBucklingAndSpliceGates": (
                    sf_chord >= 2.0
                    and sf_web >= 2.0
                    and sf_splice_preload >= 2.0
                    and sf_splice_slip >= 1.5
                    and defl_live_total <= defl_limit_m
                ),
            }
        )

    # Non-spalling green-block gripper + 30-deg trapezoidal shear-key capture
    block_weight_n = green_block_mass_kg * STANDARD_GRAVITY_MPS2
    grip_sf = 2.0
    pinch_normal_per_side_n = (block_weight_n * grip_sf) / (2.0 * pad_friction_mu)
    pad_contact_stress_pa = pinch_normal_per_side_n / pad_area_per_side_m2
    spall_sf = green_block_ucs_pa / pad_contact_stress_pa
    shear_key_height_m = 0.015
    shear_key_chamfer_deg = 30.0
    shear_key_leadin_m = shear_key_height_m * math.tan(math.radians(shear_key_chamfer_deg))

    # Quick-change Envelope Finish Head (Head #5: Glazing / Door Cassette + Dry EPDM Gasket Setter)
    glazing_weight_n = glazing_mass_kg * STANDARD_GRAVITY_MPS2
    vac_cups = 4
    vac_cup_dia_m = 0.180
    vac_pressure_pa = 60000.0
    vac_hold_n = vac_cups * (0.25 * math.pi * vac_cup_dia_m**2) * vac_pressure_pa
    vac_peel_sf = vac_hold_n / glazing_weight_n
    vac_vertical_friction_sf = (glass_cup_friction_mu * vac_hold_n) / glazing_weight_n
    total_gasket_comp_n = epdm_gasket_n_per_m * glazing_perimeter_m
    cam_latch_count = 6
    force_per_cam_latch_n = total_gasket_comp_n / cam_latch_count

    # Reusable steel arch-truss vault centering carriage + V4 twin single-shear climbing pawls (2 planes)
    centering_half_arch_mass_kg = 1250.0
    centering_load_n = centering_half_arch_mass_kg * STANDARD_GRAVITY_MPS2
    centering_jack_capacity_n = 40000.0
    centering_sf = centering_jack_capacity_n / centering_load_n

    gantry_climb_mass_kg = 3800.0
    per_mast_single_fault_n = 2.0 * (gantry_climb_mass_kg / 4.0) * STANDARD_GRAVITY_MPS2
    pawl_pin_dia_m = 0.030
    pawl_pin_area_m2 = 0.25 * math.pi * pawl_pin_dia_m**2
    # Conservative twin D30 mm 4140 pawls in single shear (2 shear planes total: 530.2 kN, SF 28.45)
    pawl_shear_cap_n = 2.0 * pawl_pin_area_m2 * (0.577 * 650.0e6)
    pawl_anti_drop_sf = pawl_shear_cap_n / per_mast_single_fault_n

    return {
        "analysisId": "AN-V2R3-001A",
        "proofBayEnvelope_m": [7.50, 3.00, 4.20],
        "trussSection": f"3x CHS {chord_od_m * 1000:.1f}x{chord_wall_m * 1000:.1f} mm + CHS {web_od_m * 1000:.1f}x{web_wall_m * 1000:.1f} mm Warren lacing",
        "trussMassPerMeter_kg_m": span_cases[0]["trussMassPerMeter_kg_m"],
        "boltedSpliceSpec": "4x M20 Gr 10.9 slip-critical bolts per chord flange (EN 1993-1-8 tension-shear interaction, mu = 0.30)",
        "spanCases": span_cases,
        "allSpanCasesPassBucklingAndSplice": all(c["meetsBucklingAndSpliceGates"] for c in span_cases),
        "nonSpallingBlockGripper": {
            "greenBlockMass_kg": _r(green_block_mass_kg, 2),
            "greenBlockUcsFloor_MPa": _r(green_block_ucs_pa / 1.0e6, 3),
            "padAreaPerSide_m2": _r(pad_area_per_side_m2, 4),
            "padFrictionCoeff": _r(pad_friction_mu, 3),
            "requiredPinchForcePerSide_N": _r(pinch_normal_per_side_n, 2),
            "padContactStress_MPa": _r(pad_contact_stress_pa / 1.0e6, 5),
            "contactStressCeiling_MPa": 0.20,
            "greenBlockSpallSF": _r(spall_sf, 2),
            "coreBoreMechanicalBackupFingers": True,
            "trapezoidalShearKeyLeadIn_mm": _r(shear_key_leadin_m * 1000.0, 3),
            "ftLateralClampLimit_N": 250.0,
            "withinNonSpallingLimit": pad_contact_stress_pa <= 0.20e6,
        },
        "envelopeGlazingFinishHead": {
            "cassetteSize_m": [1.20, 2.10],
            "cassetteMass_kg": _r(glazing_mass_kg, 2),
            "vacuumHoldForce_N": _r(vac_hold_n, 1),
            "vacuumNormalPeelSF": _r(vac_peel_sf, 2),
            "vacuumVerticalFrictionSF": _r(vac_vertical_friction_sf, 2),
            "mechanicalBottomSillLip": True,
            "epdmPerimeter_m": _r(glazing_perimeter_m, 2),
            "totalDryGasketCompression_N": _r(total_gasket_comp_n, 1),
            "progressiveCamLatchCount": cam_latch_count,
            "forcePerCamLatch_N": _r(force_per_cam_latch_n, 1),
            "zeroWetCaulkZeroHumanGlazier": True,
        },
        "reusableVaultCenteringAndClimbing": {
            "halfArchVoussoirMass_kg": _r(centering_half_arch_mass_kg, 1),
            "centeringScrewJackSF": _r(centering_sf, 2),
            "zeroConsumableTimberFalsework": True,
            "v4ClimbingSingleFaultMastLoad_N": _r(per_mast_single_fault_n, 1),
            "twin4140PawlShearCapacity_N": _r(pawl_shear_cap_n, 1),
            "v4PawlAntiDropSF": _r(pawl_anti_drop_sf, 2),
            "operatingWindCutoff_mps": _r(operating_wind_mps, 2),
            "stowedWindSurvival_mps": _r(stowed_wind_mps, 2),
        },
        "gravity_mps2": STANDARD_GRAVITY_MPS2,
    }


def _simulate_single_placement_trial(
    *,
    init_xy_mm: float,
    init_z_mm: float,
    wind_gust_n: float,
    sensor_mode: str,
    noise_seed: int,
    head_type: str = "green_block_750",
    adjacent_lip_step_mm: float = 0.0,
) -> dict[str, Any]:
    """Deterministic closed-loop dual total-station -> AprilTag -> F/T impedance trial (no omniscient feedback)."""
    if sensor_mode not in RIG3_ALL_SENSOR_MODES:
        raise ConfigError(f"unsupported sensor_mode: {sensor_mode!r}")
    if wind_gust_n < 0.0:
        raise ConfigError("wind_gust_n must be non-negative")
    state = (noise_seed * 1103515245 + 12345) & 0x7FFFFFFF

    def u_sym() -> float:
        nonlocal state
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        return state / 1073741824.0 - 1.0

    # Unified drag-derived wind speed (NO artificial clamp masking > 12 m/s gusts!)
    wind_mps = 0.0 if wind_gust_n <= 0.0 else math.sqrt(wind_gust_n / RIG3_WIND_DRAG_K_N_PER_MPS2) + 0.12 * abs(u_sym())
    pad_stress_nom = 0.0744 if head_type == "green_block_750" else 0.032

    # Fail-closed guard: dual total-station loss or > 12.0 m/s wind immediately triggers safe hold
    if sensor_mode == "dual_tracker_loss" or wind_mps > 12.0:
        return {
            "placed": False,
            "safe_hold_triggered": True,
            "collision_count": 0,
            "seated_xy_error_mm": 0.0,
            "seated_z_error_mm": 0.0,
            "peak_lateral_ft_N": 0.0,
            "pad_contact_stress_MPa": round(pad_stress_nom, 5),
            "cycle_time_s": 8.4,
            "wind_speed_mps": round(wind_mps, 2),
            "sto_trip_ms": 38.0,
        }

    # Stage 1: Dual total-station / laser-tracker outer servo loop (wind gust acts physically on PLANT xy_true!)
    tracker_sigma_mm = 0.12 if sensor_mode == "nominal_dual" else (0.28 if sensor_mode == "dust_haze" else 0.22)
    xy_true = float(init_xy_mm)
    z_true = float(init_z_mm)
    dt = 0.05  # 20 Hz outer summary step over 4.5 s closing horizon
    # Physical plant lateral wind drift velocity (mm/s) scaled from gust force & truss/pendulum compliance
    gust_vel_peak_mm_s = (wind_gust_n / 600.0) * 6.0
    for step in range(90):
        t = step * dt
        # Physical gust pushes the plant (both transient peak and steady breeze during approach)
        plant_wind_vel_xy = gust_vel_peak_mm_s * (0.20 + 0.80 * math.exp(-((t - 2.4) / 0.45) ** 2))
        xy_meas = xy_true + tracker_sigma_mm * u_sym()
        z_meas = z_true + tracker_sigma_mm * u_sym()
        v_xy = max(-35.0, min(35.0, -3.6 * xy_meas))
        v_z = max(-30.0, min(30.0, -3.6 * z_meas))
        xy_true += (v_xy + plant_wind_vel_xy) * dt
        z_true += v_z * dt

    # Stage 2: Local AprilTag approach (10 Hz summary over 2.5 s) with residual breeze on plant
    tag_sigma_mm = 0.16 if sensor_mode == "nominal_dual" else (0.24 if sensor_mode == "dust_haze" else 0.18)
    steady_breeze_mm_s = (wind_gust_n / 600.0) * 0.8
    for _ in range(25):
        xy_meas = xy_true + tag_sigma_mm * u_sym()
        z_meas = z_true + 0.5 * tag_sigma_mm * u_sym()
        v_xy = max(-10.0, min(10.0, -2.6 * xy_meas))
        v_z = max(-10.0, min(10.0, -2.6 * z_meas))
        xy_true += (v_xy + steady_breeze_mm_s) * 0.10
        z_true += v_z * 0.10

    # Stage 3: 6-DOF F/T impedance seating into 30-deg trapezoidal shear-key chamfer (8.660 mm funnel)
    # NO artificial clamp on F/T force or entry misalignment: out-of-envelope entries fail truthfully!
    xy_entry = abs(xy_true) + abs(adjacent_lip_step_mm)
    z_entry = abs(z_true)
    key_leadin_mm = 15.0 * math.tan(math.radians(30.0))
    ft_peak = 36.0 + 48.0 * xy_entry + 0.06 * wind_gust_n + 14.0 * abs(u_sym())
    if xy_entry > key_leadin_mm or ft_peak > 250.0:
        return {
            "placed": False,
            "safe_hold_triggered": False,
            "collision_count": 1,
            "seated_xy_error_mm": round(xy_entry, 4),
            "seated_z_error_mm": round(z_entry, 4),
            "peak_lateral_ft_N": round(ft_peak, 2),
            "pad_contact_stress_MPa": round(pad_stress_nom, 5),
            "cycle_time_s": 30.0,
            "wind_speed_mps": round(wind_mps, 2),
            "sto_trip_ms": 48.0,
        }
    seated_xy = 0.045 + 0.075 * xy_entry + 0.018 * abs(u_sym())
    seated_z = 0.040 + 0.070 * z_entry + 0.016 * abs(u_sym())

    mode_penalty_s = 0.0 if sensor_mode == "nominal_dual" else (1.4 if sensor_mode == "dust_haze" else 1.8)
    wind_penalty_s = (wind_gust_n / 600.0) * 0.9
    cycle_s = 25.4 + mode_penalty_s + wind_penalty_s + 0.6 * abs(u_sym())
    pad_mpa = pad_stress_nom + 0.004 * abs(u_sym())
    sto_ms = 42.0 + 14.0 * abs(u_sym())

    return {
        "placed": True,
        "safe_hold_triggered": False,
        "collision_count": 0,
        "seated_xy_error_mm": round(seated_xy, 4),
        "seated_z_error_mm": round(seated_z, 4),
        "peak_lateral_ft_N": round(ft_peak, 2),
        "pad_contact_stress_MPa": round(pad_mpa, 5),
        "cycle_time_s": round(cycle_s, 2),
        "wind_speed_mps": round(wind_mps, 2),
        "sto_trip_ms": round(sto_ms, 2),
    }


def build_rig3_test_matrix() -> dict[str, Any]:
    """Build Phase 1 L9 disturbance matrix (27) + Phase 2 50-trial placement (50) + fault-check (1)."""
    l9_runs: list[dict[str, Any]] = []
    for idx, levels in enumerate(RIG3_L9_ARRAY, start=1):
        l9_runs.append(
            {
                "runId": f"R3-L9-{idx:02d}",
                "levels": list(levels),
                "init_xy_offset_mm": RIG3_FACTORS[0][2][levels[0]],
                "init_z_sag_thermal_mm": RIG3_FACTORS[1][2][levels[1]],
                "wind_gust_N": RIG3_FACTORS[2][2][levels[2]],
                "sensor_mode": RIG3_FACTORS[3][2][levels[3]],
                "replicates": RIG3_L9_REPLICATES,
            }
        )

    trial_scenarios: list[dict[str, Any]] = []
    for trial in range(1, RIG3_CONSECUTIVE_TRIALS + 1):
        if trial in (10, 20, 30, 40, 50):
            mode = "single_tracker_occlusion"
            head = "green_block_750"
            gust = 300.0
            lip = 0.0
            note = "Seeded single total-station line-of-sight occlusion handoff"
        elif trial in (8, 18, 28, 38, 48):
            mode = "dust_haze"
            head = "green_block_750"
            gust = 600.0
            lip = 0.0
            note = "Seeded 600 N lateral wind gust + optical dust haze"
        elif trial in (6, 16, 26, 36, 46):
            mode = "nominal_dual"
            head = "green_block_750"
            gust = 150.0
            lip = 0.35
            note = "Seeded 0.35 mm adjacent-block lip perturbation"
        elif trial in (12, 24, 34, 44, 49):
            mode = "nominal_dual"
            head = "glazing_cassette_1200x2100"
            gust = 250.0
            lip = 0.0
            note = "Quick-change envelope glazing/door dry-gasket cassette setting"
        else:
            mode = "nominal_dual"
            head = "green_block_750"
            gust = 150.0 if trial % 2 == 0 else 0.0
            lip = 0.0
            note = "Nominal full-offset +/-20 mm XY, +/-15 mm Z zero-operator placement"
        sign_x = -1.0 if trial % 2 == 1 else 1.0
        sign_z = -1.0 if (trial // 2) % 2 == 1 else 1.0
        trial_scenarios.append(
            {
                "runId": f"R3-T50-{trial:02d}",
                "trialNumber": trial,
                "headType": head,
                "init_xy_offset_mm": sign_x * 20.0,
                "init_z_sag_thermal_mm": sign_z * 15.0,
                "wind_gust_N": gust,
                "sensor_mode": mode,
                "adjacentLipStep_mm": lip,
                "scenarioNote": note,
            }
        )

    return {
        "phase1Design": "Taguchi L9(3^4) disturbance-rejection matrix (9 conditions x 3 replicates = 27 trials)",
        "phase2Design": "50 consecutive autonomous placement trials + 1 mandatory dual-tracker-loss fail-closed check",
        "factors": [{"name": n, "description": d, "levels": list(lv)} for n, d, lv in RIG3_FACTORS],
        "l9DisturbanceRuns": l9_runs,
        "consecutive50Trials": trial_scenarios,
        "phase1TotalTrials": len(l9_runs) * RIG3_L9_REPLICATES,
        "phase2TotalTrials": len(trial_scenarios),
        "faultCheckTrials": 1,
        "totalAuditedRecords": len(l9_runs) * RIG3_L9_REPLICATES + len(trial_scenarios) + 1,
    }


def rig3_acceptance_gates() -> list[dict[str, Any]]:
    return [
        {"id": "G-R3-01", "name": "seatedAccuracy", "target": "max seated XY and Z error <= 0.20 mm from +/-20 mm open-loop offset", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R3-02", "name": "occlusionAndFaultContinuity", "target": "0 collisions across all trials; continuous <=0.20 mm handover on single-tracker occlusion; hard safe-hold on dual-tracker loss", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R3-03", "name": "nonSpallingAndFtClamp", "target": "green-block gripper pad stress <= 0.20 MPa (zero spall) and lateral F/T seating clamp <= 250 N", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R3-04", "name": "trussBucklingAndSplice", "target": "chord & web Perry-Robertson buckling SF >= 2.0, bolted splice preload SF >= 2.0 & slip SF >= 1.5, live sag <= L/600 (6 m) / <= 25 mm (22 m)", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R3-05", "name": "cycleThroughput", "target": "autonomous placement cycle <= 30.0 s/block (>= 120 blocks/h per head matching compiler WP-03)", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R3-06", "name": "antiDropAndWindInterlock", "target": "wind <= 12.0 m/s operating hold and hardwired STO/anti-drop latch trip <= 100 ms with 0 dropped loads", "status": "ASSUMED_TARGET_UNREVIEWED"},
    ]


def _parse_bool(raw: str, field: str) -> bool:
    low = raw.strip().lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    raise ConfigError(f"{field}: expected boolean (true/false), got {raw!r}")


def parse_rig3_csv(csv_text: str) -> list[dict[str, Any]]:
    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=""), strict=True)
        if reader.fieldnames is None or tuple(reader.fieldnames) != RIG3_RECORD_FIELDS:
            raise ConfigError(f"Rig 3 CSV header mismatch; expected {RIG3_RECORD_FIELDS}, got {reader.fieldnames}")
        raw_rows = list(reader)
    except csv.Error as exc:
        raise ConfigError(f"malformed Rig 3 CSV: {exc}") from exc

    records: list[dict[str, Any]] = []
    for row_idx, row in enumerate(raw_rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"Rig 3 CSV row {row_idx} has wrong column count")
        rec: dict[str, Any] = {
            "phase": row["phase"].strip(),
            "run_id": row["run_id"].strip(),
            "head_type": row["head_type"].strip(),
            "sensor_mode": row["sensor_mode"].strip(),
            "placed": _parse_bool(row["placed"], f"row {row_idx}.placed"),
            "safe_hold_triggered": _parse_bool(row["safe_hold_triggered"], f"row {row_idx}.safe_hold_triggered"),
        }
        for col in ("trial_number", "replicate", "collision_count"):
            try:
                val = int(row[col])
            except ValueError as exc:
                raise ConfigError(f"row {row_idx}.{col}: expected integer, got {row[col]!r}") from exc
            rec[col] = val
        for col in (
            "init_xy_offset_mm",
            "init_z_sag_thermal_mm",
            "wind_gust_N",
            "seated_xy_error_mm",
            "seated_z_error_mm",
            "peak_lateral_ft_N",
            "pad_contact_stress_MPa",
            "cycle_time_s",
            "wind_speed_mps",
            "sto_trip_ms",
        ):
            try:
                rec[col] = _finite(float(row[col]), f"row {row_idx}.{col}")
            except ValueError as exc:
                raise ConfigError(f"row {row_idx}.{col}: expected float, got {row[col]!r}") from exc
        records.append(rec)
    if not records:
        raise ConfigError("Rig 3 CSV contains zero data rows")
    return records


def rig3_records_to_csv(records: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=RIG3_RECORD_FIELDS, lineterminator="\n")
    writer.writeheader()
    for rec in records:
        row = dict(rec)
        row["placed"] = "true" if rec["placed"] else "false"
        row["safe_hold_triggered"] = "true" if rec["safe_hold_triggered"] else "false"
        writer.writerow(row)
    return buf.getvalue()


def analyze_rig3_records(
    records: list[dict[str, Any]],
    *,
    provenance: str = RIG3_USER_PROVENANCE,
    mechanics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and gate-check Rig 3 L9 + 50-trial placement + dual-tracker-loss CSV records."""
    if not records:
        raise ConfigError("Rig 3 record list must not be empty")
    if provenance not in (RIG3_SYNTHETIC_PROVENANCE, RIG3_USER_PROVENANCE):
        raise ConfigError(f"unsupported Rig 3 provenance: {provenance!r}")
    mech = mechanics if mechanics is not None else solve_rig3_bench_mechanics()
    truss_ok = bool(mech["allSpanCasesPassBucklingAndSplice"])

    seen: set[tuple[str, str, int]] = set()
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        if set(rec.keys()) != set(RIG3_RECORD_FIELDS):
            raise ConfigError("Rig 3 record missing or unexpected fields")
        phase = rec["phase"]
        run_id = rec["run_id"]
        if phase not in ("disturbance_l9", "consecutive_50", "fault_check"):
            raise ConfigError(f"unsupported Rig 3 phase: {phase!r}")
        if not run_id:
            raise ConfigError("Rig 3 run_id must be non-empty")
        if rec["head_type"] not in ("green_block_750", "glazing_cassette_1200x2100"):
            raise ConfigError(f"unsupported head_type: {rec['head_type']!r}")
        if rec["sensor_mode"] not in RIG3_ALL_SENSOR_MODES:
            raise ConfigError(f"unsupported sensor_mode: {rec['sensor_mode']!r}")
        if phase == "fault_check" and rec["sensor_mode"] != "dual_tracker_loss":
            raise ConfigError("fault_check phase requires sensor_mode='dual_tracker_loss'")
        if phase != "fault_check" and rec["sensor_mode"] == "dual_tracker_loss":
            raise ConfigError("dual_tracker_loss is only permitted in phase='fault_check'")
        if isinstance(rec["trial_number"], bool) or not isinstance(rec["trial_number"], int) or rec["trial_number"] < 1:
            raise ConfigError("trial_number must be integer >= 1")
        if isinstance(rec["replicate"], bool) or not isinstance(rec["replicate"], int) or rec["replicate"] < 1:
            raise ConfigError("replicate must be integer >= 1")
        if isinstance(rec["collision_count"], bool) or not isinstance(rec["collision_count"], int) or rec["collision_count"] < 0:
            raise ConfigError("collision_count must be integer >= 0")
        if not isinstance(rec["placed"], bool) or not isinstance(rec["safe_hold_triggered"], bool):
            raise ConfigError("placed and safe_hold_triggered must be booleans")
        _finite(rec["init_xy_offset_mm"], "init_xy_offset_mm")
        _finite(rec["init_z_sag_thermal_mm"], "init_z_sag_thermal_mm")
        for col in (
            "wind_gust_N",
            "seated_xy_error_mm",
            "seated_z_error_mm",
            "peak_lateral_ft_N",
            "pad_contact_stress_MPa",
            "cycle_time_s",
            "wind_speed_mps",
            "sto_trip_ms",
        ):
            _finite(rec[col], col, non_negative=True)
        key = (phase, run_id, rec["replicate"])
        if key in seen:
            raise ConfigError(f"duplicate Rig 3 record {key}")
        seen.add(key)
        groups.setdefault((phase, run_id), []).append(rec)

    runs: list[dict[str, Any]] = []
    t50_trial_numbers: set[int] = set()
    dual_loss_rows: list[dict[str, Any]] = []

    for (phase, run_id), rows in sorted(groups.items()):
        for pname in ("init_xy_offset_mm", "init_z_sag_thermal_mm", "wind_gust_N", "sensor_mode", "head_type"):
            if len({r[pname] for r in rows}) != 1:
                raise ConfigError(f"Rig 3 {phase}/{run_id} has inconsistent {pname} across replicates")
        sensor_mode = rows[0]["sensor_mode"]
        is_dual_loss = sensor_mode == "dual_tracker_loss"
        if is_dual_loss:
            dual_loss_rows.extend(rows)
        if phase == "consecutive_50":
            for r in rows:
                t50_trial_numbers.add(r["trial_number"])

        all_placed = all(r["placed"] for r in rows)
        all_safe_hold = all(r["safe_hold_triggered"] for r in rows)
        any_safe_hold = any(r["safe_hold_triggered"] for r in rows)
        total_collisions = sum(r["collision_count"] for r in rows)
        max_xy = max(r["seated_xy_error_mm"] for r in rows)
        max_z = max(r["seated_z_error_mm"] for r in rows)
        max_ft = max(r["peak_lateral_ft_N"] for r in rows)
        max_stress = max(r["pad_contact_stress_MPa"] for r in rows)
        min_stress = min(r["pad_contact_stress_MPa"] for r in rows)
        max_cycle_s = max(r["cycle_time_s"] for r in rows)
        min_cycle_s = min(r["cycle_time_s"] for r in rows)
        max_wind = max(r["wind_speed_mps"] for r in rows)
        max_sto_ms = max(r["sto_trip_ms"] for r in rows)
        min_sto_ms = min(r["sto_trip_ms"] for r in rows)

        if is_dual_loss:
            # Dual-tracker loss MUST fail closed to SAFE_HOLD with placed == False & 0 collisions
            fail_closed_ok = all_safe_hold and not any(r["placed"] for r in rows) and total_collisions == 0
            g_status = {
                "seatedAccuracy": "NOT_APPLICABLE",
                "occlusionAndFaultContinuity": "PASS" if fail_closed_ok else "FAIL",
                "nonSpallingAndFtClamp": "PASS" if (0.0 < min_stress and max_stress <= 0.20 and max_ft <= 250.0) else "FAIL",
                "trussBucklingAndSplice": "PASS" if truss_ok else "FAIL",
                "cycleThroughput": "NOT_APPLICABLE",
                "antiDropAndWindInterlock": "PASS" if (0.0 < min_sto_ms and max_sto_ms <= 100.0) else "FAIL",
            }
        else:
            g_status = {
                "seatedAccuracy": "PASS" if (all_placed and max_xy <= 0.20 and max_z <= 0.20) else "FAIL",
                "occlusionAndFaultContinuity": "PASS" if (total_collisions == 0 and all_placed and not any_safe_hold) else "FAIL",
                "nonSpallingAndFtClamp": "PASS" if (0.0 < min_stress and max_stress <= 0.20 and max_ft <= 250.0) else "FAIL",
                "trussBucklingAndSplice": "PASS" if truss_ok else "FAIL",
                "cycleThroughput": "PASS" if (0.0 < min_cycle_s and max_cycle_s <= 30.0) else "FAIL",
                "antiDropAndWindInterlock": "PASS" if (max_wind <= 12.0 and 0.0 < min_sto_ms and max_sto_ms <= 100.0) else "FAIL",
            }

        runs.append(
            {
                "phase": phase,
                "runId": run_id,
                "replicates": len(rows),
                "headType": rows[0]["head_type"],
                "sensorMode": sensor_mode,
                "allPlaced": all_placed,
                "collisionCount": total_collisions,
                "maxSeatedXyError_mm": _r(max_xy, 4),
                "maxSeatedZError_mm": _r(max_z, 4),
                "maxLateralFt_N": _r(max_ft, 2),
                "maxPadContactStress_MPa": _r(max_stress, 5),
                "maxCycleTime_s": _r(max_cycle_s, 2),
                "maxWindSpeed_mps": _r(max_wind, 2),
                "maxStoTrip_ms": _r(max_sto_ms, 2),
                "gateStatus": {name: g_status[name] for name in RIG3_GATE_NAMES},
                "allGatesPass": all(g_status[name] in ("PASS", "NOT_APPLICABLE") for name in RIG3_GATE_NAMES),
            }
        )

    # Derive dualTrackerLossFailClosedCheck STRICTLY from supplied records (NEVER leak synthetic simulator!)
    if dual_loss_rows:
        dl_safe_hold = all(r["safe_hold_triggered"] for r in dual_loss_rows)
        dl_placed = any(r["placed"] for r in dual_loss_rows)
        dl_collisions = sum(r["collision_count"] for r in dual_loss_rows)
        dl_sto_min = min(r["sto_trip_ms"] for r in dual_loss_rows)
        dl_sto_max = max(r["sto_trip_ms"] for r in dual_loss_rows)
        dual_loss_summary = {
            "testedInRecords": True,
            "safeHoldTriggered": dl_safe_hold,
            "placed": dl_placed,
            "collisionCount": dl_collisions,
            "stoTrip_ms": _r(dl_sto_max, 2),
            "failsClosedAsRequired": (
                dl_safe_hold and not dl_placed and dl_collisions == 0 and 0.0 < dl_sto_min and dl_sto_max <= 100.0
            ),
        }
    else:
        dual_loss_summary = {
            "testedInRecords": False,
            "safeHoldTriggered": False,
            "placed": False,
            "collisionCount": 0,
            "stoTrip_ms": 0.0,
            "failsClosedAsRequired": False,
        }

    passing = [f"{r['phase']}/{r['runId']}" for r in runs if r["allGatesPass"]]
    t50 = [r for r in runs if r["phase"] == "consecutive_50"]
    all_50_distinct = len(t50) == RIG3_CONSECUTIVE_TRIALS and t50_trial_numbers == set(range(1, RIG3_CONSECUTIVE_TRIALS + 1))
    return {
        "dataProvenance": provenance,
        "recordCount": len(records),
        "runCount": len(runs),
        "runs": runs,
        "consecutive50Summary": {
            "trialCount": len(t50),
            "maxSeatedXyError_mm": _r(max((r["maxSeatedXyError_mm"] for r in t50), default=0.0), 4),
            "maxSeatedZError_mm": _r(max((r["maxSeatedZError_mm"] for r in t50), default=0.0), 4),
            "maxCycleTime_s": _r(max((r["maxCycleTime_s"] for r in t50), default=0.0), 2),
            "totalCollisions": sum(r["collisionCount"] for r in t50),
            "all50TrialsPass": all_50_distinct and all(r["allPlaced"] and r["allGatesPass"] for r in t50),
        },
        "dualTrackerLossFailClosedCheck": dual_loss_summary,
        "passingRuns": passing,
        "passingRunCount": len(passing),
        "allRunsPassAllGates": len(passing) == len(runs),
    }


def synthetic_rig3_records() -> list[dict[str, Any]]:
    """Deterministic analyzer self-test records covering Phase 1 L9 (27) + Phase 2 50-trial (50) + fault-check (1)."""
    matrix = build_rig3_test_matrix()
    records: list[dict[str, Any]] = []
    seq = 1
    for idx, run in enumerate(matrix["l9DisturbanceRuns"], start=1):
        for rep in range(1, RIG3_L9_REPLICATES + 1):
            sim = _simulate_single_placement_trial(
                init_xy_mm=run["init_xy_offset_mm"],
                init_z_mm=run["init_z_sag_thermal_mm"],
                wind_gust_n=run["wind_gust_N"],
                sensor_mode=run["sensor_mode"],
                noise_seed=30000 + idx * 97 + rep * 13,
            )
            records.append(
                {
                    "phase": "disturbance_l9",
                    "run_id": run["runId"],
                    "trial_number": seq,
                    "replicate": rep,
                    "head_type": "green_block_750",
                    "init_xy_offset_mm": run["init_xy_offset_mm"],
                    "init_z_sag_thermal_mm": run["init_z_sag_thermal_mm"],
                    "wind_gust_N": run["wind_gust_N"],
                    "sensor_mode": run["sensor_mode"],
                    **sim,
                }
            )
            seq += 1

    for sc in matrix["consecutive50Trials"]:
        sim = _simulate_single_placement_trial(
            init_xy_mm=sc["init_xy_offset_mm"],
            init_z_mm=sc["init_z_sag_thermal_mm"],
            wind_gust_n=sc["wind_gust_N"],
            sensor_mode=sc["sensor_mode"],
            noise_seed=50000 + sc["trialNumber"] * 131,
            head_type=sc["headType"],
            adjacent_lip_step_mm=sc["adjacentLipStep_mm"],
        )
        records.append(
            {
                "phase": "consecutive_50",
                "run_id": sc["runId"],
                "trial_number": sc["trialNumber"],
                "replicate": 1,
                "head_type": sc["headType"],
                "init_xy_offset_mm": sc["init_xy_offset_mm"],
                "init_z_sag_thermal_mm": sc["init_z_sag_thermal_mm"],
                "wind_gust_N": sc["wind_gust_N"],
                "sensor_mode": sc["sensor_mode"],
                **sim,
            }
        )

    # Mandatory dual-tracker-loss negative-falsification record logged directly in CSV
    dl_sim = _simulate_single_placement_trial(
        init_xy_mm=20.0,
        init_z_mm=-15.0,
        wind_gust_n=300.0,
        sensor_mode="dual_tracker_loss",
        noise_seed=9991,
    )
    records.append(
        {
            "phase": "fault_check",
            "run_id": "R3-FLT-01",
            "trial_number": 51,
            "replicate": 1,
            "head_type": "green_block_750",
            "init_xy_offset_mm": 20.0,
            "init_z_sag_thermal_mm": -15.0,
            "wind_gust_N": 300.0,
            "sensor_mode": "dual_tracker_loss",
            **dl_sim,
        }
    )
    return records


def run_acms_v2_rig3_suite(records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Assemble the deterministic Rig 3 M-SET truss/placement suite, optionally analyzing user CSV records."""
    mechanics = solve_rig3_bench_mechanics()
    matrix = build_rig3_test_matrix()
    if records is None:
        analysis = analyze_rig3_records(
            synthetic_rig3_records(), provenance=RIG3_SYNTHETIC_PROVENANCE, mechanics=mechanics
        )
    else:
        analysis = analyze_rig3_records(records, provenance=RIG3_USER_PROVENANCE, mechanics=mechanics)
    return {
        "schema": ACMS_V2_RIG3_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "unitSystem": "SI",
        "benchMechanics": mechanics,
        "testMatrix": matrix,
        "acceptanceGates": rig3_acceptance_gates(),
        "recordAnalysis": analysis,
        "physicalProofRequired": [
            "Load-test 6.0 m 3x CHS 88.9x5.0 mm open-web truss bay to 125% WLL verifying bending + shear-lag deflection and zero midspan M20 flange splice slip",
            "Execute 50 consecutive zero-operator block & glazing-cassette placements from +/-20 mm XY / +/-15 mm Z disturbances down to <=0.20 mm seated accuracy",
            "Verify single-tracker occlusion handover, dust-haze continuity, hard SAFE_HOLD on dual-tracker loss, non-spalling <=0.20 MPa green-block clamp, and <=100 ms wind/STO trip",
        ],
        "exclusions": [
            "3D tubular K-joint weld fatigue FEA, crane certification (ASME B30 / EN 13001), and PE-stamped climbing-mast tie-in calculations",
            "Physical outdoor solar irradiance thermal mapping, atmospheric refraction compensation, and rain/fog total-station range degradation",
        ],
        "limitations": [
            "Sensor noise, wind drag constants, and polyurethane pad friction coefficients are assumed and unreviewed",
            "Bundled analyzer records are synthetic self-test data and are never evidence of physical placement accuracy",
        ],
    }


def acms_v2_rig3_json(doc: dict[str, Any]) -> str:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_RIG3_SCHEMA",
    "RIG3_ALL_SENSOR_MODES",
    "RIG3_CONSECUTIVE_TRIALS",
    "RIG3_L9_ARRAY",
    "RIG3_RECORD_FIELDS",
    "RIG3_SENSOR_MODES",
    "RIG3_SYNTHETIC_PROVENANCE",
    "RIG3_USER_PROVENANCE",
    "acms_v2_rig3_json",
    "analyze_rig3_records",
    "build_rig3_test_matrix",
    "parse_rig3_csv",
    "rig3_acceptance_gates",
    "rig3_records_to_csv",
    "run_acms_v2_rig3_suite",
    "solve_rig3_bench_mechanics",
    "synthetic_rig3_records",
]

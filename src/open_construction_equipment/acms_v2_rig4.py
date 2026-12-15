# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib ACMS-V2 Rig 4 M-SERVE holonomic prototype & 2.70x1.50 m spine mock-bay bench.

Rig 4 is the full-scale 3-bay structural service spine mock-up (3.60 x 2.20 x 2.70 m clear)
paired with the M-SERVE (0.85 x 0.60 x 1.40 m, 220 kg) holonomic maintenance test mule in
true side-approach orientation (0.60 m narrow face toward bay, +/-0.21 m wheel track,
deployable 0.60 m outriggers reaching under bay plinth to y_out = +0.81 m), verifying
zero-clash navigation, 50-250 kg side-approach cartridge swaps up to 1.55 m bay height,
prove-dead LOTO + SSCB/hydronic post-swap commissioning, DN 40-75 micro-jetter branch-drain
clearing (with Darcy-Weisbach hose loss & Euler-Eytelwein capstan drag), and T10 stranded-robot
tow recovery (net drawbar pull after rescue robot rolling/grade demand).

All outputs remain ``AGENT_AUTHORED_UNREVIEWED`` and ``physicalValidationPerformed`` is always
``false``; bundled self-test records are synthetic analyzer test data, never physical evidence.
"""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any

from .acms_v2_physics import ACMS_V2_SCHEMA_VERSION
from .config import ConfigError
from .engineering import ANALYSIS_STATUS_ID, STANDARD_GRAVITY_MPS2

ACMS_V2_RIG4_SCHEMA = "open-construction-equipment/acms-v2-rig4/1"
WATER_DENSITY_KG_M3 = 1000.0
WATER_KINEMATIC_VISCOSITY_M2_S = 1.0e-6

# Orthogonal array L9(3^4) for Phase 1 cartridge swap envelope verification
RIG4_L9_ARRAY: tuple[tuple[int, int, int, int], ...] = (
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
RIG4_FACTORS: tuple[tuple[str, str, tuple[float, float, float]], ...] = (
    ("cartridge_mass_kg", "kg modular MEP/thermal/battery cartridge mass", (50.0, 120.0, 250.0)),
    ("bay_height_m", "m cartridge center elevation inside 2.70 m spine", (0.40, 1.00, 1.55)),
    ("floor_slope_deg", "deg spine slab slope toward outrigger edge", (-1.0, 0.0, 1.0)),
    ("approach_offset_mm", "mm lateral bay approach misalignment before docking", (-8.0, 0.0, 8.0)),
)
RIG4_L9_REPLICATES = 2
RIG4_MISSION_TYPES: tuple[str, ...] = ("cartridge_swap_commission", "drain_micro_jetter", "t10_tow_recovery")

RIG4_GATE_NAMES = (
    "zeroClashNavigation",
    "outriggerStabilityAndBearing",
    "swapTimeProveDeadAndSpill",
    "postSwapSscbAndHydronic",
    "microJetterDrainClear",
    "t10StrandedTowRecovery",
)
RIG4_RECORD_FIELDS = (
    "phase",
    "run_id",
    "mission_type",
    "replicate",
    "cartridge_mass_kg",
    "bay_height_m",
    "floor_slope_deg",
    "approach_offset_mm",
    "wall_contacts",
    "outrigger_preloaded",
    "dynamic_tip_sf",
    "floor_pad_bearing_MPa",
    "residual_bus_V",
    "swap_duration_s",
    "spill_mL",
    "sscb_trip_us",
    "insulation_500V_MOhm",
    "pe_resistance_ohm",
    "proof_drop_kPa",
    "jetter_pressure_MPa",
    "drain_flow_restored_pct",
    "tow_duration_s",
)
RIG4_SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
RIG4_USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"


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


def solve_rig4_bench_mechanics(
    *,
    base_mass_kg: float = 220.0,
    cartridge_mass_kg: float = 250.0,
    bay_height_m: float = 1.55,
    floor_slope_deg: float = 1.0,
    arrest_impulse_mps2: float = 2.5,
    outrigger_extend_m: float = 0.60,
    outrigger_pad_area_total_m2: float = 0.020,
    jetter_pressure_pa: float = 12.0e6,
    jetter_flow_lpm: float = 10.0,
    hose_id_m: float = 0.0048,
    hose_length_m: float = 12.0,
    hose_friction_mu: float = 0.20,
    elbow_count_90deg: int = 2,
    tow_distance_m: float = 18.0,
    tow_speed_mps: float = 0.15,
    tire_friction_mu: float = 0.65,
) -> dict[str, Any]:
    """First-principles SI solver for Rig 4 side-approach clearances, outrigger tip/bearing, micro-jetter & T10 tow."""
    base_mass_kg = _finite(base_mass_kg, "base_mass_kg", positive=True)
    cartridge_mass_kg = _finite(cartridge_mass_kg, "cartridge_mass_kg", non_negative=True)
    bay_height_m = _finite(bay_height_m, "bay_height_m", positive=True)
    floor_slope_deg = _finite(floor_slope_deg, "floor_slope_deg")
    arrest_impulse_mps2 = _finite(arrest_impulse_mps2, "arrest_impulse_mps2", non_negative=True)
    outrigger_extend_m = _finite(outrigger_extend_m, "outrigger_extend_m", positive=True)
    outrigger_pad_area_total_m2 = _finite(outrigger_pad_area_total_m2, "outrigger_pad_area_total_m2", positive=True)
    jetter_pressure_pa = _finite(jetter_pressure_pa, "jetter_pressure_pa", positive=True)
    jetter_flow_lpm = _finite(jetter_flow_lpm, "jetter_flow_lpm", positive=True)
    hose_id_m = _finite(hose_id_m, "hose_id_m", positive=True)
    hose_length_m = _finite(hose_length_m, "hose_length_m", positive=True)
    hose_friction_mu = _finite(hose_friction_mu, "hose_friction_mu", non_negative=True)
    tow_distance_m = _finite(tow_distance_m, "tow_distance_m", positive=True)
    tow_speed_mps = _finite(tow_speed_mps, "tow_speed_mps", positive=True)
    tire_friction_mu = _finite(tire_friction_mu, "tire_friction_mu", positive=True)
    if isinstance(elbow_count_90deg, bool) or not isinstance(elbow_count_90deg, int) or elbow_count_90deg < 0:
        raise ConfigError("elbow_count_90deg must be integer >= 0")
    if abs(floor_slope_deg) > 10.0:
        raise ConfigError("floor_slope_deg must be within [-10, +10] deg")
    if bay_height_m > 2.20:
        raise ConfigError("bay_height_m exceeds spine clear envelope")

    # 1. Spine mock-bay & holonomic zero-clash clearances (true side-approach: 0.60 m face toward bay)
    m_serve_l, m_serve_w, m_serve_h = 0.85, 0.60, 1.40
    spine_h, spine_aisle_w, turn_node_w, terminal_w = 2.70, 1.50, 1.20, 0.90
    diag_m = math.hypot(m_serve_l, m_serve_w)
    turn_per_side_m = 0.5 * (turn_node_w - diag_m)
    straight_per_side_m = 0.5 * (spine_aisle_w - m_serve_w)
    side_approach_margin_m = spine_aisle_w - (0.60 + m_serve_w)
    terminal_per_side_m = 0.5 * (terminal_w - m_serve_w)
    overhead_margin_m = spine_h - (1.80 + 0.495)

    # Through-bolted 4x M12 Gr 8.8 spine bay rails (29 kN bolt capacity vs cantilevered cartridge)
    m12_cap_n = 29000.0
    ref_rail_mass_kg = max(cartridge_mass_kg, 250.0)
    m12_demand_n = (ref_rail_mass_kg * STANDARD_GRAVITY_MPS2 * 0.60) / 0.50
    m12_anchor_sf = m12_cap_n / m12_demand_n

    # 2. Deployable outrigger support polygon in TRUE SIDE-APPROACH Y-coordinates
    # Wheel pods sit at y = +/-0.21 m inside the 0.60 m side-approach width (matching CAD & DWG-R4-01).
    # 30 kg 48V LFP brick + drive pack bias base CG slightly aisle-ward to y_base_cg = -0.08 m.
    # Twin front outriggers extend 0.60 m ahead of bay-side wheel line -> y_out = +0.81 m (resting inside bay plinth),
    # keeping cartridge CG (y_cart = +0.56 m, 0.35 m ahead of bay-side wheel) 0.25 m INSIDE the support polygon!
    y_rear = -0.21
    y_front = 0.21
    y_out = y_front + outrigger_extend_m  # +0.81 m default
    y_base_cg = -0.08
    z_base_cg = 0.55
    y_cart_cg = y_front + 0.35  # +0.56 m
    z_cart_cg = bay_height_m
    total_mass = base_mass_kg + cartridge_mass_kg
    z_comb_cg = (base_mass_kg * z_base_cg + cartridge_mass_kg * z_cart_cg) / total_mass

    theta_rad = math.radians(abs(floor_slope_deg))
    g_cos = STANDARD_GRAVITY_MPS2 * math.cos(theta_rad)
    g_sin = STANDARD_GRAVITY_MPS2 * math.sin(theta_rad)

    # Strictly separate restoring (y_i < y_out) vs overturning (y_i > y_out) gravity moments
    m_restore_nm = g_cos * (
        base_mass_kg * max(0.0, y_out - y_base_cg) + cartridge_mass_kg * max(0.0, y_out - y_cart_cg)
    )
    m_gravity_overturn_nm = g_cos * (
        base_mass_kg * max(0.0, y_base_cg - y_out) + cartridge_mass_kg * max(0.0, y_cart_cg - y_out)
    )
    m_overturn_nm = m_gravity_overturn_nm + total_mass * (arrest_impulse_mps2 + g_sin) * z_comb_cg
    dynamic_tip_sf = m_restore_nm / m_overturn_nm if m_overturn_nm > 1e-9 else 99.0

    # Peak floor pad reaction (static moment about aisle-side wheel line y_rear + dynamic arrest transfer)
    l_ro = y_out - y_rear
    r_out_static_n = g_cos * (base_mass_kg * (y_base_cg - y_rear) + cartridge_mass_kg * (y_cart_cg - y_rear)) / l_ro
    r_out_peak_n = max(0.0, r_out_static_n + (m_overturn_nm / l_ro))
    pad_bearing_pa = r_out_peak_n / outrigger_pad_area_total_m2
    cartridge_inside_polygon = y_cart_cg < y_out

    # 3. DN 32-150 Micro-Jetter / Borescope branch-drain clearing:
    # Includes Darcy-Weisbach Blasius hose pressure loss + Euler-Eytelwein capstan drag + elbow bend stiffness!
    hose_od_mm = 8.5
    hose_min_bend_r_mm = 35.0
    dn40_elbow_r_mm = 60.0  # 1.5D swept DN40 (ID 36 mm)
    bend_clearance_ratio = dn40_elbow_r_mm / hose_min_bend_r_mm
    q_m3_s = jetter_flow_lpm / 60000.0
    hose_area_m2 = 0.25 * math.pi * hose_id_m * hose_id_m
    hose_vel_mps = q_m3_s / hose_area_m2
    re_hose = (hose_vel_mps * hose_id_m) / WATER_KINEMATIC_VISCOSITY_M2_S
    darcy_f = 64.0 / re_hose if re_hose < 2300.0 else 0.316 * (re_hose**-0.25)
    hose_pressure_drop_pa = darcy_f * (hose_length_m / hose_id_m) * (0.5 * WATER_DENSITY_KG_M3 * hose_vel_mps**2)
    nozzle_pressure_pa = jetter_pressure_pa - hose_pressure_drop_pa
    if nozzle_pressure_pa <= 0.0:
        raise ConfigError("micro-jetter hose Darcy-Weisbach pressure drop exceeds pump pressure")

    cd_nozzle = 0.88
    jet_vel_mps = cd_nozzle * math.sqrt(2.0 * nozzle_pressure_pa / WATER_DENSITY_KG_M3)
    mass_flow_kg_s = WATER_DENSITY_KG_M3 * q_m3_s
    # Commercial 4x rear 25-deg propulsion jets (80% flow) + 1x forward 0-deg cutting jet (20% flow)
    rear_angle_rad = math.radians(25.0)
    net_nozzle_thrust_n = mass_flow_kg_s * jet_vel_mps * (0.80 * math.cos(rear_angle_rad) - 0.20)
    hose_mass_per_m = 0.11  # water-filled 8.5 mm braided micro-hose
    straight_drag_n = hose_friction_mu * (hose_mass_per_m * hose_length_m * STANDARD_GRAVITY_MPS2)
    capstan_mult = math.exp(hose_friction_mu * (elbow_count_90deg * 0.5 * math.pi))
    elbow_stiffness_drag_n = 0.35 * elbow_count_90deg  # pressurized-hose bend resistance around 60 mm R elbows
    total_hose_drag_n = straight_drag_n * capstan_mult + elbow_stiffness_drag_n
    jetter_propulsion_sf = net_nozzle_thrust_n / total_hose_drag_n if total_hose_drag_n > 1e-9 else 99.0
    ppr_pressure_limit_mpa = 18.0

    # 4. T10 Stranded-Robot Tow Recovery (net rescue drawbar force after rescue robot's own slope & rolling demand)
    c_rr = 0.04
    turn_breakaway_factor = 1.5
    tow_drag_n = total_mass * STANDARD_GRAVITY_MPS2 * (c_rr * math.cos(theta_rad) + math.sin(theta_rad)) * turn_breakaway_factor
    rescue_net_drawbar_n = max(
        0.0,
        base_mass_kg
        * STANDARD_GRAVITY_MPS2
        * (tire_friction_mu * math.cos(theta_rad) - c_rr * math.cos(theta_rad) - math.sin(theta_rad)),
    )
    tow_traction_sf = rescue_net_drawbar_n / tow_drag_n if tow_drag_n > 1e-9 else 99.0
    loto_s = 45.0
    hitch_and_brake_release_s = 60.0
    straight_tow_s = tow_distance_m / tow_speed_mps
    vestibule_turn_s = 35.0
    total_tow_s = loto_s + hitch_and_brake_release_s + straight_tow_s + vestibule_turn_s

    return {
        "analysisId": "AN-V2R4-001A",
        "mockBayEnvelope_m": [3.60, 2.20, 2.70],
        "mServeEnvelope_m": [m_serve_l, m_serve_w, m_serve_h],
        "spineClearancesAndAnchors": {
            "mServePlanDiagonal_m": _r(diag_m, 5),
            "turnNode120PerSideClearance_m": _r(turn_per_side_m, 5),
            "aisle150StraightPerSideClearance_m": _r(straight_per_side_m, 4),
            "aisle150SideApproachMargin_m": _r(side_approach_margin_m, 4),
            "terminal090PerSideClearance_m": _r(terminal_per_side_m, 4),
            "overheadClearance180Blade_m": _r(overhead_margin_m, 4),
            "m12SpineAnchorDemand_N": _r(m12_demand_n, 1),
            "m12SpineAnchorSF": _r(m12_anchor_sf, 3),
            "meetsZeroClashAndAnchorGates": (
                turn_per_side_m >= 0.05 and side_approach_margin_m >= 0.25 and overhead_margin_m > 0.0 and m12_anchor_sf >= 4.0
            ),
        },
        "outriggerStabilityAndBearing": {
            "approachOrientation": "side_approach_0p60m_face_toward_bay",
            "sideApproachWheelTrack_m": _r(y_front - y_rear, 3),
            "baseMass_kg": _r(base_mass_kg, 1),
            "cartridgeMass_kg": _r(cartridge_mass_kg, 1),
            "bayHeight_m": _r(bay_height_m, 3),
            "floorSlope_deg": _r(floor_slope_deg, 2),
            "arrestImpulse_mps2": _r(arrest_impulse_mps2, 2),
            "outriggerExtendAheadOfAxle_m": _r(outrigger_extend_m, 3),
            "outriggerTipY_m": _r(y_out, 3),
            "cartridgeCgY_m": _r(y_cart_cg, 3),
            "cartridgeInsideSupportPolygon": cartridge_inside_polygon,
            "combinedCgHeight_m": _r(z_comb_cg, 4),
            "restoringMoment_Nm": _r(m_restore_nm, 2),
            "overturningMoment_Nm": _r(m_overturn_nm, 2),
            "dynamicTipSF": _r(dynamic_tip_sf, 3),
            "peakOutriggerFloorLoad_N": _r(r_out_peak_n, 1),
            "floorPadBearing_MPa": _r(pad_bearing_pa / 1.0e6, 4),
            "floorBearingCeiling_MPa": 0.50,
            "meetsStabilityAndBearingGates": (
                cartridge_inside_polygon and dynamic_tip_sf >= 1.50 and pad_bearing_pa <= 0.50e6
            ),
        },
        "microJetterBranchDrain": {
            "hoseOuterDiameter_mm": hose_od_mm,
            "hoseInnerDiameter_mm": _r(hose_id_m * 1000.0, 2),
            "hoseMinBendRadius_mm": hose_min_bend_r_mm,
            "dn40SweptElbowRadius_mm": dn40_elbow_r_mm,
            "bendClearanceRatio": _r(bend_clearance_ratio, 3),
            "operatingPressure_MPa": _r(jetter_pressure_pa / 1.0e6, 2),
            "hoseDarcyPressureDrop_MPa": _r(hose_pressure_drop_pa / 1.0e6, 3),
            "effectiveNozzlePressure_MPa": _r(nozzle_pressure_pa / 1.0e6, 3),
            "pprPipeSafeCeiling_MPa": ppr_pressure_limit_mpa,
            "flowRate_L_per_min": _r(jetter_flow_lpm, 2),
            "jetExitVelocity_mps": _r(jet_vel_mps, 2),
            "netRearPropulsionThrust_N": _r(net_nozzle_thrust_n, 3),
            "capstanMultiplier2x90Deg": _r(capstan_mult, 4),
            "totalHoseDragAt12m_N": _r(total_hose_drag_n, 3),
            "propulsionThrustSF": _r(jetter_propulsion_sf, 3),
            "meetsDrainJetterGates": (
                bend_clearance_ratio > 1.0
                and (jetter_pressure_pa / 1.0e6) <= ppr_pressure_limit_mpa
                and jetter_propulsion_sf >= 1.50
            ),
        },
        "t10StrandedTowRecovery": {
            "towedCombinedMass_kg": _r(total_mass, 1),
            "towDistance_m": _r(tow_distance_m, 1),
            "towSpeed_mps": _r(tow_speed_mps, 2),
            "requiredTowForce_N": _r(tow_drag_n, 1),
            "rescueNetDrawbarPull_N": _r(rescue_net_drawbar_n, 1),
            "towTractionSF": _r(tow_traction_sf, 3),
            "totalRecoveryDuration_s": _r(total_tow_s, 1),
            "t10Budget_s": 600.0,
            "meetsT10RecoveryGates": tow_traction_sf >= 2.0 and total_tow_s <= 600.0,
        },
        "gravity_mps2": STANDARD_GRAVITY_MPS2,
    }


def build_rig4_test_matrix() -> dict[str, Any]:
    """Build Phase 1 L9 cartridge-swap matrix (18 runs) + Phase 2 15-mission spine verification schedule."""
    l9_runs: list[dict[str, Any]] = []
    for idx, levels in enumerate(RIG4_L9_ARRAY, start=1):
        l9_runs.append(
            {
                "runId": f"R4-L9-{idx:02d}",
                "levels": list(levels),
                "cartridge_mass_kg": RIG4_FACTORS[0][2][levels[0]],
                "bay_height_m": RIG4_FACTORS[1][2][levels[1]],
                "floor_slope_deg": RIG4_FACTORS[2][2][levels[2]],
                "approach_offset_mm": RIG4_FACTORS[3][2][levels[3]],
                "replicates": RIG4_L9_REPLICATES,
            }
        )

    mission_runs: list[dict[str, Any]] = []
    for i, (mass, bay_h, note) in enumerate(
        (
            (90.0, 1.00, "Bay 1 hermetic R290/CO2 thermal blade swap + SSCB/900 kPa proof"),
            (45.0, 1.55, "Bay 2 SSCB DC busway cartridge swap + seeded short-circuit trip self-test"),
            (75.0, 1.00, "Bay 3 HP water-heater swap + dry-break spill & hydronic decay"),
            (180.0, 0.40, "Heavy 180 kg battery/thermal bay swap with full outrigger preload"),
            (250.0, 1.55, "Worst-case 250 kg top-bay (1.55 m) cartridge swap at +1.0 deg slope"),
        ),
        start=1,
    ):
        mission_runs.append(
            {
                "runId": f"R4-SWAP-{i:02d}",
                "missionType": "cartridge_swap_commission",
                "cartridge_mass_kg": mass,
                "bay_height_m": bay_h,
                "floor_slope_deg": 1.0 if mass >= 180.0 else 0.0,
                "approach_offset_mm": 8.0 if i % 2 == 1 else -8.0,
                "scenarioNote": note,
            }
        )
    for i, (dn, note) in enumerate(
        (
            (40, "DN 40 lavatory branch grease plug past 2x 90-deg swept elbows (12 m)"),
            (40, "DN 40 kitchen trap scale blockage + borescope clear check"),
            (50, "DN 50 shower branch soap/hair accumulation (10 m)"),
            (50, "DN 50 condensate + greywater branch sediment flush (12 m)"),
            (75, "DN 75 main branch transitional grease/mineral ring clear (12 m)"),
        ),
        start=1,
    ):
        mission_runs.append(
            {
                "runId": f"R4-DRAIN-{i:02d}",
                "missionType": "drain_micro_jetter",
                "cartridge_mass_kg": 25.0,
                "bay_height_m": 0.40,
                "floor_slope_deg": 0.0,
                "approach_offset_mm": 0.0,
                "drainNominalDiameter_mm": dn,
                "scenarioNote": note,
            }
        )
    for i, (mass, slope, note) in enumerate(
        (
            (0.0, 0.0, "Empty M-SERVE #1 drive loss mid-aisle -> T10 tow + 1.20 m turn"),
            (90.0, 0.0, "M-SERVE #1 stranded carrying 90 kg thermal blade"),
            (150.0, 0.5, "M-SERVE #1 stranded mid-aisle with 150 kg cartridge at 0.5 deg slope"),
            (250.0, 0.0, "M-SERVE #1 stranded carrying max 250 kg cartridge"),
            (250.0, 1.0, "Worst-case 470 kg combined mass uphill 1.0 deg + 1.20 m 90-deg turn"),
        ),
        start=1,
    ):
        mission_runs.append(
            {
                "runId": f"R4-TOW-{i:02d}",
                "missionType": "t10_tow_recovery",
                "cartridge_mass_kg": mass,
                "bay_height_m": 0.40,
                "floor_slope_deg": slope,
                "approach_offset_mm": 0.0,
                "scenarioNote": note,
            }
        )

    return {
        "phase1Design": "Taguchi L9(3^4) cartridge-swap stability matrix (9 conditions x 2 replicates = 18 runs)",
        "phase2Design": "15 spine maintenance mission runs (5x swap/commission, 5x DN 40-75 micro-jetter, 5x T10 stranded tow)",
        "factors": [{"name": n, "description": d, "levels": list(lv)} for n, d, lv in RIG4_FACTORS],
        "l9SwapRuns": l9_runs,
        "missionRuns": mission_runs,
        "phase1TotalRecords": len(l9_runs) * RIG4_L9_REPLICATES,
        "phase2TotalRecords": len(mission_runs),
        "totalAuditedRecords": len(l9_runs) * RIG4_L9_REPLICATES + len(mission_runs),
    }


def rig4_acceptance_gates() -> list[dict[str, Any]]:
    return [
        {"id": "G-R4-01", "name": "zeroClashNavigation", "target": "0 wall contacts across 1.50 m spine aisle, 1.20 m zero-radius turn (>=50 mm/side), and side extraction (>=250 mm margin)", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R4-02", "name": "outriggerStabilityAndBearing", "target": "outriggers preloaded before >50 kg pull (stowed on T10 tow), side-approach dynamic tip SF >= 1.50 @ 250 kg / 1.55 m / 2.5 m/s^2, bearing <= 0.50 MPa", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R4-03", "name": "swapTimeProveDeadAndSpill", "target": "bay cartridge swap <= 180 s (>0 s), prove-dead <= 1.0 V prior to unmate, MANIFOLD-6S dry-break spill < 5.0 mL", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R4-04", "name": "postSwapSscbAndHydronic", "target": "SSCB self-test trip <= 50 us (>0), IR >= 100 MOhm @ 500 V DC, PE <= 0.10 ohm (>0), 900 kPa proof decay <= 1.0 kPa", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R4-05", "name": "microJetterDrainClear", "target": "DN 40-75 bend clearance > 1.0, Darcy-corrected propulsion SF >= 1.50, pressure <= 18.0 MPa PP-R safe limit, flow restored 95-100%", "status": "ASSUMED_TARGET_UNREVIEWED"},
        {"id": "G-R4-06", "name": "t10StrandedTowRecovery", "target": "T10 stranded-robot tow recovery <= 600 s (>0 s) with outriggers stowed, net drawbar SF >= 2.0, prove-dead <= 1.0 V, and 0 wall contacts", "status": "ASSUMED_TARGET_UNREVIEWED"},
    ]


def _parse_bool(raw: str, field: str) -> bool:
    low = raw.strip().lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    raise ConfigError(f"{field}: expected boolean (true/false), got {raw!r}")


def parse_rig4_csv(csv_text: str) -> list[dict[str, Any]]:
    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=""), strict=True)
        if reader.fieldnames is None or tuple(reader.fieldnames) != RIG4_RECORD_FIELDS:
            raise ConfigError(f"Rig 4 CSV header mismatch; expected {RIG4_RECORD_FIELDS}, got {reader.fieldnames}")
        raw_rows = list(reader)
    except csv.Error as exc:
        raise ConfigError(f"malformed Rig 4 CSV: {exc}") from exc

    records: list[dict[str, Any]] = []
    for row_idx, row in enumerate(raw_rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"Rig 4 CSV row {row_idx} has wrong column count")
        rec: dict[str, Any] = {
            "phase": row["phase"].strip(),
            "run_id": row["run_id"].strip(),
            "mission_type": row["mission_type"].strip(),
            "outrigger_preloaded": _parse_bool(row["outrigger_preloaded"], f"row {row_idx}.outrigger_preloaded"),
        }
        for col in ("replicate", "wall_contacts"):
            try:
                rec[col] = int(row[col])
            except ValueError as exc:
                raise ConfigError(f"row {row_idx}.{col}: expected integer, got {row[col]!r}") from exc
        for col in (
            "cartridge_mass_kg",
            "bay_height_m",
            "floor_slope_deg",
            "approach_offset_mm",
            "dynamic_tip_sf",
            "floor_pad_bearing_MPa",
            "residual_bus_V",
            "swap_duration_s",
            "spill_mL",
            "sscb_trip_us",
            "insulation_500V_MOhm",
            "pe_resistance_ohm",
            "proof_drop_kPa",
            "jetter_pressure_MPa",
            "drain_flow_restored_pct",
            "tow_duration_s",
        ):
            try:
                rec[col] = _finite(float(row[col]), f"row {row_idx}.{col}")
            except ValueError as exc:
                raise ConfigError(f"row {row_idx}.{col}: expected float, got {row[col]!r}") from exc
        records.append(rec)
    if not records:
        raise ConfigError("Rig 4 CSV contains zero data rows")
    return records


def rig4_records_to_csv(records: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=RIG4_RECORD_FIELDS, lineterminator="\n")
    writer.writeheader()
    for rec in records:
        row = dict(rec)
        row["outrigger_preloaded"] = "true" if rec["outrigger_preloaded"] else "false"
        writer.writerow(row)
    return buf.getvalue()


def analyze_rig4_records(
    records: list[dict[str, Any]],
    *,
    provenance: str = RIG4_USER_PROVENANCE,
    mechanics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and gate-check Rig 4 L9 swap + 15-mission spine maintenance records."""
    if not records:
        raise ConfigError("Rig 4 record list must not be empty")
    if provenance not in (RIG4_SYNTHETIC_PROVENANCE, RIG4_USER_PROVENANCE):
        raise ConfigError(f"unsupported Rig 4 provenance: {provenance!r}")
    mech = mechanics if mechanics is not None else solve_rig4_bench_mechanics()
    nav_geom_ok = bool(mech["spineClearancesAndAnchors"]["meetsZeroClashAndAnchorGates"])
    stab_mech_ok = bool(mech["outriggerStabilityAndBearing"]["meetsStabilityAndBearingGates"])
    jetter_mech_ok = bool(mech["microJetterBranchDrain"]["meetsDrainJetterGates"])
    tow_mech_ok = bool(mech["t10StrandedTowRecovery"]["meetsT10RecoveryGates"])

    seen: set[tuple[str, str, int]] = set()
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        if set(rec.keys()) != set(RIG4_RECORD_FIELDS):
            raise ConfigError("Rig 4 record missing or unexpected fields")
        phase = rec["phase"]
        run_id = rec["run_id"]
        mission = rec["mission_type"]
        if phase not in ("swap_l9", "spine_missions"):
            raise ConfigError(f"unsupported Rig 4 phase: {phase!r}")
        if not run_id:
            raise ConfigError("Rig 4 run_id must be non-empty")
        if mission not in RIG4_MISSION_TYPES:
            raise ConfigError(f"unsupported mission_type: {mission!r}")
        if phase == "swap_l9" and mission != "cartridge_swap_commission":
            raise ConfigError("swap_l9 phase requires mission_type='cartridge_swap_commission'")
        if isinstance(rec["replicate"], bool) or not isinstance(rec["replicate"], int) or rec["replicate"] < 1:
            raise ConfigError("replicate must be integer >= 1")
        if isinstance(rec["wall_contacts"], bool) or not isinstance(rec["wall_contacts"], int) or rec["wall_contacts"] < 0:
            raise ConfigError("wall_contacts must be integer >= 0")
        if not isinstance(rec["outrigger_preloaded"], bool):
            raise ConfigError("outrigger_preloaded must be boolean")
        slope = _finite(rec["floor_slope_deg"], "floor_slope_deg")
        if abs(slope) > 10.0:
            raise ConfigError("floor_slope_deg must be within [-10, +10] deg")
        _finite(rec["approach_offset_mm"], "approach_offset_mm")
        for col in (
            "cartridge_mass_kg",
            "bay_height_m",
            "dynamic_tip_sf",
            "floor_pad_bearing_MPa",
            "residual_bus_V",
            "swap_duration_s",
            "spill_mL",
            "sscb_trip_us",
            "insulation_500V_MOhm",
            "pe_resistance_ohm",
            "proof_drop_kPa",
            "jetter_pressure_MPa",
            "drain_flow_restored_pct",
            "tow_duration_s",
        ):
            _finite(rec[col], col, non_negative=True)
        if rec["cartridge_mass_kg"] > 250.0:
            raise ConfigError("cartridge_mass_kg exceeds 250.0 kg rated bay ceiling")
        if rec["drain_flow_restored_pct"] > 100.0:
            raise ConfigError("drain_flow_restored_pct must be <= 100.0")
        key = (phase, run_id, rec["replicate"])
        if key in seen:
            raise ConfigError(f"duplicate Rig 4 record {key}")
        seen.add(key)
        groups.setdefault((phase, run_id), []).append(rec)

    runs: list[dict[str, Any]] = []
    for (phase, run_id), rows in sorted(groups.items()):
        # Enforce mission_type and test-condition consistency across replicates in ALL phases!
        for pname in ("cartridge_mass_kg", "bay_height_m", "floor_slope_deg", "approach_offset_mm", "mission_type"):
            if len({r[pname] for r in rows}) != 1:
                raise ConfigError(f"Rig 4 {phase}/{run_id} has inconsistent {pname} across replicates")
        mission = rows[0]["mission_type"]
        total_contacts = sum(r["wall_contacts"] for r in rows)
        min_tip_sf = min(r["dynamic_tip_sf"] for r in rows)
        max_bearing = max(r["floor_pad_bearing_MPa"] for r in rows)
        max_bus_v = max(r["residual_bus_V"] for r in rows)
        max_swap_s = max(r["swap_duration_s"] for r in rows)
        min_swap_s = min(r["swap_duration_s"] for r in rows)
        max_spill = max(r["spill_mL"] for r in rows)
        max_sscb_us = max(r["sscb_trip_us"] for r in rows)
        min_sscb_us = min(r["sscb_trip_us"] for r in rows)
        min_ir = min(r["insulation_500V_MOhm"] for r in rows)
        max_pe = max(r["pe_resistance_ohm"] for r in rows)
        min_pe = min(r["pe_resistance_ohm"] for r in rows)
        max_proof = max(r["proof_drop_kPa"] for r in rows)
        max_jet_mpa = max(r["jetter_pressure_MPa"] for r in rows)
        min_jet_mpa = min(r["jetter_pressure_MPa"] for r in rows)
        min_flow_pct = min(r["drain_flow_restored_pct"] for r in rows)
        max_tow_s = max(r["tow_duration_s"] for r in rows)
        min_tow_s = min(r["tow_duration_s"] for r in rows)

        is_swap = mission == "cartridge_swap_commission"
        is_drain = mission == "drain_micro_jetter"
        is_tow = mission == "t10_tow_recovery"

        if is_tow:
            # SR-V2R4-002: outriggers MUST be stowed (not preloaded) while towing!
            outrigger_ok = all(not r["outrigger_preloaded"] for r in rows)
        else:
            heavy_preloaded_ok = all(r["outrigger_preloaded"] or r["cartridge_mass_kg"] <= 50.0 for r in rows)
            outrigger_ok = stab_mech_ok and heavy_preloaded_ok and min_tip_sf >= 1.50 and max_bearing <= 0.50

        g_status = {
            "zeroClashNavigation": "PASS" if (nav_geom_ok and total_contacts == 0) else "FAIL",
            "outriggerStabilityAndBearing": "PASS" if outrigger_ok else "FAIL",
            "swapTimeProveDeadAndSpill": (
                "NOT_APPLICABLE"
                if not is_swap
                else ("PASS" if (0.0 < min_swap_s and max_swap_s <= 180.0 and max_bus_v <= 1.0 and max_spill < 5.0) else "FAIL")
            ),
            "postSwapSscbAndHydronic": (
                "NOT_APPLICABLE"
                if not is_swap
                else (
                    "PASS"
                    if (0.0 < min_sscb_us and max_sscb_us <= 50.0 and min_ir >= 100.0 and 0.0 < min_pe and max_pe <= 0.10 and max_proof <= 1.0)
                    else "FAIL"
                )
            ),
            "microJetterDrainClear": (
                "NOT_APPLICABLE"
                if not is_drain
                else ("PASS" if (jetter_mech_ok and 0.0 < min_jet_mpa and max_jet_mpa <= 18.0 and 95.0 <= min_flow_pct <= 100.0) else "FAIL")
            ),
            "t10StrandedTowRecovery": (
                "NOT_APPLICABLE"
                if not is_tow
                else ("PASS" if (tow_mech_ok and 0.0 < min_tow_s and max_tow_s <= 600.0 and max_bus_v <= 1.0) else "FAIL")
            ),
        }
        runs.append(
            {
                "phase": phase,
                "runId": run_id,
                "missionType": mission,
                "replicates": len(rows),
                "cartridgeMass_kg": _r(rows[0]["cartridge_mass_kg"], 1),
                "wallContacts": total_contacts,
                "minDynamicTipSF": _r(min_tip_sf, 3),
                "maxFloorPadBearing_MPa": _r(max_bearing, 4),
                "maxResidualBus_V": _r(max_bus_v, 3),
                "maxSwapDuration_s": _r(max_swap_s, 1),
                "maxSpill_mL": _r(max_spill, 4),
                "maxSscbTrip_us": _r(max_sscb_us, 2),
                "minInsulation500V_MOhm": _r(min_ir, 1),
                "maxPeResistance_ohm": _r(max_pe, 5),
                "maxProofDrop_kPa": _r(max_proof, 4),
                "maxJetterPressure_MPa": _r(max_jet_mpa, 2),
                "minDrainFlowRestored_pct": _r(min_flow_pct, 1),
                "maxTowDuration_s": _r(max_tow_s, 1),
                "gateStatus": {name: g_status[name] for name in RIG4_GATE_NAMES},
                "allGatesPass": all(g_status[name] in ("PASS", "NOT_APPLICABLE") for name in RIG4_GATE_NAMES),
            }
        )

    passing = [f"{r['phase']}/{r['runId']}" for r in runs if r["allGatesPass"]]
    swap_runs = [r for r in runs if r["missionType"] == "cartridge_swap_commission"]
    drain_runs = [r for r in runs if r["missionType"] == "drain_micro_jetter"]
    tow_runs = [r for r in runs if r["missionType"] == "t10_tow_recovery"]
    return {
        "dataProvenance": provenance,
        "recordCount": len(records),
        "runCount": len(runs),
        "runs": runs,
        "missionSummary": {
            "swapRunCount": len(swap_runs),
            "drainRunCount": len(drain_runs),
            "towRunCount": len(tow_runs),
            "allThreeMissionTypesVerified": bool(swap_runs and drain_runs and tow_runs),
            "minDynamicTipSF": _r(min(r["minDynamicTipSF"] for r in runs), 3),
            "maxSwapDuration_s": _r(max((r["maxSwapDuration_s"] for r in swap_runs), default=0.0), 1),
            "maxTowDuration_s": _r(max((r["maxTowDuration_s"] for r in tow_runs), default=0.0), 1),
            "totalWallContacts": sum(r["wallContacts"] for r in runs),
        },
        "passingRuns": passing,
        "passingRunCount": len(passing),
        "allRunsPassAllGates": len(passing) == len(runs),
    }


def synthetic_rig4_records() -> list[dict[str, Any]]:
    """Deterministic analyzer self-test records covering Phase 1 L9 (18) + Phase 2 spine missions (15)."""
    matrix = build_rig4_test_matrix()
    state = 20261219

    def u_pos() -> float:
        nonlocal state
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        return state / 2147483648.0

    records: list[dict[str, Any]] = []
    # Phase 1: L9 cartridge swap matrix (18 records, passing exact bay_height_m!)
    for run in matrix["l9SwapRuns"]:
        m = solve_rig4_bench_mechanics(
            cartridge_mass_kg=run["cartridge_mass_kg"],
            bay_height_m=run["bay_height_m"],
            floor_slope_deg=run["floor_slope_deg"],
        )
        stab = m["outriggerStabilityAndBearing"]
        for rep in range(1, RIG4_L9_REPLICATES + 1):
            records.append(
                {
                    "phase": "swap_l9",
                    "run_id": run["runId"],
                    "mission_type": "cartridge_swap_commission",
                    "replicate": rep,
                    "cartridge_mass_kg": run["cartridge_mass_kg"],
                    "bay_height_m": run["bay_height_m"],
                    "floor_slope_deg": run["floor_slope_deg"],
                    "approach_offset_mm": run["approach_offset_mm"],
                    "wall_contacts": 0,
                    "outrigger_preloaded": True,
                    "dynamic_tip_sf": round(stab["dynamicTipSF"] - 0.04 * u_pos(), 3),
                    "floor_pad_bearing_MPa": round(stab["floorPadBearing_MPa"] + 0.008 * u_pos(), 4),
                    "residual_bus_V": round(0.12 + 0.18 * u_pos(), 3),
                    "swap_duration_s": round(112.0 + 0.16 * run["cartridge_mass_kg"] + 6.0 * run["bay_height_m"] + 8.0 * u_pos(), 1),
                    "spill_mL": round(1.65 + 0.45 * u_pos(), 4),
                    "sscb_trip_us": round(34.0 + 8.0 * u_pos(), 2),
                    "insulation_500V_MOhm": round(460.0 - 45.0 * u_pos(), 1),
                    "pe_resistance_ohm": round(0.036 + 0.012 * u_pos(), 5),
                    "proof_drop_kPa": round(0.32 + 0.24 * u_pos(), 4),
                    "jetter_pressure_MPa": 0.0,
                    "drain_flow_restored_pct": 100.0,
                    "tow_duration_s": 0.0,
                }
            )

    # Phase 2: 15 spine maintenance mission scenarios
    for sc in matrix["missionRuns"]:
        mission = sc["missionType"]
        m = solve_rig4_bench_mechanics(
            cartridge_mass_kg=sc["cartridge_mass_kg"],
            bay_height_m=sc["bay_height_m"],
            floor_slope_deg=sc["floor_slope_deg"],
        )
        stab = m["outriggerStabilityAndBearing"]
        if mission == "cartridge_swap_commission":
            records.append(
                {
                    "phase": "spine_missions",
                    "run_id": sc["runId"],
                    "mission_type": mission,
                    "replicate": 1,
                    "cartridge_mass_kg": sc["cartridge_mass_kg"],
                    "bay_height_m": sc["bay_height_m"],
                    "floor_slope_deg": sc["floor_slope_deg"],
                    "approach_offset_mm": sc["approach_offset_mm"],
                    "wall_contacts": 0,
                    "outrigger_preloaded": True,
                    "dynamic_tip_sf": round(stab["dynamicTipSF"] - 0.03 * u_pos(), 3),
                    "floor_pad_bearing_MPa": round(stab["floorPadBearing_MPa"] + 0.006 * u_pos(), 4),
                    "residual_bus_V": round(0.10 + 0.15 * u_pos(), 3),
                    "swap_duration_s": round(118.0 + 0.15 * sc["cartridge_mass_kg"] + 7.0 * u_pos(), 1),
                    "spill_mL": round(1.80 + 0.40 * u_pos(), 4),
                    "sscb_trip_us": round(36.0 + 7.0 * u_pos(), 2),
                    "insulation_500V_MOhm": round(450.0 - 35.0 * u_pos(), 1),
                    "pe_resistance_ohm": round(0.038 + 0.010 * u_pos(), 5),
                    "proof_drop_kPa": round(0.35 + 0.20 * u_pos(), 4),
                    "jetter_pressure_MPa": 0.0,
                    "drain_flow_restored_pct": 100.0,
                    "tow_duration_s": 0.0,
                }
            )
        elif mission == "drain_micro_jetter":
            records.append(
                {
                    "phase": "spine_missions",
                    "run_id": sc["runId"],
                    "mission_type": mission,
                    "replicate": 1,
                    "cartridge_mass_kg": sc["cartridge_mass_kg"],
                    "bay_height_m": sc["bay_height_m"],
                    "floor_slope_deg": sc["floor_slope_deg"],
                    "approach_offset_mm": 0.0,
                    "wall_contacts": 0,
                    "outrigger_preloaded": True,
                    "dynamic_tip_sf": round(stab["dynamicTipSF"], 3),
                    "floor_pad_bearing_MPa": round(stab["floorPadBearing_MPa"], 4),
                    "residual_bus_V": 0.0,
                    "swap_duration_s": 0.0,
                    "spill_mL": 0.0,
                    "sscb_trip_us": 0.0,
                    "insulation_500V_MOhm": 500.0,
                    "pe_resistance_ohm": 0.035,
                    "proof_drop_kPa": 0.0,
                    "jetter_pressure_MPa": round(11.8 + 0.6 * u_pos(), 2),
                    "drain_flow_restored_pct": round(96.5 + 3.2 * u_pos(), 1),
                    "tow_duration_s": 0.0,
                }
            )
        else:
            # T10 moving tow MUST have outriggers stowed (outrigger_preloaded=False per SR-V2R4-002!)
            tow_s = m["t10StrandedTowRecovery"]["totalRecoveryDuration_s"] + 18.0 * u_pos()
            records.append(
                {
                    "phase": "spine_missions",
                    "run_id": sc["runId"],
                    "mission_type": mission,
                    "replicate": 1,
                    "cartridge_mass_kg": sc["cartridge_mass_kg"],
                    "bay_height_m": sc["bay_height_m"],
                    "floor_slope_deg": sc["floor_slope_deg"],
                    "approach_offset_mm": 0.0,
                    "wall_contacts": 0,
                    "outrigger_preloaded": False,
                    "dynamic_tip_sf": round(stab["dynamicTipSF"], 3),
                    "floor_pad_bearing_MPa": 0.0,
                    "residual_bus_V": round(0.08 + 0.12 * u_pos(), 3),
                    "swap_duration_s": 0.0,
                    "spill_mL": 0.0,
                    "sscb_trip_us": 0.0,
                    "insulation_500V_MOhm": 500.0,
                    "pe_resistance_ohm": 0.035,
                    "proof_drop_kPa": 0.0,
                    "jetter_pressure_MPa": 0.0,
                    "drain_flow_restored_pct": 100.0,
                    "tow_duration_s": round(tow_s, 1),
                }
            )
    return records


def run_acms_v2_rig4_suite(records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Assemble the deterministic Rig 4 M-SERVE + spine mock-bay suite, optionally analyzing user CSV records."""
    mechanics = solve_rig4_bench_mechanics()
    matrix = build_rig4_test_matrix()
    if records is None:
        analysis = analyze_rig4_records(
            synthetic_rig4_records(), provenance=RIG4_SYNTHETIC_PROVENANCE, mechanics=mechanics
        )
    else:
        analysis = analyze_rig4_records(records, provenance=RIG4_USER_PROVENANCE, mechanics=mechanics)
    return {
        "schema": ACMS_V2_RIG4_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "unitSystem": "SI",
        "benchMechanics": mechanics,
        "testMatrix": matrix,
        "acceptanceGates": rig4_acceptance_gates(),
        "recordAnalysis": analysis,
        "physicalProofRequired": [
            "Execute 18-run L9 side-approach cartridge swap matrix (50-250 kg, 0.40-1.55 m bay height, +/-1.0 deg slope) inside full-scale 2.70x1.50 m 3-bay mock spine with 0 wall contacts and 0.60 m outrigger preload",
            "Verify autonomous prove-dead <=1.0 V LOTO, 60-min shutter cycle, MANIFOLD-6S <5.0 mL spill, SSCB <=50 us seeded fault trip, IR >=100 MOhm, PE <=0.10 ohm, and 900 kPa proof decay <=1.0 kPa",
            "Clear seeded grease/scale plugs through 12 m DN 40/50/75 swept-elbow acrylic drain loop (<=18 MPa) and complete 5x T10 stranded-robot tow recoveries (up to 470 kg, outriggers stowed) in <=600 s",
        ],
        "exclusions": [
            "UL 263 / EN 1364 furnace certification of 60-min fire shutters and UL 489I solid-state circuit breaker short-circuit withstand listing",
            "Long-term biological biofilm drain fouling trials, wet-floor wheel-slip mapping across commercial flooring finishes, and seismic bay-frame shake tests",
        ],
        "limitations": [
            "Hose capstan friction, Blasius wall roughness, nozzle discharge coefficient, rolling resistance, and tire friction values are assumed and unreviewed",
            "Bundled analyzer records are synthetic self-test data and are never evidence of physical spine maintenance performance",
        ],
    }


def acms_v2_rig4_json(doc: dict[str, Any]) -> str:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_RIG4_SCHEMA",
    "RIG4_L9_ARRAY",
    "RIG4_MISSION_TYPES",
    "RIG4_RECORD_FIELDS",
    "RIG4_SYNTHETIC_PROVENANCE",
    "RIG4_USER_PROVENANCE",
    "acms_v2_rig4_json",
    "analyze_rig4_records",
    "build_rig4_test_matrix",
    "parse_rig4_csv",
    "rig4_acceptance_gates",
    "rig4_records_to_csv",
    "run_acms_v2_rig4_suite",
    "solve_rig4_bench_mechanics",
    "synthetic_rig4_records",
]

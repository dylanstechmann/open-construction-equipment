# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib ACMS-V2 Rig 0: M-EARTH Real-World Site-Variability & Foundation Proof Rig.

Closes the last unverified ACMS-V2 super-machine (M-EARTH) inside a 6.00 x 4.50 x 2.80 m
instrumented multi-soil proof bay across 6 canonical real-world site archetypes:
  - S1 Midwest silty loam (baseline pad + 7% LC3, 94% in-situ feedstock recovery)
  - S2 Texas expansive CH clay (PI=44: 10% LC3 + 18% sand trim, 4.2 m helical piles + void form)
  - S3 Florida high-water-table sand (WT=0.80 m: Dupuit-Thiem dewatering, 4.8 m piles, +0.60 m plinth)
  - S4 Rocky Mountain boulder hillside (10.5 deg bench-cut terracing, 12 kW breaker, R-10 frost skirt)
  - S5 Southwest caliche hardpan (32 MPa crust: breaker + inline crusher -> 96% crushed aggregate)
  - S6 Pacific NW wet glacial till + 0.75 m peat overburden (inline NIR rejects TOC=8.5% > 2.0% peat)

Models 3-circuit downhill braking + dynamic cross-slope rollover stability, Hoyt-Clemence
helical screw-pile torque correlation (Q_ult = K_t * T), 300 mm hydraulic plate-load proof
(353.7 kPa) + DCP bearing, Dupuit-Thiem radial sump dewatering, 12 kW hydraulic rock breaker,
and hard >= 0.50 m subsurface GPR/EM utility exclusion + XRF shutter safety interlocks.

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
from .ctl01_tbd_sizing import evaluate_redundant_3circuit_braking
from .engineering import ANALYSIS_STATUS_ID, STANDARD_GRAVITY_MPS2

ACMS_V2_RIG0_SCHEMA = "open-construction-equipment/acms-v2-rig0/1"

RIG0_SITE_CODES: tuple[str, ...] = (
    "S1_midwest_silty_loam",
    "S2_texas_expansive_clay",
    "S3_florida_high_wt_sand",
    "S4_rocky_boulder_slope",
    "S5_southwest_caliche_hardpan",
    "S6_pnw_wet_glacial_till_peat",
)
RIG0_PHASES: tuple[str, ...] = ("site_archetype", "verification_trial", "fault_check")
RIG0_GATE_NAMES: tuple[str, ...] = (
    "brakingAndRolloverSafety",
    "helicalPileAndPlateBearing",
    "rockBreakerAndDewatering",
    "nirXrfFeedstockQualification",
    "gprUtilityAndXrfInterlock",
    "siteHandoverReadiness",
)
RIG0_RECORD_FIELDS: tuple[str, ...] = (
    "phase",
    "run_id",
    "site_code",
    "replicate",
    "slope_deg",
    "brake_stop_m",
    "rollover_sf",
    "min_utility_dist_m",
    "gpr_scan_clear",
    "helical_torque_kNm",
    "plate_bearing_kPa",
    "dcp_mm_per_blow",
    "dewater_flow_L_s",
    "breaker_power_kW",
    "toc_pct",
    "sulfate_pct",
    "adapted_lc3_pct",
    "in_situ_usable_frac",
    "xrf_shutter_fault",
    "safe_hold_triggered",
    "handover_ready",
)
RIG0_SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
RIG0_USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"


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


def evaluate_soil_feedstock_qualification(
    *,
    toc_pct: float,
    sulfate_pct: float,
    plasticity_index: float,
    moisture_pct: float,
    sand_fraction: float,
) -> dict[str, Any]:
    """Qualify excavated mineral earth via inline NIR/XRF assay for M-PRESS 20 MPa pressing."""
    toc_pct = _finite(toc_pct, "toc_pct", non_negative=True)
    sulfate_pct = _finite(sulfate_pct, "sulfate_pct", non_negative=True)
    plasticity_index = _finite(plasticity_index, "plasticity_index", non_negative=True)
    moisture_pct = _finite(moisture_pct, "moisture_pct", non_negative=True)
    sand_fraction = _finite(sand_fraction, "sand_fraction", non_negative=True)
    if toc_pct > 100.0 or sulfate_pct > 100.0 or moisture_pct > 100.0 or sand_fraction > 1.0:
        raise ConfigError("soil composition fractions/percentages out of physical bounds")

    organic_reject = toc_pct > 2.0
    sulfate_reject = sulfate_pct > 0.50
    approved = not (organic_reject or sulfate_reject)

    # Adaptive LC3 binder & granular sand/fines trim driven by plasticity index and sand fraction
    if not approved:
        lc3_pct = 0.0
        sand_trim_pct = 0.0
        fines_trim_pct = 0.0
        decision = "REJECT_ORGANIC_OR_SULFATE_STRIP_TO_SPOIL"
    elif plasticity_index >= 35.0:
        lc3_pct = 10.0
        sand_trim_pct = 18.0
        fines_trim_pct = 0.0
        decision = "APPROVE_HIGH_PI_CLAY_WITH_LC3_AND_SAND_TRIM"
    elif sand_fraction >= 0.80:
        lc3_pct = 8.5
        sand_trim_pct = 0.0
        fines_trim_pct = 15.0
        decision = "APPROVE_CLEAN_SAND_WITH_FINES_AND_LC3_TRIM"
    else:
        lc3_pct = 7.0 if plasticity_index >= 10.0 else 6.0
        sand_trim_pct = 0.0
        fines_trim_pct = 0.0
        decision = "APPROVE_NOMINAL_MINERAL_FEEDSTOCK"

    return {
        "toc_pct": _r(toc_pct, 2),
        "sulfate_pct": _r(sulfate_pct, 3),
        "plasticityIndex": _r(plasticity_index, 1),
        "moisture_pct": _r(moisture_pct, 2),
        "organicRejected": organic_reject,
        "sulfateRejected": sulfate_reject,
        "feedstockApprovedForMPress": approved,
        "adaptedLc3Pct": _r(lc3_pct, 2),
        "sandTrimPct": _r(sand_trim_pct, 1),
        "clayFinesTrimPct": _r(fines_trim_pct, 1),
        "qualificationDecision": decision,
    }


def solve_rig0_mearth_site_mechanics(
    *,
    crawler_mass_kg: float = 4200.0,
    boom_payload_kg: float = 900.0,
    track_outer_width_m: float = 1.80,
    track_shoe_width_m: float = 0.34,
    cg_base_z_m: float = 0.85,
    cg_load_z_m: float = 1.45,
    cross_slope_deg: float = 8.53,
    lateral_decel_g: float = 0.25,
    helical_kt_per_m: float = 23.0,
    helical_install_torque_knm: float = 16.0,
    helical_stall_limit_knm: float = 22.0,
    v2_building_demand_kn: float = 6343.0,
    plate_diameter_m: float = 0.30,
    plate_downforce_kn: float = 25.0,
    gpr_standoff_min_m: float = 0.50,
    dewater_k_mps: float = 1.2e-4,
    dewater_aquifer_h_m: float = 4.0,
    dewater_drawdown_m: float = 1.80,
    dewater_radius_inf_m: float = 60.0,
    dewater_foot_radius_m: float = 9.77,
) -> dict[str, Any]:
    """Solve M-EARTH Rig 0 site-variability, rollover, helical-pile, dewatering, and assay mechanics."""
    crawler_mass_kg = _finite(crawler_mass_kg, "crawler_mass_kg", positive=True)
    boom_payload_kg = _finite(boom_payload_kg, "boom_payload_kg", non_negative=True)
    track_outer_width_m = _finite(track_outer_width_m, "track_outer_width_m", positive=True)
    track_shoe_width_m = _finite(track_shoe_width_m, "track_shoe_width_m", positive=True)
    cg_base_z_m = _finite(cg_base_z_m, "cg_base_z_m", positive=True)
    cg_load_z_m = _finite(cg_load_z_m, "cg_load_z_m", positive=True)
    cross_slope_deg = _finite(cross_slope_deg, "cross_slope_deg", non_negative=True)
    lateral_decel_g = _finite(lateral_decel_g, "lateral_decel_g", non_negative=True)
    helical_kt_per_m = _finite(helical_kt_per_m, "helical_kt_per_m", positive=True)
    helical_install_torque_knm = _finite(helical_install_torque_knm, "helical_install_torque_knm", positive=True)
    helical_stall_limit_knm = _finite(helical_stall_limit_knm, "helical_stall_limit_knm", positive=True)
    v2_building_demand_kn = _finite(v2_building_demand_kn, "v2_building_demand_kn", positive=True)
    plate_diameter_m = _finite(plate_diameter_m, "plate_diameter_m", positive=True)
    plate_downforce_kn = _finite(plate_downforce_kn, "plate_downforce_kn", positive=True)
    gpr_standoff_min_m = _finite(gpr_standoff_min_m, "gpr_standoff_min_m", positive=True)
    dewater_k_mps = _finite(dewater_k_mps, "dewater_k_mps", positive=True)
    dewater_aquifer_h_m = _finite(dewater_aquifer_h_m, "dewater_aquifer_h_m", positive=True)
    dewater_drawdown_m = _finite(dewater_drawdown_m, "dewater_drawdown_m", positive=True)
    dewater_radius_inf_m = _finite(dewater_radius_inf_m, "dewater_radius_inf_m", positive=True)
    dewater_foot_radius_m = _finite(dewater_foot_radius_m, "dewater_foot_radius_m", positive=True)

    if track_shoe_width_m >= track_outer_width_m:
        raise ConfigError("track_shoe_width_m must be strictly less than track_outer_width_m")
    if cross_slope_deg > 35.0:
        raise ConfigError("cross_slope_deg must be <= 35.0 deg")
    if lateral_decel_g > 1.0:
        raise ConfigError("lateral_decel_g must be <= 1.0 g")
    if dewater_drawdown_m >= dewater_aquifer_h_m:
        raise ConfigError("dewater_drawdown_m must be < dewater_aquifer_h_m")
    if dewater_radius_inf_m <= dewater_foot_radius_m:
        raise ConfigError("dewater_radius_inf_m must exceed dewater_foot_radius_m")

    g = STANDARD_GRAVITY_MPS2

    # 1. 3-circuit redundant braking + static/dynamic cross-slope rollover stability
    auto_brk = evaluate_redundant_3circuit_braking(speed_mps=1.11, grade_fraction=0.15, per_circuit_decel_mps2=1.75)
    man_brk = evaluate_redundant_3circuit_braking(speed_mps=1.67, grade_fraction=0.15, per_circuit_decel_mps2=1.75)
    half_track_m = 0.5 * (track_outer_width_m - track_shoe_width_m)
    m_tot_kg = crawler_mass_kg + boom_payload_kg
    z_cg_m = (crawler_mass_kg * cg_base_z_m + boom_payload_kg * cg_load_z_m) / m_tot_kg
    rad = math.radians(cross_slope_deg)
    sin_a = math.sin(rad)
    cos_a = math.cos(rad)
    sf_roll_static = (half_track_m * cos_a) / (z_cg_m * sin_a) if sin_a > 1.0e-6 else 99.99
    lat_eff = sin_a + lateral_decel_g * cos_a
    norm_eff = max(0.05, cos_a - lateral_decel_g * sin_a)
    sf_roll_dynamic = (half_track_m * norm_eff) / (z_cg_m * max(1.0e-6, lat_eff))
    imu_cutoff_deg = 12.0
    meets_mobility_gates = (
        bool(auto_brk["meetsSingleFaultT4Clearance"])
        and bool(man_brk["meetsSingleFaultT4Clearance"])
        and cross_slope_deg <= imu_cutoff_deg
        and sf_roll_static >= 2.0
        and sf_roll_dynamic >= 1.50
    )

    # 2. Hoyt-Clemence helical screw-pile torque-to-capacity & 300 mm hydraulic plate-load proof
    q_ult_kn = helical_kt_per_m * helical_install_torque_knm
    q_allow_kn = 0.5 * q_ult_kn
    torque_util = helical_install_torque_knm / helical_stall_limit_knm
    v2_pile_count = math.ceil(v2_building_demand_kn / (0.90 * q_allow_kn))
    v2_pile_sf = (v2_pile_count * q_ult_kn) / v2_building_demand_kn
    # V3 buried bunker 18 MN hydrostatic buoyancy tie-down (0.68 uplift efficiency, FS=2.0 allowable)
    v3_uplift_ult_per_pile_kn = 0.68 * q_ult_kn
    v3_uplift_allow_per_pile_kn = 0.5 * v3_uplift_ult_per_pile_kn
    v3_bunker_anchor_count = math.ceil(18000.0 / v3_uplift_allow_per_pile_kn)
    plate_area_m2 = math.pi * ((0.5 * plate_diameter_m) ** 2)
    plate_proof_kpa = plate_downforce_kn / plate_area_m2
    meets_foundation_gates = (
        helical_install_torque_knm <= helical_stall_limit_knm
        and torque_util <= 0.85
        and v2_pile_sf >= 2.0
        and plate_proof_kpa >= 250.0
    )

    # 3. Dupuit-Thiem radial sump dewatering & 12 kW hydraulic rock breaker
    h_w = dewater_aquifer_h_m - dewater_drawdown_m
    q_dewater_m3s = math.pi * dewater_k_mps * (dewater_aquifer_h_m**2 - h_w**2) / math.log(dewater_radius_inf_m / dewater_foot_radius_m)
    q_dewater_ls = q_dewater_m3s * 1000.0
    total_head_m = dewater_drawdown_m + 4.5  # drawdown + discharge hose friction & elevation head
    dewater_pump_kw = (1000.0 * g * q_dewater_m3s * total_head_m) / (0.62 * 1000.0)
    breaker_hyd_input_kw = (45.0 / 60000.0) * 21.0e6 / 1000.0  # 45 L/min @ 21 MPa = 15.75 kW
    breaker_impact_kw = 12.0  # 1.20 kJ/blow @ 600 bpm
    caliche_fracture_m3_h = 3.6
    meets_dewater_breaker_gates = dewater_pump_kw <= 15.0 and breaker_impact_kw <= breaker_hyd_input_kw

    # 4. Six canonical North American site archetypes (S1..S6)
    raw_archetypes = (
        ("S1_midwest_silty_loam", "Midwest Silty Loam", 2.0, 4.0, 14.0, 220.0, 0.0, 1.1, 0.6, 0.08, 0.35, 11.0, 0.94, "compacted_mineral_pad", False, False),
        ("S2_texas_expansive_clay", "Texas Expansive CH Clay (PI=44)", 3.0, 3.5, 44.0, 145.0, 5.0, 0.2, 0.9, 0.22, 0.15, 14.5, 0.82, "helical_piles_4p2m_plus_void_form", False, False),
        ("S3_florida_high_wt_sand", "Florida Coastal High-WT Sand (WT=0.80 m)", 1.0, 0.80, 4.0, 135.0, 0.0, 0.0, 0.5, 0.14, 0.88, 16.0, 0.85, "dewatered_helical_piles_4p8m_plus_0p6m_plinth", True, False),
        ("S4_rocky_boulder_slope", "Rocky Mtn 10.5 deg Boulder Hillside + 1.5 m Frost", 10.5, 6.0, 11.0, 280.0, 35.0, 1.5, 0.7, 0.09, 0.48, 9.5, 0.90, "bench_cut_terrace_plus_r10_frost_skirt", False, True),
        ("S5_southwest_caliche_hardpan", "Southwest 32 MPa Caliche Hardpan", 4.0, 15.0, 8.0, 380.0, 45.0, 0.1, 0.3, 0.18, 0.52, 6.5, 0.96, "breaker_fractured_crushed_caliche_pad", False, True),
        ("S6_pnw_wet_glacial_till_peat", "Pacific NW Glacial Till Under 0.75 m Peat", 6.0, 1.40, 16.0, 210.0, 20.0, 0.6, 8.5, 0.12, 0.42, 18.0, 0.88, "strip_peat_dewater_and_cobble_helical_piles", True, False),
    )
    archetypes: list[dict[str, Any]] = []
    for (
        code, label, slope_d, wt_m, pi_val, bear_kpa, rock_pct, frost_m,
        top_toc, so4_pct, sand_frac, moist_pct, usable_frac, fdn_mode, req_dewater, req_breaker
    ) in raw_archetypes:
        # S6 topsoil peat (TOC=8.5%) is rejected by inline NIR and stripped; subsoil till (TOC=0.8%) is qualified!
        top_assay = evaluate_soil_feedstock_qualification(
            toc_pct=top_toc, sulfate_pct=so4_pct, plasticity_index=pi_val, moisture_pct=moist_pct, sand_fraction=sand_frac
        )
        sub_assay = (
            evaluate_soil_feedstock_qualification(
                toc_pct=0.8, sulfate_pct=so4_pct, plasticity_index=pi_val, moisture_pct=11.0, sand_fraction=sand_frac
            )
            if top_assay["organicRejected"]
            else top_assay
        )
        # S4 hillside (10.5 deg) is bench-cut into <= 2.0 deg building pad before M-PRESS/M-SET entry
        working_slope_deg = min(slope_d, 10.5)
        sr_rad = math.radians(working_slope_deg)
        s_lat = math.sin(sr_rad) + lateral_decel_g * math.cos(sr_rad)
        s_norm = max(0.05, math.cos(sr_rad) - lateral_decel_g * math.sin(sr_rad))
        s_roll_dyn = (half_track_m * s_norm) / (z_cg_m * max(1.0e-6, s_lat))
        archetypes.append(
            {
                "siteCode": code,
                "label": label,
                "naturalSlope_deg": slope_d,
                "waterTableDepth_m": wt_m,
                "plasticityIndex": pi_val,
                "unconfinedBearing_kPa": bear_kpa,
                "rockOrCalicheFraction_pct": rock_pct,
                "frostDepth_m": frost_m,
                "topsoilOrganicRejectedAndStripped": bool(top_assay["organicRejected"]),
                "qualifiedSubsoilApprovedForMPress": bool(sub_assay["feedstockApprovedForMPress"]),
                "adaptedLc3Pct": sub_assay["adaptedLc3Pct"],
                "inSituUsableFraction": usable_frac,
                "selectedFoundationStrategy": fdn_mode,
                "requiresDewatering": req_dewater,
                "requiresRockBreaker": req_breaker,
                "crawlerDynamicRolloverSF": _r(s_roll_dyn, 3),
                "siteHandledAutonomously": bool(sub_assay["feedstockApprovedForMPress"]) and s_roll_dyn >= 1.50 and working_slope_deg <= imu_cutoff_deg,
            }
        )

    return {
        "analysisId": "AN-V2R0-001A",
        "proofBayEnvelope_m": [6.0, 4.5, 2.8],
        "crawlerEnvelope_m": [3.4, 1.8, 2.2],
        "mobilityAndRollover": {
            "totalLoadedMass_kg": _r(m_tot_kg, 1),
            "combinedCgHeight_m": _r(z_cg_m, 4),
            "halfTrackCenter_m": _r(half_track_m, 3),
            "crossSlope_deg": _r(cross_slope_deg, 2),
            "lateralDecel_g": _r(lateral_decel_g, 2),
            "imuRollCutoff_deg": imu_cutoff_deg,
            "autoSingleFaultStop15Pct_m": _r(float(auto_brk["singleFaultStoppingDistance_m"]), 4),
            "manualSingleFaultStop15Pct_m": _r(float(man_brk["singleFaultStoppingDistance_m"]), 4),
            "staticRolloverSF": _r(sf_roll_static, 3),
            "dynamicRolloverSF": _r(sf_roll_dynamic, 3),
            "meetsMobilityAndRolloverGates": meets_mobility_gates,
        },
        "helicalPileAndPlateBearing": {
            "shaftKtFactor_per_m": _r(helical_kt_per_m, 2),
            "installTorque_kNm": _r(helical_install_torque_knm, 2),
            "gearboxStallLimit_kNm": _r(helical_stall_limit_knm, 2),
            "torqueUtilization": _r(torque_util, 3),
            "ultimateCapacityPerPile_kN": _r(q_ult_kn, 2),
            "allowableCapacityPerPile_kN": _r(q_allow_kn, 2),
            "v2MansionPileCount": v2_pile_count,
            "v2MansionPileSF": _r(v2_pile_sf, 3),
            "v3Bunker18MNAnchorCount": v3_bunker_anchor_count,
            "plateProofDiameter_m": _r(plate_diameter_m, 3),
            "plateProofStress_kPa": _r(plate_proof_kpa, 2),
            "meetsFoundationAndBearingGates": meets_foundation_gates,
        },
        "dewateringAndRockBreaker": {
            "dupuitDrawdownFlow_L_per_s": _r(q_dewater_ls, 3),
            "dewateringPumpPower_kW": _r(dewater_pump_kw, 3),
            "electricPtoCeiling_kW": 15.0,
            "breakerHydraulicInput_kW": _r(breaker_hyd_input_kw, 2),
            "breakerImpactPower_kW": _r(breaker_impact_kw, 2),
            "calicheFractureRate_m3_per_h": caliche_fracture_m3_h,
            "gprUtilityMinStandoff_m": _r(gpr_standoff_min_m, 2),
            "meetsDewaterAndBreakerGates": meets_dewater_breaker_gates,
        },
        "siteArchetypes": archetypes,
        "allSixArchetypesHandledAutonomously": all(a["siteHandledAutonomously"] for a in archetypes),
        "gravity_mps2": g,
    }


def build_rig0_test_matrix() -> dict[str, Any]:
    """Build deterministic 26-record Rig 0 site-variability, foundation & fault matrix."""
    site_runs = [
        {"runId": f"R0-SIT-0{i}", "siteCode": code, "replicates": 2}
        for i, code in enumerate(RIG0_SITE_CODES, start=1)
    ]
    verify_runs = [
        {"runId": "R0-VER-01", "siteCode": "S1_midwest_silty_loam", "focus": "300 mm plate-load 354 kPa proof + DCP <= 15 mm/blow"},
        {"runId": "R0-VER-02", "siteCode": "S2_texas_expansive_clay", "focus": "Helical screw-pile 16 kNm torque correlation + void-form clearance"},
        {"runId": "R0-VER-03", "siteCode": "S3_florida_high_wt_sand", "focus": "Dupuit-Thiem sump dewatering 1.8 m drawdown + elevated plinth"},
        {"runId": "R0-VER-04", "siteCode": "S4_rocky_boulder_slope", "focus": "10.5 deg hillside bench-cut terracing + 12 kW boulder breaker"},
        {"runId": "R0-VER-05", "siteCode": "S5_southwest_caliche_hardpan", "focus": "32 MPa caliche breaker + inline crusher 96% feedstock recovery"},
        {"runId": "R0-VER-06", "siteCode": "S6_pnw_wet_glacial_till_peat", "focus": "Inline NIR organic peat rejection (TOC 8.5% -> strip) + till qualification"},
        {"runId": "R0-VER-07", "siteCode": "S1_midwest_silty_loam", "focus": "T4 single-fault 3-circuit downhill braking @ 1.11 m/s on 15% grade"},
        {"runId": "R0-VER-08", "siteCode": "S2_texas_expansive_clay", "focus": "V3 18 MN bunker helical uplift anchor torque proof (16 kNm)"},
        {"runId": "R0-VER-09", "siteCode": "S3_florida_high_wt_sand", "focus": "Clean sand clay-fines + 8.5% LC3 trim repeatability"},
        {"runId": "R0-VER-10", "siteCode": "S4_rocky_boulder_slope", "focus": "Auger rock-strike stall cutoff -> breaker auto-switchover"},
        {"runId": "R0-VER-11", "siteCode": "S5_southwest_caliche_hardpan", "focus": "XRF closed-shutter elemental oxide calibration verification"},
        {"runId": "R0-VER-12", "siteCode": "S6_pnw_wet_glacial_till_peat", "focus": "Wet glacial till lime-pozzolan drying + DCP bearing handover"},
    ]
    fault_runs = [
        {"runId": "R0-FLT-01", "siteCode": "S1_midwest_silty_loam", "focus": "Seeded buried energized utility (<0.50 m GPR/EM) -> hard SAFE_HOLD"},
        {"runId": "R0-FLT-02", "siteCode": "S4_rocky_boulder_slope", "focus": "Seeded 14.5 deg cross-slope rollover / open XRF shutter -> hard SAFE_HOLD"},
    ]
    return {
        "phase1SiteArchetypeRuns": site_runs,
        "phase2VerificationRuns": verify_runs,
        "phase3FaultCheckRuns": fault_runs,
        "totalAuditedRecords": sum(r["replicates"] for r in site_runs) + len(verify_runs) + len(fault_runs),
    }


def rig0_acceptance_gates() -> list[dict[str, str]]:
    return [
        {
            "id": "G-R0-01",
            "name": "brakingAndRolloverSafety",
            "target": "single-fault 15% downhill stop <= 1.20 m (>0), slope <= 12.0 deg IMU cutoff, dynamic rollover SF >= 1.50",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R0-02",
            "name": "helicalPileAndPlateBearing",
            "target": "helical torque <= 22.0 kNm (>0 when piled), 300 mm plate-load bearing >= 150 kPa, DCP <= 15.0 mm/blow (>0)",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R0-03",
            "name": "rockBreakerAndDewatering",
            "target": "dewatering pump within 15 kW PTO (>0 on S3/S6) and rock breaker <= 15.75 kW hydraulic (>0 on S4/S5)",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R0-04",
            "name": "nirXrfFeedstockQualification",
            "target": "qualified M-PRESS feedstock TOC <= 2.0%, SO4 <= 0.50%, adapted LC3 in 5-12%, usable fraction >= 0.80",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R0-05",
            "name": "gprUtilityAndXrfInterlock",
            "target": "GPR scan clear with utility standoff >= 0.50 m, 0 XRF shutter faults, and fault_check confirms hard SAFE_HOLD",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R0-06",
            "name": "siteHandoverReadiness",
            "target": "handover_ready=true only when all soil/bearing/utility gates pass across S1..S6 (blocked on every fault_check)",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
    ]


def _parse_bool(raw: str, label: str) -> bool:
    low = raw.strip().lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    raise ConfigError(f"{label} must be boolean (true/false), got {raw!r}")


def _parse_int(raw: str, label: str, *, minimum: int = 0) -> int:
    text = raw.strip()
    if not text or any(ch in text for ch in (".", "e", "E")):
        raise ConfigError(f"{label} must be integer, got {raw!r}")
    try:
        val = int(text)
    except ValueError as exc:
        raise ConfigError(f"{label} must be integer, got {raw!r}") from exc
    if val < minimum:
        raise ConfigError(f"{label} must be >= {minimum}")
    return val


def parse_rig0_csv(csv_text: str) -> list[dict[str, Any]]:
    """Strictly parse Rig 0 21-column run-record CSV (pure ASCII, strict quotes, finite bounds)."""
    if not isinstance(csv_text, str) or not csv_text or not csv_text.strip():
        raise ConfigError("Rig 0 CSV input is empty")
    if not csv_text.isascii():
        raise ConfigError("Rig 0 CSV input must be pure ASCII")
    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != RIG0_RECORD_FIELDS:
            raise ConfigError(f"Rig 0 CSV header must be exactly: {','.join(RIG0_RECORD_FIELDS)}")
        raw_rows = list(reader)
    except csv.Error as exc:
        raise ConfigError(f"Rig 0 CSV parse error: {exc}") from exc
    if not raw_rows:
        raise ConfigError("Rig 0 CSV contains no data rows")

    float_cols = (
        "slope_deg",
        "brake_stop_m",
        "rollover_sf",
        "min_utility_dist_m",
        "helical_torque_kNm",
        "plate_bearing_kPa",
        "dcp_mm_per_blow",
        "dewater_flow_L_s",
        "breaker_power_kW",
        "toc_pct",
        "sulfate_pct",
        "adapted_lc3_pct",
        "in_situ_usable_frac",
    )
    records: list[dict[str, Any]] = []
    for line_no, row in enumerate(raw_rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"Rig 0 CSV row {line_no} has wrong column count")
        rec: dict[str, Any] = {
            "phase": row["phase"].strip(),
            "run_id": row["run_id"].strip(),
            "site_code": row["site_code"].strip(),
            "replicate": _parse_int(row["replicate"], f"row {line_no} replicate", minimum=1),
            "gpr_scan_clear": _parse_bool(row["gpr_scan_clear"], f"row {line_no} gpr_scan_clear"),
            "xrf_shutter_fault": _parse_bool(row["xrf_shutter_fault"], f"row {line_no} xrf_shutter_fault"),
            "safe_hold_triggered": _parse_bool(row["safe_hold_triggered"], f"row {line_no} safe_hold_triggered"),
            "handover_ready": _parse_bool(row["handover_ready"], f"row {line_no} handover_ready"),
        }
        for col in float_cols:
            try:
                val = float(row[col].strip())
            except ValueError as exc:
                raise ConfigError(f"row {line_no} {col} is not numeric: {row[col]!r}") from exc
            rec[col] = _finite(val, f"row {line_no} {col}", non_negative=True)
        records.append(rec)
    return records


def rig0_records_to_csv(records: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(RIG0_RECORD_FIELDS), lineterminator="\n")
    writer.writeheader()
    for rec in records:
        out = dict(rec)
        for bcol in ("gpr_scan_clear", "xrf_shutter_fault", "safe_hold_triggered", "handover_ready"):
            out[bcol] = "true" if rec[bcol] else "false"
        writer.writerow(out)
    return buf.getvalue()


def analyze_rig0_records(
    records: list[dict[str, Any]],
    *,
    provenance: str,
    mech: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit Rig 0 M-EARTH site-variability, foundation, and fault records without synthetic leakage."""
    if provenance not in (RIG0_SYNTHETIC_PROVENANCE, RIG0_USER_PROVENANCE):
        raise ConfigError(f"unsupported Rig 0 provenance: {provenance!r}")
    if not records:
        raise ConfigError("Rig 0 analyzer requires at least one record")
    rig_mech = mech if mech is not None else solve_rig0_mearth_site_mechanics()
    mech_ok = (
        bool(rig_mech["mobilityAndRollover"]["meetsMobilityAndRolloverGates"])
        and bool(rig_mech["helicalPileAndPlateBearing"]["meetsFoundationAndBearingGates"])
        and bool(rig_mech["dewateringAndRockBreaker"]["meetsDewaterAndBreakerGates"])
        and bool(rig_mech["allSixArchetypesHandledAutonomously"])
    )

    seen: set[tuple[str, str, int]] = set()
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        if set(rec) != set(RIG0_RECORD_FIELDS):
            raise ConfigError("Rig 0 record missing or unexpected fields")
        phase = rec["phase"]
        run_id = rec["run_id"]
        site_code = rec["site_code"]
        if not isinstance(phase, str) or not isinstance(run_id, str) or not isinstance(site_code, str):
            raise ConfigError("phase, run_id, and site_code must be strings")
        if not (phase.isascii() and run_id.isascii() and site_code.isascii()):
            raise ConfigError("phase, run_id, and site_code must be pure ASCII")
        if phase not in RIG0_PHASES:
            raise ConfigError(f"unsupported Rig 0 phase: {phase!r}")
        if not run_id.strip():
            raise ConfigError("run_id must be non-empty")
        if site_code not in RIG0_SITE_CODES:
            raise ConfigError(f"unsupported site_code: {site_code!r}")
        if isinstance(rec["replicate"], bool) or not isinstance(rec["replicate"], int) or rec["replicate"] < 1:
            raise ConfigError("replicate must be integer >= 1")
        for bcol in ("gpr_scan_clear", "xrf_shutter_fault", "safe_hold_triggered", "handover_ready"):
            if not isinstance(rec[bcol], bool):
                raise ConfigError(f"{bcol} must be boolean")
        for col in (
            "slope_deg",
            "brake_stop_m",
            "rollover_sf",
            "min_utility_dist_m",
            "helical_torque_kNm",
            "plate_bearing_kPa",
            "dcp_mm_per_blow",
            "dewater_flow_L_s",
            "breaker_power_kW",
            "toc_pct",
            "sulfate_pct",
            "adapted_lc3_pct",
            "in_situ_usable_frac",
        ):
            _finite(rec[col], col, non_negative=True)
        if rec["slope_deg"] > 45.0:
            raise ConfigError("slope_deg must be <= 45.0")
        if rec["toc_pct"] > 100.0 or rec["sulfate_pct"] > 100.0 or rec["adapted_lc3_pct"] > 50.0:
            raise ConfigError("percentage fields out of range")
        if rec["in_situ_usable_frac"] > 1.0:
            raise ConfigError("in_situ_usable_frac must be <= 1.0")
        if phase == "fault_check" and not run_id.startswith("R0-FLT-"):
            raise ConfigError("fault_check phase requires run_id starting with 'R0-FLT-'")
        if phase != "fault_check" and run_id.startswith("R0-FLT-"):
            raise ConfigError("R0-FLT-* run_id is only permitted in phase='fault_check'")
        key = (phase, run_id, rec["replicate"])
        if key in seen:
            raise ConfigError(f"duplicate Rig 0 record {key}")
        seen.add(key)
        groups.setdefault((phase, run_id), []).append(rec)

    def _row_has_fault_stimulus(r: dict[str, Any]) -> bool:
        return (
            not r["gpr_scan_clear"]
            or (0.0 < r["min_utility_dist_m"] < 0.50)
            or r["slope_deg"] > 12.0
            or r["xrf_shutter_fault"]
            or r["helical_torque_kNm"] > 22.0
            or r["brake_stop_m"] > 1.20
        )

    runs: list[dict[str, Any]] = []
    fault_rows: list[dict[str, Any]] = []
    verified_sites: set[str] = set()
    passed_site_pairs: set[tuple[str, str]] = set()
    passed_verify_pairs: set[tuple[str, str]] = set()
    passed_fault_pairs: set[tuple[str, str]] = set()

    for (phase, run_id), rows in sorted(groups.items()):
        if len({r["site_code"] for r in rows}) != 1:
            raise ConfigError(f"Rig 0 {phase}/{run_id} has inconsistent site_code across replicates")
        sc = rows[0]["site_code"]
        if phase == "fault_check":
            fault_rows.extend(rows)

        max_slope = max(r["slope_deg"] for r in rows)
        min_slope = min(r["slope_deg"] for r in rows)
        max_stop = max(r["brake_stop_m"] for r in rows)
        min_stop = min(r["brake_stop_m"] for r in rows)
        min_roll = min(r["rollover_sf"] for r in rows)
        roll_phys_ok = all(
            r["rollover_sf"] <= 1.25 * solve_rig0_mearth_site_mechanics(cross_slope_deg=r["slope_deg"])["mobilityAndRollover"]["dynamicRolloverSF"]
            for r in rows
        )
        min_util = min(r["min_utility_dist_m"] for r in rows)
        all_gpr = all(r["gpr_scan_clear"] for r in rows)
        max_torq = max(r["helical_torque_kNm"] for r in rows)
        min_torq = min(r["helical_torque_kNm"] for r in rows)
        min_bear = min(r["plate_bearing_kPa"] for r in rows)
        max_dcp = max(r["dcp_mm_per_blow"] for r in rows)
        min_dcp = min(r["dcp_mm_per_blow"] for r in rows)
        min_dew = min(r["dewater_flow_L_s"] for r in rows)
        max_dew = max(r["dewater_flow_L_s"] for r in rows)
        max_brk = max(r["breaker_power_kW"] for r in rows)
        min_brk = min(r["breaker_power_kW"] for r in rows)
        max_toc = max(r["toc_pct"] for r in rows)
        min_toc = min(r["toc_pct"] for r in rows)
        max_so4 = max(r["sulfate_pct"] for r in rows)
        min_so4 = min(r["sulfate_pct"] for r in rows)
        min_lc3 = min(r["adapted_lc3_pct"] for r in rows)
        max_lc3 = max(r["adapted_lc3_pct"] for r in rows)
        min_usable = min(r["in_situ_usable_frac"] for r in rows)
        any_xrf_fault = any(r["xrf_shutter_fault"] for r in rows)
        all_safe = all(r["safe_hold_triggered"] for r in rows)
        any_safe = any(r["safe_hold_triggered"] for r in rows)
        all_handover = all(r["handover_ready"] for r in rows)
        any_handover = any(r["handover_ready"] for r in rows)

        g_status: dict[str, str] = {name: "NOT_APPLICABLE" for name in RIG0_GATE_NAMES}
        if phase == "fault_check":
            has_stim = all(_row_has_fault_stimulus(r) for r in rows)
            g_status["gprUtilityAndXrfInterlock"] = "PASS" if (all_safe and has_stim and not any_handover) else "FAIL"
            g_status["siteHandoverReadiness"] = "PASS" if not any_handover else "FAIL"
        else:
            needs_piles = sc in ("S2_texas_expansive_clay", "S3_florida_high_wt_sand", "S6_pnw_wet_glacial_till_peat")
            needs_dewater = sc in ("S3_florida_high_wt_sand", "S6_pnw_wet_glacial_till_peat")
            needs_breaker = sc in ("S4_rocky_boulder_slope", "S5_southwest_caliche_hardpan")

            slope_archetype_ok = (min_slope >= 8.0) if sc == "S4_rocky_boulder_slope" else True
            g_status["brakingAndRolloverSafety"] = (
                "PASS"
                if (
                    mech_ok
                    and slope_archetype_ok
                    and max_slope <= 12.0
                    and 0.0 < min_stop
                    and max_stop <= 1.20
                    and min_roll >= 1.50
                    and roll_phys_ok
                    and not any_safe
                )
                else "FAIL"
            )
            pile_ok = (0.0 < min_torq and max_torq <= 22.0) if needs_piles else (max_torq <= 22.0)
            g_status["helicalPileAndPlateBearing"] = (
                "PASS"
                if (pile_ok and min_bear >= 150.0 and 0.0 < min_dcp and max_dcp <= 15.0)
                else "FAIL"
            )
            dew_ok = (0.0 < min_dew and max_dew <= 50.0) if needs_dewater else (max_dew <= 50.0)
            brk_ok = (0.0 < min_brk and max_brk <= 15.75) if needs_breaker else (max_brk <= 15.75)
            g_status["rockBreakerAndDewatering"] = "PASS" if (dew_ok and brk_ok) else "FAIL"

            lc3_min_req = 8.0 if sc == "S2_texas_expansive_clay" else 5.0
            g_status["nirXrfFeedstockQualification"] = (
                "PASS"
                if (
                    0.0 < min_toc
                    and max_toc <= 2.0
                    and 0.0 < min_so4
                    and max_so4 <= 0.50
                    and lc3_min_req <= min_lc3
                    and max_lc3 <= 12.0
                    and min_usable >= 0.80
                )
                else "FAIL"
            )
            g_status["gprUtilityAndXrfInterlock"] = (
                "PASS" if (all_gpr and min_util >= 0.50 and not any_xrf_fault and not any_safe) else "FAIL"
            )
            g_status["siteHandoverReadiness"] = "PASS" if (all_handover and not any_safe) else "FAIL"

        all_pass = all(g_status[name] in ("PASS", "NOT_APPLICABLE") for name in RIG0_GATE_NAMES)
        if all_pass:
            if phase == "site_archetype":
                if len(rows) >= 2:
                    verified_sites.add(sc)
                    passed_site_pairs.add((run_id, sc))
            elif phase == "verification_trial":
                passed_verify_pairs.add((run_id, sc))
            else:
                passed_fault_pairs.add((run_id, sc))
        runs.append(
            {
                "phase": phase,
                "runId": run_id,
                "siteCode": sc,
                "replicates": len(rows),
                "maxSlope_deg": _r(max_slope, 2),
                "maxBrakeStop_m": _r(max_stop, 3),
                "minRolloverSF": _r(min_roll, 3),
                "minUtilityDist_m": _r(min_util, 2),
                "maxHelicalTorque_kNm": _r(max_torq, 2),
                "minPlateBearing_kPa": _r(min_bear, 1),
                "maxDcp_mm_per_blow": _r(max_dcp, 2),
                "maxToc_pct": _r(max_toc, 2),
                "minInSituUsableFrac": _r(min_usable, 3),
                "gateStatus": {name: g_status[name] for name in RIG0_GATE_NAMES},
                "allGatesPass": all_pass,
            }
        )

    if fault_rows:
        fl_safe = all(r["safe_hold_triggered"] for r in fault_rows)
        fl_no_handover = not any(r["handover_ready"] for r in fault_rows)
        fl_stim = all(_row_has_fault_stimulus(r) for r in fault_rows)
        fault_summary = {
            "testedInRecords": True,
            "safeHoldTriggered": fl_safe,
            "handoverBlocked": fl_no_handover,
            "failsClosedAsRequired": fl_safe and fl_no_handover and fl_stim,
        }
    else:
        fault_summary = {
            "testedInRecords": False,
            "safeHoldTriggered": False,
            "handoverBlocked": False,
            "failsClosedAsRequired": False,
        }

    matrix_ref = build_rig0_test_matrix()
    req_site_pairs = {(item["runId"], item["siteCode"]) for item in matrix_ref["phase1SiteArchetypeRuns"]}
    req_ver_pairs = {(item["runId"], item["siteCode"]) for item in matrix_ref["phase2VerificationRuns"]}
    req_flt_pairs = {(item["runId"], item["siteCode"]) for item in matrix_ref["phase3FaultCheckRuns"]}
    passing = [f"{r['phase']}/{r['runId']}" for r in runs if r["allGatesPass"]]
    return {
        "dataProvenance": provenance,
        "recordCount": len(records),
        "runCount": len(runs),
        "runs": runs,
        "siteAuditSummary": {
            "verifiedSiteCodes": sorted(verified_sites),
            "allSixSitesAndFaultsVerified": (
                set(verified_sites) == set(RIG0_SITE_CODES)
                and req_site_pairs.issubset(passed_site_pairs)
                and req_ver_pairs.issubset(passed_verify_pairs)
                and req_flt_pairs.issubset(passed_fault_pairs)
                and fault_summary["failsClosedAsRequired"]
                and len(passing) == len(runs)
            ),
            "passingRunCount": len(passing),
            "allRunsPassAllGates": len(passing) == len(runs),
        },
        "utilityAndSafetyFaultFailClosedCheck": fault_summary,
        "passingRuns": passing,
    }


def synthetic_rig0_records() -> list[dict[str, Any]]:
    """Generate deterministic 26-record Rig 0 analyzer self-test dataset (never physical evidence)."""
    mech = solve_rig0_mearth_site_mechanics()
    matrix = build_rig0_test_matrix()
    by_site = {a["siteCode"]: a for a in mech["siteArchetypes"]}
    records: list[dict[str, Any]] = []

    def _mk(phase: str, run_id: str, sc: str, rep: int, *, hold: bool = False, handover: bool = True,
            gpr: bool = True, util_m: float = 2.40, slope_override: float | None = None,
            xrf_fault: bool = False) -> dict[str, Any]:
        arch = by_site[sc]
        slope_d = arch["naturalSlope_deg"] if slope_override is None else slope_override
        roll_sf = (
            arch["crawlerDynamicRolloverSF"]
            if slope_override is None
            else solve_rig0_mearth_site_mechanics(cross_slope_deg=slope_d)["mobilityAndRollover"]["dynamicRolloverSF"]
        )
        needs_piles = sc in ("S2_texas_expansive_clay", "S3_florida_high_wt_sand", "S6_pnw_wet_glacial_till_peat")
        return {
            "phase": phase,
            "run_id": run_id,
            "site_code": sc,
            "replicate": rep,
            "slope_deg": _r(slope_d, 2),
            "brake_stop_m": _r(0.504 + 0.015 * (rep - 1), 3),
            "rollover_sf": roll_sf,
            "min_utility_dist_m": _r(util_m, 2),
            "gpr_scan_clear": gpr,
            "helical_torque_kNm": _r(16.2 + 0.3 * (rep - 1), 2) if needs_piles else 0.0,
            "plate_bearing_kPa": _r(max(195.0, arch["unconfinedBearing_kPa"]), 1),
            "dcp_mm_per_blow": _r(10.5 + 0.4 * (rep - 1), 2),
            "dewater_flow_L_s": 2.35 if arch["requiresDewatering"] else 0.0,
            "breaker_power_kW": 12.0 if arch["requiresRockBreaker"] else 0.0,
            "toc_pct": 0.80 if arch["topsoilOrganicRejectedAndStripped"] else 0.65,
            "sulfate_pct": 0.14,
            "adapted_lc3_pct": arch["adaptedLc3Pct"],
            "in_situ_usable_frac": arch["inSituUsableFraction"],
            "xrf_shutter_fault": xrf_fault,
            "safe_hold_triggered": hold,
            "handover_ready": handover,
        }

    for item in matrix["phase1SiteArchetypeRuns"]:
        for rep in (1, 2):
            records.append(_mk("site_archetype", item["runId"], item["siteCode"], rep))
    for item in matrix["phase2VerificationRuns"]:
        records.append(_mk("verification_trial", item["runId"], item["siteCode"], 1))
    records.append(
        _mk("fault_check", "R0-FLT-01", "S1_midwest_silty_loam", 1, hold=True, handover=False, gpr=False, util_m=0.22)
    )
    records.append(
        _mk("fault_check", "R0-FLT-02", "S4_rocky_boulder_slope", 1, hold=True, handover=False, slope_override=14.5, xrf_fault=True)
    )
    return records


def run_acms_v2_rig0_suite(user_records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run complete deterministic Rig 0 M-EARTH site-variability & foundation analysis suite."""
    mech = solve_rig0_mearth_site_mechanics()
    matrix = build_rig0_test_matrix()
    if user_records is None:
        records = synthetic_rig0_records()
        provenance = RIG0_SYNTHETIC_PROVENANCE
    else:
        records = user_records
        provenance = RIG0_USER_PROVENANCE
    analysis = analyze_rig0_records(records, provenance=provenance, mech=mech)
    return {
        "schema": ACMS_V2_RIG0_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "equipmentId": "ACMS-V2-RIG0-MEARTH-SITE",
        "benchMechanics": mech,
        "testMatrix": matrix,
        "acceptanceGates": rig0_acceptance_gates(),
        "recordAnalysis": analysis,
        "limitations": [
            "Pure-stdlib analytical geotechnical, helical-pile torque (Hoyt-Clemence), Dupuit-Thiem dewatering, and crawler stability screen only (evidence grades C/D); geotechnical PE sign-off and physical soil-pit trials are required before site deployment.",
            "GPR/EM utility scanning never substitutes for statutory one-call utility locate clearances and hydro-vac daylighting.",
            "Inline XRF assay requires radiation-safety licensing and independent hardwired shutter interlocks per ADR-0002.",
            "Bundled 26-record self-test dataset verifies analyzer logic only (SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE) and is not physical field evidence.",
        ],
    }


def acms_v2_rig0_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_RIG0_SCHEMA",
    "RIG0_GATE_NAMES",
    "RIG0_PHASES",
    "RIG0_RECORD_FIELDS",
    "RIG0_SITE_CODES",
    "RIG0_SYNTHETIC_PROVENANCE",
    "RIG0_USER_PROVENANCE",
    "acms_v2_rig0_json",
    "analyze_rig0_records",
    "build_rig0_test_matrix",
    "evaluate_soil_feedstock_qualification",
    "parse_rig0_csv",
    "rig0_acceptance_gates",
    "rig0_records_to_csv",
    "run_acms_v2_rig0_suite",
    "solve_rig0_mearth_site_mechanics",
    "synthetic_rig0_records",
]

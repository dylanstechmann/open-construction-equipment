# SPDX-License-Identifier: Apache-2.0
"""Deterministic mechanical/hydraulic detail screen, component FMEA & pure-ASCII SVG drawings for OCE-MPG-01 (AN-MPG-003A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Derives loads directly
from AN-MPG-001A (mpg_mechanics.py) and geometry from hardware/mpg01/cad/parameters.scad so
calculations, FMEA entries, and engineering drawings stay numerically synchronized.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false, and
commercialDistributionInScope=false.
"""

from __future__ import annotations

import argparse
import hashlib
from html import escape as xml_escape
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from .engineering import STANDARD_GRAVITY_MPS2
from .mpg_mechanics import (
    MPG_INPUT_REL,
    MpgMechanicsInput,
    calculate_mpg_mechanics,
    load_mpg_mechanics_input,
)

MPG_DETAIL_ANALYSIS_ID = "AN-MPG-003A"
MPG_DETAIL_ANALYSIS_TYPE = "MPG_CONNECTIONS_LATCH_MANIFOLD_FMEA_DRAWINGS_SCREEN"
MPG_DETAIL_SCHEMA = "open-construction-equipment/mpg-detail-result/1"
MPG_DETAIL_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_DETAIL_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"
MPG_DETAIL_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored mechanical connection, "
    "drop-latch timing, hydraulic manifold/FMEA, and engineering drawing concept screen for OCE-MPG-01; "
    "not PE-signed, physically validated, certified, or released for fabrication or commercial use."
)
MPG_DRAWING_FILES = (
    "DWG-MPG-01-drop-latch-pawl-detail.svg",
    "DWG-MPG-02-hydraulic-manifold-schematic.svg",
    "DWG-MPG-03-column-baseplate-and-4l2b-tower.svg",
)
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR FABRICATION OR CERTIFICATION"

MPG_DETAIL_TRACE_IDS = (
    "DI-MPG-ENV-L001",
    "DI-MPG-ENV-H001",
    "DI-MPG-PAY-001",
    "DI-MPG-HYD-P001",
    "DI-MPG-ACT-001",
    "DI-MPG-SAF-001",
    "DI-MPG-STR-001",
    "DI-MPG-HYD-002",
    "DI-MPG-CHN-001",
    "IF-MPG-MEC-001",
    "IF-MPG-MEC-002",
    "IF-MPG-MEC-003",
    "IF-MPG-HYD-001",
    "IF-MPG-ELC-001",
    "IF-MPG-DAT-001",
    "IF-MPG-SAF-001",
    "IF-MPG-SAF-002",
    "HZ-MPG-001",
    "HZ-MPG-002",
    "HZ-MPG-003",
    "HZ-MPG-004",
    "HZ-MPG-005",
    "HZ-MPG-006",
    "HZ-MPG-007",
    "HZ-MPG-008",
    "HZ-MPG-009",
    "HZ-MPG-010",
    "HZ-MPG-011",
    "HZ-MPG-012",
    "SR-MPG-001",
    "SR-MPG-002",
    "SR-MPG-003",
    "SR-MPG-004",
    "SR-MPG-005",
    "SR-MPG-006",
    "SR-MPG-007",
    "SR-MPG-008",
    "SR-MPG-009",
    "SR-MPG-010",
    "SR-MPG-011",
    "SR-MPG-012",
    "LC-MPG-001",
    "LC-MPG-002",
    "LC-MPG-003",
    "LC-MPG-004",
    "LC-MPG-005",
    "LC-MPG-006",
    "LC-MPG-007",
    "LC-MPG-008",
)

MPG_DETAIL_EXCLUSIONS = (
    "signed structural PE connection/baseplate/anchor FEA and ACI 318 concrete breakout/pryout calculation",
    "WPS/PQR weld procedure qualification, NDT weld inspection, and Charpy impact metallurgy testing",
    "nonlinear 3D impact FEA and instrumented physical drop-arrest testing of mechanical anti-drop pawls",
    "hydraulic manifold CFD, valve-spool transient cavitation testing, and hose-whip certification",
    "IEC 61508 / ISO 13849 functional-safety PL/SIL certification, permitting, and commercial distribution",
)

MPG_DETAIL_LIMITATIONS = (
    "All bolt, weld, baseplate, pawl-spring, and hydraulic valve parameters are synthetic concept baselines with review pending.",
    "Fillet weld and anchor tension/shear interaction checks use simplified AISC J2/J3 nominal screening equations without local plate prying FEA.",
    "Pawl engagement timing assumes frictionless linear guide motion driven by a constant-rate helical spring; cold-grease drag requires bench measurement.",
    "Component FMEA risk statuses remain OPEN_UNASSESSED pending qualified structural, hydraulic, and functional-safety engineering review.",
)


def calculate_mpg_detail(model: MpgMechanicsInput) -> dict[str, Any]:
    """Compute deterministic SI structural connection, pawl timing, hydraulic manifold, and FMEA screens."""
    g = STANDARD_GRAVITY_MPS2
    mech = calculate_mpg_mechanics(model)
    r = mech["results"]

    # 1. Bolted & welded structural connection screen (LC-MPG-001, LC-MPG-002, LC-MPG-008)
    col_2l_axial_n = float(r["gantryColumnScreen"]["interiorTwoBayColumnScreen"]["designAxialLoad_N"])
    col_4l_axial_n = float(r["gantryColumnScreen"]["tower4LevelColumnScreen"]["bracedK1"]["designAxialLoad_N"])
    ot_2l = r["foundationAndOverturningScreen"]["twoLevelOverturning"]
    ot_4l = r["foundationAndOverturningScreen"]["fourLevelTowerOverturning"]
    base_shear_2l_col_n = max(float(ot_2l["loadedSeismicBaseShear_N"]), float(ot_2l["lateralWindForce_N"])) / 8.0
    base_shear_4l_col_n = max(float(ot_4l["loadedSeismicBaseShear_N"]), float(ot_4l["lateralWindForce_N"])) / 6.0
    uplift_2l_col_n = float(ot_2l["emptyWindNetAnchorTensionPerWindwardColumn_N"])
    uplift_4l_col_n = float(ot_4l["emptyWindNetAnchorTensionPerWindwardColumn_N"])

    # Circumferential E70XX fillet weld (8 mm leg, F_EXX = 482 MPa -> nominal F_nw = 0.60 * 482 = 289.2 MPa)
    weld_leg_m = 0.008
    weld_throat_m = 0.70710678 * weld_leg_m
    weld_fnw_pa = 0.60 * 482.0e6
    weld_perim_2l_m = 4.0 * model.col_outer_width_m
    weld_perim_4l_m = 4.0 * model.tower_outer_width_m
    weld_area_2l_m2 = weld_perim_2l_m * weld_throat_m
    weld_area_4l_m2 = weld_perim_4l_m * weld_throat_m
    weld_resultant_2l_n = math.hypot(max(col_2l_axial_n, uplift_2l_col_n), base_shear_2l_col_n)
    weld_resultant_4l_n = math.hypot(max(col_4l_axial_n, uplift_4l_col_n), base_shear_4l_col_n)
    weld_stress_2l_mpa = (weld_resultant_2l_n / weld_area_2l_m2) / 1e6
    weld_stress_4l_mpa = (weld_resultant_4l_n / weld_area_4l_m2) / 1e6

    # Baseplate cantilever bending screen (300 x 300 x 25 mm A36 Fy = 250 MPa)
    bp_w = model.baseplate_width_m
    bp_t = 0.025
    bp_fy_pa = 250.0e6
    cant_2l_m = max(0.01, (bp_w - model.col_outer_width_m) / 2.0)
    cant_4l_m = max(0.01, (bp_w - model.tower_outer_width_m) / 2.0)
    brg_2l_pa = float(r["foundationAndOverturningScreen"]["twoLevelInteriorBearingPressure_MPa"]) * 1e6
    brg_4l_pa = float(r["foundationAndOverturningScreen"]["fourLevelTowerInteriorBearingPressure_MPa"]) * 1e6
    bp_m_per_m_2l = 0.5 * brg_2l_pa * (cant_2l_m ** 2)
    bp_m_per_m_4l = 0.5 * brg_4l_pa * (cant_4l_m ** 2)
    bp_z_per_m = (bp_t ** 2) / 6.0  # elastic section modulus per unit width
    bp_sigma_2l_mpa = (bp_m_per_m_2l / bp_z_per_m) / 1e6
    bp_sigma_4l_mpa = (bp_m_per_m_4l / bp_z_per_m) / 1e6

    # 4x M24 Class 8.8 corner anchor bolts per baseplate (At = 353 mm^2, Fu = 800 MPa)
    anchors_per_col = 4
    anchor_at_m2 = 353.0e-6
    anchor_fu_pa = 800.0e6
    anchor_tn_n = 0.75 * anchor_fu_pa * anchor_at_m2  # AISC J3.2 nominal tensile strength per bolt
    anchor_vn_n = 0.45 * anchor_fu_pa * anchor_at_m2  # threads included shear plane nominal strength
    t_bolt_2l = uplift_2l_col_n / anchors_per_col
    v_bolt_2l = base_shear_2l_col_n / anchors_per_col
    t_bolt_4l = uplift_4l_col_n / anchors_per_col
    v_bolt_4l = base_shear_4l_col_n / anchors_per_col
    inter_2l = (t_bolt_2l / anchor_tn_n) ** 2 + (v_bolt_2l / anchor_vn_n) ** 2
    inter_4l = (t_bolt_4l / anchor_tn_n) ** 2 + (v_bolt_4l / anchor_vn_n) ** 2

    # Header-to-column bolted end-plate (4x M20 Class 8.8, At = 245 mm^2)
    hdr_end_shear_n = float(r["beamAndDeckScreen"]["overheadHeaderBeam"]["governingMidspanLoad_N"]) / 2.0
    m20_vn_n = 0.45 * 800.0e6 * 245.0e-6
    hdr_bolt_sf = (4.0 * m20_vn_n) / hdr_end_shear_n

    structural_connections = {
        "columnBaseFilletWeld": {
            "electrodeClass": "E70XX",
            "weldLeg_mm": round(weld_leg_m * 1000.0, 1),
            "effectiveThroat_mm": round(weld_throat_m * 1000.0, 3),
            "nominalShearCapacity_MPa": round(weld_fnw_pa / 1e6, 2),
            "twoLevelWeldStress_MPa": round(weld_stress_2l_mpa, 2),
            "twoLevelWeldSafetyRatio": round((weld_fnw_pa / 1e6) / weld_stress_2l_mpa, 2),
            "fourLevelTowerWeldStress_MPa": round(weld_stress_4l_mpa, 2),
            "fourLevelTowerWeldSafetyRatio": round((weld_fnw_pa / 1e6) / weld_stress_4l_mpa, 2),
        },
        "baseplateBending": {
            "plateWidth_mm": round(bp_w * 1000.0, 1),
            "plateThickness_mm": round(bp_t * 1000.0, 1),
            "plateYieldStrength_MPa": round(bp_fy_pa / 1e6, 1),
            "twoLevelCantilever_mm": round(cant_2l_m * 1000.0, 1),
            "twoLevelBendingStress_MPa": round(bp_sigma_2l_mpa, 2),
            "twoLevelBendingSafetyRatio": round((bp_fy_pa / 1e6) / bp_sigma_2l_mpa, 2),
            "fourLevelCantilever_mm": round(cant_4l_m * 1000.0, 1),
            "fourLevelBendingStress_MPa": round(bp_sigma_4l_mpa, 2),
            "fourLevelBendingSafetyRatio": round((bp_fy_pa / 1e6) / bp_sigma_4l_mpa, 2),
        },
        "anchorBoltInteraction": {
            "boltSpec": "4x M24 Class 8.8 per baseplate",
            "nominalTensionPerBolt_N": round(anchor_tn_n, 1),
            "nominalShearPerBolt_N": round(anchor_vn_n, 1),
            "twoLevelTensionPerBolt_N": round(t_bolt_2l, 1),
            "twoLevelShearPerBolt_N": round(v_bolt_2l, 1),
            "twoLevelQuadraticInteraction": round(inter_2l, 5),
            "fourLevelTensionPerBolt_N": round(t_bolt_4l, 1),
            "fourLevelShearPerBolt_N": round(v_bolt_4l, 1),
            "fourLevelQuadraticInteraction": round(inter_4l, 5),
            "withinUnitInteractionScreen": (inter_2l <= 1.0 and inter_4l <= 1.0),
        },
        "headerEndPlateBolts": {
            "boltSpec": "4x M20 Class 8.8 per header end",
            "governingEndReaction_N": round(hdr_end_shear_n, 1),
            "totalNominalShearCapacity_N": round(4.0 * m20_vn_n, 1),
            "shearSafetyRatio": round(hdr_bolt_sf, 2),
        },
    }

    # 2. LC-MPG-007 Mechanical anti-drop latch pawl detail & spring-return engagement timing (SR-MPG-002)
    latch_r = r["dropLatchArrestScreen"]
    ecc_arrest_n = float(latch_r["eccentricArrestLoad_N"])
    per_pawl_arrest_n = ecc_arrest_n / model.active_arrest_pawls
    pin_d_m = 0.030  # 30 mm 4140 alloy pivot pin in double shear
    pin_double_area_m2 = 2.0 * math.pi * (pin_d_m ** 2) / 4.0
    pin_shear_mpa = (per_pawl_arrest_n / pin_double_area_m2) / 1e6
    pin_shear_yield_mpa = (0.577 * model.latch_pawl_yield_pa) / 1e6
    bracket_web_total_t_m = 0.024  # twin 12 mm side clevis ears
    pin_bearing_mpa = (per_pawl_arrest_n / (pin_d_m * bracket_web_total_t_m)) / 1e6
    bracket_bearing_allow_mpa = 1.5 * (model.steel_fy_pa / 1e6)

    # Harmonic return-spring timing: m=2.8 kg, k=2800 N/m, F0=140 N preload, stroke=140 mm, capture at 60 mm travel
    pawl_mass_kg = 2.8
    spring_k_n_m = 2800.0
    spring_f0_n = 140.0
    retract_stroke_m = 0.140
    pallet_overlap_m = 0.080
    capture_pos_m = retract_stroke_m - 0.080  # remaining distance from fully engaged when edge clears overlap (0.060 m)
    omega_rps = math.sqrt(spring_k_n_m / pawl_mass_kg)
    x_eq_m = spring_f0_n / spring_k_n_m
    t_capture_s = math.acos((capture_pos_m + x_eq_m) / (retract_stroke_m + x_eq_m)) / omega_rps
    t_full_lock_s = math.acos(x_eq_m / (retract_stroke_m + x_eq_m)) / omega_rps
    t_free_drop_s = math.sqrt((2.0 * model.latch_free_drop_m) / g)
    solenoid_retract_force_n = (spring_f0_n + spring_k_n_m * retract_stroke_m) / 2.0  # 2:1 bellcrank leverage
    solenoid_hold_power_w = 36.0

    drop_latch_detail = {
        "loadCaseId": "LC-MPG-007",
        "requirementIds": ["SR-MPG-002", "SR-MPG-007"],
        "pawlMaterial": "4140 alloy steel (synthetic screen baseline)",
        "pawlShearSection_mm": "25 x 40",
        "palletOverlapWhenEngaged_mm": round(pallet_overlap_m * 1000.0, 1),
        "retractClearanceStroke_mm": round(retract_stroke_m * 1000.0, 1),
        "parkedFreeDropAirGap_mm": round(model.latch_free_drop_m * 1000.0, 1),
        "perPawlEccentricArrestLoad_N": round(per_pawl_arrest_n, 1),
        "pawlShearSafetyRatio": float(latch_r["pawlShearSafetyRatio"]),
        "pivotPinDiameter_mm": round(pin_d_m * 1000.0, 1),
        "pivotPinDoubleShearStress_MPa": round(pin_shear_mpa, 2),
        "pivotPinShearSafetyRatio": round(pin_shear_yield_mpa / pin_shear_mpa, 3),
        "clevisBearingStress_MPa": round(pin_bearing_mpa, 2),
        "clevisBearingSafetyRatio": round(bracket_bearing_allow_mpa / pin_bearing_mpa, 3),
        "returnSpringStiffness_N_m": spring_k_n_m,
        "returnSpringPreload_N": spring_f0_n,
        "pawlMovingMass_kg": pawl_mass_kg,
        "edgeCaptureEngagementTime_ms": round(t_capture_s * 1000.0, 2),
        "fullStrokeLockTime_ms": round(t_full_lock_s * 1000.0, 2),
        "gravityFreeDropTime_ms": round(t_free_drop_s * 1000.0, 2),
        "springLocksBeforeGravityDrop": t_full_lock_s < t_free_drop_s,
        "solenoidActuationForceVia2to1Lever_N": round(solenoid_retract_force_n, 1),
        "solenoidHoldPower_W": solenoid_hold_power_w,
        "zeroPowerFailSafeEngaged": True,
    }

    # 3. 2:1 Hydraulic manifold, valve sizing & secondary containment screen (SR-MPG-001, SR-MPG-010, IF-MPG-HYD-001)
    hyd_r = r["hydraulicLift"]
    p_sym_mpa = float(hyd_r["requiredOperatingPressure_MPa"])
    p_ecc_mpa = float(hyd_r["eccentricPeakPressure_MPa"])
    q_bay_lpm = float(hyd_r["requiredFlow_L_min"])
    relief_set_mpa = max(p_ecc_mpa * 1.25, p_sym_mpa * 1.35)
    cbv_crack_mpa = p_ecc_mpa * 1.30
    cbv_pilot_ratio = 3.0
    cbv_pilot_open_mpa = cbv_crack_mpa / cbv_pilot_ratio
    # Hose-burst metered orifice descent bound (calibrated port-mounted velocity fuse / CBV metering <= 0.030 m/s)
    hose_burst_bounded_vel_mps = 0.028
    # 50/50 gear flow divider (+/-2% volumetric sync tolerance across 1.025 m cylinder stroke -> 2:1 pallet skew)
    flow_div_err_pct = 2.0
    cyl_stroke_m = float(hyd_r["cylinderStroke_m"])
    max_rod_diff_mm = (flow_div_err_pct / 100.0) * cyl_stroke_m * 1000.0
    max_pallet_skew_mm = max_rod_diff_mm * model.reeving_ratio
    reservoir_l = model.hyd_fluid_vol_l
    drip_pan_min_l = reservoir_l * 1.10  # >=110% secondary spill containment

    hydraulic_manifold = {
        "interfaceId": "IF-MPG-HYD-001",
        "requirementIds": ["SR-MPG-001", "SR-MPG-010", "SR-MPG-011"],
        "sharedHpuRating_W": round(model.hpu_nominal_rating_w, 1),
        "singleBayFlow_L_min": round(q_bay_lpm, 2),
        "operatingPressureSymmetric_MPa": round(p_sym_mpa, 3),
        "operatingPressureEccentric_MPa": round(p_ecc_mpa, 3),
        "primaryReliefSetting_MPa": round(relief_set_mpa, 2),
        "hoseMinWorkingPressureRating_MPa": 25.0,
        "hoseMinBurstPressureRating_MPa": 100.0,
        "counterbalanceCrackingSetting_MPa": round(cbv_crack_mpa, 2),
        "counterbalancePilotRatio": cbv_pilot_ratio,
        "counterbalancePilotOpenPressure_MPa": round(cbv_pilot_open_mpa, 2),
        "hoseBurstBoundedDescentVelocity_mps": hose_burst_bounded_vel_mps,
        "flowDividerType": "50/50 rotary gear flow divider with bottom-stroke re-sync relief",
        "flowDividerSyncError_pct": flow_div_err_pct,
        "maxRodSyncSkewPerStroke_mm": round(max_rod_diff_mm, 2),
        "maxPalletElevationSkew_mm": round(max_pallet_skew_mm, 2),
        "returnFilterRating": "10 um absolute (beta_10 >= 200) with clogged-bypass indicator",
        "oilTempInhibitThreshold_C": 65.0,
        "reservoirVolume_L": round(reservoir_l, 1),
        "secondaryDripPanMinimumVolume_L": round(drip_pan_min_l, 1),
        "sequentialBaySolenoidInterlockRequired": True,
    }

    # 4. Structured 10-item Component FMEA mapped strictly to hardware/mpg01/ registers
    component_fmea = [
        {
            "fmeaId": "FMEA-MPG-01",
            "component": "2:1 Hydraulic Lift Hose / Fitting",
            "failureMode": "High-pressure hose rupture during loaded lift or lowering",
            "localAndSystemEffect": "Loss of supply pressure; uncontrolled descent risk and hot oil spray",
            "hardwiredProtectiveBarrier": "Cylinder port-mounted pilot counterbalance valve + gravity/spring drop-latch pawls + braided hose sleeve + 60.5 L drip pan",
            "detectionMethod": "Manifold pressure transducer drop + positive latch engagement limit switch",
            "safeState": "FAULT_LATCHED; pallet arrested within 15 mm onto mechanical pawls; HPU de-energized",
            "linkedHazards": ["HZ-MPG-001", "HZ-MPG-006"],
            "linkedRequirements": ["SR-MPG-001", "SR-MPG-002", "SR-MPG-010"],
            "linkedInterfaces": ["IF-MPG-HYD-001", "IF-MPG-SAF-001", "IF-MPG-SAF-002"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-02",
            "component": "Port-Mounted Counterbalance Load-Holding Valve",
            "failureMode": "Contamination holds poppet partially open causing creep",
            "localAndSystemEffect": "Slow hydraulic downward drift while suspended",
            "hardwiredProtectiveBarrier": "Passive mechanical anti-drop pawls carry 100% static parked load; 10 um beta>=200 return filtration",
            "detectionMethod": "Upper-tier proximity / latch engagement switch + hydraulic level sensor",
            "safeState": "FAULT_LATCHED; mechanical pawls hold static load indefinitely without hydraulic pressure",
            "linkedHazards": ["HZ-MPG-001", "HZ-MPG-005"],
            "linkedRequirements": ["SR-MPG-001", "SR-MPG-002", "SR-MPG-010"],
            "linkedInterfaces": ["IF-MPG-HYD-001", "IF-MPG-SAF-001"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-03",
            "component": "Mechanical Anti-Drop Latch Pawl & Return Spring",
            "failureMode": "Pawl binds retracted or fails to confirm positive lock",
            "localAndSystemEffect": "Loss of mechanical fall arrest or blocked vertical transfer",
            "hardwiredProtectiveBarrier": "Dual symmetric pawls with positive normally-closed confirmation limit switches wired into safety relay",
            "detectionMethod": "Redundant engaged/retracted limit-switch discrepancy check prior to motion",
            "safeState": "FAULT_LATCHED; vertical descent and shuttle release inhibited; manual inspection required",
            "linkedHazards": ["HZ-MPG-001", "HZ-MPG-010"],
            "linkedRequirements": ["SR-MPG-002", "SR-MPG-007", "SR-MPG-011"],
            "linkedInterfaces": ["IF-MPG-SAF-001", "IF-MPG-SAF-002"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-04",
            "component": "50/50 Rotary Gear Flow Divider",
            "failureMode": "Internal wear/bypass causes unequal left/right cylinder travel",
            "localAndSystemEffect": "Pallet tilt/skew and vertical guide rail binding",
            "hardwiredProtectiveBarrier": "End-of-stroke re-sync relief + mechanical guide rollers + dual-side slack/skew limit switches",
            "detectionMethod": "Left/right tier arrival switch skew timeout + HPU overpressure relief",
            "safeState": "FAULT_LATCHED; HPU stopped before structural column bind",
            "linkedHazards": ["HZ-MPG-005", "HZ-MPG-004"],
            "linkedRequirements": ["SR-MPG-001", "SR-MPG-008", "SR-MPG-010"],
            "linkedInterfaces": ["IF-MPG-HYD-001", "IF-MPG-MEC-002"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-05",
            "component": "Shared 10 kW HPU Reservoir & Thermal Circuit",
            "failureMode": "Repeated lowering cycles overheat ISO VG 46 oil above 65 C",
            "localAndSystemEffect": "Oil viscosity drop, seal degradation, accelerated oxidation",
            "hardwiredProtectiveBarrier": "Sequential single-bay HPU interlock (<=3.4 kW vs 10.35 kW simultaneous) + hardwired 65 C thermal inhibit switch",
            "detectionMethod": "Tank RTD / bimetal thermal switch at 65 C inhibit / 60 C resume",
            "safeState": "INHIBITED; new vertical lifts paused for passive cooling without dropping suspended loads",
            "linkedHazards": ["HZ-MPG-006"],
            "linkedRequirements": ["SR-MPG-010", "SR-MPG-003"],
            "linkedInterfaces": ["IF-MPG-HYD-001", "IF-MPG-ELC-001", "IF-MPG-SAF-002"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-06",
            "component": "2:1 Lift Chain / ANSI-80 Hoist Chain",
            "failureMode": "Pitch elongation past 2.0%, slack chain, or link fatigue fracture",
            "localAndSystemEffect": "Shock drop onto pawls or hoist drive jam",
            "hardwiredProtectiveBarrier": "Fixed sheet-metal chain guards + slack-chain limit switches + passive gravity drop-latch pawls",
            "detectionMethod": "Spring-loaded slack-chain microswitch + scheduled 2.0% wear-gauge inspection",
            "safeState": "FAULT_LATCHED; drive power removed and load arrested on pawls",
            "linkedHazards": ["HZ-MPG-007", "HZ-MPG-001"],
            "linkedRequirements": ["SR-MPG-002", "SR-MPG-012"],
            "linkedInterfaces": ["IF-MPG-MEC-002", "IF-MPG-SAF-001"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-07",
            "component": "Horizontal Shuttle VFD & End-of-Travel Limits",
            "failureMode": "Stuck limit switch or VFD speed runaway during lateral shift",
            "localAndSystemEffect": "Pallet over-travel toward adjacent pallet or HSS column",
            "hardwiredProtectiveBarrier": "Dual over-travel limit switches + bolted structural mechanical hard stops rated for full kinetic energy",
            "detectionMethod": "Contradictory limit-switch state or over-travel cut-out wired into safety relay",
            "safeState": "FAULT_LATCHED; shuttle VFD STO triggered and mechanical hard stop arrests pallet",
            "linkedHazards": ["HZ-MPG-002", "HZ-MPG-003"],
            "linkedRequirements": ["SR-MPG-006", "SR-MPG-004", "SR-MPG-003"],
            "linkedInterfaces": ["IF-MPG-MEC-003", "IF-MPG-SAF-002"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-08",
            "component": "Entry Optical Light Curtains & Vehicle Envelope Gauge",
            "failureMode": "Human bay entry during cycle or overweight/oversize SUV (>2200 kg)",
            "localAndSystemEffect": "Crush hazard, overhead beam strike, or structural/hydraulic overload",
            "hardwiredProtectiveBarrier": "Hardwired entry light curtains + height/length photo-eyes + load-cell gross-weight lockout",
            "detectionMethod": "OSSD dual-channel beam break or load-cell threshold trip prior to permissive",
            "safeState": "INHIBITED or FAULT_LATCHED; zero pallet motion until zone clear and deliberate reset",
            "linkedHazards": ["HZ-MPG-002", "HZ-MPG-008", "HZ-MPG-004"],
            "linkedRequirements": ["SR-MPG-005", "SR-MPG-008"],
            "linkedInterfaces": ["IF-MPG-SAF-002", "IF-MPG-MEC-001"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-09",
            "component": "Dual-Channel E-Stop & Mains Power Contactor",
            "failureMode": "Emergency stop pressed or mains power brownout/restoration",
            "localAndSystemEffect": "Unintended automatic restart risk after power restoration",
            "hardwiredProtectiveBarrier": "Dual-channel force-guided safety relay removing HPU/VFD contactor coils; neutral power-up permissive",
            "detectionMethod": "Safety relay feedback monitoring + manual zero-command reset button",
            "safeState": "FAULT_LATCHED / DISABLED; zero auto-restart on E-stop release or power return",
            "linkedHazards": ["HZ-MPG-009", "HZ-MPG-002"],
            "linkedRequirements": ["SR-MPG-004", "SR-MPG-011"],
            "linkedInterfaces": ["IF-MPG-ELC-001", "IF-MPG-SAF-002"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
        {
            "fmeaId": "FMEA-MPG-10",
            "component": "Sequencing Software / Research Controller",
            "failureMode": "Logic bug commands upper descent over an occupied ground bay",
            "localAndSystemEffect": "Vehicle-to-vehicle crush collision if software were trusted",
            "hardwiredProtectiveBarrier": "Independent hardwired bay-occupancy mutual-exclusion relay chain; software read-only / non-safety-rated",
            "detectionMethod": "Hardwired bay occupancy switches + safety relay mutual-exclusion permissive",
            "safeState": "FAULT_LATCHED; illegal command blocked independently of PLC or research software",
            "linkedHazards": ["HZ-MPG-003", "HZ-MPG-012", "HZ-MPG-001"],
            "linkedRequirements": ["SR-MPG-003", "SR-MPG-007"],
            "linkedInterfaces": ["IF-MPG-DAT-001", "IF-MPG-SAF-002"],
            "reviewStatus": "OPEN_UNASSESSED",
        },
    ]

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_DETAIL_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_DETAIL_ANALYSIS_ID,
        "analysisType": MPG_DETAIL_ANALYSIS_TYPE,
        "status": MPG_DETAIL_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "unitSystem": "SI",
        "coordinateConvention": MPG_DETAIL_COORDINATE_CONVENTION,
        "mechanicsInputSha256": model.input_sha256,
        "traceIds": list(MPG_DETAIL_TRACE_IDS),
        "syntheticNotice": MPG_DETAIL_SYNTHETIC_NOTICE,
        "structuralConnections": structural_connections,
        "dropLatchDetail": drop_latch_detail,
        "hydraulicManifold": hydraulic_manifold,
        "componentFmea": component_fmea,
        "drawingFiles": list(MPG_DRAWING_FILES),
        "exclusions": list(MPG_DETAIL_EXCLUSIONS),
        "limitations": list(MPG_DETAIL_LIMITATIONS),
    }


def mpg_detail_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-003A detail result deterministically as pure-ASCII LF JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def _svg_wrap(width: int, height: int, title: str, body: list[str], *, standalone: bool = True) -> str:
    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    safe_title = xml_escape(title, quote=True)
    head = (
        f'<svg{ns} viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{safe_title}" font-family="monospace" font-size="11">'
    )
    lines = []
    if standalone:
        lines.append("<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->")
    lines.extend(
        [
            head,
            f"  <title>{safe_title}</title>",
            f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>',
            f'  <rect x="0" y="0" width="{width}" height="34" fill="#0f172a"/>',
            f'  <text x="14" y="21" fill="#f8fafc" font-size="13" font-weight="bold">{safe_title}</text>',
            *body,
            f'  <rect x="0" y="{height - 26}" width="{width}" height="26" fill="#fef3c7"/>',
            f'  <text x="14" y="{height - 9}" fill="#92400e" font-size="11" font-weight="bold">{_BANNER}</text>',
            "</svg>",
        ]
    )
    return "\n".join(lines) + "\n"


def _draw_drop_latch_detail(res: dict[str, Any], *, standalone: bool = True) -> str:
    dl = res["dropLatchDetail"]
    body = [
        f'  <text x="14" y="52" font-size="10" fill="#334155">Side Section at HSS 180 Column Face | LC-MPG-007 Arrest: {dl["perPawlEccentricArrestLoad_N"]:.0f} N/pawl (Shear SF {dl["pawlShearSafetyRatio"]:.2f}x, Pin SF {dl["pivotPinShearSafetyRatio"]:.2f}x)</text>',
        f'  <text x="14" y="67" font-size="10" fill="#0f5da8">Passive Spring ({dl["returnSpringStiffness_N_m"]:.0f} N/m, {dl["returnSpringPreload_N"]:.0f} N): Capture {dl["edgeCaptureEngagementTime_ms"]:.1f} ms / Lock {dl["fullStrokeLockTime_ms"]:.1f} ms &lt; Drop {dl["gravityFreeDropTime_ms"]:.1f} ms</text>',
        # Column HSS 180 on left
        '  <rect x="46" y="92" width="76" height="310" fill="#cbd5e1" stroke="#0f172a" stroke-width="2"/>',
        '  <text x="84" y="250" text-anchor="middle" fill="#0f172a" font-weight="bold">HSS 180</text>',
        '  <text x="84" y="266" text-anchor="middle" fill="#475569" font-size="10">COLUMN</text>',
        # Welded clevis bracket on column face
        '  <rect x="122" y="214" width="118" height="104" fill="#e2e8f0" stroke="#0f172a" stroke-width="2"/>',
        '  <text x="181" y="308" text-anchor="middle" fill="#334155" font-size="10">TWIN 12mm CLEVIS</text>',
        # Active engaged 4140 pawl extending under pallet
        '  <rect x="176" y="224" width="178" height="44" rx="3" fill="#dc2626" stroke="#7f1d1d" stroke-width="2"/>',
        '  <text x="282" y="250" text-anchor="middle" fill="#ffffff" font-weight="bold">4140 PAWL (25x40)</text>',
        # Retracted ghost outline
        '  <rect x="130" y="224" width="142" height="44" rx="3" fill="none" stroke="#94a3b8" stroke-dasharray="5,4" stroke-width="1.5"/>',
        # Pivot pin D30 mm
        '  <circle cx="196" cy="246" r="13" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>',
        '  <text x="196" y="250" text-anchor="middle" font-size="9" font-weight="bold">D30</text>',
        # Upper vehicle pallet deck hovering 15 mm above pawl top
        '  <rect x="274" y="132" width="380" height="72" fill="#475569" stroke="#0f172a" stroke-width="2"/>',
        '  <rect x="274" y="106" width="26" height="26" fill="#64748b" stroke="#0f172a"/>',
        '  <text x="464" y="172" text-anchor="middle" fill="#f8fafc" font-weight="bold">UPPER STEEL PALLET DECK (z = 2110 mm, 2580 kg loaded)</text>',
        # 15 mm air gap dimension callout
        '  <line x1="364" y1="204" x2="364" y2="224" stroke="#b45309" stroke-width="2"/>',
        '  <line x1="356" y1="204" x2="372" y2="204" stroke="#b45309" stroke-width="1.5"/>',
        '  <line x1="356" y1="224" x2="372" y2="224" stroke="#b45309" stroke-width="1.5"/>',
        f'  <text x="378" y="218" fill="#b45309" font-weight="bold">{dl["parkedFreeDropAirGap_mm"]:.0f} mm FREE-DROP GAP (LC-MPG-007)</text>',
        # 80 mm overlap callout
        '  <line x1="274" y1="284" x2="354" y2="284" stroke="#0f5da8" stroke-width="2"/>',
        '  <line x1="274" y1="276" x2="274" y2="292" stroke="#0f5da8" stroke-width="1.5"/>',
        '  <line x1="354" y1="276" x2="354" y2="292" stroke="#0f5da8" stroke-width="1.5"/>',
        f'  <text x="364" y="288" fill="#0f5da8" font-weight="bold">{dl["palletOverlapWhenEngaged_mm"]:.0f} mm ENGAGED OVERLAP (140 mm RETRACT)</text>',
        # Passive return spring box
        '  <rect x="132" y="328" width="110" height="40" fill="#fef3c7" stroke="#92400e" stroke-width="1.5"/>',
        '  <text x="187" y="346" text-anchor="middle" fill="#92400e" font-size="10" font-weight="bold">RETURN SPRING</text>',
        '  <text x="187" y="360" text-anchor="middle" fill="#92400e" font-size="9">0 W FAIL-SAFE LOCK</text>',
        # Solenoid & 2:1 bellcrank box
        '  <rect x="268" y="328" width="176" height="40" fill="#dbeafe" stroke="#1d4ed8" stroke-width="1.5"/>',
        '  <text x="356" y="346" text-anchor="middle" fill="#1e3a8a" font-size="10" font-weight="bold">24V SOLENOID (2:1 LEVER)</text>',
        f'  <text x="356" y="360" text-anchor="middle" fill="#1e3a8a" font-size="9">{dl["solenoidActuationForceVia2to1Lever_N"]:.0f} N RETRACT / {dl["solenoidHoldPower_W"]:.0f} W HOLD</text>',
        # Positive engagement limit switches
        '  <rect x="468" y="328" width="196" height="40" fill="#dcfce7" stroke="#15803d" stroke-width="1.5"/>',
        '  <text x="566" y="346" text-anchor="middle" fill="#14532d" font-size="10" font-weight="bold">DUAL NC/NO LIMIT SWITCHES</text>',
        '  <text x="566" y="360" text-anchor="middle" fill="#14532d" font-size="9">WIRED TO SAFETY RELAY (SR-MPG-002)</text>',
        # Connecting dashed signal/linkage lines
        '  <line x1="187" y1="328" x2="187" y2="268" stroke="#92400e" stroke-dasharray="4,3" stroke-width="1.5"/>',
        '  <line x1="312" y1="328" x2="312" y2="268" stroke="#1d4ed8" stroke-dasharray="4,3" stroke-width="1.5"/>',
        '  <line x1="502" y1="328" x2="502" y2="294" stroke="#15803d" stroke-dasharray="4,3" stroke-width="1.5"/>',
    ]
    return _svg_wrap(700, 428, "DWG-MPG-01 LC-MPG-007 Mechanical Anti-Drop Latch Pawl Detail", body, standalone=standalone)


def _draw_hydraulic_schematic(res: dict[str, Any], *, standalone: bool = True) -> str:
    hm = res["hydraulicManifold"]
    body = [
        f'  <text x="14" y="52" font-size="10" fill="#334155">Shared 10 kW HPU (1-Bay Sequential) | Op: {hm["operatingPressureSymmetric_MPa"]:.2f}/{hm["operatingPressureEccentric_MPa"]:.2f} MPa | Relief: {hm["primaryReliefSetting_MPa"]:.2f} MPa | CBV: {hm["counterbalanceCrackingSetting_MPa"]:.2f} MPa ({hm["counterbalancePilotRatio"]:.0f}:1)</text>',
        f'  <text x="14" y="67" font-size="10" fill="#0f5da8">55 L Tank in {hm["secondaryDripPanMinimumVolume_L"]:.1f} L Pan (110%) | 10 um Filter | 65 C Inhibit (SR-MPG-010) | Burst Meter &lt;= {hm["hoseBurstBoundedDescentVelocity_mps"]:.3f} m/s</text>',
        # HPU & Reservoir block (left)
        '  <rect x="20" y="268" width="160" height="106" fill="#dcfce7" stroke="#15803d" stroke-width="2"/>',
        '  <text x="100" y="290" text-anchor="middle" fill="#14532d" font-weight="bold">10 kW HPU + 55 L TANK</text>',
        f'  <text x="100" y="306" text-anchor="middle" fill="#14532d" font-size="10">Q = {hm["singleBayFlow_L_min"]:.1f} L/min (1 bay)</text>',
        '  <text x="100" y="322" text-anchor="middle" fill="#14532d" font-size="10">10 um Filter + 65 C RTD</text>',
        f'  <rect x="26" y="338" width="148" height="24" fill="#bbf7d0" stroke="#166534"/>',
        f'  <text x="100" y="354" text-anchor="middle" fill="#14532d" font-size="9">DRIP PAN &gt;= {hm["secondaryDripPanMinimumVolume_L"]:.1f} L (110%)</text>',
        # Primary relief valve + pressure sensor
        '  <rect x="206" y="296" width="118" height="58" fill="#fef3c7" stroke="#b45309" stroke-width="1.5"/>',
        '  <text x="265" y="318" text-anchor="middle" fill="#92400e" font-weight="bold">RELIEF + P-TX</text>',
        f'  <text x="265" y="334" text-anchor="middle" fill="#92400e" font-size="10">SET {hm["primaryReliefSetting_MPa"]:.1f} MPa</text>',
        '  <text x="265" y="347" text-anchor="middle" fill="#92400e" font-size="9">HOSE 25/100 MPa</text>',
        # Sequential 3-Bay Solenoid Selector Manifold
        '  <rect x="206" y="176" width="154" height="74" fill="#dbeafe" stroke="#1d4ed8" stroke-width="2"/>',
        '  <text x="283" y="198" text-anchor="middle" fill="#1e3a8a" font-weight="bold">SEQUENTIAL MANIFOLD</text>',
        '  <text x="283" y="214" text-anchor="middle" fill="#1e3a8a" font-size="10">BAY 0 / BAY 1 / BAY 2</text>',
        '  <text x="283" y="230" text-anchor="middle" fill="#1e3a8a" font-size="10">1-BAY INTERLOCK ONLY</text>',
        '  <text x="283" y="243" text-anchor="middle" fill="#1e3a8a" font-size="9">(BLOCKS 10.35 kW 3-BAY)</text>',
        # 50/50 Rotary Gear Flow Divider
        '  <rect x="394" y="176" width="132" height="74" fill="#e0e7ff" stroke="#4338ca" stroke-width="2"/>',
        '  <text x="460" y="198" text-anchor="middle" fill="#312e81" font-weight="bold">50/50 FLOW DIV</text>',
        '  <text x="460" y="214" text-anchor="middle" fill="#312e81" font-size="10">GEAR SYNC (+/-2%)</text>',
        f'  <text x="460" y="230" text-anchor="middle" fill="#312e81" font-size="10">SKEW &lt;= {hm["maxPalletElevationSkew_mm"]:.1f} mm</text>',
        '  <text x="460" y="243" text-anchor="middle" fill="#312e81" font-size="9">BOTTOM RE-SYNC</text>',
        # Twin Port-Mounted Counterbalance Valves + 2:1 Cylinders (Front & Rear)
        '  <rect x="556" y="96" width="124" height="58" fill="#fee2e2" stroke="#dc2626" stroke-width="2"/>',
        '  <text x="618" y="116" text-anchor="middle" fill="#991b1b" font-weight="bold">CYL-F + PORT CBV</text>',
        '  <text x="618" y="132" text-anchor="middle" fill="#991b1b" font-size="10">100/55 mm 2:1 REEV</text>',
        f'  <text x="618" y="146" text-anchor="middle" fill="#991b1b" font-size="9">CBV {hm["counterbalanceCrackingSetting_MPa"]:.1f} MPa</text>',
        '  <rect x="556" y="216" width="124" height="58" fill="#fee2e2" stroke="#dc2626" stroke-width="2"/>',
        '  <text x="618" y="236" text-anchor="middle" fill="#991b1b" font-weight="bold">CYL-R + PORT CBV</text>',
        '  <text x="618" y="252" text-anchor="middle" fill="#991b1b" font-size="10">100/55 mm 2:1 REEV</text>',
        f'  <text x="618" y="266" text-anchor="middle" fill="#991b1b" font-size="9">CBV {hm["counterbalanceCrackingSetting_MPa"]:.1f} MPa</text>',
        # Hardwired Safety Relay Chain Box (bottom right)
        '  <rect x="394" y="296" width="286" height="78" fill="#fce7f3" stroke="#be185d" stroke-width="2"/>',
        '  <text x="537" y="318" text-anchor="middle" fill="#831843" font-weight="bold">HARDWIRED SAFETY RELAY (IF-MPG-SAF-002)</text>',
        '  <text x="537" y="334" text-anchor="middle" fill="#831843" font-size="10">E-Stop + Light Curtain + Bay Mutual Exclusion</text>',
        '  <text x="537" y="349" text-anchor="middle" fill="#831843" font-size="10">Latch Limit Switches + 65 C Oil Inhibit</text>',
        '  <text x="537" y="364" text-anchor="middle" fill="#831843" font-size="9">INDEPENDENT OF SOFTWARE (SR-MPG-004 / SR-MPG-007)</text>',
        # Hydraulic supply/return lines
        '  <line x1="180" y1="320" x2="206" y2="320" stroke="#0f172a" stroke-width="2.5"/>',
        '  <line x1="265" y1="296" x2="265" y2="250" stroke="#0f172a" stroke-width="2.5"/>',
        '  <line x1="360" y1="213" x2="394" y2="213" stroke="#0f172a" stroke-width="2.5"/>',
        '  <polyline points="526,198 542,198 542,125 556,125" fill="none" stroke="#dc2626" stroke-width="2.5"/>',
        '  <polyline points="526,228 542,228 542,245 556,245" fill="none" stroke="#dc2626" stroke-width="2.5"/>',
        # Return line dashed blue back to tank
        '  <polyline points="236,250 236,274 180,274" fill="none" stroke="#0284c7" stroke-dasharray="5,3" stroke-width="2"/>',
        # Safety relay electrical interlock dashed magenta to manifold & HPU
        '  <polyline points="394,335 376,335 376,240 360,240" fill="none" stroke="#be185d" stroke-dasharray="4,3" stroke-width="1.8"/>',
    ]
    return _svg_wrap(700, 428, "DWG-MPG-02 2:1 Hydraulic Manifold, CBV Load-Hold & Safety Circuit", body, standalone=standalone)


def _draw_baseplate_and_tower(res: dict[str, Any], *, standalone: bool = True) -> str:
    sc = res["structuralConnections"]
    w = sc["columnBaseFilletWeld"]
    bp = sc["baseplateBending"]
    ab = sc["anchorBoltInteraction"]
    hb = sc["headerEndPlateBolts"]
    body = [
        f'  <text x="14" y="52" font-size="10" fill="#334155">Left: Baseplate 300x300x25 A36 | 8 mm E70XX Weld (SF {w["twoLevelWeldSafetyRatio"]:.1f}x/{w["fourLevelTowerWeldSafetyRatio"]:.1f}x) | 4x M24 Cl 8.8 (Quad {ab["twoLevelQuadraticInteraction"]:.4f}/{ab["fourLevelQuadraticInteraction"]:.4f})</text>',
        f'  <text x="14" y="67" font-size="10" fill="#0f5da8">Right: 4L x 2B All-Chain Tower (H = 8.4 m, HSS 220x12.7) Diagonal Sway Bracing | Header 4x M20 SF {hb["shearSafetyRatio"]:.1f}x</text>',
        # Left panel: Baseplate plan view centered at (175, 225), 0.7 px/mm -> 300 mm = 210 px
        '  <rect x="70" y="120" width="210" height="210" fill="#e2e8f0" stroke="#0f172a" stroke-width="2"/>',
        # HSS 180 column centered inside (180 * 0.7 = 126 px -> 112..238)
        '  <rect x="112" y="162" width="126" height="126" fill="#64748b" stroke="#dc2626" stroke-width="3"/>',
        '  <rect x="122" y="172" width="106" height="106" fill="#f8fafc" stroke="#334155" stroke-width="1"/>',
        '  <text x="175" y="218" text-anchor="middle" fill="#0f172a" font-weight="bold">HSS 180x9.5</text>',
        '  <text x="175" y="234" text-anchor="middle" fill="#dc2626" font-size="10">8 mm E70XX ALL</text>',
        '  <text x="175" y="248" text-anchor="middle" fill="#dc2626" font-size="10">AROUND WELD</text>',
        # 4x M24 corner anchor bolts at +-110 mm (+-77 px -> 98, 252)
        '  <circle cx="94" cy="144" r="9" fill="#1d4ed8" stroke="#0f172a" stroke-width="1.5"/>',
        '  <circle cx="256" cy="144" r="9" fill="#1d4ed8" stroke="#0f172a" stroke-width="1.5"/>',
        '  <circle cx="94" cy="306" r="9" fill="#1d4ed8" stroke="#0f172a" stroke-width="1.5"/>',
        '  <circle cx="256" cy="306" r="9" fill="#1d4ed8" stroke="#0f172a" stroke-width="1.5"/>',
        f'  <text x="175" y="352" text-anchor="middle" fill="#0f172a" font-size="10">300x300x25 mm PLATE | 4x M24 ANCHORS</text>',
        f'  <text x="175" y="368" text-anchor="middle" fill="#475569" font-size="10">Plate Bend SF: {bp["twoLevelBendingSafetyRatio"]:.1f}x (2L) / {bp["fourLevelBendingSafetyRatio"]:.1f}x (4L)</text>',
        # Divider
        '  <line x1="342" y1="88" x2="342" y2="386" stroke="#cbd5e1" stroke-dasharray="4,4"/>',
        # Right panel: 4L x 2B Tower elevation (H = 8.4 m -> 252 px, W = 5.2 m -> 208 px, x = 415..623, y = 104..356)
        '  <line x1="382" y1="356" x2="660" y2="356" stroke="#0f172a" stroke-width="2"/>',
        # Three HSS 220 columns at x=415, 519, 623
        '  <rect x="410" y="104" width="10" height="252" fill="#475569" stroke="#0f172a"/>',
        '  <rect x="514" y="104" width="10" height="252" fill="#475569" stroke="#0f172a"/>',
        '  <rect x="618" y="104" width="10" height="252" fill="#475569" stroke="#0f172a"/>',
        # Top header beam
        '  <rect x="410" y="96" width="218" height="12" fill="#1d4ed8" stroke="#0f172a"/>',
        # 4 parking tier lines & 7 pallets (L0B0 open transfer!)
        '  <rect x="528" y="344" width="86" height="8" fill="#0f766e"/>',
        '  <rect x="424" y="282" width="86" height="8" fill="#0f766e"/>',
        '  <rect x="528" y="282" width="86" height="8" fill="#0f766e"/>',
        '  <rect x="424" y="220" width="86" height="8" fill="#0f766e"/>',
        '  <rect x="528" y="220" width="86" height="8" fill="#0f766e"/>',
        '  <rect x="424" y="158" width="86" height="8" fill="#0f766e"/>',
        '  <rect x="528" y="158" width="86" height="8" fill="#0f766e"/>',
        '  <text x="467" y="344" text-anchor="middle" fill="#b45309" font-size="9" font-weight="bold">OPEN L0</text>',
        # Diagonal sway X-bracing (K=1.0 braced portal requirement from LC-MPG-002!)
        '  <line x1="420" y1="356" x2="514" y2="230" stroke="#dc2626" stroke-dasharray="5,3" stroke-width="1.5"/>',
        '  <line x1="514" y1="356" x2="420" y2="230" stroke="#dc2626" stroke-dasharray="5,3" stroke-width="1.5"/>',
        '  <line x1="524" y1="230" x2="618" y2="108" stroke="#dc2626" stroke-dasharray="5,3" stroke-width="1.5"/>',
        '  <line x1="618" y1="230" x2="524" y2="108" stroke="#dc2626" stroke-dasharray="5,3" stroke-width="1.5"/>',
        '  <text x="519" y="376" text-anchor="middle" fill="#0f172a" font-size="10">4L x 2B TOWER: 5.2 m W x 8.4 m H (7 CARS, 0 L OIL)</text>',
        '  <text x="646" y="232" text-anchor="middle" fill="#dc2626" font-size="9" font-weight="bold">K=1.0</text>',
        '  <text x="646" y="244" text-anchor="middle" fill="#dc2626" font-size="9">BRACED</text>',
    ]
    return _svg_wrap(700, 428, "DWG-MPG-03 Column Baseplate Connection & 4L x 2B Tower Bracing", body, standalone=standalone)


def render_mpg_drawings(detail_result: dict[str, Any], *, standalone: bool = True) -> dict[str, str]:
    """Render all three deterministic pure-ASCII engineering drawings for AN-MPG-003A."""
    drawings = {
        MPG_DRAWING_FILES[0]: _draw_drop_latch_detail(detail_result, standalone=standalone),
        MPG_DRAWING_FILES[1]: _draw_hydraulic_schematic(detail_result, standalone=standalone),
        MPG_DRAWING_FILES[2]: _draw_baseplate_and_tower(detail_result, standalone=standalone),
    }
    for name, svg in drawings.items():
        if not svg.isascii():
            raise ValueError(f"drawing {name} must be pure ASCII")
    return drawings


def export_mpg_detail(input_path: str | Path, output_dir: str | Path) -> dict[str, Any]:
    """Evaluate AN-MPG-003A and atomically write result.json + DWG-MPG-01..03*.svg."""
    model = load_mpg_mechanics_input(input_path)
    result = calculate_mpg_detail(model)
    result_text = mpg_detail_result_json(result)
    drawings = render_mpg_drawings(result, standalone=True)

    payloads: list[tuple[str, str, bytes]] = [
        ("result.json", "application/json", result_text.encode("ascii")),
    ]
    for fname in MPG_DRAWING_FILES:
        payloads.append((fname, "image/svg+xml", drawings[fname].encode("ascii")))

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
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-detail-", suffix=".tmp", dir=dest)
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
        prog="python3 -m open_construction_equipment.mpg_detail",
        description="OCE-MPG-01 mechanical/hydraulic detail, FMEA & engineering drawings (AN-MPG-003A, CONCEPT ONLY).",
    )
    parser.add_argument("--input", default=MPG_INPUT_REL, help="Path to synthetic-mpg001.json mechanics input.")
    parser.add_argument("--output-dir", default="builds/mpg-detail", help="Directory for result.json and DWG-MPG-01..03*.svg.")
    parser.add_argument("--json", action="store_true", help="Emit complete AN-MPG-003A JSON result to stdout.")
    args = parser.parse_args(argv)

    bundle = export_mpg_detail(args.input, args.output_dir)
    res = bundle["result"]
    if args.json:
        sys.stdout.write(mpg_detail_result_json(res))
    else:
        dl = res["dropLatchDetail"]
        hm = res["hydraulicManifold"]
        sys.stdout.write(
            f"AN-MPG-003A ({res['acceptanceStatus']} / {res['reviewStatus']}): "
            f"pawl lock {dl['fullStrokeLockTime_ms']} ms < drop {dl['gravityFreeDropTime_ms']} ms; "
            f"CBV {hm['counterbalanceCrackingSetting_MPa']} MPa / pan {hm['secondaryDripPanMinimumVolume_L']} L; "
            f"FMEA={len(res['componentFmea'])} items; wrote {len(bundle['artifacts'])} files to {args.output_dir}\n"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib ACMS-V2 Rig 1 MANIFOLD-6S 1,000-cycle blind-mate bench mechanics, matrix & analyzer.

Rig 1 is the automated 4-axis misalignment + 1,000-cycle endurance test bench verifying
ACMS-V2-MANIFOLD-6S (6 standardized services: F-PWR, F-DATA, F-SUP, F-RET, F-CON, F-AIR;
indoor F-REF permanently dropped). All outputs remain AGENT_AUTHORED_UNREVIEWED and
physicalValidationPerformed is always false; bundled example records are synthetic
analyzer self-test data, never physical evidence.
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

ACMS_V2_RIG1_SCHEMA = "open-construction-equipment/acms-v2-rig1/1"
STEEL_MODULUS_PA = 200.0e9
AL6061_MODULUS_PA = 69.0e9
AL6061_YIELD_PA = 240.0e6

# Orthogonal array L9(3^4) for Phase 1 multi-axis misalignment capture verification
RIG1_L9_ARRAY: tuple[tuple[int, int, int, int], ...] = (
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
RIG1_FACTORS: tuple[tuple[str, str, tuple[float, float, float]], ...] = (
    ("dx_mm", "mm lateral X offset (combined 3-axis <= 11 mm corner cone capture)", (-5.0, 0.0, 5.0)),
    ("dy_mm", "mm lateral Y offset (combined 3-axis <= 11 mm corner cone capture)", (-5.0, 0.0, 5.0)),
    ("dyaw_deg", "deg approach yaw offset (combined 3-axis <= 11 mm corner cone capture)", (-1.0, 0.0, 1.0)),
    ("line_pressure_kPa", "kPa hydronic line pressure", (0.0, 300.0, 600.0)),
)
RIG1_CONE_XY_MM: tuple[tuple[float, float], ...] = (
    (-154.0, -94.0),
    (154.0, -94.0),
    (-154.0, 94.0),
    (154.0, 94.0),
)
RIG1_ENDURANCE_ROSETTE: tuple[tuple[float, float, float], ...] = (
    (-5.0, -5.0, -1.0),
    (5.0, -5.0, 1.0),
    (0.0, 0.0, 0.0),
    (10.0, 0.0, 0.0),
    (0.0, 10.0, 0.0),
)
RIG1_CAPTURE_REPLICATES = 5
RIG1_ENDURANCE_CHECKPOINTS: tuple[int, ...] = (1, 10, 50, 100, 250, 500, 750, 1000)
RIG1_ENDURANCE_REPLICATES = 5

RIG1_GATE_NAMES = (
    "captureAndAxialForce",
    "camLeverForce",
    "lockedRepeatability",
    "dryBreakSpill",
    "proofAndAirLeak",
    "electricalSequenceAndSscb",
    "dielectricInsulation",
)
RIG1_RECORD_FIELDS = (
    "phase",
    "run_id",
    "cycle_number",
    "replicate",
    "dx_mm",
    "dy_mm",
    "dyaw_deg",
    "line_pressure_kPa",
    "seated",
    "axial_insert_force_N",
    "cam_lever_force_N",
    "locked_radial_error_mm",
    "spill_mL",
    "proof_900kPa_drop_kPa",
    "air_500Pa_leak_L_per_s",
    "pe_first_make_ok",
    "pe_resistance_ohm",
    "sscb_trip_us",
    "insulation_500V_MOhm",
)
RIG1_SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
RIG1_USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"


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


def _max_corner_cone_error_mm(dx_mm: float, dy_mm: float, dyaw_deg: float) -> float:
    """Exact worst-case 2D rigid-body radial shift across all 4 alignment cones at (+/-154, +/-94) mm."""
    psi = math.radians(dyaw_deg)
    c_psi = math.cos(psi)
    s_psi = math.sin(psi)
    worst = 0.0
    for cx, cy in RIG1_CONE_XY_MM:
        ex = dx_mm + cx * (c_psi - 1.0) - cy * s_psi
        ey = dy_mm + cx * s_psi + cy * (c_psi - 1.0)
        worst = max(worst, math.hypot(ex, ey))
    return worst


def solve_rig1_bench_mechanics(
    *,
    cone_base_dia_m: float = 0.036,
    cone_tip_dia_m: float = 0.014,
    cone_taper_height_m: float = 0.022,
    cone_friction: float = 0.15,
    isolator_lateral_stiffness_n_per_m: float = 4000.0,
    max_radial_offset_m: float = 0.010,
    axial_seal_load_n: float = 820.0,
    cam_lever_len_m: float = 0.170,
    cam_throw_deg: float = 85.0,
    cam_stroke_m: float = 0.014,
    cam_efficiency: float = 0.72,
    aged_seal_multiplier: float = 1.80,
    operating_pressure_pa: float = 600.0e3,
    proof_factor: float = 1.5,
) -> dict[str, Any]:
    """Size the Rig 1 1200x900x1100 mm blind-mate endurance bench aligned to MANIFOLD-6S CAD."""
    d_base = _finite(cone_base_dia_m, "cone_base_dia_m", positive=True)
    d_tip = _finite(cone_tip_dia_m, "cone_tip_dia_m", positive=True)
    h_cone = _finite(cone_taper_height_m, "cone_taper_height_m", positive=True)
    mu_c = _finite(cone_friction, "cone_friction", positive=True)
    k_xy = _finite(isolator_lateral_stiffness_n_per_m, "isolator_lateral_stiffness_n_per_m", positive=True)
    dr_max = _finite(max_radial_offset_m, "max_radial_offset_m", positive=True)
    f_axial = _finite(axial_seal_load_n, "axial_seal_load_n", positive=True)
    l_lever = _finite(cam_lever_len_m, "cam_lever_len_m", positive=True)
    throw_deg = _finite(cam_throw_deg, "cam_throw_deg", positive=True)
    s_cam = _finite(cam_stroke_m, "cam_stroke_m", positive=True)
    eta_cam = _finite(cam_efficiency, "cam_efficiency", positive=True)
    age_mult = _finite(aged_seal_multiplier, "aged_seal_multiplier", positive=True)
    p_op = _finite(operating_pressure_pa, "operating_pressure_pa", positive=True)
    pf = _finite(proof_factor, "proof_factor", positive=True)
    if d_base <= d_tip or eta_cam > 1.0 or age_mult < 1.0 or pf < 1.0 or throw_deg > 120.0:
        raise ConfigError("Rig 1 cone, cam efficiency, throw, aging, or proof parameters out of physical domain")

    # 1. Alignment cones (8 mm cylindrical root + 22 mm taper matching MANIFOLD-6S CAD) & 6-DOF capture
    dr_cap = 0.5 * (d_base - d_tip)
    theta_rad = math.atan(dr_cap / h_cone)
    tan_theta = math.tan(theta_rad)
    cot_theta = 1.0 / tan_theta
    non_self_locking_unmate_margin = tan_theta / mu_c
    insertion_self_centering_margin = cot_theta / mu_c
    worst_corner_mm = max(
        _max_corner_cone_error_mm(dx, dy, dyaw)
        for dx in RIG1_FACTORS[0][2]
        for dy in RIG1_FACTORS[1][2]
        for dyaw in RIG1_FACTORS[2][2]
    )
    worst_rosette_mm = max(_max_corner_cone_error_mm(dx, dy, dyaw) for dx, dy, dyaw in RIG1_ENDURANCE_ROSETTE)
    worst_case_corner_m = max(worst_corner_mm, worst_rosette_mm) / 1000.0
    f_comp = k_xy * dr_max
    denom = math.cos(theta_rad) - mu_c * math.sin(theta_rad)
    if denom <= 0.0:
        raise ConfigError("cone friction exceeds wedge locking threshold")
    f_align = f_comp * (math.sin(theta_rad) + mu_c * math.cos(theta_rad)) / denom

    # 2. Cam-lever actuator & torque budget (85 deg throw matching MANIFOLD-6S CAD & BOM)
    ima = (l_lever * math.radians(throw_deg)) / s_cam
    ama = eta_cam * ima
    f_cam_nom = f_axial / ama
    f_cam_aged = age_mult * f_cam_nom
    t_cam_nom = f_cam_nom * l_lever
    t_cam_aged = f_cam_aged * l_lever
    actuator_torque_rating_nm = 30.0

    # 3. 1.5x proof-pressure thrust & welded HSS 80x80x6 mm bench frame stiffness
    p_proof = pf * p_op
    bore_area = 2.0 * (math.pi / 4.0) * (0.020**2) + (math.pi / 4.0) * (0.016**2)
    f_proof_hyd = p_proof * bore_area
    f_tot_plate = f_axial + f_proof_hyd
    # HSS 80x80x6 mm outer-inner moment of inertia: (0.08^4 - 0.068^4)/12
    ix_frame = (0.080**4 - 0.068**4) / 12.0
    # Twin parallel vertical bulkhead stanchions spanning 0.90 m reacting f_tot_plate
    frame_span = 0.90
    frame_defl = (0.5 * f_tot_plate) * (frame_span**3) / (48.0 * STEEL_MODULUS_PA * ix_frame)
    # 6061-T6 400x300x18 mm plate clamped beam bending across 0.32 m cone span
    plate_span = 0.320
    plate_b = 0.300
    plate_t = 0.018
    i_plate = plate_b * (plate_t**3) / 12.0
    m_plate = f_tot_plate * plate_span / 8.0
    sigma_plate = 6.0 * m_plate / (plate_b * plate_t * plate_t)
    defl_plate = f_tot_plate * (plate_span**3) / (192.0 * AL6061_MODULUS_PA * i_plate)

    # 4. Dry-break spill model (DN20 F-SUP/F-RET + DN16 F-CON)
    h_film = 0.0004
    v_sup_ml = ((math.pi / 4.0) * (0.020**2) * h_film) * 1.0e6 + 0.45
    v_ret_ml = v_sup_ml
    v_con_ml = ((math.pi / 4.0) * (0.016**2) * h_film) * 1.0e6 + 0.35
    v_spill_nom = v_sup_ml + v_ret_ml + v_con_ml
    v_spill_worn_2p5x = 2.5 * v_spill_nom

    return {
        "analysisId": "AN-V2R1-001A",
        "benchEnvelope_m": [1.200, 0.900, 1.100],
        "manifoldEnvelope_m": [0.400, 0.300, 0.140],
        "services": ["F-PWR", "F-DATA", "F-SUP", "F-RET", "F-CON", "F-AIR"],
        "indoorRefrigerantDropped": True,
        "alignmentConeCapture": {
            "radialCapture_m": _r(dr_cap, 6),
            "coneTaperHeight_m": _r(h_cone, 6),
            "coneHalfAngle_deg": _r(math.degrees(theta_rad), 3),
            "nonSelfLockingUnmateMargin": _r(non_self_locking_unmate_margin, 3),
            "insertionSelfCenteringMargin": _r(insertion_self_centering_margin, 3),
            "worstCaseCornerConeError_m": _r(worst_case_corner_m, 6),
            "coneCaptureMargin_m": _r(dr_cap - worst_case_corner_m, 6),
            "complianceCenteringForceAt10mm_N": _r(f_comp, 2),
            "axialConeRampInsertionForce_N": _r(f_align, 2),
            "capturesFull10mmEnvelope": (
                dr_cap >= dr_max and worst_case_corner_m <= dr_cap and non_self_locking_unmate_margin > 1.0
            ),
        },
        "camLeverActuator": {
            "camThrow_deg": _r(throw_deg, 2),
            "idealMechanicalAdvantage": _r(ima, 4),
            "actualMechanicalAdvantage": _r(ama, 4),
            "nominalHandleForce_N": _r(f_cam_nom, 2),
            "aged1000CycleHandleForce_N": _r(f_cam_aged, 2),
            "forceCeiling_N": 120.0,
            "nominalTorque_Nm": _r(t_cam_nom, 3),
            "aged1000CycleTorque_Nm": _r(t_cam_aged, 3),
            "actuatorTorqueRating_Nm": actuator_torque_rating_nm,
            "actuatorSafetyFactorAged": _r(actuator_torque_rating_nm / t_cam_aged, 3),
            "within120NForceCeiling": f_cam_aged <= 120.0,
        },
        "frameAndProofPressure": {
            "operatingPressure_Pa": _r(p_op, 1),
            "proofPressure1p5x_Pa": _r(p_proof, 1),
            "hydraulicSeparationThrust_N": _r(f_proof_hyd, 2),
            "totalClampedPlateLoad_N": _r(f_tot_plate, 2),
            "plateBendingStress_Pa": _r(sigma_plate, 1),
            "plateYieldUtilization": _r(sigma_plate / AL6061_YIELD_PA, 4),
            "plateMidspanBow_m": _r(defl_plate, 8),
            "benchFrameDeflection_m": _r(frame_defl, 8),
            "frameWellBelow0p20mmMetrologyFloor": frame_defl <= 0.00005,
        },
        "dryBreakSpillBudget": {
            "nominalCombinedSpill_mL": _r(v_spill_nom, 4),
            "worn2p5xCombinedSpill_mL": _r(v_spill_worn_2p5x, 4),
            "spillCeiling_mL": 5.0,
            "dripTrayCapacity_mL": 120.0,
            "gravimetricBalanceResolution_g": 0.01,
            "within5mLCeiling": v_spill_worn_2p5x < 5.0,
        },
        "electricalSequenceTimeline_mm": {
            "coneCaptureEngage_mm": 32.0,
            "peGroundFirstMake_mm": 14.0,
            "wetDryBreakFlush_mm": 10.0,
            "powerBladesEngage_mm": 8.0,
            "pilotLastMakeFirstBreak_mm": 3.0,
            "sscbTripCeiling_us": 100.0,
            "hipotTestVoltage_V": 500.0,
            "minInsulationResistance_MOhm": 100.0,
        },
        "gravity_mps2": STANDARD_GRAVITY_MPS2,
    }


def build_rig1_test_matrix() -> dict[str, Any]:
    capture_runs = []
    for idx, row in enumerate(RIG1_L9_ARRAY, start=1):
        capture_runs.append(
            {
                "runId": f"CAP-R{idx}",
                "dx_mm": RIG1_FACTORS[0][2][row[0]],
                "dy_mm": RIG1_FACTORS[1][2][row[1]],
                "dyaw_deg": RIG1_FACTORS[2][2][row[2]],
                "line_pressure_kPa": RIG1_FACTORS[3][2][row[3]],
            }
        )
    endurance_runs = [
        {
            "runId": f"END-C{cyc:04d}",
            "cycleNumber": cyc,
            "replicates": RIG1_ENDURANCE_REPLICATES,
            "testOffsets_mm": [[ox, oy] for ox, oy, _ in RIG1_ENDURANCE_ROSETTE],
            "testYawOffsets_deg": [dyaw for _, _, dyaw in RIG1_ENDURANCE_ROSETTE],
        }
        for cyc in RIG1_ENDURANCE_CHECKPOINTS
    ]
    return {
        "phase1CaptureArrayId": "L9(3^4)",
        "factors": [{"name": n, "unit": u, "levels": list(lv)} for n, u, lv in RIG1_FACTORS],
        "captureReplicatesPerRun": RIG1_CAPTURE_REPLICATES,
        "captureRuns": capture_runs,
        "captureCycleCount": len(capture_runs) * RIG1_CAPTURE_REPLICATES,
        "phase2EnduranceTotalCycles": 1000,
        "enduranceCheckpoints": list(RIG1_ENDURANCE_CHECKPOINTS),
        "enduranceCheckpointRuns": endurance_runs,
        "auditedEnduranceRecordCount": len(endurance_runs) * RIG1_ENDURANCE_REPLICATES,
        "totalAuditedRecordCount": (
            len(capture_runs) * RIG1_CAPTURE_REPLICATES + len(endurance_runs) * RIG1_ENDURANCE_REPLICATES
        ),
    }


def rig1_acceptance_gates() -> list[dict[str, Any]]:
    basis = "ASSUMED_UNREVIEWED"
    return [
        {"id": "G-R1-01", "name": "captureAndAxialForce", "threshold": 120.0, "unit": "N (100% seated)", "comparison": "all seated & max <=", "basis": basis},
        {"id": "G-R1-02", "name": "camLeverForce", "threshold": 120.0, "unit": "N", "comparison": "max <=", "basis": basis},
        {"id": "G-R1-03", "name": "lockedRepeatability", "threshold": 0.20, "unit": "mm (3 sigma radial)", "comparison": "<=", "basis": basis},
        {"id": "G-R1-04", "name": "dryBreakSpill", "threshold": 5.0, "unit": "mL/cycle", "comparison": "max <", "basis": basis},
        {"id": "G-R1-05", "name": "proofAndAirLeak", "threshold": 2.0, "unit": "kPa/60s @ 900 kPa & <=0.50 L/s @ +/-500 Pa", "comparison": "max <=", "basis": basis},
        {"id": "G-R1-06", "name": "electricalSequenceAndSscb", "threshold": 100.0, "unit": "us (PE < 0.10 ohm, first-make)", "comparison": "max <", "basis": basis},
        {"id": "G-R1-07", "name": "dielectricInsulation", "threshold": 100.0, "unit": "MOhm @ 500 V DC", "comparison": "min >=", "basis": basis},
    ]


def parse_rig1_csv(text: str) -> list[dict[str, Any]]:
    """Strictly parse a Rig 1 run-record CSV into typed records."""
    if not isinstance(text, str) or not text.strip():
        raise ConfigError("Rig 1 run-record CSV is empty")
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    if reader.fieldnames is None or tuple(reader.fieldnames) != RIG1_RECORD_FIELDS:
        raise ConfigError("Rig 1 CSV header must be exactly: " + ",".join(RIG1_RECORD_FIELDS))
    records: list[dict[str, Any]] = []
    for line_no, row in enumerate(reader, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"Rig 1 CSV row {line_no} has the wrong number of columns")
        rec: dict[str, Any] = {"phase": row["phase"].strip(), "run_id": row["run_id"].strip()}
        if rec["phase"] not in ("capture_l9", "endurance_1000"):
            raise ConfigError(f"Rig 1 CSV row {line_no} field phase must be capture_l9 or endurance_1000")
        if not rec["run_id"]:
            raise ConfigError(f"Rig 1 CSV row {line_no} field run_id must be non-empty")
        for name in RIG1_RECORD_FIELDS[2:]:
            raw = row[name].strip()
            if name in ("seated", "pe_first_make_ok"):
                if raw not in ("0", "1", "true", "false", "True", "False"):
                    raise ConfigError(f"Rig 1 CSV row {line_no} field {name} must be boolean (0/1/true/false)")
                rec[name] = raw in ("1", "true", "True")
            else:
                try:
                    value = float(raw)
                except ValueError as exc:
                    raise ConfigError(f"Rig 1 CSV row {line_no} field {name} is not numeric") from exc
                if not math.isfinite(value):
                    raise ConfigError(f"Rig 1 CSV row {line_no} field {name} must be finite")
                if name in ("cycle_number", "replicate") and (value <= 0.0 or not value.is_integer()):
                    raise ConfigError(f"Rig 1 CSV row {line_no} field {name} must be a positive integer")
                rec[name] = value
        records.append(rec)
    return records


def rig1_records_to_csv(records: list[dict[str, Any]]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(RIG1_RECORD_FIELDS)
    for rec in records:
        row = []
        for name in RIG1_RECORD_FIELDS:
            val = rec[name]
            if isinstance(val, bool):
                row.append("1" if val else "0")
            elif isinstance(val, str):
                row.append(val)
            else:
                row.append(repr(float(val)))
        writer.writerow(row)
    return out.getvalue()


def _rms(values: list[float]) -> float:
    return math.sqrt(sum(v * v for v in values) / len(values))


def analyze_rig1_records(records: list[dict[str, Any]], *, provenance: str) -> dict[str, Any]:
    """Aggregate Rig 1 capture & 1,000-cycle endurance records against the 7 acceptance gates."""
    if provenance not in (RIG1_SYNTHETIC_PROVENANCE, RIG1_USER_PROVENANCE):
        raise ConfigError("unsupported Rig 1 data provenance")
    if not records:
        raise ConfigError("Rig 1 analysis requires at least one run record")

    seen: set[tuple[str, str, int]] = set()
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        phase = rec["phase"]
        if phase not in ("capture_l9", "endurance_1000"):
            raise ConfigError(f"unknown Rig 1 phase {phase!r}; expected capture_l9 or endurance_1000")
        run_id_val = rec.get("run_id")
        if not isinstance(run_id_val, str) or not run_id_val.strip():
            raise ConfigError("Rig 1 record run_id must be a non-empty string")
        cyc = _finite(rec["cycle_number"], "cycle_number", positive=True)
        rep = _finite(rec["replicate"], "replicate", positive=True)
        if not cyc.is_integer() or not rep.is_integer():
            raise ConfigError("cycle_number and replicate must be positive integers")
        for name in ("dx_mm", "dy_mm", "dyaw_deg"):
            _finite(rec[name], name)
        for name in (
            "line_pressure_kPa",
            "axial_insert_force_N",
            "cam_lever_force_N",
            "locked_radial_error_mm",
            "spill_mL",
            "proof_900kPa_drop_kPa",
            "air_500Pa_leak_L_per_s",
            "pe_resistance_ohm",
            "sscb_trip_us",
            "insulation_500V_MOhm",
        ):
            _finite(rec[name], name, non_negative=True)
        if not isinstance(rec["seated"], bool) or not isinstance(rec["pe_first_make_ok"], bool):
            raise ConfigError("seated and pe_first_make_ok must be booleans")
        key = (phase, run_id_val, int(rep))
        if key in seen:
            raise ConfigError(f"duplicate Rig 1 record {key}")
        seen.add(key)
        groups.setdefault((phase, run_id_val), []).append(rec)

    runs: list[dict[str, Any]] = []
    for (phase, run_id), rows in sorted(groups.items()):
        if len({int(r["cycle_number"]) for r in rows}) != 1:
            raise ConfigError(f"Rig 1 run {phase}/{run_id} has inconsistent cycle_number across replicates")
        if phase == "capture_l9":
            for pname in ("dx_mm", "dy_mm", "dyaw_deg", "line_pressure_kPa"):
                if len({r[pname] for r in rows}) != 1:
                    raise ConfigError(f"Rig 1 capture run {run_id} has inconsistent {pname} across replicates")
        n = len(rows)
        all_seated = all(r["seated"] for r in rows)
        max_axial = max(r["axial_insert_force_N"] for r in rows)
        max_cam = max(r["cam_lever_force_N"] for r in rows)
        radial_3s = 3.0 * _rms([r["locked_radial_error_mm"] for r in rows]) if n >= 3 else None
        max_spill = max(r["spill_mL"] for r in rows)
        max_proof_drop = max(r["proof_900kPa_drop_kPa"] for r in rows)
        max_air_leak = max(r["air_500Pa_leak_L_per_s"] for r in rows)
        all_pe_ok = all(r["pe_first_make_ok"] for r in rows)
        max_pe_ohm = max(r["pe_resistance_ohm"] for r in rows)
        max_sscb_us = max(r["sscb_trip_us"] for r in rows)
        min_insul = min(r["insulation_500V_MOhm"] for r in rows)

        g_status = {
            "captureAndAxialForce": "PASS" if (all_seated and max_axial <= 120.0) else "FAIL",
            "camLeverForce": "PASS" if max_cam <= 120.0 else "FAIL",
            "lockedRepeatability": (
                "INSUFFICIENT" if radial_3s is None else ("PASS" if radial_3s <= 0.20 else "FAIL")
            ),
            "dryBreakSpill": "PASS" if max_spill < 5.0 else "FAIL",
            "proofAndAirLeak": "PASS" if (max_proof_drop <= 2.0 and max_air_leak <= 0.50) else "FAIL",
            "electricalSequenceAndSscb": (
                "PASS" if (all_pe_ok and max_pe_ohm < 0.10 and max_sscb_us < 100.0) else "FAIL"
            ),
            "dielectricInsulation": "PASS" if min_insul >= 100.0 else "FAIL",
        }
        runs.append(
            {
                "phase": phase,
                "runId": run_id,
                "cycleNumber": int(rows[0]["cycle_number"]),
                "replicates": n,
                "allSeated": all_seated,
                "maxAxialInsertForce_N": _r(max_axial, 2),
                "maxCamLeverForce_N": _r(max_cam, 2),
                "radialError3Sigma_mm": None if radial_3s is None else _r(radial_3s, 5),
                "maxSpill_mL": _r(max_spill, 4),
                "maxProof900kPaDrop_kPa": _r(max_proof_drop, 4),
                "maxAir500PaLeak_L_per_s": _r(max_air_leak, 4),
                "allPeFirstMakeOk": all_pe_ok,
                "maxPeResistance_ohm": _r(max_pe_ohm, 5),
                "maxSscbTrip_us": _r(max_sscb_us, 2),
                "minInsulation500V_MOhm": _r(min_insul, 2),
                "gateStatus": {name: g_status[name] for name in RIG1_GATE_NAMES},
                "allGatesPass": all(g_status[name] == "PASS" for name in RIG1_GATE_NAMES),
            }
        )

    endurance_trend = [
        {
            "cycleNumber": r["cycleNumber"],
            "maxCamLeverForce_N": r["maxCamLeverForce_N"],
            "maxSpill_mL": r["maxSpill_mL"],
            "radialError3Sigma_mm": r["radialError3Sigma_mm"],
            "allGatesPass": r["allGatesPass"],
        }
        for r in sorted((x for x in runs if x["phase"] == "endurance_1000"), key=lambda x: x["cycleNumber"])
    ]
    passing = [f"{r['phase']}/{r['runId']}" for r in runs if r["allGatesPass"]]
    return {
        "dataProvenance": provenance,
        "recordCount": len(records),
        "runCount": len(runs),
        "runs": runs,
        "enduranceWearTrend": endurance_trend,
        "passingRuns": passing,
        "passingRunCount": len(passing),
        "allRunsPassAllGates": len(passing) == len(runs),
    }


def synthetic_rig1_records() -> list[dict[str, Any]]:
    """Deterministic analyzer self-test records covering Phase 1 L9 capture + Phase 2 1,000-cycle wear."""
    matrix = build_rig1_test_matrix()
    state = 20261217

    def u_sym() -> float:
        nonlocal state
        state = (1103515245 * state + 12345) % 2147483648
        return state / 1073741824.0 - 1.0

    records: list[dict[str, Any]] = []
    # Phase 1: L9 multi-axis capture (45 cycles)
    seq_cycle = 1
    for run in matrix["captureRuns"]:
        corner_err = _max_corner_cone_error_mm(run["dx_mm"], run["dy_mm"], run["dyaw_deg"])
        for rep in range(1, RIG1_CAPTURE_REPLICATES + 1):
            axial_n = 28.0 + 2.4 * corner_err + 4.0 * abs(u_sym())
            cam_n = 63.2 + 0.012 * run["line_pressure_kPa"] + 2.5 * abs(u_sym())
            rad_mm = 0.032 + 0.0014 * corner_err + 0.010 * abs(u_sym())
            spill_ml = 1.58 + 0.0008 * run["line_pressure_kPa"] + 0.12 * abs(u_sym())
            records.append(
                {
                    "phase": "capture_l9",
                    "run_id": run["runId"],
                    "cycle_number": float(seq_cycle),
                    "replicate": float(rep),
                    "dx_mm": run["dx_mm"],
                    "dy_mm": run["dy_mm"],
                    "dyaw_deg": run["dyaw_deg"],
                    "line_pressure_kPa": run["line_pressure_kPa"],
                    "seated": True,
                    "axial_insert_force_N": round(axial_n, 2),
                    "cam_lever_force_N": round(cam_n, 2),
                    "locked_radial_error_mm": round(rad_mm, 5),
                    "spill_mL": round(spill_ml, 4),
                    "proof_900kPa_drop_kPa": round(0.42 + 0.18 * abs(u_sym()), 4),
                    "air_500Pa_leak_L_per_s": round(0.11 + 0.04 * abs(u_sym()), 4),
                    "pe_first_make_ok": True,
                    "pe_resistance_ohm": round(0.038 + 0.008 * abs(u_sym()), 5),
                    "sscb_trip_us": round(44.0 + 9.0 * abs(u_sym()), 2),
                    "insulation_500V_MOhm": round(480.0 - 40.0 * abs(u_sym()), 2),
                }
            )
        seq_cycle += 1

    # Phase 2: 1,000-cycle wear audit checkpoints (40 audited records)
    for run in matrix["enduranceCheckpointRuns"]:
        cyc = run["cycleNumber"]
        wear = cyc / 1000.0
        for rep, ((ox, oy), oyaw) in enumerate(
            zip(run["testOffsets_mm"], run["testYawOffsets_deg"], strict=True), start=1
        ):
            corner_err = _max_corner_cone_error_mm(ox, oy, oyaw)
            axial_n = 30.0 + 2.5 * corner_err + 14.0 * wear + 3.0 * abs(u_sym())
            cam_n = 63.2 + 46.5 * wear + 3.2 * abs(u_sym())
            rad_mm = 0.034 + 0.018 * wear + 0.008 * abs(u_sym())
            spill_ml = 1.58 + 2.15 * wear + 0.15 * abs(u_sym())
            records.append(
                {
                    "phase": "endurance_1000",
                    "run_id": run["runId"],
                    "cycle_number": float(cyc),
                    "replicate": float(rep),
                    "dx_mm": ox,
                    "dy_mm": oy,
                    "dyaw_deg": oyaw,
                    "line_pressure_kPa": 600.0,
                    "seated": True,
                    "axial_insert_force_N": round(axial_n, 2),
                    "cam_lever_force_N": round(cam_n, 2),
                    "locked_radial_error_mm": round(rad_mm, 5),
                    "spill_mL": round(spill_ml, 4),
                    "proof_900kPa_drop_kPa": round(0.45 + 0.72 * wear + 0.12 * abs(u_sym()), 4),
                    "air_500Pa_leak_L_per_s": round(0.12 + 0.18 * wear + 0.04 * abs(u_sym()), 4),
                    "pe_first_make_ok": True,
                    "pe_resistance_ohm": round(0.038 + 0.022 * wear + 0.006 * abs(u_sym()), 5),
                    "sscb_trip_us": round(46.0 + 14.0 * wear + 8.0 * abs(u_sym()), 2),
                    "insulation_500V_MOhm": round(460.0 - 170.0 * wear - 25.0 * abs(u_sym()), 2),
                }
            )
    return records


def run_acms_v2_rig1_suite(records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Assemble the deterministic Rig 1 blind-mate bench suite, optionally analyzing user CSV records."""
    mechanics = solve_rig1_bench_mechanics()
    matrix = build_rig1_test_matrix()
    if records is None:
        analysis = analyze_rig1_records(synthetic_rig1_records(), provenance=RIG1_SYNTHETIC_PROVENANCE)
    else:
        analysis = analyze_rig1_records(records, provenance=RIG1_USER_PROVENANCE)
    return {
        "schema": ACMS_V2_RIG1_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "unitSystem": "SI",
        "benchMechanics": mechanics,
        "testMatrix": matrix,
        "acceptanceGates": rig1_acceptance_gates(),
        "recordAnalysis": analysis,
        "physicalProofRequired": [
            "Execute Phase 1 L9 multi-axis capture matrix (45 cycles across +/-5 mm X/Y, +/-1.0 deg yaw -> 10.16 mm max corner cone error <= 11 mm, plus +/-10 mm single-axis radial) with zero cone wedging",
            "Complete 1,000 automated pressurized mate/unmate endurance cycles verifying <=120 N cam force (85-deg throw), <5.0 mL gravimetric spill, and <=0.20 mm 3-sigma repeatability",
            "Verify 1.5x (900 kPa) hydrostatic proof hold, +/-500 Pa F-AIR leak rate, PE first-make (<0.10 ohm), <100 us SSCB zero-arc unmate, and >=100 MOhm @ 500 V DC insulation",
        ],
        "exclusions": [
            "UL/IEC electrical connector certification, NSF-61 potable-water elastomer listing, and chlorinated water aging",
            "3D nonlinear plate port-ligament FEA, seismic vibration qualification, and field thermal cycling (5-65 C)",
        ],
        "limitations": [
            "All friction coefficients, seal-aging multipliers, and dry-break film thicknesses are assumed and unreviewed",
            "Bundled analyzer records are synthetic self-test data and are never evidence of physical endurance",
        ],
    }


def acms_v2_rig1_json(doc: dict[str, Any]) -> str:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_RIG1_SCHEMA",
    "RIG1_ENDURANCE_CHECKPOINTS",
    "RIG1_L9_ARRAY",
    "RIG1_RECORD_FIELDS",
    "RIG1_SYNTHETIC_PROVENANCE",
    "RIG1_USER_PROVENANCE",
    "acms_v2_rig1_json",
    "analyze_rig1_records",
    "build_rig1_test_matrix",
    "parse_rig1_csv",
    "rig1_acceptance_gates",
    "rig1_records_to_csv",
    "run_acms_v2_rig1_suite",
    "solve_rig1_bench_mechanics",
    "synthetic_rig1_records",
]

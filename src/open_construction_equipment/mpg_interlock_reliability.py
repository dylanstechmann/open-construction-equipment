# SPDX-License-Identifier: Apache-2.0
"""Interlock v2 reliability, CTMC PFH/PFDavg, spurious-trip availability, proof-test & B10d wear-out screen (AN-MPG-019A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Wheel-runnable,
deterministic, simulation-only concept reliability screen for OCE-MPG-01 Interlock v2
synced live to AN-MPG-005A, AN-MPG-014A, AN-MPG-018A, and maintenance/mpg01/service-intervals.json:

  1. Pillar 1 — Exact 5-state 1oo2 (and 3-state 1oo1) Continuous-Time Markov Chain (CTMC)
     transient PFH_avg and PFD_avg per safety function (SF-01..SF-08) using pure-Python
     scaling-and-squaring matrix exponential expm(Q*T), verified against exact closed-form
     analytical parity gates (<= 1e-12 abs error), plus beta, DC, and T1 sweeps.
  2. Pillar 2 — Dual-channel BOM reconciliation mapping AN-MPG-018A's 6 dual-channel fault
     flags against AN-MPG-005A's SEN-GRP-01..06 sensor inventory without modifying BOMs.
  3. Pillar 3 — Spurious-trip rate, 20 ms debounce glitch rejection, downtime, availability
     (active-cycle and calendar-year), and lost retrieval throughput (1oo1 vs 1oo2 vs 2oo3).
  4. Pillar 4 — Proof-test interval bisection vs proposed SVC-MPG-001/011/014 intervals
     (surfacing PROOF_TEST_GAP items) and B10d T10d wear-out across 8/20/60 cycles/day.
  5. Pure-ASCII CSP-safe 3-panel SVG DWG-MPG-19-interlock-reliability-pfh-spurious-trip-and-proof-test.svg.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false, safetyRated=false, certificationStatus=NOT_CERTIFIED_PL_SIL_TBD,
reliabilityDataStatus=TBD, and bandLabelNotice=INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

from .config import ConfigError
from .mpg_electrical import MpgElectricalInput
from .mpg_mechanics import MpgMechanicsInput
from .resources import default_data_root

MPG_INTERLOCK_RELIABILITY_SCHEMA = "open-construction-equipment/mpg-interlock-reliability-result/1"
MPG_INTERLOCK_RELIABILITY_SCHEMA_VERSION = "1.0.0"
MPG_INTERLOCK_RELIABILITY_DRAWING_FILE = (
    "DWG-MPG-19-interlock-reliability-pfh-spurious-trip-and-proof-test.svg"
)
MPG_SERVICE_INTERVALS_REL = "maintenance/mpg01/service-intervals.json"

MPG_INTERLOCK_RELIABILITY_TRACE_IDS: tuple[str, ...] = (
    "AN-MPG-005A",
    "AN-MPG-008A",
    "AN-MPG-014A",
    "AN-MPG-018A",
    "BOM-MPG-SAF-001",
    "BOM-MPG-SEN-001",
    "DI-MPG-SAF-001",
    "HZ-MPG-003",
    "SR-MPG-001",
    "SR-MPG-004",
    "SR-MPG-005",
    "SR-MPG-006",
    "SR-MPG-012",
    "SVC-MPG-001",
    "SVC-MPG-011",
    "SVC-MPG-014",
)

HOURS_PER_YEAR = 8760.0
MISSION_TIME_YR = 20.0
MTTR_DD_H = 8.0
SPURIOUS_RECOVERY_H = 0.25
GLITCH_MEAN_DURATION_MS = 5.0
LIGHT_CURTAIN_SUBSYSTEM_PFH = 3.0e-9
LIGHT_CURTAIN_SPURIOUS_PER_YR = 0.05
FAN_TACH_SPURIOUS_PER_YR = 0.10

# Expected upstream anchors (fail closed on drift)
_EXPECTED_DEMAND_CYCLES_YR = 14600.0
_EXPECTED_MTTFD_UNCAPPED_YR = 456.62
_EXPECTED_DC_AVG_PCT = 90.0
_EXPECTED_CCF_SCORE = 70
_EXPECTED_DEBOUNCE_MS = 20.0
_EXPECTED_REASON_CODES = 25
_EXPECTED_SUSTAINABLE_VPH = 10.0
_EXPECTED_SVC_DAYS = {
    "SVC-MPG-001": 1,
    "SVC-MPG-011": 90,
    "SVC-MPG-014": 365,
}

# Indicative screening PFH band thresholds (/h) — NOT a PL or SIL certification claim
_BAND_THRESHOLDS: tuple[tuple[float, str], ...] = (
    (1.0e-8, "below_e_band"),
    (1.0e-7, "e_band"),
    (1.0e-6, "d_band"),
    (3.0e-6, "c_band"),
)
_BAND_ORDER: dict[str, int] = {
    "below_e_band": 0,
    "e_band": 1,
    "d_band": 2,
    "c_band": 3,
    "above_c_band": 4,
}
_BAND_LABEL_NOTICE = "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM"

# Synthetic input-device assumptions (all TBD; not from a manufacturer datasheet or reliability DB)
_DEVICE_ASSUMPTIONS: dict[str, dict[str, Any]] = {
    "limit_switch": {
        "deviceId": "DEV-LIMIT-NC",
        "label": "Positive-opening NC limit switch (synthetic assumption)",
        "b10dCycles": 1.0e7,
        "demandMode": "system_cycles",
        "fixedAnnualOps": None,
        "mttfdFixed_yr": None,
        "assumedDc_pct": 90.0,
        "spuriousRate_per_yr": 0.05,
        "status": "TBD",
    },
    "estop_pushbutton": {
        "deviceId": "DEV-ESTOP-PB",
        "label": "Dual-channel E-stop pushbutton (synthetic assumption, weekly test)",
        "b10dCycles": 1.0e5,
        "demandMode": "fixed_low_demand",
        "fixedAnnualOps": 52.0,
        "mttfdFixed_yr": None,
        "assumedDc_pct": 99.0,
        "spuriousRate_per_yr": 0.01,
        "status": "TBD",
    },
    "slack_chain_switch": {
        "deviceId": "DEV-SLACK-SW",
        "label": "Spring-idler slack-chain NC switch (synthetic assumption)",
        "b10dCycles": 1.0e6,
        "demandMode": "system_cycles",
        "fixedAnnualOps": None,
        "mttfdFixed_yr": None,
        "assumedDc_pct": 60.0,
        "spuriousRate_per_yr": 0.10,
        "status": "TBD",
    },
    "drawwire_skew_transducer": {
        "deviceId": "DEV-DRAWWIRE-SKEW",
        "label": "Hydraulic cylinder draw-wire skew transducer (synthetic assumption, continuous electronics)",
        "b10dCycles": None,
        "demandMode": "continuous_electronics",
        "fixedAnnualOps": None,
        "mttfdFixed_yr": 150.0,
        "assumedDc_pct": 99.0,
        "spuriousRate_per_yr": 0.20,
        "status": "TBD",
    },
    "bumper_impact_switch": {
        "deviceId": "DEV-BUMPER-SW",
        "label": "Rear-bumper mechanical impact switch (synthetic assumption, low-demand)",
        "b10dCycles": 1.0e6,
        "demandMode": "fixed_low_demand",
        "fixedAnnualOps": 12.0,
        "mttfdFixed_yr": None,
        "assumedDc_pct": 60.0,
        "spuriousRate_per_yr": 0.05,
        "status": "TBD",
    },
    "light_curtain_subsystem": {
        "deviceId": "DEV-ESPE-TYPE4",
        "label": "Type 4 OSSD optical light-curtain subsystem (synthetic declared PFH)",
        "b10dCycles": None,
        "demandMode": "declared_subsystem_pfh",
        "fixedAnnualOps": None,
        "mttfdFixed_yr": None,
        "declaredPfh_per_h": LIGHT_CURTAIN_SUBSYSTEM_PFH,
        "assumedDc_pct": 99.0,
        "spuriousRate_per_yr": LIGHT_CURTAIN_SPURIOUS_PER_YR,
        "status": "TBD",
    },
    "cooler_fan_tach": {
        "deviceId": "DEV-FAN-TACH",
        "label": "Cooler-fan inductive tachometer pickup (availability/derate only, non-safety)",
        "b10dCycles": None,
        "demandMode": "availability_only",
        "fixedAnnualOps": None,
        "mttfdFixed_yr": None,
        "assumedDc_pct": 0.0,
        "spuriousRate_per_yr": FAN_TACH_SPURIOUS_PER_YR,
        "status": "TBD",
    },
}

_SAFETY_FUNCTION_SPECS: tuple[dict[str, Any], ...] = (
    {
        "sfId": "SF-01",
        "title": "Mechanical drop-latch engagement confirmation",
        "sensorGroupId": "SEN-GRP-01",
        "deviceKey": "limit_switch",
        "scopeNote": "2L3B & 4L2B elevated stalls",
        "svcCoverageId": "SVC-MPG-011",
        "defaultProofTestDays": 90,
        "bomChannelStatus": "SINGLE_CONTACT_REMEDY_REQUIRED",
        "v2FaultFlag": "latch_fault",
    },
    {
        "sfId": "SF-02",
        "title": "Vertical lift over-travel & home-limit interlock",
        "sensorGroupId": "SEN-GRP-02",
        "deviceKey": "limit_switch",
        "scopeNote": "2L3B & 4L2B vertical bays",
        "svcCoverageId": "SVC-MPG-011",
        "defaultProofTestDays": 90,
        "bomChannelStatus": "SINGLE_CONTACT_REMEDY_REQUIRED",
        "v2FaultFlag": "limit_switch_fault",
    },
    {
        "sfId": "SF-03",
        "title": "Horizontal shuttle end-of-travel & runaway cut-out",
        "sensorGroupId": "SEN-GRP-03",
        "deviceKey": "limit_switch",
        "scopeNote": "2L3B & 4L2B ground shuttle",
        "svcCoverageId": "SVC-MPG-011",
        "defaultProofTestDays": 90,
        "bomChannelStatus": "SINGLE_CONTACT_REMEDY_REQUIRED",
        "v2FaultFlag": "limit_switch_fault",
    },
    {
        "sfId": "SF-04",
        "title": "Slack-chain loss-of-tension immediate trip",
        "sensorGroupId": "SEN-GRP-04",
        "deviceKey": "slack_chain_switch",
        "scopeNote": "2L3B & 4L2B lift/shuttle chains",
        "svcCoverageId": "SVC-MPG-011",
        "defaultProofTestDays": 90,
        "bomChannelStatus": "SINGLE_CONTACT_REMEDY_REQUIRED",
        "v2FaultFlag": "slack_chain_fault",
    },
    {
        "sfId": "SF-05",
        "title": "Entry optical light-curtain & envelope perimeter stop",
        "sensorGroupId": "SEN-GRP-05",
        "deviceKey": "light_curtain_subsystem",
        "scopeNote": "2L3B & 4L2B front apron",
        "svcCoverageId": "SVC-MPG-001",
        "defaultProofTestDays": 1,
        "bomChannelStatus": "DUAL_CHANNEL_HARDWARE",
        "v2FaultFlag": "light_curtain_breached",
    },
    {
        "sfId": "SF-06",
        "title": "Hardwired dual-channel emergency stop loop",
        "sensorGroupId": "SEN-GRP-06",
        "deviceKey": "estop_pushbutton",
        "scopeNote": "2L3B & 4L2B global E-stop",
        "svcCoverageId": "SVC-MPG-001",
        "defaultProofTestDays": 1,
        "bomChannelStatus": "DUAL_CHANNEL_HARDWARE",
        "v2FaultFlag": "estop_active",
    },
    {
        "sfId": "SF-07",
        "title": "Dual-cylinder hydraulic skew trip (25 mm v2 gate)",
        "sensorGroupId": "V2-SEN-SKEW",
        "deviceKey": "drawwire_skew_transducer",
        "scopeNote": "Hydraulic 2L3B only (AN-MPG-018A)",
        "svcCoverageId": None,
        "defaultProofTestDays": 90,
        "bomChannelStatus": "NEW_V2_HARDWARE_TBD",
        "v2FaultFlag": "hydraulic_pressure_drop",
    },
    {
        "sfId": "SF-08",
        "title": "Rear elastomer bumper impact latch (v2 gate)",
        "sensorGroupId": "V2-SEN-BUMPER",
        "deviceKey": "bumper_impact_switch",
        "scopeNote": "2L3B & 4L2B rear bays (AN-MPG-018A)",
        "svcCoverageId": None,
        "defaultProofTestDays": 90,
        "bomChannelStatus": "NEW_V2_HARDWARE_TBD",
        "v2FaultFlag": "rear_bumper_impact",
    },
)

_SVG_HEADER = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    "<!-- SPDX-License-Identifier: Apache-2.0 -->\n"
    "<!-- CONCEPT ONLY (SIMULATED_UNREVIEWED / NOT_CERTIFIED_PL_SIL_TBD) - NOT FOR FABRICATION OR CERTIFICATION -->\n"
)


def _check_safe_output_path(path: Path) -> None:
    if path.exists() and path.is_symlink():
        raise ConfigError(f"refusing to write through symlink: {path}")
    for parent in path.parents:
        if parent.exists() and parent.is_symlink():
            raise ConfigError(f"refusing to write through symlinked parent directory: {parent}")


def _mat_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    n = len(a)
    out = [[0.0] * n for _ in range(n)]
    for i in range(n):
        ai = a[i]
        oi = out[i]
        for k in range(n):
            aik = ai[k]
            if aik == 0.0:
                continue
            bk = b[k]
            for j in range(n):
                oi[j] += aik * bk[j]
    return out


def _vec_mat_mul(v: list[float], m: list[list[float]]) -> list[float]:
    n = len(v)
    out = [0.0] * n
    for i in range(n):
        vi = v[i]
        if vi == 0.0:
            continue
        mi = m[i]
        for j in range(n):
            out[j] += vi * mi[j]
    return out


def ctmc_expm(q_scaled: list[list[float]], *, taylor_order: int = 18) -> list[list[float]]:
    """Compute expm(A) for small n x n matrices via scaling-and-squaring + Taylor series."""
    n = len(q_scaled)
    if n == 0 or any(len(row) != n for row in q_scaled):
        raise ConfigError("ctmc_expm requires a non-empty square matrix")
    norm_inf = max(sum(abs(x) for x in row) for row in q_scaled)
    if not math.isfinite(norm_inf):
        raise ConfigError("ctmc_expm encountered non-finite matrix entry")

    s = 0
    scale = 1.0
    while norm_inf / scale > 0.5:
        s += 1
        scale *= 2.0
        if s > 60:
            raise ConfigError("ctmc_expm scaling exponent exceeded safe bound")

    inv_scale = 1.0 / scale
    m = [[x * inv_scale for x in row] for row in q_scaled]
    res = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    term = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for k in range(1, taylor_order + 1):
        term = _mat_mul(term, m)
        inv_k = 1.0 / float(k)
        for i in range(n):
            ti = term[i]
            ri = res[i]
            for j in range(n):
                val = ti[j] * inv_k
                ti[j] = val
                ri[j] += val

    for _ in range(s):
        res = _mat_mul(res, res)
    return res


def _build_q_1oo1(lam_dd_h: float, lam_du_h: float, mu_h: float) -> list[list[float]]:
    """3-state 1oo1 CTMC generator (0=OK, 1=DD repairable, 2=DU absorbing fail)."""
    return [
        [-(lam_dd_h + lam_du_h), lam_dd_h, lam_du_h],
        [mu_h, -mu_h, 0.0],
        [0.0, 0.0, 0.0],
    ]


def _build_q_1oo2(
    lam_dd_h: float,
    lam_du_h: float,
    beta: float,
    mu_h: float,
) -> list[list[float]]:
    """5-state 1oo2 CTMC generator (0=both OK, 1=1 DD, 2=1 DU, 3=1 DD+1 DU, 4=fail absorbing)."""
    lam_dd_i = (1.0 - beta) * lam_dd_h
    lam_du_i = (1.0 - beta) * lam_du_h
    lam_ccf = beta * lam_du_h
    return [
        [-(2.0 * lam_dd_i + 2.0 * lam_du_i + lam_ccf), 2.0 * lam_dd_i, 2.0 * lam_du_i, 0.0, lam_ccf],
        [mu_h, -(mu_h + lam_du_i), 0.0, lam_du_i, 0.0],
        [0.0, 0.0, -(lam_dd_i + lam_du_i), lam_dd_i, lam_du_i],
        [0.0, 0.0, mu_h, -mu_h, 0.0],
        [0.0, 0.0, 0.0, 0.0, 0.0],
    ]


def _solve_ctmc_metrics(
    q: list[list[float]],
    t1_h: float,
    fail_state: int,
    *,
    grid_steps: int = 64,
) -> tuple[float, float, float]:
    """Return (p_fail_at_T1, pfd_avg, pfh_avg_per_h) using exact semigroup stepping on [0, T1]."""
    n = len(q)
    dt = t1_h / float(grid_steps)
    q_dt = [[x * dt for x in row] for row in q]
    e_dt = ctmc_expm(q_dt)
    p = [0.0] * n
    p[0] = 1.0
    area = 0.0
    prev_pf = 0.0
    for _ in range(grid_steps):
        p = _vec_mat_mul(p, e_dt)
        pf = p[fail_state]
        area += 0.5 * (prev_pf + pf) * dt
        prev_pf = pf
    p_fail = prev_pf
    pfd_avg = area / t1_h
    pfh_avg = p_fail / t1_h
    return p_fail, pfd_avg, pfh_avg


def verify_ctmc_analytical_parity(
    *,
    q_1oo1_override: list[list[float]] | None = None,
    q_1oo2_override: list[list[float]] | None = None,
) -> dict[str, Any]:
    """Verify exact closed-form analytical parity for pure-DU 1oo1 and independent 1oo2 (<= 1e-12)."""
    lam_cases = (1.0e-7, 1.0e-6, 5.0e-6, 2.0e-5)
    t_cases_h = (24.0, 2160.0, 8760.0, 43800.0)
    max_err_1oo1 = 0.0
    max_err_1oo2 = 0.0
    checked_pairs = 0
    for lam in lam_cases:
        q1 = q_1oo1_override if q_1oo1_override is not None else _build_q_1oo1(0.0, lam, 0.0)
        q2 = q_1oo2_override if q_1oo2_override is not None else _build_q_1oo2(0.0, lam, 0.0, 0.0)
        for t_h in t_cases_h:
            q1_t = [[x * t_h for x in row] for row in q1]
            q2_t = [[x * t_h for x in row] for row in q2]
            p1_num = ctmc_expm(q1_t)[0][2]
            p2_num = ctmc_expm(q2_t)[0][4]
            p1_exact = -math.expm1(-lam * t_h)
            p2_exact = p1_exact * p1_exact
            max_err_1oo1 = max(max_err_1oo1, abs(p1_num - p1_exact))
            max_err_1oo2 = max(max_err_1oo2, abs(p2_num - p2_exact))
            checked_pairs += 1
    tol = 1.0e-12
    if max_err_1oo1 > tol or max_err_1oo2 > tol:
        raise ConfigError(
            f"CTMC analytical parity failed: 1oo1 max err={max_err_1oo1:.3e}, "
            f"1oo2 max err={max_err_1oo2:.3e} (limit {tol:.1e})"
        )
    return {
        "parityTolerance": tol,
        "casesChecked": checked_pairs,
        "pureDu1oo1MaxAbsError": float(f"{max_err_1oo1:.3e}"),
        "independent1oo2PureDuMaxAbsError": float(f"{max_err_1oo2:.3e}"),
        "allParityGatesPassed": True,
    }


def classify_pfh_band(pfh_per_h: float) -> str:
    """Map PFH (/h) to an indicative screening band label (NOT a PL/SIL claim)."""
    for upper, label in _BAND_THRESHOLDS:
        if pfh_per_h < upper:
            return label
    return "above_c_band"


def _iec_1oo2_pfh_approx(
    lam_d_h: float,
    dc_frac: float,
    beta: float,
    t1_h: float,
    mttr_h: float,
) -> float:
    """Informational simplified IEC-style 1oo2 PFH approximation (no gate)."""
    lam_du = (1.0 - dc_frac) * lam_d_h
    lam_dd = dc_frac * lam_d_h
    t_ce = ((lam_du / lam_d_h) * (0.5 * t1_h + mttr_h) + (lam_dd / lam_d_h) * mttr_h) if lam_d_h > 0.0 else 0.0
    return 2.0 * ((1.0 - beta) * lam_du) ** 2 * t_ce + beta * lam_du


def _bisect_max_t1_for_d_band(
    lam_dd_h: float,
    lam_du_h: float,
    beta: float,
    mu_h: float,
    extra_series_pfh: float = 0.0,
    *,
    t_min_h: float = 24.0,
    t_max_h: float = 87600.0,
    pfh_limit: float = 1.0e-6,
) -> float:
    """Find max proof-test interval T1 in [24 h, 87,600 h] keeping 1oo2 PFH < 1e-6 /h (1% log bisection)."""
    q = _build_q_1oo2(lam_dd_h, lam_du_h, beta, mu_h)

    def _pfh(t_h: float) -> float:
        _, _, pfh = _solve_ctmc_metrics(q, t_h, 4, grid_steps=16)
        return pfh + extra_series_pfh

    if _pfh(t_max_h) < pfh_limit:
        return round(t_max_h, 1)
    if _pfh(t_min_h) >= pfh_limit:
        return round(t_min_h, 1)

    lo = math.log(t_min_h)
    hi = math.log(t_max_h)
    while math.exp(hi - lo) > 1.01:
        mid = 0.5 * (lo + hi)
        if _pfh(math.exp(mid)) < pfh_limit:
            lo = mid
        else:
            hi = mid
    return round(math.exp(lo), 1)


def _load_service_intervals(data_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    base = data_dir if data_dir is not None else default_data_root()
    si_path = base / MPG_SERVICE_INTERVALS_REL
    if not si_path.is_file():
        raise ConfigError(f"missing packaged/source service-intervals fixture: {si_path}")
    doc = json.loads(si_path.read_text(encoding="utf-8"))
    items = doc.get("items")
    if not isinstance(items, list):
        raise ConfigError(f"{MPG_SERVICE_INTERVALS_REL}: missing items list")
    return {str(it["serviceId"]): it for it in items if isinstance(it, dict) and "serviceId" in it}


def _round_sig(val: float, digits: int = 6) -> float:
    if val == 0.0:
        return 0.0
    return float(f"{val:.{digits}e}")


def calculate_mpg_interlock_reliability(
    mech_model: MpgMechanicsInput,
    electrical_model: MpgElectricalInput,
    *,
    mechanics_result: dict[str, Any] | None = None,
    electrical_result: dict[str, Any] | None = None,
    interlock_v2_result: dict[str, Any] | None = None,
    dispatch_queue_result: dict[str, Any] | None = None,
    data_root_override: Path | None = None,
) -> dict[str, Any]:
    """Compute complete AN-MPG-019A Interlock v2 CTMC reliability, spurious-trip & wear-out screen."""
    if not isinstance(mech_model, MpgMechanicsInput):
        raise ConfigError("mech_model must be a loaded MpgMechanicsInput")
    if not isinstance(electrical_model, MpgElectricalInput):
        raise ConfigError("electrical_model must be a loaded MpgElectricalInput")

    # Lazy upstream imports avoid circular import chains with mpg_safety_case.
    from .mpg_dispatch_queue import calculate_mpg_dispatch_queue
    from .mpg_electrical import calculate_mpg_electrical
    from .mpg_interlock_v2 import _FAULT_CHANNEL_NAMES, calculate_mpg_interlock_v2
    from .mpg_mechanics import calculate_mpg_mechanics

    mech_res = mechanics_result if mechanics_result is not None else calculate_mpg_mechanics(mech_model)
    elec_res = (
        electrical_result
        if electrical_result is not None
        else calculate_mpg_electrical(mech_model, electrical_model)
    )
    iv2_res = (
        interlock_v2_result
        if interlock_v2_result is not None
        else calculate_mpg_interlock_v2(
            mech_model,
            electrical_model,
            mechanics_result=mech_res,
            electrical_result=elec_res,
        )
    )
    dq_res = (
        dispatch_queue_result
        if dispatch_queue_result is not None
        else calculate_mpg_dispatch_queue(mech_model, mechanics_result=mech_res)
    )
    svc_by_id = _load_service_intervals(data_root_override)

    # ------------------------------------------------------------------
    # Live upstream anchor sync (fail-closed ConfigError on any drift)
    # ------------------------------------------------------------------
    sc = elec_res["hardwiredSafetyChain"]
    sv = elec_res["sensorValidityMatrix"]
    iv2_sum = iv2_res["summary"]
    iv2_checks = {c["parameter"]: c for c in iv2_res["thresholdSync"]["checks"]}
    dq_sum = dq_res["summary"]

    n_op_yr = float(sc["annualDemandCycles"])
    mttfd_relay_yr = float(electrical_model.safety_relay_b10d_cycles) / (0.1 * n_op_yr)
    mttfd_cont_yr = float(electrical_model.contactor_b10d_cycles) / (0.1 * n_op_yr)
    mttfd_recomputed_yr = 1.0 / ((1.0 / mttfd_relay_yr) + (1.0 / mttfd_cont_yr))
    mttfd_upstream_yr = float(sc["singleChannelMttfdUncapped_yr"])
    dc_avg_pct = float(sc["diagnosticCoverageAvg_pct"])
    ccf_score = int(sc["commonCauseFailureScore"])
    debounce_005_ms = float(sv["debounceWindow_ms"])
    debounce_018_ms = float(iv2_checks["sensor_discordance_window_ms"]["v2Constant"])
    reason_codes_total = int(iv2_sum["totalReasonCodesCount"])
    sustainable_vph = float(dq_sum["twoLevelSustainableRateP95Under180s_veh_per_hr"])

    svc_days_live: dict[str, int] = {}
    for sid, expected_days in _EXPECTED_SVC_DAYS.items():
        if sid not in svc_by_id:
            raise ConfigError(f"missing required service interval {sid} in {MPG_SERVICE_INTERVALS_REL}")
        svc_days_live[sid] = int(svc_by_id[sid]["intervalDays"])

    sync_checks: list[dict[str, Any]] = []

    def _record_sync(param: str, expected: float, actual: float, source: str, tol: float = 1.0e-6) -> None:
        matched = abs(expected - actual) <= tol
        sync_checks.append(
            {
                "parameter": param,
                "constant": round(expected, 6),
                "upstreamValue": round(actual, 6),
                "upstreamSource": source,
                "matched": matched,
            }
        )
        if not matched:
            raise ConfigError(
                f"AN-MPG-019A upstream sync drift on {param}: expected {expected}, "
                f"upstream {actual} ({source})"
            )

    _record_sync(
        "annual_demand_cycles_per_yr",
        _EXPECTED_DEMAND_CYCLES_YR,
        n_op_yr,
        "AN-MPG-005A hardwiredSafetyChain.annualDemandCycles",
    )
    _record_sync(
        "single_channel_mttfd_uncapped_yr",
        round(mttfd_recomputed_yr, 2),
        mttfd_upstream_yr,
        "AN-MPG-005A hardwiredSafetyChain.singleChannelMttfdUncapped_yr",
        tol=0.01,
    )
    _record_sync(
        "diagnostic_coverage_avg_pct",
        _EXPECTED_DC_AVG_PCT,
        dc_avg_pct,
        "AN-MPG-005A hardwiredSafetyChain.diagnosticCoverageAvg_pct",
    )
    _record_sync(
        "common_cause_failure_score",
        float(_EXPECTED_CCF_SCORE),
        float(ccf_score),
        "AN-MPG-005A hardwiredSafetyChain.commonCauseFailureScore",
    )
    if abs(debounce_005_ms - debounce_018_ms) > 1.0e-6:
        raise ConfigError(
            f"debounce mismatch between AN-MPG-005A ({debounce_005_ms}) and AN-MPG-018A ({debounce_018_ms})"
        )
    _record_sync(
        "sensor_discordance_debounce_ms",
        _EXPECTED_DEBOUNCE_MS,
        debounce_005_ms,
        "AN-MPG-005A sensorValidityMatrix.debounceWindow_ms & AN-MPG-018A sensor_discordance_window_ms",
    )
    _record_sync(
        "interlock_v2_total_reason_codes",
        float(_EXPECTED_REASON_CODES),
        float(reason_codes_total),
        "AN-MPG-018A summary.totalReasonCodesCount",
    )
    _record_sync(
        "two_level_sustainable_throughput_veh_per_hr",
        _EXPECTED_SUSTAINABLE_VPH,
        sustainable_vph,
        "AN-MPG-014A summary.twoLevelSustainableRateP95Under180s_veh_per_hr",
    )
    for sid in ("SVC-MPG-001", "SVC-MPG-011", "SVC-MPG-014"):
        _record_sync(
            f"proof_test_interval_days_{sid.lower().replace('-', '_')}",
            float(_EXPECTED_SVC_DAYS[sid]),
            float(svc_days_live[sid]),
            f"{MPG_SERVICE_INTERVALS_REL} {sid}.intervalDays",
        )

    # ------------------------------------------------------------------
    # Exact CTMC analytical parity gate (must pass <= 1e-12)
    # ------------------------------------------------------------------
    ctmc_parity = verify_ctmc_analytical_parity()

    # ------------------------------------------------------------------
    # Pillar 1 — Exact CTMC PFH & PFDavg per safety function (SF-01..08)
    # ------------------------------------------------------------------
    beta_base = 0.02 if ccf_score >= 65 else 0.10
    mu_h = 1.0 / MTTR_DD_H
    dc_out_frac = dc_avg_pct / 100.0
    lam_relay_h = 1.0 / (mttfd_relay_yr * HOURS_PER_YEAR)
    lam_cont_h = 1.0 / (mttfd_cont_yr * HOURS_PER_YEAR)
    lam_out_h = lam_relay_h + lam_cont_h
    lam_out_dd_h = dc_out_frac * lam_out_h
    lam_out_du_h = (1.0 - dc_out_frac) * lam_out_h

    sf_rows: list[dict[str, Any]] = []
    sf_by_id: dict[str, dict[str, Any]] = {}
    sf_channel_params: dict[str, dict[str, float]] = {}

    for spec in _SAFETY_FUNCTION_SPECS:
        dev = _DEVICE_ASSUMPTIONS[spec["deviceKey"]]
        t1_h = float(spec["defaultProofTestDays"]) * 24.0
        extra_series_pfh = 0.0

        if dev["demandMode"] == "declared_subsystem_pfh":
            extra_series_pfh = float(dev["declaredPfh_per_h"])
            lam_in_h = 0.0
            lam_in_dd_h = 0.0
            lam_in_du_h = 0.0
            input_mttfd_yr = None
            input_nop_yr = n_op_yr
        elif dev["demandMode"] == "continuous_electronics":
            input_mttfd_yr = float(dev["mttfdFixed_yr"])
            input_nop_yr = n_op_yr
            lam_in_h = 1.0 / (input_mttfd_yr * HOURS_PER_YEAR)
            dc_in = float(dev["assumedDc_pct"]) / 100.0
            lam_in_dd_h = dc_in * lam_in_h
            lam_in_du_h = (1.0 - dc_in) * lam_in_h
        else:
            input_nop_yr = (
                n_op_yr if dev["demandMode"] == "system_cycles" else float(dev["fixedAnnualOps"])
            )
            input_mttfd_yr = float(dev["b10dCycles"]) / (0.1 * input_nop_yr)
            lam_in_h = 1.0 / (input_mttfd_yr * HOURS_PER_YEAR)
            dc_in = float(dev["assumedDc_pct"]) / 100.0
            lam_in_dd_h = dc_in * lam_in_h
            lam_in_du_h = (1.0 - dc_in) * lam_in_h

        lam_ch_h = lam_in_h + lam_out_h
        lam_ch_dd_h = lam_in_dd_h + lam_out_dd_h
        lam_ch_du_h = lam_in_du_h + lam_out_du_h
        dc_ch_eff = lam_ch_dd_h / lam_ch_h if lam_ch_h > 0.0 else 0.0

        q1 = _build_q_1oo1(lam_ch_dd_h, lam_ch_du_h, mu_h)
        q2 = _build_q_1oo2(lam_ch_dd_h, lam_ch_du_h, beta_base, mu_h)
        _, pfd_1oo1_ctmc, pfh_1oo1_ctmc = _solve_ctmc_metrics(q1, t1_h, 2)
        _, pfd_1oo2_ctmc, pfh_1oo2_ctmc = _solve_ctmc_metrics(q2, t1_h, 4)

        pfh_1oo1 = pfh_1oo1_ctmc + extra_series_pfh
        pfh_1oo2 = pfh_1oo2_ctmc + extra_series_pfh
        pfd_1oo1 = pfd_1oo1_ctmc + 0.5 * extra_series_pfh * t1_h
        pfd_1oo2 = pfd_1oo2_ctmc + 0.5 * extra_series_pfh * t1_h

        iec_approx_1oo2 = (
            _iec_1oo2_pfh_approx(lam_ch_h, dc_ch_eff, beta_base, t1_h, MTTR_DD_H) + extra_series_pfh
        )
        iec_ratio = iec_approx_1oo2 / pfh_1oo2 if pfh_1oo2 > 0.0 else 1.0

        band_1oo1 = classify_pfh_band(pfh_1oo1)
        band_1oo2 = classify_pfh_band(pfh_1oo2)

        row = {
            "sfId": spec["sfId"],
            "title": spec["title"],
            "sensorGroupId": spec["sensorGroupId"],
            "deviceId": dev["deviceId"],
            "scopeNote": spec["scopeNote"],
            "proofTestInterval_h": round(t1_h, 1),
            "proofTestInterval_days": int(spec["defaultProofTestDays"]),
            "inputAnnualOps": round(input_nop_yr, 1),
            "inputMttfd_yr": None if input_mttfd_yr is None else round(input_mttfd_yr, 2),
            "channelLambdaD_per_h": _round_sig(lam_ch_h),
            "channelLambdaDD_per_h": _round_sig(lam_ch_dd_h),
            "channelLambdaDU_per_h": _round_sig(lam_ch_du_h),
            "effectiveChannelDc_pct": round(dc_ch_eff * 100.0, 2),
            "declaredSubsystemPfh_per_h": _round_sig(extra_series_pfh),
            "betaUsed": beta_base,
            "pfh1oo1_per_h": _round_sig(pfh_1oo1),
            "pfdAvg1oo1": _round_sig(pfd_1oo1),
            "indicativeBand1oo1": band_1oo1,
            "pfh1oo2_per_h": _round_sig(pfh_1oo2),
            "pfdAvg1oo2": _round_sig(pfd_1oo2),
            "indicativeBand1oo2": band_1oo2,
            "pfhReductionFactor1oo1To1oo2": round(pfh_1oo1 / pfh_1oo2, 2),
            "iecApprox1oo2Pfh_per_h": _round_sig(iec_approx_1oo2),
            "iecApproxToCtmcRatio": round(iec_ratio, 4),
            "bandLabelNotice": _BAND_LABEL_NOTICE,
        }
        sf_rows.append(row)
        sf_by_id[spec["sfId"]] = row
        sf_channel_params[spec["sfId"]] = {
            "lam_ch_h": lam_ch_h,
            "lam_dd_h": lam_ch_dd_h,
            "lam_du_h": lam_ch_du_h,
            "dc_ch": dc_ch_eff,
            "extra_pfh": extra_series_pfh,
            "t1_h": t1_h,
        }

    # Sensitivity sweeps (beta, DC, T1) on representative SFs and all-SF T1 grid
    beta_sweep_sf = "SF-01"
    p01 = sf_channel_params[beta_sweep_sf]
    beta_sweep: list[dict[str, Any]] = []
    for b_val in (0.01, 0.02, 0.05, 0.10):
        qb = _build_q_1oo2(p01["lam_dd_h"], p01["lam_du_h"], b_val, mu_h)
        _, pfd_b, pfh_b = _solve_ctmc_metrics(qb, p01["t1_h"], 4)
        beta_sweep.append(
            {
                "sfId": beta_sweep_sf,
                "beta": b_val,
                "pfh1oo2_per_h": _round_sig(pfh_b),
                "pfdAvg1oo2": _round_sig(pfd_b),
                "indicativeBand": classify_pfh_band(pfh_b),
                "bandLabelNotice": _BAND_LABEL_NOTICE,
            }
        )

    dc_sweep_sf = "SF-07"
    p07 = sf_channel_params[dc_sweep_sf]
    dc_sweep: list[dict[str, Any]] = []
    for dc_pct in (0.0, 60.0, 90.0, 99.0):
        dc_f = dc_pct / 100.0
        ldd = dc_f * p07["lam_ch_h"]
        ldu = (1.0 - dc_f) * p07["lam_ch_h"]
        q1_dc = _build_q_1oo1(ldd, ldu, mu_h)
        q2_dc = _build_q_1oo2(ldd, ldu, beta_base, mu_h)
        _, _, pfh1_dc = _solve_ctmc_metrics(q1_dc, p07["t1_h"], 2)
        _, _, pfh2_dc = _solve_ctmc_metrics(q2_dc, p07["t1_h"], 4)
        dc_sweep.append(
            {
                "sfId": dc_sweep_sf,
                "dc_pct": dc_pct,
                "pfh1oo1_per_h": _round_sig(pfh1_dc),
                "indicativeBand1oo1": classify_pfh_band(pfh1_dc),
                "pfh1oo2_per_h": _round_sig(pfh2_dc),
                "indicativeBand1oo2": classify_pfh_band(pfh2_dc),
                "bandLabelNotice": _BAND_LABEL_NOTICE,
            }
        )

    t1_sweep_hours = tuple(float(svc_days_live[sid]) * 24.0 for sid in ("SVC-MPG-001", "SVC-MPG-011", "SVC-MPG-014"))
    t1_sweep: list[dict[str, Any]] = []
    for sf_id in ("SF-01", "SF-04", "SF-07"):
        ps = sf_channel_params[sf_id]
        q2_s = _build_q_1oo2(ps["lam_dd_h"], ps["lam_du_h"], beta_base, mu_h)
        points = []
        for th in t1_sweep_hours:
            _, pfd_t, pfh_t = _solve_ctmc_metrics(q2_s, th, 4)
            pfh_tot = pfh_t + ps["extra_pfh"]
            points.append(
                {
                    "proofTestInterval_h": round(th, 1),
                    "proofTestInterval_days": int(round(th / 24.0)),
                    "pfh1oo2_per_h": _round_sig(pfh_tot),
                    "pfdAvg1oo2": _round_sig(pfd_t + 0.5 * ps["extra_pfh"] * th),
                    "indicativeBand": classify_pfh_band(pfh_tot),
                    "bandLabelNotice": _BAND_LABEL_NOTICE,
                }
            )
        t1_sweep.append({"sfId": sf_id, "points": points})

    # ------------------------------------------------------------------
    # Pillar 2 — Dual-channel BOM reconciliation (read-only; zero BOM edits)
    # ------------------------------------------------------------------
    sv_groups = {str(g["groupId"]): g for g in sv["groups"]}
    group_to_sf = {
        "SEN-GRP-01": "SF-01",
        "SEN-GRP-02": "SF-02",
        "SEN-GRP-03": "SF-03",
        "SEN-GRP-04": "SF-04",
        "SEN-GRP-05": "SF-05",
        "SEN-GRP-06": "SF-06",
    }
    group_reconciliation: list[dict[str, Any]] = []
    single_contact_groups = 0
    dual_channel_groups = 0
    for gid in ("SEN-GRP-01", "SEN-GRP-02", "SEN-GRP-03", "SEN-GRP-04", "SEN-GRP-05", "SEN-GRP-06"):
        g = sv_groups[gid]
        sf = sf_by_id[group_to_sf[gid]]
        is_dual = gid in ("SEN-GRP-05", "SEN-GRP-06")
        if is_dual:
            dual_channel_groups += 1
            hw_status = "DUAL_CHANNEL_HARDWARE"
            remedy = "None required for dual-channel input wiring (already dual OSSD / dual NC E-stop); retain periodic proof test."
        else:
            single_contact_groups += 1
            hw_status = "SINGLE_CONTACT_REMEDY_REQUIRED"
            remedy = (
                "Replace single-NC limit/idler switches with dual-contact (2 NC) positive-opening switches "
                "at the same device count to realize true 1oo2 hardware independence (TBD; BOM unchanged)."
            )
        group_reconciliation.append(
            {
                "groupId": gid,
                "bomItemId": str(g["bomItemId"]),
                "countInBomSen001": int(g["countInBomSen001"]),
                "sensorRole": str(g["sensorRole"]),
                "linkedSfId": sf["sfId"],
                "hardwareChannelStatus": hw_status,
                "statusQuoArchitecture": "1oo2" if is_dual else "1oo1",
                "statusQuoPfh_per_h": sf["pfh1oo2_per_h"] if is_dual else sf["pfh1oo1_per_h"],
                "statusQuoIndicativeBand": sf["indicativeBand1oo2"] if is_dual else sf["indicativeBand1oo1"],
                "remedied1oo2Pfh_per_h": sf["pfh1oo2_per_h"],
                "remedied1oo2IndicativeBand": sf["indicativeBand1oo2"],
                "recommendedRemedy": remedy,
                "bandLabelNotice": _BAND_LABEL_NOTICE,
            }
        )

    flag_mapping_specs = {
        "estop_active": ("SEN-GRP-06", "DUAL_CHANNEL_HARDWARE", "Dual-channel NC E-stop chain"),
        "light_curtain_breached": ("SEN-GRP-05", "DUAL_CHANNEL_HARDWARE", "Type 4 dual OSSD light curtain"),
        "latch_fault": ("SEN-GRP-01", "SINGLE_CONTACT_REMEDY_REQUIRED", "12x single-NC drop-latch switches -> upgrade to 2 NC positive-opening (TBD)"),
        "hydraulic_pressure_drop": ("V2-SEN-SKEW", "NEW_V2_HARDWARE_TBD", "Add dual pressure switches & draw-wire skew transducers (TBD)"),
        "limit_switch_fault": ("SEN-GRP-02/03", "SINGLE_CONTACT_REMEDY_REQUIRED", "10x single-NC lift/shuttle switches -> upgrade to 2 NC positive-opening (TBD)"),
        "slack_chain_fault": ("SEN-GRP-04", "SINGLE_CONTACT_REMEDY_REQUIRED", "2x single-NC slack-chain switches -> upgrade to 2 NC positive-opening (TBD)"),
    }
    v2_flag_reconciliation = [
        {
            "faultChannelFlag": flag,
            "mappedSensorGroup": flag_mapping_specs[flag][0],
            "hardwareStatus": flag_mapping_specs[flag][1],
            "note": flag_mapping_specs[flag][2],
        }
        for flag in _FAULT_CHANNEL_NAMES
    ]

    # ------------------------------------------------------------------
    # Pillar 3 — Spurious trips, debounce rejection & availability
    # ------------------------------------------------------------------
    # Read 2L3B cycle time directly from AN-MPG-001A configurationSpaceTime.
    cfg_rows = mech_res["results"].get("configurationSpaceTime", [])
    cycle_s = next(
        (float(c["totalRetrievalCycle_s"]) for c in cfg_rows if c.get("applicationId") == "APP-MPG-COMPACT-2L3B"),
        None,
    )
    if cycle_s is not None and cycle_s > 0.0:
        annual_operating_hours = n_op_yr * cycle_s / 3600.0
        operating_hours_basis = (
            f"AN-MPG-001A APP-MPG-COMPACT-2L3B totalRetrievalCycle_s ({cycle_s:.2f} s) x {n_op_yr:.0f} ops/yr"
        )
    else:
        annual_operating_hours = HOURS_PER_YEAR
        operating_hours_basis = "calendar_8760_h_fallback"

    glitch_pass_fraction = math.exp(-debounce_005_ms / GLITCH_MEAN_DURATION_MS)
    mttr_spur_yr = SPURIOUS_RECOVERY_H / HOURS_PER_YEAR

    spurious_per_sf: list[dict[str, Any]] = []
    tot_1oo1_yr = 0.0
    tot_1oo2_yr = 0.0
    tot_2oo3_yr = 0.0
    for spec in _SAFETY_FUNCTION_SPECS:
        dev = _DEVICE_ASSUMPTIONS[spec["deviceKey"]]
        lam_s = float(dev["spuriousRate_per_yr"])
        r_1oo1 = lam_s
        r_1oo2 = 2.0 * lam_s
        r_2oo3 = 6.0 * (lam_s ** 2) * mttr_spur_yr
        tot_1oo1_yr += r_1oo1
        tot_1oo2_yr += r_1oo2
        tot_2oo3_yr += r_2oo3
        spurious_per_sf.append(
            {
                "sfId": spec["sfId"],
                "deviceId": dev["deviceId"],
                "rate1oo1_per_yr": round(r_1oo1, 6),
                "rate1oo2_per_yr": round(r_1oo2, 6),
                "rate2oo3Informational_per_yr": _round_sig(r_2oo3),
                "downtime1oo1_h_per_yr": round(r_1oo1 * SPURIOUS_RECOVERY_H, 6),
                "downtime1oo2_h_per_yr": round(r_1oo2 * SPURIOUS_RECOVERY_H, 6),
            }
        )

    downtime_1oo1_h = tot_1oo1_yr * SPURIOUS_RECOVERY_H
    downtime_1oo2_h = tot_1oo2_yr * SPURIOUS_RECOVERY_H
    avail_active_1oo1 = 1.0 - downtime_1oo1_h / annual_operating_hours
    avail_active_1oo2 = 1.0 - downtime_1oo2_h / annual_operating_hours
    avail_cal_1oo1 = 1.0 - downtime_1oo1_h / HOURS_PER_YEAR
    avail_cal_1oo2 = 1.0 - downtime_1oo2_h / HOURS_PER_YEAR
    lost_veh_1oo1 = downtime_1oo1_h * sustainable_vph
    lost_veh_1oo2 = downtime_1oo2_h * sustainable_vph

    spurious_block = {
        "spuriousRecoveryTime_h": SPURIOUS_RECOVERY_H,
        "glitchMeanDuration_ms": GLITCH_MEAN_DURATION_MS,
        "debounceWindow_ms": debounce_005_ms,
        "transientGlitchPassFraction": _round_sig(glitch_pass_fraction),
        "transientGlitchRejected_pct": round((1.0 - glitch_pass_fraction) * 100.0, 4),
        "twoOoThreeFormula": "lambda_S_2oo3 = 6 * lambda_S^2 * MTTR_spur_yr (informational only; hardware is 1oo2)",
        "annualOperatingHoursBasis": operating_hours_basis,
        "annualOperatingHours_h": round(annual_operating_hours, 2),
        "calendarHours_h": HOURS_PER_YEAR,
        "sustainableThroughput_veh_per_hr": sustainable_vph,
        "auxiliaryFanTachSpurious_per_yr": FAN_TACH_SPURIOUS_PER_YR,
        "perSafetyFunction": spurious_per_sf,
        "garageTotal": {
            "spuriousTrips1oo1_per_yr": round(tot_1oo1_yr, 6),
            "spuriousTrips1oo2_per_yr": round(tot_1oo2_yr, 6),
            "spuriousTrips2oo3Informational_per_yr": _round_sig(tot_2oo3_yr),
            "ratio1oo2To1oo1": round(tot_1oo2_yr / tot_1oo1_yr, 6),
            "downtime1oo1_h_per_yr": round(downtime_1oo1_h, 6),
            "downtime1oo2_h_per_yr": round(downtime_1oo2_h, 6),
            "availabilityActiveCycle1oo1": round(avail_active_1oo1, 6),
            "availabilityActiveCycle1oo2": round(avail_active_1oo2, 6),
            "availabilityCalendar8760h1oo1": round(avail_cal_1oo1, 8),
            "availabilityCalendar8760h1oo2": round(avail_cal_1oo2, 8),
            "lostRetrievals1oo1_veh_per_yr": round(lost_veh_1oo1, 3),
            "lostRetrievals1oo2_veh_per_yr": round(lost_veh_1oo2, 3),
        },
    }

    # ------------------------------------------------------------------
    # Pillar 4 — Proof-test intervals & B10d wear-out
    # ------------------------------------------------------------------
    proof_rows: list[dict[str, Any]] = []
    proof_gap_count = 0
    for spec in _SAFETY_FUNCTION_SPECS:
        sf_id = spec["sfId"]
        ps = sf_channel_params[sf_id]
        max_t1_h = _bisect_max_t1_for_d_band(
            ps["lam_dd_h"],
            ps["lam_du_h"],
            beta_base,
            mu_h,
            ps["extra_pfh"],
        )
        svc_id = spec["svcCoverageId"]
        if svc_id is None:
            svc_days = None
            svc_h = None
            status_flag = "PROOF_TEST_GAP"
            proof_gap_count += 1
        else:
            svc_days = svc_days_live[svc_id]
            svc_h = float(svc_days) * 24.0
            status_flag = "INTERVAL_SUFFICIENT" if svc_h <= max_t1_h else "PROOF_TEST_GAP"
            if status_flag == "PROOF_TEST_GAP":
                proof_gap_count += 1
        proof_rows.append(
            {
                "sfId": sf_id,
                "maxT1ForDBandOrBetter_h": max_t1_h,
                "maxT1ForDBandOrBetter_days": round(max_t1_h / 24.0, 1),
                "assignedSvcId": svc_id,
                "assignedSvcInterval_days": svc_days,
                "assignedSvcInterval_h": svc_h,
                "coverageStatus": status_flag,
            }
        )

    usage_profiles = (
        ("low_8_cycles_per_day", 8.0),
        ("baseline_20_cycles_per_day", 20.0),
        ("valet_60_cycles_per_day", 60.0),
    )
    wear_devices: tuple[tuple[str, str, float, str, float | None], ...] = (
        ("DEV-SAFETY-RELAY", "Positively-guided safety relay (AN-MPG-005A)", float(electrical_model.safety_relay_b10d_cycles), "system_cycles", None),
        ("DEV-CONTACTOR-KM", "Redundant power contactor KM1/KM2 (AN-MPG-005A)", float(electrical_model.contactor_b10d_cycles), "system_cycles", None),
        ("DEV-LIMIT-NC", "Positive-opening NC limit switch (synthetic)", 1.0e7, "system_cycles", None),
        ("DEV-SLACK-SW", "Spring-idler slack-chain NC switch (synthetic)", 1.0e6, "system_cycles", None),
        ("DEV-ESTOP-PB", "Dual-channel E-stop pushbutton (synthetic, 52/yr)", 1.0e5, "fixed_low_demand", 52.0),
        ("DEV-BUMPER-SW", "Rear-bumper impact switch (synthetic, 12/yr)", 1.0e6, "fixed_low_demand", 12.0),
    )
    b10d_rows: list[dict[str, Any]] = []
    wear_out_under_20yr_valet_ids: list[str] = []
    for dev_id, label, b10d, mode, fixed_ops in wear_devices:
        profile_out: list[dict[str, Any]] = []
        valet_under_20 = False
        for prof_id, cpd in usage_profiles:
            nop_dev = (cpd * 2.0 * 365.0) if mode == "system_cycles" else float(fixed_ops)
            t10d_yr = b10d / nop_dev
            rec_yr = min(t10d_yr, MISSION_TIME_YR)
            under_20 = t10d_yr < MISSION_TIME_YR
            if prof_id == "valet_60_cycles_per_day" and under_20:
                valet_under_20 = True
            profile_out.append(
                {
                    "profileId": prof_id,
                    "cyclesPerDay": cpd,
                    "deviceAnnualOps": round(nop_dev, 1),
                    "t10d_yr": round(t10d_yr, 2),
                    "recommendedReplacement_yr": round(rec_yr, 2),
                    "underMission20Yr": under_20,
                }
            )
        if valet_under_20:
            wear_out_under_20yr_valet_ids.append(dev_id)
        b10d_rows.append(
            {
                "deviceId": dev_id,
                "label": label,
                "b10dCycles": int(b10d),
                "demandMode": mode,
                "profiles": profile_out,
                "wearOutUnder20YrInValet60": valet_under_20,
            }
        )

    # Summary headline metrics
    worst_1oo1 = max(sf_rows, key=lambda r: (_BAND_ORDER[r["indicativeBand1oo1"]], r["pfh1oo1_per_h"]))
    worst_1oo2 = max(sf_rows, key=lambda r: (_BAND_ORDER[r["indicativeBand1oo2"]], r["pfh1oo2_per_h"]))

    summary = {
        "allUpstreamSyncMatched": all(c["matched"] for c in sync_checks),
        "upstreamParametersVerified": len(sync_checks),
        "ctmcPureDu1oo1MaxAbsError": ctmc_parity["pureDu1oo1MaxAbsError"],
        "ctmcIndependent1oo2MaxAbsError": ctmc_parity["independent1oo2PureDuMaxAbsError"],
        "safetyFunctionsEvaluated": len(sf_rows),
        "worst1oo1SfId": worst_1oo1["sfId"],
        "worst1oo1Pfh_per_h": worst_1oo1["pfh1oo1_per_h"],
        "worst1oo1IndicativeBand": worst_1oo1["indicativeBand1oo1"],
        "worst1oo2SfId": worst_1oo2["sfId"],
        "worst1oo2Pfh_per_h": worst_1oo2["pfh1oo2_per_h"],
        "worst1oo2IndicativeBand": worst_1oo2["indicativeBand1oo2"],
        "singleContactBomGroupsCount": single_contact_groups,
        "dualChannelBomGroupsCount": dual_channel_groups,
        "garageSpuriousTrips1oo1_per_yr": spurious_block["garageTotal"]["spuriousTrips1oo1_per_yr"],
        "garageSpuriousTrips1oo2_per_yr": spurious_block["garageTotal"]["spuriousTrips1oo2_per_yr"],
        "spuriousRatio1oo2To1oo1": spurious_block["garageTotal"]["ratio1oo2To1oo1"],
        "availabilityActiveCycle1oo2": spurious_block["garageTotal"]["availabilityActiveCycle1oo2"],
        "availabilityCalendar8760h1oo2": spurious_block["garageTotal"]["availabilityCalendar8760h1oo2"],
        "proofTestGapCount": proof_gap_count,
        "wearOutUnder20YrValet60Count": len(wear_out_under_20yr_valet_ids),
        "wearOutUnder20YrValet60DeviceIds": wear_out_under_20yr_valet_ids,
    }

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_INTERLOCK_RELIABILITY_SCHEMA,
        "schemaVersion": MPG_INTERLOCK_RELIABILITY_SCHEMA_VERSION,
        "platform": "OCE-MPG-01",
        "analysisId": "AN-MPG-019A",
        "analysisType": "MPG_INTERLOCK_V2_RELIABILITY_PFH_SPURIOUS_TRIP_AND_PROOF_TEST",
        "status": "SIMULATED_UNREVIEWED",
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "safetyRated": False,
        "certificationStatus": "NOT_CERTIFIED_PL_SIL_TBD",
        "reliabilityDataStatus": "TBD",
        "bandLabelNotice": _BAND_LABEL_NOTICE,
        "unitSystem": "SI",
        "mechanicsInputSha256": str(mech_res["inputSha256"]),
        "electricalInputSha256": str(elec_res["electricalInputSha256"]),
        "traceIds": list(MPG_INTERLOCK_RELIABILITY_TRACE_IDS),
        "syntheticNotice": (
            "SIMULATION-ONLY, NON-SAFETY-RATED RELIABILITY SCREEN (NOT_CERTIFIED_PL_SIL_TBD / "
            "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM). All device failure rates, B10d values for new "
            "sensors, spurious-trip rates, and MTTRs are synthetic order-of-magnitude assumptions "
            "(reliabilityDataStatus=TBD) not sourced from a manufacturer datasheet or certified DB."
        ),
        "summary": summary,
        "upstreamSync": {
            "allMatched": all(c["matched"] for c in sync_checks),
            "checks": sync_checks,
        },
        "assumptions": {
            "reliabilityDataStatus": "TBD",
            "hoursPerYear": HOURS_PER_YEAR,
            "missionTime_yr": MISSION_TIME_YR,
            "mttrDetectedFailure_h": MTTR_DD_H,
            "spuriousTripRecovery_h": SPURIOUS_RECOVERY_H,
            "glitchMeanDuration_ms": GLITCH_MEAN_DURATION_MS,
            "betaMappingRule": "CCF score >= 65 -> beta=0.02, else beta=0.10",
            "betaBaseUsed": beta_base,
            "relayB10dCycles": int(electrical_model.safety_relay_b10d_cycles),
            "contactorB10dCycles": int(electrical_model.contactor_b10d_cycles),
            "devices": list(_DEVICE_ASSUMPTIONS.values()),
        },
        "ctmcParity": ctmc_parity,
        "safetyFunctions": sf_rows,
        "sweeps": {
            "betaSweep": beta_sweep,
            "dcSweep": dc_sweep,
            "proofTestIntervalSweep": t1_sweep,
        },
        "bomChannelReconciliation": {
            "bomModified": False,
            "singleContactGroupsCount": single_contact_groups,
            "dualChannelGroupsCount": dual_channel_groups,
            "sensorGroups": group_reconciliation,
            "v2FaultChannels": v2_flag_reconciliation,
        },
        "spuriousTripAvailability": spurious_block,
        "proofTestIntervals": {
            "targetBandCeiling": "d_band_or_better (PFH < 1.0e-6 /h)",
            "searchRange_h": [24.0, 87600.0],
            "proofTestGapCount": proof_gap_count,
            "safetyFunctions": proof_rows,
        },
        "b10dWearOut": {
            "missionTime_yr": MISSION_TIME_YR,
            "formula": "T10d = B10d / nop_device; recommended_replacement_yr = min(T10d, 20.0)",
            "wearOutUnder20YrValet60Count": len(wear_out_under_20yr_valet_ids),
            "wearOutUnder20YrValet60DeviceIds": wear_out_under_20yr_valet_ids,
            "devices": b10d_rows,
        },
        "drawingFiles": [MPG_INTERLOCK_RELIABILITY_DRAWING_FILE],
        "exclusions": [
            "No formal ISO 13849-1 Performance Level (PL) or IEC 61508/62061 SIL certification claim.",
            "No vendor-specific datasheet B10d, FMEDA, or OREDA/SN 29500 failure-rate database lookup.",
            "No hardware BOM, hazard register, or maintenance schedule modification in this wave.",
            "No common-cause software systematic capability (SC) or microcontroller FMEDA modeling.",
            "No physical accelerated life testing or field reliability evidence.",
        ],
        "limitations": [
            "Proof tests are modeled as perfect renewal at interval T1 (imperfect proof-test coverage PTC < 100% is not modeled).",
            "Constant failure rates (exponential CTMC) do not capture wear-out hazard escalation beyond T10d.",
            "Spurious-trip rates and 0.25 h manual walk-and-reset duration are synthetic screening placeholders.",
            "Single-input-device-per-channel series model represents one active bay path rather than all 12 multi-bay switches simultaneously.",
            "All indicative PFH bands remain NOT_ASSESSED / UNREVIEWED / TBD pending component selection and qualified functional-safety review.",
        ],
    }


def mpg_interlock_reliability_result_json(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, ensure_ascii=True) + "\n"


def render_mpg_interlock_reliability_drawing(
    result: dict[str, Any],
    *,
    standalone: bool = True,
) -> str:
    """Render pure-ASCII CSP-safe 3-panel SVG DWG-MPG-19 (Explorer-whitelisted primitives only)."""
    w, h = 1120, 680
    lines: list[str] = []
    if standalone:
        lines.append(_SVG_HEADER)
        lines.append(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="monospace">\n'
        )
    else:
        lines.append(f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n')

    lines.append(
        "  <title>DWG-MPG-19 OCE-MPG-01 Interlock v2 CTMC Reliability, Spurious-Trip Availability &amp; Proof-Test Screen</title>\n"
    )
    lines.append(f'  <rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff" stroke="#0f172a" stroke-width="2"/>\n')

    # Header banner
    sm = result["summary"]
    lines.append('  <rect x="12" y="12" width="1096" height="52" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>\n')
    lines.append(
        '  <text x="24" y="34" font-size="14" font-weight="bold" fill="#0f172a">'
        "DWG-MPG-19: OCE-MPG-01 Interlock v2 CTMC PFH, Spurious-Trip Availability &amp; Proof-Test Screen (AN-MPG-019A)"
        "</text>\n"
    )
    lines.append(
        '  <text x="24" y="54" font-size="10" fill="#991b1b">'
        f"SIMULATED_UNREVIEWED | NOT_CERTIFIED_PL_SIL_TBD | INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM | "
        f"Parity err &lt;= {max(sm['ctmcPureDu1oo1MaxAbsError'], sm['ctmcIndependent1oo2MaxAbsError']):.1e} | "
        f"Sync {sm['upstreamParametersVerified']}/{sm['upstreamParametersVerified']}"
        "</text>\n"
    )

    # Panel 1 (Top-left): Log PFH bars per SF (1oo1 vs 1oo2) with indicative band lines
    p1x, p1y, p1w, p1h = 16, 76, 540, 290
    lines.append(f'  <rect x="{p1x}" y="{p1y}" width="{p1w}" height="{p1h}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>\n')
    lines.append(
        f'  <text x="{p1x + 12}" y="{p1y + 20}" font-size="11" font-weight="bold" fill="#0f172a">'
        "Panel 1: Log10 PFH (/h) per Safety Function - 1oo1 vs 1oo2 (Indicative Bands Only)</text>\n"
    )
    chart_x0, chart_x1 = p1x + 56, p1x + p1w - 18
    chart_y0, chart_y1 = p1y + 38, p1y + p1h - 46
    log_min, log_max = -11.0, -5.0

    def _y_log(pfh: float) -> float:
        lv = max(log_min, min(log_max, math.log10(max(pfh, 1.0e-12))))
        frac = (lv - log_min) / (log_max - log_min)
        return chart_y1 - frac * (chart_y1 - chart_y0)

    for exp_v, band_txt, col in (
        (-6.0, "1e-6 (d/c)", "#dc2626"),
        (-7.0, "1e-7 (e/d)", "#d97706"),
        (-8.0, "1e-8 (below e)", "#0f766e"),
        (-10.0, "1e-10", "#94a3b8"),
    ):
        yy = _y_log(10.0 ** exp_v)
        lines.append(
            f'  <line x1="{chart_x0}" y1="{yy:.1f}" x2="{chart_x1}" y2="{yy:.1f}" stroke="{col}" stroke-width="1" stroke-dasharray="4,3"/>\n'
        )
        lines.append(
            f'  <text x="{chart_x0 - 4}" y="{yy + 3:.1f}" font-size="8" fill="{col}" text-anchor="end">{band_txt}</text>\n'
        )
    lines.append(f'  <line x1="{chart_x0}" y1="{chart_y0}" x2="{chart_x0}" y2="{chart_y1}" stroke="#334155" stroke-width="1"/>\n')
    lines.append(f'  <line x1="{chart_x0}" y1="{chart_y1}" x2="{chart_x1}" y2="{chart_y1}" stroke="#334155" stroke-width="1"/>\n')

    sfs = result["safetyFunctions"]
    slot_w = (chart_x1 - chart_x0) / float(len(sfs))
    for idx, sf in enumerate(sfs):
        gx = chart_x0 + idx * slot_w + 8
        bw = max(10.0, (slot_w - 20.0) / 2.0)
        y1 = _y_log(sf["pfh1oo1_per_h"])
        y2 = _y_log(sf["pfh1oo2_per_h"])
        lines.append(
            f'  <rect x="{gx:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{max(2.0, chart_y1 - y1):.1f}" fill="#f97316"/>\n'
        )
        lines.append(
            f'  <rect x="{gx + bw + 3:.1f}" y="{y2:.1f}" width="{bw:.1f}" height="{max(2.0, chart_y1 - y2):.1f}" fill="#0284c7"/>\n'
        )
        lines.append(
            f'  <text x="{gx + bw:.1f}" y="{chart_y1 + 13}" font-size="9" fill="#0f172a" text-anchor="middle">{_xml_escape(sf["sfId"])}</text>\n'
        )
    lines.append(f'  <rect x="{chart_x0}" y="{p1y + p1h - 20}" width="10" height="10" fill="#f97316"/>\n')
    lines.append(f'  <text x="{chart_x0 + 14}" y="{p1y + p1h - 11}" font-size="9" fill="#0f172a">1oo1 PFH</text>\n')
    lines.append(f'  <rect x="{chart_x0 + 88}" y="{p1y + p1h - 20}" width="10" height="10" fill="#0284c7"/>\n')
    lines.append(f'  <text x="{chart_x0 + 102}" y="{p1y + p1h - 11}" font-size="9" fill="#0f172a">1oo2 PFH (beta=0.02)</text>\n')

    # Panel 2 (Top-right): Spurious Trips/yr & Availability (1oo1 vs 1oo2) + BOM Reconciliation
    p2x, p2y, p2w, p2h = 568, 76, 536, 290
    lines.append(f'  <rect x="{p2x}" y="{p2y}" width="{p2w}" height="{p2h}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>\n')
    lines.append(
        f'  <text x="{p2x + 12}" y="{p2y + 20}" font-size="11" font-weight="bold" fill="#0f172a">'
        "Panel 2: Spurious Trips (/yr), Availability &amp; Dual-Channel BOM Audit</text>\n"
    )
    sp = result["spuriousTripAvailability"]
    gt = sp["garageTotal"]
    bar_x = p2x + 136
    bar_max_w = 240.0
    max_trip = max(gt["spuriousTrips1oo2_per_yr"], 0.1)
    for row_i, (lbl, val, avail_a, col) in enumerate(
        (
            ("1oo1 Total", gt["spuriousTrips1oo1_per_yr"], gt["availabilityActiveCycle1oo1"], "#0f766e"),
            ("1oo2 OR Total", gt["spuriousTrips1oo2_per_yr"], gt["availabilityActiveCycle1oo2"], "#b45309"),
        )
    ):
        ry = p2y + 42 + row_i * 34
        bw = bar_max_w * (val / max_trip)
        lines.append(f'  <text x="{p2x + 14}" y="{ry + 14}" font-size="10" fill="#0f172a">{lbl}</text>\n')
        lines.append(f'  <rect x="{bar_x}" y="{ry}" width="{bw:.1f}" height="20" fill="{col}"/>\n')
        lines.append(
            f'  <text x="{bar_x + bw + 8:.1f}" y="{ry + 14}" font-size="9" fill="#0f172a">'
            f"{val:.2f}/yr | A={avail_a * 100.0:.3f}%</text>\n"
        )

    lines.append(
        f'  <text x="{p2x + 14}" y="{p2y + 122}" font-size="9" fill="#334155">'
        f"Ratio 1oo2/1oo1 = {gt['ratio1oo2To1oo1']:.2f}x | 20 ms debounce rejects {sp['transientGlitchRejected_pct']:.2f}% of 5 ms glitches"
        "</text>\n"
    )
    lines.append(
        f'  <text x="{p2x + 14}" y="{p2y + 138}" font-size="9" fill="#334155">'
        f"Lost throughput (10 veh/h): 1oo1={gt['lostRetrievals1oo1_veh_per_yr']:.2f} vs 1oo2={gt['lostRetrievals1oo2_veh_per_yr']:.2f} veh/yr | Fan tach: +{sp['auxiliaryFanTachSpurious_per_yr']:.2f}/yr"
        "</text>\n"
    )
    lines.append(
        f'  <line x1="{p2x + 12}" y1="{p2y + 150}" x2="{p2x + p2w - 12}" y2="{p2y + 150}" stroke="#cbd5e1" stroke-width="1"/>\n'
    )
    lines.append(
        f'  <text x="{p2x + 14}" y="{p2y + 168}" font-size="10" font-weight="bold" fill="#0f172a">'
        "BOM Channel Audit (BOM unchanged; remedy TBD):</text>\n"
    )
    for g_idx, gr in enumerate(result["bomChannelReconciliation"]["sensorGroups"]):
        gy = p2y + 186 + g_idx * 16
        g_col = "#0f766e" if gr["hardwareChannelStatus"] == "DUAL_CHANNEL_HARDWARE" else "#b91c1c"
        lines.append(
            f'  <text x="{p2x + 16}" y="{gy}" font-size="9" fill="{g_col}">'
            f"{_xml_escape(gr['groupId'])} ({_xml_escape(gr['linkedSfId'])}): {_xml_escape(gr['hardwareChannelStatus'])} "
            f"[{_xml_escape(gr['statusQuoIndicativeBand'])} -&gt; {_xml_escape(gr['remedied1oo2IndicativeBand'])}]</text>\n"
        )

    # Panel 3 (Bottom full-width): PFH vs T1 curves + SVC markers + B10d T10d table
    p3x, p3y, p3w, p3h = 16, 378, 1088, 286
    lines.append(f'  <rect x="{p3x}" y="{p3y}" width="{p3w}" height="{p3h}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>\n')
    lines.append(
        f'  <text x="{p3x + 12}" y="{p3y + 20}" font-size="11" font-weight="bold" fill="#0f172a">'
        "Panel 3: 1oo2 PFH vs Proof-Test Interval T1 (SVC-MPG-001/011/014 Markers) &amp; B10d T10d Wear-Out</text>\n"
    )
    cx0, cx1 = p3x + 62, p3x + 480
    cy0, cy1 = p3y + 42, p3y + p3h - 40
    t_log_min, t_log_max = math.log10(24.0), math.log10(8760.0)
    p3_log_min, p3_log_max = -10.5, -7.0

    def _x_t1(th: float) -> float:
        lv = max(t_log_min, min(t_log_max, math.log10(max(th, 1.0))))
        return cx0 + ((lv - t_log_min) / (t_log_max - t_log_min)) * (cx1 - cx0)

    def _y_p3(pfh: float) -> float:
        lv = max(p3_log_min, min(p3_log_max, math.log10(max(pfh, 1.0e-12))))
        return cy1 - ((lv - p3_log_min) / (p3_log_max - p3_log_min)) * (cy1 - cy0)

    lines.append(f'  <line x1="{cx0}" y1="{cy0}" x2="{cx0}" y2="{cy1}" stroke="#334155" stroke-width="1"/>\n')
    lines.append(f'  <line x1="{cx0}" y1="{cy1}" x2="{cx1}" y2="{cy1}" stroke="#334155" stroke-width="1"/>\n')
    for th_m, lbl_m in ((24.0, "SVC-001 (1d)"), (2160.0, "SVC-011 (90d)"), (8760.0, "SVC-014 (365d)")):
        xx = _x_t1(th_m)
        lines.append(f'  <line x1="{xx:.1f}" y1="{cy0}" x2="{xx:.1f}" y2="{cy1}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="3,3"/>\n')
        lines.append(f'  <text x="{xx:.1f}" y="{cy1 + 14}" font-size="8" fill="#334155" text-anchor="middle">{lbl_m}</text>\n')
    for exp_v in (-10.0, -9.0, -8.0, -7.0):
        yy = _y_p3(10.0 ** exp_v)
        lines.append(f'  <text x="{cx0 - 5}" y="{yy + 3:.1f}" font-size="8" fill="#334155" text-anchor="end">1e{int(exp_v)}</text>\n')

    curve_colors = {"SF-01": "#0284c7", "SF-04": "#dc2626", "SF-07": "#7c3aed"}
    for idx_c, series in enumerate(result["sweeps"]["proofTestIntervalSweep"]):
        sid_c = series["sfId"]
        col_c = curve_colors.get(sid_c, "#0f172a")
        pts = " ".join(f"{_x_t1(pt['proofTestInterval_h']):.1f},{_y_p3(pt['pfh1oo2_per_h']):.1f}" for pt in series["points"])
        lines.append(f'  <polyline points="{pts}" fill="none" stroke="{col_c}" stroke-width="2"/>\n')
        for pt in series["points"]:
            lines.append(
                f'  <circle cx="{_x_t1(pt["proofTestInterval_h"]):.1f}" cy="{_y_p3(pt["pfh1oo2_per_h"]):.1f}" r="3.5" fill="{col_c}"/>\n'
            )
        lx = cx0 + idx_c * 90
        lines.append(f'  <line x1="{lx}" y1="{p3y + p3h - 14}" x2="{lx + 16}" y2="{p3y + p3h - 14}" stroke="{col_c}" stroke-width="2"/>\n')
        lines.append(f'  <text x="{lx + 20}" y="{p3y + p3h - 11}" font-size="9" fill="#0f172a">{sid_c}</text>\n')

    # Right half of Panel 3: B10d T10d wear-out & proof-test gap table
    tx = p3x + 510
    lines.append(
        f'  <text x="{tx}" y="{p3y + 44}" font-size="10" font-weight="bold" fill="#0f172a">'
        "B10d Wear-Out T10d (yr) across 8 / 20 / 60 cycles/day (Mission=20 yr):</text>\n"
    )
    lines.append(
        f'  <text x="{tx}" y="{p3y + 62}" font-size="9" font-weight="bold" fill="#334155">'
        "Device               B10d      8/d      20/d     60/d     Rec(60/d)</text>\n"
    )
    for d_idx, dev_row in enumerate(result["b10dWearOut"]["devices"]):
        dy = p3y + 80 + d_idx * 18
        p8, p20, p60 = dev_row["profiles"]
        d_col = "#b91c1c" if dev_row["wearOutUnder20YrInValet60"] else "#0f172a"
        row_txt = (
            f"{dev_row['deviceId']:<18} {dev_row['b10dCycles']:>9} "
            f"{p8['t10d_yr']:>7.1f}  {p20['t10d_yr']:>7.1f}  {p60['t10d_yr']:>7.1f}  "
            f"{p60['recommendedReplacement_yr']:>6.1f} yr"
        )
        lines.append(f'  <text x="{tx}" y="{dy}" font-size="9" fill="{d_col}">{_xml_escape(row_txt)}</text>\n')

    gap_y = p3y + 204
    lines.append(f'  <line x1="{tx}" y1="{gap_y - 12}" x2="{p3x + p3w - 16}" y2="{gap_y - 12}" stroke="#cbd5e1" stroke-width="1"/>\n')
    gap_sfs = [p["sfId"] for p in result["proofTestIntervals"]["safetyFunctions"] if p["coverageStatus"] == "PROOF_TEST_GAP"]
    gap_txt = ", ".join(gap_sfs) if gap_sfs else "none"
    lines.append(
        f'  <text x="{tx}" y="{gap_y + 4}" font-size="9" font-weight="bold" fill="#b91c1c">'
        f"Proof-test schedule gaps ({len(gap_sfs)}): {_xml_escape(gap_txt)} (no SVC entry yet; schedule TBD)</text>\n"
    )
    lines.append(
        f'  <text x="{tx}" y="{gap_y + 24}" font-size="9" fill="#334155">'
        f"Worst 1oo1: {_xml_escape(sm['worst1oo1SfId'])} ({sm['worst1oo1Pfh_per_h']:.2e}/h, {_xml_escape(sm['worst1oo1IndicativeBand'])}) | "
        f"Worst 1oo2: {_xml_escape(sm['worst1oo2SfId'])} ({sm['worst1oo2Pfh_per_h']:.2e}/h, {_xml_escape(sm['worst1oo2IndicativeBand'])})</text>\n"
    )
    lines.append(
        f'  <text x="{tx}" y="{gap_y + 44}" font-size="9" fill="#334155">'
        "CONCEPT ONLY: synthetic failure rates (TBD); zero PL/SIL certification or release authority.</text>\n"
    )
    lines.append("</svg>\n")
    svg = "".join(lines)
    if not svg.isascii():
        raise ConfigError("DWG-MPG-19 SVG output must be strictly pure ASCII")
    return svg


def write_mpg_interlock_reliability_outputs(
    result: dict[str, Any],
    out_dir: Path,
) -> tuple[Path, Path]:
    _check_safe_output_path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    res_path = out_dir / "result.json"
    svg_path = out_dir / MPG_INTERLOCK_RELIABILITY_DRAWING_FILE
    _check_safe_output_path(res_path)
    _check_safe_output_path(svg_path)
    res_path.write_text(mpg_interlock_reliability_result_json(result), encoding="ascii")
    svg_path.write_text(render_mpg_interlock_reliability_drawing(result, standalone=True), encoding="ascii")
    return res_path, svg_path


def export_mpg_interlock_reliability(
    mech_model: MpgMechanicsInput,
    electrical_model: MpgElectricalInput,
    out_dir: Path,
) -> dict[str, Any]:
    result = calculate_mpg_interlock_reliability(mech_model, electrical_model)
    write_mpg_interlock_reliability_outputs(result, out_dir)
    return result

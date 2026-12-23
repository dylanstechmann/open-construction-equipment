# SPDX-License-Identifier: Apache-2.0
"""Deterministic 2D modal/P-Delta dynamics, AISC 360 App. 3 structural fatigue & elastoplastic LC-MPG-007 impact screen for OCE-MPG-01 (AN-MPG-011A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Wheel-runnable using
examples/analysis/synthetic-mpg001.json plus synthetic-dining-rush.json and synthetic-tower-4l2b.json,
synchronized live with AN-MPG-001A, AN-MPG-006A, and AN-MPG-007A. Evaluates:
  1. 2D Modal Eigenvalues, ASCE 7-22 Spectral Seismic, HPU Motor Resonance & Second-Order P-Delta (K_G)
     (LC-MPG-001, LC-MPG-002, LC-MPG-008, DI-MPG-STR-001):
     - Exact Guyan lateral mass condensation and pure-stdlib symmetric Jacobi eigensolver across all 4
       AN-MPG-006A portal configurations (2L x 3B and 4L x 2B, unbraced sway vs. diagonally braced),
       verifying eigen-residuals < 1e-8 and 100.0% modal effective mass closure.
     - ASCE 7-22 elastic design spectrum (S_DS = 0.60 g, S_D1 = 0.30 g) SRSS base shear vs. AN-MPG-001A's
       static 0.25 g rigid screen, plus 50/60 Hz 4-pole HPU motor resonance proximity check (+/-20% band).
     - Exact consistent 2D beam-column geometric stiffness matrix (K_G) solving second-order P-Delta drift
       amplification (K_ff + K_G) u_2 = F_f and elastic sway buckling load factor lambda_cr.
  2. Structural Steel Weld, Bolt & Clevis Pin Cyclic S-N Fatigue (AISC 360-16 Appendix 3 Table A-3.1,
     DI-MPG-STR-001, SR-MPG-008, SR-MPG-009):
     - 20-year cyclic fatigue horizon (146,000 bay cycles / 438,000 shared 3-bay cycles) across 9 steel
       weld/bolt details (pallet stringer rib toe Cat. C, lifting lug & sheave clevis welds Cat. E,
       snug Cat. E vs. pretensioned Cat. D header 4x M20 bolts, and braced vs. unbraced 2L/4L column
       baseplate fillet welds Cat. E'), plus Modified Goodman 35 mm 4140 sheave-pin shaft check and
       two-block Palmgren-Miner shuttle hard-stop track weld screen.
  3. Nonlinear Elastoplastic LC-MPG-007 Drop-Latch Impact Dynamics & Conformal Hertzian Pin Contact
     (LC-MPG-007, SR-MPG-002, HZ-MPG-001):
     - Bilinear kinematic-hardening elastoplastic impact integrator (dt = 50 us, 5% structural damping)
       modeling the 25 x 40 mm 4140 pawl cantilever plastic bending hinge (Fp = 128.57 kN at 35 mm arm),
       rebound separation height, column shock DAF, and conformal Hertzian pin-in-hole contact pressure
       across nominal 2-pawl (15.0 mm), WC tolerance (19.7 mm), jammed 1-pawl (15.0 mm), and severe
       degraded 50.0 mm arrest regimes, cross-checked against AN-MPG-001A's closed-form elastic peak.
  4. Pure-ASCII, CSP-safe 3-panel engineering drawing:
     DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false, and dynamicsAndFatigueDesignStatus=TBD.
"""

from __future__ import annotations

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
from .mpg_frame import (
    _BRACE_OUTER_M,
    _BRACE_WALL_M,
    FrameElement,
    FrameNode,
    _hss_section_props,
    _local_stiffness_matrix,
    _matmul6,
    _solve_linear_system,
    _transform_matrix,
    _transpose6,
    calculate_mpg_frame,
)
from .mpg_lift_sync import calculate_mpg_lift_sync
from .mpg_mechanics import MpgMechanicsInput, calculate_mpg_mechanics
from .mpg_sim import MpgSimInput

MPG_DYNAMICS_FATIGUE_ANALYSIS_ID = "AN-MPG-011A"
MPG_DYNAMICS_FATIGUE_ANALYSIS_TYPE = "MPG_MODAL_PDELTA_STRUCTURAL_FATIGUE_AND_ELASTOPLASTIC_IMPACT_SCREEN"
MPG_DYNAMICS_FATIGUE_SCHEMA = "open-construction-equipment/mpg-dynamics-fatigue-result/1"
MPG_DYNAMICS_FATIGUE_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_DYNAMICS_FATIGUE_DRAWING_FILE = "DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg"
MPG_DYNAMICS_FATIGUE_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"

_SVG_HEADER = '<?xml version="1.0" encoding="ASCII"?>\n'
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR STRUCTURAL, SEISMIC, OR FATIGUE RELEASE"

# ASCE 7-22 synthetic moderate-high seismic design spectrum parameters (Site Class D screening)
ASCE7_SDS_G = 0.60
ASCE7_SD1_G = 0.30
ASCE7_T0_S = 0.2 * (ASCE7_SD1_G / ASCE7_SDS_G)  # 0.10 s
ASCE7_TS_S = ASCE7_SD1_G / ASCE7_SDS_G  # 0.50 s
ASCE7_R_ORDINARY_STEEL = 3.0

# 10 kW 4-pole HPU motor forcing frequencies (loaded induction slip ~2%)
HPU_50HZ_4POLE_HZ = 24.5
HPU_60HZ_4POLE_HZ = 29.5
RESONANCE_EXCLUSION_FRAC = 0.20

# AISC 360-16 Appendix 3 Table A-3.1 constants: (Cf, F_TH [MPa])
# SI equation: F_SR = max((329 * Cf / N)^(1/3), F_TH) [MPa]
AISC_FATIGUE_CATEGORIES: dict[str, tuple[float, float]] = {
    "C": (44.0e8, 69.0),
    "D": (22.0e8, 48.0),
    "E": (11.0e8, 31.0),
    "E_PRIME": (3.9e8, 18.0),
}
DESIGN_HORIZON_YR = 20
SHUTTLE_ESTOP_EVENTS_20YR = 1000

# 4140 alloy pin Marin/Goodman parameters (35 mm sheave pin)
PIN_4140_SU_MPA = 655.0
PIN_4140_MARIN_KA = 0.80  # machined surface finish factor
PIN_4140_MARIN_KB = 0.85  # size factor for 35 mm diameter
PIN_CLEVIS_SPAN_M = 0.028

# LC-MPG-007 elastoplastic drop-latch impact & conformal Hertzian contact parameters
PAWL_WIDTH_M = 0.025
PAWL_DEPTH_M = 0.040
PAWL_LEVER_ARM_M = 0.035  # pallet bearing centroid distance from clevis support face
POST_YIELD_HARDENING_RATIO = 0.05
IMPACT_DAMPING_ZETA = 0.05
IMPACT_DT_S = 0.00005  # 50 us integration step
PAWL_PIN_D_M = 0.0300
PAWL_BORE_D_M = 0.0302
PAWL_TWIN_EAR_LEN_M = 0.024
STEEL_POISSON = 0.30

MPG_DYNAMICS_FATIGUE_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-ENV-H001",
    "DI-MPG-ENV-L001",
    "DI-MPG-PAY-001",
    "DI-MPG-HYD-P001",
    "DI-MPG-SAF-001",
    "DI-MPG-STR-001",
    "DI-MPG-HYD-002",
    "HZ-MPG-001",
    "HZ-MPG-004",
    "HZ-MPG-005",
    "HZ-MPG-008",
    "HZ-MPG-011",
    "IF-MPG-MEC-001",
    "IF-MPG-MEC-002",
    "IF-MPG-MEC-003",
    "LC-MPG-001",
    "LC-MPG-002",
    "LC-MPG-003",
    "LC-MPG-006",
    "LC-MPG-007",
    "LC-MPG-008",
    "SR-MPG-002",
    "SR-MPG-006",
    "SR-MPG-008",
    "SR-MPG-009",
)

MPG_DYNAMICS_FATIGUE_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored 2D modal eigenvalue/ASCE 7 seismic "
    "screen, consistent geometric-stiffness P-Delta/buckling analysis, AISC 360-16 Appendix 3 structural "
    "weld/bolt/pin cyclic S-N fatigue, and nonlinear elastoplastic LC-MPG-007 drop-latch impact ODE "
    "for OCE-MPG-01 (AN-MPG-011A); DI-MPG-STR-001, DI-MPG-HYD-002, LC-MPG-001..008, and all physical "
    "release gates remain TBD and unreleased."
)

MPG_DYNAMICS_FATIGUE_EXCLUSIONS = (
    "3D nonlinear time-history seismic FEA, soil-structure interaction, and site-specific USGS hazard spectra",
    "fracture mechanics crack-growth modeling (Paris law), weld residual-stress measurement, and physical NDT/S-N testing",
    "3D explicit finite-element plastic-contact simulation and instrumented drop-tower arrest certification (LC-MPG-007)",
    "acoustic/structural modal hammer testing, rubber isolator supplier transfer functions, and PE structural sign-off",
    "fabrication release, building permitting, functional-safety certification, and commercial distribution",
)

MPG_DYNAMICS_FATIGUE_LIMITATIONS = (
    "Modal analysis condenses 2D Euler-Bernoulli plane-frame stiffness onto lumped lateral story masses (Guyan condensation), excluding out-of-plane torsion and semi-rigid bolted splice compliance.",
    "ASCE 7-22 spectrum uses synthetic Site Class D screening values (S_DS=0.60 g, S_D1=0.30 g) to test resonant amplification against AN-MPG-001A's 0.25 g rigid static screen; real sites require site-specific geotechnical spectra.",
    "AISC 360-16 Appendix 3 weld and bolt fatigue screens evaluate nominal elastic stress ranges without local hot-spot SCF FEA or weld-toe undercut defects.",
    "Elastoplastic LC-MPG-007 impact uses a 1-DOF bilinear kinematic-hardening lumped stop calibrated to the 25x40 mm 4140 pawl plastic cantilever hinge with 5% viscous damping and conformal Hertzian contact without 3D plastic wave propagation.",
)


def _r(value: float, digits: int = 4) -> float:
    val = round(float(value), digits)
    return 0.0 if val == 0.0 else val


# ---------------------------------------------------------------------------
# Pure-Stdlib Linear Algebra Primitives (Jacobi Eigen & Consistent K_G)
# ---------------------------------------------------------------------------

def symmetric_jacobi_eigh(
    mat: list[list[float]],
    *,
    tol: float = 1e-12,
    max_iter: int = 600,
) -> tuple[list[float], list[list[float]]]:
    """Compute all eigenvalues (ascending) and orthonormal eigenvectors of a real symmetric matrix."""
    n = len(mat)
    if n == 0 or any(len(row) != n for row in mat):
        raise ConfigError("symmetric_jacobi_eigh requires a non-empty square matrix")
    a = [row[:] for row in mat]
    v = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    if n == 1:
        return [a[0][0]], [[1.0]]

    for _ in range(max_iter):
        p, q, max_val = 0, 1, 0.0
        for i in range(n):
            row_i = a[i]
            for j in range(i + 1, n):
                val = abs(row_i[j])
                if val > max_val:
                    max_val = val
                    p, q = i, j
        if max_val < tol:
            break
        diff = a[q][q] - a[p][p]
        if abs(diff) < 1e-30:
            t = 1.0
        else:
            tau = diff / (2.0 * a[p][q])
            t = (1.0 if tau >= 0.0 else -1.0) / (abs(tau) + math.sqrt(1.0 + tau * tau))
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = t * c
        app, aqq, apq = a[p][p], a[q][q], a[p][q]
        a[p][p] = app - t * apq
        a[q][q] = aqq + t * apq
        a[p][q] = a[q][p] = 0.0
        for k in range(n):
            if k != p and k != q:
                akp, akq = a[k][p], a[k][q]
                a[k][p] = a[p][k] = c * akp - s * akq
                a[k][q] = a[q][k] = s * akp + c * akq
        for k in range(n):
            vkp, vkq = v[k][p], v[k][q]
            v[k][p] = c * vkp - s * vkq
            v[k][q] = s * vkp + c * vkq

    pairs = sorted(((a[i][i], [v[row][i] for row in range(n)]) for i in range(n)), key=lambda item: item[0])
    return [item[0] for item in pairs], [item[1] for item in pairs]


def _lu_factor(a_in: list[list[float]]) -> tuple[list[list[float]], list[int]]:
    """In-place Doolittle LU factorization with scaled partial pivoting (pure stdlib)."""
    n = len(a_in)
    lu = [row[:] for row in a_in]
    piv = list(range(n))
    scales = [max((abs(val) for val in row), default=0.0) for row in lu]
    if any(s == 0.0 for s in scales):
        raise ConfigError("singular matrix in LU factorization")
    for col in range(n):
        best_r = col
        best_ratio = -1.0
        for r in range(col, n):
            ratio = abs(lu[r][col]) / scales[r]
            if ratio > best_ratio:
                best_ratio = ratio
                best_r = r
        if best_ratio < 1e-15 or abs(lu[best_r][col]) < 1e-15:
            raise ConfigError(f"singular or ill-conditioned matrix at LU pivot {col}")
        if best_r != col:
            lu[col], lu[best_r] = lu[best_r], lu[col]
            piv[col], piv[best_r] = piv[best_r], piv[col]
            scales[col], scales[best_r] = scales[best_r], scales[col]
        pivot = lu[col][col]
        row_c = lu[col]
        for r in range(col + 1, n):
            factor = lu[r][col] / pivot
            lu[r][col] = factor
            if factor == 0.0:
                continue
            row_r = lu[r]
            for j in range(col + 1, n):
                row_r[j] -= factor * row_c[j]
    return lu, piv


def _lu_solve(lu: list[list[float]], piv: list[int], b_in: list[float]) -> list[float]:
    """Solve (LU) x = P b using pre-factored Doolittle LU."""
    n = len(b_in)
    y = [b_in[piv[i]] for i in range(n)]
    for i in range(n):
        row_i = lu[i]
        acc = y[i]
        for j in range(i):
            acc -= row_i[j] * y[j]
        y[i] = acc
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        row_i = lu[i]
        acc = y[i]
        for j in range(i + 1, n):
            acc -= row_i[j] * x[j]
        x[i] = acc / row_i[i]
    return x


def _local_geometric_stiffness_matrix(p_comp_n: float, length_m: float) -> list[list[float]]:
    """Return consistent 6x6 2D beam-column geometric stiffness K_G (compression P > 0 softens lateral stiffness)."""
    c = -p_comp_n / (30.0 * length_m)
    l = length_m
    l2 = l * l
    kg = [[0.0] * 6 for _ in range(6)]
    kg[1][1] = 36.0 * c
    kg[1][2] = 3.0 * l * c
    kg[1][4] = -36.0 * c
    kg[1][5] = 3.0 * l * c
    kg[2][1] = 3.0 * l * c
    kg[2][2] = 4.0 * l2 * c
    kg[2][4] = -3.0 * l * c
    kg[2][5] = -l2 * c
    kg[4][1] = -36.0 * c
    kg[4][2] = -3.0 * l * c
    kg[4][4] = 36.0 * c
    kg[4][5] = -3.0 * l * c
    kg[5][1] = 3.0 * l * c
    kg[5][2] = -l2 * c
    kg[5][4] = -3.0 * l * c
    kg[5][5] = 4.0 * l2 * c
    return kg


def asce7_elastic_sa_g(period_s: float) -> float:
    """Evaluate synthetic ASCE 7-22 elastic design spectral acceleration S_a(T) [g]."""
    if period_s < 0.0 or not math.isfinite(period_s):
        raise ConfigError(f"invalid vibration period for ASCE 7 spectrum: {period_s}")
    if period_s < ASCE7_T0_S:
        return ASCE7_SDS_G * (0.4 + 0.6 * (period_s / ASCE7_T0_S))
    if period_s <= ASCE7_TS_S:
        return ASCE7_SDS_G
    return ASCE7_SD1_G / period_s


# ---------------------------------------------------------------------------
# Pillar 1: 2D Modal Eigenvalues, ASCE 7 Spectrum, HPU Resonance & P-Delta
# ---------------------------------------------------------------------------

def _evaluate_modal_and_pdelta_case(
    *,
    case_id: str,
    label: str,
    bracing_mode: str,
    levels: int,
    bays: int,
    bay_pitch_m: float,
    tier_elevations_m: tuple[float, ...],
    col_b_m: float,
    col_t_m: float,
    mech: MpgMechanicsInput,
) -> dict[str, Any]:
    """Assemble exact 2D frame K, M, K_G and compute modal eigenvalues, ASCE 7 spectrum, and P-Delta/lambda_cr."""
    braced = bracing_mode == "diagonally_braced"
    g = STANDARD_GRAVITY_MPS2
    col_a, col_i, _, _ = _hss_section_props(col_b_m, col_t_m)
    brc_a, brc_i, _, _ = _hss_section_props(_BRACE_OUTER_M, _BRACE_WALL_M)

    num_cols = bays + 1
    num_tiers = len(tier_elevations_m)
    nodes = [
        FrameNode(f"N_L{ti}_C{ci}", ci * bay_pitch_m, z_m)
        for ti, z_m in enumerate(tier_elevations_m)
        for ci in range(num_cols)
    ]
    nidx = {node.node_id: idx for idx, node in enumerate(nodes)}

    elems: list[FrameElement] = []
    for ti in range(num_tiers - 1):
        for ci in range(num_cols):
            elems.append(
                FrameElement(
                    f"COL_S{ti}_C{ci}",
                    f"N_L{ti}_C{ci}",
                    f"N_L{ti + 1}_C{ci}",
                    col_a,
                    col_i,
                    mech.steel_e_pa,
                    "frame",
                    "column",
                )
            )
    top_t = num_tiers - 1
    for bi in range(bays):
        elems.append(
            FrameElement(
                f"HDR_B{bi}",
                f"N_L{top_t}_C{bi}",
                f"N_L{top_t}_C{bi + 1}",
                col_a,
                col_i,
                mech.steel_e_pa,
                "frame",
                "beam",
            )
        )
    if braced:
        for ti in range(1, top_t):
            for bi in range(bays):
                elems.append(
                    FrameElement(
                        f"TIE_L{ti}_B{bi}",
                        f"N_L{ti}_C{bi}",
                        f"N_L{ti}_C{bi + 1}",
                        col_a,
                        col_i,
                        mech.steel_e_pa,
                        "frame",
                        "beam",
                    )
                )
        braced_bays = (0, bays - 1) if bays >= 3 else tuple(range(bays))
        for ti in range(num_tiers - 1):
            for bi in braced_bays:
                elems.append(
                    FrameElement(
                        f"BRC_S{ti}_B{bi}_A",
                        f"N_L{ti}_C{bi}",
                        f"N_L{ti + 1}_C{bi + 1}",
                        brc_a,
                        brc_i,
                        mech.steel_e_pa,
                        "truss",
                        "brace",
                    )
                )
                elems.append(
                    FrameElement(
                        f"BRC_S{ti}_B{bi}_B",
                        f"N_L{ti}_C{bi + 1}",
                        f"N_L{ti + 1}_C{bi}",
                        brc_a,
                        brc_i,
                        mech.steel_e_pa,
                        "truss",
                        "brace",
                    )
                )

    ndof = 3 * len(nodes)
    k_glob = [[0.0] * ndof for _ in range(ndof)]
    elem_geom: list[tuple[FrameElement, list[int], float, list[list[float]]]] = []
    for elem in elems:
        ni, nj = nodes[nidx[elem.node_i]], nodes[nidx[elem.node_j]]
        dx, dz = nj.x_m - ni.x_m, nj.z_m - ni.z_m
        length = math.hypot(dx, dz)
        t_mat = _transform_matrix(dx / length, dz / length)
        k_e = _matmul6(_transpose6(t_mat), _matmul6(_local_stiffness_matrix(elem, length), t_mat))
        i0, j0 = 3 * nidx[elem.node_i], 3 * nidx[elem.node_j]
        dm = [i0, i0 + 1, i0 + 2, j0, j0 + 1, j0 + 2]
        for rr in range(6):
            row_r = k_glob[dm[rr]]
            ker = k_e[rr]
            for cc in range(6):
                row_r[dm[cc]] += ker[cc]
        elem_geom.append((elem, dm, length, t_mat))

    fixed = {3 * nidx[f"N_L0_C{ci}"] + off for ci in range(num_cols) for off in (0, 1, 2)}
    free = [d for d in range(ndof) if d not in fixed]

    # Lumped horizontal inertial mass at each elevated tier (half garage per governing portal plane)
    stall_mass_plane = 0.5 * (mech.max_vehicle_mass_kg + mech.pallet_steel_mass_kg)
    nodal_m = [0.0] * ndof
    for ti in range(1, levels):
        for bi in range(bays):
            nodal_m[3 * nidx[f"N_L{ti}_C{bi}"]] += 0.5 * stall_mass_plane
            nodal_m[3 * nidx[f"N_L{ti}_C{bi + 1}"]] += 0.5 * stall_mass_plane
    for elem, _, length, _ in elem_geom:
        me = elem.area_m2 * length * mech.steel_density_kg_m3
        if not elem.node_i.startswith("N_L0_"):
            nodal_m[3 * nidx[elem.node_i]] += 0.5 * me
        if not elem.node_j.startswith("N_L0_"):
            nodal_m[3 * nidx[elem.node_j]] += 0.5 * me

    master = [d for d in free if nodal_m[d] > 0.0]
    slave = [d for d in free if nodal_m[d] == 0.0]
    n_m = len(master)
    n_s = len(slave)
    k_mm = [[k_glob[r][c] for c in master] for r in master]
    k_ms = [[k_glob[r][c] for c in slave] for r in master]
    k_ss = [[k_glob[r][c] for c in slave] for r in slave]

    # Exact Guyan static condensation: K_red = K_mm - K_ms * K_ss^-1 * K_ms^T (factor K_ss once!)
    lu_ss, piv_ss = _lu_factor(k_ss)
    x_cols = [_lu_solve(lu_ss, piv_ss, [k_ms[i][s] for s in range(n_s)]) for i in range(n_m)]
    k_red = [
        [k_mm[i][j] - sum(k_ms[i][s] * x_cols[j][s] for s in range(n_s)) for j in range(n_m)]
        for i in range(n_m)
    ]
    # Symmetrize floating-point rounding residuals
    for i in range(n_m):
        for j in range(i + 1, n_m):
            avg = 0.5 * (k_red[i][j] + k_red[j][i])
            k_red[i][j] = k_red[j][i] = avg

    inv_sqrt_m = [1.0 / math.sqrt(nodal_m[d]) for d in master]
    a_sym = [[k_red[i][j] * inv_sqrt_m[i] * inv_sqrt_m[j] for j in range(n_m)] for i in range(n_m)]
    evals, evecs = symmetric_jacobi_eigh(a_sym)

    # Verify normalized modal eigen-residuals & compute modal effective mass participation across ALL modes
    m_tot_kg = sum(nodal_m[d] for d in master)
    max_eig_res = 0.0
    total_eff_mass = 0.0
    srss_base_shear_sq_n2 = 0.0
    mode_metrics: list[tuple[float, float, float, float]] = []  # (f_hz, T_s, meff_pct, sa_g)
    for k_idx in range(n_m):
        omega_sq = max(1e-12, evals[k_idx])
        phi = [evecs[k_idx][i] * inv_sqrt_m[i] for i in range(n_m)]
        k_phi = [sum(k_red[i][j] * phi[j] for j in range(n_m)) for i in range(n_m)]
        m_phi = [nodal_m[master[i]] * phi[i] for i in range(n_m)]
        num_res = max(abs(k_phi[i] - omega_sq * m_phi[i]) for i in range(n_m))
        den_res = max(1e-12, omega_sq * max(abs(v) for v in m_phi))
        max_eig_res = max(max_eig_res, num_res / den_res)

        l_k = sum(nodal_m[master[i]] * phi[i] for i in range(n_m))
        m_k = sum(nodal_m[master[i]] * (phi[i] ** 2) for i in range(n_m))
        m_eff_k = (l_k * l_k) / m_k
        total_eff_mass += m_eff_k
        f_hz = math.sqrt(omega_sq) / (2.0 * math.pi)
        t_s = 1.0 / f_hz
        sa_g = asce7_elastic_sa_g(t_s)
        v_modal_n = m_eff_k * sa_g * g
        srss_base_shear_sq_n2 += v_modal_n * v_modal_n
        mode_metrics.append((f_hz, t_s, 100.0 * (m_eff_k / m_tot_kg), sa_g))

    f1_hz, t1_s, m1_pct, sa1_g = mode_metrics[0]
    f2_hz, t2_s, m2_pct, _ = mode_metrics[1]
    v_srss_kn = math.sqrt(srss_base_shear_sq_n2) / 1000.0
    v_r3_kn = v_srss_kn / ASCE7_R_ORDINARY_STEEL

    r50 = f1_hz / HPU_50HZ_4POLE_HZ
    r60 = f1_hz / HPU_60HZ_4POLE_HZ
    near_50 = abs(r50 - 1.0) <= RESONANCE_EXCLUSION_FRAC
    near_60 = abs(r60 - 1.0) <= RESONANCE_EXCLUSION_FRAC

    # Exact consistent geometric stiffness K_G from factored gravity column compression (factor K_ff once!)
    fz = [0.0] * ndof
    for d in master:
        fz[d + 1] -= nodal_m[d] * g * mech.eccentric_load_factor
    k_ff = [[k_glob[r][c] for c in free] for r in free]
    lu_ff, piv_ff = _lu_factor(k_ff)
    uf_g = _lu_solve(lu_ff, piv_ff, [fz[d] for d in free])
    ug = [0.0] * ndof
    for idx_f, d in enumerate(free):
        ug[d] = uf_g[idx_f]

    kg_glob = [[0.0] * ndof for _ in range(ndof)]
    for elem, dm, length, t_mat in elem_geom:
        if elem.role != "column":
            continue
        d_loc = [sum(t_mat[rr][cc] * ug[dm[cc]] for cc in range(6)) for rr in range(6)]
        p_comp_n = (elem.elastic_modulus_pa * elem.area_m2 / length) * (d_loc[0] - d_loc[3])
        kg_e = _matmul6(_transpose6(t_mat), _matmul6(_local_geometric_stiffness_matrix(p_comp_n, length), t_mat))
        for rr in range(6):
            row_r = kg_glob[dm[rr]]
            kger = kg_e[rr]
            for cc in range(6):
                row_r[dm[cc]] += kger[cc]

    # Compare 1st-order vs 2nd-order P-Delta drift under canonical 0.25 g lateral seismic force
    fx = [0.0] * ndof
    for d in master:
        fx[d] = mech.lateral_seismic_g * nodal_m[d] * g
    u1_f = _lu_solve(lu_ff, piv_ff, [fx[d] for d in free])
    k2_ff = [[k_glob[r][c] + kg_glob[r][c] for c in free] for r in free]
    u2_f = _solve_linear_system(k2_ff, [fx[d] for d in free])
    free_pos = {d: idx for idx, d in enumerate(free)}
    d1_mm = max(abs(u1_f[free_pos[d]]) for d in master) * 1000.0
    d2_mm = max(abs(u2_f[free_pos[d]]) for d in master) * 1000.0

    # Elastic sway buckling load factor lambda_cr via power iteration using pre-factored LU of K_ff
    kg_neg_ff = [[-kg_glob[r][c] for c in free] for r in free]
    n_f = len(free)
    vec = [1.0 if d in master else 0.0 for d in free]
    v_norm = math.sqrt(sum(x * x for x in vec))
    vec = [x / v_norm for x in vec]
    lam_inv = 0.0
    for _ in range(36):
        rhs = [sum(kg_neg_ff[i][j] * vec[j] for j in range(n_f)) for i in range(n_f)]
        nxt = _lu_solve(lu_ff, piv_ff, rhs)
        nxt_norm = math.sqrt(sum(x * x for x in nxt))
        if nxt_norm <= 1e-18:
            break
        lam_inv = sum(nxt[i] * vec[i] for i in range(n_f))
        vec = [x / nxt_norm for x in nxt]
    if lam_inv <= 0.0:
        raise ConfigError(f"failed to extract positive elastic buckling load factor for {case_id}")
    lam_cr = 1.0 / lam_inv

    return {
        "caseId": case_id,
        "label": label,
        "bracingMode": bracing_mode,
        "activeLateralMassDofs": n_m,
        "totalLumpedSeismicMassPerPlane_kg": _r(m_tot_kg, 1),
        "maxModalEigenResidual": float(f"{max_eig_res:.3e}"),
        "totalModalEffectiveMassPct": _r(100.0 * (total_eff_mass / m_tot_kg), 4),
        "mode1Frequency_Hz": _r(f1_hz, 3),
        "mode1Period_s": _r(t1_s, 4),
        "mode1EffectiveMassPct": _r(m1_pct, 2),
        "mode2Frequency_Hz": _r(f2_hz, 3),
        "mode2Period_s": _r(t2_s, 4),
        "mode2EffectiveMassPct": _r(m2_pct, 2),
        "asce7ElasticSaMode1_g": _r(sa1_g, 4),
        "asce7ElasticBaseShearSrss_kN": _r(v_srss_kn, 2),
        "asce7ReducedBaseShearR3_kN": _r(v_r3_kn, 2),
        "elasticSaToStatic025gRatio": _r(sa1_g / mech.lateral_seismic_g, 3),
        "onAsce7SpectralPlateau": (ASCE7_T0_S <= t1_s <= ASCE7_TS_S),
        "ratioTo50HzHpuMotor": _r(r50, 3),
        "ratioTo60HzHpuMotor": _r(r60, 3),
        "within20PctOf50HzHpuMotor": near_50,
        "within20PctOf60HzHpuMotor": near_60,
        "requiresHpuVibrationIsolators": near_50 or near_60,
        "firstOrderSeismicDrift_mm": _r(d1_mm, 4),
        "secondOrderPDeltaDrift_mm": _r(d2_mm, 4),
        "pDeltaDriftAmplification": _r(d2_mm / d1_mm, 5),
        "elasticBucklingLoadFactorLambdaCr": _r(lam_cr, 2),
    }


def evaluate_modal_and_pdelta(mech: MpgMechanicsInput) -> dict[str, Any]:
    """Evaluate modal dynamics, ASCE 7 spectrum, HPU resonance, and consistent K_G P-Delta across 4 portal frames."""
    specs = (
        (
            "twoLevelUnbracedSway",
            "2L3B_UNBRACED_SWAY",
            "2L x 3B Unbraced Sway Portal (HSS 180x180x9.5, H=4.4 m)",
            "unbraced_sway",
            2,
            3,
            (0.0, 2.11, mech.col_unbraced_height_m),
            mech.col_outer_width_m,
            mech.col_wall_thickness_m,
        ),
        (
            "twoLevelBraced",
            "2L3B_DIAGONALLY_BRACED",
            "2L x 3B Rear-Plane Diagonally Braced Portal (HSS 180 + HSS 80)",
            "diagonally_braced",
            2,
            3,
            (0.0, 2.11, mech.col_unbraced_height_m),
            mech.col_outer_width_m,
            mech.col_wall_thickness_m,
        ),
        (
            "fourLevelTowerUnbracedSway",
            "4L2B_TOWER_UNBRACED_SWAY",
            "4L x 2B Unbraced Sway Tower (HSS 220x220x12.7, H=8.4 m)",
            "unbraced_sway",
            mech.tower_levels,
            2,
            (0.0, 2.10, 4.20, 6.30, mech.tower_height_m),
            mech.tower_outer_width_m,
            mech.tower_wall_thickness_m,
        ),
        (
            "fourLevelTowerBraced",
            "4L2B_TOWER_DIAGONALLY_BRACED",
            "4L x 2B Rear-Plane Diagonally Braced Tower (HSS 220 + HSS 80)",
            "diagonally_braced",
            mech.tower_levels,
            2,
            (0.0, 2.10, 4.20, 6.30, mech.tower_height_m),
            mech.tower_outer_width_m,
            mech.tower_wall_thickness_m,
        ),
    )
    cases: dict[str, Any] = {}
    for key, cid, lbl, bmode, lvls, bays, tiers, cb, ct in specs:
        cases[key] = _evaluate_modal_and_pdelta_case(
            case_id=cid,
            label=lbl,
            bracing_mode=bmode,
            levels=lvls,
            bays=bays,
            bay_pitch_m=mech.bay_shift_m,
            tier_elevations_m=tiers,
            col_b_m=cb,
            col_t_m=ct,
            mech=mech,
        )

    return {
        "spectrumBasis": {
            "sds_g": ASCE7_SDS_G,
            "sd1_g": ASCE7_SD1_G,
            "t0_s": _r(ASCE7_T0_S, 3),
            "ts_s": _r(ASCE7_TS_S, 3),
            "staticRigidScreen_g": _r(mech.lateral_seismic_g, 3),
            "responseModificationR_ordinary": ASCE7_R_ORDINARY_STEEL,
            "hpu50Hz4PoleForcing_Hz": HPU_50HZ_4POLE_HZ,
            "hpu60Hz4PoleForcing_Hz": HPU_60HZ_4POLE_HZ,
            "resonanceExclusionBand_pct": _r(RESONANCE_EXCLUSION_FRAC * 100.0, 1),
        },
        "portalCases": cases,
    }


# ---------------------------------------------------------------------------
# Pillar 2: Structural Steel Weld, Bolt & Pin Cyclic S-N Fatigue (AISC 360 App. 3)
# ---------------------------------------------------------------------------

def evaluate_aisc_fatigue_detail(
    detail_id: str,
    label: str,
    aisc_category: str,
    stress_range_mpa: float,
    design_cycles: int,
) -> dict[str, Any]:
    """Evaluate a single steel detail per AISC 360-16 Appendix 3 Eq. A-3-1M (SI)."""
    if aisc_category not in AISC_FATIGUE_CATEGORIES:
        raise ConfigError(f"unsupported AISC fatigue category: {aisc_category!r}")
    if stress_range_mpa < 0.0 or design_cycles <= 0:
        raise ConfigError("fatigue stress range must be >= 0 and design cycles > 0")
    cf, fth = AISC_FATIGUE_CATEGORIES[aisc_category]
    fsr_allow = max((329.0 * cf / float(design_cycles)) ** (1.0 / 3.0), fth)
    if stress_range_mpa <= fth:
        infinite = True
        life_cycles: float | None = None
        damage = 0.0
    else:
        infinite = False
        life_cycles = (329.0 * cf) / (stress_range_mpa ** 3)
        damage = float(design_cycles) / life_cycles
    return {
        "detailId": detail_id,
        "label": label,
        "aiscCategory": aisc_category,
        "cfConstant": cf,
        "caftlThreshold_MPa": fth,
        "designCycles20Yr": int(design_cycles),
        "stressRange_MPa": _r(stress_range_mpa, 3),
        "allowableStressRangeFsr_MPa": _r(fsr_allow, 2),
        "infiniteLife": infinite,
        "calculatedLife_cycles": None if life_cycles is None else _r(life_cycles, 1),
        "palmgrenMinerDamage20Yr": _r(damage, 5),
        "passes20YrFatigueScreen": damage <= 1.0,
    }


def evaluate_structural_fatigue(
    mech: MpgMechanicsInput,
    mech_results: dict[str, Any],
    lift_sync_res: dict[str, Any],
    frame_res: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate 20-year AISC 360 App. 3 steel weld/bolt fatigue, 4140 sheave-pin Goodman, and 2-block Miner track weld."""
    g = STANDARD_GRAVITY_MPS2
    n_bay = int(mech.cycles_per_day * 365 * DESIGN_HORIZON_YR)
    n_shared = n_bay * int(mech.active_lifting_bays_sharing_hpu)

    # 1. Pallet side-stringer cross-rib fillet toe (Cat C) under AN-MPG-007A curb-hug live vehicle stress range
    curb = lift_sync_res["palletGrillageScreen"]["cases"]["EXTREME_CURB_HUG_MISPARK"]
    live_mass_frac = mech.max_vehicle_mass_kg / (mech.max_vehicle_mass_kg + mech.pallet_steel_mass_kg)
    ds_stringer = float(curb["governingStringerBendingStress_MPa"]) * live_mass_frac

    # 2. Pallet lifting-lug transverse fillet weld (Cat E): twin 6 mm fillet L=160 mm, 45 mm eccentric arm
    f_lug = 0.5 * (mech.max_vehicle_mass_kg + mech.pallet_steel_mass_kg) * g * mech.dynamic_lift_factor * mech.eccentric_load_factor
    throat_6 = 0.70710678 * 0.006
    a_lug = 2.0 * 0.160 * throat_6
    s_lug = 2.0 * throat_6 * (0.160 ** 2) / 6.0
    ds_lug = math.hypot(f_lug / a_lug, (f_lug * 0.045) / s_lug) / 1e6

    # 3. 2:1 Sheave head clevis weld (Cat E): 4-sided 8 mm fillet around 120x100 mm head pad
    f_shv = float(mech_results["hydraulicLift"]["perCylinderEccentricForce_N"])
    throat_8 = 0.70710678 * 0.008
    a_shv = 2.0 * (0.120 + 0.100) * throat_8
    ds_shv = (f_shv / a_shv) / 1e6

    # 4 & 5. Overhead header 4x M20 Class 8.8 splice bolts (snug Cat E vs pretensioned Cat D)
    v_hdr_live = 0.5 * (mech.max_vehicle_mass_kg * g * mech.dynamic_lift_factor * mech.eccentric_load_factor) / 2.0
    t_bolt_hdr = (2500.0 / 0.120) / 2.0  # 2.5 kNm partial end fixity across 120 mm bolt lever arm (2 tension bolts)
    m20_at = 245.0e-6
    ds_hdr_bolt = math.hypot(t_bolt_hdr / m20_at, (v_hdr_live / 4.0) / m20_at) / 1e6

    # 6..9. Column baseplate 8 mm circumferential fillet welds (Cat E', braced vs unbraced for 2L & 4L)
    pf = frame_res["portalFrameCases"]
    m_2l_unb = float(pf["twoLevelUnbracedSway"]["maxColumnBendingMoment_Nm"])
    m_2l_brc = float(pf["twoLevelBraced"]["maxColumnBendingMoment_Nm"])
    m_4l_unb = float(pf["fourLevelTowerUnbracedSway"]["maxColumnBendingMoment_Nm"])
    m_4l_brc = float(pf["fourLevelTowerBraced"]["maxColumnBendingMoment_Nm"])

    live_col_1tier_n = 0.5 * mech.max_vehicle_mass_kg * g * mech.eccentric_load_factor
    a_bw_2l = 4.0 * mech.col_outer_width_m * throat_8
    s_bw_2l = (4.0 / 3.0) * throat_8 * (mech.col_outer_width_m ** 2)
    ds_2l_unb = (live_col_1tier_n / a_bw_2l + m_2l_unb / s_bw_2l) / 1e6
    ds_2l_brc = (live_col_1tier_n / a_bw_2l + m_2l_brc / s_bw_2l) / 1e6

    a_bw_4l = 4.0 * mech.tower_outer_width_m * throat_8
    s_bw_4l = (4.0 / 3.0) * throat_8 * (mech.tower_outer_width_m ** 2)
    ds_4l_unb = (3.0 * live_col_1tier_n / a_bw_4l + m_4l_unb / s_bw_4l) / 1e6
    ds_4l_brc = (3.0 * live_col_1tier_n / a_bw_4l + m_4l_brc / s_bw_4l) / 1e6

    details = [
        evaluate_aisc_fatigue_detail("PALLET_STRINGER_RIB_TOE", "Pallet side-stringer cross-rib fillet toe (curb-hug live)", "C", ds_stringer, n_bay),
        evaluate_aisc_fatigue_detail("PALLET_LIFT_LUG_WELD", "Pallet lifting-lug transverse fillet weld (2x 6 mm)", "E", ds_lug, n_bay),
        evaluate_aisc_fatigue_detail("SHEAVE_CLEVIS_WELD", "2:1 reeving sheave head clevis weld (8 mm pad)", "E", ds_shv, n_bay),
        evaluate_aisc_fatigue_detail("HEADER_M20_SNUG_CAT_E", "Overhead header 4x M20 splice bolts (snug-tight)", "E", ds_hdr_bolt, n_shared),
        evaluate_aisc_fatigue_detail("HEADER_M20_PRETENSIONED_CAT_D", "Overhead header 4x M20 splice bolts (pretensioned)", "D", ds_hdr_bolt, n_shared),
        evaluate_aisc_fatigue_detail("BASEPLATE_WELD_2L_UNBRACED", "2L column base 8 mm fillet weld (unbraced sway)", "E_PRIME", ds_2l_unb, n_bay),
        evaluate_aisc_fatigue_detail("BASEPLATE_WELD_2L_BRACED", "2L column base 8 mm fillet weld (diagonally braced)", "E_PRIME", ds_2l_brc, n_bay),
        evaluate_aisc_fatigue_detail("BASEPLATE_WELD_4L_UNBRACED", "4L tower base 8 mm fillet weld (unbraced sway)", "E_PRIME", ds_4l_unb, n_bay),
        evaluate_aisc_fatigue_detail("BASEPLATE_WELD_4L_BRACED", "4L tower base 8 mm fillet weld (diagonally braced)", "E_PRIME", ds_4l_brc, n_bay),
    ]

    # Modified Goodman infinite-life screen on 35 mm 4140 sheave clevis pin (pulsating 0 -> F_shv)
    pin_d_m = mech.sheave_pin_diameter_m
    se_mpa = 0.5 * PIN_4140_SU_MPA * PIN_4140_MARIN_KA * PIN_4140_MARIN_KB
    m_pin_nm = (f_shv * PIN_CLEVIS_SPAN_M) / 8.0
    sigma_max_pin_mpa = ((32.0 * m_pin_nm) / (math.pi * (pin_d_m ** 3))) / 1e6
    sigma_a_pin_mpa = 0.5 * sigma_max_pin_mpa
    sigma_m_pin_mpa = 0.5 * sigma_max_pin_mpa
    goodman_sf = 1.0 / ((sigma_a_pin_mpa / se_mpa) + (sigma_m_pin_mpa / PIN_4140_SU_MPA))

    # Two-block Palmgren-Miner cumulative damage on shuttle track / hard-stop bracket weld (Cat E)
    # Normal horizontal shuttle traction (0 -> F_trac = m*g*mu + m*a) vs E-stop runaway hard-stop load (14.97 kN)
    m_pal = mech.max_vehicle_mass_kg + mech.pallet_steel_mass_kg
    f_shut_norm = m_pal * (g * mech.mu_uhmwpe + mech.shuttle_a_mps2)
    f_shut_estop = 14970.0  # synced to AN-MPG-005A 1.5x runaway crash arrest load
    a_track_w = 2.0 * 0.080 * throat_6
    s_track_w = 2.0 * throat_6 * (0.080 ** 2) / 6.0
    ds_norm_mpa = math.hypot(f_shut_norm / a_track_w, (f_shut_norm * 0.030) / s_track_w) / 1e6
    ds_estop_mpa = math.hypot(f_shut_estop / a_track_w, (f_shut_estop * 0.030) / s_track_w) / 1e6
    cf_e, fth_e = AISC_FATIGUE_CATEGORIES["E"]
    d_norm = 0.0 if ds_norm_mpa <= fth_e else float(n_shared) / ((329.0 * cf_e) / (ds_norm_mpa ** 3))
    d_estop = 0.0 if ds_estop_mpa <= fth_e else float(SHUTTLE_ESTOP_EVENTS_20YR) / ((329.0 * cf_e) / (ds_estop_mpa ** 3))
    d_tot = d_norm + d_estop

    return {
        "designBasis": {
            "designHorizon_yr": DESIGN_HORIZON_YR,
            "cyclesPerDayPerBay": int(mech.cycles_per_day),
            "bayDesignCycles20Yr": n_bay,
            "sharedThreeBayDesignCycles20Yr": n_shared,
            "shuttleEmergencyStopCycles20Yr": SHUTTLE_ESTOP_EVENTS_20YR,
            "standardReference": "AISC 360-16 Appendix 3 Table A-3.1 (SI)",
        },
        "aiscSteelDetails": details,
        "sheavePinGoodmanScreen": {
            "pinSpec": f"{pin_d_m * 1000.0:.0f} mm 4140 alloy clevis pin (double shear + bending)",
            "pinDiameter_mm": _r(pin_d_m * 1000.0, 1),
            "tensileYield_MPa": _r(mech.sheave_pin_yield_pa / 1e6, 1),
            "ultimateStrength_MPa": PIN_4140_SU_MPA,
            "correctedEnduranceLimitSe_MPa": _r(se_mpa, 2),
            "cyclicAppliedLoad_kN": _r(f_shv / 1000.0, 3),
            "alternatingBendingStress_MPa": _r(sigma_a_pin_mpa, 2),
            "meanBendingStress_MPa": _r(sigma_m_pin_mpa, 2),
            "modifiedGoodmanFactorOfSafety": _r(goodman_sf, 3),
            "passesInfiniteLifeGoodmanScreen": goodman_sf >= 2.0,
        },
        "shuttleTrackTwoBlockMiner": {
            "detailId": "SHUTTLE_TRACK_ANCHOR_WELD",
            "aiscCategory": "E",
            "caftlThreshold_MPa": fth_e,
            "normalBlockCycles": n_shared,
            "normalBlockStressRange_MPa": _r(ds_norm_mpa, 2),
            "normalBlockDamage": _r(d_norm, 6),
            "emergencyStopBlockCycles": SHUTTLE_ESTOP_EVENTS_20YR,
            "emergencyStopStressRange_MPa": _r(ds_estop_mpa, 2),
            "emergencyStopBlockDamage": _r(d_estop, 6),
            "totalPalmgrenMinerDamage": _r(d_tot, 6),
            "passes20YrMinerScreen": d_tot <= 1.0,
        },
    }


# ---------------------------------------------------------------------------
# Pillar 3: Nonlinear Elastoplastic LC-MPG-007 Drop-Latch Impact ODE
# ---------------------------------------------------------------------------

def simulate_elastoplastic_drop_impact(
    *,
    mass_kg: float,
    drop_height_m: float,
    stop_stiffness_n_m: float,
    yield_force_total_n: float,
    eccentric_factor: float,
    active_pawls: int,
    zeta: float = IMPACT_DAMPING_ZETA,
    kp_ratio: float = POST_YIELD_HARDENING_RATIO,
    dt_s: float = IMPACT_DT_S,
    steel_e_pa: float = 200.0e9,
) -> dict[str, Any]:
    """Integrate bilinear kinematic-hardening elastoplastic LC-MPG-007 drop-latch impact with Hertzian contact."""
    if mass_kg <= 0.0 or drop_height_m <= 0.0 or stop_stiffness_n_m <= 0.0 or yield_force_total_n <= 0.0 or active_pawls <= 0:
        raise ConfigError("elastoplastic drop-impact inputs must be strictly positive")
    g = STANDARD_GRAVITY_MPS2
    weight_n = mass_kg * g
    v0 = math.sqrt(2.0 * g * drop_height_m)
    omega = math.sqrt(stop_stiffness_n_m / mass_kg)
    c_damp = 2.0 * zeta * mass_kg * omega
    kp = kp_ratio * stop_stiffness_n_m

    z = 0.0
    v = v0
    z_p = 0.0
    max_f = 0.0
    max_z = 0.0
    max_a_g = 0.0
    rebound_v = 0.0
    for step in range(2000):
        f_trial = stop_stiffness_n_m * (z - z_p)
        if f_trial <= 0.0:
            if step > 5 and v < 0.0:
                rebound_v = -v
                break
            f_spring = 0.0
        else:
            f_cap = yield_force_total_n + kp * z_p
            if f_trial > f_cap and v > 0.0:
                z_p = (stop_stiffness_n_m * z - yield_force_total_n) / (stop_stiffness_n_m + kp)
                f_spring = yield_force_total_n + kp * z_p
            else:
                f_spring = f_trial
        f_damp = (c_damp * v) if (z - z_p) > 0.0 else 0.0
        f_tot = max(0.0, f_spring + f_damp)
        accel = (weight_n - f_tot) / mass_kg
        if f_tot > max_f:
            max_f = f_tot
        if z > max_z:
            max_z = z
        if abs(accel) / g > max_a_g:
            max_a_g = abs(accel) / g
        v = v + accel * dt_s
        z = z + v * dt_s

    peak_ecc_n = max_f * eccentric_factor
    per_pawl_n = peak_ecc_n / float(active_pawls)
    rebound_h_mm = ((rebound_v * rebound_v) / (2.0 * g)) * 1000.0
    col_shock_daf = peak_ecc_n / (weight_n * eccentric_factor)

    # Conformal Hertzian pin-in-hole peak contact pressure (30.0 mm pin inside 30.2 mm twin 12 mm ears)
    e_star = steel_e_pa / (2.0 * (1.0 - STEEL_POISSON * STEEL_POISSON))
    r1 = 0.5 * PAWL_PIN_D_M
    r2 = 0.5 * PAWL_BORE_D_M
    r_eff = (r1 * r2) / (r2 - r1)
    hertz_p0_mpa = math.sqrt((per_pawl_n * e_star) / (math.pi * PAWL_TWIN_EAR_LEN_M * r_eff)) / 1e6

    return {
        "impactVelocity_mps": _r(v0, 4),
        "peakTotalEccentricLoad_kN": _r(peak_ecc_n / 1000.0, 2),
        "peakPerPawlLoad_kN": _r(per_pawl_n / 1000.0, 2),
        "columnShockDaf": _r(col_shock_daf, 3),
        "peakDeflection_mm": _r(max_z * 1000.0, 3),
        "permanentPlasticSet_mm": _r(z_p * 1000.0, 3),
        "yieldedPlastically": z_p > 1e-6,
        "peakDeceleration_g": _r(max_a_g, 3),
        "reboundHeight_mm": _r(rebound_h_mm, 2),
        "hertzianPinContactPressure_MPa": _r(hertz_p0_mpa, 2),
    }


def evaluate_elastoplastic_impact(
    mech: MpgMechanicsInput,
    mech_results: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate 5 LC-MPG-007 drop-latch arrest regimes + zero-damping parity check against AN-MPG-001A."""
    m_tot = mech.max_vehicle_mass_kg + mech.pallet_steel_mass_kg
    z_plastic_sec = PAWL_WIDTH_M * (PAWL_DEPTH_M ** 2) / 4.0
    fp_per_pawl_n = (z_plastic_sec * mech.latch_pawl_yield_pa) / PAWL_LEVER_ARM_M

    # Zero-damping linear elastic parity cross-check against AN-MPG-001A closed-form formula
    zero_damp = simulate_elastoplastic_drop_impact(
        mass_kg=m_tot,
        drop_height_m=mech.latch_free_drop_m,
        stop_stiffness_n_m=mech.latch_stop_stiffness_n_m,
        yield_force_total_n=1.0e9,
        eccentric_factor=mech.eccentric_load_factor,
        active_pawls=mech.active_arrest_pawls,
        zeta=0.0,
        steel_e_pa=mech.steel_e_pa,
    )
    an001_kn = float(mech_results["dropLatchArrestScreen"]["eccentricArrestLoad_N"]) / 1000.0
    parity_err_pct = abs(zero_damp["peakTotalEccentricLoad_kN"] - an001_kn) / an001_kn * 100.0

    regime_specs = (
        ("NOMINAL_2PAWL_15MM", "Nominal 2-pawl eccentric arrest (15.0 mm air gap)", 2, mech.latch_free_drop_m * 1000.0),
        ("WC_TOLERANCE_2PAWL_19P7MM", "Wave 17 WC tolerance 2-pawl arrest (19.7 mm air gap)", 2, 19.7),
        ("JAMMED_1PAWL_15MM", "Single jammed-pawl fault arrest (1 active pawl, 15.0 mm)", 1, mech.latch_free_drop_m * 1000.0),
        ("SEVERE_DEGRADED_2PAWL_50MM", "Severe degraded 50.0 mm drop on 2 pawls", 2, 50.0),
        ("SEVERE_DEGRADED_1PAWL_50MM", "Severe degraded 50.0 mm drop on 1 jammed pawl", 1, 50.0),
    )

    cases: list[dict[str, Any]] = []
    for cid, lbl, n_pawls, h_mm in regime_specs:
        fy_tot_n = (float(n_pawls) * fp_per_pawl_n) / mech.eccentric_load_factor
        sim = simulate_elastoplastic_drop_impact(
            mass_kg=m_tot,
            drop_height_m=h_mm / 1000.0,
            stop_stiffness_n_m=mech.latch_stop_stiffness_n_m,
            yield_force_total_n=fy_tot_n,
            eccentric_factor=mech.eccentric_load_factor,
            active_pawls=n_pawls,
            steel_e_pa=mech.steel_e_pa,
        )
        cases.append(
            {
                "caseId": cid,
                "label": lbl,
                "activePawls": n_pawls,
                "dropHeight_mm": _r(h_mm, 2),
                **sim,
                "mandatoryPostArrestNdtAndReplacement": True,
            }
        )

    return {
        "modelBasis": {
            "supportedMass_kg": _r(m_tot, 1),
            "eccentricFactor": _r(mech.eccentric_load_factor, 2),
            "stopElasticStiffness_N_m": mech.latch_stop_stiffness_n_m,
            "postYieldHardeningRatio": POST_YIELD_HARDENING_RATIO,
            "viscousDampingRatioZeta": IMPACT_DAMPING_ZETA,
            "pawlSection_mm": "25 x 40",
            "pawlCantileverLeverArm_mm": _r(PAWL_LEVER_ARM_M * 1000.0, 1),
            "pawlPlasticBendingCapacityPerPawl_kN": _r(fp_per_pawl_n / 1000.0, 2),
            "pivotPinDiameter_mm": _r(PAWL_PIN_D_M * 1000.0, 1),
            "clevisBoreDiameter_mm": _r(PAWL_BORE_D_M * 1000.0, 1),
            "clevisTwinEarLength_mm": _r(PAWL_TWIN_EAR_LEN_M * 1000.0, 1),
            "integrationTimestep_us": _r(IMPACT_DT_S * 1e6, 1),
            "zeroDampElastic15mmSimulated_kN": zero_damp["peakTotalEccentricLoad_kN"],
            "anMpg001aClosedForm15mm_kN": _r(an001_kn, 2),
            "zeroDampParityError_pct": _r(parity_err_pct, 4),
        },
        "cases": cases,
    }


# ---------------------------------------------------------------------------
# Top-Level Evaluation & Serialization
# ---------------------------------------------------------------------------

def calculate_mpg_dynamics_fatigue(
    mech_model: MpgMechanicsInput,
    dining_scenario: MpgSimInput,
    tower_scenario: MpgSimInput,
    *,
    mech_payload: dict[str, Any] | None = None,
    lift_sync_res: dict[str, Any] | None = None,
    frame_res: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run complete deterministic AN-MPG-011A modal, P-Delta, structural fatigue & elastoplastic impact evaluation."""
    if mech_payload is None:
        mech_payload = calculate_mpg_mechanics(mech_model)
    mech_results = mech_payload["results"]
    if lift_sync_res is None:
        lift_sync_res = calculate_mpg_lift_sync(mech_model)
    if frame_res is None:
        frame_res = calculate_mpg_frame(mech_model, dining_scenario, tower_scenario)

    modal = evaluate_modal_and_pdelta(mech_model)
    fatigue = evaluate_structural_fatigue(mech_model, mech_results, lift_sync_res, frame_res)
    impact = evaluate_elastoplastic_impact(mech_model, mech_results)

    pc = modal["portalCases"]
    c2u, c2b = pc["twoLevelUnbracedSway"], pc["twoLevelBraced"]
    c4u, c4b = pc["fourLevelTowerUnbracedSway"], pc["fourLevelTowerBraced"]

    det_by_id = {d["detailId"]: d for d in fatigue["aiscSteelDetails"]}
    imp_by_id = {c["caseId"]: c for c in impact["cases"]}

    summary = {
        "allModalEigenResidualsVerified": all(c["maxModalEigenResidual"] < 1e-8 for c in pc.values()),
        "allModalMassSumsComplete": all(abs(c["totalModalEffectiveMassPct"] - 100.0) < 0.01 for c in pc.values()),
        "twoLevelBracedFrequencyGainRatio": _r(c2b["mode1Frequency_Hz"] / c2u["mode1Frequency_Hz"], 3),
        "fourLevelBracedFrequencyGainRatio": _r(c4b["mode1Frequency_Hz"] / c4u["mode1Frequency_Hz"], 3),
        "twoLevelBracedNear60HzHpuResonance": bool(c2b["within20PctOf60HzHpuMotor"]),
        "fourLevelBracedSeparatedFromHpuMotors": not bool(c4b["requiresHpuVibrationIsolators"]),
        "unbraced4LOnAsce7SpectralPlateau": bool(c4u["onAsce7SpectralPlateau"]),
        "twoLevelBracedBucklingFactorGain": _r(c2b["elasticBucklingLoadFactorLambdaCr"] / c2u["elasticBucklingLoadFactorLambdaCr"], 2),
        "fourLevelBracedBucklingFactorGain": _r(c4b["elasticBucklingLoadFactorLambdaCr"] / c4u["elasticBucklingLoadFactorLambdaCr"], 2),
        "fourLevelUnbracedBaseWeldFails20YrFatigue": not bool(det_by_id["BASEPLATE_WELD_4L_UNBRACED"]["passes20YrFatigueScreen"]),
        "fourLevelBracedBaseWeldInfiniteLife": bool(det_by_id["BASEPLATE_WELD_4L_BRACED"]["infiniteLife"]),
        "headerBoltsPretensionedCatDInfiniteLife": bool(det_by_id["HEADER_M20_PRETENSIONED_CAT_D"]["infiniteLife"]),
        "sheavePinGoodmanFactorOfSafety": fatigue["sheavePinGoodmanScreen"]["modifiedGoodmanFactorOfSafety"],
        "zeroDampElastic15mmParityErrorPct": impact["modelBasis"]["zeroDampParityError_pct"],
        "twoPawl15mmAnd19p7mmRemainElastic": (
            (not bool(imp_by_id["NOMINAL_2PAWL_15MM"]["yieldedPlastically"]))
            and (not bool(imp_by_id["WC_TOLERANCE_2PAWL_19P7MM"]["yieldedPlastically"]))
        ),
        "jammed1Pawl15mmYieldsPlastically": bool(imp_by_id["JAMMED_1PAWL_15MM"]["yieldedPlastically"]),
        "severe50mm1PawlPlasticSet_mm": imp_by_id["SEVERE_DEGRADED_1PAWL_50MM"]["permanentPlasticSet_mm"],
    }

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_DYNAMICS_FATIGUE_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_DYNAMICS_FATIGUE_ANALYSIS_ID,
        "analysisType": MPG_DYNAMICS_FATIGUE_ANALYSIS_TYPE,
        "status": MPG_DYNAMICS_FATIGUE_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "dynamicsAndFatigueDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_DYNAMICS_FATIGUE_COORDINATE_CONVENTION,
        "mechanicsInputSha256": mech_model.input_sha256,
        "diningScenarioInputSha256": dining_scenario.input_sha256,
        "towerScenarioInputSha256": tower_scenario.input_sha256,
        "traceIds": list(MPG_DYNAMICS_FATIGUE_TRACE_IDS),
        "syntheticNotice": MPG_DYNAMICS_FATIGUE_SYNTHETIC_NOTICE,
        "summary": summary,
        "modalAndPDeltaDynamics": modal,
        "structuralFatigueAisc360": fatigue,
        "elastoplasticDropLatchImpact": impact,
        "drawingFiles": [MPG_DYNAMICS_FATIGUE_DRAWING_FILE],
        "exclusions": list(MPG_DYNAMICS_FATIGUE_EXCLUSIONS),
        "limitations": list(MPG_DYNAMICS_FATIGUE_LIMITATIONS),
    }


def mpg_dynamics_fatigue_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-011A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, ensure_ascii=True) + "\n"


# ---------------------------------------------------------------------------
# Pillar 4: Pure-ASCII CSP-Safe 3-Panel Engineering Drawing (DWG-MPG-11)
# ---------------------------------------------------------------------------

def render_mpg_dynamics_fatigue_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render pure-ASCII CSP-safe 3-panel SVG DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg."""
    modal = result["modalAndPDeltaDynamics"]
    fat = result["structuralFatigueAisc360"]
    imp = result["elastoplasticDropLatchImpact"]
    summ = result["summary"]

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
        "DWG-MPG-11 | OCE-MPG-01 Modal/P-Delta Dynamics, AISC 360 App. 3 Fatigue &amp; Elastoplastic Impact (AN-MPG-011A)"
        "</text>"
    )
    parts.append(f'<text x="16" y="36" font-size="10" fill="#fbbf24">{xml_escape(_BANNER)}</text>')

    # ---------------- PANEL A: 2D Modal Frequencies, HPU Resonance & Buckling Reserve ----------------
    ax, ay, aw, ah = 14, 56, 404, 494
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{ax + 10}" y="{ay + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL A: 2D MODAL FREQUENCIES &amp; P-DELTA (LC-MPG-001/002)</text>')

    pc = modal["portalCases"]
    parts.append(f'<text x="{ax + 14}" y="{ay + 44}" font-size="10.5" font-weight="bold" fill="#0f172a">Mode-1 Natural Frequency f1 [Hz] vs HPU Motor Band</text>')
    fx0, fw, f_max = ax + 132, 222.0, 40.0
    # 60 Hz 4-pole HPU +/-20% exclusion band (23.6..35.4 Hz)
    bx_lo = fx0 + (23.6 / f_max) * fw
    bx_hi = fx0 + (35.4 / f_max) * fw
    parts.append(f'<rect x="{bx_lo:.1f}" y="{ay + 54}" width="{bx_hi - bx_lo:.1f}" height="148" fill="#fef3c7" stroke="#f59e0b" stroke-width="1"/>')
    x_295 = fx0 + (HPU_60HZ_4POLE_HZ / f_max) * fw
    parts.append(f'<line x1="{x_295:.1f}" y1="{ay + 54}" x2="{x_295:.1f}" y2="{ay + 202}" stroke="#d97706" stroke-width="1.3" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{x_295:.1f}" y="{ay + 214}" text-anchor="middle" font-size="8" font-weight="bold" fill="#b45309">60Hz HPU 29.5 Hz (+/-20%)</text>')

    m_rows = (
        ("4L Unbraced", pc["fourLevelTowerUnbracedSway"], "#dc2626"),
        ("2L Unbraced", pc["twoLevelUnbracedSway"], "#ea580c"),
        ("4L Braced", pc["fourLevelTowerBraced"], "#15803d"),
        ("2L Braced*", pc["twoLevelBraced"], "#0284c7"),
    )
    for idx, (lbl, obj, col) in enumerate(m_rows):
        ry = ay + 64 + idx * 34
        fv = float(obj["mode1Frequency_Hz"])
        bw = max(4.0, min(fw, (fv / f_max) * fw))
        parts.append(f'<text x="{ax + 14}" y="{ry + 12}" font-size="9" fill="#334155">{lbl}</text>')
        parts.append(f'<rect x="{fx0}" y="{ry}" width="{bw:.1f}" height="16" rx="2" fill="{col}"/>')
        parts.append(f'<text x="{fx0 + bw + 5:.1f}" y="{ry + 12}" font-size="8.5" fill="#334155">{fv:.2f} Hz (T={obj["mode1Period_s"]:.3f}s)</text>')

    # Bottom half of Panel A: ASCE 7 Spectral Plateau + Consistent K_G Buckling Reserve
    by_a = ay + 232
    parts.append(f'<rect x="{ax + 12}" y="{by_a}" width="{aw - 24}" height="122" rx="4" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 18}" font-size="10" font-weight="bold" fill="#0f172a">ASCE 7-22 Spectrum (S_DS=0.60 g) &amp; HPU Isolation</text>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 38}" font-size="8.8" fill="#b91c1c">4L Unbraced T1={pc["fourLevelTowerUnbracedSway"]["mode1Period_s"]:.3f}s -> Sa=0.60g (2.40x static 0.25g!)</text>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 56}" font-size="8.8" fill="#b91c1c">2L Unbraced T1={pc["twoLevelUnbracedSway"]["mode1Period_s"]:.3f}s -> Sa=0.60g (2.40x static 0.25g!)</text>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 76}" font-size="8.8" fill="#0369a1">2L Braced f1={pc["twoLevelBraced"]["mode1Frequency_Hz"]:.2f} Hz (1.14x 60Hz HPU -> Isolators req!)</text>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 94}" font-size="8.8" fill="#15803d">4L Braced f1={pc["fourLevelTowerBraced"]["mode1Frequency_Hz"]:.2f} Hz (cleanly separated; M1*={pc["fourLevelTowerBraced"]["mode1EffectiveMassPct"]:.1f}%)</text>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 112}" font-size="8.5" fill="#475569">All 4 modal mass sums = 100.0% | Max eigen residual &lt; 1e-8</text>')

    ky_a = ay + 368
    parts.append(f'<rect x="{ax + 12}" y="{ky_a}" width="{aw - 24}" height="112" rx="4" fill="#ecfdf5" stroke="#10b981" stroke-width="1"/>')
    parts.append(f'<text x="{ax + 22}" y="{ky_a + 18}" font-size="10" font-weight="bold" fill="#065f46">Consistent K_G P-Delta &amp; Elastic Buckling (lambda_cr)</text>')
    parts.append(f'<text x="{ax + 22}" y="{ky_a + 38}" font-size="8.8" fill="#334155">2L Sway: lam_cr={pc["twoLevelUnbracedSway"]["elasticBucklingLoadFactorLambdaCr"]:.1f} -&gt; Braced {pc["twoLevelBraced"]["elasticBucklingLoadFactorLambdaCr"]:.1f} ({summ["twoLevelBracedBucklingFactorGain"]:.1f}x)</text>')
    parts.append(f'<text x="{ax + 22}" y="{ky_a + 58}" font-size="8.8" fill="#334155">4L Sway: lam_cr={pc["fourLevelTowerUnbracedSway"]["elasticBucklingLoadFactorLambdaCr"]:.1f} -&gt; Braced {pc["fourLevelTowerBraced"]["elasticBucklingLoadFactorLambdaCr"]:.1f} ({summ["fourLevelBracedBucklingFactorGain"]:.1f}x)</text>')
    parts.append(f'<text x="{ax + 22}" y="{ky_a + 78}" font-size="8.8" fill="#334155">4L Unbraced P-Delta amp: {pc["fourLevelTowerUnbracedSway"]["pDeltaDriftAmplification"]:.4f}x vs Braced {pc["fourLevelTowerBraced"]["pDeltaDriftAmplification"]:.4f}x</text>')
    parts.append(f'<text x="{ax + 22}" y="{ky_a + 98}" font-size="8.8" font-weight="bold" fill="#065f46">Bracing raises modal stiffness 5-7x &amp; buckling reserve 19-31x</text>')

    # ---------------- PANEL B: AISC 360 App. 3 Cyclic S-N Fatigue ----------------
    bx, by, bw_p, bh_p = 428, 56, 404, 494
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="{bh_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{bx + 10}" y="{by + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL B: AISC 360 APP. 3 20-YR S-N FATIGUE (DI-MPG-STR-001)</text>')

    parts.append(f'<text x="{bx + 14}" y="{by + 44}" font-size="10.5" font-weight="bold" fill="#0f172a">20-Yr Palmgren-Miner Damage D (&lt;= 1.0) &amp; Stress Range</text>')
    dx0, dw, d_max = bx + 158, 175.0, 1.6
    lim_d = dx0 + (1.0 / d_max) * dw
    parts.append(f'<line x1="{lim_d:.1f}" y1="{by + 54}" x2="{lim_d:.1f}" y2="{by + 332}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{lim_d:.1f}" y="{by + 344}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#b91c1c">D = 1.00 Fail</text>')

    short_fat = {
        "BASEPLATE_WELD_4L_UNBRACED": "4L Base Unbraced (E')",
        "BASEPLATE_WELD_4L_BRACED": "4L Base Braced (E')",
        "BASEPLATE_WELD_2L_UNBRACED": "2L Base Unbraced (E')",
        "BASEPLATE_WELD_2L_BRACED": "2L Base Braced (E')",
        "PALLET_STRINGER_RIB_TOE": "Pallet Stringer (C)",
        "HEADER_M20_SNUG_CAT_E": "Header M20 Snug (E)",
        "HEADER_M20_PRETENSIONED_CAT_D": "Header M20 Pret (D)",
        "PALLET_LIFT_LUG_WELD": "Pallet Lift Lug (E)",
        "SHEAVE_CLEVIS_WELD": "2:1 Sheave Weld (E)",
    }
    for idx, frow in enumerate(fat["aiscSteelDetails"]):
        ry = by + 58 + idx * 30
        dv = float(frow["palmgrenMinerDamage20Yr"])
        ds = float(frow["stressRange_MPa"])
        bw_d = 3.0 if dv == 0.0 else min(dw, (dv / d_max) * dw)
        col_d = "#b91c1c" if not frow["passes20YrFatigueScreen"] else ("#15803d" if frow["infiniteLife"] else "#0284c7")
        tag_d = "FAIL" if not frow["passes20YrFatigueScreen"] else ("INF" if frow["infiniteLife"] else f"D={dv:.3f}")
        parts.append(f'<text x="{bx + 14}" y="{ry + 12}" font-size="8.5" fill="#334155">{short_fat[frow["detailId"]]}</text>')
        parts.append(f'<rect x="{dx0}" y="{ry}" width="{bw_d:.1f}" height="15" rx="2" fill="{col_d}"/>')
        parts.append(f'<text x="{dx0 + bw_d + 5:.1f}" y="{ry + 11}" font-size="8.2" fill="#334155">{ds:.1f}MPa | {tag_d}</text>')

    pin_g = fat["sheavePinGoodmanScreen"]
    tr_m = fat["shuttleTrackTwoBlockMiner"]
    sy_b = by + 362
    parts.append(f'<rect x="{bx + 12}" y="{sy_b}" width="{bw_p - 24}" height="118" rx="4" fill="#fefce8" stroke="#eab308" stroke-width="1"/>')
    parts.append(f'<text x="{bx + 22}" y="{sy_b + 18}" font-size="10" font-weight="bold" fill="#713f12">4140 Pin Goodman &amp; Shuttle Track 2-Block Miner</text>')
    parts.append(f'<text x="{bx + 22}" y="{sy_b + 38}" font-size="8.8" fill="#334155">35 mm Sheave Pin: Sa=Sm={pin_g["alternatingBendingStress_MPa"]:.1f} MPa -&gt; Goodman SF={pin_g["modifiedGoodmanFactorOfSafety"]:.2f} (INF)</text>')
    parts.append(f'<text x="{bx + 22}" y="{sy_b + 56}" font-size="8.8" fill="#334155">Shuttle Track Weld (Cat E): 438k norm + 1k E-stop -&gt; D={tr_m["totalPalmgrenMinerDamage"]:.5f}</text>')
    parts.append(f'<text x="{bx + 22}" y="{sy_b + 78}" font-size="8.8" font-weight="bold" fill="#b91c1c">4L Unbraced Base Weld FAILS 20-yr fatigue (D={det_val(fat, "BASEPLATE_WELD_4L_UNBRACED"):.2f})!</text>')
    parts.append(f'<text x="{bx + 22}" y="{sy_b + 98}" font-size="8.8" font-weight="bold" fill="#15803d">Braced Base Weld &amp; Pretensioned M20 Bolts -&gt; Infinite Life</text>')

    # ---------------- PANEL C: Nonlinear Elastoplastic LC-MPG-007 Impact ----------------
    cx, cy, cw_p, ch_p = 842, 56, 404, 494
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="{ch_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{cx + 10}" y="{cy + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL C: ELASTOPLASTIC LC-MPG-007 ARREST &amp; HERTZIAN PIN</text>')

    mb = imp["modelBasis"]
    parts.append(f'<text x="{cx + 14}" y="{cy + 44}" font-size="10.5" font-weight="bold" fill="#0f172a">Per-Pawl Impact Force vs {mb["pawlPlasticBendingCapacityPerPawl_kN"]:.1f} kN Plastic Hinge</text>')
    ix0, iw, f_cap_max = cx + 144, 185.0, 175.0
    fp_x = ix0 + (float(mb["pawlPlasticBendingCapacityPerPawl_kN"]) / f_cap_max) * iw
    parts.append(f'<line x1="{fp_x:.1f}" y1="{cy + 54}" x2="{fp_x:.1f}" y2="{cy + 220}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{fp_x:.1f}" y="{cy + 232}" text-anchor="middle" font-size="8.2" font-weight="bold" fill="#b91c1c">Fp={mb["pawlPlasticBendingCapacityPerPawl_kN"]:.1f}kN</text>')

    short_imp = {
        "NOMINAL_2PAWL_15MM": "2-Pawl 15.0 mm",
        "WC_TOLERANCE_2PAWL_19P7MM": "2-Pawl 19.7 mm",
        "JAMMED_1PAWL_15MM": "1-Pawl 15.0 mm",
        "SEVERE_DEGRADED_2PAWL_50MM": "2-Pawl 50.0 mm",
        "SEVERE_DEGRADED_1PAWL_50MM": "1-Pawl 50.0 mm",
    }
    for idx, crow in enumerate(imp["cases"]):
        ry = cy + 60 + idx * 32
        fpk = float(crow["peakPerPawlLoad_kN"])
        zpl = float(crow["permanentPlasticSet_mm"])
        bw_i = min(iw, (fpk / f_cap_max) * iw)
        col_i = "#b91c1c" if crow["yieldedPlastically"] else "#15803d"
        tag_i = f"PL={zpl:.2f}mm" if crow["yieldedPlastically"] else "ELASTIC"
        parts.append(f'<text x="{cx + 14}" y="{ry + 12}" font-size="8.8" fill="#334155">{short_imp[crow["caseId"]]}</text>')
        parts.append(f'<rect x="{ix0}" y="{ry}" width="{bw_i:.1f}" height="15" rx="2" fill="{col_i}"/>')
        parts.append(f'<text x="{ix0 + bw_i + 5:.1f}" y="{ry + 11}" font-size="8.2" fill="#334155">{fpk:.1f}kN ({tag_i})</text>')

    # Bottom half of Panel C: Rebound, Shock g, Hertzian Contact & Mandatory NDT Box
    hy_c = cy + 252
    parts.append(f'<rect x="{cx + 12}" y="{hy_c}" width="{cw_p - 24}" height="114" rx="4" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{cx + 22}" y="{hy_c + 18}" font-size="10" font-weight="bold" fill="#0f172a">Shock g, Rebound &amp; Conformal Hertzian Pin Contact</text>')
    c_nom = imp["cases"][0]
    c_j1 = imp["cases"][2]
    c_s2 = imp["cases"][3]
    c_s1 = imp["cases"][4]
    parts.append(f'<text x="{cx + 22}" y="{hy_c + 38}" font-size="8.5" fill="#334155">Nom 2P 15mm: {c_nom["peakDeceleration_g"]:.2f}g | reb={c_nom["reboundHeight_mm"]:.1f}mm | Hertz p0={c_nom["hertzianPinContactPressure_MPa"]:.0f} MPa</text>')
    parts.append(f'<text x="{cx + 22}" y="{hy_c + 56}" font-size="8.5" fill="#b91c1c">Jam 1P 15mm: {c_j1["peakDeceleration_g"]:.2f}g | set={c_j1["permanentPlasticSet_mm"]:.2f}mm | Hertz p0={c_j1["hertzianPinContactPressure_MPa"]:.0f} MPa</text>')
    parts.append(f'<text x="{cx + 22}" y="{hy_c + 74}" font-size="8.5" fill="#334155">Sev 2P 50mm: {c_s2["peakDeceleration_g"]:.2f}g | reb={c_s2["reboundHeight_mm"]:.1f}mm (keeper lip req!)</text>')
    parts.append(f'<text x="{cx + 22}" y="{hy_c + 92}" font-size="8.5" fill="#b91c1c">Sev 1P 50mm: set={c_s1["permanentPlasticSet_mm"]:.2f}mm | Hertz p0={c_s1["hertzianPinContactPressure_MPa"]:.0f} MPa</text>')

    ny_c = cy + 380
    parts.append(f'<rect x="{cx + 12}" y="{ny_c}" width="{cw_p - 24}" height="100" rx="4" fill="#fef2f2" stroke="#ef4444" stroke-width="1"/>')
    parts.append(f'<text x="{cx + 22}" y="{ny_c + 18}" font-size="10" font-weight="bold" fill="#991b1b">Service &amp; Safety Verification Findings (SVC-MPG-003)</text>')
    parts.append(f'<text x="{cx + 22}" y="{ny_c + 38}" font-size="8.5" fill="#334155">Zero-damp elastic 15mm vs AN-MPG-001A parity: {mb["zeroDampParityError_pct"]:.3f}%</text>')
    parts.append(f'<text x="{cx + 22}" y="{ny_c + 56}" font-size="8.5" fill="#334155">2-pawl 15/19.7 mm stays elastic; 1-pawl fault yields plastically</text>')
    parts.append(f'<text x="{cx + 22}" y="{ny_c + 78}" font-size="8.8" font-weight="bold" fill="#991b1b">RULE: Mandatory post-arrest NDT &amp; pawl/pin replacement</text>')

    parts.append("</svg>")
    out = "\n".join(parts) + "\n"
    if not out.isascii():
        raise ConfigError("DWG-MPG-11 output must remain strictly pure ASCII")
    return out


def det_val(fat: dict[str, Any], detail_id: str) -> float:
    return float(next(d["palmgrenMinerDamage20Yr"] for d in fat["aiscSteelDetails"] if d["detailId"] == detail_id))


def export_mpg_dynamics_fatigue(
    mech_model: MpgMechanicsInput,
    dining_scenario: MpgSimInput,
    tower_scenario: MpgSimInput,
    output_dir: str | Path,
) -> tuple[dict[str, Any], Path, Path]:
    """Compute AN-MPG-011A and atomically emit result.json + DWG-MPG-11 SVG after rejecting symlinks."""
    dest = Path(output_dir)
    check_anchored_parent_symlinks(dest)

    result = calculate_mpg_dynamics_fatigue(mech_model, dining_scenario, tower_scenario)
    result_text = mpg_dynamics_fatigue_result_json(result)
    svg_text = render_mpg_dynamics_fatigue_drawing(result, standalone=True)
    payloads = (
        ("result.json", result_text.encode("ascii")),
        (MPG_DYNAMICS_FATIGUE_DRAWING_FILE, svg_text.encode("ascii")),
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
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-dynamics-fatigue-", suffix=".tmp", dir=dest)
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

    return result, dest / "result.json", dest / MPG_DYNAMICS_FATIGUE_DRAWING_FILE


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["mpg-dynamics-fatigue", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    raise SystemExit(main())

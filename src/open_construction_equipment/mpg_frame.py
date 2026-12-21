# SPDX-License-Identifier: Apache-2.0
"""Deterministic 2D portal-frame direct-stiffness solver & degraded single-bay recovery for OCE-MPG-01 (AN-MPG-006A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Evaluates:
  1. Coupled 2D Euler-Bernoulli direct-stiffness portal-frame models for OCE-MPG-01:
     - 2L x 3B compact gantry (HSS 180x180x9.5, H = 4.4 m): unbraced sway vs. diagonally braced
     - 4L x 2B vertical tower (HSS 220x220x12.7, H = 8.4 m): unbraced sway vs. diagonally braced
     All gravity and governing lateral seismic/wind loads derive live from AN-MPG-001A
     (MpgMechanicsInput). Every solution verifies free-DOF nodal residuals (< 1e-7 N),
     global static reaction closure (Fx, Fz, My), story drift ratios (H/400 & H/200 screens),
     AISC 360 H1-1a / H1-1b axial-bending interaction, and column baseplate reaction envelopes.
  2. Exact fault-constrained BFS single-bay failure recovery (DI-MPG-CAP-001) across both
     2L x 3B (synthetic-dining-rush.json) and 4L x 2B (synthetic-tower-4l2b.json) scenarios
     for three single-point failure modes per bay: LIFT_LOCKOUT, SHUTTLE_JAM, and
     COMBINED_BAY_IMMOBILIZED. Every emitted recovery path is replayed on the full pallet grid
     to assert zero mutual-exclusion, double-occupancy, or fault-rule violations.
  3. Pure-ASCII 3-panel engineering drawing DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false, and structuralDesignStatus=TBD.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import heapq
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
from .mpg_mechanics import MpgMechanicsInput
from .mpg_sim import MpgSimInput, MoveKind, _shuttle_kinematics

MPG_FRAME_ANALYSIS_ID = "AN-MPG-006A"
MPG_FRAME_ANALYSIS_TYPE = "MPG_PORTAL_FRAME_STIFFNESS_AND_DEGRADED_RECOVERY_SCREEN"
MPG_FRAME_SCHEMA = "open-construction-equipment/mpg-frame-result/1"
MPG_FRAME_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_FRAME_DRAWING_FILE = "DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg"
MPG_FRAME_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"
FAULT_MODES: tuple[str, ...] = ("LIFT_LOCKOUT", "SHUTTLE_JAM", "COMBINED_BAY_IMMOBILIZED")

_SVG_HEADER = '<?xml version="1.0" encoding="ASCII"?>\n'
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR FABRICATION OR STRUCTURAL RELEASE"

# Conservative concept LRFD resistance factors for screening only (DI-MPG-STR-001 remains TBD).
_PHI_COMPRESSION = 0.90
_PHI_FLEXURE = 0.90

# Concept rear-plane diagonal bracing section (HSS 80x80x6.3 mm).
_BRACE_OUTER_M = 0.080
_BRACE_WALL_M = 0.0063
_BRACE_SECTION_LABEL = "HSS 80x80x6.3"

MPG_FRAME_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-CAP-001",
    "DI-MPG-ENV-H001",
    "DI-MPG-ENV-L001",
    "DI-MPG-PAY-001",
    "DI-MPG-SAF-001",
    "DI-MPG-STR-001",
    "HZ-MPG-001",
    "HZ-MPG-003",
    "IF-MPG-MEC-001",
    "IF-MPG-MEC-003",
    "LC-MPG-001",
    "LC-MPG-002",
    "LC-MPG-008",
    "SR-MPG-003",
    "SR-MPG-007",
)

MPG_FRAME_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored 2D Euler-Bernoulli portal-frame "
    "direct-stiffness screen (LC-MPG-001/002/008) and exact single-bay fault recovery BFS "
    "(DI-MPG-CAP-001) for OCE-MPG-01; DI-MPG-STR-001 remains TBD, unmeasured, unreviewed, and unreleased."
)

MPG_FRAME_EXCLUSIONS = (
    "3D nonlinear P-Delta second-order inelastic FEA, torsional/out-of-plane buckling, and connection semi-rigidity",
    "site-specific ASCE 7 / Eurocode wind and seismic response-spectrum modal analysis and geotechnical foundation design",
    "local HSS wall slenderness, cyclic low-cycle weld fatigue, and seismic ductility detailing",
    "simultaneous multi-bay mechanical failures, electrical blackout manual jacking validation, and physical evacuation trials",
    "PE structural stamp, building permitting, fabrication release, and commercial distribution",
)

MPG_FRAME_LIMITATIONS = (
    "First-order linear-elastic 2D Euler-Bernoulli plane-frame solver evaluates one governing portal plane carrying half of garage gravity/lateral loads with AN-MPG-001A eccentric factor.",
    "Flexural capacity uses conservative elastic section modulus S*Fy*phi_b (phi_b=0.90) without plastic compactness claims; compressive capacity uses AISC E3 flexural buckling with phi_c=0.90.",
    "Degraded single-bay recovery models single-pallet discrete puzzle moves under one faulted bay while preserving steel pallet occupancy after ground vehicle drive-off.",
    "Trapped vehicles identified by degraded recovery require manual LOTO / hydraulic bypass / mechanical prop procedures (PR-MPG-002) by qualified technicians.",
)


@dataclass(frozen=True)
class FrameNode:
    node_id: str
    x_m: float
    z_m: float


@dataclass(frozen=True)
class FrameElement:
    element_id: str
    node_i: str
    node_j: str
    area_m2: float
    inertia_m4: float
    elastic_modulus_pa: float
    element_type: str = "frame"  # "frame" or "truss"
    role: str = "column"  # "column", "beam", "brace"


@dataclass(frozen=True)
class FrameSupport:
    node_id: str
    fix_ux: bool = True
    fix_uz: bool = True
    fix_ry: bool = True


@dataclass(frozen=True)
class FrameLoad:
    node_id: str
    fx_n: float = 0.0
    fz_n: float = 0.0
    my_nm: float = 0.0


@dataclass(frozen=True)
class FrameSolution:
    displacements: dict[str, tuple[float, float, float]]
    reactions: dict[str, tuple[float, float, float]]
    element_forces: dict[str, dict[str, float]]
    free_dof_count: int
    max_free_dof_residual_n: float
    global_fx_closure_n: float
    global_fz_closure_n: float
    global_my_closure_nm: float


def _hss_section_props(b_m: float, t_m: float) -> tuple[float, float, float, float]:
    """Return (area_m2, inertia_m4, elastic_section_modulus_m3, radius_of_gyration_m)."""
    b_in = b_m - 2.0 * t_m
    if b_in <= 0.0:
        raise ConfigError(f"invalid HSS section: b={b_m}, t={t_m}")
    area = b_m * b_m - b_in * b_in
    inertia = (b_m**4 - b_in**4) / 12.0
    sec_mod = inertia / (0.5 * b_m)
    r_gyr = math.sqrt(inertia / area)
    return area, inertia, sec_mod, r_gyr


def _aisc_e3_nominal_compression_n(
    *,
    area_m2: float,
    r_gyr_m: float,
    eff_length_m: float,
    steel_e_pa: float,
    steel_fy_pa: float,
) -> float:
    """Compute AISC 360 E3 nominal flexural buckling compression strength Pn [N]."""
    kl_r = eff_length_m / r_gyr_m
    fe_pa = (math.pi**2 * steel_e_pa) / (kl_r**2)
    limit = 4.71 * math.sqrt(steel_e_pa / steel_fy_pa)
    if kl_r <= limit:
        fcr_pa = (0.658 ** (steel_fy_pa / fe_pa)) * steel_fy_pa
    else:
        fcr_pa = 0.877 * fe_pa
    return fcr_pa * area_m2


def aisc_h1_interaction(pr_n: float, pc_n: float, mr_nm: float, mc_nm: float) -> tuple[float, str]:
    """Evaluate AISC 360-16 Eq. H1-1a / H1-1b combined axial-flexural interaction ratio."""
    if pr_n < 0.0 or mr_nm < 0.0:
        raise ConfigError("aisc_h1_interaction requires non-negative demand magnitudes Pr and Mr")
    if pc_n <= 0.0 or mc_nm <= 0.0:
        raise ConfigError("aisc_h1_interaction requires positive capacities Pc and Mc")
    pr_ratio = pr_n / pc_n
    mr_ratio = mr_nm / mc_nm
    if pr_ratio >= 0.2:
        return pr_ratio + (8.0 / 9.0) * mr_ratio, "H1-1a"
    return (pr_ratio / 2.0) + mr_ratio, "H1-1b"


def _local_stiffness_matrix(elem: FrameElement, length_m: float) -> list[list[float]]:
    a = elem.elastic_modulus_pa * elem.area_m2 / length_m
    k = [[0.0] * 6 for _ in range(6)]
    k[0][0] = a
    k[0][3] = -a
    k[3][0] = -a
    k[3][3] = a
    if elem.element_type == "frame":
        ei = elem.elastic_modulus_pa * elem.inertia_m4
        b1 = 12.0 * ei / (length_m**3)
        b2 = 6.0 * ei / (length_m**2)
        b3 = 4.0 * ei / length_m
        b4 = 2.0 * ei / length_m
        k[1][1] = b1
        k[1][2] = b2
        k[1][4] = -b1
        k[1][5] = b2
        k[2][1] = b2
        k[2][2] = b3
        k[2][4] = -b2
        k[2][5] = b4
        k[4][1] = -b1
        k[4][2] = -b2
        k[4][4] = b1
        k[4][5] = -b2
        k[5][1] = b2
        k[5][2] = b4
        k[5][4] = -b2
        k[5][5] = b3
    elif elem.element_type != "truss":
        raise ConfigError(f"unsupported frame element_type: {elem.element_type!r}")
    return k


def _transform_matrix(cos_a: float, sin_a: float) -> list[list[float]]:
    t = [[0.0] * 6 for _ in range(6)]
    for off in (0, 3):
        t[off + 0][off + 0] = cos_a
        t[off + 0][off + 1] = sin_a
        t[off + 1][off + 0] = -sin_a
        t[off + 1][off + 1] = cos_a
        t[off + 2][off + 2] = 1.0
    return t


def _matmul6(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    out = [[0.0] * 6 for _ in range(6)]
    for i in range(6):
        ai = a[i]
        oi = out[i]
        for k in range(6):
            aik = ai[k]
            if aik == 0.0:
                continue
            bk = b[k]
            for j in range(6):
                oi[j] += aik * bk[j]
    return out


def _transpose6(m: list[list[float]]) -> list[list[float]]:
    return [[m[j][i] for j in range(6)] for i in range(6)]


def _matvec6(m: list[list[float]], v: list[float]) -> list[float]:
    return [sum(m[i][j] * v[j] for j in range(6)) for i in range(6)]


def _solve_linear_system(a_in: list[list[float]], b_in: list[float]) -> list[float]:
    """Solve A x = b via Gaussian elimination with scaled partial pivoting (pure stdlib)."""
    n = len(b_in)
    if n == 0:
        return []
    a = [row[:] for row in a_in]
    b = b_in[:]
    scales = [max((abs(val) for val in row), default=0.0) for row in a]
    if any(s == 0.0 for s in scales):
        raise ConfigError("singular stiffness matrix: zero row encountered")

    for col in range(n):
        best_row = col
        best_ratio = -1.0
        for r in range(col, n):
            ratio = abs(a[r][col]) / scales[r]
            if ratio > best_ratio:
                best_ratio = ratio
                best_row = r
        if best_ratio < 1e-15 or abs(a[best_row][col]) < 1e-15:
            raise ConfigError(f"singular or ill-conditioned stiffness matrix at pivot {col}")
        if best_row != col:
            a[col], a[best_row] = a[best_row], a[col]
            b[col], b[best_row] = b[best_row], b[col]
            scales[col], scales[best_row] = scales[best_row], scales[col]
        pivot = a[col][col]
        row_col = a[col]
        for r in range(col + 1, n):
            factor = a[r][col] / pivot
            if factor == 0.0:
                continue
            row_r = a[r]
            row_r[col] = 0.0
            for j in range(col + 1, n):
                row_r[j] -= factor * row_col[j]
            b[r] -= factor * b[col]

    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        acc = b[r]
        row_r = a[r]
        for j in range(r + 1, n):
            acc -= row_r[j] * x[j]
        x[r] = acc / row_r[r]
        if not math.isfinite(x[r]):
            raise ConfigError("non-finite displacement produced by frame solver")
    return x


def solve_2d_frame(
    nodes: list[FrameNode],
    elements: list[FrameElement],
    supports: list[FrameSupport],
    loads: list[FrameLoad],
) -> FrameSolution:
    """Assemble and solve a 2D Euler-Bernoulli plane-frame/truss direct-stiffness system."""
    if not nodes or not elements:
        raise ConfigError("2D frame requires non-empty nodes and elements")
    node_idx: dict[str, int] = {}
    for idx, node in enumerate(nodes):
        if node.node_id in node_idx:
            raise ConfigError(f"duplicate frame node: {node.node_id}")
        node_idx[node.node_id] = idx

    ndof = 3 * len(nodes)
    k_global = [[0.0] * ndof for _ in range(ndof)]
    elem_cache: list[tuple[FrameElement, list[int], list[list[float]], list[list[float]]]] = []

    seen_elems: set[str] = set()
    for elem in elements:
        if elem.element_id in seen_elems:
            raise ConfigError(f"duplicate frame element: {elem.element_id}")
        seen_elems.add(elem.element_id)
        if elem.node_i not in node_idx or elem.node_j not in node_idx:
            raise ConfigError(f"element {elem.element_id} references unknown node")
        ni = nodes[node_idx[elem.node_i]]
        nj = nodes[node_idx[elem.node_j]]
        dx = nj.x_m - ni.x_m
        dz = nj.z_m - ni.z_m
        length = math.hypot(dx, dz)
        if length <= 1e-12:
            raise ConfigError(f"element {elem.element_id} has zero length")
        cos_a = dx / length
        sin_a = dz / length
        k_loc = _local_stiffness_matrix(elem, length)
        t_mat = _transform_matrix(cos_a, sin_a)
        k_e = _matmul6(_transpose6(t_mat), _matmul6(k_loc, t_mat))

        i0 = 3 * node_idx[elem.node_i]
        j0 = 3 * node_idx[elem.node_j]
        dof_map = [i0, i0 + 1, i0 + 2, j0, j0 + 1, j0 + 2]
        for r in range(6):
            gr = dof_map[r]
            kr = k_global[gr]
            ker = k_e[r]
            for c in range(6):
                kr[dof_map[c]] += ker[c]
        elem_cache.append((elem, dof_map, k_loc, t_mat))

    fixed_dofs: set[int] = set()
    for sup in supports:
        if sup.node_id not in node_idx:
            raise ConfigError(f"support references unknown node: {sup.node_id}")
        base = 3 * node_idx[sup.node_id]
        if sup.fix_ux:
            fixed_dofs.add(base)
        if sup.fix_uz:
            fixed_dofs.add(base + 1)
        if sup.fix_ry:
            fixed_dofs.add(base + 2)

    f_global = [0.0] * ndof
    for ld in loads:
        if ld.node_id not in node_idx:
            raise ConfigError(f"load references unknown node: {ld.node_id}")
        base = 3 * node_idx[ld.node_id]
        f_global[base] += ld.fx_n
        f_global[base + 1] += ld.fz_n
        f_global[base + 2] += ld.my_nm

    free_dofs = [d for d in range(ndof) if d not in fixed_dofs]
    if not free_dofs:
        raise ConfigError("2D frame has zero free degrees of freedom")

    k_ff = [[k_global[r][c] for c in free_dofs] for r in free_dofs]
    f_f = [f_global[r] for r in free_dofs]
    u_f = _solve_linear_system(k_ff, f_f)

    u_global = [0.0] * ndof
    for idx_f, dof in enumerate(free_dofs):
        u_global[dof] = u_f[idx_f]

    # Full internal force vector Ku and reaction vector R = Ku - F
    ku = [sum(k_global[r][c] * u_global[c] for c in range(ndof)) for r in range(ndof)]
    r_vec = [ku[d] - f_global[d] for d in range(ndof)]
    max_free_residual = max((abs(r_vec[d]) for d in free_dofs), default=0.0)

    displacements: dict[str, tuple[float, float, float]] = {}
    reactions: dict[str, tuple[float, float, float]] = {}
    sum_fx = 0.0
    sum_fz = 0.0
    sum_my = 0.0
    for idx, node in enumerate(nodes):
        b = 3 * idx
        displacements[node.node_id] = (u_global[b], u_global[b + 1], u_global[b + 2])
        rx = r_vec[b] if b in fixed_dofs else 0.0
        rz = r_vec[b + 1] if (b + 1) in fixed_dofs else 0.0
        rm = r_vec[b + 2] if (b + 2) in fixed_dofs else 0.0
        if (b in fixed_dofs) or ((b + 1) in fixed_dofs) or ((b + 2) in fixed_dofs):
            reactions[node.node_id] = (rx, rz, rm)
        fx_tot = f_global[b] + rx
        fz_tot = f_global[b + 1] + rz
        my_tot = f_global[b + 2] + rm
        sum_fx += fx_tot
        sum_fz += fz_tot
        sum_my += my_tot + (node.x_m * fz_tot) - (node.z_m * fx_tot)

    element_forces: dict[str, dict[str, float]] = {}
    for elem, dof_map, k_loc, t_mat in elem_cache:
        d_glob = [u_global[d] for d in dof_map]
        d_loc = _matvec6(t_mat, d_glob)
        f_loc = _matvec6(k_loc, d_loc)
        element_forces[elem.element_id] = {
            "axial_compression_n": f_loc[0],
            "axial_abs_n": abs(f_loc[0]),
            "shear_i_n": f_loc[1],
            "moment_i_nm": f_loc[2],
            "shear_j_n": f_loc[4],
            "moment_j_nm": f_loc[5],
            "max_shear_n": max(abs(f_loc[1]), abs(f_loc[4])),
            "max_moment_nm": max(abs(f_loc[2]), abs(f_loc[5])),
        }

    return FrameSolution(
        displacements=displacements,
        reactions=reactions,
        element_forces=element_forces,
        free_dof_count=len(free_dofs),
        max_free_dof_residual_n=max_free_residual,
        global_fx_closure_n=abs(sum_fx),
        global_fz_closure_n=abs(sum_fz),
        global_my_closure_nm=abs(sum_my),
    )


def _evaluate_portal_case(
    *,
    case_id: str,
    configuration_label: str,
    bracing_mode: str,
    levels: int,
    bays: int,
    bay_pitch_m: float,
    tier_elevations_m: tuple[float, ...],
    col_b_m: float,
    col_t_m: float,
    mech: MpgMechanicsInput,
) -> dict[str, Any]:
    """Build and solve one 2D portal-frame configuration (unbraced sway or diagonally braced)."""
    braced = bracing_mode == "diagonally_braced"
    g = STANDARD_GRAVITY_MPS2
    col_area, col_i, col_s, col_r = _hss_section_props(col_b_m, col_t_m)
    brace_area, brace_i, _, brace_r = _hss_section_props(_BRACE_OUTER_M, _BRACE_WALL_M)

    col_label = f"HSS {col_b_m * 1000.0:.0f}x{col_b_m * 1000.0:.0f}x{col_t_m * 1000.0:.1f}"
    total_h = tier_elevations_m[-1]
    total_w = bays * bay_pitch_m
    num_cols = bays + 1
    num_tiers = len(tier_elevations_m)  # includes base level 0 and top level

    nodes: list[FrameNode] = []
    for t_idx, z_m in enumerate(tier_elevations_m):
        for c_idx in range(num_cols):
            nodes.append(FrameNode(f"N_L{t_idx}_C{c_idx}", c_idx * bay_pitch_m, z_m))

    elements: list[FrameElement] = []
    elem_lengths: dict[str, float] = {}
    # Vertical columns through every tier interval
    for t_idx in range(num_tiers - 1):
        dz = tier_elevations_m[t_idx + 1] - tier_elevations_m[t_idx]
        for c_idx in range(num_cols):
            eid = f"COL_S{t_idx}_C{c_idx}"
            elements.append(
                FrameElement(
                    eid,
                    f"N_L{t_idx}_C{c_idx}",
                    f"N_L{t_idx + 1}_C{c_idx}",
                    col_area,
                    col_i,
                    mech.steel_e_pa,
                    "frame",
                    "column",
                )
            )
            elem_lengths[eid] = dz

    # Top overhead header beam across all bays (always present)
    top_t = num_tiers - 1
    for b_idx in range(bays):
        eid = f"HDR_B{b_idx}"
        elements.append(
            FrameElement(
                eid,
                f"N_L{top_t}_C{b_idx}",
                f"N_L{top_t}_C{b_idx + 1}",
                col_area,
                col_i,
                mech.steel_e_pa,
                "frame",
                "beam",
            )
        )
        elem_lengths[eid] = bay_pitch_m

    # Braced mode adds intermediate rear-plane horizontal sway tie girders + diagonal X-bracing
    if braced:
        for t_idx in range(1, top_t):
            for b_idx in range(bays):
                eid = f"TIE_L{t_idx}_B{b_idx}"
                elements.append(
                    FrameElement(
                        eid,
                        f"N_L{t_idx}_C{b_idx}",
                        f"N_L{t_idx}_C{b_idx + 1}",
                        col_area,
                        col_i,
                        mech.steel_e_pa,
                        "frame",
                        "beam",
                    )
                )
                elem_lengths[eid] = bay_pitch_m
        # Diagonal X-bracing in rear plane: outer bays on 3-bay gantry (bays 0 & 2), all bays on 2-bay tower
        braced_bays = (0, bays - 1) if bays >= 3 else tuple(range(bays))
        for t_idx in range(num_tiers - 1):
            dz = tier_elevations_m[t_idx + 1] - tier_elevations_m[t_idx]
            diag_len = math.hypot(bay_pitch_m, dz)
            for b_idx in braced_bays:
                e1 = f"BRC_S{t_idx}_B{b_idx}_A"
                e2 = f"BRC_S{t_idx}_B{b_idx}_B"
                elements.append(
                    FrameElement(
                        e1,
                        f"N_L{t_idx}_C{b_idx}",
                        f"N_L{t_idx + 1}_C{b_idx + 1}",
                        brace_area,
                        brace_i,
                        mech.steel_e_pa,
                        "truss",
                        "brace",
                    )
                )
                elements.append(
                    FrameElement(
                        e2,
                        f"N_L{t_idx}_C{b_idx + 1}",
                        f"N_L{t_idx + 1}_C{b_idx}",
                        brace_area,
                        brace_i,
                        mech.steel_e_pa,
                        "truss",
                        "brace",
                    )
                )
                elem_lengths[e1] = diag_len
                elem_lengths[e2] = diag_len

    supports = [FrameSupport(f"N_L0_C{c_idx}", True, True, True) for c_idx in range(num_cols)]

    # Gravity + seismic weight per node on one governing portal plane (2 parallel planes carry garage)
    stall_mass_kg = mech.max_vehicle_mass_kg + mech.pallet_steel_mass_kg
    # Governing plane carries half the stall weight multiplied by eccentric axle distribution factor
    stall_gravity_per_plane_n = 0.5 * stall_mass_kg * g * mech.eccentric_load_factor
    # Seismic inertial weight per plane uses unfactored tributary mass (half garage per plane)
    stall_seismic_weight_per_plane_n = 0.5 * stall_mass_kg * g

    nodal_fz: dict[str, float] = {n.node_id: 0.0 for n in nodes}
    nodal_seismic_w: dict[str, float] = {n.node_id: 0.0 for n in nodes}

    # Upper loaded parking tiers: levels 1 .. (levels - 1) map to tier indices 1 .. (num_tiers - 2)
    # Wait: for 2L x 3B (tier_elevations = (0.0, 2.11, 4.40)), elevated vehicles rest at tier index 1 (z=2.11 m).
    # For 4L x 2B (tier_elevations = (0.0, 2.10, 4.20, 6.30, 8.40)), elevated vehicles rest at tiers 1, 2, 3.
    loaded_tier_indices = tuple(range(1, levels))
    for t_idx in loaded_tier_indices:
        for b_idx in range(bays):
            left_n = f"N_L{t_idx}_C{b_idx}"
            right_n = f"N_L{t_idx}_C{b_idx + 1}"
            nodal_fz[left_n] -= 0.5 * stall_gravity_per_plane_n
            nodal_fz[right_n] -= 0.5 * stall_gravity_per_plane_n
            nodal_seismic_w[left_n] += 0.5 * stall_seismic_weight_per_plane_n
            nodal_seismic_w[right_n] += 0.5 * stall_seismic_weight_per_plane_n

    # Distribute frame element self-weight (steel density * area * length * g) equally to element end nodes
    for elem in elements:
        w_elem_n = elem.area_m2 * elem_lengths[elem.element_id] * mech.steel_density_kg_m3 * g
        nodal_fz[elem.node_i] -= 0.5 * w_elem_n
        nodal_fz[elem.node_j] -= 0.5 * w_elem_n
        if not elem.node_i.startswith("N_L0_"):
            nodal_seismic_w[elem.node_i] += 0.5 * w_elem_n
        if not elem.node_j.startswith("N_L0_"):
            nodal_seismic_w[elem.node_j] += 0.5 * w_elem_n

    # Compare total seismic base shear vs. total wind lateral load on one portal plane
    seismic_base_shear_n = sum(mech.lateral_seismic_g * w for w in nodal_seismic_w.values())
    wind_base_shear_n = 0.5 * mech.wind_pressure_pa * total_h * total_w
    governing_lateral = "seismic" if seismic_base_shear_n >= wind_base_shear_n else "wind"

    nodal_fx: dict[str, float] = {n.node_id: 0.0 for n in nodes}
    if governing_lateral == "seismic":
        for nid, w_n in nodal_seismic_w.items():
            nodal_fx[nid] += mech.lateral_seismic_g * w_n
    else:
        # Distribute wind force to windward column (C0) nodes by tributary height
        for t_idx in range(1, num_tiers):
            z_below = tier_elevations_m[t_idx - 1]
            z_cur = tier_elevations_m[t_idx]
            z_above = tier_elevations_m[t_idx + 1] if (t_idx + 1) < num_tiers else z_cur
            trib_h = 0.5 * (z_cur - z_below) + 0.5 * (z_above - z_cur)
            nodal_fx[f"N_L{t_idx}_C0"] += 0.5 * mech.wind_pressure_pa * trib_h * total_w

    loads = [
        FrameLoad(nid, fx_n=nodal_fx[nid], fz_n=nodal_fz[nid], my_nm=0.0)
        for nid in nodal_fz
        if nodal_fx[nid] != 0.0 or nodal_fz[nid] != 0.0
    ]

    sol = solve_2d_frame(nodes, elements, supports, loads)

    # Story lateral drift summary
    story_drifts: list[dict[str, Any]] = []
    prev_ux_m = 0.0
    max_drift_m = 0.0
    for t_idx in range(1, num_tiers):
        z_m = tier_elevations_m[t_idx]
        dz = z_m - tier_elevations_m[t_idx - 1]
        level_ux_m = max(abs(sol.displacements[f"N_L{t_idx}_C{c_idx}"][0]) for c_idx in range(num_cols))
        interstory_m = abs(level_ux_m - prev_ux_m)
        max_drift_m = max(max_drift_m, level_ux_m)
        story_drifts.append(
            {
                "level": t_idx,
                "elevation_m": round(z_m, 3),
                "lateralDisplacement_mm": round(level_ux_m * 1000.0, 4),
                "interstoryDrift_mm": round(interstory_m * 1000.0, 4),
                "interstoryDriftRatio": round(interstory_m / dz, 6),
            }
        )
        prev_ux_m = level_ux_m

    drift_ratio = max_drift_m / total_h
    drift_denom = (total_h / max_drift_m) if max_drift_m > 0.0 else 1e9

    # Member force envelopes and AISC 360 H1-1a / H1-1b axial-flexural interaction screen
    max_col_comp_n = 0.0
    max_col_moment_nm = 0.0
    max_beam_moment_nm = 0.0
    max_brace_axial_n = 0.0

    gov_ir = -1.0
    gov_eq = "H1-1b"
    gov_member = ""
    gov_pr_ratio = 0.0
    gov_mr_ratio = 0.0

    phi_mc_col_nm = _PHI_FLEXURE * col_s * mech.steel_fy_pa
    phi_pt_col_n = _PHI_COMPRESSION * col_area * mech.steel_fy_pa
    phi_pt_brace_n = _PHI_COMPRESSION * brace_area * mech.steel_fy_pa

    for elem in elements:
        ef = sol.element_forces[elem.element_id]
        pr_comp = ef["axial_compression_n"]
        pr_abs = ef["axial_abs_n"]
        mr_abs = ef["max_moment_nm"]
        elem_len = elem_lengths[elem.element_id]

        if elem.role == "column":
            max_col_comp_n = max(max_col_comp_n, max(0.0, pr_comp))
            max_col_moment_nm = max(max_col_moment_nm, mr_abs)
            # Effective length: K=1.0 on story height for diagonally braced frame, K=2.0 on full height for unbraced sway
            kl_m = (mech.col_effective_k * elem_len) if braced else (mech.col_sway_k * total_h)
            pc_n = (
                _PHI_COMPRESSION
                * _aisc_e3_nominal_compression_n(
                    area_m2=col_area,
                    r_gyr_m=col_r,
                    eff_length_m=kl_m,
                    steel_e_pa=mech.steel_e_pa,
                    steel_fy_pa=mech.steel_fy_pa,
                )
                if pr_comp >= 0.0
                else phi_pt_col_n
            )
            ir, eq_name = aisc_h1_interaction(pr_abs, pc_n, mr_abs, phi_mc_col_nm)
            if ir > gov_ir:
                gov_ir = ir
                gov_eq = eq_name
                gov_member = elem.element_id
                gov_pr_ratio = pr_abs / pc_n
                gov_mr_ratio = mr_abs / phi_mc_col_nm
        elif elem.role == "beam":
            max_beam_moment_nm = max(max_beam_moment_nm, mr_abs)
            pc_n = (
                _PHI_COMPRESSION
                * _aisc_e3_nominal_compression_n(
                    area_m2=col_area,
                    r_gyr_m=col_r,
                    eff_length_m=elem_len,
                    steel_e_pa=mech.steel_e_pa,
                    steel_fy_pa=mech.steel_fy_pa,
                )
                if pr_comp >= 0.0
                else phi_pt_col_n
            )
            ir, eq_name = aisc_h1_interaction(pr_abs, pc_n, mr_abs, phi_mc_col_nm)
            if ir > gov_ir:
                gov_ir = ir
                gov_eq = eq_name
                gov_member = elem.element_id
                gov_pr_ratio = pr_abs / pc_n
                gov_mr_ratio = mr_abs / phi_mc_col_nm
        else:
            max_brace_axial_n = max(max_brace_axial_n, pr_abs)
            pc_brace_n = (
                _PHI_COMPRESSION
                * _aisc_e3_nominal_compression_n(
                    area_m2=brace_area,
                    r_gyr_m=brace_r,
                    eff_length_m=elem_len,
                    steel_e_pa=mech.steel_e_pa,
                    steel_fy_pa=mech.steel_fy_pa,
                )
                if pr_comp >= 0.0
                else phi_pt_brace_n
            )
            ir_brace = pr_abs / pc_brace_n
            if ir_brace > gov_ir:
                gov_ir = ir_brace
                gov_eq = "H1-1a" if ir_brace >= 0.2 else "H1-1b"
                gov_member = elem.element_id
                gov_pr_ratio = ir_brace
                gov_mr_ratio = 0.0

    # Baseplate support reaction envelope (Fz reaction > 0 = upward compression support; Fz < 0 = anchor uplift tension)
    max_comp_rxn = max((max(0.0, rz) for _, rz, _ in sol.reactions.values()), default=0.0)
    max_uplift_rxn = max((max(0.0, -rz) for _, rz, _ in sol.reactions.values()), default=0.0)
    max_shear_rxn = max((abs(rx) for rx, _, _ in sol.reactions.values()), default=0.0)
    max_moment_rxn = max((abs(rm) for _, _, rm in sol.reactions.values()), default=0.0)

    eq_verified = (
        sol.max_free_dof_residual_n < 1e-7
        and sol.global_fx_closure_n < 1e-6
        and sol.global_fz_closure_n < 1e-6
        and sol.global_my_closure_nm < 1e-5
    )

    total_gravity_n = sum(-fz for fz in nodal_fz.values())
    total_lateral_n = sum(fx for fx in nodal_fx.values())

    return {
        "caseId": case_id,
        "configurationLabel": configuration_label,
        "bracingMode": bracing_mode,
        "levels": levels,
        "bays": bays,
        "columnSectionLabel": col_label,
        "braceSectionLabel": _BRACE_SECTION_LABEL if braced else "NONE",
        "totalHeight_m": round(total_h, 3),
        "totalWidth_m": round(total_w, 3),
        "nodeCount": len(nodes),
        "elementCount": len(elements),
        "freeDofCount": sol.free_dof_count,
        "governingLateralSource": governing_lateral,
        "seismicBaseShearPerPlane_N": round(seismic_base_shear_n, 2),
        "windBaseShearPerPlane_N": round(wind_base_shear_n, 2),
        "appliedTotalGravityPerPlane_N": round(total_gravity_n, 2),
        "appliedTotalLateralPerPlane_N": round(total_lateral_n, 2),
        "maxLateralDrift_mm": round(max_drift_m * 1000.0, 4),
        "driftRatio": round(drift_ratio, 6),
        "driftDenominator": round(drift_denom, 1),
        "meetsHOver400DriftScreen": drift_ratio <= (1.0 / 400.0),
        "meetsHOver200DriftScreen": drift_ratio <= (1.0 / 200.0),
        "storyDrifts": story_drifts,
        "maxColumnAxialCompression_N": round(max_col_comp_n, 2),
        "maxColumnBendingMoment_Nm": round(max_col_moment_nm, 2),
        "maxBeamBendingMoment_Nm": round(max_beam_moment_nm, 2),
        "maxBraceAxialForce_N": round(max_brace_axial_n, 2),
        "governingAiscInteractionRatio": round(gov_ir, 4),
        "governingAiscEquation": gov_eq,
        "governingMemberId": gov_member,
        "governingMemberPrOverPc": round(gov_pr_ratio, 4),
        "governingMemberMrOverMc": round(gov_mr_ratio, 4),
        "meetsAiscInteractionScreen": gov_ir <= 1.0,
        "baseplateReactionEnvelope": {
            "maxVerticalCompression_N": round(max_comp_rxn, 2),
            "maxVerticalUplift_N": round(max_uplift_rxn, 2),
            "maxHorizontalShear_N": round(max_shear_rxn, 2),
            "maxBaseMoment_Nm": round(max_moment_rxn, 2),
            "supportCount": len(supports),
        },
        "equilibriumCheck": {
            "maxFreeDofResidual_N": float(f"{sol.max_free_dof_residual_n:.3e}"),
            "globalFxClosure_N": float(f"{sol.global_fx_closure_n:.3e}"),
            "globalFzClosure_N": float(f"{sol.global_fz_closure_n:.3e}"),
            "globalMyClosure_Nm": float(f"{sol.global_my_closure_nm:.3e}"),
            "equilibriumVerified": eq_verified,
        },
    }


def _fault_move_allowed(
    src_cell: tuple[int, int],
    dst_cell: tuple[int, int],
    move_kind: MoveKind,
    fault_bay: int | None,
    fault_mode: str | None,
) -> bool:
    """Return True iff move (src -> dst) obeys the injected single-bay mechanical fault."""
    if fault_bay is None or fault_mode is None:
        return True
    sr, sc = src_cell
    dr, dc = dst_cell
    is_vertical = move_kind in (MoveKind.LIFT_UP, MoveKind.LIFT_DOWN)
    is_horizontal = move_kind in (MoveKind.SHUTTLE_LEFT, MoveKind.SHUTTLE_RIGHT)

    if fault_mode in ("LIFT_LOCKOUT", "COMBINED_BAY_IMMOBILIZED"):
        if is_vertical and (sc == fault_bay or dc == fault_bay):
            return False
    if fault_mode in ("SHUTTLE_JAM", "COMBINED_BAY_IMMOBILIZED"):
        # Ground-level horizontal shuttle carriage jam in fault_bay blocks entry/exit at (0, fault_bay)
        if is_horizontal and (sr == 0 or dr == 0) and (sc == fault_bay or dc == fault_bay):
            return False
    return True


def _plan_fault_constrained_evacuation(
    grid: tuple[tuple[str | None, ...], ...],
    target_cell: tuple[int, int],
    scenario: MpgSimInput,
    fault_bay: int | None,
    fault_mode: str | None,
) -> tuple[bool, tuple[tuple[tuple[int, int], tuple[int, int], MoveKind, float], ...], float]:
    """Exact Dijkstra/BFS shortest-move evacuation of target pallet to ground level 0 under fault."""
    cfg = scenario.config
    levels = cfg.levels
    bays = cfg.bays
    slide_set = set(cfg.horizontal_slide_levels)

    if target_cell[0] == 0:
        return True, (), 0.0

    empty_cells = tuple(
        sorted(
            (lvl, bay)
            for lvl in range(levels)
            for bay in range(bays)
            if grid[lvl][bay] is None
        )
    )
    if not empty_cells:
        return False, (), 0.0

    shuttle_t = _shuttle_kinematics(cfg, cfg.pallet_steel_mass_kg)["duration_s"]
    vert_t = (cfg.lift_stroke_m / cfg.lift_velocity_mps) + cfg.interlock_latch_overhead_s

    start_state = (empty_cells, target_cell)
    pq: list[tuple[int, float, tuple[tuple[tuple[int, int], ...], tuple[int, int]]]] = [
        (0, 0.0, start_state)
    ]
    best_cost: dict[tuple[tuple[tuple[int, int], ...], tuple[int, int]], tuple[int, float]] = {
        start_state: (0, 0.0)
    }
    parent: dict[
        tuple[tuple[tuple[int, int], ...], tuple[int, int]],
        tuple[
            tuple[tuple[tuple[int, int], ...], tuple[int, int]],
            tuple[int, int],
            tuple[int, int],
            MoveKind,
            float,
        ],
    ] = {}
    goal_state: tuple[tuple[tuple[int, int], ...], tuple[int, int]] | None = None

    while pq:
        mc, t_acc, state = heapq.heappop(pq)
        if best_cost.get(state) != (mc, t_acc):
            continue
        empties, t_cell = state
        if t_cell[0] == 0:
            goal_state = state
            break
        empty_set = set(empties)
        for e_idx, (er, ec) in enumerate(empties):
            candidates: list[tuple[int, int, MoveKind, float]] = []
            if er in slide_set:
                if ec - 1 >= 0 and (er, ec - 1) not in empty_set:
                    candidates.append((er, ec - 1, MoveKind.SHUTTLE_RIGHT, shuttle_t))
                if ec + 1 < bays and (er, ec + 1) not in empty_set:
                    candidates.append((er, ec + 1, MoveKind.SHUTTLE_LEFT, shuttle_t))
            if er - 1 >= 0 and (er - 1, ec) not in empty_set:
                candidates.append((er - 1, ec, MoveKind.LIFT_UP, vert_t))
            if er + 1 < levels and (er + 1, ec) not in empty_set:
                candidates.append((er + 1, ec, MoveKind.LIFT_DOWN, vert_t))

            for sr, sc, mkind, dt_est in candidates:
                if not _fault_move_allowed((sr, sc), (er, ec), mkind, fault_bay, fault_mode):
                    continue
                new_empties_list = list(empties)
                new_empties_list[e_idx] = (sr, sc)
                new_empties = tuple(sorted(new_empties_list))
                new_t_cell = (er, ec) if (sr, sc) == t_cell else t_cell
                nxt_state = (new_empties, new_t_cell)
                nxt_cost = (mc + 1, round(t_acc + dt_est, 6))
                prev = best_cost.get(nxt_state)
                if prev is None or nxt_cost < prev:
                    best_cost[nxt_state] = nxt_cost
                    parent[nxt_state] = (state, (sr, sc), (er, ec), mkind, dt_est)
                    heapq.heappush(pq, (nxt_cost[0], nxt_cost[1], nxt_state))

    if goal_state is None:
        return False, (), 0.0

    _, final_t = best_cost[goal_state]
    steps: list[tuple[tuple[int, int], tuple[int, int], MoveKind, float]] = []
    cur = goal_state
    while cur != start_state:
        prev_st, src_c, dst_c, mkind, dt_est = parent[cur]
        steps.append((src_c, dst_c, mkind, dt_est))
        cur = prev_st
    steps.reverse()

    # Safety-verify replay on full pallet grid: zero occupancy or fault-constraint violations
    sim_grid = [list(row) for row in grid]
    target_pid = sim_grid[target_cell[0]][target_cell[1]]
    if target_pid is None:
        raise ConfigError("internal degraded recovery invariant violation: empty target cell")
    for src_c, dst_c, mkind, _ in steps:
        if not _fault_move_allowed(src_c, dst_c, mkind, fault_bay, fault_mode):
            raise ConfigError("internal degraded recovery invariant violation: faulted move emitted")
        sr, sc = src_c
        dr, dc = dst_c
        moved = sim_grid[sr][sc]
        if moved is None or sim_grid[dr][dc] is not None:
            raise ConfigError("internal degraded recovery invariant violation: mutual exclusion breached")
        if mkind in (MoveKind.SHUTTLE_LEFT, MoveKind.SHUTTLE_RIGHT) and sr not in slide_set:
            raise ConfigError("internal degraded recovery invariant violation: illegal horizontal slide level")
        sim_grid[dr][dc] = moved
        sim_grid[sr][sc] = None

    if target_pid not in sim_grid[0]:
        raise ConfigError("internal degraded recovery invariant violation: target did not reach level 0")

    return True, tuple(steps), final_t


def analyze_degraded_single_bay_recovery(scenario: MpgSimInput) -> dict[str, Any]:
    """Run exact single-bay fault recovery BFS across all bays and all 3 physical failure modes."""
    cfg = scenario.config
    grid_mut: list[list[str | None]] = [[None for _ in range(cfg.bays)] for _ in range(cfg.levels)]
    parked_slots: list[tuple[str, str, int, int]] = []
    for slot in scenario.initial_slots:
        grid_mut[slot.level][slot.bay] = slot.pallet_id
        if slot.vehicle is not None:
            parked_slots.append((slot.vehicle.vehicle_id, slot.pallet_id, slot.level, slot.bay))
    parked_slots.sort(key=lambda item: (item[2], item[3], item[0]))
    grid = tuple(tuple(row) for row in grid_mut)

    # Baseline unfaulted reachability
    baseline_evacuable = 0
    baseline_max_moves = 0
    for _, _, lvl, bay in parked_slots:
        ok, steps, _ = _plan_fault_constrained_evacuation(grid, (lvl, bay), scenario, None, None)
        if ok:
            baseline_evacuable += 1
            baseline_max_moves = max(baseline_max_moves, len(steps))

    cases: list[dict[str, Any]] = []
    worst_tuple: tuple[int, int, int, str] | None = None  # (-trapped, bay, mode_idx, mode)

    for fault_bay in range(cfg.bays):
        for mode_idx, fault_mode in enumerate(FAULT_MODES):
            evacuable_ids: list[str] = []
            trapped_ids: list[str] = []
            max_moves = 0
            max_time_s = 0.0
            vehicle_results: list[dict[str, Any]] = []

            for veh_id, pal_id, lvl, bay in parked_slots:
                ok, steps, total_t = _plan_fault_constrained_evacuation(
                    grid, (lvl, bay), scenario, fault_bay, fault_mode
                )
                if ok:
                    evacuable_ids.append(veh_id)
                    max_moves = max(max_moves, len(steps))
                    max_time_s = max(max_time_s, total_t)
                    if not steps:
                        path_summary = f"ALREADY_AT_GROUND_L0B{bay}"
                    else:
                        path_summary = " -> ".join(
                            f"{mk.value}(L{sr}B{sc}->L{dr}B{dc})" for (sr, sc), (dr, dc), mk, _ in steps
                        )
                    vehicle_results.append(
                        {
                            "vehicleId": veh_id,
                            "palletId": pal_id,
                            "startLevel": lvl,
                            "startBay": bay,
                            "evacuable": True,
                            "shortestMoves": len(steps),
                            "estimatedRecoveryTime_s": round(total_t, 2),
                            "recoveryPathSummary": path_summary,
                        }
                    )
                else:
                    trapped_ids.append(veh_id)
                    vehicle_results.append(
                        {
                            "vehicleId": veh_id,
                            "palletId": pal_id,
                            "startLevel": lvl,
                            "startBay": bay,
                            "evacuable": False,
                            "shortestMoves": None,
                            "estimatedRecoveryTime_s": None,
                            "recoveryPathSummary": "TRAPPED_REQUIRES_PR-MPG-002_MANUAL_RECOVERY",
                        }
                    )

            evacuable_ids.sort()
            trapped_ids.sort()
            total_veh = len(parked_slots)
            evac_pct = round((100.0 * len(evacuable_ids) / total_veh) if total_veh else 0.0, 2)
            case_obj = {
                "faultBay": fault_bay,
                "faultMode": fault_mode,
                "totalParkedVehicles": total_veh,
                "evacuableCount": len(evacuable_ids),
                "trappedCount": len(trapped_ids),
                "evacuationRate_pct": evac_pct,
                "evacuableVehicleIds": evacuable_ids,
                "trappedVehicleIds": trapped_ids,
                "maxRecoveryMoves": max_moves,
                "maxRecoveryTime_s": round(max_time_s, 2),
                "requiresManualRecoveryProcedure": len(trapped_ids) > 0,
                "vehicleResults": vehicle_results,
            }
            cases.append(case_obj)

            cand = (-len(trapped_ids), fault_bay, mode_idx, fault_mode)
            if worst_tuple is None or cand < worst_tuple:
                worst_tuple = cand

    assert worst_tuple is not None
    worst_trapped = -worst_tuple[0]
    worst_bay = worst_tuple[1]
    worst_mode = worst_tuple[3]
    worst_evac = len(parked_slots) - worst_trapped
    worst_pct = round((100.0 * worst_evac / len(parked_slots)) if parked_slots else 0.0, 2)

    return {
        "scenarioId": scenario.scenario_id,
        "applicationId": scenario.application_id,
        "levels": cfg.levels,
        "bays": cfg.bays,
        "horizontalSlideLevels": list(cfg.horizontal_slide_levels),
        "totalParkedVehicles": len(parked_slots),
        "baselineEvacuableVehicles": baseline_evacuable,
        "baselineMaxRecoveryMoves": baseline_max_moves,
        "worstCaseFaultBay": worst_bay,
        "worstCaseFaultMode": worst_mode,
        "worstCaseEvacuableVehicles": worst_evac,
        "worstCaseTrappedVehicles": worst_trapped,
        "worstCaseEvacuationRate_pct": worst_pct,
        "allRecoverySequencesSafetyVerified": True,
        "cases": cases,
    }


def calculate_mpg_frame(
    mech_model: MpgMechanicsInput,
    dining_scenario: MpgSimInput,
    tower_scenario: MpgSimInput,
) -> dict[str, Any]:
    """Compute complete AN-MPG-006A portal-frame direct-stiffness and degraded recovery result."""
    # 2L x 3B elevations: ground z=0, upper pallet rest z=2.11 m (lift_stroke + 0.06 m rail), top header z=unbracedHeight_m
    z_tier_2l = round(mech_model.lift_stroke_m + 0.06, 4)
    if z_tier_2l >= mech_model.col_unbraced_height_m:
        z_tier_2l = 0.5 * mech_model.col_unbraced_height_m
    elev_2l = (0.0, z_tier_2l, mech_model.col_unbraced_height_m)

    # 4L x 2B elevations: evenly divided across tower_levels up to tower_height_m
    story_h_4l = mech_model.tower_height_m / mech_model.tower_levels
    elev_4l = tuple(round(i * story_h_4l, 4) for i in range(mech_model.tower_levels + 1))

    case_2l_unbraced = _evaluate_portal_case(
        case_id="2L3B_UNBRACED_SWAY",
        configuration_label="2L x 3B Gantry - Unbraced Portal Sway (HSS 180x9.5, H=4.4 m)",
        bracing_mode="unbraced_sway",
        levels=2,
        bays=3,
        bay_pitch_m=mech_model.header_beam_span_m,
        tier_elevations_m=elev_2l,
        col_b_m=mech_model.col_outer_width_m,
        col_t_m=mech_model.col_wall_thickness_m,
        mech=mech_model,
    )
    case_2l_braced = _evaluate_portal_case(
        case_id="2L3B_DIAGONALLY_BRACED",
        configuration_label="2L x 3B Gantry - Rear-Plane Diagonally Braced (HSS 180x9.5 + HSS 80x6.3)",
        bracing_mode="diagonally_braced",
        levels=2,
        bays=3,
        bay_pitch_m=mech_model.header_beam_span_m,
        tier_elevations_m=elev_2l,
        col_b_m=mech_model.col_outer_width_m,
        col_t_m=mech_model.col_wall_thickness_m,
        mech=mech_model,
    )
    case_4l_unbraced = _evaluate_portal_case(
        case_id="4L2B_TOWER_UNBRACED_SWAY",
        configuration_label="4L x 2B Tower - Unbraced Portal Sway (HSS 220x12.7, H=8.4 m)",
        bracing_mode="unbraced_sway",
        levels=mech_model.tower_levels,
        bays=2,
        bay_pitch_m=mech_model.header_beam_span_m,
        tier_elevations_m=elev_4l,
        col_b_m=mech_model.tower_outer_width_m,
        col_t_m=mech_model.tower_wall_thickness_m,
        mech=mech_model,
    )
    case_4l_braced = _evaluate_portal_case(
        case_id="4L2B_TOWER_DIAGONALLY_BRACED",
        configuration_label="4L x 2B Tower - Rear-Plane Diagonally Braced (HSS 220x12.7 + HSS 80x6.3)",
        bracing_mode="diagonally_braced",
        levels=mech_model.tower_levels,
        bays=2,
        bay_pitch_m=mech_model.header_beam_span_m,
        tier_elevations_m=elev_4l,
        col_b_m=mech_model.tower_outer_width_m,
        col_t_m=mech_model.tower_wall_thickness_m,
        mech=mech_model,
    )

    portal_cases = {
        "twoLevelUnbracedSway": case_2l_unbraced,
        "twoLevelBraced": case_2l_braced,
        "fourLevelTowerUnbracedSway": case_4l_unbraced,
        "fourLevelTowerBraced": case_4l_braced,
    }
    max_res_all = max(c["equilibriumCheck"]["maxFreeDofResidual_N"] for c in portal_cases.values())
    all_eq_ok = all(c["equilibriumCheck"]["equilibriumVerified"] for c in portal_cases.values())
    red_2l = case_2l_unbraced["maxLateralDrift_mm"] / max(case_2l_braced["maxLateralDrift_mm"], 1e-9)
    red_4l = case_4l_unbraced["maxLateralDrift_mm"] / max(case_4l_braced["maxLateralDrift_mm"], 1e-9)

    recovery_2l = analyze_degraded_single_bay_recovery(dining_scenario)
    recovery_4l = analyze_degraded_single_bay_recovery(tower_scenario)

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_FRAME_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_FRAME_ANALYSIS_ID,
        "analysisType": MPG_FRAME_ANALYSIS_TYPE,
        "status": MPG_FRAME_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "structuralDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_FRAME_COORDINATE_CONVENTION,
        "mechanicsInputSha256": mech_model.input_sha256,
        "diningScenarioInputSha256": dining_scenario.input_sha256,
        "towerScenarioInputSha256": tower_scenario.input_sha256,
        "traceIds": list(MPG_FRAME_TRACE_IDS),
        "syntheticNotice": MPG_FRAME_SYNTHETIC_NOTICE,
        "portalFrameSummary": {
            "solverMethod": "2D_EULER_BERNOULLI_DIRECT_STIFFNESS_SCALED_PARTIAL_PIVOT",
            "phiCompression": _PHI_COMPRESSION,
            "phiFlexure": _PHI_FLEXURE,
            "allEquilibriumResidualsVerified": all_eq_ok,
            "maxEquilibriumResidualAcrossCases_N": float(f"{max_res_all:.3e}"),
            "twoLevelDriftReductionFactor": round(red_2l, 2),
            "fourLevelTowerDriftReductionFactor": round(red_4l, 2),
            "bracingRequiredForFourLevelHOver400": (
                (not case_4l_unbraced["meetsHOver400DriftScreen"])
                and case_4l_braced["meetsHOver400DriftScreen"]
            ),
        },
        "portalFrameCases": portal_cases,
        "degradedSingleBayRecovery": {
            "faultModes": list(FAULT_MODES),
            "recoveryProcedureRef": "PR-MPG-002",
            "scenarios": {
                "diningRush2L3B": recovery_2l,
                "tower4L2B": recovery_4l,
            },
        },
        "drawingFiles": [MPG_FRAME_DRAWING_FILE],
        "exclusions": list(MPG_FRAME_EXCLUSIONS),
        "limitations": list(MPG_FRAME_LIMITATIONS),
    }


def mpg_frame_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-006A result to deterministic pure-ASCII JSON."""
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    if not text.isascii():
        raise ValueError("AN-MPG-006A JSON output must remain pure ASCII")
    return text


def render_mpg_frame_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render pure-ASCII 3-panel SVG DWG-MPG-06 using strictly Explorer-whitelisted primitives."""
    cases = result["portalFrameCases"]
    c2u = cases["twoLevelUnbracedSway"]
    c2b = cases["twoLevelBraced"]
    c4u = cases["fourLevelTowerUnbracedSway"]
    c4b = cases["fourLevelTowerBraced"]
    ps = result["portalFrameSummary"]
    rec2 = result["degradedSingleBayRecovery"]["scenarios"]["diningRush2L3B"]
    rec4 = result["degradedSingleBayRecovery"]["scenarios"]["tower4L2B"]

    header = _SVG_HEADER if standalone else ""
    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""

    # Panel A: 2L x 3B deflected portal comparison (exaggerated drift curve)
    # Columns at x=80, 185, 290, 395; base y=335, mid y=242, top y=150
    def_2u = min(36.0, max(8.0, c2u["maxLateralDrift_mm"] * 1.4))
    def_2b = min(6.0, max(1.5, c2b["maxLateralDrift_mm"] * 1.4))

    # Panel B: 4L x 2B tower drift bar & story profile
    # Scale drift bars up to max(c4u drift, 25 mm)
    max_bar_mm = max(c4u["maxLateralDrift_mm"], 25.0)
    bar_max_w = 290.0

    def _bar_w(mm: float) -> float:
        return max(3.0, min(bar_max_w, (mm / max_bar_mm) * bar_max_w))

    h400_4l_mm = (c4u["totalHeight_m"] * 1000.0) / 400.0
    h400_x = 640.0 + min(bar_max_w, (h400_4l_mm / max_bar_mm) * bar_max_w)

    # Panel C: Degraded single-bay evacuation heatmap (2L x 3B left + 4L x 2B right)
    heat_lines: list[str] = []
    mode_short = {"LIFT_LOCKOUT": "LIFT LOCK", "SHUTTLE_JAM": "SHUTTLE JAM", "COMBINED_BAY_IMMOBILIZED": "COMBINED"}

    def _cell_color(pct: float) -> tuple[str, str]:
        if pct >= 80.0:
            return "#dcfce7", "#166534"
        if pct >= 60.0:
            return "#fef3c7", "#92400e"
        return "#fee2e2", "#991b1b"

    # Left heatmap: 2L x 3B (3 bays x 3 modes)
    by_2l = {(c["faultBay"], c["faultMode"]): c for c in rec2["cases"]}
    for b_idx in range(3):
        bx = 160 + b_idx * 120
        heat_lines.append(
            f'  <text x="{bx + 54}" y="470" font-size="10" font-weight="bold" fill="#0f172a" text-anchor="middle">BAY {b_idx}</text>'
        )
    for m_idx, mode in enumerate(FAULT_MODES):
        my = 480 + m_idx * 56
        heat_lines.append(
            f'  <text x="148" y="{my + 30}" font-size="10" font-weight="bold" fill="#334155" text-anchor="end">{mode_short[mode]}</text>'
        )
        for b_idx in range(3):
            c = by_2l[(b_idx, mode)]
            fill_c, txt_c = _cell_color(c["evacuationRate_pct"])
            bx = 160 + b_idx * 120
            heat_lines.append(
                f'  <rect x="{bx}" y="{my}" width="108" height="46" fill="{fill_c}" stroke="#64748b" stroke-width="1" rx="3"/>'
            )
            heat_lines.append(
                f'  <text x="{bx + 54}" y="{my + 19}" font-size="11" font-weight="bold" fill="{txt_c}" text-anchor="middle">'
                f'{c["evacuableCount"]}/{c["totalParkedVehicles"]} ({c["evacuationRate_pct"]:.0f}%)</text>'
            )
            heat_lines.append(
                f'  <text x="{bx + 54}" y="{my + 36}" font-size="9" fill="{txt_c}" text-anchor="middle">'
                f'Trap:{c["trappedCount"]} | Max {c["maxRecoveryMoves"]} mv</text>'
            )

    # Right heatmap: 4L x 2B (2 bays x 3 modes)
    by_4l = {(c["faultBay"], c["faultMode"]): c for c in rec4["cases"]}
    for b_idx in range(2):
        bx = 716 + b_idx * 164
        heat_lines.append(
            f'  <text x="{bx + 74}" y="470" font-size="10" font-weight="bold" fill="#0f172a" text-anchor="middle">TOWER BAY {b_idx}</text>'
        )
    for m_idx, mode in enumerate(FAULT_MODES):
        my = 480 + m_idx * 56
        heat_lines.append(
            f'  <text x="704" y="{my + 30}" font-size="10" font-weight="bold" fill="#334155" text-anchor="end">{mode_short[mode]}</text>'
        )
        for b_idx in range(2):
            c = by_4l[(b_idx, mode)]
            fill_c, txt_c = _cell_color(c["evacuationRate_pct"])
            bx = 716 + b_idx * 164
            heat_lines.append(
                f'  <rect x="{bx}" y="{my}" width="148" height="46" fill="{fill_c}" stroke="#64748b" stroke-width="1" rx="3"/>'
            )
            heat_lines.append(
                f'  <text x="{bx + 74}" y="{my + 19}" font-size="11" font-weight="bold" fill="{txt_c}" text-anchor="middle">'
                f'{c["evacuableCount"]}/{c["totalParkedVehicles"]} ({c["evacuationRate_pct"]:.1f}%)</text>'
            )
            heat_lines.append(
                f'  <text x="{bx + 74}" y="{my + 36}" font-size="9" fill="{txt_c}" text-anchor="middle">'
                f'Trap:{c["trappedCount"]} | Max {c["maxRecoveryMoves"]} mv</text>'
            )

    heatmap_block = "\n".join(heat_lines) + "\n"
    c4u_status = "PASS H/400" if c4u["meetsHOver400DriftScreen"] else "EXCEEDS H/400"
    c4u_col = "#15803d" if c4u["meetsHOver400DriftScreen"] else "#b91c1c"

    svg = (
        f'{header}'
        f'<svg{ns} viewBox="0 0 1120 720" width="1120" height="720">\n'
        f'  <title>DWG-MPG-06 OCE-MPG-01 2D Portal Frame Stiffness, Drift and Degraded Single-Bay Recovery</title>\n'
        f'  <rect x="0" y="0" width="1120" height="720" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <rect x="0" y="0" width="1120" height="34" fill="#7f1d1d"/>\n'
        f'  <text x="560" y="22" font-size="13" font-weight="bold" fill="#ffffff" text-anchor="middle">{_BANNER}</text>\n'
        f'  <text x="20" y="58" font-size="16" font-weight="bold" fill="#0f172a">'
        f'DWG-MPG-06: 2D PORTAL FRAME STIFFNESS, DRIFT &amp; DEGRADED SINGLE-BAY RECOVERY ({MPG_FRAME_ANALYSIS_ID})</text>\n'
        f'  <text x="20" y="78" font-size="11" fill="#475569">'
        f'DI-MPG-STR-001 (TBD) | LC-MPG-001/002/008 | DI-MPG-CAP-001 | Max Nodal Residual: {ps["maxEquilibriumResidualAcrossCases_N"]:.2e} N</text>\n'
        # Panel A: 2L x 3B Coupled Portal Elevation + Exaggerated Sway
        f'  <rect x="20" y="94" width="520" height="302" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="34" y="116" font-size="12" font-weight="bold" fill="#1e293b">'
        f'PANEL A: 2L x 3B PORTAL FRAME ELEVATION &amp; BRACED vs. SWAY DEFLECTION</text>\n'
        f'  <line x1="48" y1="322" x2="495" y2="322" stroke="#0f172a" stroke-width="2.5"/>\n'
        # Undeformed columns + header beam
        f'  <line x1="88" y1="322" x2="88" y2="152" stroke="#94a3b8" stroke-width="3"/>\n'
        f'  <line x1="208" y1="322" x2="208" y2="152" stroke="#94a3b8" stroke-width="3"/>\n'
        f'  <line x1="328" y1="322" x2="328" y2="152" stroke="#94a3b8" stroke-width="3"/>\n'
        f'  <line x1="448" y1="322" x2="448" y2="152" stroke="#94a3b8" stroke-width="3"/>\n'
        f'  <line x1="88" y1="152" x2="448" y2="152" stroke="#1d4ed8" stroke-width="4"/>\n'
        # Braced mode rear-plane X-braces in outer bays
        f'  <line x1="88" y1="322" x2="208" y2="238" stroke="#15803d" stroke-width="1.8" stroke-dasharray="5,3"/>\n'
        f'  <line x1="208" y1="322" x2="88" y2="238" stroke="#15803d" stroke-width="1.8" stroke-dasharray="5,3"/>\n'
        f'  <line x1="88" y1="238" x2="208" y2="152" stroke="#15803d" stroke-width="1.8" stroke-dasharray="5,3"/>\n'
        f'  <line x1="208" y1="238" x2="88" y2="152" stroke="#15803d" stroke-width="1.8" stroke-dasharray="5,3"/>\n'
        f'  <line x1="328" y1="322" x2="448" y2="238" stroke="#15803d" stroke-width="1.8" stroke-dasharray="5,3"/>\n'
        f'  <line x1="448" y1="322" x2="328" y2="238" stroke="#15803d" stroke-width="1.8" stroke-dasharray="5,3"/>\n'
        f'  <line x1="328" y1="238" x2="448" y2="152" stroke="#15803d" stroke-width="1.8" stroke-dasharray="5,3"/>\n'
        f'  <line x1="448" y1="238" x2="328" y2="152" stroke="#15803d" stroke-width="1.8" stroke-dasharray="5,3"/>\n'
        # Exaggerated unbraced sway curve (red dashed)
        f'  <polyline points="88,322 {88 + def_2u * 0.55:.1f},238 {88 + def_2u:.1f},152 {448 + def_2u:.1f},152" fill="none" stroke="#dc2626" stroke-width="2" stroke-dasharray="6,3"/>\n'
        f'  <polyline points="448,322 {448 + def_2u * 0.55:.1f},238 {448 + def_2u:.1f},152" fill="none" stroke="#dc2626" stroke-width="2" stroke-dasharray="6,3"/>\n'
        # Exaggerated braced curve (green solid)
        f'  <polyline points="88,322 {88 + def_2b * 0.5:.1f},238 {88 + def_2b:.1f},152" fill="none" stroke="#15803d" stroke-width="2"/>\n'
        # Baseplate squares
        f'  <rect x="78" y="318" width="20" height="6" fill="#0f172a"/>\n'
        f'  <rect x="198" y="318" width="20" height="6" fill="#0f172a"/>\n'
        f'  <rect x="318" y="318" width="20" height="6" fill="#0f172a"/>\n'
        f'  <rect x="438" y="318" width="20" height="6" fill="#0f172a"/>\n'
        # Lateral governing load arrow
        f'  <line x1="34" y1="238" x2="78" y2="238" stroke="#b91c1c" stroke-width="2.5"/>\n'
        f'  <polygon points="78,233 88,238 78,243" fill="#b91c1c"/>\n'
        f'  <text x="34" y="226" font-size="9" font-weight="bold" fill="#b91c1c">{c2u["governingLateralSource"].upper()}</text>\n'
        f'  <text x="34" y="252" font-size="9" fill="#b91c1c">{c2u["appliedTotalLateralPerPlane_N"]/1000.0:.1f} kN</text>\n'
        # Panel A metrics readout
        f'  <text x="34" y="344" font-size="10" fill="#b91c1c" font-weight="bold">'
        f'Unbraced Sway: {c2u["maxLateralDrift_mm"]:.2f} mm (H/{c2u["driftDenominator"]:.0f}) | AISC {c2u["governingAiscEquation"]} IR={c2u["governingAiscInteractionRatio"]:.3f} | M_col={c2u["maxColumnBendingMoment_Nm"]/1000.0:.2f} kNm</text>\n'
        f'  <text x="34" y="362" font-size="10" fill="#15803d" font-weight="bold">'
        f'Braced Frame:  {c2b["maxLateralDrift_mm"]:.2f} mm (H/{c2b["driftDenominator"]:.0f}) | AISC {c2b["governingAiscEquation"]} IR={c2b["governingAiscInteractionRatio"]:.3f} | {ps["twoLevelDriftReductionFactor"]:.1f}x Stiffer</text>\n'
        f'  <text x="34" y="380" font-size="10" fill="#334155">'
        f'Baseplate Envelope (Braced): Comp {c2b["baseplateReactionEnvelope"]["maxVerticalCompression_N"]/1000.0:.1f} kN | Uplift {c2b["baseplateReactionEnvelope"]["maxVerticalUplift_N"]/1000.0:.1f} kN | Shear {c2b["baseplateReactionEnvelope"]["maxHorizontalShear_N"]/1000.0:.1f} kN</text>\n'
        # Panel B: 4-Case Drift & AISC H1 Comparison Chart
        f'  <rect x="556" y="94" width="544" height="302" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="570" y="116" font-size="12" font-weight="bold" fill="#1e293b">'
        f'PANEL B: COUPLED PORTAL DRIFT &amp; AISC H1 INTERACTION (2L x 3B vs. 4L x 2B)</text>\n'
        # H/400 reference line for 4L tower (21.0 mm)
        f'  <line x1="{h400_x:.1f}" y1="132" x2="{h400_x:.1f}" y2="306" stroke="#b45309" stroke-width="1.5" stroke-dasharray="5,3"/>\n'
        f'  <text x="{h400_x:.1f}" y="128" font-size="9" font-weight="bold" fill="#b45309" text-anchor="middle">4L H/400 ({h400_4l_mm:.1f} mm)</text>\n'
        # Bar 1: 2L Unbraced
        f'  <text x="570" y="156" font-size="10" fill="#334155">2L Unbraced</text>\n'
        f'  <rect x="640" y="142" width="{_bar_w(c2u["maxLateralDrift_mm"]):.1f}" height="20" fill="#fca5a5" stroke="#b91c1c"/>\n'
        f'  <text x="{646 + _bar_w(c2u["maxLateralDrift_mm"]):.1f}" y="156" font-size="10" fill="#7f1d1d">{c2u["maxLateralDrift_mm"]:.2f} mm | IR {c2u["governingAiscInteractionRatio"]:.3f}</text>\n'
        # Bar 2: 2L Braced
        f'  <text x="570" y="196" font-size="10" fill="#334155">2L Braced</text>\n'
        f'  <rect x="640" y="182" width="{_bar_w(c2b["maxLateralDrift_mm"]):.1f}" height="20" fill="#86efac" stroke="#15803d"/>\n'
        f'  <text x="{646 + _bar_w(c2b["maxLateralDrift_mm"]):.1f}" y="196" font-size="10" fill="#14532d">{c2b["maxLateralDrift_mm"]:.2f} mm | IR {c2b["governingAiscInteractionRatio"]:.3f}</text>\n'
        # Bar 3: 4L Tower Unbraced
        f'  <text x="570" y="236" font-size="10" fill="#334155">4L Unbraced</text>\n'
        f'  <rect x="640" y="222" width="{_bar_w(c4u["maxLateralDrift_mm"]):.1f}" height="20" fill="#f87171" stroke="#991b1b"/>\n'
        f'  <text x="{min(942.0, 646 + _bar_w(c4u["maxLateralDrift_mm"])):.1f}" y="236" font-size="10" font-weight="bold" fill="{c4u_col}">{c4u["maxLateralDrift_mm"]:.2f} mm ({c4u_status})</text>\n'
        # Bar 4: 4L Tower Braced
        f'  <text x="570" y="276" font-size="10" fill="#334155">4L Braced</text>\n'
        f'  <rect x="640" y="262" width="{_bar_w(c4b["maxLateralDrift_mm"]):.1f}" height="20" fill="#4ade80" stroke="#166534"/>\n'
        f'  <text x="{646 + _bar_w(c4b["maxLateralDrift_mm"]):.1f}" y="276" font-size="10" font-weight="bold" fill="#14532d">{c4b["maxLateralDrift_mm"]:.2f} mm | IR {c4b["governingAiscInteractionRatio"]:.3f} ({ps["fourLevelTowerDriftReductionFactor"]:.1f}x)</text>\n'
        # Tower summary box
        f'  <rect x="570" y="316" width="516" height="68" fill="#f8fafc" stroke="#cbd5e1" rx="3"/>\n'
        f'  <text x="582" y="335" font-size="10" font-weight="bold" fill="#0f172a">'
        f'4L x 2B TOWER ({xml_escape(c4b["columnSectionLabel"])}, H={c4b["totalHeight_m"]:.1f} m) BASEPLATE &amp; BRACE ENVELOPE</text>\n'
        f'  <text x="582" y="353" font-size="10" fill="#334155">'
        f'Unbraced IR={c4u["governingAiscInteractionRatio"]:.3f} ({c4u["governingAiscEquation"]}) vs Braced IR={c4b["governingAiscInteractionRatio"]:.3f} ({c4b["governingAiscEquation"]}) | Brace Max {c4b["maxBraceAxialForce_N"]/1000.0:.1f} kN</text>\n'
        f'  <text x="582" y="371" font-size="10" fill="#334155">'
        f'Braced Tower Baseplate: Comp {c4b["baseplateReactionEnvelope"]["maxVerticalCompression_N"]/1000.0:.1f} kN | Uplift {c4b["baseplateReactionEnvelope"]["maxVerticalUplift_N"]/1000.0:.1f} kN | Shear {c4b["baseplateReactionEnvelope"]["maxHorizontalShear_N"]/1000.0:.1f} kN</text>\n'
        # Panel C: Degraded Single-Bay Recovery Heatmaps (DI-MPG-CAP-001)
        f'  <rect x="20" y="410" width="1080" height="290" fill="#ffffff" stroke="#334155" stroke-width="1.5" rx="4"/>\n'
        f'  <text x="34" y="432" font-size="12" font-weight="bold" fill="#1e293b">'
        f'PANEL C: DI-MPG-CAP-001 DEGRADED SINGLE-BAY FAULT RECOVERY MATRIX (EXACT FAULT-CONSTRAINED BFS)</text>\n'
        f'  <text x="34" y="449" font-size="10" fill="#475569">'
        f'Left: 2L x 3B (5 cars, worst Bay {rec2["worstCaseFaultBay"]} {rec2["worstCaseFaultMode"]}: {rec2["worstCaseEvacuableVehicles"]}/5 evac) | '
        f'Right: 4L x 2B (7 cars, worst Bay {rec4["worstCaseFaultBay"]} {rec4["worstCaseFaultMode"]}: {rec4["worstCaseEvacuableVehicles"]}/7 evac)</text>\n'
        f'{heatmap_block}'
        f'  <line x1="560" y1="458" x2="560" y2="652" stroke="#cbd5e1" stroke-dasharray="4,4"/>\n'
        f'  <text x="34" y="674" font-size="10" fill="#991b1b" font-weight="bold">'
        f'TRAPPED VEHICLES REQUIRE MANUAL LOTO / HYDRAULIC BYPASS / PROP RECOVERY ({result["degradedSingleBayRecovery"]["recoveryProcedureRef"]}) BY QUALIFIED TECHNICIANS.</text>\n'
        f'  <text x="34" y="690" font-size="9" fill="#64748b">'
        f'All emitted recovery move sequences verified with zero double-occupancy or mutual-exclusion violations. DI-MPG-STR-001 remains TBD; not PE reviewed.</text>\n'
        f'</svg>\n'
    )
    if not svg.isascii():
        raise ValueError("DWG-MPG-06 SVG must remain pure ASCII")
    return svg


def export_mpg_frame(
    mech_model: MpgMechanicsInput,
    dining_scenario: MpgSimInput,
    tower_scenario: MpgSimInput,
    output_dir: str | Path,
) -> tuple[dict[str, Any], Path, Path]:
    """Atomically write result.json and DWG-MPG-06 SVG after rejecting symlinks."""
    dest = Path(output_dir)
    check_anchored_parent_symlinks(dest)

    result = calculate_mpg_frame(mech_model, dining_scenario, tower_scenario)
    result_text = mpg_frame_result_json(result)
    svg_text = render_mpg_frame_drawing(result, standalone=True)
    payloads = (
        ("result.json", result_text.encode("ascii")),
        (MPG_FRAME_DRAWING_FILE, svg_text.encode("ascii")),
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
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-frame-", suffix=".tmp", dir=dest)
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

    return result, dest / "result.json", dest / MPG_FRAME_DRAWING_FILE


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["mpg-frame", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    raise SystemExit(main())

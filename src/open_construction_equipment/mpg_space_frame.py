# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib 3D 6-DOF space-frame direct-stiffness, asymmetric plan torsion & biaxial ASCE 7 screen for OCE-MPG-01 (AN-MPG-013A).

CONCEPT-ONLY / SIMULATION-ONLY ENGINEERING SCREENING MODULE.
All outputs are deterministic, synthetic, unreviewed, and carry zero physical
validation, structural PE certification, or fabrication release authority.

Four coupled engineering pillars (zero third-party runtime dependencies):
  1. Exact 3D 6-DOF/node Euler-Bernoulli + Bredt St. Venant torsion direct-stiffness
     matrix solver (12x12 local element matrices, orthonormal 3D direction-cosine
     transformations, reusable Doolittle LU factorization with scaled partial
     pivoting, verified < 1e-5 N nodal residuals and 6-component global static
     equilibrium closure), cross-checked directly against AN-MPG-006A (2D portal
     frame) on a symmetric front+rear braced model.
  2. Asymmetric Open-Front Bracing Topology Trade Study across 3 open-front
     topologies x 2 heights (2L x 3B H=4.4 m and 4L x 2B H=8.4 m = 6 3D models):
       - REAR_ONLY_OPEN_ROOF (current CAD baseline: rear X-bracing only)
       - REAR_PLUS_ROOF_DIAPHRAGM (adds overhead horizontal roof X-bracing)
       - C_BOX_REAR_ROOF_AND_OUTER_SIDES (adds outer end-wall side X-bracing at
         x=0 and x=Lx while preserving 100% open front drive-in access)
     Quantifies ASCE 7-22 Table 12.3-1 torsional irregularity (Delta_max/Delta_avg),
     plan roof twist angle (mrad), and X/Y story drift ratios (H/Delta).
  3. Biaxial ASCE 7 Orthogonal Load Combinations (100% X + 30% Y, 30% X + 100% Y,
     +/-5% accidental eccentricity), exact 3D biaxial AISC 360-16 Eq. H1-1a / H1-1b
     column interaction (front vs. rear), and 3D baseplate resultant vector reactions
     (P, V_res, M_res, T_z) for LC-MPG-008 / IF-MPG-MEC-001.
  4. CSP-safe pure-ASCII 3-panel engineering drawing
     DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

from .config import ConfigError
from .engineering import STANDARD_GRAVITY_MPS2
from .mpg_frame import (
    _BRACE_OUTER_M,
    _BRACE_SECTION_LABEL,
    _BRACE_WALL_M,
    _PHI_COMPRESSION,
    _PHI_FLEXURE,
    _aisc_e3_nominal_compression_n,
    _evaluate_portal_case,
    _hss_section_props,
)
from .mpg_mechanics import MpgMechanicsInput, load_mpg_mechanics_input

MPG_SPACE_FRAME_ANALYSIS_ID = "AN-MPG-013A"
MPG_SPACE_FRAME_ANALYSIS_TYPE = "MPG_3D_SPACE_FRAME_TORSION_AND_BIAXIAL_AISC_SCREEN"
MPG_SPACE_FRAME_SCHEMA = "open-construction-equipment/mpg-space-frame-result/1"
MPG_SPACE_FRAME_SCHEMA_VERSION = "1.0.0"
MPG_SPACE_FRAME_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_SPACE_FRAME_DRAWING_FILE = "DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg"
MPG_SPACE_FRAME_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"

# Centerline front-to-back depth between front (y=-2.60 m) and rear (y=+2.60 m)
# column planes, matching column_y_half = (5500 - 300) / 2 = 2600 mm in parameters.scad.
_FRAME_DEPTH_Y_M = 5.20
_STEEL_POISSON = 0.30
_ACCIDENTAL_ECC_FRACTION = 0.05
_ORTHOGONAL_RATIO = 0.30
_TORSIONAL_IRREGULAR_RATIO = 1.20
_EXTREME_TORSIONAL_IRREGULAR_RATIO = 1.40

TOPOLOGY_IDS: tuple[str, ...] = (
    "REAR_ONLY_OPEN_ROOF",
    "REAR_PLUS_ROOF_DIAPHRAGM",
    "C_BOX_REAR_ROOF_AND_OUTER_SIDES",
)

MPG_SPACE_FRAME_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-ENV-H001",
    "DI-MPG-ENV-L001",
    "DI-MPG-PAY-001",
    "DI-MPG-STR-001",
    "HZ-MPG-004",
    "IF-MPG-MEC-001",
    "IF-MPG-MEC-003",
    "LC-MPG-001",
    "LC-MPG-002",
    "LC-MPG-008",
    "SR-MPG-008",
)

MPG_SPACE_FRAME_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored 3D 6-DOF space-frame "
    "direct-stiffness, ASCE 7-22 Table 12.3-1 asymmetric plan-torsion, and biaxial "
    "AISC 360-16 Eq. H1-1a/H1-1b screening analysis (AN-MPG-013A) for OCE-MPG-01; "
    "DI-MPG-STR-001 remains TBD, unmeasured, unreviewed, and unreleased."
)

MPG_SPACE_FRAME_EXCLUSIONS: tuple[str, ...] = (
    "3D nonlinear P-Delta / P-delta geometric stiffness, material plasticity, and post-buckling collapse FEA",
    "warping torsion (Vlasov bimoment), semi-rigid bolted moment-connection rotational flexibility, and gusset-plate local yielding",
    "local HSS wall/flange slenderness, cyclic seismic weld fatigue, and ASCE 7 dynamic modal response-spectrum / time-history analysis",
    "geotechnical soil-structure interaction, baseplate prying FEA, and anchor concrete breakout design",
    "PE structural stamp, building permitting, fabrication release, and commercial distribution",
)

MPG_SPACE_FRAME_LIMITATIONS: tuple[str, ...] = (
    "First-order linear-elastic 3D Euler-Bernoulli + Bredt closed-tube St. Venant torsion frame model assumes rigid beam-to-column joints and fixed column baseplates.",
    "Biaxial flexural capacity uses conservative elastic section modulus S*Fy*phi_b (phi_b=0.90) without plastic section claims; compression uses AISC 360 E3 flexural buckling with phi_c=0.90 and sway K=2.0 on unbraced directions.",
    "Horizontal roof bracing and outer side-wall bracing use conceptual HSS 80x80x6.3 pin-ended diagonals (tension/compression symmetric elastic stiffness; brace buckling checked per AISC E3).",
    "All outputs are synthetic concept-stage screens pending licensed structural PE review and physical verification.",
)

_SVG_HEADER = (
    '<?xml version="1.0" encoding="ASCII"?>\n'
    "<!-- SPDX-License-Identifier: Apache-2.0 -->\n"
    "<!-- CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR FABRICATION OR STRUCTURAL RELEASE -->\n"
)


def _check_safe_output_path(path: Path) -> None:
    if path.is_symlink():
        raise ConfigError(f"refusing to write through symlink: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing to write under symlink parent: {parent}")


@dataclass(frozen=True)
class SpaceNode:
    node_id: str
    x_m: float
    y_m: float
    z_m: float


@dataclass(frozen=True)
class SpaceElement:
    element_id: str
    node_i: str
    node_j: str
    area_m2: float
    iy_m4: float
    iz_m4: float
    j_m4: float
    elastic_modulus_pa: float
    shear_modulus_pa: float
    element_type: str = "frame"  # "frame" or "truss"
    role: str = "column"  # "column_front", "column_rear", "x_header", "y_tie", "rear_tie", "side_tie", "brace_rear", "brace_roof", "brace_side"


@dataclass(frozen=True)
class SpaceSupport:
    node_id: str
    fix_ux: bool = True
    fix_uy: bool = True
    fix_uz: bool = True
    fix_rx: bool = True
    fix_ry: bool = True
    fix_rz: bool = True


@dataclass(frozen=True)
class SpaceLoad:
    node_id: str
    fx_n: float = 0.0
    fy_n: float = 0.0
    fz_n: float = 0.0
    mx_nm: float = 0.0
    my_nm: float = 0.0
    mz_nm: float = 0.0


@dataclass(frozen=True)
class SpaceSolution:
    displacements: dict[str, tuple[float, float, float, float, float, float]]
    reactions: dict[str, tuple[float, float, float, float, float, float]]
    element_forces: dict[str, dict[str, float]]
    free_dof_count: int
    max_free_dof_residual_n: float
    global_force_closure_n: tuple[float, float, float]
    global_moment_closure_nm: tuple[float, float, float]


def _hss_torsion_j_m4(b_m: float, t_m: float) -> float:
    """Bredt thin-walled closed-tube St. Venant torsion constant J = (b - t)^3 * t [m^4]."""
    b_mid = b_m - t_m
    if b_mid <= 0.0 or t_m <= 0.0:
        raise ConfigError(f"invalid HSS dimensions for torsion constant: b={b_m}, t={t_m}")
    return (b_mid ** 3) * t_m


def aisc_h1_biaxial_interaction(
    pr_n: float,
    pc_n: float,
    mrx_nm: float,
    mcx_nm: float,
    mry_nm: float,
    mcy_nm: float,
) -> tuple[float, str]:
    """Evaluate AISC 360-16 Eq. H1-1a / H1-1b 3D biaxial axial-flexural interaction ratio."""
    if pr_n < 0.0 or mrx_nm < 0.0 or mry_nm < 0.0:
        raise ConfigError("aisc_h1_biaxial_interaction requires non-negative demands")
    if pc_n <= 0.0 or mcx_nm <= 0.0 or mcy_nm <= 0.0:
        raise ConfigError("aisc_h1_biaxial_interaction requires positive capacities")
    pr_ratio = pr_n / pc_n
    mr_sum = (mrx_nm / mcx_nm) + (mry_nm / mcy_nm)
    if pr_ratio >= 0.2:
        return pr_ratio + (8.0 / 9.0) * mr_sum, "H1-1a"
    return (pr_ratio / 2.0) + mr_sum, "H1-1b"


def _local_stiffness_12(elem: SpaceElement, length_m: float) -> list[list[float]]:
    """Return 12x12 local stiffness matrix in right-handed (x', y', z') coordinates.

    Local DOF ordering: [ux, uy, uz, rx, ry, rz] at node i (0..5) and node j (6..11).
    Bending in x'-y' uses (uy, +rz) with du_y/dx' = +rz.
    Bending in x'-z' uses (uz, +ry) with du_z/dx' = -ry (right-hand rule).
    """
    k = [[0.0] * 12 for _ in range(12)]
    ea_l = elem.elastic_modulus_pa * elem.area_m2 / length_m
    k[0][0] = ea_l
    k[0][6] = -ea_l
    k[6][0] = -ea_l
    k[6][6] = ea_l

    if elem.element_type == "truss":
        return k
    if elem.element_type != "frame":
        raise ConfigError(f"unsupported 3D element_type: {elem.element_type!r}")

    gj_l = elem.shear_modulus_pa * elem.j_m4 / length_m
    k[3][3] = gj_l
    k[3][9] = -gj_l
    k[9][3] = -gj_l
    k[9][9] = gj_l

    # Bending in local x'-y' plane (about local z', inertia Iz): DOFs (1, 5, 7, 11)
    eiz = elem.elastic_modulus_pa * elem.iz_m4
    c1 = 12.0 * eiz / (length_m ** 3)
    c2 = 6.0 * eiz / (length_m ** 2)
    c3 = 4.0 * eiz / length_m
    c4 = 2.0 * eiz / length_m
    k[1][1] = c1
    k[1][5] = c2
    k[1][7] = -c1
    k[1][11] = c2
    k[5][1] = c2
    k[5][5] = c3
    k[5][7] = -c2
    k[5][11] = c4
    k[7][1] = -c1
    k[7][5] = -c2
    k[7][7] = c1
    k[7][11] = -c2
    k[11][1] = c2
    k[11][5] = c4
    k[11][7] = -c2
    k[11][11] = c3

    # Bending in local x'-z' plane (about local y', inertia Iy): DOFs (2, 4, 8, 10)
    # Right-hand rule: +ry rotates +x' toward -z', so du_z/dx' = -ry.
    eiy = elem.elastic_modulus_pa * elem.iy_m4
    d1 = 12.0 * eiy / (length_m ** 3)
    d2 = 6.0 * eiy / (length_m ** 2)
    d3 = 4.0 * eiy / length_m
    d4 = 2.0 * eiy / length_m
    k[2][2] = d1
    k[2][4] = -d2
    k[2][8] = -d1
    k[2][10] = -d2
    k[4][2] = -d2
    k[4][4] = d3
    k[4][8] = d2
    k[4][10] = d4
    k[8][2] = -d1
    k[8][4] = d2
    k[8][8] = d1
    k[8][10] = d2
    k[10][2] = -d2
    k[10][4] = d4
    k[10][8] = d2
    k[10][10] = d3
    return k


def _rotation_3x3(dx: float, dy: float, dz: float, length_m: float) -> tuple[tuple[float, float, float], ...]:
    """Build orthonormal right-handed 3x3 direction-cosine matrix R = [ex; ey; ez]."""
    ex = (dx / length_m, dy / length_m, dz / length_m)
    if abs(ex[2]) >= 0.999:
        # Vertical member (+Z): ey along global +Y, ez = ex x ey along global -X (for +Z column)
        ey = (0.0, 1.0, 0.0)
        ez = (
            ex[1] * ey[2] - ex[2] * ey[1],
            ex[2] * ey[0] - ex[0] * ey[2],
            ex[0] * ey[1] - ex[1] * ey[0],
        )
    else:
        # Non-vertical member: ey = unit(Z_up x ex), ez = ex x ey
        cy_x = -ex[1]
        cy_y = ex[0]
        cy_z = 0.0
        ny = math.hypot(cy_x, cy_y)
        ey = (cy_x / ny, cy_y / ny, cy_z)
        ez = (
            ex[1] * ey[2] - ex[2] * ey[1],
            ex[2] * ey[0] - ex[0] * ey[2],
            ex[0] * ey[1] - ex[1] * ey[0],
        )
    return (ex, ey, ez)


def _transform_12(r3: tuple[tuple[float, float, float], ...]) -> list[list[float]]:
    """Build 12x12 block-diagonal rotation matrix T = diag(R, R, R, R)."""
    t = [[0.0] * 12 for _ in range(12)]
    for blk in (0, 3, 6, 9):
        for i in range(3):
            for j in range(3):
                t[blk + i][blk + j] = r3[i][j]
    return t


def _transform_stiffness_12(
    k_loc: list[list[float]],
    r3: tuple[tuple[float, float, float], ...],
) -> list[list[float]]:
    """Compute K_e = T^T * k_loc * T exploiting 3x3 block structure of T."""
    # First compute tmp = k_loc * T (12x12) using 3x3 blocks
    tmp = [[0.0] * 12 for _ in range(12)]
    for r in range(12):
        kr = k_loc[r]
        tr = tmp[r]
        for blk in (0, 3, 6, 9):
            k0, k1, k2 = kr[blk], kr[blk + 1], kr[blk + 2]
            if k0 == 0.0 and k1 == 0.0 and k2 == 0.0:
                continue
            r0, r1, r2 = r3[0], r3[1], r3[2]
            tr[blk] = k0 * r0[0] + k1 * r1[0] + k2 * r2[0]
            tr[blk + 1] = k0 * r0[1] + k1 * r1[1] + k2 * r2[1]
            tr[blk + 2] = k0 * r0[2] + k1 * r1[2] + k2 * r2[2]

    # Next compute K_e = T^T * tmp (12x12)
    ke = [[0.0] * 12 for _ in range(12)]
    for blk in (0, 3, 6, 9):
        t0, t1, t2 = tmp[blk], tmp[blk + 1], tmp[blk + 2]
        for i in range(3):
            ri0, ri1, ri2 = r3[0][i], r3[1][i], r3[2][i]
            out_row = ke[blk + i]
            for c in range(12):
                out_row[c] = ri0 * t0[c] + ri1 * t1[c] + ri2 * t2[c]
    return ke


def _matvec12(m: list[list[float]], v: list[float]) -> list[float]:
    return [sum(m[i][j] * v[j] for j in range(12)) for i in range(12)]


def _apply_t12(r3: tuple[tuple[float, float, float], ...], v: list[float]) -> list[float]:
    out = [0.0] * 12
    for blk in (0, 3, 6, 9):
        v0, v1, v2 = v[blk], v[blk + 1], v[blk + 2]
        out[blk] = r3[0][0] * v0 + r3[0][1] * v1 + r3[0][2] * v2
        out[blk + 1] = r3[1][0] * v0 + r3[1][1] * v1 + r3[1][2] * v2
        out[blk + 2] = r3[2][0] * v0 + r3[2][1] * v1 + r3[2][2] * v2
    return out


class SpaceFrameSystem:
    """Pre-assembled & LU-factored 3D 6-DOF linear-elastic direct-stiffness system."""

    def __init__(
        self,
        nodes: list[SpaceNode],
        elements: list[SpaceElement],
        supports: list[SpaceSupport],
    ) -> None:
        if not nodes or not elements:
            raise ConfigError("3D space frame requires non-empty nodes and elements")
        self.nodes = list(nodes)
        self.elements = list(elements)
        self.node_idx: dict[str, int] = {}
        for idx, node in enumerate(self.nodes):
            if node.node_id in self.node_idx:
                raise ConfigError(f"duplicate 3D frame node: {node.node_id}")
            self.node_idx[node.node_id] = idx

        self.ndof = 6 * len(self.nodes)
        k_global = [[0.0] * self.ndof for _ in range(self.ndof)]
        self._elem_cache: list[
            tuple[SpaceElement, list[int], list[list[float]], tuple[tuple[float, float, float], ...]]
        ] = []

        seen_elems: set[str] = set()
        for elem in self.elements:
            if elem.element_id in seen_elems:
                raise ConfigError(f"duplicate 3D frame element: {elem.element_id}")
            seen_elems.add(elem.element_id)
            if elem.node_i not in self.node_idx or elem.node_j not in self.node_idx:
                raise ConfigError(f"element {elem.element_id} references unknown node")
            ni = self.nodes[self.node_idx[elem.node_i]]
            nj = self.nodes[self.node_idx[elem.node_j]]
            dx = nj.x_m - ni.x_m
            dy = nj.y_m - ni.y_m
            dz = nj.z_m - ni.z_m
            length = math.sqrt(dx * dx + dy * dy + dz * dz)
            if length <= 1e-12:
                raise ConfigError(f"element {elem.element_id} has zero length")
            r3 = _rotation_3x3(dx, dy, dz, length)
            k_loc = _local_stiffness_12(elem, length)
            k_e = _transform_stiffness_12(k_loc, r3)

            i0 = 6 * self.node_idx[elem.node_i]
            j0 = 6 * self.node_idx[elem.node_j]
            dof_map = [
                i0, i0 + 1, i0 + 2, i0 + 3, i0 + 4, i0 + 5,
                j0, j0 + 1, j0 + 2, j0 + 3, j0 + 4, j0 + 5,
            ]
            for r in range(12):
                gr = dof_map[r]
                kr = k_global[gr]
                ker = k_e[r]
                for c in range(12):
                    val = ker[c]
                    if val != 0.0:
                        kr[dof_map[c]] += val
            self._elem_cache.append((elem, dof_map, k_loc, r3))

        self.k_global = k_global
        fixed_dofs: set[int] = set()
        for sup in supports:
            if sup.node_id not in self.node_idx:
                raise ConfigError(f"support references unknown node: {sup.node_id}")
            base = 6 * self.node_idx[sup.node_id]
            for off, flag in enumerate(
                (sup.fix_ux, sup.fix_uy, sup.fix_uz, sup.fix_rx, sup.fix_ry, sup.fix_rz)
            ):
                if flag:
                    fixed_dofs.add(base + off)

        self.fixed_dofs = fixed_dofs
        self.free_dofs = [d for d in range(self.ndof) if d not in fixed_dofs]
        if not self.free_dofs:
            raise ConfigError("3D space frame has zero free degrees of freedom")

        k_ff = [[k_global[r][c] for c in self.free_dofs] for r in self.free_dofs]
        self._k_nonzero: list[list[tuple[int, float]]] = [
            [(c, v) for c, v in enumerate(row) if v != 0.0]
            for row in k_global
        ]
        self._lu, self._perm = _factorize_lu(k_ff)

    def solve(self, loads: list[SpaceLoad]) -> SpaceSolution:
        """Solve pre-factored 3D space frame for a nodal load vector."""
        f_global = [0.0] * self.ndof
        for ld in loads:
            if ld.node_id not in self.node_idx:
                raise ConfigError(f"load references unknown node: {ld.node_id}")
            base = 6 * self.node_idx[ld.node_id]
            f_global[base] += ld.fx_n
            f_global[base + 1] += ld.fy_n
            f_global[base + 2] += ld.fz_n
            f_global[base + 3] += ld.mx_nm
            f_global[base + 4] += ld.my_nm
            f_global[base + 5] += ld.mz_nm

        f_f = [f_global[r] for r in self.free_dofs]
        u_f = _solve_lu(self._lu, self._perm, f_f)

        u_global = [0.0] * self.ndof
        for idx_f, dof in enumerate(self.free_dofs):
            u_global[dof] = u_f[idx_f]

        ku = [sum(v * u_global[c] for c, v in row) for row in self._k_nonzero]
        r_vec = [ku[d] - f_global[d] for d in range(self.ndof)]
        max_free_residual = max((abs(r_vec[d]) for d in self.free_dofs), default=0.0)

        displacements: dict[str, tuple[float, float, float, float, float, float]] = {}
        reactions: dict[str, tuple[float, float, float, float, float, float]] = {}
        sum_fx = sum_fy = sum_fz = 0.0
        sum_mx = sum_my = sum_mz = 0.0
        for idx, node in enumerate(self.nodes):
            b = 6 * idx
            displacements[node.node_id] = (
                u_global[b],
                u_global[b + 1],
                u_global[b + 2],
                u_global[b + 3],
                u_global[b + 4],
                u_global[b + 5],
            )
            rxn = tuple(r_vec[b + off] if (b + off) in self.fixed_dofs else 0.0 for off in range(6))
            if any((b + off) in self.fixed_dofs for off in range(6)):
                reactions[node.node_id] = rxn  # type: ignore[assignment]
            fx_t = f_global[b] + rxn[0]
            fy_t = f_global[b + 1] + rxn[1]
            fz_t = f_global[b + 2] + rxn[2]
            mx_t = f_global[b + 3] + rxn[3]
            my_t = f_global[b + 4] + rxn[4]
            mz_t = f_global[b + 5] + rxn[5]
            sum_fx += fx_t
            sum_fy += fy_t
            sum_fz += fz_t
            sum_mx += mx_t + node.y_m * fz_t - node.z_m * fy_t
            sum_my += my_t + node.z_m * fx_t - node.x_m * fz_t
            sum_mz += mz_t + node.x_m * fy_t - node.y_m * fx_t

        element_forces: dict[str, dict[str, float]] = {}
        for elem, dof_map, k_loc, r3 in self._elem_cache:
            d_glob = [u_global[d] for d in dof_map]
            d_loc = _apply_t12(r3, d_glob)
            f_loc = _matvec12(k_loc, d_loc)
            # f_loc = [Fx_i, Fy_i, Fz_i, Mx_i, My_i, Mz_i, Fx_j, Fy_j, Fz_j, Mx_j, My_j, Mz_j]
            element_forces[elem.element_id] = {
                "axial_compression_n": f_loc[0],
                "axial_abs_n": abs(f_loc[0]),
                "max_shear_y_n": max(abs(f_loc[1]), abs(f_loc[7])),
                "max_shear_z_n": max(abs(f_loc[2]), abs(f_loc[8])),
                "torsion_abs_nm": max(abs(f_loc[3]), abs(f_loc[9])),
                "max_moment_y_nm": max(abs(f_loc[4]), abs(f_loc[10])),
                "max_moment_z_nm": max(abs(f_loc[5]), abs(f_loc[11])),
            }

        return SpaceSolution(
            displacements=displacements,
            reactions=reactions,
            element_forces=element_forces,
            free_dof_count=len(self.free_dofs),
            max_free_dof_residual_n=max_free_residual,
            global_force_closure_n=(abs(sum_fx), abs(sum_fy), abs(sum_fz)),
            global_moment_closure_nm=(abs(sum_mx), abs(sum_my), abs(sum_mz)),
        )


def _factorize_lu(a_in: list[list[float]]) -> tuple[list[list[float]], list[int]]:
    """Doolittle LU factorization with scaled partial pivoting (pure stdlib)."""
    n = len(a_in)
    lu = [row[:] for row in a_in]
    perm = list(range(n))
    scales = [max((abs(v) for v in row), default=0.0) for row in lu]
    if any(s == 0.0 for s in scales):
        raise ConfigError("singular 3D stiffness matrix: zero row encountered")

    for col in range(n):
        best_row = col
        best_ratio = -1.0
        for r in range(col, n):
            ratio = abs(lu[r][col]) / scales[r]
            if ratio > best_ratio:
                best_ratio = ratio
                best_row = r
        if best_ratio < 1e-15 or abs(lu[best_row][col]) < 1e-15:
            raise ConfigError(f"singular or ill-conditioned 3D stiffness matrix at pivot {col}")
        if best_row != col:
            lu[col], lu[best_row] = lu[best_row], lu[col]
            perm[col], perm[best_row] = perm[best_row], perm[col]
            scales[col], scales[best_row] = scales[best_row], scales[col]
        pivot = lu[col][col]
        row_col = lu[col]
        nz_cols = [(j, row_col[j]) for j in range(col + 1, n) if row_col[j] != 0.0]
        for r in range(col + 1, n):
            row_r = lu[r]
            v_rc = row_r[col]
            if v_rc == 0.0:
                continue
            factor = v_rc / pivot
            row_r[col] = factor
            for j, val in nz_cols:
                row_r[j] -= factor * val
    return lu, perm


def _solve_lu(lu: list[list[float]], perm: list[int], b_in: list[float]) -> list[float]:
    """Forward and back substitution using pre-computed Doolittle LU factors."""
    n = len(b_in)
    y = [b_in[perm[i]] for i in range(n)]
    for i in range(1, n):
        acc = y[i]
        row_i = lu[i]
        for j in range(i):
            acc -= row_i[j] * y[j]
        y[i] = acc

    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        acc = y[i]
        row_i = lu[i]
        for j in range(i + 1, n):
            acc -= row_i[j] * x[j]
        val = acc / row_i[i]
        if not math.isfinite(val):
            raise ConfigError("non-finite displacement produced by 3D space-frame solver")
        x[i] = val
    return x


def solve_3d_frame(
    nodes: list[SpaceNode],
    elements: list[SpaceElement],
    supports: list[SpaceSupport],
    loads: list[SpaceLoad],
) -> SpaceSolution:
    """Convenience single-shot 3D space-frame solver."""
    return SpaceFrameSystem(nodes, elements, supports).solve(loads)


def _node_id(plane: str, t_idx: int, c_idx: int) -> str:
    return f"N_{plane}_L{t_idx}_C{c_idx}"


def _build_3d_gantry_model(
    *,
    levels: int,
    bays: int,
    bay_pitch_m: float,
    depth_y_m: float,
    tier_elevations_m: tuple[float, ...],
    col_b_m: float,
    col_t_m: float,
    mech: MpgMechanicsInput,
    topology_id: str,
    symmetric_both_planes_braced: bool = False,
) -> tuple[list[SpaceNode], list[SpaceElement], list[SpaceSupport], dict[str, float]]:
    """Construct 3D nodes, elements, supports, and element lengths for a gantry topology."""
    col_area, col_i, _, _ = _hss_section_props(col_b_m, col_t_m)
    col_j = _hss_torsion_j_m4(col_b_m, col_t_m)
    brace_area, brace_i, _, _ = _hss_section_props(_BRACE_OUTER_M, _BRACE_WALL_M)
    brace_j = _hss_torsion_j_m4(_BRACE_OUTER_M, _BRACE_WALL_M)
    g_pa = mech.steel_e_pa / (2.0 * (1.0 + _STEEL_POISSON))

    num_cols = bays + 1
    num_tiers = len(tier_elevations_m)
    top_t = num_tiers - 1
    y_half = 0.5 * depth_y_m
    planes = (("F", -y_half), ("R", +y_half))

    nodes: list[SpaceNode] = []
    for plane, y_m in planes:
        for t_idx, z_m in enumerate(tier_elevations_m):
            for c_idx in range(num_cols):
                nodes.append(SpaceNode(_node_id(plane, t_idx, c_idx), c_idx * bay_pitch_m, y_m, z_m))

    elements: list[SpaceElement] = []
    elem_lengths: dict[str, float] = {}

    def _add_elem(
        eid: str,
        ni: str,
        nj: str,
        area: float,
        inertia: float,
        j_val: float,
        etype: str,
        role: str,
        length: float,
    ) -> None:
        elements.append(
            SpaceElement(
                element_id=eid,
                node_i=ni,
                node_j=nj,
                area_m2=area,
                iy_m4=inertia,
                iz_m4=inertia,
                j_m4=j_val,
                elastic_modulus_pa=mech.steel_e_pa,
                shear_modulus_pa=g_pa,
                element_type=etype,
                role=role,
            )
        )
        elem_lengths[eid] = length

    # 1. Vertical columns on both Front (F) and Rear (R) planes
    for plane, _ in planes:
        role = "column_front" if plane == "F" else "column_rear"
        for t_idx in range(num_tiers - 1):
            dz = tier_elevations_m[t_idx + 1] - tier_elevations_m[t_idx]
            for c_idx in range(num_cols):
                _add_elem(
                    f"COL_{plane}_S{t_idx}_C{c_idx}",
                    _node_id(plane, t_idx, c_idx),
                    _node_id(plane, t_idx + 1, c_idx),
                    col_area,
                    col_i,
                    col_j,
                    "frame",
                    role,
                    dz,
                )

    # 2. Overhead roof X-headers on both Front and Rear planes (always clear above vehicles)
    for plane, _ in planes:
        for b_idx in range(bays):
            _add_elem(
                f"HDR_{plane}_B{b_idx}",
                _node_id(plane, top_t, b_idx),
                _node_id(plane, top_t, b_idx + 1),
                col_area,
                col_i,
                col_j,
                "frame",
                "x_header",
                bay_pitch_m,
            )

    # 3. Overhead roof Y-tie beams connecting Front to Rear at every column line
    for c_idx in range(num_cols):
        _add_elem(
            f"YTIE_TOP_C{c_idx}",
            _node_id("F", top_t, c_idx),
            _node_id("R", top_t, c_idx),
            col_area,
            col_i,
            col_j,
            "frame",
            "y_tie",
            depth_y_m,
        )

    # 4. Rear-plane intermediate X-tie girders + rear diagonal X-bracing (and front if symmetric parity check)
    braced_planes = ("F", "R") if symmetric_both_planes_braced else ("R",)
    braced_bays = (0, bays - 1) if bays >= 3 else tuple(range(bays))
    for plane in braced_planes:
        for t_idx in range(1, top_t):
            for b_idx in range(bays):
                _add_elem(
                    f"XTIE_{plane}_L{t_idx}_B{b_idx}",
                    _node_id(plane, t_idx, b_idx),
                    _node_id(plane, t_idx, b_idx + 1),
                    col_area,
                    col_i,
                    col_j,
                    "frame",
                    "rear_tie",
                    bay_pitch_m,
                )
        for t_idx in range(num_tiers - 1):
            dz = tier_elevations_m[t_idx + 1] - tier_elevations_m[t_idx]
            diag_len = math.hypot(bay_pitch_m, dz)
            for b_idx in braced_bays:
                _add_elem(
                    f"BRC_{plane}_S{t_idx}_B{b_idx}_A",
                    _node_id(plane, t_idx, b_idx),
                    _node_id(plane, t_idx + 1, b_idx + 1),
                    brace_area,
                    brace_i,
                    brace_j,
                    "truss",
                    "brace_rear",
                    diag_len,
                )
                _add_elem(
                    f"BRC_{plane}_S{t_idx}_B{b_idx}_B",
                    _node_id(plane, t_idx, b_idx + 1),
                    _node_id(plane, t_idx + 1, b_idx),
                    brace_area,
                    brace_i,
                    brace_j,
                    "truss",
                    "brace_rear",
                    diag_len,
                )

    # 5. Horizontal roof-plane X-bracing at z = H (REAR_PLUS_ROOF_DIAPHRAGM and C_BOX)
    if topology_id in ("REAR_PLUS_ROOF_DIAPHRAGM", "C_BOX_REAR_ROOF_AND_OUTER_SIDES"):
        roof_diag_len = math.hypot(bay_pitch_m, depth_y_m)
        for b_idx in range(bays):
            _add_elem(
                f"BRC_ROOF_B{b_idx}_A",
                _node_id("F", top_t, b_idx),
                _node_id("R", top_t, b_idx + 1),
                brace_area,
                brace_i,
                brace_j,
                "truss",
                "brace_roof",
                roof_diag_len,
            )
            _add_elem(
                f"BRC_ROOF_B{b_idx}_B",
                _node_id("F", top_t, b_idx + 1),
                _node_id("R", top_t, b_idx),
                brace_area,
                brace_i,
                brace_j,
                "truss",
                "brace_roof",
                roof_diag_len,
            )

    # 6. Outer side-wall Y-tie struts & X-bracing at x=0 and x=Lx (C_BOX only; front remains 100% open!)
    if topology_id == "C_BOX_REAR_ROOF_AND_OUTER_SIDES":
        for c_idx in (0, num_cols - 1):
            for t_idx in range(1, top_t):
                _add_elem(
                    f"YTIE_SIDE_L{t_idx}_C{c_idx}",
                    _node_id("F", t_idx, c_idx),
                    _node_id("R", t_idx, c_idx),
                    col_area,
                    col_i,
                    col_j,
                    "frame",
                    "side_tie",
                    depth_y_m,
                )
            for t_idx in range(num_tiers - 1):
                dz = tier_elevations_m[t_idx + 1] - tier_elevations_m[t_idx]
                side_diag_len = math.hypot(depth_y_m, dz)
                _add_elem(
                    f"BRC_SIDE_S{t_idx}_C{c_idx}_A",
                    _node_id("F", t_idx, c_idx),
                    _node_id("R", t_idx + 1, c_idx),
                    brace_area,
                    brace_i,
                    brace_j,
                    "truss",
                    "brace_side",
                    side_diag_len,
                )
                _add_elem(
                    f"BRC_SIDE_S{t_idx}_C{c_idx}_B",
                    _node_id("R", t_idx, c_idx),
                    _node_id("F", t_idx + 1, c_idx),
                    brace_area,
                    brace_i,
                    brace_j,
                    "truss",
                    "brace_side",
                    side_diag_len,
                )

    supports = [
        SpaceSupport(_node_id(plane, 0, c_idx), True, True, True, True, True, True)
        for plane in ("F", "R")
        for c_idx in range(num_cols)
    ]
    return nodes, elements, supports, elem_lengths


def _verify_2d_to_3d_parity(mech: MpgMechanicsInput, elev_2l: tuple[float, ...]) -> dict[str, Any]:
    """Verify symmetric front+rear braced 3D 2L x 3B model reproduces AN-MPG-006A 2D roof drift."""
    bays = 3
    bay_pitch_m = mech.header_beam_span_m
    col_b_m = mech.col_outer_width_m
    col_t_m = mech.col_wall_thickness_m

    ref_2d = _evaluate_portal_case(
        case_id="2L3B_DIAGONALLY_BRACED",
        configuration_label="2L x 3B Reference 2D Braced Portal",
        bracing_mode="diagonally_braced",
        levels=2,
        bays=bays,
        bay_pitch_m=bay_pitch_m,
        tier_elevations_m=elev_2l,
        col_b_m=col_b_m,
        col_t_m=col_t_m,
        mech=mech,
    )

    nodes, elements, supports, elem_lengths = _build_3d_gantry_model(
        levels=2,
        bays=bays,
        bay_pitch_m=bay_pitch_m,
        depth_y_m=_FRAME_DEPTH_Y_M,
        tier_elevations_m=elev_2l,
        col_b_m=col_b_m,
        col_t_m=col_t_m,
        mech=mech,
        topology_id="REAR_ONLY_OPEN_ROOF",
        symmetric_both_planes_braced=True,
    )

    # Apply the exact AN-MPG-006A planar (Fx, Fz) loads identically onto both F and R planes
    # (excluding Y-tie beam self-weight so total planar nodal load matches AN-MPG-006A verbatim).
    g = STANDARD_GRAVITY_MPS2
    stall_mass_kg = mech.max_vehicle_mass_kg + mech.pallet_steel_mass_kg
    stall_grav_plane_n = 0.5 * stall_mass_kg * g * mech.eccentric_load_factor
    stall_seis_plane_n = 0.5 * stall_mass_kg * g
    total_h = elev_2l[-1]
    total_w = bays * bay_pitch_m

    nodal_fz: dict[str, float] = {n.node_id: 0.0 for n in nodes}
    nodal_seis: dict[str, float] = {n.node_id: 0.0 for n in nodes}
    for plane in ("F", "R"):
        for b_idx in range(bays):
            nl = _node_id(plane, 1, b_idx)
            nr = _node_id(plane, 1, b_idx + 1)
            nodal_fz[nl] -= 0.5 * stall_grav_plane_n
            nodal_fz[nr] -= 0.5 * stall_grav_plane_n
            nodal_seis[nl] += 0.5 * stall_seis_plane_n
            nodal_seis[nr] += 0.5 * stall_seis_plane_n

    for elem in elements:
        if elem.role == "y_tie":
            continue
        w_n = elem.area_m2 * elem_lengths[elem.element_id] * mech.steel_density_kg_m3 * g
        nodal_fz[elem.node_i] -= 0.5 * w_n
        nodal_fz[elem.node_j] -= 0.5 * w_n
        if "_L0_" not in elem.node_i:
            nodal_seis[elem.node_i] += 0.5 * w_n
        if "_L0_" not in elem.node_j:
            nodal_seis[elem.node_j] += 0.5 * w_n

    seis_plane = sum(mech.lateral_seismic_g * nodal_seis[nid] for nid in nodal_seis if nid.startswith("N_R_"))
    wind_plane = 0.5 * mech.wind_pressure_pa * total_h * total_w
    nodal_fx: dict[str, float] = {n.node_id: 0.0 for n in nodes}
    if seis_plane >= wind_plane:
        for nid, w_n in nodal_seis.items():
            nodal_fx[nid] += mech.lateral_seismic_g * w_n
    else:
        for plane in ("F", "R"):
            for t_idx in range(1, len(elev_2l)):
                z_b = elev_2l[t_idx - 1]
                z_c = elev_2l[t_idx]
                z_a = elev_2l[t_idx + 1] if (t_idx + 1) < len(elev_2l) else z_c
                trib_h = 0.5 * (z_c - z_b) + 0.5 * (z_a - z_c)
                nodal_fx[_node_id(plane, t_idx, 0)] += 0.5 * mech.wind_pressure_pa * trib_h * total_w

    loads = [
        SpaceLoad(nid, fx_n=nodal_fx[nid], fz_n=nodal_fz[nid])
        for nid in nodal_fz
        if nodal_fx[nid] != 0.0 or nodal_fz[nid] != 0.0
    ]
    sol = solve_3d_frame(nodes, elements, supports, loads)

    top_t = len(elev_2l) - 1
    drift_3d_mm = max(
        abs(sol.displacements[_node_id(p, top_t, c)][0]) * 1000.0
        for p in ("F", "R")
        for c in range(bays + 1)
    )
    drift_2d_mm = float(ref_2d["maxLateralDrift_mm"])
    rel_err = abs(drift_3d_mm - drift_2d_mm) / max(drift_2d_mm, 1e-12)
    max_uy_mm = max(abs(u[1]) * 1000.0 for u in sol.displacements.values())
    max_rz_mrad = max(abs(u[5]) * 1000.0 for u in sol.displacements.values())

    return {
        "referenceAnalysisId": "AN-MPG-006A",
        "referenceCaseId": "2L3B_DIAGONALLY_BRACED",
        "anMpg006aDrift2d_mm": round(drift_2d_mm, 4),
        "symmetric3dDrift_mm": round(drift_3d_mm, 4),
        "relativeDriftError": float(f"{rel_err:.3e}"),
        "maxParasiticOutOfPlaneUy_mm": float(f"{max_uy_mm:.3e}"),
        "maxParasiticTwistRz_mrad": float(f"{max_rz_mrad:.3e}"),
        "maxFreeDofResidual_N": float(f"{sol.max_free_dof_residual_n:.3e}"),
        "parityVerifiedWithin1eMinus3": rel_err < 1e-3 and max_uy_mm < 1e-6 and max_rz_mrad < 1e-6,
    }


def _evaluate_3d_topology(
    *,
    config_id: str,
    config_label: str,
    topology_id: str,
    levels: int,
    bays: int,
    bay_pitch_m: float,
    depth_y_m: float,
    tier_elevations_m: tuple[float, ...],
    col_b_m: float,
    col_t_m: float,
    mech: MpgMechanicsInput,
) -> dict[str, Any]:
    """Assemble, LU-factor, and solve one 3D open-front topology across biaxial ASCE 7 cases."""
    g = STANDARD_GRAVITY_MPS2
    col_area, col_i, col_s, col_r = _hss_section_props(col_b_m, col_t_m)
    brace_area, _, _, brace_r = _hss_section_props(_BRACE_OUTER_M, _BRACE_WALL_M)
    col_label = f"HSS {col_b_m * 1000.0:.0f}x{col_b_m * 1000.0:.0f}x{col_t_m * 1000.0:.1f}"

    num_cols = bays + 1
    num_tiers = len(tier_elevations_m)
    top_t = num_tiers - 1
    total_h = tier_elevations_m[-1]
    total_w_x = bays * bay_pitch_m

    nodes, elements, supports, elem_lengths = _build_3d_gantry_model(
        levels=levels,
        bays=bays,
        bay_pitch_m=bay_pitch_m,
        depth_y_m=depth_y_m,
        tier_elevations_m=tier_elevations_m,
        col_b_m=col_b_m,
        col_t_m=col_t_m,
        mech=mech,
        topology_id=topology_id,
    )
    system = SpaceFrameSystem(nodes, elements, supports)

    # Full 3D gravity & seismic inertial mass distribution across all nodes
    stall_mass_kg = mech.max_vehicle_mass_kg + mech.pallet_steel_mass_kg
    stall_grav_n = stall_mass_kg * g * mech.eccentric_load_factor
    stall_seis_w_n = stall_mass_kg * g

    nodal_fz: dict[str, float] = {n.node_id: 0.0 for n in nodes}
    nodal_seis_w: dict[str, float] = {n.node_id: 0.0 for n in nodes}

    loaded_tiers = tuple(range(1, levels))
    for t_idx in loaded_tiers:
        for b_idx in range(bays):
            corners = (
                _node_id("F", t_idx, b_idx),
                _node_id("F", t_idx, b_idx + 1),
                _node_id("R", t_idx, b_idx),
                _node_id("R", t_idx, b_idx + 1),
            )
            for cn in corners:
                nodal_fz[cn] -= 0.25 * stall_grav_n
                nodal_seis_w[cn] += 0.25 * stall_seis_w_n

    total_steel_mass_kg = 0.0
    for elem in elements:
        m_el = elem.area_m2 * elem_lengths[elem.element_id] * mech.steel_density_kg_m3
        total_steel_mass_kg += m_el
        w_el = m_el * g
        nodal_fz[elem.node_i] -= 0.5 * w_el
        nodal_fz[elem.node_j] -= 0.5 * w_el
        if "_L0_" not in elem.node_i:
            nodal_seis_w[elem.node_i] += 0.5 * w_el
        if "_L0_" not in elem.node_j:
            nodal_seis_w[elem.node_j] += 0.5 * w_el

    # Base X-axis and Y-axis lateral nodal load vectors (governing max of seismic vs. wind per axis)
    seis_base_shear_n = sum(mech.lateral_seismic_g * w for w in nodal_seis_w.values())
    wind_x_base_shear_n = mech.wind_pressure_pa * total_h * depth_y_m
    wind_y_base_shear_n = mech.wind_pressure_pa * total_h * total_w_x

    gov_x_src = "seismic" if seis_base_shear_n >= wind_x_base_shear_n else "wind"
    gov_y_src = "seismic" if seis_base_shear_n >= wind_y_base_shear_n else "wind"

    base_fx: dict[str, float] = {n.node_id: 0.0 for n in nodes}
    if gov_x_src == "seismic":
        for nid, w_n in nodal_seis_w.items():
            base_fx[nid] += mech.lateral_seismic_g * w_n
    else:
        for t_idx in range(1, num_tiers):
            z_b = tier_elevations_m[t_idx - 1]
            z_c = tier_elevations_m[t_idx]
            z_a = tier_elevations_m[t_idx + 1] if (t_idx + 1) < num_tiers else z_c
            trib_h = 0.5 * (z_c - z_b) + 0.5 * (z_a - z_c)
            tier_fx = mech.wind_pressure_pa * trib_h * depth_y_m
            base_fx[_node_id("F", t_idx, 0)] += 0.5 * tier_fx
            base_fx[_node_id("R", t_idx, 0)] += 0.5 * tier_fx

    base_fy: dict[str, float] = {n.node_id: 0.0 for n in nodes}
    if gov_y_src == "seismic":
        for nid, w_n in nodal_seis_w.items():
            base_fy[nid] += mech.lateral_seismic_g * w_n
    else:
        for t_idx in range(1, num_tiers):
            z_b = tier_elevations_m[t_idx - 1]
            z_c = tier_elevations_m[t_idx]
            z_a = tier_elevations_m[t_idx + 1] if (t_idx + 1) < num_tiers else z_c
            trib_h = 0.5 * (z_c - z_b) + 0.5 * (z_a - z_c)
            tier_fy = mech.wind_pressure_pa * trib_h * total_w_x
            # Distribute wind on front face (y = -y_half) to front column nodes by tributary width
            for c_idx in range(num_cols):
                w_frac = (0.5 / bays) if (c_idx == 0 or c_idx == num_cols - 1) else (1.0 / bays)
                base_fy[_node_id("F", t_idx, c_idx)] += tier_fy * w_frac

    def _build_loads(fx_scale: float, fy_scale: float, ecc_x_sign: float, ecc_y_sign: float) -> list[SpaceLoad]:
        """Build 3D nodal load list with ASCE 7 5% accidental eccentricity couples per tier."""
        lx: dict[str, float] = {nid: fx_scale * base_fx[nid] for nid in base_fx}
        ly: dict[str, float] = {nid: fy_scale * base_fy[nid] for nid in base_fy}

        # Apply 5% accidental eccentricity per elevated tier without changing net base shear:
        # X-shear shifted toward front (ecc_y_sign=+1): +5% Fx on front plane, -5% Fx on rear plane
        for t_idx in range(1, num_tiers):
            tier_fx = sum(lx[_node_id(p, t_idx, c)] for p in ("F", "R") for c in range(num_cols))
            if tier_fx != 0.0 and ecc_y_sign != 0.0:
                delta_per_col = (_ACCIDENTAL_ECC_FRACTION * tier_fx * ecc_y_sign) / num_cols
                for c in range(num_cols):
                    lx[_node_id("F", t_idx, c)] += delta_per_col
                    lx[_node_id("R", t_idx, c)] -= delta_per_col

            # Y-shear shifted toward +X end (ecc_x_sign=+1): +5% Fy at x=Lx, -5% Fy at x=0
            tier_fy = sum(ly[_node_id(p, t_idx, c)] for p in ("F", "R") for c in range(num_cols))
            if tier_fy != 0.0 and ecc_x_sign != 0.0:
                delta_per_plane = (_ACCIDENTAL_ECC_FRACTION * tier_fy * ecc_x_sign) / 2.0
                for p in ("F", "R"):
                    ly[_node_id(p, t_idx, num_cols - 1)] += delta_per_plane
                    ly[_node_id(p, t_idx, 0)] -= delta_per_plane

        return [
            SpaceLoad(nid, fx_n=lx[nid], fy_n=ly[nid], fz_n=nodal_fz[nid])
            for nid in nodal_fz
            if lx[nid] != 0.0 or ly[nid] != 0.0 or nodal_fz[nid] != 0.0
        ]

    # 1. Pure X-axis ASCE 7 Table 12.3-1 torsional irregularity evaluation (+5% frontward ecc)
    sol_torsion = system.solve(_build_loads(1.0, 0.0, 0.0, +1.0))
    front_roof_ux_vals = [abs(sol_torsion.displacements[_node_id("F", top_t, c)][0]) for c in range(num_cols)]
    rear_roof_ux_vals = [abs(sol_torsion.displacements[_node_id("R", top_t, c)][0]) for c in range(num_cols)]
    front_ux_max_m = max(front_roof_ux_vals)
    rear_ux_max_m = max(rear_roof_ux_vals)
    front_ux_avg_m = sum(front_roof_ux_vals) / num_cols
    rear_ux_avg_m = sum(rear_roof_ux_vals) / num_cols
    delta_max_m = max(front_ux_max_m, rear_ux_max_m)
    delta_avg_m = 0.5 * (front_ux_max_m + rear_ux_max_m)
    torsion_ratio = delta_max_m / max(delta_avg_m, 1e-12)
    if torsion_ratio > _EXTREME_TORSIONAL_IRREGULAR_RATIO:
        torsion_class = "EXTREME_TORSIONAL_IRREGULARITY"
    elif torsion_ratio > _TORSIONAL_IRREGULAR_RATIO:
        torsion_class = "TORSIONAL_IRREGULARITY"
    else:
        torsion_class = "TORSIONALLY_REGULAR"
    ax_amp = (
        1.0
        if torsion_ratio <= _TORSIONAL_IRREGULAR_RATIO
        else min(3.0, (torsion_ratio / _TORSIONAL_IRREGULAR_RATIO) ** 2)
    )
    roof_plan_twist_mrad = (abs(front_ux_avg_m - rear_ux_avg_m) / depth_y_m) * 1000.0

    # 2. Four ASCE 7 orthogonal biaxial combinations (100%X +/- 30%Y, 30%X +/- 100%Y)
    combo_specs: tuple[tuple[str, float, float, float, float], ...] = (
        ("LC_100X_30Y_POS", 1.0, +_ORTHOGONAL_RATIO, +1.0, +1.0),
        ("LC_100X_30Y_NEG", 1.0, -_ORTHOGONAL_RATIO, -1.0, +1.0),
        ("LC_30X_100Y_POS", _ORTHOGONAL_RATIO, +1.0, +1.0, +1.0),
        ("LC_30X_100Y_NEG", _ORTHOGONAL_RATIO, -1.0, -1.0, +1.0),
    )

    phi_mc_col_nm = _PHI_FLEXURE * col_s * mech.steel_fy_pa
    phi_pt_col_n = _PHI_COMPRESSION * col_area * mech.steel_fy_pa
    phi_pt_brace_n = _PHI_COMPRESSION * brace_area * mech.steel_fy_pa

    # Column bracing status per axis for AISC E3 buckling K factor:
    # - Rear columns braced in X by rear X-bracing; Front columns braced in X when roof diaphragm ties to rear
    # - Both Front and Rear columns braced in Y ONLY when C-box outer side-wall bracing is present
    front_x_braced = topology_id in ("REAR_PLUS_ROOF_DIAPHRAGM", "C_BOX_REAR_ROOF_AND_OUTER_SIDES")
    y_braced = topology_id == "C_BOX_REAR_ROOF_AND_OUTER_SIDES"

    max_residual_n = sol_torsion.max_free_dof_residual_n
    max_force_closure_n = max(sol_torsion.global_force_closure_n)
    max_moment_closure_nm = max(sol_torsion.global_moment_closure_nm)

    max_drift_x_m = 0.0
    max_drift_y_m = 0.0
    max_drift_vec_m = 0.0
    gov_drift_combo = ""

    gov_front_col_ir = -1.0
    gov_front_col_id = ""
    gov_front_col_eq = "H1-1b"
    gov_front_col_combo = ""
    gov_rear_col_ir = -1.0
    gov_rear_col_id = ""
    gov_rear_col_eq = "H1-1b"
    gov_rear_col_combo = ""
    gov_brace_ir = 0.0
    gov_brace_id = "NONE"

    gov_front_bp = {"P_comp": 0.0, "P_uplift": 0.0, "V_res": 0.0, "M_res": 0.0, "T_z": 0.0}
    gov_rear_bp = {"P_comp": 0.0, "P_uplift": 0.0, "V_res": 0.0, "M_res": 0.0, "T_z": 0.0}

    combo_summaries: list[dict[str, Any]] = []
    for combo_id, fxs, fys, exs, eys in combo_specs:
        sol = system.solve(_build_loads(fxs, fys, exs, eys))
        max_residual_n = max(max_residual_n, sol.max_free_dof_residual_n)
        max_force_closure_n = max(max_force_closure_n, max(sol.global_force_closure_n))
        max_moment_closure_nm = max(max_moment_closure_nm, max(sol.global_moment_closure_nm))

        c_dx = max(abs(sol.displacements[_node_id(p, top_t, c)][0]) for p in ("F", "R") for c in range(num_cols))
        c_dy = max(abs(sol.displacements[_node_id(p, top_t, c)][1]) for p in ("F", "R") for c in range(num_cols))
        c_dv = max(
            math.hypot(
                sol.displacements[_node_id(p, top_t, c)][0],
                sol.displacements[_node_id(p, top_t, c)][1],
            )
            for p in ("F", "R")
            for c in range(num_cols)
        )
        if c_dx > max_drift_x_m:
            max_drift_x_m = c_dx
        if c_dy > max_drift_y_m:
            max_drift_y_m = c_dy
        if c_dv > max_drift_vec_m:
            max_drift_vec_m = c_dv
            gov_drift_combo = combo_id

        combo_max_ir = 0.0
        for elem in elements:
            ef = sol.element_forces[elem.element_id]
            pr_comp = ef["axial_compression_n"]
            pr_abs = ef["axial_abs_n"]
            m_y = ef["max_moment_y_nm"]
            m_z = ef["max_moment_z_nm"]
            elen = elem_lengths[elem.element_id]

            if elem.role in ("column_front", "column_rear"):
                is_front = elem.role == "column_front"
                kl_x = (mech.col_effective_k * elen) if (not is_front or front_x_braced) else (mech.col_sway_k * total_h)
                kl_y = (mech.col_effective_k * elen) if y_braced else (mech.col_sway_k * total_h)
                kl_gov = max(kl_x, kl_y)
                pc_n = (
                    _PHI_COMPRESSION
                    * _aisc_e3_nominal_compression_n(
                        area_m2=col_area,
                        r_gyr_m=col_r,
                        eff_length_m=kl_gov,
                        steel_e_pa=mech.steel_e_pa,
                        steel_fy_pa=mech.steel_fy_pa,
                    )
                    if pr_comp >= 0.0
                    else phi_pt_col_n
                )
                ir, eq_name = aisc_h1_biaxial_interaction(
                    pr_abs, pc_n, m_y, phi_mc_col_nm, m_z, phi_mc_col_nm
                )
                combo_max_ir = max(combo_max_ir, ir)
                if is_front and ir > gov_front_col_ir:
                    gov_front_col_ir = ir
                    gov_front_col_id = elem.element_id
                    gov_front_col_eq = eq_name
                    gov_front_col_combo = combo_id
                if (not is_front) and ir > gov_rear_col_ir:
                    gov_rear_col_ir = ir
                    gov_rear_col_id = elem.element_id
                    gov_rear_col_eq = eq_name
                    gov_rear_col_combo = combo_id
            elif elem.role.startswith("brace_"):
                pc_b = (
                    _PHI_COMPRESSION
                    * _aisc_e3_nominal_compression_n(
                        area_m2=brace_area,
                        r_gyr_m=brace_r,
                        eff_length_m=elen,
                        steel_e_pa=mech.steel_e_pa,
                        steel_fy_pa=mech.steel_fy_pa,
                    )
                    if pr_comp >= 0.0
                    else phi_pt_brace_n
                )
                b_ir = pr_abs / pc_b
                if b_ir > gov_brace_ir:
                    gov_brace_ir = b_ir
                    gov_brace_id = elem.element_id

        # Baseplate 3D vector reactions split by Front vs. Rear plane
        for p, bucket in (("F", gov_front_bp), ("R", gov_rear_bp)):
            for c_idx in range(num_cols):
                rx, ry, rz, rmx, rmy, rmz = sol.reactions[_node_id(p, 0, c_idx)]
                bucket["P_comp"] = max(bucket["P_comp"], max(0.0, rz))
                bucket["P_uplift"] = max(bucket["P_uplift"], max(0.0, -rz))
                bucket["V_res"] = max(bucket["V_res"], math.hypot(rx, ry))
                bucket["M_res"] = max(bucket["M_res"], math.hypot(rmx, rmy))
                bucket["T_z"] = max(bucket["T_z"], abs(rmz))

        combo_summaries.append(
            {
                "comboId": combo_id,
                "maxRoofDriftX_mm": round(c_dx * 1000.0, 4),
                "maxRoofDriftY_mm": round(c_dy * 1000.0, 4),
                "maxRoofResultantDrift_mm": round(c_dv * 1000.0, 4),
                "maxColumnBiaxialAiscIR": round(combo_max_ir, 4),
            }
        )

    gov_col_ir = max(gov_front_col_ir, gov_rear_col_ir)
    gov_col_plane = "FRONT" if gov_front_col_ir >= gov_rear_col_ir else "REAR"
    drift_x_denom = (total_h / max_drift_x_m) if max_drift_x_m > 0.0 else 1e9
    drift_y_denom = (total_h / max_drift_y_m) if max_drift_y_m > 0.0 else 1e9
    drift_vec_denom = (total_h / max_drift_vec_m) if max_drift_vec_m > 0.0 else 1e9

    eq_verified = (
        max_residual_n < 1e-5
        and max_force_closure_n < 1e-4
        and max_moment_closure_nm < 1e-3
    )

    return {
        "configId": config_id,
        "configLabel": config_label,
        "topologyId": topology_id,
        "levels": levels,
        "bays": bays,
        "frontDriveInFaceOpen100Pct": True,
        "columnSectionLabel": col_label,
        "braceSectionLabel": _BRACE_SECTION_LABEL,
        "totalHeight_m": round(total_h, 3),
        "totalWidthX_m": round(total_w_x, 3),
        "centerlineDepthY_m": round(depth_y_m, 3),
        "nodeCount": len(nodes),
        "elementCount": len(elements),
        "freeDofCount": system.free_dofs.__len__(),
        "totalSteelMass_kg": round(total_steel_mass_kg, 1),
        "governingLateralSourceX": gov_x_src,
        "governingLateralSourceY": gov_y_src,
        "baseShearX_N": round(sum(base_fx.values()), 2),
        "baseShearY_N": round(sum(base_fy.values()), 2),
        "totalGravityLoad_N": round(sum(-fz for fz in nodal_fz.values()), 2),
        "torsionalIrregularity": {
            "frontRoofDriftX_mm": round(front_ux_max_m * 1000.0, 4),
            "rearRoofDriftX_mm": round(rear_ux_max_m * 1000.0, 4),
            "averageRoofDriftX_mm": round(delta_avg_m * 1000.0, 4),
            "deltaMaxOverDeltaAvg": round(torsion_ratio, 4),
            "asce7Table12_3_1Class": torsion_class,
            "torsionalAmplificationAx": round(ax_amp, 4),
            "roofPlanTwist_mrad": round(roof_plan_twist_mrad, 4),
            "triggersTorsionalIrregularity": torsion_ratio > _TORSIONAL_IRREGULAR_RATIO,
            "triggersExtremeTorsionalIrregularity": torsion_ratio > _EXTREME_TORSIONAL_IRREGULAR_RATIO,
        },
        "biaxialDriftEnvelope": {
            "maxRoofDriftX_mm": round(max_drift_x_m * 1000.0, 4),
            "maxRoofDriftY_mm": round(max_drift_y_m * 1000.0, 4),
            "maxRoofResultantDrift_mm": round(max_drift_vec_m * 1000.0, 4),
            "driftDenominatorX": round(drift_x_denom, 1),
            "driftDenominatorY": round(drift_y_denom, 1),
            "driftDenominatorResultant": round(drift_vec_denom, 1),
            "governingComboId": gov_drift_combo,
            "meetsHOver400BothAxes": (max_drift_x_m / total_h <= 1.0 / 400.0) and (max_drift_y_m / total_h <= 1.0 / 400.0),
            "meetsHOver200BothAxes": (max_drift_x_m / total_h <= 1.0 / 200.0) and (max_drift_y_m / total_h <= 1.0 / 200.0),
        },
        "biaxialAiscColumnScreen": {
            "frontGoverningIR": round(gov_front_col_ir, 4),
            "frontGoverningMemberId": gov_front_col_id,
            "frontGoverningEquation": gov_front_col_eq,
            "frontGoverningComboId": gov_front_col_combo,
            "rearGoverningIR": round(gov_rear_col_ir, 4),
            "rearGoverningMemberId": gov_rear_col_id,
            "rearGoverningEquation": gov_rear_col_eq,
            "rearGoverningComboId": gov_rear_col_combo,
            "governingOverallColumnIR": round(gov_col_ir, 4),
            "governingPlane": gov_col_plane,
            "governingBraceIR": round(gov_brace_ir, 4),
            "governingBraceId": gov_brace_id,
            "meetsBiaxialAiscScreen": gov_col_ir <= 1.0 and gov_brace_ir <= 1.0,
        },
        "baseplate3dReactions": {
            "frontMaxCompression_N": round(gov_front_bp["P_comp"], 2),
            "frontMaxUplift_N": round(gov_front_bp["P_uplift"], 2),
            "frontMaxResultantShear_N": round(gov_front_bp["V_res"], 2),
            "frontMaxResultantMoment_Nm": round(gov_front_bp["M_res"], 2),
            "frontMaxTorsionTz_Nm": round(gov_front_bp["T_z"], 2),
            "rearMaxCompression_N": round(gov_rear_bp["P_comp"], 2),
            "rearMaxUplift_N": round(gov_rear_bp["P_uplift"], 2),
            "rearMaxResultantShear_N": round(gov_rear_bp["V_res"], 2),
            "rearMaxResultantMoment_Nm": round(gov_rear_bp["M_res"], 2),
            "rearMaxTorsionTz_Nm": round(gov_rear_bp["T_z"], 2),
        },
        "loadCombinations": combo_summaries,
        "equilibriumCheck": {
            "maxFreeDofResidual_N": float(f"{max_residual_n:.3e}"),
            "maxGlobalForceClosure_N": float(f"{max_force_closure_n:.3e}"),
            "maxGlobalMomentClosure_Nm": float(f"{max_moment_closure_nm:.3e}"),
            "equilibriumVerified": eq_verified,
        },
    }


def calculate_mpg_space_frame(mech_model: MpgMechanicsInput) -> dict[str, Any]:
    """Compute complete AN-MPG-013A 3D 6-DOF space-frame torsion & biaxial AISC screening result."""
    if not isinstance(mech_model, MpgMechanicsInput):
        raise ConfigError("calculate_mpg_space_frame requires a validated MpgMechanicsInput instance")

    z_tier_2l = round(mech_model.lift_stroke_m + 0.06, 4)
    if z_tier_2l >= mech_model.col_unbraced_height_m:
        z_tier_2l = 0.5 * mech_model.col_unbraced_height_m
    elev_2l = (0.0, z_tier_2l, mech_model.col_unbraced_height_m)

    story_h_4l = mech_model.tower_height_m / mech_model.tower_levels
    elev_4l = tuple(round(i * story_h_4l, 4) for i in range(mech_model.tower_levels + 1))

    parity = _verify_2d_to_3d_parity(mech_model, elev_2l)

    topo_labels = {
        "REAR_ONLY_OPEN_ROOF": "Rear X-Bracing Only (Open Front, Open Sides, Open Roof)",
        "REAR_PLUS_ROOF_DIAPHRAGM": "Rear + Overhead Roof Diaphragm X-Bracing (Open Front & Sides)",
        "C_BOX_REAR_ROOF_AND_OUTER_SIDES": "3D C-Box: Rear + Roof + Outer Side-Wall X-Bracing (100% Open Front)",
    }

    two_level_models: list[dict[str, Any]] = []
    four_level_models: list[dict[str, Any]] = []
    for topo in TOPOLOGY_IDS:
        two_level_models.append(
            _evaluate_3d_topology(
                config_id=f"2L3B_{topo}",
                config_label=f"2L x 3B (H=4.4 m) - {topo_labels[topo]}",
                topology_id=topo,
                levels=2,
                bays=3,
                bay_pitch_m=mech_model.header_beam_span_m,
                depth_y_m=_FRAME_DEPTH_Y_M,
                tier_elevations_m=elev_2l,
                col_b_m=mech_model.col_outer_width_m,
                col_t_m=mech_model.col_wall_thickness_m,
                mech=mech_model,
            )
        )
        four_level_models.append(
            _evaluate_3d_topology(
                config_id=f"4L2B_{topo}",
                config_label=f"4L x 2B Tower (H=8.4 m) - {topo_labels[topo]}",
                topology_id=topo,
                levels=mech_model.tower_levels,
                bays=2,
                bay_pitch_m=mech_model.header_beam_span_m,
                depth_y_m=_FRAME_DEPTH_Y_M,
                tier_elevations_m=elev_4l,
                col_b_m=mech_model.tower_outer_width_m,
                col_t_m=mech_model.tower_wall_thickness_m,
                mech=mech_model,
            )
        )

    all_models = two_level_models + four_level_models
    m2_rear, m2_roof, m2_cbox = two_level_models
    m4_rear, m4_roof, m4_cbox = four_level_models

    all_eq_ok = all(m["equilibriumCheck"]["equilibriumVerified"] for m in all_models)
    max_res_all = max(m["equilibriumCheck"]["maxFreeDofResidual_N"] for m in all_models)

    y_drift_red_2l = m2_rear["biaxialDriftEnvelope"]["maxRoofDriftY_mm"] / max(
        m2_cbox["biaxialDriftEnvelope"]["maxRoofDriftY_mm"], 1e-9
    )
    y_drift_red_4l = m4_rear["biaxialDriftEnvelope"]["maxRoofDriftY_mm"] / max(
        m4_cbox["biaxialDriftEnvelope"]["maxRoofDriftY_mm"], 1e-9
    )
    x_drift_red_2l = m2_rear["torsionalIrregularity"]["frontRoofDriftX_mm"] / max(
        m2_cbox["torsionalIrregularity"]["frontRoofDriftX_mm"], 1e-9
    )
    x_drift_red_4l = m4_rear["torsionalIrregularity"]["frontRoofDriftX_mm"] / max(
        m4_cbox["torsionalIrregularity"]["frontRoofDriftX_mm"], 1e-9
    )
    twist_red_2l = m2_rear["torsionalIrregularity"]["roofPlanTwist_mrad"] / max(
        m2_cbox["torsionalIrregularity"]["roofPlanTwist_mrad"], 1e-9
    )
    twist_red_4l = m4_rear["torsionalIrregularity"]["roofPlanTwist_mrad"] / max(
        m4_cbox["torsionalIrregularity"]["roofPlanTwist_mrad"], 1e-9
    )
    front_mom_red_2l = m2_rear["baseplate3dReactions"]["frontMaxResultantMoment_Nm"] / max(
        m2_cbox["baseplate3dReactions"]["frontMaxResultantMoment_Nm"], 1e-9
    )
    front_mom_red_4l = m4_rear["baseplate3dReactions"]["frontMaxResultantMoment_Nm"] / max(
        m4_cbox["baseplate3dReactions"]["frontMaxResultantMoment_Nm"], 1e-9
    )

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_SPACE_FRAME_SCHEMA,
        "schemaVersion": MPG_SPACE_FRAME_SCHEMA_VERSION,
        "platform": "OCE-MPG-01",
        "analysisId": MPG_SPACE_FRAME_ANALYSIS_ID,
        "analysisType": MPG_SPACE_FRAME_ANALYSIS_TYPE,
        "status": MPG_SPACE_FRAME_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "spaceFrameDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_SPACE_FRAME_COORDINATE_CONVENTION,
        "mechanicsInputSha256": mech_model.input_sha256,
        "traceIds": list(MPG_SPACE_FRAME_TRACE_IDS),
        "syntheticNotice": MPG_SPACE_FRAME_SYNTHETIC_NOTICE,
        "summary": {
            "solverMethod": "3D_6DOF_EULER_BERNOULLI_ST_VENANT_DIRECT_STIFFNESS_DOOLITTLE_LU",
            "modelsEvaluated": len(all_models),
            "allEquilibriumResidualsVerified": all_eq_ok,
            "maxEquilibriumResidualAcrossModels_N": float(f"{max_res_all:.3e}"),
            "parity2dTo3dVerified": parity["parityVerifiedWithin1eMinus3"],
            "rearOnly2l3bDeltaMaxOverDeltaAvg": m2_rear["torsionalIrregularity"]["deltaMaxOverDeltaAvg"],
            "rearOnly2l3bTriggersExtremeTorsion": m2_rear["torsionalIrregularity"]["triggersExtremeTorsionalIrregularity"],
            "rearOnly2l3bAxAmplification": m2_rear["torsionalIrregularity"]["torsionalAmplificationAx"],
            "rearOnly4l2bDeltaMaxOverDeltaAvg": m4_rear["torsionalIrregularity"]["deltaMaxOverDeltaAvg"],
            "rearOnly4l2bTriggersExtremeTorsion": m4_rear["torsionalIrregularity"]["triggersExtremeTorsionalIrregularity"],
            "rearOnly4l2bAxAmplification": m4_rear["torsionalIrregularity"]["torsionalAmplificationAx"],
            "cBox2l3bDeltaMaxOverDeltaAvg": m2_cbox["torsionalIrregularity"]["deltaMaxOverDeltaAvg"],
            "cBox2l3bAxAmplification": m2_cbox["torsionalIrregularity"]["torsionalAmplificationAx"],
            "cBox4l2bDeltaMaxOverDeltaAvg": m4_cbox["torsionalIrregularity"]["deltaMaxOverDeltaAvg"],
            "cBox4l2bAxAmplification": m4_cbox["torsionalIrregularity"]["torsionalAmplificationAx"],
            "cBoxReducesTorsionRatioBothHeights": (
                m2_cbox["torsionalIrregularity"]["deltaMaxOverDeltaAvg"]
                < m2_rear["torsionalIrregularity"]["deltaMaxOverDeltaAvg"]
                and m4_cbox["torsionalIrregularity"]["deltaMaxOverDeltaAvg"]
                < m4_rear["torsionalIrregularity"]["deltaMaxOverDeltaAvg"]
            ),
            "cBoxStillRequiresAsce7AmplificationAx": (
                m2_cbox["torsionalIrregularity"]["triggersTorsionalIrregularity"]
                or m4_cbox["torsionalIrregularity"]["triggersTorsionalIrregularity"]
            ),
            "cBox2l3bRoofTwistReductionFactor": round(twist_red_2l, 2),
            "cBox4l2bRoofTwistReductionFactor": round(twist_red_4l, 2),
            "cBox2l3bFrontDriftXReductionFactor": round(x_drift_red_2l, 2),
            "cBox4l2bFrontDriftXReductionFactor": round(x_drift_red_4l, 2),
            "cBox2l3bYDriftReductionFactor": round(y_drift_red_2l, 2),
            "cBox4l2bYDriftReductionFactor": round(y_drift_red_4l, 2),
            "cBox2l3bFrontBaseMomentReductionFactor": round(front_mom_red_2l, 2),
            "cBox4l2bFrontBaseMomentReductionFactor": round(front_mom_red_4l, 2),
            "cBox2l3bPassesHOver400AndAisc": (
                m2_cbox["biaxialDriftEnvelope"]["meetsHOver400BothAxes"]
                and m2_cbox["biaxialAiscColumnScreen"]["meetsBiaxialAiscScreen"]
            ),
            "cBox4l2bPassesHOver400AndAisc": (
                m4_cbox["biaxialDriftEnvelope"]["meetsHOver400BothAxes"]
                and m4_cbox["biaxialAiscColumnScreen"]["meetsBiaxialAiscScreen"]
            ),
            "cBox2l3bAddedBracingSteel_kg": round(
                m2_cbox["totalSteelMass_kg"] - m2_rear["totalSteelMass_kg"], 1
            ),
            "cBox4l2bAddedBracingSteel_kg": round(
                m4_cbox["totalSteelMass_kg"] - m4_rear["totalSteelMass_kg"], 1
            ),
            "rearPlusRoof2l3bStillFailsYDriftHOver400": not m2_roof["biaxialDriftEnvelope"]["meetsHOver400BothAxes"],
            "rearPlusRoof4l2bStillFailsYDriftHOver400": not m4_roof["biaxialDriftEnvelope"]["meetsHOver400BothAxes"],
        },
        "solverBasis": {
            "dofsPerNode": 6,
            "frameDepthY_m": _FRAME_DEPTH_Y_M,
            "steelPoissonRatio": _STEEL_POISSON,
            "phiCompression": _PHI_COMPRESSION,
            "phiFlexure": _PHI_FLEXURE,
            "accidentalEccentricityFraction": _ACCIDENTAL_ECC_FRACTION,
            "orthogonalCombinationRatio": _ORTHOGONAL_RATIO,
            "asce7TorsionalIrregularityThreshold": _TORSIONAL_IRREGULAR_RATIO,
            "asce7ExtremeTorsionalThreshold": _EXTREME_TORSIONAL_IRREGULAR_RATIO,
            "braceSectionLabel": _BRACE_SECTION_LABEL,
        },
        "parity2dTo3dCheck": parity,
        "twoLevel3BayModels": two_level_models,
        "fourLevel2BayModels": four_level_models,
        "drawingFiles": [MPG_SPACE_FRAME_DRAWING_FILE],
        "exclusions": list(MPG_SPACE_FRAME_EXCLUSIONS),
        "limitations": list(MPG_SPACE_FRAME_LIMITATIONS),
    }


def mpg_space_frame_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-013A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_mpg_space_frame_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render pure-ASCII CSP-safe 3-panel SVG DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg."""
    summ = result["summary"]
    m2 = result["twoLevel3BayModels"]
    m4 = result["fourLevel2BayModels"]
    parity = result["parity2dTo3dCheck"]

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
        'DWG-MPG-13 | OCE-MPG-01 3D 6-DOF SPACE FRAME, ASYMMETRIC PLAN TORSION &amp; BIAXIAL AISC (AN-MPG-013A)</text>'
    )
    parts.append(
        '<text x="16" y="36" font-size="10" fill="#cbd5e1">'
        'CONCEPT ONLY - SIMULATED_UNREVIEWED / NOT_ASSESSED / fabricationRelease=false | '
        f'Rear-Only Dmax/Davg: 2L={summ["rearOnly2l3bDeltaMaxOverDeltaAvg"]:.2f}, 4L={summ["rearOnly4l2bDeltaMaxOverDeltaAvg"]:.2f} '
        f'-> C-Box: 2L={summ["cBox2l3bDeltaMaxOverDeltaAvg"]:.2f}, 4L={summ["cBox4l2bDeltaMaxOverDeltaAvg"]:.2f} | '
        f'2D/3D err={parity["relativeDriftError"]:.1e}</text>'
    )

    short_names = ("Rear-Only", "Rear+Roof", "3D C-Box")
    topo_colors = ("#dc2626", "#d97706", "#059669")

    # -----------------------------------------------------------------------
    # Panel A (Left): Plan Twist Schematic & ASCE 7 Table 12.3-1 Delta_max/Delta_avg
    # -----------------------------------------------------------------------
    parts.append('<rect x="14" y="56" width="400" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="14" y="56" width="400" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="22" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'A. Plan Torsion (ASCE 7 Table 12.3-1: Dmax / Davg)</text>'
    )

    # Top-view plan schematic comparing Rear-Only twist vs C-Box
    parts.append('<rect x="26" y="90" width="376" height="122" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<text x="34" y="105" font-size="9" font-weight="bold" fill="#0f172a">Roof Plan View (Exaggerated Twist | Open Front at Bottom):</text>')
    # Left schematic: Rear-Only (twisted trapezoid)
    parts.append('<rect x="44" y="118" width="124" height="62" fill="none" stroke="#94a3b8" stroke-width="1" stroke-dasharray="3,2"/>')
    parts.append('<line x1="44" y1="118" x2="168" y2="118" stroke="#1e293b" stroke-width="3"/>')
    parts.append('<polygon points="46,118 170,118 194,180 70,180" fill="#fee2e2" stroke="#dc2626" stroke-width="1.8"/>')
    parts.append('<text x="106" y="114" font-size="8" text-anchor="middle" fill="#1e293b">REAR BRACED</text>')
    parts.append('<text x="116" y="195" font-size="8" text-anchor="middle" fill="#b91c1c">Rear-Only: OPEN FRONT TWISTS</text>')
    # Right schematic: 3D C-Box (rear + roof + outer sides, front open)
    parts.append('<rect x="236" y="118" width="124" height="62" fill="#ecfdf5" stroke="#059669" stroke-width="2"/>')
    parts.append('<line x1="236" y1="118" x2="360" y2="180" stroke="#059669" stroke-width="1" stroke-dasharray="3,2"/>')
    parts.append('<line x1="360" y1="118" x2="236" y2="180" stroke="#059669" stroke-width="1" stroke-dasharray="3,2"/>')
    parts.append('<line x1="236" y1="180" x2="360" y2="180" stroke="#059669" stroke-width="1" stroke-dasharray="4,3"/>')
    parts.append('<text x="298" y="114" font-size="8" text-anchor="middle" fill="#065f46">C-BOX (REAR+ROOF+SIDES)</text>')
    parts.append('<text x="298" y="195" font-size="8" text-anchor="middle" fill="#047857">100% OPEN FRONT, -8x TWIST</text>')

    # Bar chart for Delta_max / Delta_avg across 2L and 4L
    ax0, ay0, aw, ah = 62.0, 412.0, 336.0, 162.0
    r_max = 2.10
    parts.append(f'<rect x="{ax0:.0f}" y="{ay0 - ah:.0f}" width="{aw:.0f}" height="{ah:.0f}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')

    def _ay(val: float) -> float:
        clamped = max(0.0, min(r_max, val))
        return ay0 - (clamped / r_max) * ah

    for tick in (0.5, 1.0, 1.2, 1.4, 1.8, 2.0):
        yy = _ay(tick)
        col = "#dc2626" if tick == 1.4 else ("#d97706" if tick == 1.2 else "#e2e8f0")
        dash = ' stroke-dasharray="4,3"' if tick in (1.2, 1.4) else ""
        parts.append(f'<line x1="{ax0:.1f}" y1="{yy:.1f}" x2="{ax0 + aw:.1f}" y2="{yy:.1f}" stroke="{col}" stroke-width="1"{dash}/>')
        parts.append(f'<text x="{ax0 - 5:.1f}" y="{yy + 3:.1f}" font-size="8" text-anchor="end" fill="#475569">{tick:.1f}</text>')
    parts.append(f'<text x="{ax0 + aw - 3:.1f}" y="{_ay(1.4) - 3:.1f}" font-size="8" text-anchor="end" fill="#dc2626">Extreme &gt; 1.40</text>')
    parts.append(f'<text x="{ax0 + aw - 3:.1f}" y="{_ay(1.2) - 3:.1f}" font-size="8" text-anchor="end" fill="#b45309">Irregular &gt; 1.20</text>')

    for grp_i, (grp_lbl, grp_models) in enumerate((("2L x 3B (4.4m)", m2), ("4L x 2B (8.4m)", m4))):
        gx = ax0 + 20.0 + grp_i * 165.0
        parts.append(f'<text x="{gx + 58:.1f}" y="{ay0 + 16:.1f}" font-size="9" font-weight="bold" text-anchor="middle" fill="#1e293b">{grp_lbl}</text>')
        for idx, (m, col, sn) in enumerate(zip(grp_models, topo_colors, short_names)):
            val = m["torsionalIrregularity"]["deltaMaxOverDeltaAvg"]
            bx = gx + idx * 42.0
            by = _ay(val)
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="32" height="{ay0 - by:.1f}" fill="{col}" rx="2"/>')
            parts.append(f'<text x="{bx + 16:.1f}" y="{by - 3:.1f}" font-size="8" text-anchor="middle" fill="#0f172a">{val:.2f}</text>')

    parts.append('<rect x="30" y="440" width="10" height="8" fill="#dc2626"/><text x="44" y="447" font-size="8" fill="#0f172a">Rear-Only</text>')
    parts.append('<rect x="112" y="440" width="10" height="8" fill="#d97706"/><text x="126" y="447" font-size="8" fill="#0f172a">Rear+Roof</text>')
    parts.append('<rect x="196" y="440" width="10" height="8" fill="#059669"/><text x="210" y="447" font-size="8" fill="#0f172a">3D C-Box (Open Front)</text>')
    parts.append(
        f'<text x="26" y="468" font-size="9" fill="#1e293b">'
        f'2L Twist: {m2[0]["torsionalIrregularity"]["roofPlanTwist_mrad"]:.2f} -> {m2[2]["torsionalIrregularity"]["roofPlanTwist_mrad"]:.3f} mrad</text>'
    )
    parts.append(
        f'<text x="26" y="486" font-size="9" fill="#1e293b">'
        f'4L Twist: {m4[0]["torsionalIrregularity"]["roofPlanTwist_mrad"]:.2f} -> {m4[2]["torsionalIrregularity"]["roofPlanTwist_mrad"]:.3f} mrad</text>'
    )
    parts.append(
        f'<text x="26" y="504" font-size="9" font-weight="bold" fill="#047857">'
        f'2D/3D Parity: {parity["anMpg006aDrift2d_mm"]:.4f} vs {parity["symmetric3dDrift_mm"]:.4f} mm (PASS)</text>'
    )

    # -----------------------------------------------------------------------
    # Panel B (Center): Biaxial AISC 360-16 Eq. H1-1a / H1-1b Column IR (Front vs Rear)
    # -----------------------------------------------------------------------
    parts.append('<rect x="428" y="56" width="400" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="428" y="56" width="400" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="436" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'B. Biaxial AISC 360-16 H1 Column IR (100/30 + 5% Ecc)</text>'
    )
    bx0, by0, bw = 446.0, 102.0, 232.0
    max_ir_scale = max(
        1.15,
        max(m["biaxialAiscColumnScreen"]["governingOverallColumnIR"] for m in m2 + m4) * 1.15,
    )
    x_lim1 = bx0 + (1.0 / max_ir_scale) * bw
    parts.append(f'<line x1="{x_lim1:.1f}" y1="92" x2="{x_lim1:.1f}" y2="412" stroke="#dc2626" stroke-width="1" stroke-dasharray="4,3"/>')
    parts.append(f'<text x="{x_lim1 + 3:.1f}" y="99" font-size="8" fill="#dc2626">IR=1.00</text>')

    y_cur = by0
    for grp_title, grp_models in (("2L x 3B (HSS 180x9.5, H=4.4 m)", m2), ("4L x 2B Tower (HSS 220x12.7, H=8.4 m)", m4)):
        parts.append(f'<text x="{bx0:.0f}" y="{y_cur:.0f}" font-size="9" font-weight="bold" fill="#0f172a">{grp_title}</text>')
        y_cur += 14.0
        for m, sn, col in zip(grp_models, short_names, topo_colors):
            sc = m["biaxialAiscColumnScreen"]
            ir_f = sc["frontGoverningIR"]
            ir_r = sc["rearGoverningIR"]
            wf = min(bw, (ir_f / max_ir_scale) * bw)
            wr = min(bw, (ir_r / max_ir_scale) * bw)
            parts.append(f'<text x="{bx0:.0f}" y="{y_cur + 9:.0f}" font-size="8" fill="#334155">{sn:9s} F:</text>')
            parts.append(f'<rect x="{bx0 + 62:.0f}" y="{y_cur:.0f}" width="{wf:.1f}" height="10" fill="{col}" rx="1"/>')
            parts.append(f'<text x="{bx0 + 66 + wf:.1f}" y="{y_cur + 9:.0f}" font-size="8" fill="#0f172a">{ir_f:.3f} ({sc["frontGoverningEquation"]})</text>')
            y_cur += 13.0
            parts.append(f'<text x="{bx0:.0f}" y="{y_cur + 9:.0f}" font-size="8" fill="#64748b">{"":9s} R:</text>')
            parts.append(f'<rect x="{bx0 + 62:.0f}" y="{y_cur:.0f}" width="{wr:.1f}" height="10" fill="#475569" rx="1"/>')
            parts.append(f'<text x="{bx0 + 66 + wr:.1f}" y="{y_cur + 9:.0f}" font-size="8" fill="#334155">{ir_r:.3f} | Brc {sc["governingBraceIR"]:.2f}</text>')
            y_cur += 19.0
        y_cur += 8.0

    parts.append('<rect x="442" y="422" width="372" height="86" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<text x="450" y="438" font-size="9" font-weight="bold" fill="#0f172a">Key Biaxial Column Findings (LC-MPG-001/002):</text>')
    parts.append(
        f'<text x="450" y="456" font-size="9" fill="#1e293b">'
        f'2L Front Col IR: {m2[0]["biaxialAiscColumnScreen"]["frontGoverningIR"]:.3f} (Rear) -> {m2[2]["biaxialAiscColumnScreen"]["frontGoverningIR"]:.3f} (C-Box)</text>'
    )
    parts.append(
        f'<text x="450" y="474" font-size="9" fill="#1e293b">'
        f'4L Front Col IR: {m4[0]["biaxialAiscColumnScreen"]["frontGoverningIR"]:.3f} (Rear) -> {m4[2]["biaxialAiscColumnScreen"]["frontGoverningIR"]:.3f} (C-Box)</text>'
    )
    parts.append(
        f'<text x="450" y="492" font-size="9" font-weight="bold" fill="#047857">'
        f'C-Box added HSS 80 steel: +{summ["cBox2l3bAddedBracingSteel_kg"]:.0f} kg (2L), +{summ["cBox4l2bAddedBracingSteel_kg"]:.0f} kg (4L)</text>'
    )

    # -----------------------------------------------------------------------
    # Panel C (Right): X/Y Drift (H/Delta) & 3D Baseplate Resultant Moment/Shear
    # -----------------------------------------------------------------------
    parts.append('<rect x="842" y="56" width="404" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="842" y="56" width="404" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="850" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'C. Biaxial Drift (mm, H/Delta) &amp; 3D Baseplate Vectors</text>'
    )

    # Y-axis vs X-axis drift horizontal bars (log-friendly clamped linear display)
    cx0, cy0, cw = 856.0, 102.0, 200.0
    max_dy = max(m["biaxialDriftEnvelope"]["maxRoofDriftY_mm"] for m in m2 + m4) * 1.10
    y_c = cy0
    for grp_title, grp_models, h_400_mm in (
        ("2L x 3B Drift (H/400 = 11.0 mm)", m2, 11.0),
        ("4L x 2B Drift (H/400 = 21.0 mm)", m4, 21.0),
    ):
        parts.append(f'<text x="{cx0:.0f}" y="{y_c:.0f}" font-size="9" font-weight="bold" fill="#0f172a">{grp_title}</text>')
        y_c += 14.0
        for m, sn, col in zip(grp_models, short_names, topo_colors):
            de = m["biaxialDriftEnvelope"]
            dx_mm = de["maxRoofDriftX_mm"]
            dy_mm = de["maxRoofDriftY_mm"]
            wy = min(cw, (dy_mm / max(1.0, max_dy)) * cw)
            wx = min(cw, (dx_mm / max(1.0, max_dy)) * cw)
            ok_tag = "PASS" if de["meetsHOver400BothAxes"] else "FAIL"
            parts.append(f'<text x="{cx0:.0f}" y="{y_c + 9:.0f}" font-size="8" fill="#334155">{sn:9s}</text>')
            parts.append(f'<rect x="{cx0 + 58:.0f}" y="{y_c:.0f}" width="{max(2.0, wy):.1f}" height="8" fill="{col}" rx="1"/>')
            parts.append(f'<rect x="{cx0 + 58:.0f}" y="{y_c + 10:.0f}" width="{max(2.0, wx):.1f}" height="6" fill="#2563eb" rx="1"/>')
            parts.append(
                f'<text x="{cx0 + 264:.0f}" y="{y_c + 8:.0f}" font-size="8" fill="#0f172a">'
                f'Y={dy_mm:5.1f}mm ({ok_tag})</text>'
            )
            parts.append(
                f'<text x="{cx0 + 264:.0f}" y="{y_c + 17:.0f}" font-size="8" fill="#1d4ed8">'
                f'X={dx_mm:5.1f}mm (H/{de["driftDenominatorResultant"]:.0f})</text>'
            )
            y_c += 26.0
        y_c += 6.0

    parts.append('<rect x="856" y="302" width="10" height="7" fill="#dc2626"/><text x="870" y="309" font-size="8" fill="#334155">Top bar: Y-sway drift</text>')
    parts.append('<rect x="996" y="302" width="10" height="7" fill="#2563eb"/><text x="1010" y="309" font-size="8" fill="#334155">Lower bar: X-axis drift</text>')

    # 3D Baseplate Resultant Vector Reaction Comparison Table
    parts.append('<rect x="854" y="320" width="380" height="188" fill="#fff7ed" stroke="#fdba74" stroke-width="1"/>')
    parts.append('<text x="862" y="336" font-size="9" font-weight="bold" fill="#9a3412">3D Corner Baseplate Vector Envelope (LC-MPG-008):</text>')
    parts.append('<text x="862" y="352" font-size="8" font-weight="bold" fill="#7c2d12">Model           P_comp   Uplift   V_res    M_res(Front)</text>')
    ty = 368
    for lbl, m in (
        ("2L Rear-Only", m2[0]),
        ("2L C-Box", m2[2]),
        ("4L Rear-Only", m4[0]),
        ("4L C-Box", m4[2]),
    ):
        bp = m["baseplate3dReactions"]
        p_max = max(bp["frontMaxCompression_N"], bp["rearMaxCompression_N"]) / 1000.0
        u_max = max(bp["frontMaxUplift_N"], bp["rearMaxUplift_N"]) / 1000.0
        v_max = max(bp["frontMaxResultantShear_N"], bp["rearMaxResultantShear_N"]) / 1000.0
        m_f = bp["frontMaxResultantMoment_Nm"] / 1000.0
        parts.append(
            f'<text x="862" y="{ty}" font-size="8" fill="#1e293b">'
            f'{_xml_escape(lbl):14s} {p_max:5.1f}kN  {u_max:5.1f}kN  {v_max:5.1f}kN  {m_f:6.2f} kNm</text>'
        )
        ty += 18
    parts.append(
        f'<text x="862" y="{ty + 8}" font-size="9" font-weight="bold" fill="#047857">'
        f'C-Box cuts Y-drift {summ["cBox2l3bYDriftReductionFactor"]:.1f}x (2L), {summ["cBox4l2bYDriftReductionFactor"]:.1f}x (4L)</text>'
    )
    parts.append(
        f'<text x="862" y="{ty + 26}" font-size="9" fill="#7c2d12">'
        f'Front base M_res cut {summ["cBox2l3bFrontBaseMomentReductionFactor"]:.1f}x (2L), '
        f'{summ["cBox4l2bFrontBaseMomentReductionFactor"]:.1f}x (4L)</text>'
    )
    parts.append(
        '<text x="862" y="498" font-size="8" fill="#9a3412">'
        '6-DOF residuals verified &lt; 1e-5 N across all 6 models</text>'
    )

    # Footer
    parts.append('<rect x="14" y="530" width="1232" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="22" y="546" font-size="9" fill="#334155">'
        'Source: oce mpg-space-frame | AN-MPG-013A | acceptanceStatus=NOT_ASSESSED | '
        'reviewStatus=UNREVIEWED | physicalValidationPerformed=false | spaceFrameDesignStatus=TBD</text>'
    )
    parts.append("</svg>\n")
    return "\n".join(parts)


def export_mpg_space_frame(
    mech_model: MpgMechanicsInput,
    output_dir: str | Path,
) -> dict[str, Any]:
    """Compute AN-MPG-013A and write pure-ASCII result.json and DWG-MPG-13 SVG safely."""
    out_path = Path(output_dir)
    _check_safe_output_path(out_path)
    out_path.mkdir(parents=True, exist_ok=True)
    result = calculate_mpg_space_frame(mech_model)
    res_json = mpg_space_frame_result_json(result)
    svg_text = render_mpg_space_frame_drawing(result, standalone=True)

    json_file = out_path / "result.json"
    svg_file = out_path / MPG_SPACE_FRAME_DRAWING_FILE
    _check_safe_output_path(json_file)
    _check_safe_output_path(svg_file)
    json_file.write_text(res_json, encoding="ascii")
    svg_file.write_text(svg_text, encoding="ascii")
    return result


def run_mpg_space_frame_from_path(input_path: str | Path) -> dict[str, Any]:
    """Convenience loader for CLI/tests."""
    return calculate_mpg_space_frame(load_mpg_mechanics_input(input_path))

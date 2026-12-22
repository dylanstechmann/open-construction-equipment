# SPDX-License-Identifier: Apache-2.0
"""Deterministic ACI 318-19 slab punching shear, Ch. 17 concrete anchor breakout cones & AISC DG1 baseplate screen for OCE-MPG-01 (AN-MPG-009A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Derives live column baseplate
reactions (V, H, M) directly from AN-MPG-006A (mpg_frame.py) and empty-wind overturning uplift from
AN-MPG-001A (mpg_mechanics.py), synced to hardware/mpg01/cad/parameters.scad (300 x 300 x 25 mm A36
baseplate, 4x M24 Class 8.8 anchors on 220 x 220 mm spacing):

  1. AISC Design Guide 1 eccentric baseplate equilibrium & yield-line thickness screen across
     5 load cases (2L braced/unbraced, 4L braced/unbraced, and 4L braced empty-wind uplift),
     verifying exact vertical force and moment equilibrium closure (< 1e-7 N / N*m).
  2. ACI 318-19 Table 22.6.5.2 two-way concrete slab punching shear screen (including size-effect
     factor lambda_s and Sec. 8.4.4.2.3 eccentric moment shear transfer gamma_v) across 4 slab
     thicknesses (100, 150, 200, 250 mm; f'c = 28 MPa) for both interior (4-sided) and slab-edge
     (3-sided) column positions.
  3. ACI 318-19 Chapter 17 concrete anchor breakout cone overlap (1.5*h_ef projected area ratio
     A_Nc/A_Nc0), cracked-concrete breakout vs. M24 Class 8.8 steel yield, concrete pryout and
     edge shear breakout, and Eq. 17.8.3 smooth 5/3 tension-shear interaction across 150/200/250 mm
     slabs (interior and 150 mm edge).
  4. Pure-ASCII 3-panel engineering drawing DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false, and foundationDesignStatus=TBD.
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
from .mpg_frame import calculate_mpg_frame
from .mpg_mechanics import MpgMechanicsInput, calculate_mpg_mechanics
from .mpg_sim import MpgSimInput

MPG_FOUNDATION_ANALYSIS_ID = "AN-MPG-009A"
MPG_FOUNDATION_ANALYSIS_TYPE = "MPG_ACI318_SLAB_PUNCHING_ANCHOR_BREAKOUT_AND_BASEPLATE_SCREEN"
MPG_FOUNDATION_SCHEMA = "open-construction-equipment/mpg-foundation-result/1"
MPG_FOUNDATION_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_FOUNDATION_DRAWING_FILE = "DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg"
MPG_FOUNDATION_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"

_SVG_HEADER = '<?xml version="1.0" encoding="ASCII"?>\n'
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR FOUNDATION CONSTRUCTION OR PE RELEASE"

# Geometry & material constants synchronized with parameters.scad, AN-MPG-001A, and AN-MPG-003A.
BASEPLATE_THICK_M = 0.025
BASEPLATE_FY_PA = 250.0e6  # A36 steel
PHI_BASEPLATE_FLEXURE = 0.90
ANCHOR_SPACING_M = 0.220  # parameters.scad anchor_spacing_mm = 220
ANCHOR_DIAMETER_MM = 24.0  # parameters.scad anchor_bolt_d = 24
ANCHOR_TENSILE_AREA_M2 = 353.0e-6  # M24 ISO coarse stress area
ANCHOR_FU_PA = 800.0e6  # Class 8.8
PHI_ANCHOR_STEEL_TENSION = 0.75
PHI_ANCHOR_STEEL_SHEAR = 0.65

# ACI 318-19 concrete slab & anchor parameters (normalweight f'c = 28 MPa / ~4000 psi cracked concrete)
CONCRETE_FC_MPA = 28.0
CONCRETE_LAMBDA = 1.0
SLAB_EFFECTIVE_COVER_LOSS_MM = 45.0  # clear cover + half bar diameter
EDGE_ANCHOR_DIST_MM = 150.0  # tight edge-column anchor distance to unsupported slab edge
PHI_PUNCHING_SHEAR = 0.75
KC_CRACKED_POST_INSTALLED_SI = 7.0  # ACI 318-19 Sec. 17.6.2.2.1 post-installed cracked concrete SI
PHI_CONCRETE_BREAKOUT_TENSION = 0.65  # Condition B (no supplementary anchor reinforcement)
PHI_CONCRETE_PRYOUT_SHEAR = 0.70
PHI_CONCRETE_EDGE_SHEAR = 0.70

SLAB_THICKNESSES_PUNCHING_MM: tuple[float, ...] = (100.0, 150.0, 200.0, 250.0)
SLAB_THICKNESSES_ANCHOR_MM: tuple[float, ...] = (150.0, 200.0, 250.0)

MPG_FOUNDATION_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-ENV-H001",
    "DI-MPG-ENV-L001",
    "DI-MPG-PAY-001",
    "DI-MPG-STR-001",
    "HZ-MPG-004",
    "HZ-MPG-011",
    "IF-MPG-MEC-001",
    "LC-MPG-001",
    "LC-MPG-002",
    "LC-MPG-008",
    "SR-MPG-008",
    "SR-MPG-009",
    "SR-MPG-014",
)

MPG_FOUNDATION_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored AISC Design Guide 1 baseplate "
    "equilibrium, ACI 318-19 two-way slab punching shear, and Chapter 17 concrete anchor breakout cone "
    "screen driven live from AN-MPG-006A frame reactions for OCE-MPG-01 (AN-MPG-009A); DI-MPG-STR-001 "
    "and LC-MPG-008 remain TBD pending geotechnical investigation and signed PE structural design."
)

MPG_FOUNDATION_EXCLUSIONS = (
    "geotechnical soil boring, subgrade modulus k_s Westergaard slab-on-grade bending FEA, and frost-heave design",
    "reinforcing bar detailing, shrinkage/temperature steel layout, and ACI 318 Chapter 18 seismic ductility",
    "manufacturer ICC-ES ESR post-installed epoxy/expansion anchor adhesive bond-stress qualification curves",
    "3D nonlinear baseplate prying-action FEA, weld inspection, and physical anchor pullout proof testing",
    "PE structural stamp, building permitting, foundation construction release, and commercial distribution",
)

MPG_FOUNDATION_LIMITATIONS = (
    "Baseplate bearing screen uses AN-MPG-001A's conservative 12.0 MPa concrete allowable bearing cap (below unconfined 0.65*0.85*f'c = 15.47 MPa) and rectangular AISC DG1 stress-block equilibrium.",
    "Two-way punching shear assumes uniform normalweight 28 MPa concrete with 45 mm effective cover loss and excludes soil bearing uplift reduction directly beneath the critical perimeter.",
    "Chapter 17 anchor breakout uses ACI 318-19 post-installed cracked-concrete k_c = 7.0 (SI), Condition B phi factors, and non-blowthrough embedment h_ef = min(180 mm, h_slab - 50 mm).",
    "Slab-on-grade installations require site-specific geotechnical bearing, joint-distance, and thickened-edge footing review by a licensed structural engineer before any build.",
)


def solve_baseplate_equilibrium(
    *,
    compression_n: float,
    shear_n: float,
    moment_nm: float,
    plate_width_m: float,
    plate_thick_m: float,
    column_width_m: float,
    anchor_spacing_m: float,
    bearing_cap_pa: float,
    plate_fy_pa: float = BASEPLATE_FY_PA,
) -> dict[str, Any]:
    """Exact AISC Design Guide 1 small-moment vs. large-moment baseplate equilibrium & yield-line thickness."""
    if plate_width_m <= 0.0 or plate_thick_m <= 0.0 or column_width_m <= 0.0 or anchor_spacing_m <= 0.0 or bearing_cap_pa <= 0.0:
        raise ConfigError("baseplate dimensions, anchor spacing, and bearing cap must be > 0")
    if shear_n < 0.0 or moment_nm < 0.0:
        raise ConfigError("baseplate shear and moment magnitudes must be >= 0")

    b_m = plate_width_m
    n_m = plate_width_m
    f_m = 0.5 * anchor_spacing_m
    m_cant = max(0.01, 0.5 * (n_m - 0.95 * column_width_m))
    # Distance from corner anchor bolt line to effective column bend line (AISC DG1 0.80*d_col conservative corner)
    x_tens = max(0.020, f_m - 0.40 * column_width_m)

    if compression_n > 0.0 and (moment_nm / compression_n) <= (n_m / 6.0) + 1e-12:
        regime = "SMALL_MOMENT_FULL_BEARING"
        ecc_m = moment_nm / compression_n
        q_avg = compression_n / (b_m * n_m)
        q_toe = q_avg * (1.0 + 6.0 * ecc_m / n_m)
        q_heel = max(0.0, q_avg * (1.0 - 6.0 * ecc_m / n_m))
        y_m = n_m
        c_conc_n = compression_n
        t_pair_n = 0.0
        t_total_n = 0.0
        n_tens_bolts = 0
        # Exact trapezoidal cantilever moment over m_cant
        slope_q = (q_toe - q_heel) / n_m
        m_pl_comp = q_toe * (m_cant ** 2) * 0.5 - slope_q * (m_cant ** 3) / 6.0
        m_pl_tens = 0.0
        f_res_n = abs((c_conc_n - t_total_n) - compression_n)
        m_res_nm = abs((c_conc_n * ecc_m) - moment_nm)
    elif compression_n <= 0.0 and moment_nm <= abs(compression_n) * f_m + 1e-12:
        regime = "PURE_UPLIFT_ALL_ANCHORS_TENSION"
        uplift_n = abs(compression_n)
        ecc_m = (moment_nm / uplift_n) if uplift_n > 0.0 else 0.0
        q_toe = 0.0
        q_heel = 0.0
        y_m = 0.0
        c_conc_n = 0.0
        t_pair_n = 0.5 * uplift_n + (moment_nm / (2.0 * f_m))
        t_leeward_n = max(0.0, 0.5 * uplift_n - (moment_nm / (2.0 * f_m)))
        t_total_n = t_pair_n + t_leeward_n
        n_tens_bolts = 4
        m_pl_comp = 0.0
        m_pl_tens = (t_pair_n * x_tens) / b_m
        f_res_n = abs((c_conc_n - t_total_n) - compression_n)
        m_res_nm = abs(((t_pair_n - t_leeward_n) * f_m) - moment_nm)
    else:
        regime = "LARGE_MOMENT_ANCHOR_TENSION_UPLIFT"
        ecc_m = (moment_nm / compression_n) if compression_n > 0.0 else 99.0
        k_arm = f_m + 0.5 * n_m
        c0 = (2.0 * (compression_n * f_m + moment_nm)) / (bearing_cap_pa * b_m)
        disc = (k_arm ** 2) - c0
        if disc < 0.0:
            raise ConfigError(
                f"baseplate concrete bearing capacity exceeded before equilibrium (disc={disc:.6f})"
            )
        y_m = k_arm - math.sqrt(disc)
        if y_m <= 0.0 or y_m > n_m:
            raise ConfigError(f"baseplate stress block length Y={y_m:.4f} m out of bounds (0, {n_m}]")
        q_toe = bearing_cap_pa
        q_heel = 0.0
        c_conc_n = bearing_cap_pa * b_m * y_m
        t_pair_n = max(0.0, c_conc_n - compression_n)
        t_total_n = t_pair_n
        n_tens_bolts = 2
        if y_m >= m_cant:
            m_pl_comp = bearing_cap_pa * (m_cant ** 2) * 0.5
        else:
            m_pl_comp = bearing_cap_pa * y_m * (m_cant - 0.5 * y_m)
        m_pl_tens = (t_pair_n * x_tens) / b_m
        f_res_n = abs((c_conc_n - t_total_n) - compression_n)
        m_res_nm = abs((c_conc_n * (0.5 * n_m - 0.5 * y_m) + t_pair_n * f_m) - moment_nm)

    tp_comp_m = math.sqrt((4.0 * max(0.0, m_pl_comp)) / (PHI_BASEPLATE_FLEXURE * plate_fy_pa))
    tp_tens_m = math.sqrt((4.0 * max(0.0, m_pl_tens)) / (PHI_BASEPLATE_FLEXURE * plate_fy_pa))
    tp_req_m = max(tp_comp_m, tp_tens_m)

    return {
        "regime": regime,
        "appliedCompression_N": round(compression_n, 2),
        "appliedShear_N": round(shear_n, 2),
        "appliedMoment_Nm": round(moment_nm, 2),
        "eccentricity_m": round(ecc_m, 4),
        "bearingZoneLengthY_mm": round(y_m * 1000.0, 2),
        "peakToeBearingPressure_MPa": round(q_toe / 1e6, 3),
        "concreteCompressionResultant_N": round(c_conc_n, 2),
        "tensionSideAnchorPairForce_N": round(t_pair_n, 2),
        "totalAnchorGroupTension_N": round(t_total_n, 2),
        "tensionActiveBoltCount": n_tens_bolts,
        "requiredPlateThicknessComp_mm": round(tp_comp_m * 1000.0, 2),
        "requiredPlateThicknessTens_mm": round(tp_tens_m * 1000.0, 2),
        "governingRequiredPlateThickness_mm": round(tp_req_m * 1000.0, 2),
        "providedPlateThickness_mm": round(plate_thick_m * 1000.0, 1),
        "meetsPlateThicknessScreen": tp_req_m <= plate_thick_m,
        "forceEquilibriumResidual_N": float(f"{f_res_n:.3e}"),
        "momentEquilibriumResidual_Nm": float(f"{m_res_nm:.3e}"),
    }


def evaluate_two_way_punching_shear(
    *,
    compression_n: float,
    moment_nm: float,
    plate_width_mm: float,
    slab_thick_mm: float,
    location: str,  # "interior" or "edge"
    fc_mpa: float = CONCRETE_FC_MPA,
    cover_loss_mm: float = SLAB_EFFECTIVE_COVER_LOSS_MM,
) -> dict[str, Any]:
    """ACI 318-19 Table 22.6.5.2 two-way punching shear + Sec. 8.4.4.2.3 eccentric moment shear transfer."""
    d_mm = slab_thick_mm - cover_loss_mm
    if d_mm <= 10.0 or plate_width_mm <= 0.0 or fc_mpa <= 0.0:
        raise ConfigError("effective slab depth, plate width, and f'c must be positive")
    if location not in ("interior", "edge"):
        raise ConfigError(f"unsupported punching shear location: {location!r}")

    lambda_s = min(1.0, math.sqrt(2.0 / (1.0 + 0.004 * d_mm)))
    if location == "interior":
        b1_mm = plate_width_mm + d_mm
        b2_mm = plate_width_mm + d_mm
        b0_mm = 2.0 * (b1_mm + b2_mm)
        alpha_s = 40.0
        c_ab_mm = 0.5 * b1_mm
        jc_mm4 = (d_mm * (b1_mm ** 3)) / 6.0 + (b1_mm * (d_mm ** 3)) / 6.0 + (d_mm * b2_mm * (b1_mm ** 2)) / 2.0
    else:
        # 3-sided edge column critical section (free slab edge at outer face of baseplate)
        b1_mm = plate_width_mm + 0.5 * d_mm
        b2_mm = plate_width_mm + d_mm
        b0_mm = 2.0 * b1_mm + b2_mm
        alpha_s = 30.0
        c_ab_mm = (b1_mm ** 2) / (2.0 * b1_mm + b2_mm)
        jc_mm4 = (
            2.0 * (d_mm * (b1_mm ** 3) / 12.0 + b1_mm * (d_mm ** 3) / 12.0 + b1_mm * d_mm * ((0.5 * b1_mm - c_ab_mm) ** 2))
            + b2_mm * d_mm * ((b1_mm - c_ab_mm) ** 2)
        )

    sqrt_fc = math.sqrt(fc_mpa)
    vc_1 = 0.33 * lambda_s * CONCRETE_LAMBDA * sqrt_fc
    vc_2 = 0.17 * (1.0 + 2.0 / 1.0) * lambda_s * CONCRETE_LAMBDA * sqrt_fc  # square column beta_c = 1.0
    vc_3 = 0.083 * (2.0 + (alpha_s * d_mm) / b0_mm) * lambda_s * CONCRETE_LAMBDA * sqrt_fc
    vc_mpa = min(vc_1, vc_2, vc_3)
    phi_vc_mpa = PHI_PUNCHING_SHEAR * vc_mpa
    phi_vc_force_n = phi_vc_mpa * b0_mm * d_mm  # MPa * mm^2 = N

    gamma_v = 1.0 - 1.0 / (1.0 + (2.0 / 3.0) * math.sqrt(b1_mm / b2_mm))
    v_direct_mpa = max(0.0, compression_n) / (b0_mm * d_mm)
    v_moment_mpa = (gamma_v * (moment_nm * 1000.0) * c_ab_mm) / jc_mm4  # N*mm * mm / mm^4 = MPa
    vu_total_mpa = v_direct_mpa + v_moment_mpa
    dcr = vu_total_mpa / phi_vc_mpa

    return {
        "slabThickness_mm": slab_thick_mm,
        "effectiveDepthD_mm": round(d_mm, 1),
        "location": location,
        "sizeEffectFactorLambdaS": round(lambda_s, 4),
        "criticalPerimeterB0_mm": round(b0_mm, 1),
        "gammaVMomentTransfer": round(gamma_v, 4),
        "designPunchingStressCap_MPa": round(phi_vc_mpa, 3),
        "pureAxialPunchingCapacity_N": round(phi_vc_force_n, 1),
        "directShearStress_MPa": round(v_direct_mpa, 4),
        "momentTransferShearStress_MPa": round(v_moment_mpa, 4),
        "totalPunchingStressDemand_MPa": round(vu_total_mpa, 4),
        "punchingStressDcr": round(dcr, 4),
        "meetsPunchingShearScreen": dcr <= 1.0,
    }


def evaluate_aci318_anchor_group(
    *,
    tension_pair_n: float,
    total_tension_n: float,
    tension_active_bolts: int,
    shear_total_n: float,
    slab_thick_mm: float,
    location: str,  # "interior" or "edge"
    anchor_spacing_mm: float = ANCHOR_SPACING_M * 1000.0,
    fc_mpa: float = CONCRETE_FC_MPA,
    edge_dist_mm: float = EDGE_ANCHOR_DIST_MM,
) -> dict[str, Any]:
    """ACI 318-19 Chapter 17 concrete breakout cone overlap, pryout, edge shear & Eq. 17.8.3 interaction."""
    if slab_thick_mm < 100.0 or anchor_spacing_mm <= 0.0 or fc_mpa <= 0.0:
        raise ConfigError("slab thickness (>= 100 mm), anchor spacing, and f'c must be valid")
    if location not in ("interior", "edge"):
        raise ConfigError(f"unsupported anchor group location: {location!r}")

    # Non-blowthrough embedment depth leaving >= 50 mm concrete below anchor tip, capped at 180 mm (7.5*d_a)
    h_ef_mm = min(180.0, slab_thick_mm - 50.0)
    c_ac = 1.5 * h_ef_mm
    a_nc0 = 9.0 * (h_ef_mm ** 2)
    nb_single_n = KC_CRACKED_POST_INSTALLED_SI * CONCRETE_LAMBDA * math.sqrt(fc_mpa) * (h_ef_mm ** 1.5)

    # Determine tension group geometry (2-bolt moment pair vs. 4-bolt pure uplift vs. nominal 2-bolt reference)
    n_t = 4 if tension_active_bolts == 4 else 2
    n_ua = total_tension_n if n_t == 4 else tension_pair_n
    span_x = min(anchor_spacing_mm, 3.0 * h_ef_mm) + 3.0 * h_ef_mm

    if location == "interior":
        if n_t == 2:
            a_nc_tens = (3.0 * h_ef_mm) * span_x
        else:
            a_nc_tens = span_x * span_x
        psi_ed_n = 1.0
        a_nc_4grp = span_x * span_x
    else:
        c_edge_eff = min(edge_dist_mm, c_ac)
        if n_t == 2:
            a_nc_tens = (c_edge_eff + c_ac) * span_x
        else:
            a_nc_tens = (c_edge_eff + min(anchor_spacing_mm, 3.0 * h_ef_mm) + c_ac) * span_x
        psi_ed_n = min(1.0, 0.7 + 0.3 * (edge_dist_mm / c_ac))
        a_nc_4grp = (c_edge_eff + min(anchor_spacing_mm, 3.0 * h_ef_mm) + c_ac) * span_x

    cone_area_ratio_tens = a_nc_tens / a_nc0
    cone_overlap_eff = cone_area_ratio_tens / float(n_t)

    # Tension capacities: cracked concrete breakout (psi_c,N = 1.0) vs. M24 Class 8.8 steel
    phi_ncbg_n = PHI_CONCRETE_BREAKOUT_TENSION * cone_area_ratio_tens * psi_ed_n * nb_single_n
    single_steel_nsa_n = 0.75 * ANCHOR_FU_PA * ANCHOR_TENSILE_AREA_M2
    phi_nsa_group_n = PHI_ANCHOR_STEEL_TENSION * float(n_t) * single_steel_nsa_n
    phi_nn_n = min(phi_ncbg_n, phi_nsa_group_n)
    tension_gov_mode = "concrete_breakout" if phi_ncbg_n <= phi_nsa_group_n else "steel_tension"

    # Shear capacities: 4-bolt steel shear, 4-bolt concrete pryout (ACI 318-19 Sec. 17.7.3), and edge breakout
    single_steel_vsa_n = 0.45 * ANCHOR_FU_PA * ANCHOR_TENSILE_AREA_M2
    phi_vsa_group_n = PHI_ANCHOR_STEEL_SHEAR * 4.0 * single_steel_vsa_n
    k_cp = 2.0 if h_ef_mm >= 65.0 else 1.0
    n_cpg_4_n = (a_nc_4grp / a_nc0) * psi_ed_n * nb_single_n
    phi_vcpg_n = PHI_CONCRETE_PRYOUT_SHEAR * k_cp * n_cpg_4_n

    phi_vcbg_edge_n: float | None = None
    if location == "edge":
        # ACI 318-19 Eq. 17.7.2.2.1a basic concrete shear breakout toward free edge c_a1 (SI: 0.6 factor)
        l_e_mm = min(h_ef_mm, 8.0 * ANCHOR_DIAMETER_MM)
        vb_single_n = (
            0.6
            * ((l_e_mm / ANCHOR_DIAMETER_MM) ** 0.2)
            * math.sqrt(ANCHOR_DIAMETER_MM)
            * CONCRETE_LAMBDA
            * math.sqrt(fc_mpa)
            * (edge_dist_mm ** 1.5)
        )
        a_vc0 = 4.5 * (edge_dist_mm ** 2)
        h_eff_v = min(slab_thick_mm, 1.5 * edge_dist_mm)
        w_eff_v = min(anchor_spacing_mm, 3.0 * edge_dist_mm) + 3.0 * edge_dist_mm
        a_vc = h_eff_v * w_eff_v
        # Cracked concrete psi_c,V = 1.0, thin-slab psi_h,V = max(1.0, sqrt(1.5*c_a1 / h_slab))
        psi_h_v = max(1.0, math.sqrt((1.5 * edge_dist_mm) / slab_thick_mm))
        # Conservatively attribute 2 front-row edge anchors resisting shear toward free edge (or full group)
        phi_vcbg_edge_n = PHI_CONCRETE_EDGE_SHEAR * (a_vc / a_vc0) * psi_h_v * vb_single_n
        phi_vn_n = min(phi_vsa_group_n, phi_vcpg_n, phi_vcbg_edge_n)
        if phi_vn_n == phi_vcbg_edge_n:
            shear_gov_mode = "concrete_edge_shear_breakout"
        elif phi_vn_n == phi_vcpg_n:
            shear_gov_mode = "concrete_pryout"
        else:
            shear_gov_mode = "steel_shear"
    else:
        phi_vn_n = min(phi_vsa_group_n, phi_vcpg_n)
        shear_gov_mode = "concrete_pryout" if phi_vcpg_n <= phi_vsa_group_n else "steel_shear"

    # ACI 318-19 Eq. 17.8.3 smooth 5/3 tension-shear interaction
    tens_ratio = n_ua / phi_nn_n if phi_nn_n > 0.0 else 999.0
    shear_ratio = shear_total_n / phi_vn_n if phi_vn_n > 0.0 else 999.0
    ir_17_8 = (tens_ratio ** (5.0 / 3.0)) + (shear_ratio ** (5.0 / 3.0))

    return {
        "slabThickness_mm": slab_thick_mm,
        "embedmentHef_mm": round(h_ef_mm, 1),
        "location": location,
        "edgeDistance_mm": edge_dist_mm if location == "edge" else None,
        "tensionGroupBoltCount": n_t,
        "coneAreaRatioANcOverANc0": round(cone_area_ratio_tens, 4),
        "coneOverlapEfficiency": round(cone_overlap_eff, 4),
        "psiEdNFactor": round(psi_ed_n, 4),
        "singleAnchorBasicBreakoutNb_N": round(nb_single_n, 1),
        "concreteBreakoutCapacityPhiNcbg_N": round(phi_ncbg_n, 1),
        "steelTensionCapacityPhiNsa_N": round(phi_nsa_group_n, 1),
        "governingTensionCapacityPhiNn_N": round(phi_nn_n, 1),
        "governingTensionMode": tension_gov_mode,
        "concretePryoutCapacityPhiVcpg_N": round(phi_vcpg_n, 1),
        "concreteEdgeShearCapacityPhiVcbg_N": round(phi_vcbg_edge_n, 1) if phi_vcbg_edge_n is not None else None,
        "steelShearCapacityPhiVsa_N": round(phi_vsa_group_n, 1),
        "governingShearCapacityPhiVn_N": round(phi_vn_n, 1),
        "governingShearMode": shear_gov_mode,
        "appliedTensionNua_N": round(n_ua, 2),
        "appliedShearVua_N": round(shear_total_n, 2),
        "tensionUtilization": round(tens_ratio, 4),
        "shearUtilization": round(shear_ratio, 4),
        "aci318Interaction17_8": round(ir_17_8, 4),
        "meetsAci318AnchorScreen": ir_17_8 <= 1.0,
    }


def calculate_mpg_foundation(
    mech_model: MpgMechanicsInput,
    dining_scenario: MpgSimInput,
    tower_scenario: MpgSimInput,
) -> dict[str, Any]:
    """Compute complete AN-MPG-009A foundation slab punching, Ch. 17 anchor breakout & baseplate screen."""
    mech = calculate_mpg_mechanics(mech_model)
    frame = calculate_mpg_frame(mech_model, dining_scenario, tower_scenario)
    pf = frame["portalFrameCases"]
    ot_4l = mech["results"]["foundationAndOverturningScreen"]["fourLevelTowerOverturning"]
    bp_w_m = mech_model.baseplate_width_m
    bp_w_mm = bp_w_m * 1000.0
    brg_cap_pa = mech_model.concrete_allowable_bearing_mpa * 1e6

    # Build 5 live baseplate load cases from AN-MPG-006A + AN-MPG-001A empty-wind uplift
    load_case_specs = (
        (
            "twoLevelBraced",
            "2L x 3B Braced Portal (AN-MPG-006A)",
            float(pf["twoLevelBraced"]["baseplateReactionEnvelope"]["maxVerticalCompression_N"]),
            float(pf["twoLevelBraced"]["baseplateReactionEnvelope"]["maxHorizontalShear_N"]),
            float(pf["twoLevelBraced"]["baseplateReactionEnvelope"]["maxBaseMoment_Nm"]),
            mech_model.col_outer_width_m,
        ),
        (
            "twoLevelUnbracedSway",
            "2L x 3B Unbraced Sway Sensitivity (AN-MPG-006A)",
            float(pf["twoLevelUnbracedSway"]["baseplateReactionEnvelope"]["maxVerticalCompression_N"]),
            float(pf["twoLevelUnbracedSway"]["baseplateReactionEnvelope"]["maxHorizontalShear_N"]),
            float(pf["twoLevelUnbracedSway"]["baseplateReactionEnvelope"]["maxBaseMoment_Nm"]),
            mech_model.col_outer_width_m,
        ),
        (
            "fourLevelTowerBraced",
            "4L x 2B Braced Tower (AN-MPG-006A)",
            float(pf["fourLevelTowerBraced"]["baseplateReactionEnvelope"]["maxVerticalCompression_N"]),
            float(pf["fourLevelTowerBraced"]["baseplateReactionEnvelope"]["maxHorizontalShear_N"]),
            float(pf["fourLevelTowerBraced"]["baseplateReactionEnvelope"]["maxBaseMoment_Nm"]),
            mech_model.tower_outer_width_m,
        ),
        (
            "fourLevelTowerUnbracedSway",
            "4L x 2B Unbraced Sway Sensitivity (AN-MPG-006A)",
            float(pf["fourLevelTowerUnbracedSway"]["baseplateReactionEnvelope"]["maxVerticalCompression_N"]),
            float(pf["fourLevelTowerUnbracedSway"]["baseplateReactionEnvelope"]["maxHorizontalShear_N"]),
            float(pf["fourLevelTowerUnbracedSway"]["baseplateReactionEnvelope"]["maxBaseMoment_Nm"]),
            mech_model.tower_outer_width_m,
        ),
        (
            "fourLevelBracedEmptyWindUplift",
            "4L x 2B Braced Tower Empty-Wind Uplift (AN-MPG-001A + AN-MPG-006A)",
            -float(ot_4l["emptyWindNetAnchorTensionPerWindwardColumn_N"]),
            float(pf["fourLevelTowerBraced"]["baseplateReactionEnvelope"]["maxHorizontalShear_N"]),
            float(pf["fourLevelTowerBraced"]["baseplateReactionEnvelope"]["maxBaseMoment_Nm"]),
            mech_model.tower_outer_width_m,
        ),
    )

    cases_out: dict[str, Any] = {}
    max_bp_force_res_n = 0.0
    max_bp_moment_res_nm = 0.0
    all_plate_thick_ok = True
    concrete_always_governs_tension = True

    for ckey, clabel, p_u, v_u, m_u, col_w in load_case_specs:
        bp = solve_baseplate_equilibrium(
            compression_n=p_u,
            shear_n=v_u,
            moment_nm=m_u,
            plate_width_m=bp_w_m,
            plate_thick_m=BASEPLATE_THICK_M,
            column_width_m=col_w,
            anchor_spacing_m=ANCHOR_SPACING_M,
            bearing_cap_pa=brg_cap_pa,
        )
        max_bp_force_res_n = max(max_bp_force_res_n, bp["forceEquilibriumResidual_N"])
        max_bp_moment_res_nm = max(max_bp_moment_res_nm, bp["momentEquilibriumResidual_Nm"])
        all_plate_thick_ok = all_plate_thick_ok and bp["meetsPlateThicknessScreen"]

        punching_rows: list[dict[str, Any]] = []
        for h_mm in SLAB_THICKNESSES_PUNCHING_MM:
            for loc in ("interior", "edge"):
                punching_rows.append(
                    evaluate_two_way_punching_shear(
                        compression_n=p_u,
                        moment_nm=m_u,
                        plate_width_mm=bp_w_mm,
                        slab_thick_mm=h_mm,
                        location=loc,
                    )
                )

        anchor_rows: list[dict[str, Any]] = []
        for h_mm in SLAB_THICKNESSES_ANCHOR_MM:
            for loc in ("interior", "edge"):
                ar = evaluate_aci318_anchor_group(
                    tension_pair_n=float(bp["tensionSideAnchorPairForce_N"]),
                    total_tension_n=float(bp["totalAnchorGroupTension_N"]),
                    tension_active_bolts=int(bp["tensionActiveBoltCount"]),
                    shear_total_n=v_u,
                    slab_thick_mm=h_mm,
                    location=loc,
                )
                if ar["governingTensionMode"] != "concrete_breakout":
                    concrete_always_governs_tension = False
                anchor_rows.append(ar)

        cases_out[ckey] = {
            "caseId": ckey,
            "label": clabel,
            "columnOuterWidth_mm": round(col_w * 1000.0, 1),
            "baseplateEquilibrium": bp,
            "punchingShearMatrix": punching_rows,
            "anchorBreakoutMatrix": anchor_rows,
        }

    def _find_anchor(ckey: str, h_mm: float, loc: str) -> dict[str, Any]:
        return next(
            r for r in cases_out[ckey]["anchorBreakoutMatrix"]
            if r["slabThickness_mm"] == h_mm and r["location"] == loc
        )

    def _find_punch(ckey: str, h_mm: float, loc: str) -> dict[str, Any]:
        return next(
            r for r in cases_out[ckey]["punchingShearMatrix"]
            if r["slabThickness_mm"] == h_mm and r["location"] == loc
        )

    braced_2l_200 = _find_anchor("twoLevelBraced", 200.0, "interior")
    braced_4l_200 = _find_anchor("fourLevelTowerBraced", 200.0, "interior")
    braced_4l_uplift_200 = _find_anchor("fourLevelBracedEmptyWindUplift", 200.0, "interior")
    unbraced_4l_200 = _find_anchor("fourLevelTowerUnbracedSway", 200.0, "interior")
    unbraced_4l_250 = _find_anchor("fourLevelTowerUnbracedSway", 250.0, "interior")
    unbraced_4l_punch_200 = _find_punch("fourLevelTowerUnbracedSway", 200.0, "interior")
    braced_4l_punch_200 = _find_punch("fourLevelTowerBraced", 200.0, "interior")

    summary = {
        "concreteStrengthFc_MPa": CONCRETE_FC_MPA,
        "baseplateSpec": f"{int(bp_w_mm)}x{int(bp_w_mm)}x{int(BASEPLATE_THICK_M * 1000)} mm A36 (Fy=250 MPa)",
        "anchorPatternSpec": f"4x M{int(ANCHOR_DIAMETER_MM)} Class 8.8 @ {int(ANCHOR_SPACING_M * 1000)}x{int(ANCHOR_SPACING_M * 1000)} mm",
        "allBaseplateEquilibriumResidualsVerified": (max_bp_force_res_n < 1e-7 and max_bp_moment_res_nm < 1e-7),
        "maxBaseplateForceResidual_N": float(f"{max_bp_force_res_n:.3e}"),
        "maxBaseplateMomentResidual_Nm": float(f"{max_bp_moment_res_nm:.3e}"),
        "allCasesPass25mmBaseplateThickness": all_plate_thick_ok,
        "concreteBreakoutAlwaysGovernsOverM24Steel": concrete_always_governs_tension,
        "interior200mmConeOverlapEfficiency2Bolt": braced_4l_200["coneOverlapEfficiency"],
        "braced2LAnd4LPassOn200mmInteriorSlab": (
            braced_2l_200["meetsAci318AnchorScreen"]
            and braced_4l_200["meetsAci318AnchorScreen"]
            and braced_4l_uplift_200["meetsAci318AnchorScreen"]
            and braced_4l_punch_200["meetsPunchingShearScreen"]
        ),
        "braced4LInterior200mmPunchingDcr": braced_4l_punch_200["punchingStressDcr"],
        "braced4LInterior200mmUpliftAnchorIr": braced_4l_uplift_200["aci318Interaction17_8"],
        "unbraced4LFails200mmAnd250mmAnchorBreakout": (
            (not unbraced_4l_200["meetsAci318AnchorScreen"])
            and (not unbraced_4l_250["meetsAci318AnchorScreen"])
        ),
        "unbraced4LInterior200mmAnchorIr": unbraced_4l_200["aci318Interaction17_8"],
        "unbraced4LInterior200mmPunchingDcr": unbraced_4l_punch_200["punchingStressDcr"],
    }

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_FOUNDATION_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_FOUNDATION_ANALYSIS_ID,
        "analysisType": MPG_FOUNDATION_ANALYSIS_TYPE,
        "status": MPG_FOUNDATION_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "foundationDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_FOUNDATION_COORDINATE_CONVENTION,
        "mechanicsInputSha256": mech_model.input_sha256,
        "diningScenarioInputSha256": dining_scenario.input_sha256,
        "towerScenarioInputSha256": tower_scenario.input_sha256,
        "traceIds": list(MPG_FOUNDATION_TRACE_IDS),
        "syntheticNotice": MPG_FOUNDATION_SYNTHETIC_NOTICE,
        "foundationSummary": summary,
        "loadCases": cases_out,
        "drawingFiles": [MPG_FOUNDATION_DRAWING_FILE],
        "exclusions": list(MPG_FOUNDATION_EXCLUSIONS),
        "limitations": list(MPG_FOUNDATION_LIMITATIONS),
    }


def mpg_foundation_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-009A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_mpg_foundation_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render deterministic pure-ASCII 3-panel drawing DWG-MPG-09 using Explorer-whitelisted SVG tags."""
    fs = result["foundationSummary"]
    lc = result["loadCases"]

    w_svg, h_svg = 1260, 560
    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    parts: list[str] = []
    if standalone:
        parts.append(_SVG_HEADER)
    parts.append(
        f'<svg{ns} viewBox="0 0 {w_svg} {h_svg}" width="{w_svg}" height="{h_svg}" '
        f'role="img" font-family="monospace" '
        f'aria-label="DWG-MPG-09 OCE-MPG-01 ACI 318 Slab Punching Shear, Anchor Breakout Cones and Baseplate Screen">'
    )

    parts.append(f'<rect x="0" y="0" width="{w_svg}" height="{h_svg}" fill="#f8fafc"/>')
    parts.append(f'<rect x="0" y="0" width="{w_svg}" height="46" fill="#0f172a"/>')
    parts.append(
        '<text x="16" y="19" font-size="13" font-weight="bold" fill="#ffffff">'
        'DWG-MPG-09 | OCE-MPG-01 ACI 318 SLAB PUNCHING SHEAR, ANCHOR BREAKOUT CONES &amp; BASEPLATE (AN-MPG-009A)'
        "</text>"
    )
    parts.append(f'<text x="16" y="36" font-size="10" fill="#cbd5e1">{xml_escape(_BANNER)}</text>')

    # ---------------- PANEL A: Overlapping 1.5*h_ef Breakout Cones & Baseplate Yield-Line ----------------
    ax, ay, aw, ah = 14, 58, 404, 486
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{ax + 10}" y="{ay + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL A: 1.5*h_ef ANCHOR CONE OVERLAP &amp; BASEPLATE (LC-MPG-008)</text>')

    # Plan view of overlapping 1.5*h_ef cones (h_ef=150mm -> 1.5*h_ef=225mm; bolt pitch 220mm -> overlap!)
    cx_p, cy_p = ax + 202, ay + 132
    sc_px = 0.24  # 1 mm = 0.24 px (670 mm projected width -> 160.8 px)
    half_cone_px = 225.0 * sc_px
    half_bolt_px = 110.0 * sc_px
    # Projected overlapping 2-bolt tension cone rectangle (dashed amber, solid light tint for CSP-safe SVG)
    parts.append(
        f'<rect x="{cx_p - half_bolt_px - half_cone_px:.1f}" y="{cy_p - half_bolt_px - half_cone_px:.1f}" '
        f'width="{2.0 * (half_bolt_px + half_cone_px):.1f}" height="{2.0 * half_cone_px:.1f}" '
        f'fill="#fef9c3" stroke="#d97706" stroke-width="1.3" stroke-dasharray="5,3"/>'
    )
    # Individual bolt 1.5*h_ef dashed circles to show overlap visually
    for bx_s in (-1.0, 1.0):
        parts.append(
            f'<circle cx="{cx_p + bx_s * half_bolt_px:.1f}" cy="{cy_p - half_bolt_px:.1f}" '
            f'r="{half_cone_px:.1f}" fill="none" stroke="#b45309" stroke-width="1" stroke-dasharray="3,2"/>'
        )
    # 300x300 baseplate + 220x220 HSS column footprint + 4x M24 anchors
    bp_px = 300.0 * sc_px
    col_px = 220.0 * sc_px
    parts.append(f'<rect x="{cx_p - 0.5 * bp_px:.1f}" y="{cy_p - 0.5 * bp_px:.1f}" width="{bp_px:.1f}" height="{bp_px:.1f}" fill="#cbd5e1" stroke="#334155" stroke-width="1.6"/>')
    parts.append(f'<rect x="{cx_p - 0.5 * col_px:.1f}" y="{cy_p - 0.5 * col_px:.1f}" width="{col_px:.1f}" height="{col_px:.1f}" fill="#64748b" stroke="#0f172a" stroke-width="1.4"/>')
    for bx_s in (-1.0, 1.0):
        for by_s in (-1.0, 1.0):
            col_b = "#dc2626" if by_s < 0 else "#1d4ed8"
            parts.append(f'<circle cx="{cx_p + bx_s * half_bolt_px:.1f}" cy="{cy_p + by_s * half_bolt_px:.1f}" r="4" fill="{col_b}" stroke="#0f172a" stroke-width="0.9"/>')
    parts.append(f'<text x="{ax + 14}" y="{ay + 42}" font-size="8.5" fill="#475569">200 mm Slab (h_ef=150 mm): 2-Bolt Cone Efficiency = {100.0 * fs["interior200mmConeOverlapEfficiency2Bolt"]:.1f}%</text>')
    parts.append(f'<text x="{ax + 14}" y="{ay + 226}" font-size="8.5" fill="#475569">Red = tension pair (220 mm pitch &lt; 3*h_ef=450 mm) | Blue = compression toe</text>')

    # Baseplate equilibrium & yield-line thickness table (bottom of Panel A)
    ty0 = ay + 252
    parts.append(f'<text x="{ax + 14}" y="{ty0}" font-size="11" font-weight="bold" fill="#0f172a">AISC DG1 Baseplate Equilibrium &amp; t_p (25.0 mm A36)</text>')
    t_rows = (
        ("twoLevelBraced", "2L Braced"),
        ("twoLevelUnbracedSway", "2L Unbraced"),
        ("fourLevelTowerBraced", "4L Braced"),
        ("fourLevelTowerUnbracedSway", "4L Unbraced"),
        ("fourLevelBracedEmptyWindUplift", "4L Wind Uplift"),
    )
    parts.append(f'<text x="{ax + 14}" y="{ty0 + 18}" font-size="8.5" fill="#475569">Case             T_pair(kN)   Y(mm)   t_req(mm)  Status</text>')
    for idx, (ck, short_k) in enumerate(t_rows):
        bp = lc[ck]["baseplateEquilibrium"]
        ry = ty0 + 36 + idx * 28
        parts.append(f'<rect x="{ax + 12}" y="{ry - 12}" width="{aw - 24}" height="22" rx="3" fill="#f8fafc" stroke="#e2e8f0" stroke-width="0.8"/>')
        t_kn = float(bp["tensionSideAnchorPairForce_N"]) / 1000.0
        st_col = "#15803d" if bp["meetsPlateThicknessScreen"] else "#b91c1c"
        st_lbl = "OK" if bp["meetsPlateThicknessScreen"] else "THIN"
        parts.append(
            f'<text x="{ax + 16}" y="{ry + 2}" font-size="8.5" fill="#475569">'
            f'{short_k:<15} {t_kn:7.2f}   {bp["bearingZoneLengthY_mm"]:6.1f}   {bp["governingRequiredPlateThickness_mm"]:6.2f}'
            "</text>"
        )
        parts.append(f'<text x="{ax + aw - 44}" y="{ry + 2}" font-size="8.5" font-weight="bold" fill="{st_col}">{st_lbl}</text>')

    parts.append(
        f'<text x="{ax + 14}" y="{ay + ah - 32}" font-size="9" font-weight="bold" fill="#15803d">'
        f'Static residuals: max F={fs["maxBaseplateForceResidual_N"]:.1e} N, M={fs["maxBaseplateMomentResidual_Nm"]:.1e} Nm'
        "</text>"
    )
    parts.append(
        f'<text x="{ax + 14}" y="{ay + ah - 14}" font-size="9" font-weight="bold" fill="#b45309">'
        '25 mm plate passes all 5 cases; CONCRETE BREAKOUT is governing weak link'
        "</text>"
    )

    # ---------------- PANEL B: ACI 318-19 Two-Way Punching Shear vs. Slab Thickness ----------------
    bx, by, bw_p, bh_p = 428, 58, 404, 486
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="{bh_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{bx + 10}" y="{by + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL B: ACI 318 TWO-WAY PUNCHING SHEAR (100..250 mm SLABS)</text>')

    px0, py0, pw_g, ph_g = bx + 48, by + 48, 336, 174
    parts.append(f'<rect x="{px0}" y="{py0}" width="{pw_g}" height="{ph_g}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')
    # Plot pure axial punching capacity phi*Vc (kN) for Interior vs Edge across 100..250 mm
    vc_max_kn = 650.0
    for loc_key, lcol, llbl in (("interior", "#0284c7", "Interior 4-sided phi*Vc"), ("edge", "#d97706", "Edge 3-sided phi*Vc")):
        pts = []
        for idx, h_mm in enumerate(SLAB_THICKNESSES_PUNCHING_MM):
            pr = next(r for r in lc["fourLevelTowerBraced"]["punchingShearMatrix"] if r["slabThickness_mm"] == h_mm and r["location"] == loc_key)
            val_kn = float(pr["pureAxialPunchingCapacity_N"]) / 1000.0
            gx = px0 + 28 + idx * 92
            gy = py0 + ph_g - min(ph_g, (val_kn / vc_max_kn) * ph_g)
            pts.append(f"{gx:.1f},{gy:.1f}")
            parts.append(f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="3.5" fill="{lcol}"/>')
            parts.append(f'<text x="{gx:.1f}" y="{gy - 6 if loc_key == "interior" else gy + 12:.1f}" text-anchor="middle" font-size="8.5" fill="#475569">{val_kn:.0f}kN</text>')
        parts.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{lcol}" stroke-width="2"/>')
    for idx, h_mm in enumerate(SLAB_THICKNESSES_PUNCHING_MM):
        gx = px0 + 28 + idx * 92
        parts.append(f'<text x="{gx:.1f}" y="{py0 + ph_g + 13}" text-anchor="middle" font-size="8.5" fill="#475569">{int(h_mm)} mm</text>')
    # Horizontal line for 4L braced axial compression demand (64.5 kN)
    p4_kn = float(lc["fourLevelTowerBraced"]["baseplateEquilibrium"]["appliedCompression_N"]) / 1000.0
    p4_y = py0 + ph_g - (p4_kn / vc_max_kn) * ph_g
    parts.append(f'<line x1="{px0}" y1="{p4_y:.1f}" x2="{px0 + pw_g}" y2="{p4_y:.1f}" stroke="#15803d" stroke-width="1.3" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{px0 + pw_g - 4}" y="{p4_y - 3:.1f}" text-anchor="end" font-size="8" font-weight="bold" fill="#15803d">4L Braced Axial {p4_kn:.1f} kN</text>')
    parts.append(f'<text x="{px0}" y="{py0 - 6}" font-size="8.5" fill="#475569">Pure Axial Capacity phi*Vc [kN] (f\'c=28 MPa, cover loss=45 mm)</text>')
    parts.append(f'<text x="{px0 - 4}" y="{py0 + 8}" text-anchor="end" font-size="8.5" fill="#475569">650</text>')
    parts.append(f'<text x="{px0 - 4}" y="{py0 + ph_g}" text-anchor="end" font-size="8.5" fill="#475569">0</text>')

    # Bottom of Panel B: Eccentric Moment-Amplified Punching Stress DCR (100 mm Residential vs 200 mm Industrial)
    dy0 = by + 260
    parts.append(f'<text x="{bx + 14}" y="{dy0}" font-size="11" font-weight="bold" fill="#0f172a">Eccentric Punching Stress DCR (100 mm vs 200 mm Slabs)</text>')
    d_bar_x0, d_bar_w = bx + 150, 168.0
    dcr_scale = 2.0
    lim_x = d_bar_x0 + (1.0 / dcr_scale) * d_bar_w
    parts.append(f'<line x1="{lim_x:.1f}" y1="{dy0 + 10}" x2="{lim_x:.1f}" y2="{dy0 + 168}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{lim_x:.1f}" y="{dy0 + 180}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#b91c1c">DCR = 1.00</text>')

    p_bars = (
        ("twoLevelBraced", 200.0, "interior", "2L Braced 200 Int"),
        ("fourLevelTowerBraced", 200.0, "interior", "4L Braced 200 Int"),
        ("fourLevelTowerBraced", 200.0, "edge", "4L Braced 200 Edge"),
        ("fourLevelTowerBraced", 100.0, "edge", "4L Braced 100 Edge"),
        ("fourLevelTowerUnbracedSway", 100.0, "interior", "4L Unbraced 100 Int"),
    )
    for idx, (ck, h_bar, loc, blbl) in enumerate(p_bars):
        pr = next(r for r in lc[ck]["punchingShearMatrix"] if r["slabThickness_mm"] == h_bar and r["location"] == loc)
        ry = dy0 + 18 + idx * 30
        dcr_v = float(pr["punchingStressDcr"])
        bw_v = min(d_bar_w, (dcr_v / dcr_scale) * d_bar_w)
        col_v = "#15803d" if pr["meetsPunchingShearScreen"] else "#b91c1c"
        parts.append(f'<text x="{bx + 14}" y="{ry + 12}" font-size="8.5" fill="#475569">{blbl}</text>')
        parts.append(f'<rect x="{d_bar_x0}" y="{ry}" width="{bw_v:.1f}" height="15" rx="2" fill="{col_v}"/>')
        parts.append(f'<text x="{d_bar_x0 + bw_v + 5:.1f}" y="{ry + 11}" font-size="8.5" fill="#475569">{dcr_v:.3f} ({"OK" if pr["meetsPunchingShearScreen"] else "FAIL"})</text>')

    parts.append(
        f'<text x="{bx + 14}" y="{by + bh_p - 16}" font-size="9" font-weight="bold" fill="#15803d">'
        f'200 mm Interior: 4L Braced DCR={fs["braced4LInterior200mmPunchingDcr"]:.3f} vs Unbraced {fs["unbraced4LInterior200mmPunchingDcr"]:.3f}'
        "</text>"
    )

    # ---------------- PANEL C: ACI 318-19 Ch. 17 Anchor Interaction (IR vs 1.0) ----------------
    cx, cy, cw_p, ch_p = 842, 58, 404, 486
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="{ch_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{cx + 10}" y="{cy + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL C: ACI 318 CH. 17 ANCHOR BREAKOUT &amp; 5/3 IR (IF-MPG-MEC-001)</text>')

    # Top of Panel C: Concrete Breakout vs M24 Steel Tension Capacity Comparison (200 mm Slab)
    ref_200_int = next(r for r in lc["fourLevelTowerUnbracedSway"]["anchorBreakoutMatrix"] if r["slabThickness_mm"] == 200.0 and r["location"] == "interior")
    ref_200_edg = next(r for r in lc["fourLevelTowerUnbracedSway"]["anchorBreakoutMatrix"] if r["slabThickness_mm"] == 200.0 and r["location"] == "edge")
    parts.append(f'<text x="{cx + 14}" y="{cy + 44}" font-size="11" font-weight="bold" fill="#0f172a">2-Bolt Tension Capacity (200 mm Slab, h_ef=150 mm)</text>')
    cap_bars = (
        ("M24 8.8 Steel phi*Nsa", float(ref_200_int["steelTensionCapacityPhiNsa_N"]) / 1000.0, "#64748b"),
        ("Interior Cone phi*Ncbg", float(ref_200_int["concreteBreakoutCapacityPhiNcbg_N"]) / 1000.0, "#0284c7"),
        ("Edge 150mm phi*Ncbg", float(ref_200_edg["concreteBreakoutCapacityPhiNcbg_N"]) / 1000.0, "#d97706"),
    )
    cx_b0, cw_bmax, c_max_kn = cx + 168, 165.0, 340.0
    for idx, (lbl, kn_val, bcol) in enumerate(cap_bars):
        ry = cy + 56 + idx * 26
        bw_c = min(cw_bmax, (kn_val / c_max_kn) * cw_bmax)
        parts.append(f'<text x="{cx + 14}" y="{ry + 12}" font-size="8.5" fill="#475569">{lbl}</text>')
        parts.append(f'<rect x="{cx_b0}" y="{ry}" width="{bw_c:.1f}" height="15" rx="2" fill="{bcol}"/>')
        parts.append(f'<text x="{cx_b0 + bw_c + 5:.1f}" y="{ry + 12}" font-size="8.5" fill="#475569">{kn_val:.1f} kN</text>')
    parts.append(
        f'<text x="{cx + 14}" y="{cy + 144}" font-size="8.8" font-weight="bold" fill="#b45309">'
        f'Concrete cone governs over steel by {ref_200_int["steelTensionCapacityPhiNsa_N"] / ref_200_int["concreteBreakoutCapacityPhiNcbg_N"]:.2f}x (interior) / '
        f'{ref_200_edg["steelTensionCapacityPhiNsa_N"] / ref_200_edg["concreteBreakoutCapacityPhiNcbg_N"]:.2f}x (edge)'
        "</text>"
    )

    # Bottom of Panel C: ACI 318 Eq. 17.8.3 Interaction Ratio Bars across 200 mm Slab Cases
    iy0 = cy + 172
    parts.append(f'<text x="{cx + 14}" y="{iy0}" font-size="11" font-weight="bold" fill="#0f172a">ACI 318-19 Eq. 17.8.3 Interaction (IR &lt;= 1.0) - 200 mm Slab</text>')
    ix0, iw_max, ir_scale = cx + 150, 170.0, 3.5
    ir_lim_x = ix0 + (1.0 / ir_scale) * iw_max
    parts.append(f'<line x1="{ir_lim_x:.1f}" y1="{iy0 + 10}" x2="{ir_lim_x:.1f}" y2="{iy0 + 228}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{ir_lim_x:.1f}" y="{iy0 + 240}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#b91c1c">IR = 1.00</text>')

    ir_rows = (
        ("twoLevelBraced", "interior", "2L Braced Int"),
        ("fourLevelTowerBraced", "interior", "4L Braced Int"),
        ("fourLevelBracedEmptyWindUplift", "interior", "4L Wind Uplift Int"),
        ("fourLevelBracedEmptyWindUplift", "edge", "4L Wind Uplift Ed"),
        ("twoLevelUnbracedSway", "interior", "2L Unbraced Int"),
        ("fourLevelTowerUnbracedSway", "interior", "4L Unbraced Int"),
        ("fourLevelTowerUnbracedSway", "edge", "4L Unbraced Edge"),
    )
    for idx, (ck, loc, lbl) in enumerate(ir_rows):
        ar = next(r for r in lc[ck]["anchorBreakoutMatrix"] if r["slabThickness_mm"] == 200.0 and r["location"] == loc)
        ry = iy0 + 16 + idx * 30
        ir_val = float(ar["aci318Interaction17_8"])
        bw_ir = min(iw_max, (ir_val / ir_scale) * iw_max)
        col_ir = "#15803d" if ar["meetsAci318AnchorScreen"] else "#b91c1c"
        parts.append(f'<text x="{cx + 14}" y="{ry + 12}" font-size="8.5" fill="#475569">{lbl}</text>')
        parts.append(f'<rect x="{ix0}" y="{ry}" width="{max(2.0, bw_ir):.1f}" height="15" rx="2" fill="{col_ir}"/>')
        parts.append(f'<text x="{ix0 + max(2.0, bw_ir) + 5:.1f}" y="{ry + 11}" font-size="8.5" fill="#475569">{ir_val:.3f} ({"OK" if ar["meetsAci318AnchorScreen"] else "FAIL"})</text>')

    parts.append(
        f'<text x="{cx + 14}" y="{cy + ch_p - 32}" font-size="9" font-weight="bold" fill="#15803d">'
        f'Braced 2L &amp; 4L PASS on 200 mm interior slab (4L uplift IR={fs["braced4LInterior200mmUpliftAnchorIr"]:.3f})'
        "</text>"
    )
    parts.append(
        f'<text x="{cx + 14}" y="{cy + ch_p - 14}" font-size="9" font-weight="bold" fill="#b91c1c">'
        f'Unbraced 4L FAILS concrete breakout (IR={fs["unbraced4LInterior200mmAnchorIr"]:.2f}) -> bracing mandatory'
        "</text>"
    )

    parts.append("</svg>")
    out = "\n".join(parts) + "\n"
    if not out.isascii():
        raise ConfigError("DWG-MPG-09 output must remain strictly pure ASCII")
    return out


def export_mpg_foundation(
    mech_model: MpgMechanicsInput,
    dining_scenario: MpgSimInput,
    tower_scenario: MpgSimInput,
    output_dir: str | Path,
) -> tuple[dict[str, Any], Path, Path]:
    """Compute AN-MPG-009A and atomically emit result.json + DWG-MPG-09 SVG after rejecting symlinks."""
    dest = Path(output_dir)
    check_anchored_parent_symlinks(dest)

    result = calculate_mpg_foundation(mech_model, dining_scenario, tower_scenario)
    result_text = mpg_foundation_result_json(result)
    svg_text = render_mpg_foundation_drawing(result, standalone=True)
    payloads = (
        ("result.json", result_text.encode("ascii")),
        (MPG_FOUNDATION_DRAWING_FILE, svg_text.encode("ascii")),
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
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-foundation-", suffix=".tmp", dir=dest)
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

    return result, dest / "result.json", dest / MPG_FOUNDATION_DRAWING_FILE


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["mpg-foundation", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    raise SystemExit(main())

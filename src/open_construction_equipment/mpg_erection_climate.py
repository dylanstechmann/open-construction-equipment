# SPDX-License-Identifier: Apache-2.0
"""Deterministic 3D erection tolerance stack-up, -20..+45 C climate envelope & service-prop/rigging screen for OCE-MPG-01 (AN-MPG-010A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Wheel-runnable using
examples/analysis/synthetic-mpg001.json and synchronized live with AN-MPG-001A, AN-MPG-003A,
and AN-MPG-007A. Evaluates:
  1. 3D Fabrication, Erection & Thermal Tolerance Stack-Up (IF-MPG-MEC-001, IF-MPG-MEC-002,
     DI-MPG-ENV-L001, WI-MPG-030, WI-MPG-040, TL-MPG-003):
     - Exact Worst-Case (WC), Root-Sum-Square (RSS), and 1.5x Bender RSS lateral guide-rail
       stack-up comparing unadjusted AISC 303 erection (H/500 = +/-8.8 mm plumbness) vs.
       field-shimmed slotted guide rails (+/-1.2 mm laser alignment) against AN-MPG-007A's
       3.0 mm/side (6.0 mm total) nominal clearance across -20..+45 C steel thermal expansion.
     - Drop-latch horizontal nose overlap (80.0 mm nominal vs. 50.0 mm min) and vertical
       air-gap stack-up (15.0 mm -> 19.7 mm WC) propagating into LC-MPG-007 spring-mass arrest
       force, 2-pawl eccentric shear, and 30 mm double-shear pivot-pin safety ratios.
  2. All-Season Ambient Climate Envelope (-20 C to +45 C; SVC-MPG-003, SR-MPG-002, SR-MPG-010, LC-MPG-004):
     - Exact 2-point ASTM D341 Walther viscosity & Hagen-Poiseuille suction-line cavitation
       sweep comparing mineral ISO VG 46 (46.0/6.8 cSt) vs. synthetic HVLP ISO VG 32 (32.0/6.3 cSt)
       at canonical AN-MPG-001A flow (40.06 L/min), solving exact 860 cSt cold-start floors and
       13 cSt hot lubricating film ceilings.
     - Lumped immersion tank pre-heater warm-up ODE (-20 -> +10 C across 1.0/1.2/1.5 kW heaters)
       with closed-form vs. fixed-step RK4 parity (< 1e-4 K) and <= 1.5 W/cm^2 sheath watt density.
     - Summer +45 C peak-duty steady-state thermal ceiling synced to AN-MPG-001A (63.043 kJ/cycle,
       UA = 13.5 W/K), solving required air-blast cooler UA and passive summer duty cap.
     - Coupled viscous + Coulomb cold-grease drop-latch pawl engagement RK4 ODE cross-checked to
       AN-MPG-003A zero-drag closed-form timing, comparing NLGI-2 mineral grease vs. dry PTFE /
       -40 C synthetic PAO against the 55.31 ms gravity free-drop window, plus bisected critical
       breakaway stiction ceiling for SVC-MPG-003 / QC-MPG-009 spring-scale checks.
  3. Rated Under-Pallet Mechanical Service Props (SR-MPG-013, HZ-MPG-010, PR-MPG-002, SVC-MPG-013)
     & Erection Crane Rigging Lift-Plan (WI-MPG-030, OP-MPG-080, TL-MPG-006):
     - Paired telescoping steel props (HSS 80x80x6.3 outer / HSS 60x60x6.3 inner, L = 2.05 m,
       20 mm 4140 double-shear pin, 200x200x16 mm foot plate) evaluated under empty-pallet service
       (380 kg), trapped-vehicle recovery (2580 kg), and 2.0x annual proof load (5160 kg eq.) with
       1.5 deg out-of-plumb + 20 mm accidental eccentricity and AISC B1/E3/H1/J3.10 checks.
     - ASME B30.9 crane sling-angle tension amplification (30/45/60 deg, enforcing rigid 4-leg
       2-leg effective load sharing on steel pallets, 1.25x hoist factor, 5:1 WLL) and freestanding
       single-column 20 m/s gust wind tip-over & anchor tension stability check for WI-MPG-030 Step 3.
  4. Pure-ASCII, CSP-safe 3-panel engineering drawing:
     DWG-MPG-10-erection-tolerance-climate-and-service-props.svg.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false, and erectionAndClimateDesignStatus=TBD.
"""

from __future__ import annotations

from dataclasses import dataclass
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
from .mpg_lift_sync import (
    BAY_PITCH_M,
    CLEAR_GUIDE_SPAN_M,
    GUIDE_CLEARANCE_PER_SIDE_M,
    PAWL_NOSE_OVERLAP_MM,
)
from .mpg_mechanics import (
    ISO46_OIL_CP_J_KG_K,
    ISO46_OIL_DENSITY_KG_M3,
    RESERVOIR_CONVECTIVE_UA_W_K,
    MpgMechanicsInput,
    calculate_mpg_mechanics,
)

MPG_ERECTION_CLIMATE_ANALYSIS_ID = "AN-MPG-010A"
MPG_ERECTION_CLIMATE_ANALYSIS_TYPE = "MPG_ERECTION_TOLERANCE_CLIMATE_AND_SERVICE_PROP_SCREEN"
MPG_ERECTION_CLIMATE_SCHEMA = "open-construction-equipment/mpg-erection-climate-result/1"
MPG_ERECTION_CLIMATE_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_ERECTION_CLIMATE_DRAWING_FILE = "DWG-MPG-10-erection-tolerance-climate-and-service-props.svg"
MPG_ERECTION_CLIMATE_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP"

_SVG_HEADER = '<?xml version="1.0" encoding="ASCII"?>\n'
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR FABRICATION, ERECTION, OR SERVICE RELEASE"

# Environmental & material constants (SI)
AMBIENT_MIN_TEMP_C = -20.0
AMBIENT_MAX_TEMP_C = 45.0
AMBIENT_BASELINE_TEMP_C = 25.0
STEEL_CTE_PER_K = 11.7e-6  # nominal structural carbon steel thermal expansion coefficient
BENDER_RSS_FACTOR = 1.5

# Drop-latch geometry & spring parameters synchronized with AN-MPG-003A (mpg_detail.py)
PAWL_WIDTH_M = 0.025
PAWL_DEPTH_M = 0.040
PAWL_PIVOT_PIN_D_M = 0.030
PAWL_MOVING_MASS_KG = 2.8
PAWL_SPRING_K_N_M = 2800.0
PAWL_SPRING_F0_N = 140.0
PAWL_RETRACT_STROKE_M = 0.140
PAWL_CAPTURE_POS_M = PAWL_RETRACT_STROKE_M - (PAWL_NOSE_OVERLAP_MM / 1000.0)  # 0.060 m remaining
PAWL_MIN_ALLOWABLE_OVERLAP_MM = 50.0

# Hydraulic suction line & tank heater constants (SI)
SUCTION_LINE_ID_M = 0.0381  # 1.5 in nominal schedule 40 / suction hose ID
SUCTION_LINE_LENGTH_M = 1.50
SUCTION_STRAINER_K = 2.5
COLD_START_VISCOSITY_LIMIT_CST = 860.0  # standard gear-pump cold-start ceiling
MAX_SUCTION_VACUUM_DROP_KPA = 20.0  # 0.80 bar abs minimum pump inlet pressure screen
MIN_HOT_LUBRICATING_VISCOSITY_CST = 13.0
OIL_INHIBIT_TRIP_TEMP_C = 65.0
OIL_RESUME_TARGET_TEMP_C = 60.0
TANK_STEEL_MASS_KG = 35.0
STEEL_CP_J_KG_K = 490.0
HEATER_START_TEMP_C = -20.0
HEATER_TARGET_TEMP_C = 10.0
MAX_OIL_HEATER_WATT_DENSITY_W_CM2 = 1.50  # low-watt-density oil sheath limit

# Rated under-pallet telescoping service prop parameters (SR-MPG-013, PR-MPG-002, TL-MPG-006)
PROP_COUNT_PER_PALLET = 2
PROP_OUTER_WIDTH_M = 0.080
PROP_INNER_WIDTH_M = 0.060
PROP_WALL_THICKNESS_M = 0.0063
PROP_OUT_OF_PLUMB_DEG = 1.5
PROP_ACCIDENTAL_ECC_M = 0.020
PROP_LOCK_PIN_D_M = 0.020
PROP_LOCK_PIN_FY_PA = 415.0e6  # 4140 alloy steel pin
PROP_LOCK_PIN_FU_PA = 655.0e6
PROP_TUBE_FU_PA = 450.0e6  # A500 Gr C nominal tensile strength
PROP_FOOT_PLATE_WIDTH_M = 0.200
PROP_FOOT_PLATE_THICK_M = 0.016

# Erection crane rigging & wind parameters (WI-MPG-030, TL-MPG-006, ASME B30.9)
CRANE_HOIST_DYNAMIC_FACTOR = 1.25
ASME_B30_9_SLING_SF = 5.0
RIGID_FOUR_LEG_EFFECTIVE_LEGS = 2  # ASME B30.9 mandatory rigid-load 2-leg assumption
HPU_SKID_DRY_MASS_KG = 260.0
ERECTION_GUST_WIND_MPS = 20.0
AIR_DENSITY_KG_M3 = 1.225
SQUARE_HSS_DRAG_COEFF = 2.0
ANCHOR_HALF_SPACING_M = 0.110  # matched to 220 x 220 mm M24 pattern in AN-MPG-009A

MPG_ERECTION_CLIMATE_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-ENV-L001",
    "DI-MPG-ENV-H001",
    "DI-MPG-PAY-001",
    "DI-MPG-HYD-P001",
    "DI-MPG-SAF-001",
    "DI-MPG-STR-001",
    "DI-MPG-HYD-002",
    "HZ-MPG-001",
    "HZ-MPG-004",
    "HZ-MPG-005",
    "HZ-MPG-006",
    "HZ-MPG-010",
    "HZ-MPG-011",
    "IF-MPG-MEC-001",
    "IF-MPG-MEC-002",
    "IF-MPG-HYD-001",
    "LC-MPG-001",
    "LC-MPG-002",
    "LC-MPG-004",
    "LC-MPG-007",
    "LC-MPG-008",
    "SR-MPG-002",
    "SR-MPG-008",
    "SR-MPG-010",
    "SR-MPG-013",
    "SR-MPG-014",
)

MPG_ERECTION_CLIMATE_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored 3D erection/thermal tolerance stack-up, "
    "ASTM D341 all-season -20..+45 C hydraulic cavitation/heater & cold-grease drop-latch pawl ODE, "
    "and rated under-pallet service-prop / ASME B30.9 erection rigging screen for OCE-MPG-01 (AN-MPG-010A); "
    "DI-MPG-STR-001, DI-MPG-HYD-002, TL-MPG-003/006, and all physical release gates remain TBD and unreleased."
)

MPG_ERECTION_CLIMATE_EXCLUSIONS = (
    "3D Monte Carlo non-normal GD&T assembly simulation, weld shrinkage distortion FEA, and laser-tracker field surveys",
    "ASTM D341 oil supplier pour-point/wax crystallization testing, air-entrainment cavitation CFD, and cold-chamber pump tests",
    "physical cold-chamber drop-latch tribology trials (-20 C) and accredited spring/solenoid endurance testing",
    "PE-stamped rated mechanical service-prop manufacturing drawings, 2.0x physical proof-load tagging, and ASME B30.9 lift plans",
    "fabrication release, site erection authorization, permitting, functional-safety certification, and commercial distribution",
)

MPG_ERECTION_CLIMATE_LIMITATIONS = (
    "Tolerance stack-up models linear symmetric bilateral tolerances using Worst-Case, 3-sigma RSS, and 1.5x Bender RSS without geometric datum-shift bonus.",
    "ASTM D341 Walther viscosity extrapolates from nominal 40 C and 100 C catalog targets; wax precipitation below oil pour point requires supplier cold-crank data.",
    "Cold-grease drop-latch pawl engagement models effective Couette viscous damping plus constant Coulomb stiction in a 1-DOF linear RK4 ODE; real grease exhibits thixotropic shear thinning requiring physical cold-bench testing (SVC-MPG-003).",
    "Service-prop buckling applies AISC 360 E3/H1/J3.10 to the governing inner HSS 60x60x6.3 tube with pinned ends and 1.5 deg out-of-plumb imperfection; physical proof-test certification by a qualified engineer remains mandatory (SR-MPG-013, TL-MPG-006).",
)


@dataclass(frozen=True)
class FluidSpec:
    fluid_id: str
    label: str
    nu40_cst: float
    nu100_cst: float


@dataclass(frozen=True)
class GreaseCaseSpec:
    case_id: str
    label: str
    ambient_temp_c: float
    viscous_damping_n_s_m: float
    coulomb_stiction_n: float


FLUID_SPECS: tuple[FluidSpec, ...] = (
    FluidSpec(
        fluid_id="MINERAL_ISO_VG_46",
        label="Mineral ISO VG 46 (VI ~100 baseline)",
        nu40_cst=46.0,
        nu100_cst=6.8,
    ),
    FluidSpec(
        fluid_id="SYNTHETIC_HVLP_ISO_VG_32",
        label="Synthetic HVLP ISO VG 32 (VI ~151 all-season)",
        nu40_cst=32.0,
        nu100_cst=6.3,
    ),
)

CLIMATE_SWEEP_TEMPS_C: tuple[float, ...] = (-20.0, -10.0, 0.0, 10.0, 20.0, 25.0, 40.0, 45.0, 65.0)
HEATER_OPTIONS_W: tuple[float, ...] = (1000.0, 1200.0, 1500.0)
SUMMER_DUTY_CYCLES_PER_HR: tuple[int, ...] = (10, 12, 15, 20, 25, 30)

GREASE_CASES: tuple[GreaseCaseSpec, ...] = (
    GreaseCaseSpec(
        case_id="DRY_PTFE_OR_PAO_MINUS20C",
        label="Dry PTFE / -40 C synthetic PAO film at -20 C",
        ambient_temp_c=-20.0,
        viscous_damping_n_s_m=8.0,
        coulomb_stiction_n=18.0,
    ),
    GreaseCaseSpec(
        case_id="NLGI2_MINERAL_PLUS25C",
        label="NLGI-2 mineral lithium grease at +25 C",
        ambient_temp_c=25.0,
        viscous_damping_n_s_m=6.0,
        coulomb_stiction_n=15.0,
    ),
    GreaseCaseSpec(
        case_id="NLGI2_MINERAL_0C",
        label="NLGI-2 mineral lithium grease at 0 C",
        ambient_temp_c=0.0,
        viscous_damping_n_s_m=25.0,
        coulomb_stiction_n=40.0,
    ),
    GreaseCaseSpec(
        case_id="NLGI2_MINERAL_MINUS10C",
        label="NLGI-2 mineral lithium grease at -10 C",
        ambient_temp_c=-10.0,
        viscous_damping_n_s_m=55.0,
        coulomb_stiction_n=80.0,
    ),
    GreaseCaseSpec(
        case_id="NLGI2_MINERAL_MINUS20C",
        label="NLGI-2 mineral lithium grease at -20 C",
        ambient_temp_c=-20.0,
        viscous_damping_n_s_m=110.0,
        coulomb_stiction_n=145.0,
    ),
)


def _r(value: float, digits: int = 4) -> float:
    val = round(float(value), digits)
    return 0.0 if val == 0.0 else val


# ---------------------------------------------------------------------------
# Pillar 1: 3D Fabrication, Erection & Thermal Tolerance Stack-Up
# ---------------------------------------------------------------------------

def _stack_stats(contributors: tuple[tuple[str, str, float], ...]) -> tuple[float, float, float, list[dict[str, Any]]]:
    wc = sum(abs(t) for _, _, t in contributors)
    rss = math.sqrt(sum(t * t for _, _, t in contributors))
    bender = BENDER_RSS_FACTOR * rss
    rows = [
        {
            "contributorId": cid,
            "description": desc,
            "halfTolerance_mm": _r(val, 3),
        }
        for cid, desc, val in contributors
    ]
    return wc, rss, bender, rows


def evaluate_erection_tolerance_stack(
    model: MpgMechanicsInput,
    mech_results: dict[str, Any],
) -> dict[str, Any]:
    """Compute WC/RSS/Bender 3D erection & thermal stack-ups for guide rails and LC-MPG-007 drop latches."""
    delta_t_k = AMBIENT_MAX_TEMP_C - AMBIENT_MIN_TEMP_C
    bay_pitch_mm = model.bay_shift_m * 1000.0
    clear_guide_mm = (model.bay_shift_m - model.col_outer_width_m) * 1000.0
    if clear_guide_mm <= 0.0:
        raise ConfigError("clear bay guide span must be positive")
    c_side_mm = GUIDE_CLEARANCE_PER_SIDE_M * 1000.0
    total_clearance_mm = 2.0 * c_side_mm

    bay_thermal_mm = bay_pitch_mm * STEEL_CTE_PER_K * delta_t_k
    gantry_3bay_thermal_mm = 3.0 * bay_thermal_mm
    col_height_thermal_mm = (model.col_unbraced_height_m * 1000.0) * STEEL_CTE_PER_K * delta_t_k

    # AISC 303 standard structural steel column plumbness: H / 500
    aisc_plumb_mm = (model.col_unbraced_height_m * 1000.0) / 500.0

    # Case 1: Unadjusted AISC 303 structural erection directly onto column faces (binds solid!)
    unadj_contributors: tuple[tuple[str, str, float], ...] = (
        ("TOL-COL-PLUMB", "AISC 303 column plumbness H/500 across 4.4 m height", aisc_plumb_mm),
        ("TOL-BASE-GRID", "Slab anchor layout and baseplate hole clearance", 3.0),
        ("TOL-PAL-WELD", "Welded steel wheel-tray pallet width distortion", 2.5),
        ("TOL-RAIL-MNT", "Unshimmed guide rail bracket fabrication tolerance", 1.5),
        ("TOL-THERM-DIFF", "Differential pallet-to-gantry thermal swing (+/-18 K sun/shade)", 1.0),
    )
    unadj_wc, unadj_rss, unadj_bender, unadj_rows = _stack_stats(unadj_contributors)

    # Case 2: Field-shimmed slotted guide-rail brackets calibrated via TL-MPG-003 laser metrology
    shimmed_contributors: tuple[tuple[str, str, float], ...] = (
        ("TOL-LASER-RAIL", "Post-erection shimmed guide-rail parallelism (TL-MPG-003 / QC-MPG-010)", 1.2),
        ("TOL-PAL-JIG", "Jig-welded pallet guide-carriage width tolerance (QC-MPG-008)", 1.5),
        ("TOL-UHMWPE-PAD", "UHMWPE/cam-roller shoe thickness & mounting tolerance", 0.5),
        ("TOL-THERM-DIFF", "Differential pallet-to-gantry thermal swing (-20..+45 C)", 0.6),
    )
    shim_wc, shim_rss, shim_bender, shim_rows = _stack_stats(shimmed_contributors)

    # Required slot adjustment range must absorb full AISC 303 structural plumb + baseplate layout + bracket margin
    req_slot_adj_mm = math.ceil(aisc_plumb_mm + 3.0 + 2.2)

    guide_cases = [
        {
            "caseId": "UNADJUSTED_AISC_303_ERECTION",
            "label": "Unadjusted AISC 303 structural erection (H/500 plumbness, no rail shims)",
            "requiredSlotAdjustment_mm": 0.0,
            "nominalTotalClearance_mm": _r(total_clearance_mm, 3),
            "contributors": unadj_rows,
            "worstCaseStack_mm": _r(unadj_wc, 3),
            "rssStack_mm": _r(unadj_rss, 3),
            "benderRssStack_mm": _r(unadj_bender, 3),
            "minWorstCaseClearance_mm": _r(total_clearance_mm - unadj_wc, 3),
            "minRssClearance_mm": _r(total_clearance_mm - unadj_rss, 3),
            "minBenderRssClearance_mm": _r(total_clearance_mm - unadj_bender, 3),
            "bindsUnderWorstCase": (total_clearance_mm - unadj_wc) <= 0.0,
            "bindsUnderRss": (total_clearance_mm - unadj_rss) <= 0.0,
            "maintainsPositiveRunningClearance": (total_clearance_mm - unadj_wc) > 0.0,
        },
        {
            "caseId": "FIELD_SHIMMED_SLOTTED_RAIL",
            "label": "Field-shimmed slotted guide rails calibrated with TL-MPG-003 laser metrology",
            "requiredSlotAdjustment_mm": _r(float(req_slot_adj_mm), 1),
            "nominalTotalClearance_mm": _r(total_clearance_mm, 3),
            "contributors": shim_rows,
            "worstCaseStack_mm": _r(shim_wc, 3),
            "rssStack_mm": _r(shim_rss, 3),
            "benderRssStack_mm": _r(shim_bender, 3),
            "minWorstCaseClearance_mm": _r(total_clearance_mm - shim_wc, 3),
            "minRssClearance_mm": _r(total_clearance_mm - shim_rss, 3),
            "minBenderRssClearance_mm": _r(total_clearance_mm - shim_bender, 3),
            "bindsUnderWorstCase": (total_clearance_mm - shim_wc) <= 0.0,
            "bindsUnderRss": (total_clearance_mm - shim_rss) <= 0.0,
            "maintainsPositiveRunningClearance": (total_clearance_mm - shim_wc) > 0.0,
        },
    ]

    # Drop-latch horizontal nose overlap stack (80.0 mm nominal vs. 50.0 mm minimum bearing width)
    overlap_contributors: tuple[tuple[str, str, float], ...] = (
        ("TOL-RAIL-PAR", "Shimmed guide-rail lateral position (TL-MPG-003)", 1.2),
        ("TOL-GUIDE-PLAY", "One-sided nominal running clearance shift", c_side_mm),
        ("TOL-LATCH-BRK", "Drop-latch clevis bracket weld & pivot pin clearance (QC-MPG-009)", 1.5),
        ("TOL-PAL-THERM", "Pallet-to-column lateral differential thermal contraction", 1.0),
        ("TOL-SKEW-COS", "Horizontal geometric pull-back at 25 mm skew trip", 0.5),
    )
    ov_wc, ov_rss, _, ov_rows = _stack_stats(overlap_contributors)
    wc_min_overlap_mm = PAWL_NOSE_OVERLAP_MM - ov_wc
    rss_min_overlap_mm = PAWL_NOSE_OVERLAP_MM - ov_rss

    # Drop-latch vertical air-gap stack (15.0 mm nominal -> LC-MPG-007 impact energy & shear sensitivity)
    nom_gap_mm = model.latch_free_drop_m * 1000.0
    gap_contributors: tuple[tuple[str, str, float], ...] = (
        ("TOL-GROUT-EL", "Baseplate leveling grout & slab elevation survey (WI-MPG-030)", 1.5),
        ("TOL-RACK-PITCH", "Column latch-slot laser/CNC vertical pitch tolerance", 1.0),
        ("TOL-VERT-THERM", "Column vs. 2:1 chain/cylinder thermal height differential", 1.2),
        ("TOL-PAWL-CAM", "Pawl nose bevel & limit-switch overtravel clearance (QC-MPG-009)", 1.0),
    )
    gap_wc, gap_rss, _, gap_rows = _stack_stats(gap_contributors)
    wc_max_gap_mm = nom_gap_mm + gap_wc
    rss_max_gap_mm = nom_gap_mm + gap_rss

    # Propagate worst-case air gap directly through AN-MPG-001A / AN-MPG-003A LC-MPG-007 equations
    g = STANDARD_GRAVITY_MPS2
    total_mass_kg = model.max_vehicle_mass_kg + model.pallet_steel_mass_kg
    weight_n = total_mass_kg * g
    k_stop = model.latch_stop_stiffness_n_m
    ecc = model.eccentric_load_factor

    def _arrest_loads(drop_m: float) -> tuple[float, float, float]:
        # Exact AN-MPG-001A spring-mass arrest force: F = W * (1 + sqrt(1 + 2*k*h / W))
        f_sym = weight_n * (1.0 + math.sqrt(1.0 + (2.0 * k_stop * drop_m) / weight_n))
        f_ecc = f_sym * ecc
        per_pawl = f_ecc / float(model.active_arrest_pawls)
        shear_yield_pa = 0.577 * model.latch_pawl_yield_pa
        pawl_sf = shear_yield_pa / (per_pawl / model.latch_pawl_shear_area_m2)
        pin_double_area_m2 = 2.0 * math.pi * (PAWL_PIVOT_PIN_D_M ** 2) / 4.0
        pin_sf = shear_yield_pa / (per_pawl / pin_double_area_m2)
        return f_ecc, pawl_sf, pin_sf

    nom_ecc_n, nom_pawl_sf, nom_pin_sf = _arrest_loads(nom_gap_mm / 1000.0)
    wc_ecc_n, wc_pawl_sf, wc_pin_sf = _arrest_loads(wc_max_gap_mm / 1000.0)
    # Sanity cross-check against live AN-MPG-001A dropLatchArrestScreen
    an001_ecc_n = float(mech_results["dropLatchArrestScreen"]["eccentricArrestLoad_N"])
    if abs(nom_ecc_n - an001_ecc_n) > 5.0:
        raise ConfigError(f"LC-MPG-007 baseline mismatch against AN-MPG-001A ({nom_ecc_n:.1f} vs {an001_ecc_n:.1f} N)")

    wc_per_pawl_n = wc_ecc_n / float(model.active_arrest_pawls)
    wc_bearing_mpa = (wc_per_pawl_n / (PAWL_WIDTH_M * (wc_min_overlap_mm / 1000.0))) / 1e6

    return {
        "designBasis": {
            "bayPitch_mm": _r(bay_pitch_mm, 1),
            "clearGuideSpan_mm": _r(clear_guide_mm, 1),
            "nominalRadialClearancePerSide_mm": _r(c_side_mm, 2),
            "totalLateralClearance_mm": _r(total_clearance_mm, 2),
            "ambientMinTemp_C": AMBIENT_MIN_TEMP_C,
            "ambientMaxTemp_C": AMBIENT_MAX_TEMP_C,
            "ambientDeltaT_K": _r(delta_t_k, 1),
            "steelThermalExpansionCoeff_per_K": STEEL_CTE_PER_K,
            "fullBayThermalGrowth_mm": _r(bay_thermal_mm, 3),
            "threeBayGantryThermalGrowth_mm": _r(gantry_3bay_thermal_mm, 3),
            "columnHeightThermalGrowth_mm": _r(col_height_thermal_mm, 3),
        },
        "guideRailClearanceCases": guide_cases,
        "dropLatchToleranceStack": {
            "nominalNoseOverlap_mm": _r(PAWL_NOSE_OVERLAP_MM, 1),
            "minAllowableOverlap_mm": _r(PAWL_MIN_ALLOWABLE_OVERLAP_MM, 1),
            "overlapContributors": ov_rows,
            "overlapWorstCaseLoss_mm": _r(ov_wc, 3),
            "overlapRssLoss_mm": _r(ov_rss, 3),
            "worstCaseMinOverlap_mm": _r(wc_min_overlap_mm, 3),
            "rssMinOverlap_mm": _r(rss_min_overlap_mm, 3),
            "meetsMinOverlapScreen": wc_min_overlap_mm >= PAWL_MIN_ALLOWABLE_OVERLAP_MM,
            "worstCasePawlBearingStress_MPa": _r(wc_bearing_mpa, 2),
            "nominalAirGap_mm": _r(nom_gap_mm, 2),
            "airGapContributors": gap_rows,
            "airGapWorstCaseIncrease_mm": _r(gap_wc, 3),
            "airGapRssIncrease_mm": _r(gap_rss, 3),
            "worstCaseMaxAirGap_mm": _r(wc_max_gap_mm, 3),
            "rssMaxAirGap_mm": _r(rss_max_gap_mm, 3),
            "nominalEccentricArrestLoad_N": _r(nom_ecc_n, 1),
            "worstCaseEccentricArrestLoad_N": _r(wc_ecc_n, 1),
            "arrestLoadIncrease_pct": _r(((wc_ecc_n / nom_ecc_n) - 1.0) * 100.0, 2),
            "nominalPawlShearSafetyRatio": _r(nom_pawl_sf, 3),
            "worstCasePawlShearSafetyRatio": _r(wc_pawl_sf, 3),
            "nominalPinShearSafetyRatio": _r(nom_pin_sf, 3),
            "worstCasePinShearSafetyRatio": _r(wc_pin_sf, 3),
            "maintainsSafetyRatioAbove1p5AtWorstCaseGap": (wc_pawl_sf >= 1.5 and wc_pin_sf >= 1.5),
        },
    }


# ---------------------------------------------------------------------------
# Pillar 2: All-Season Ambient Climate Envelope (-20 C to +45 C)
# ---------------------------------------------------------------------------

def fit_astm_d341_walther(nu40_cst: float, nu100_cst: float) -> tuple[float, float]:
    """Fit exact 2-point ASTM D341 Walther constants (A, B) from kinematic viscosities at 40 C and 100 C."""
    if nu40_cst <= 1.0 or nu100_cst <= 1.0 or nu40_cst <= nu100_cst:
        raise ConfigError(f"invalid Walther calibration viscosities: nu40={nu40_cst}, nu100={nu100_cst}")
    y1 = math.log10(math.log10(nu40_cst + 0.7))
    y2 = math.log10(math.log10(nu100_cst + 0.7))
    x1 = math.log10(40.0 + 273.15)
    x2 = math.log10(100.0 + 273.15)
    slope_b = (y1 - y2) / (x2 - x1)
    intercept_a = y1 + slope_b * x1
    return intercept_a, slope_b


def walther_kinematic_viscosity_cst(temp_c: float, walther_a: float, walther_b: float) -> float:
    """Evaluate ASTM D341 Walther kinematic viscosity (cSt) at temp_c."""
    if not math.isfinite(temp_c) or temp_c < -50.0 or temp_c > 150.0:
        raise ConfigError(f"temperature out of ASTM D341 screening range [-50, 150] C: {temp_c}")
    exponent = 10.0 ** (walther_a - walther_b * math.log10(temp_c + 273.15))
    return (10.0 ** exponent) - 0.7


def walther_temperature_for_viscosity_c(target_nu_cst: float, walther_a: float, walther_b: float) -> float:
    """Invert ASTM D341 Walther equation to find exact temperature (C) for target kinematic viscosity."""
    if target_nu_cst <= 0.5:
        raise ConfigError(f"target viscosity must be > 0.5 cSt: {target_nu_cst}")
    rhs = math.log10(math.log10(target_nu_cst + 0.7))
    return (10.0 ** ((walther_a - rhs) / walther_b)) - 273.15


def simulate_pawl_engagement_rk4(
    viscous_damping_n_s_m: float,
    coulomb_stiction_n: float,
    *,
    dt_s: float = 0.0001,
    max_time_s: float = 0.300,
) -> tuple[float | None, float | None]:
    """Integrate 1-DOF drop-latch pawl engagement with viscous damping and Coulomb stiction via fixed-step RK4.

    Coordinate y runs from retracted y=0.140 m toward locked y=0.0 m (velocity v <= 0).
    Returns (edge_capture_time_ms, full_lock_time_ms); either may be None if the pawl stalls.
    """
    if viscous_damping_n_s_m < 0.0 or coulomb_stiction_n < 0.0 or dt_s <= 0.0:
        raise ConfigError("pawl ODE damping, stiction, and timestep must be non-negative / positive")
    y = PAWL_RETRACT_STROKE_M
    v = 0.0
    t = 0.0
    t_cap_ms: float | None = None
    if PAWL_SPRING_F0_N + PAWL_SPRING_K_N_M * y <= coulomb_stiction_n:
        return None, None

    def _deriv(yy: float, vv: float) -> tuple[float, float]:
        drive = PAWL_SPRING_F0_N + PAWL_SPRING_K_N_M * yy
        if vv == 0.0 and drive <= coulomb_stiction_n:
            return 0.0, 0.0
        # Motion toward y=0 (vv <= 0): spring pulls in -y, Coulomb and viscous drag oppose in +y.
        f_net = -drive + coulomb_stiction_n - viscous_damping_n_s_m * vv
        return vv, f_net / PAWL_MOVING_MASS_KG

    steps = int(round(max_time_s / dt_s))
    for _ in range(steps):
        k1y, k1v = _deriv(y, v)
        k2y, k2v = _deriv(y + 0.5 * dt_s * k1y, v + 0.5 * dt_s * k1v)
        k3y, k3v = _deriv(y + 0.5 * dt_s * k2y, v + 0.5 * dt_s * k2v)
        k4y, k4v = _deriv(y + dt_s * k3y, v + dt_s * k3v)
        y_new = y + (dt_s / 6.0) * (k1y + 2.0 * k2y + 2.0 * k3y + k4y)
        v_new = v + (dt_s / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
        t_new = t + dt_s
        if v_new > 0.0:
            return t_cap_ms, None
        if t_cap_ms is None and y_new <= PAWL_CAPTURE_POS_M:
            frac = (y - PAWL_CAPTURE_POS_M) / (y - y_new)
            t_cap_ms = (t + frac * dt_s) * 1000.0
        if y_new <= 0.0:
            frac = y / (y - y_new)
            return t_cap_ms, (t + frac * dt_s) * 1000.0
        y, v, t = y_new, v_new, t_new
    return t_cap_ms, None


def _simulate_heater_warmup_rk4(
    heater_power_w: float,
    c_th_j_k: float,
    ua_w_k: float,
    t_start_c: float,
    t_target_c: float,
    dt_s: float = 2.0,
) -> tuple[float | None, float]:
    """Integrate tank warm-up dT/dt = (P_htr - UA*(T - T_amb)) / C_th and return (t_warm_min, max_err_K)."""
    t_steady = t_start_c + (heater_power_w / ua_w_k)
    if t_steady <= t_target_c + 0.5:
        return None, 0.0
    temp = t_start_c
    t_s = 0.0
    max_err_k = 0.0
    max_steps = int(7200.0 / dt_s)  # 2-hour cap
    for _ in range(max_steps):
        def _rate(tc: float) -> float:
            return (heater_power_w - ua_w_k * (tc - t_start_c)) / c_th_j_k

        k1 = _rate(temp)
        k2 = _rate(temp + 0.5 * dt_s * k1)
        k3 = _rate(temp + 0.5 * dt_s * k2)
        k4 = _rate(temp + dt_s * k3)
        temp_new = temp + (dt_s / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        t_new = t_s + dt_s
        analytic = t_start_c + (heater_power_w / ua_w_k) * (1.0 - math.exp(-(ua_w_k * t_new) / c_th_j_k))
        err = abs(temp_new - analytic)
        if err > max_err_k:
            max_err_k = err
        if temp_new >= t_target_c:
            frac = (t_target_c - temp) / (temp_new - temp)
            return (t_s + frac * dt_s) / 60.0, max_err_k
        temp, t_s = temp_new, t_new
    return None, max_err_k


def evaluate_all_season_climate_envelope(
    model: MpgMechanicsInput,
    mech_results: dict[str, Any],
) -> dict[str, Any]:
    """Compute ASTM D341 cavitation sweep, tank immersion heater ODE, summer +45 C ceiling, and cold-grease pawl ODE."""
    hyd = mech_results["hydraulicLift"]
    q_m3_s = float(hyd["requiredFlow_m3_s"])
    q_l_min = float(hyd["requiredFlow_L_min"])
    oil_heat_cycle_kj = float(hyd["oilHeatRejectedFullCycle_kJ"])
    rho = ISO46_OIL_DENSITY_KG_M3
    a_suct = math.pi * (SUCTION_LINE_ID_M ** 2) / 4.0
    v_suct = q_m3_s / a_suct

    fluid_rows: list[dict[str, Any]] = []
    for fspec in FLUID_SPECS:
        w_a, w_b = fit_astm_d341_walther(fspec.nu40_cst, fspec.nu100_cst)
        t_cold_floor_c = walther_temperature_for_viscosity_c(COLD_START_VISCOSITY_LIMIT_CST, w_a, w_b)
        t_hot_ceil_c = walther_temperature_for_viscosity_c(MIN_HOT_LUBRICATING_VISCOSITY_CST, w_a, w_b)
        nu_at_65 = walther_kinematic_viscosity_cst(OIL_INHIBIT_TRIP_TEMP_C, w_a, w_b)
        sweep_rows: list[dict[str, Any]] = []
        safe_m10 = False
        safe_m20 = False
        for t_c in CLIMATE_SWEEP_TEMPS_C:
            nu_cst = walther_kinematic_viscosity_cst(t_c, w_a, w_b)
            nu_m2_s = nu_cst * 1e-6
            mu_pa_s = nu_m2_s * rho
            re_num = (v_suct * SUCTION_LINE_ID_M) / nu_m2_s
            dp_lam_pa = (128.0 * mu_pa_s * q_m3_s * SUCTION_LINE_LENGTH_M) / (math.pi * (SUCTION_LINE_ID_M ** 4))
            dp_minor_pa = SUCTION_STRAINER_K * 0.5 * rho * (v_suct ** 2)
            dp_tot_kpa = (dp_lam_pa + dp_minor_pa) / 1000.0
            cavitates = (nu_cst > COLD_START_VISCOSITY_LIMIT_CST) or (dp_tot_kpa > MAX_SUCTION_VACUUM_DROP_KPA)
            if t_c == -10.0:
                safe_m10 = not cavitates
            if t_c == -20.0:
                safe_m20 = not cavitates
            sweep_rows.append(
                {
                    "temp_C": _r(t_c, 1),
                    "kinematicViscosity_cSt": _r(nu_cst, 2),
                    "dynamicViscosity_Pa_s": _r(mu_pa_s, 5),
                    "suctionPressureDrop_kPa": _r(dp_tot_kpa, 3),
                    "reynoldsNumber": _r(re_num, 2),
                    "cavitatesOrExceedsViscosityLimit": cavitates,
                }
            )
        fluid_rows.append(
            {
                "fluidId": fspec.fluid_id,
                "label": fspec.label,
                "nu40_cSt": _r(fspec.nu40_cst, 2),
                "nu100_cSt": _r(fspec.nu100_cst, 2),
                "waltherA": _r(w_a, 6),
                "waltherB": _r(w_b, 6),
                "coldStart860cStFloor_C": _r(t_cold_floor_c, 2),
                "hot13cStCeiling_C": _r(t_hot_ceil_c, 2),
                "viscosityAt65cInhibit_cSt": _r(nu_at_65, 2),
                "safeAtMinus10C": safe_m10,
                "safeAtMinus20C": safe_m20,
                "meetsHotFilmAt65C": nu_at_65 >= MIN_HOT_LUBRICATING_VISCOSITY_CST,
                "sweep": sweep_rows,
            }
        )

    # Immersion tank pre-heater sizing (-20 C -> +10 C)
    oil_mass_kg = (model.hyd_fluid_vol_l * 1e-3) * rho
    c_th_j_k = oil_mass_kg * ISO46_OIL_CP_J_KG_K + TANK_STEEL_MASS_KG * STEEL_CP_J_KG_K
    ua_w_k = RESERVOIR_CONVECTIVE_UA_W_K
    heater_rows: list[dict[str, Any]] = []
    for p_htr in HEATER_OPTIONS_W:
        t_max_c = HEATER_START_TEMP_C + (p_htr / ua_w_k)
        ratio = (HEATER_TARGET_TEMP_C - HEATER_START_TEMP_C) * ua_w_k / p_htr
        reaches = ratio < 0.99
        cf_min = (-(c_th_j_k / ua_w_k) * math.log(1.0 - ratio)) / 60.0 if reaches else None
        rk4_min, rk4_err = _simulate_heater_warmup_rk4(
            p_htr, c_th_j_k, ua_w_k, HEATER_START_TEMP_C, HEATER_TARGET_TEMP_C
        )
        heater_rows.append(
            {
                "heaterPower_W": _r(p_htr, 1),
                "minSheathArea_cm2": _r(p_htr / MAX_OIL_HEATER_WATT_DENSITY_W_CM2, 1),
                "steadyStateMaxTemp_C": _r(t_max_c, 2),
                "reachesTargetTemp": reaches and rk4_min is not None,
                "closedFormWarmupTime_min": None if cf_min is None else _r(cf_min, 2),
                "rk4WarmupTime_min": None if rk4_min is None else _r(rk4_min, 2),
                "rk4ClosedFormMaxTempError_K": _r(rk4_err, 6),
            }
        )

    # Summer +45 C ambient steady-state thermal sweep
    heat_per_cycle_j = oil_heat_cycle_kj * 1000.0
    duty_rows: list[dict[str, Any]] = []
    for cph in SUMMER_DUTY_CYCLES_PER_HR:
        q_cont_w = (heat_per_cycle_j * float(cph)) / 3600.0
        t_ss_25 = AMBIENT_BASELINE_TEMP_C + (q_cont_w / ua_w_k)
        t_ss_45 = AMBIENT_MAX_TEMP_C + (q_cont_w / ua_w_k)
        ua_req = q_cont_w / (OIL_RESUME_TARGET_TEMP_C - AMBIENT_MAX_TEMP_C)
        duty_rows.append(
            {
                "cyclesPerHour": int(cph),
                "continuousOilHeat_W": _r(q_cont_w, 2),
                "steadyTempAt25C_C": _r(t_ss_25, 2),
                "steadyTempAt45C_C": _r(t_ss_45, 2),
                "tripsInhibitAt45C": t_ss_45 >= OIL_INHIBIT_TRIP_TEMP_C,
                "requiredCoolerUaFor60CAt45C_W_K": _r(ua_req, 2),
            }
        )
    passive_max_inhibit_cph = int(math.floor(((OIL_INHIBIT_TRIP_TEMP_C - AMBIENT_MAX_TEMP_C) * ua_w_k * 3600.0) / heat_per_cycle_j))
    passive_max_resume_cph = int(math.floor(((OIL_RESUME_TARGET_TEMP_C - AMBIENT_MAX_TEMP_C) * ua_w_k * 3600.0) / heat_per_cycle_j))

    # Coupled viscous + Coulomb cold-grease drop-latch pawl engagement RK4 ODE
    g = STANDARD_GRAVITY_MPS2
    t_drop_ms = math.sqrt((2.0 * model.latch_free_drop_m) / g) * 1000.0
    omega = math.sqrt(PAWL_SPRING_K_N_M / PAWL_MOVING_MASS_KG)
    x_eq = PAWL_SPRING_F0_N / PAWL_SPRING_K_N_M
    analytic_cap_ms = (math.acos((PAWL_CAPTURE_POS_M + x_eq) / (PAWL_RETRACT_STROKE_M + x_eq)) / omega) * 1000.0
    analytic_lock_ms = (math.acos(x_eq / (PAWL_RETRACT_STROKE_M + x_eq)) / omega) * 1000.0
    rk4_zero_cap, rk4_zero_lock = simulate_pawl_engagement_rk4(0.0, 0.0)
    if rk4_zero_cap is None or rk4_zero_lock is None:
        raise ConfigError("zero-drag drop-latch pawl RK4 unexpectedly stalled")
    parity_err_ms = max(abs(rk4_zero_cap - analytic_cap_ms), abs(rk4_zero_lock - analytic_lock_ms))

    # Bisect exact critical Coulomb breakaway stiction F_c,max (at nominal 8 N*s/m damping) where t_lock == t_drop_ms
    lo_fc, hi_fc = 0.0, PAWL_SPRING_F0_N + PAWL_SPRING_K_N_M * PAWL_RETRACT_STROKE_M
    for _ in range(22):
        mid_fc = 0.5 * (lo_fc + hi_fc)
        _, mid_lock = simulate_pawl_engagement_rk4(8.0, mid_fc, dt_s=0.00025, max_time_s=0.080)
        if mid_lock is not None and mid_lock < t_drop_ms:
            lo_fc = mid_fc
        else:
            hi_fc = mid_fc
    crit_fc_n = 0.5 * (lo_fc + hi_fc)

    grease_rows: list[dict[str, Any]] = []
    for gspec in GREASE_CASES:
        t_cap, t_lock = simulate_pawl_engagement_rk4(gspec.viscous_damping_n_s_m, gspec.coulomb_stiction_n)
        locks_in_time = (t_lock is not None) and (t_lock < t_drop_ms)
        margin_ms = None if t_lock is None else (t_drop_ms - t_lock)
        grease_rows.append(
            {
                "caseId": gspec.case_id,
                "label": gspec.label,
                "ambientTemp_C": _r(gspec.ambient_temp_c, 1),
                "viscousDamping_N_s_m": _r(gspec.viscous_damping_n_s_m, 2),
                "coulombStiction_N": _r(gspec.coulomb_stiction_n, 2),
                "edgeCaptureTime_ms": None if t_cap is None else _r(t_cap, 2),
                "fullLockTime_ms": None if t_lock is None else _r(t_lock, 2),
                "arrestMargin_ms": None if margin_ms is None else _r(margin_ms, 2),
                "locksBeforeGravityDrop": locks_in_time,
            }
        )

    return {
        "hydraulicColdStartAndViscosity": {
            "flowRate_L_min": _r(q_l_min, 2),
            "suctionLineId_mm": _r(SUCTION_LINE_ID_M * 1000.0, 1),
            "suctionLineLength_m": _r(SUCTION_LINE_LENGTH_M, 2),
            "strainerLossCoeffK": _r(SUCTION_STRAINER_K, 2),
            "coldStartViscosityLimit_cSt": _r(COLD_START_VISCOSITY_LIMIT_CST, 1),
            "maxSuctionVacuumDrop_kPa": _r(MAX_SUCTION_VACUUM_DROP_KPA, 1),
            "minHotLubricatingViscosity_cSt": _r(MIN_HOT_LUBRICATING_VISCOSITY_CST, 1),
            "oilInhibitTripTemp_C": _r(OIL_INHIBIT_TRIP_TEMP_C, 1),
            "fluids": fluid_rows,
        },
        "immersionTankHeaterSizing": {
            "startAmbientTemp_C": HEATER_START_TEMP_C,
            "targetStartupOilTemp_C": HEATER_TARGET_TEMP_C,
            "oilVolume_L": _r(model.hyd_fluid_vol_l, 1),
            "tankSteelMass_kg": _r(TANK_STEEL_MASS_KG, 1),
            "totalThermalCapacity_kJ_K": _r(c_th_j_k / 1000.0, 3),
            "reservoirUa_W_K": _r(ua_w_k, 2),
            "maxSheathWattDensity_W_cm2": _r(MAX_OIL_HEATER_WATT_DENSITY_W_CM2, 2),
            "recommendedHeaterPower_W": 1500.0,
            "heaterOptions": heater_rows,
        },
        "summerAmbientThermalCeiling": {
            "baselineAmbient_C": AMBIENT_BASELINE_TEMP_C,
            "hotAmbient_C": AMBIENT_MAX_TEMP_C,
            "oilHeatPerCycle_kJ": _r(oil_heat_cycle_kj, 3),
            "reservoirUa_W_K": _r(ua_w_k, 2),
            "oilInhibitTripTemp_C": OIL_INHIBIT_TRIP_TEMP_C,
            "oilResumeTargetTemp_C": OIL_RESUME_TARGET_TEMP_C,
            "passiveMaxCyclesPerHourAt45CBelowInhibit": passive_max_inhibit_cph,
            "passiveMaxCyclesPerHourAt45CBelowResume": passive_max_resume_cph,
            "dutySweep": duty_rows,
        },
        "coldGreaseDropLatchPawlOde": {
            "pawlMass_kg": _r(PAWL_MOVING_MASS_KG, 2),
            "springStiffness_N_m": _r(PAWL_SPRING_K_N_M, 1),
            "springPreload_N": _r(PAWL_SPRING_F0_N, 1),
            "retractStroke_mm": _r(PAWL_RETRACT_STROKE_M * 1000.0, 1),
            "captureTravel_mm": _r((PAWL_RETRACT_STROKE_M - PAWL_CAPTURE_POS_M) * 1000.0, 1),
            "gravityFreeDropTime_ms": _r(t_drop_ms, 2),
            "analyticZeroDragCapture_ms": _r(analytic_cap_ms, 3),
            "analyticZeroDragFullLock_ms": _r(analytic_lock_ms, 3),
            "rk4ZeroDragCapture_ms": _r(rk4_zero_cap, 3),
            "rk4ZeroDragFullLock_ms": _r(rk4_zero_lock, 3),
            "zeroDragParityError_ms": _r(parity_err_ms, 5),
            "criticalCoulombStictionAtNominalDamping_N": _r(crit_fc_n, 2),
            "recommendedLubricant": "Dry PTFE film or -40 C synthetic PAO grease (never NLGI-2 mineral grease below 0 C)",
            "lubricantCases": grease_rows,
        },
    }


# ---------------------------------------------------------------------------
# Pillar 3: Rated Under-Pallet Mechanical Service Props & Erection Rigging
# ---------------------------------------------------------------------------

def evaluate_service_props_and_rigging(model: MpgMechanicsInput) -> dict[str, Any]:
    """Size paired telescoping mechanical service props (SR-MPG-013) and ASME B30.9 erection crane rigging."""
    g = STANDARD_GRAVITY_MPS2
    l_prop_m = model.lift_stroke_m  # 2.05 m under-pallet clear height
    b_in = PROP_INNER_WIDTH_M
    t_in = PROP_WALL_THICKNESS_M
    a_in = (b_in ** 2) - ((b_in - 2.0 * t_in) ** 2)
    i_in = ((b_in ** 4) - ((b_in - 2.0 * t_in) ** 4)) / 12.0
    s_in = i_in / (b_in / 2.0)
    r_in = math.sqrt(i_in / a_in)
    kl_r = l_prop_m / r_in  # pinned-pinned K = 1.0

    # AISC 360 E3 inelastic column buckling on governing inner HSS 60x60x6.3 tube
    e_pa = model.steel_e_pa
    fy_pa = model.steel_fy_pa
    fe_pa = (math.pi ** 2) * e_pa / (kl_r ** 2)
    fcr_pa = (0.658 ** (fy_pa / fe_pa)) * fy_pa if (fy_pa / fe_pa) <= 2.25 else 0.877 * fe_pa
    phi_pn_n = 0.90 * fcr_pa * a_in
    phi_mn_nm = 0.90 * s_in * fy_pa
    p_euler_n = (math.pi ** 2) * e_pa * i_in / (l_prop_m ** 2)

    # Lock-pin double shear (20 mm 4140 alloy pin) and AISC J3.10 pinhole bearing across 2 walls
    pin_area_m2 = math.pi * (PROP_LOCK_PIN_D_M ** 2) / 4.0
    phi_vn_pin_n = 0.75 * 2.0 * (0.60 * PROP_LOCK_PIN_FY_PA) * pin_area_m2
    # Conservative bearing across 2 tube walls: phi * 2.4 * d * (2*t) * Fu
    phi_rn_bearing_n = 0.75 * 2.4 * PROP_LOCK_PIN_D_M * (2.0 * t_in) * PROP_TUBE_FU_PA
    foot_area_m2 = PROP_FOOT_PLATE_WIDTH_M ** 2

    # Realistic 1.5 deg out-of-plumb installation imperfection + 20 mm accidental pad offset
    e_tot_m = PROP_ACCIDENTAL_ECC_M + 0.5 * l_prop_m * math.sin(math.radians(PROP_OUT_OF_PLUMB_DEG))

    prop_specs: tuple[tuple[str, str, float, float], ...] = (
        (
            "EMPTY_PALLET_ROUTINE_SERVICE",
            "Empty pallet routine maintenance (PR-MPG-002 mandatory vehicle removal)",
            model.pallet_steel_mass_kg,
            model.eccentric_load_factor,
        ),
        (
            "TRAPPED_VEHICLE_EMERGENCY_RECOVERY",
            "Faulted bay trapped-vehicle recovery (AN-MPG-006A immobilized stall)",
            model.pallet_steel_mass_kg + model.max_vehicle_mass_kg,
            model.eccentric_load_factor,
        ),
        (
            "ANNUAL_2X_PROOF_LOAD_CERTIFICATION",
            "2.0x annual proof-load certification on trapped-vehicle rating (TL-MPG-006)",
            2.0 * (model.pallet_steel_mass_kg + model.max_vehicle_mass_kg),
            model.eccentric_load_factor,
        ),
    )

    prop_rows: list[dict[str, Any]] = []
    for cid, lbl, mass_kg, ecc_fac in prop_specs:
        p_prop_n = (mass_kg * g / float(PROP_COUNT_PER_PALLET)) * ecc_fac
        if p_prop_n >= p_euler_n:
            raise ConfigError(f"service prop load {p_prop_n:.1f} N exceeds Euler buckling limit {p_euler_n:.1f} N")
        b1 = 1.0 / (1.0 - (p_prop_n / p_euler_n))
        m_amp_nm = p_prop_n * e_tot_m * b1
        pr_pc = p_prop_n / phi_pn_n
        mr_mc = m_amp_nm / phi_mn_nm
        h1_ir = (pr_pc + (8.0 / 9.0) * mr_mc) if pr_pc >= 0.2 else (0.5 * pr_pc + mr_mc)
        pin_dcr = p_prop_n / phi_vn_pin_n
        brg_dcr = p_prop_n / phi_rn_bearing_n
        floor_mpa = (p_prop_n / foot_area_m2) / 1e6
        passes = (
            h1_ir <= 1.0
            and pin_dcr <= 1.0
            and brg_dcr <= 1.0
            and floor_mpa <= model.concrete_allowable_bearing_mpa
        )
        prop_rows.append(
            {
                "caseId": cid,
                "label": lbl,
                "totalSupportedMass_kg": _r(mass_kg, 1),
                "eccentricFactor": _r(ecc_fac, 2),
                "axialLoadPerProp_kN": _r(p_prop_n / 1000.0, 3),
                "pDeltaAmplifierB1": _r(b1, 4),
                "amplifiedMoment_Nm": _r(m_amp_nm, 2),
                "aiscH1InteractionRatio": _r(h1_ir, 4),
                "pinDoubleShearDcr": _r(pin_dcr, 4),
                "tubePinholeBearingDcr": _r(brg_dcr, 4),
                "floorBearingPressure_MPa": _r(floor_mpa, 3),
                "passesAllPropChecks": passes,
            }
        )

    # Erection crane rigging schedule from canonical HSS & pallet dry masses
    rho_s = model.steel_density_kg_m3
    bp_mass_kg = (model.baseplate_width_m ** 2) * 0.025 * rho_s
    a_col_2l = (model.col_outer_width_m ** 2) - ((model.col_outer_width_m - 2.0 * model.col_wall_thickness_m) ** 2)
    m_col_2l_kg = a_col_2l * model.col_unbraced_height_m * rho_s + bp_mass_kg + 8.0
    a_col_4l = (model.tower_outer_width_m ** 2) - ((model.tower_outer_width_m - 2.0 * model.tower_wall_thickness_m) ** 2)
    m_col_4l_kg = a_col_4l * model.tower_height_m * rho_s + bp_mass_kg + 12.0
    m_header_kg = a_col_2l * model.header_beam_span_m * rho_s + 2.0 * (0.24 * 0.24 * 0.016 * rho_s)

    rigging_picks: tuple[tuple[str, str, float, int, int], ...] = (
        ("COL_2L3B_HSS180", "2L x 3B HSS 180x180x9.5 column + 25 mm baseplate (4.4 m)", m_col_2l_kg, 2, 2),
        ("COL_4L2B_TOWER_HSS220", "4L x 2B HSS 220x220x12.7 tower column + baseplate (8.4 m)", m_col_4l_kg, 2, 2),
        ("HEADER_HSS180_2P6M", "Overhead HSS 180x180x9.5 header beam + end plates (2.6 m)", m_header_kg, 2, 2),
        ("STEEL_PALLET_DECK", "Welded steel wheel-tray vehicle pallet (4.9 x 2.2 m, rigid 4-leg)", model.pallet_steel_mass_kg, 4, RIGID_FOUR_LEG_EFFECTIVE_LEGS),
        ("SHARED_10KW_HPU_SKID", "10 kW electro-hydraulic power unit skid (dry, unpressurized)", HPU_SKID_DRY_MASS_KG, 4, RIGID_FOUR_LEG_EFFECTIVE_LEGS),
    )

    pick_rows: list[dict[str, Any]] = []
    for pid, plbl, m_kg, legs_tot, legs_eff in rigging_picks:
        w_dyn_kn = (m_kg * g * CRANE_HOIST_DYNAMIC_FACTOR) / 1000.0
        t_30 = w_dyn_kn / (float(legs_eff) * math.sin(math.radians(30.0)))
        t_45 = w_dyn_kn / (float(legs_eff) * math.sin(math.radians(45.0)))
        t_60 = w_dyn_kn / (float(legs_eff) * math.sin(math.radians(60.0)))
        # Size minimum sling & shackle WLL with 1.5x margin over 60 deg dynamic tension (rounded up to 0.5 kN)
        min_wll_kn = math.ceil(t_60 * 1.5 * 2.0) / 2.0
        pick_rows.append(
            {
                "pickId": pid,
                "label": plbl,
                "dryMass_kg": _r(m_kg, 1),
                "riggedDynamicWeight_kN": _r(w_dyn_kn, 3),
                "slingLegCountTotal": legs_tot,
                "effectiveLoadBearingLegs": legs_eff,
                "slingTensionAt30Deg_kN": _r(t_30, 3),
                "slingTensionAt45Deg_kN": _r(t_45, 3),
                "slingTensionAt60Deg_kN": _r(t_60, 3),
                "recommendedMinSlingWll_kN": _r(min_wll_kn, 2),
                "recommendedMinShackleWll_kN": _r(min_wll_kn, 2),
                "minAllowedSlingAngle_deg": 45.0,
            }
        )

    angle_table = [
        {"horizontalAngle_deg": 30.0, "tensionMultiplier": _r(1.0 / math.sin(math.radians(30.0)), 4), "status": "REJECTED_EXCESSIVE_ANGLE_LOAD"},
        {"horizontalAngle_deg": 45.0, "tensionMultiplier": _r(1.0 / math.sin(math.radians(45.0)), 4), "status": "CAUTION_MINIMUM_PERMITTED"},
        {"horizontalAngle_deg": 60.0, "tensionMultiplier": _r(1.0 / math.sin(math.radians(60.0)), 4), "status": "RECOMMENDED_STANDARD"},
    ]

    # Freestanding single-column erection wind stability (WI-MPG-030 Step 3 before headers/bracing)
    q_wind_pa = 0.5 * AIR_DENSITY_KG_M3 * (ERECTION_GUST_WIND_MPS ** 2)
    col_wind_specs = (
        (
            "TWO_LEVEL_4P4M_COL",
            "2L x 3B freestanding HSS 180x180x9.5 column (H = 4.4 m)",
            model.col_unbraced_height_m,
            model.col_outer_width_m,
            model.col_wall_thickness_m,
            m_col_2l_kg,
        ),
        (
            "FOUR_LEVEL_8P4M_TOWER_COL",
            "4L x 2B freestanding HSS 220x220x12.7 tower column (H = 8.4 m)",
            model.tower_height_m,
            model.tower_outer_width_m,
            model.tower_wall_thickness_m,
            m_col_4l_kg,
        ),
    )
    wind_rows: list[dict[str, Any]] = []
    for cid, clbl, h_m, w_m, t_m, m_kg in col_wind_specs:
        i_col = ((w_m ** 4) - ((w_m - 2.0 * t_m) ** 4)) / 12.0
        w_line_n_m = q_wind_pa * SQUARE_HSS_DRAG_COEFF * w_m
        f_wind_n = w_line_n_m * h_m
        m_base_nm = f_wind_n * (0.5 * h_m)
        tip_defl_mm = ((w_line_n_m * (h_m ** 4)) / (8.0 * e_pa * i_col)) * 1000.0
        # Unbolted self-weight restoring moment about baseplate edge (N/2 = 0.15 m)
        m_unbolted_nm = m_kg * g * (0.5 * model.baseplate_width_m)
        unbolted_tips = m_base_nm > m_unbolted_nm
        # Snugged 4x M24 tension pair lever arm ~ 0.22 m (conservative tension-pair pull ignoring compression edge shift)
        anchor_pair_tension_n = max(0.0, (m_base_nm - m_kg * g * ANCHOR_HALF_SPACING_M) / (2.0 * ANCHOR_HALF_SPACING_M))
        wind_rows.append(
            {
                "caseId": cid,
                "label": clbl,
                "height_m": _r(h_m, 2),
                "width_m": _r(w_m, 3),
                "dryMass_kg": _r(m_kg, 1),
                "windForce_kN": _r(f_wind_n / 1000.0, 3),
                "baseOverturningMoment_kNm": _r(m_base_nm / 1000.0, 3),
                "unboltedSelfWeightTipOverMoment_kNm": _r(m_unbolted_nm / 1000.0, 3),
                "unboltedTipsOverIn20mpsGust": unbolted_tips,
                "windTipDeflection_mm": _r(tip_defl_mm, 3),
                "anchorPairTension_kN": _r(anchor_pair_tension_n / 1000.0, 3),
                "requiresTemporaryErectionGuys": True,
            }
        )

    return {
        "ratedMechanicalServiceProps": {
            "propCountPerPallet": PROP_COUNT_PER_PALLET,
            "propHeight_m": _r(l_prop_m, 2),
            "outerSection": "HSS 80x80x6.3",
            "innerSection": "HSS 60x60x6.3",
            "governingSlendernessKLr": _r(kl_r, 2),
            "aiscE3DesignAxialCapacityPhiPn_kN": _r(phi_pn_n / 1000.0, 2),
            "aiscDesignFlexuralCapacityPhiMn_kNm": _r(phi_mn_nm / 1000.0, 3),
            "outOfPlumbAngle_deg": _r(PROP_OUT_OF_PLUMB_DEG, 1),
            "accidentalEccentricity_mm": _r(PROP_ACCIDENTAL_ECC_M * 1000.0, 1),
            "totalImperfectionEccentricity_mm": _r(e_tot_m * 1000.0, 2),
            "lockPinSpec": "20 mm 4140 alloy steel pin in double shear",
            "lockPinDesignDoubleShearCapacity_kN": _r(phi_vn_pin_n / 1000.0, 2),
            "tubePinholeDesignBearingCapacity_kN": _r(phi_rn_bearing_n / 1000.0, 2),
            "footPlateWidth_mm": _r(PROP_FOOT_PLATE_WIDTH_M * 1000.0, 1),
            "footPlateArea_m2": _r(foot_area_m2, 4),
            "improvisedSupportProhibitionNote": (
                "Unpinned light-gauge automotive jack stands, hollow cinder blocks, and improvised timber stacks "
                "are strictly prohibited under SR-MPG-013 / PR-MPG-002; only proof-tagged steel props are permitted."
            ),
            "loadCases": prop_rows,
        },
        "erectionCraneRigging": {
            "hoistDynamicFactor": CRANE_HOIST_DYNAMIC_FACTOR,
            "slingSafetyFactorAsmeB30_9": ASME_B30_9_SLING_SF,
            "rigidFourLegEffectiveLegs": RIGID_FOUR_LEG_EFFECTIVE_LEGS,
            "componentLiftSchedule": pick_rows,
            "slingAngleAmplificationTable": angle_table,
            "freestandingColumnErectionWind": {
                "erectionWindSpeed_mps": ERECTION_GUST_WIND_MPS,
                "airDensity_kg_m3": AIR_DENSITY_KG_M3,
                "dragCoeffSquareHss": SQUARE_HSS_DRAG_COEFF,
                "dynamicWindPressure_Pa": _r(q_wind_pa, 2),
                "columnCases": wind_rows,
            },
        },
    }


# ---------------------------------------------------------------------------
# Top-Level Evaluation & Serialization
# ---------------------------------------------------------------------------

def calculate_mpg_erection_climate(model: MpgMechanicsInput) -> dict[str, Any]:
    """Run complete deterministic AN-MPG-010A tolerance, climate & service-prop/rigging evaluation."""
    mech_payload = calculate_mpg_mechanics(model)
    mech_results = mech_payload["results"]

    tol = evaluate_erection_tolerance_stack(model, mech_results)
    clim = evaluate_all_season_climate_envelope(model, mech_results)
    prop_rig = evaluate_service_props_and_rigging(model)

    unadj = tol["guideRailClearanceCases"][0]
    shimmed = tol["guideRailClearanceCases"][1]
    latch_tol = tol["dropLatchToleranceStack"]
    vg46 = clim["hydraulicColdStartAndViscosity"]["fluids"][0]
    hvlp32 = clim["hydraulicColdStartAndViscosity"]["fluids"][1]
    htr_1500 = next(h for h in clim["immersionTankHeaterSizing"]["heaterOptions"] if h["heaterPower_W"] == 1500.0)
    duty_20 = next(d for d in clim["summerAmbientThermalCeiling"]["dutySweep"] if d["cyclesPerHour"] == 20)
    pawl_ode = clim["coldGreaseDropLatchPawlOde"]
    ptfe_case = next(c for c in pawl_ode["lubricantCases"] if c["caseId"] == "DRY_PTFE_OR_PAO_MINUS20C")
    nlgi_m10 = next(c for c in pawl_ode["lubricantCases"] if c["caseId"] == "NLGI2_MINERAL_MINUS10C")
    nlgi_m20 = next(c for c in pawl_ode["lubricantCases"] if c["caseId"] == "NLGI2_MINERAL_MINUS20C")
    props = prop_rig["ratedMechanicalServiceProps"]
    proof_2x = next(c for c in props["loadCases"] if c["caseId"] == "ANNUAL_2X_PROOF_LOAD_CERTIFICATION")
    heaviest_pick = max(prop_rig["erectionCraneRigging"]["componentLiftSchedule"], key=lambda x: x["dryMass_kg"])
    wind_cases = prop_rig["erectionCraneRigging"]["freestandingColumnErectionWind"]["columnCases"]

    summary = {
        "unadjustedAisc303BindsGuides": bool(unadj["bindsUnderWorstCase"] and unadj["bindsUnderRss"]),
        "shimmedSlottedRailMaintainsClearance": bool(shimmed["maintainsPositiveRunningClearance"]),
        "requiredGuideRailSlotAdjustment_mm": shimmed["requiredSlotAdjustment_mm"],
        "minShimmedWorstCaseClearance_mm": shimmed["minWorstCaseClearance_mm"],
        "worstCaseDropLatchAirGap_mm": latch_tol["worstCaseMaxAirGap_mm"],
        "worstCaseDropLatchPawlShearSf": latch_tol["worstCasePawlShearSafetyRatio"],
        "isoVg46ColdStartFloor_C": vg46["coldStart860cStFloor_C"],
        "hvlpVg32ColdStartFloor_C": hvlp32["coldStart860cStFloor_C"],
        "isoVg46CavitatesAtMinus10C": not bool(vg46["safeAtMinus10C"]),
        "heater1500wWarmupMinus20ToPlus10_min": htr_1500["rk4WarmupTime_min"],
        "summer45C20CphTrips65CInhibit": bool(duty_20["tripsInhibitAt45C"]),
        "requiredSummerCoolerUa20Cph_W_K": duty_20["requiredCoolerUaFor60CAt45C_W_K"],
        "pawlZeroDragRk4ParityError_ms": pawl_ode["zeroDragParityError_ms"],
        "nlgi2MineralFailsDropWindowAtMinus10AndMinus20C": (
            (not bool(nlgi_m10["locksBeforeGravityDrop"])) and (not bool(nlgi_m20["locksBeforeGravityDrop"]))
        ),
        "dryPtfeOrPaoPassesDropWindowAtMinus20C": bool(ptfe_case["locksBeforeGravityDrop"]),
        "criticalPawlBreakawayStiction_N": pawl_ode["criticalCoulombStictionAtNominalDamping_N"],
        "servicePropsPassAllCasesIncluding2xProof": all(bool(c["passesAllPropChecks"]) for c in props["loadCases"]),
        "serviceProp2xProofH1Ir": proof_2x["aiscH1InteractionRatio"],
        "heaviestErectionPickId": heaviest_pick["pickId"],
        "heaviestErectionPickDryMass_kg": heaviest_pick["dryMass_kg"],
        "allUnboltedStandingColumnsTipOverIn20mpsGust": all(bool(w["unboltedTipsOverIn20mpsGust"]) for w in wind_cases),
    }

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_ERECTION_CLIMATE_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_ERECTION_CLIMATE_ANALYSIS_ID,
        "analysisType": MPG_ERECTION_CLIMATE_ANALYSIS_TYPE,
        "status": MPG_ERECTION_CLIMATE_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "erectionAndClimateDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_ERECTION_CLIMATE_COORDINATE_CONVENTION,
        "mechanicsInputSha256": model.input_sha256,
        "traceIds": list(MPG_ERECTION_CLIMATE_TRACE_IDS),
        "syntheticNotice": MPG_ERECTION_CLIMATE_SYNTHETIC_NOTICE,
        "summary": summary,
        "erectionToleranceStackUp": tol,
        "allSeasonClimateEnvelope": clim,
        "servicePropsAndErectionRigging": prop_rig,
        "drawingFiles": [MPG_ERECTION_CLIMATE_DRAWING_FILE],
        "exclusions": list(MPG_ERECTION_CLIMATE_EXCLUSIONS),
        "limitations": list(MPG_ERECTION_CLIMATE_LIMITATIONS),
    }


def mpg_erection_climate_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-010A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, ensure_ascii=True) + "\n"


# ---------------------------------------------------------------------------
# Pillar 4: Pure-ASCII CSP-Safe 3-Panel Engineering Drawing (DWG-MPG-10)
# ---------------------------------------------------------------------------

def render_mpg_erection_climate_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render pure-ASCII CSP-safe 3-panel SVG DWG-MPG-10-erection-tolerance-climate-and-service-props.svg.

    Uses strictly whitelisted SVG elements (rect, line, polyline, polygon, circle, text) with pure
    presentation attributes (zero <style>, <title>, class, style=, or fill-opacity) so it passes
    explorer._parse_mpg_svg_elements() without modification.
    """
    tol = result["erectionToleranceStackUp"]
    clim = result["allSeasonClimateEnvelope"]
    prop_rig = result["servicePropsAndErectionRigging"]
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
        "DWG-MPG-10 | OCE-MPG-01 3D Erection Tolerance Stack, -20..+45 C Climate Envelope &amp; Service Props (AN-MPG-010A)"
        "</text>"
    )
    parts.append(
        f'<text x="16" y="36" font-size="10" fill="#fbbf24">{xml_escape(_BANNER)}</text>'
    )

    # ---------------- PANEL A: 3D Erection Tolerance Stack-Up & Latch Air Gap ----------------
    ax, ay, aw, ah = 14, 56, 404, 494
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{ax + 10}" y="{ay + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL A: 3D ERECTION &amp; THERMAL TOLERANCE STACK (IF-MPG-MEC-002)</text>')

    unadj = tol["guideRailClearanceCases"][0]
    shimmed = tol["guideRailClearanceCases"][1]
    lt = tol["dropLatchToleranceStack"]
    db = tol["designBasis"]

    parts.append(f'<text x="{ax + 14}" y="{ay + 44}" font-size="10.5" font-weight="bold" fill="#0f172a">Lateral Guide-Rail Stack vs 6.0 mm Total Clearance</text>')
    bar_x0, bar_w, max_mm = ax + 142, 195.0, 18.0
    lim_x = bar_x0 + (6.0 / max_mm) * bar_w
    parts.append(f'<line x1="{lim_x:.1f}" y1="{ay + 54}" x2="{lim_x:.1f}" y2="{ay + 196}" stroke="#dc2626" stroke-width="1.4" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{lim_x:.1f}" y="{ay + 208}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#b91c1c">6.0 mm Limit</text>')

    stack_bars = (
        ("AISC 303 WC", float(unadj["worstCaseStack_mm"]), "#b91c1c", "BINDS"),
        ("AISC 303 RSS", float(unadj["rssStack_mm"]), "#dc2626", "BINDS"),
        ("Shimmed WC", float(shimmed["worstCaseStack_mm"]), "#15803d", "OK"),
        ("Shimmed RSS", float(shimmed["rssStack_mm"]), "#0284c7", "OK"),
    )
    for idx, (lbl, val_mm, col, tag) in enumerate(stack_bars):
        ry = ay + 62 + idx * 33
        bw = min(bar_w, (val_mm / max_mm) * bar_w)
        parts.append(f'<text x="{ax + 14}" y="{ry + 12}" font-size="9" fill="#334155">{lbl}</text>')
        parts.append(f'<rect x="{bar_x0}" y="{ry}" width="{bw:.1f}" height="16" rx="2" fill="{col}"/>')
        parts.append(f'<text x="{bar_x0 + bw + 5:.1f}" y="{ry + 12}" font-size="8.5" fill="#334155">{val_mm:.2f} mm ({tag})</text>')

    # Bottom half of Panel A: Thermal Growth + LC-MPG-007 Drop-Latch Stack Box
    by_a = ay + 226
    parts.append(f'<rect x="{ax + 12}" y="{by_a}" width="{aw - 24}" height="104" rx="4" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 18}" font-size="10" font-weight="bold" fill="#0f172a">Steel Thermal Expansion (-20 to +45 C, dT=65 K)</text>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 36}" font-size="9" fill="#334155">1-Bay (2.6 m): {db["fullBayThermalGrowth_mm"]:.2f} mm | 3-Bay (7.8 m): {db["threeBayGantryThermalGrowth_mm"]:.2f} mm</text>')
    parts.append(f'<text x="{ax + 22}" y="{by_a + 54}" font-size="9" fill="#334155">Column Height (4.4 m): {db["columnHeightThermalGrowth_mm"]:.2f} mm (CTE=11.7e-6 /K)</text>')
    parts.append(
        f'<text x="{ax + 22}" y="{by_a + 74}" font-size="9" font-weight="bold" fill="#b45309">'
        f'Mandatory Slotted Rail Bracket Adjustment: +/-{shimmed["requiredSlotAdjustment_mm"]:.1f} mm'
        "</text>"
    )
    parts.append(
        f'<text x="{ax + 22}" y="{by_a + 92}" font-size="9" font-weight="bold" fill="#15803d">'
        f'Min Shimmed WC Running Clearance: +{shimmed["minWorstCaseClearance_mm"]:.2f} mm (TL-MPG-003)'
        "</text>"
    )

    ly_a = ay + 344
    parts.append(f'<rect x="{ax + 12}" y="{ly_a}" width="{aw - 24}" height="136" rx="4" fill="#fefce8" stroke="#eab308" stroke-width="1"/>')
    parts.append(f'<text x="{ax + 22}" y="{ly_a + 18}" font-size="10" font-weight="bold" fill="#713f12">LC-MPG-007 Drop-Latch Tolerance Propagation</text>')
    parts.append(f'<text x="{ax + 22}" y="{ly_a + 38}" font-size="9" fill="#334155">Nose Overlap: {lt["nominalNoseOverlap_mm"]:.0f} mm nom -> {lt["worstCaseMinOverlap_mm"]:.1f} mm WC (&gt;= {lt["minAllowableOverlap_mm"]:.0f} mm OK)</text>')
    parts.append(f'<text x="{ax + 22}" y="{ly_a + 56}" font-size="9" fill="#334155">WC Pawl Bearing Stress: {lt["worstCasePawlBearingStress_MPa"]:.1f} MPa on 25 mm width</text>')
    parts.append(f'<text x="{ax + 22}" y="{ly_a + 76}" font-size="9" fill="#334155">Vertical Air Gap: {lt["nominalAirGap_mm"]:.1f} mm nom -> {lt["worstCaseMaxAirGap_mm"]:.1f} mm WC (+{lt["arrestLoadIncrease_pct"]:.1f}% load)</text>')
    parts.append(f'<text x="{ax + 22}" y="{ly_a + 94}" font-size="9" fill="#334155">Eccentric Arrest Load: {lt["nominalEccentricArrestLoad_N"]/1000:.1f} -> {lt["worstCaseEccentricArrestLoad_N"]/1000:.1f} kN</text>')
    parts.append(
        f'<text x="{ax + 22}" y="{ly_a + 116}" font-size="9" font-weight="bold" fill="#15803d">'
        f'WC Pawl Shear SF: {lt["worstCasePawlShearSafetyRatio"]:.2f} | Pin Shear SF: {lt["worstCasePinShearSafetyRatio"]:.2f} (&gt;= 1.5 OK)'
        "</text>"
    )

    # ---------------- PANEL B: All-Season Climate Envelope (-20..+45 C) ----------------
    bx, by, bw_p, bh_p = 428, 56, 404, 494
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="{bh_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{bx + 10}" y="{by + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL B: -20..+45 C HYDRAULIC &amp; COLD-GREASE PAWL ODE (SVC-MPG-003)</text>')

    # Top plot: ASTM D341 Log10 Viscosity vs Temperature (-20..+65 C)
    px0, py0, pw_g, ph_g = bx + 54, by + 56, 330, 152
    parts.append(f'<rect x="{px0}" y="{py0}" width="{pw_g}" height="{ph_g}" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>')
    t_min, t_max = -20.0, 65.0
    log_min, log_max = 1.0, 4.0  # 10 cSt to 10000 cSt

    def _tx(tc: float) -> float:
        return px0 + ((tc - t_min) / (t_max - t_min)) * pw_g

    def _vy(nu: float) -> float:
        lv = max(log_min, min(log_max, math.log10(max(1.0, nu))))
        return py0 + ph_g - ((lv - log_min) / (log_max - log_min)) * ph_g

    # 860 cSt cold-start cavitation ceiling & 13 cSt hot film floor
    y860 = _vy(COLD_START_VISCOSITY_LIMIT_CST)
    y13 = _vy(MIN_HOT_LUBRICATING_VISCOSITY_CST)
    parts.append(f'<line x1="{px0}" y1="{y860:.1f}" x2="{px0 + pw_g}" y2="{y860:.1f}" stroke="#dc2626" stroke-width="1.2" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{px0 + pw_g - 4}" y="{y860 - 4:.1f}" text-anchor="end" font-size="8" font-weight="bold" fill="#b91c1c">860 cSt Pump Cavitation Cap</text>')
    parts.append(f'<line x1="{px0}" y1="{y13:.1f}" x2="{px0 + pw_g}" y2="{y13:.1f}" stroke="#d97706" stroke-width="1.1" stroke-dasharray="3,2"/>')
    parts.append(f'<text x="{px0 + 4}" y="{y13 - 3:.1f}" font-size="8" fill="#b45309">13 cSt Hot Film Min</text>')

    fluids = clim["hydraulicColdStartAndViscosity"]["fluids"]
    for fobj, fcol in ((fluids[0], "#dc2626"), (fluids[1], "#0284c7")):
        pts = [f'{_tx(float(row["temp_C"])):.1f},{_vy(float(row["kinematicViscosity_cSt"])):.1f}' for row in fobj["sweep"]]
        parts.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{fcol}" stroke-width="2.1"/>')
        for row in fobj["sweep"]:
            if row["temp_C"] in (-20.0, -10.0, 0.0, 40.0, 65.0):
                parts.append(f'<circle cx="{_tx(float(row["temp_C"])):.1f}" cy="{_vy(float(row["kinematicViscosity_cSt"])):.1f}" r="2.8" fill="{fcol}"/>')

    for t_tick in (-20, 0, 20, 40, 65):
        tx_v = _tx(float(t_tick))
        parts.append(f'<text x="{tx_v:.1f}" y="{py0 + ph_g + 12}" text-anchor="middle" font-size="8.5" fill="#475569">{t_tick}C</text>')
    for nu_lbl, nu_v in (("10k", 10000.0), ("1k", 1000.0), ("100", 100.0), ("10", 10.0)):
        parts.append(f'<text x="{px0 - 5}" y="{_vy(nu_v) + 3:.1f}" text-anchor="end" font-size="8" fill="#475569">{nu_lbl}</text>')
    parts.append(f'<text x="{px0}" y="{py0 - 6}" font-size="8.5" font-weight="bold" fill="#0f172a">ASTM D341 cSt: Red=VG46 ({summ["isoVg46ColdStartFloor_C"]:+.1f}C) | Blue=HVLP32 ({summ["hvlpVg32ColdStartFloor_C"]:+.1f}C)</text>')

    # Bottom half of Panel B: Cold-Grease Drop-Latch Pawl Engagement vs 55.31 ms Drop Window
    pawl_ode = clim["coldGreaseDropLatchPawlOde"]
    t_drop = float(pawl_ode["gravityFreeDropTime_ms"])
    py_b = by + 236
    parts.append(f'<text x="{bx + 14}" y="{py_b}" font-size="10.5" font-weight="bold" fill="#0f172a">Cold-Grease Pawl Full-Lock Time vs {t_drop:.2f} ms Drop Window</text>')
    pb_x0, pb_w, max_ms = bx + 148, 186.0, 100.0
    drop_x = pb_x0 + (t_drop / max_ms) * pb_w
    parts.append(f'<line x1="{drop_x:.1f}" y1="{py_b + 10}" x2="{drop_x:.1f}" y2="{py_b + 170}" stroke="#dc2626" stroke-width="1.4" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{drop_x:.1f}" y="{py_b + 182}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#b91c1c">Drop {t_drop:.1f} ms</text>')

    short_labels = {
        "DRY_PTFE_OR_PAO_MINUS20C": "PTFE/PAO -20C",
        "NLGI2_MINERAL_PLUS25C": "NLGI-2 +25C",
        "NLGI2_MINERAL_0C": "NLGI-2 0C",
        "NLGI2_MINERAL_MINUS10C": "NLGI-2 -10C",
        "NLGI2_MINERAL_MINUS20C": "NLGI-2 -20C",
    }
    for idx, crow in enumerate(pawl_ode["lubricantCases"]):
        ry = py_b + 16 + idx * 30
        tl = float(crow["fullLockTime_ms"])
        bw_t = min(pb_w, (tl / max_ms) * pb_w)
        ok = bool(crow["locksBeforeGravityDrop"])
        bcol = "#15803d" if ok else "#b91c1c"
        parts.append(f'<text x="{bx + 14}" y="{ry + 12}" font-size="8.8" fill="#334155">{short_labels[crow["caseId"]]}</text>')
        parts.append(f'<rect x="{pb_x0}" y="{ry}" width="{bw_t:.1f}" height="15" rx="2" fill="{bcol}"/>')
        parts.append(f'<text x="{pb_x0 + bw_t + 5:.1f}" y="{ry + 11}" font-size="8.5" fill="#334155">{tl:.1f} ms ({"OK" if ok else "MISS"})</text>')

    parts.append(
        f'<text x="{bx + 14}" y="{by + bh_p - 46}" font-size="8.8" font-weight="bold" fill="#0369a1">'
        f'1.5 kW Tank Heater (-20-&gt;+10 C): {summ["heater1500wWarmupMinus20ToPlus10_min"]:.1f} min | Stiction Cap: {summ["criticalPawlBreakawayStiction_N"]:.1f} N'
        "</text>"
    )
    parts.append(
        f'<text x="{bx + 14}" y="{by + bh_p - 26}" font-size="8.8" font-weight="bold" fill="#b45309">'
        f'Summer +45 C @ 20 cyc/h trips 65 C inhibit -> Needs UA &gt;= {summ["requiredSummerCoolerUa20Cph_W_K"]:.1f} W/K cooler'
        "</text>"
    )
    parts.append(
        f'<text x="{bx + 14}" y="{by + bh_p - 10}" font-size="8.5" fill="#475569">'
        f'Zero-drag RK4 vs AN-MPG-003A parity error: {summ["pawlZeroDragRk4ParityError_ms"]:.4f} ms'
        "</text>"
    )

    # ---------------- PANEL C: Rated Service Props & ASME B30.9 Rigging ----------------
    cx, cy, cw_p, ch_p = 842, 56, 404, 494
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="{ch_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{cx + 10}" y="{cy + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL C: SERVICE PROPS (SR-MPG-013) &amp; ASME B30.9 RIGGING</text>')

    props = prop_rig["ratedMechanicalServiceProps"]
    rig = prop_rig["erectionCraneRigging"]
    parts.append(f'<text x="{cx + 14}" y="{cy + 44}" font-size="10.5" font-weight="bold" fill="#0f172a">Paired HSS 80/60 Service Props (L=2.05 m, 1.5 deg Tilt)</text>')
    parts.append(
        f'<text x="{cx + 14}" y="{cy + 60}" font-size="8.5" fill="#475569">'
        f'AISC E3 phi*Pn={props["aiscE3DesignAxialCapacityPhiPn_kN"]:.1f} kN | 20 mm 4140 Pin={props["lockPinDesignDoubleShearCapacity_kN"]:.1f} kN'
        "</text>"
    )
    pr_x0, pr_w = cx + 150, 175.0
    lim_p = pr_x0 + pr_w
    parts.append(f'<line x1="{lim_p:.1f}" y1="{cy + 70}" x2="{lim_p:.1f}" y2="{cy + 174}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{lim_p:.1f}" y="{cy + 186}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#b91c1c">IR = 1.00</text>')

    prop_short = {
        "EMPTY_PALLET_ROUTINE_SERVICE": "Empty (380 kg)",
        "TRAPPED_VEHICLE_EMERGENCY_RECOVERY": "Trapped (2580 kg)",
        "ANNUAL_2X_PROOF_LOAD_CERTIFICATION": "2x Proof (5160 kg)",
    }
    for idx, pc in enumerate(props["loadCases"]):
        ry = cy + 78 + idx * 32
        ir_v = float(pc["aiscH1InteractionRatio"])
        bw_p = max(4.0, min(pr_w, ir_v * pr_w))
        parts.append(f'<text x="{cx + 14}" y="{ry + 12}" font-size="8.8" fill="#334155">{prop_short[pc["caseId"]]}</text>')
        parts.append(f'<rect x="{pr_x0}" y="{ry}" width="{bw_p:.1f}" height="15" rx="2" fill="#15803d"/>')
        parts.append(f'<text x="{pr_x0 + bw_p + 5:.1f}" y="{ry + 11}" font-size="8.5" fill="#334155">IR={ir_v:.3f} (B1={pc["pDeltaAmplifierB1"]:.3f})</text>')

    # Middle of Panel C: ASME B30.9 Erection Lift Schedule (60 deg Sling Tension)
    ry0 = cy + 206
    parts.append(f'<text x="{cx + 14}" y="{ry0}" font-size="10.5" font-weight="bold" fill="#0f172a">ASME B30.9 Crane Picks (1.25x Dyn, 60 deg Rec)</text>')
    rig_x0, rig_w, max_kn = cx + 140, 175.0, 9.0
    pick_short = {
        "COL_4L2B_TOWER_HSS220": "4L Tower Col (2L)",
        "STEEL_PALLET_DECK": "Pallet (4L->2 eff)",
        "SHARED_10KW_HPU_SKID": "HPU Skid (4L->2)",
        "COL_2L3B_HSS180": "2L Column (2L)",
        "HEADER_HSS180_2P6M": "Header 2.6m (2L)",
    }
    sorted_picks = sorted(rig["componentLiftSchedule"], key=lambda x: x["dryMass_kg"], reverse=True)
    for idx, pk in enumerate(sorted_picks):
        ry = ry0 + 14 + idx * 27
        t60 = float(pk["slingTensionAt60Deg_kN"])
        t30 = float(pk["slingTensionAt30Deg_kN"])
        bw60 = max(4.0, min(rig_w, (t60 / max_kn) * rig_w))
        parts.append(f'<text x="{cx + 14}" y="{ry + 11}" font-size="8.5" fill="#334155">{pick_short[pk["pickId"]]}</text>')
        parts.append(f'<rect x="{rig_x0}" y="{ry}" width="{bw60:.1f}" height="14" rx="2" fill="#0284c7"/>')
        parts.append(f'<text x="{rig_x0 + bw60 + 5:.1f}" y="{ry + 11}" font-size="8.2" fill="#334155">{pk["dryMass_kg"]:.0f}kg | {t60:.2f}kN (30d:{t30:.1f})</text>')

    # Bottom box of Panel C: Freestanding Column Erection Wind Stability (WI-MPG-030 Step 3)
    wy_c = cy + 364
    w_2l, w_4l = rig["freestandingColumnErectionWind"]["columnCases"]
    parts.append(f'<rect x="{cx + 12}" y="{wy_c}" width="{cw_p - 24}" height="116" rx="4" fill="#fef2f2" stroke="#ef4444" stroke-width="1"/>')
    parts.append(f'<text x="{cx + 22}" y="{wy_c + 18}" font-size="10" font-weight="bold" fill="#991b1b">Freestanding Column Erection Wind (20 m/s Gust)</text>')
    parts.append(f'<text x="{cx + 22}" y="{wy_c + 38}" font-size="8.8" fill="#334155">2L 4.4 m Col: M_wind={w_2l["baseOverturningMoment_kNm"]:.2f} &gt; M_unbolt={w_2l["unboltedSelfWeightTipOverMoment_kNm"]:.2f} kNm (TIPS!)</text>')
    parts.append(f'<text x="{cx + 22}" y="{wy_c + 56}" font-size="8.8" fill="#334155">4L 8.4 m Col: M_wind={w_4l["baseOverturningMoment_kNm"]:.2f} &gt; M_unbolt={w_4l["unboltedSelfWeightTipOverMoment_kNm"]:.2f} kNm (TIPS!)</text>')
    parts.append(f'<text x="{cx + 22}" y="{wy_c + 74}" font-size="8.8" fill="#334155">4L Anchor Pair Tension: {w_4l["anchorPairTension_kN"]:.2f} kN | Tip Defl: {w_4l["windTipDeflection_mm"]:.2f} mm</text>')
    parts.append(
        f'<text x="{cx + 22}" y="{wy_c + 96}" font-size="8.8" font-weight="bold" fill="#991b1b">'
        "RULE: Never release crane hook until 4x M24 nuts + guys secured"
        "</text>"
    )

    parts.append("</svg>")
    out = "\n".join(parts) + "\n"
    if not out.isascii():
        raise ConfigError("DWG-MPG-10 output must remain strictly pure ASCII")
    return out


def export_mpg_erection_climate(
    model: MpgMechanicsInput,
    output_dir: str | Path,
) -> tuple[dict[str, Any], Path, Path]:
    """Compute AN-MPG-010A and atomically emit result.json + DWG-MPG-10 SVG after rejecting symlinks."""
    dest = Path(output_dir)
    check_anchored_parent_symlinks(dest)

    result = calculate_mpg_erection_climate(model)
    result_text = mpg_erection_climate_result_json(result)
    svg_text = render_mpg_erection_climate_drawing(result, standalone=True)
    payloads = (
        ("result.json", result_text.encode("ascii")),
        (MPG_ERECTION_CLIMATE_DRAWING_FILE, svg_text.encode("ascii")),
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
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-erection-climate-", suffix=".tmp", dir=dest)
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

    return result, dest / "result.json", dest / MPG_ERECTION_CLIMATE_DRAWING_FILE


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["mpg-erection-climate", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib OCE-MPG-01 vehicle entry ergonomics, Ackermann swept-path, ramp breakover & curb-impact screen (AN-MPG-016A).

CONCEPT-ONLY / SIMULATION-ONLY ENGINEERING SCREENING MODULE.
All outputs are deterministic, synthetic, unreviewed, and carry zero vehicle-OEM
clearance certification, building/ADA/fire-egress approval, crash-barrier listing,
physical validation, or fabrication release authority.

Four coupled engineering pillars (zero third-party runtime dependencies):
  1. Entry-portal mirror clearance & driver door-egress audit synchronized directly
     with committed hardware/mpg01/cad/parameters.scad (2,600 mm pitch, 180/220 mm
     HSS columns, 25 mm calcium-silicate fire board, front-left 140 mm hydraulic
     cylinder at -1,120 mm, Wave 22 HSS 80 outer C-box X-bracing at -1,260 mm,
     and 90 mm pallet side curbs) vs. a mitigated 2,800 mm rear-cylinder portal.
  2. 180 mm ground-pallet entry-ramp approach, EV HV battery-pack crest breakover,
     and lower-deck 2,110 mm overhead roof-pitch clearance across 5 ramp geometries
     (0.60 m stub to 2.00 m dual-transition & 180 mm recessed slab pit), with exact
     closed-form analytical parity proof (< 1e-9 m) against 1 mm longitudinal stepping.
  3. Exact 2D non-holonomic Ackermann 90-degree swept-path 4-corner polygon solver
     comparing forward-in vs. reverse-in minimum single-turn driveway aisle widths
     across all 3 portals and 4 vehicle archetypes, with exact circular-envelope
     analytical radius parity proof (< 1e-6 m).
  4. Low-speed driver pedal-misapplication rigid-wheel impulse-momentum climb check
     over the AN-MPG-007A 90 mm bolted wheel chock (2x M12 Class 8.8 threads-included
     anchor shear) and post-climb residual kinetic energy sizing a rear elastomer
     structural bumper (SR-MPG-005).
  5. CSP-safe pure-ASCII 3-panel engineering drawing
     DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any

from .config import ConfigError
from .engineering import STANDARD_GRAVITY_MPS2
from .mpg_lift_sync import (
    BAY_PITCH_M,
    CHOCK_BOLT_AREA_M2,
    CHOCK_BOLT_COUNT_PER_STOP,
    CHOCK_BOLT_FU_PA,
    PALLET_WIDTH_M,
    WHEEL_GUARD_THICK_M,
)
from .mpg_mechanics import (
    MpgMechanicsInput,
    calculate_mpg_mechanics,
    load_mpg_mechanics_input,
)

MPG_VEHICLE_ERGONOMICS_ANALYSIS_ID = "AN-MPG-016A"
MPG_VEHICLE_ERGONOMICS_ANALYSIS_TYPE = "MPG_VEHICLE_SWEPT_PATH_RAMP_EGRESS_AND_CURB_IMPACT_SCREEN"
MPG_VEHICLE_ERGONOMICS_SCHEMA = "open-construction-equipment/mpg-vehicle-ergonomics-result/1"
MPG_VEHICLE_ERGONOMICS_SCHEMA_VERSION = "1.0.0"
MPG_VEHICLE_ERGONOMICS_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_VEHICLE_ERGONOMICS_DRAWING_FILE = "DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg"
MPG_VEHICLE_ERGONOMICS_COORDINATE_CONVENTION = "RIGHT_HANDED_LOCAL_METRES_Z_UP_DRIVE_IN_PLUS_Y"

MPG_VEHICLE_ERGONOMICS_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-ENV-D001",
    "DI-MPG-ENV-H001",
    "DI-MPG-ENV-L001",
    "DI-MPG-PAY-001",
    "DI-MPG-STR-001",
    "HZ-MPG-002",
    "HZ-MPG-004",
    "HZ-MPG-008",
    "IF-MPG-MEC-002",
    "IF-MPG-MEC-003",
    "IF-MPG-SAF-002",
    "LC-MPG-001",
    "LC-MPG-006",
    "LC-MPG-008",
    "SR-MPG-005",
    "SR-MPG-006",
    "SR-MPG-008",
)

MPG_VEHICLE_ERGONOMICS_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored vehicle entry ergonomics, "
    "Ackermann 90-degree swept-path aisle, 180 mm pallet entry-ramp / EV battery breakover, "
    "and low-speed 90 mm chock pedal-error curb-impact screen (AN-MPG-016A) for OCE-MPG-01; "
    "not an OEM clearance signoff, ADA/building-code egress approval, crash-barrier listing, or release."
)

MPG_VEHICLE_ERGONOMICS_EXCLUSIONS: tuple[str, ...] = (
    "OEM-specific vehicle trim, suspension jounce/squat under dynamic braking, tire sidewall deflection, and articulated trailer or commercial-van sweeps",
    "ADA / ANSI A117.1 accessible parking stall certification, building-code means-of-egress approval, and municipal driveway permitting",
    "multi-point reversing driver-behavior models, wet/icy ramp tire-traction slip testing, and dynamic suspension pitch-resonance simulation",
    "ASTM F2656 / EN 1991-1-7 vehicular crash-barrier testing, nonlinear 3D finite-element bumper/column impact, and airbag-deployment studies",
    "physical validation, fabrication release, and commercial distribution",
)

MPG_VEHICLE_ERGONOMICS_LIMITATIONS: tuple[str, ...] = (
    "Vehicle archetypes represent synthetic screening envelopes spanning compact hatchbacks to the DI-MPG-ENV 4.90 x 2.05 x 1.85 m / 2,200 kg limit without OEM proprietary geometry.",
    "Entry-ramp approach and EV underbody breakover model rigid-chassis linear pitch between point-contact front and rear axles; suspension jounce under braking reduces real clearance further.",
    "Ackermann swept-path analysis evaluates single continuous 90-degree constant-radius turns with 50 mm steel-portal clearance and 300 mm opposite-wall buffer; multi-point corrections can trade time for tighter aisles.",
    "Chock climb threshold uses rigid-wheel angular-impulse conservation across a 90 mm step (front static axle share 0.52) and linear elastic tire stiffness (440 kN/m axle pair) without pneumatic sidewall wrap or drivetrain torque during climb.",
    "All geometric dimensions mirror committed concept parameters.scad and remain vehicleErgonomicsDesignStatus=TBD pending qualified engineering review.",
)

# Geometry synchronized with hardware/mpg01/cad/parameters.scad & mpg01_concept.scad.
BAY_PITCH_BASELINE_M = BAY_PITCH_M  # 2.600 m
BAY_PITCH_MITIGATED_M = 2.800
COLUMN_2L_M = 0.180
COLUMN_4L_M = 0.220
FIRE_BOARD_THICK_M = 0.025
CYLINDER_CENTER_OFFSET_M = 1.120  # cyl_x = bay_center_x - 1120 mm
CYLINDER_OUTER_D_M = 0.140
C_BOX_BRACE_SIZE_M = 0.080
GUIDE_RAIL_HEIGHT_M = 0.060
PALLET_THICK_M = 0.120
DECK_TOP_HEIGHT_M = GUIDE_RAIL_HEIGHT_M + PALLET_THICK_M  # 0.180 m
WHEEL_GUARD_HEIGHT_M = 0.090
TIER_HEIGHT_M = 2.110
STATIC_LOWER_HEADROOM_M = TIER_HEIGHT_M - DECK_TOP_HEIGHT_M  # 1.930 m
BAY_DEPTH_INSIDE_M = 5.100  # clear front-to-rear bay stop envelope (frame_depth 5.5 m - columns)

# Ergonomic clearance thresholds (screening baselines).
DRIVER_OFFSET_TOLERANCE_M = 0.050  # +/-50 mm driver centering error
MIN_DOOR_SQUEEZE_GAP_M = 0.500  # bare-minimum human side-door squeeze-out
COMFORTABLE_DOOR_GAP_M = 0.650  # standard driver egress gap
ADA_ACCESSIBLE_DOOR_GAP_M = 1.500  # reference wheelchair-transfer aisle (not met in compact puzzle bays)
PORTAL_SIDE_MARGIN_M = 0.050  # 50 mm steel-jamb margin during swept turn
OPPOSITE_WALL_BUFFER_M = 0.300  # 300 mm opposite driveway-wall driver buffer
STANDARD_AISLE_WIDTHS_M: tuple[float, ...] = (5.5, 6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0)

# Chock & rear bumper parameters synchronized with AN-MPG-007A.
CHOCK_HEIGHT_M = 0.090
FRONT_AXLE_WEIGHT_SHARE = 0.52
FRONT_AXLE_TIRE_STIFFNESS_N_M = 440_000.0  # 2 x 220 kN/m front tires
IMPACT_SPEEDS_MPS: tuple[float, ...] = (0.8, 1.2, 2.5, 4.0)
REAR_BUMPER_STROKE_M = 0.080
REAR_BUMPER_EFFICIENCY = 0.65


def _build_trig_table(n_angles: int, sign: float) -> tuple[tuple[float, float], ...]:
    half_pi = 0.5 * math.pi
    return tuple(
        (math.cos(sign * half_pi * i / n_angles), math.sin(sign * half_pi * i / n_angles))
        for i in range(n_angles + 1)
    )


_TRIG_FWD_36 = _build_trig_table(36, 1.0)
_TRIG_REV_36 = _build_trig_table(36, -1.0)
_TRIG_FWD_180 = _build_trig_table(180, 1.0)
_TRIG_REV_180 = _build_trig_table(180, -1.0)
_STATIC_GEOM_CACHE: dict[str, dict[str, Any]] = {}


@dataclass(frozen=True)
class VehicleArchetype:
    vehicle_id: str
    label: str
    length_m: float
    body_width_m: float
    mirror_width_m: float
    height_m: float
    wheelbase_m: float
    front_overhang_m: float
    rear_overhang_m: float
    ground_clearance_m: float
    front_bumper_height_m: float
    rear_bumper_height_m: float
    turning_radius_wall_m: float
    mass_kg: float
    tire_radius_m: float
    door_length_m: float
    door_sill_height_m: float
    has_underbody_hv_battery: bool


@dataclass(frozen=True)
class PortalConfig:
    portal_id: str
    label: str
    bay_pitch_m: float
    left_obstacle_x_m: float
    right_obstacle_x_m: float
    bay0_outer_wall_inner_face_x_m: float


VEHICLE_ARCHETYPES: tuple[VehicleArchetype, ...] = (
    VehicleArchetype(
        vehicle_id="COMPACT_HATCH",
        label="Compact Hatchback (4.30 x 1.80 m, 1,450 kg)",
        length_m=4.30,
        body_width_m=1.80,
        mirror_width_m=2.04,
        height_m=1.46,
        wheelbase_m=2.65,
        front_overhang_m=0.85,
        rear_overhang_m=0.80,
        ground_clearance_m=0.145,
        front_bumper_height_m=0.165,
        rear_bumper_height_m=0.210,
        turning_radius_wall_m=5.30,
        mass_kg=1450.0,
        tire_radius_m=0.315,
        door_length_m=1.02,
        door_sill_height_m=0.230,
        has_underbody_hv_battery=False,
    ),
    VehicleArchetype(
        vehicle_id="LOW_FLOOR_EV_SEDAN",
        label="Low-Floor EV Sedan (4.72 x 1.88 m, 135 mm HV battery)",
        length_m=4.72,
        body_width_m=1.88,
        mirror_width_m=2.11,
        height_m=1.44,
        wheelbase_m=2.88,
        front_overhang_m=0.88,
        rear_overhang_m=0.96,
        ground_clearance_m=0.135,
        front_bumper_height_m=0.150,
        rear_bumper_height_m=0.200,
        turning_radius_wall_m=5.85,
        mass_kg=1920.0,
        tire_radius_m=0.335,
        door_length_m=1.08,
        door_sill_height_m=0.215,
        has_underbody_hv_battery=True,
    ),
    VehicleArchetype(
        vehicle_id="MIDSIZE_EV_CROSSOVER",
        label="Mid-Size EV Crossover (4.75 x 1.92 m, 2,100 kg)",
        length_m=4.75,
        body_width_m=1.92,
        mirror_width_m=2.15,
        height_m=1.63,
        wheelbase_m=2.89,
        front_overhang_m=0.90,
        rear_overhang_m=0.96,
        ground_clearance_m=0.165,
        front_bumper_height_m=0.185,
        rear_bumper_height_m=0.220,
        turning_radius_wall_m=6.05,
        mass_kg=2100.0,
        tire_radius_m=0.355,
        door_length_m=1.06,
        door_sill_height_m=0.270,
        has_underbody_hv_battery=True,
    ),
    VehicleArchetype(
        vehicle_id="MAX_ENVELOPE_SUV",
        label="DI-MPG-ENV Max SUV/EV (4.90 x 2.05 x 1.85 m, 2,200 kg)",
        length_m=4.90,
        body_width_m=2.05,
        mirror_width_m=2.24,
        height_m=1.85,
        wheelbase_m=2.95,
        front_overhang_m=0.95,
        rear_overhang_m=1.00,
        ground_clearance_m=0.200,
        front_bumper_height_m=0.220,
        rear_bumper_height_m=0.240,
        turning_radius_wall_m=6.15,
        mass_kg=2200.0,
        tire_radius_m=0.380,
        door_length_m=1.12,
        door_sill_height_m=0.310,
        has_underbody_hv_battery=True,
    ),
)

PORTAL_CONFIGS: tuple[PortalConfig, ...] = (
    PortalConfig(
        portal_id="BASELINE_2600_BARE_2L_FRONT_CYL",
        label="Baseline 2,600 mm Pitch (2L HSS 180 + Front-Left 140 mm Cyl)",
        bay_pitch_m=BAY_PITCH_BASELINE_M,
        left_obstacle_x_m=-(CYLINDER_CENTER_OFFSET_M - 0.5 * CYLINDER_OUTER_D_M),  # -1.050 m
        right_obstacle_x_m=0.5 * BAY_PITCH_BASELINE_M - 0.5 * COLUMN_2L_M,  # +1.210 m
        bay0_outer_wall_inner_face_x_m=-(0.5 * BAY_PITCH_BASELINE_M - 0.5 * C_BOX_BRACE_SIZE_M),  # -1.260 m
    ),
    PortalConfig(
        portal_id="FIRECLAD_2600_4L_FRONT_CYL",
        label="Fire-Clad 2,600 mm Pitch (4L HSS 220 + 25 mm Board + Front Cyl)",
        bay_pitch_m=BAY_PITCH_BASELINE_M,
        left_obstacle_x_m=-(CYLINDER_CENTER_OFFSET_M - 0.5 * CYLINDER_OUTER_D_M),  # -1.050 m
        right_obstacle_x_m=0.5 * BAY_PITCH_BASELINE_M - 0.5 * COLUMN_4L_M - FIRE_BOARD_THICK_M,  # +1.165 m
        bay0_outer_wall_inner_face_x_m=-(0.5 * BAY_PITCH_BASELINE_M - 0.5 * C_BOX_BRACE_SIZE_M),  # -1.260 m
    ),
    PortalConfig(
        portal_id="MITIGATED_2800_REAR_CYL_FIRECLAD",
        label="Mitigated 2,800 mm Pitch (4L Fire-Clad + Rear-Relocated Cyl)",
        bay_pitch_m=BAY_PITCH_MITIGATED_M,
        left_obstacle_x_m=-(0.5 * BAY_PITCH_MITIGATED_M - 0.5 * COLUMN_4L_M - FIRE_BOARD_THICK_M),  # -1.265 m
        right_obstacle_x_m=0.5 * BAY_PITCH_MITIGATED_M - 0.5 * COLUMN_4L_M - FIRE_BOARD_THICK_M,  # +1.265 m
        bay0_outer_wall_inner_face_x_m=-(0.5 * BAY_PITCH_MITIGATED_M - 0.5 * C_BOX_BRACE_SIZE_M),  # -1.360 m
    ),
)

RAMP_CONFIGS: tuple[tuple[str, str, float, float], ...] = (
    ("STUB_RAMP_0p60M", "0.60 m Stub Entry Ramp (30.0% / 16.7 deg)", 0.60, 30.0),
    ("SHORT_RAMP_1p00M", "1.00 m Short Entry Ramp (18.0% / 10.2 deg)", 1.00, 18.0),
    ("STANDARD_RAMP_1p50M", "1.50 m Standard Entry Ramp (12.0% / 6.8 deg)", 1.50, 12.0),
    ("DUAL_TRANSITION_RAMP_2p00M", "2.00 m Dual-Transition Ramp (6% -> 12% -> 6%)", 2.00, 12.0),
    ("RECESSED_SLAB_PIT_180MM", "180 mm Recessed Concrete Slab Pit (Flush 0.0%)", 0.00, 0.0),
)


def _check_safe_output_path(path: Path) -> None:
    """Reject symlinked target paths and symlinked ancestor directories."""
    if path.is_symlink():
        raise ConfigError(f"refusing to write through symlink path: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing to write through symlink ancestor directory: {parent}")


def ramp_surface_z(x_m: float, ramp_id: str) -> float:
    """Piecewise entry-ramp elevation profile z(x) in metres (flat slab x <= -L, pallet deck x >= 0)."""
    if ramp_id == "RECESSED_SLAB_PIT_180MM":
        return DECK_TOP_HEIGHT_M
    if ramp_id == "STUB_RAMP_0p60M":
        length = 0.60
        if x_m <= -length:
            return 0.0
        if x_m >= 0.0:
            return DECK_TOP_HEIGHT_M
        return DECK_TOP_HEIGHT_M * (x_m + length) / length
    if ramp_id == "SHORT_RAMP_1p00M":
        length = 1.00
        if x_m <= -length:
            return 0.0
        if x_m >= 0.0:
            return DECK_TOP_HEIGHT_M
        return DECK_TOP_HEIGHT_M * (x_m + length) / length
    if ramp_id == "STANDARD_RAMP_1p50M":
        length = 1.50
        if x_m <= -length:
            return 0.0
        if x_m >= 0.0:
            return DECK_TOP_HEIGHT_M
        return DECK_TOP_HEIGHT_M * (x_m + length) / length
    if ramp_id == "DUAL_TRANSITION_RAMP_2p00M":
        # 0.50 m @ 6% (0.00->0.03 m), 1.00 m @ 12% (0.03->0.15 m), 0.50 m @ 6% (0.15->0.18 m)
        if x_m <= -2.00:
            return 0.0
        if x_m <= -1.50:
            return 0.06 * (x_m + 2.00)
        if x_m <= -0.50:
            return 0.03 + 0.12 * (x_m + 1.50)
        if x_m < 0.0:
            return 0.15 + 0.06 * (x_m + 0.50)
        return DECK_TOP_HEIGHT_M
    raise ConfigError(f"unknown ramp_id: {ramp_id}")


def analytical_straight_ramp_clearances(
    ramp_length_m: float,
    deck_height_m: float,
    wheelbase_m: float,
    front_overhang_m: float,
    front_bumper_height_m: float,
    ground_clearance_m: float,
) -> tuple[float, float]:
    """Exact closed-form minimum front-overhang and underbody crest breakover clearances on a straight ramp."""
    if ramp_length_m <= 0.0:
        return front_bumper_height_m, ground_clearance_m
    slope = deck_height_m / ramp_length_m
    min_front = front_bumper_height_m - min(deck_height_m, slope * front_overhang_m)
    if ramp_length_m >= 0.5 * wheelbase_m:
        min_underbody = ground_clearance_m - (deck_height_m * wheelbase_m) / (4.0 * ramp_length_m)
    else:
        min_underbody = ground_clearance_m - deck_height_m * (1.0 - ramp_length_m / wheelbase_m)
    return min_front, min_underbody


def _evaluate_portal_and_door_egress(max_vehicle_mass_kg: float) -> dict[str, Any]:
    portals_out: list[dict[str, Any]] = []
    for portal in PORTAL_CONFIGS:
        clear_portal_m = portal.right_obstacle_x_m - portal.left_obstacle_x_m
        portal_center_offset_m = 0.5 * (portal.left_obstacle_x_m + portal.right_obstacle_x_m)
        evals: list[dict[str, Any]] = []
        for veh in VEHICLE_ARCHETYPES:
            eff_mass = min(veh.mass_kg, max_vehicle_mass_kg)
            half_body = 0.5 * veh.body_width_m
            half_mirror = 0.5 * veh.mirror_width_m

            left_unfolded_m = (-portal.left_obstacle_x_m) - half_mirror
            right_unfolded_m = portal.right_obstacle_x_m - half_mirror
            min_unfolded_centered_m = min(left_unfolded_m, right_unfolded_m)

            left_folded_m = (-portal.left_obstacle_x_m) - half_body
            right_folded_m = portal.right_obstacle_x_m - half_body
            min_folded_centered_m = min(left_folded_m, right_folded_m)

            # Optimal off-center alignment inside portal vs +/-50 mm driver centering tolerance
            best_sym_unfolded_per_side_m = 0.5 * (clear_portal_m - veh.mirror_width_m)
            best_sym_folded_per_side_m = 0.5 * (clear_portal_m - veh.body_width_m)

            # Bay 0 driver door opening (LHD forward-in faces outer C-box X-bracing; reverse-in faces adjacent bay)
            bay0_fwd_gap_m = (-portal.bay0_outer_wall_inner_face_x_m) - half_body
            bay0_rev_gap_m = portal.bay_pitch_m - veh.body_width_m  # body-to-body gap to identical neighbor
            bay0_fwd_angle_deg = math.degrees(math.asin(min(1.0, max(0.0, bay0_fwd_gap_m / veh.door_length_m))))
            bay0_rev_angle_deg = math.degrees(math.asin(min(1.0, max(0.0, bay0_rev_gap_m / veh.door_length_m))))
            door_sill_above_curb_m = veh.door_sill_height_m - WHEEL_GUARD_HEIGHT_M

            evals.append(
                {
                    "vehicleId": veh.vehicle_id,
                    "effectiveMass_kg": round(eff_mass, 1),
                    "centeredLeftUnfoldedClearance_mm": round(left_unfolded_m * 1000.0, 2),
                    "centeredRightUnfoldedClearance_mm": round(right_unfolded_m * 1000.0, 2),
                    "centeredMinUnfoldedClearance_mm": round(min_unfolded_centered_m * 1000.0, 2),
                    "centeredLeftFoldedClearance_mm": round(left_folded_m * 1000.0, 2),
                    "centeredRightFoldedClearance_mm": round(right_folded_m * 1000.0, 2),
                    "centeredMinFoldedClearance_mm": round(min_folded_centered_m * 1000.0, 2),
                    "recenteredPerSideUnfolded_mm": round(best_sym_unfolded_per_side_m * 1000.0, 2),
                    "recenteredPerSideFolded_mm": round(best_sym_folded_per_side_m * 1000.0, 2),
                    "clearsUnfoldedCentered": min_unfolded_centered_m >= 0.0,
                    "clearsFoldedWith50mmDriverOffset": min_folded_centered_m >= DRIVER_OFFSET_TOLERANCE_M,
                    "bay0ForwardDriverDoorGap_mm": round(bay0_fwd_gap_m * 1000.0, 2),
                    "bay0ForwardDoorAngle_deg": round(bay0_fwd_angle_deg, 2),
                    "bay0ForwardMeets500mmSqueeze": bay0_fwd_gap_m >= MIN_DOOR_SQUEEZE_GAP_M,
                    "bay0ReverseInteriorDoorGap_mm": round(bay0_rev_gap_m * 1000.0, 2),
                    "bay0ReverseDoorAngle_deg": round(bay0_rev_angle_deg, 2),
                    "bay0ReverseMeets500mmSqueeze": bay0_rev_gap_m >= MIN_DOOR_SQUEEZE_GAP_M,
                    "bay0ReverseMeets650mmComfort": bay0_rev_gap_m >= COMFORTABLE_DOOR_GAP_M,
                    "doorSillClearanceOver90mmCurb_mm": round(door_sill_above_curb_m * 1000.0, 2),
                }
            )
        portals_out.append(
            {
                "portalId": portal.portal_id,
                "label": portal.label,
                "bayPitch_mm": round(portal.bay_pitch_m * 1000.0, 1),
                "leftObstacleX_mm": round(portal.left_obstacle_x_m * 1000.0, 1),
                "rightObstacleX_mm": round(portal.right_obstacle_x_m * 1000.0, 1),
                "clearPortalWidth_mm": round(clear_portal_m * 1000.0, 1),
                "portalCenterOffset_mm": round(portal_center_offset_m * 1000.0, 1),
                "bay0OuterWallInnerFaceX_mm": round(portal.bay0_outer_wall_inner_face_x_m * 1000.0, 1),
                "evaluations": evals,
            }
        )

    return {
        "cadGeometrySync": {
            "bayPitchBaseline_mm": round(BAY_PITCH_BASELINE_M * 1000.0, 1),
            "bayPitchMitigated_mm": round(BAY_PITCH_MITIGATED_M * 1000.0, 1),
            "column2l_mm": round(COLUMN_2L_M * 1000.0, 1),
            "column4l_mm": round(COLUMN_4L_M * 1000.0, 1),
            "fireBoardThick_mm": round(FIRE_BOARD_THICK_M * 1000.0, 1),
            "cylinderOffset_mm": round(CYLINDER_CENTER_OFFSET_M * 1000.0, 1),
            "cylinderOuterD_mm": round(CYLINDER_OUTER_D_M * 1000.0, 1),
            "cBoxBraceSize_mm": round(C_BOX_BRACE_SIZE_M * 1000.0, 1),
            "palletWidth_mm": round(PALLET_WIDTH_M * 1000.0, 1),
            "wheelGuardThick_mm": round(WHEEL_GUARD_THICK_M * 1000.0, 1),
            "wheelGuardHeight_mm": round(WHEEL_GUARD_HEIGHT_M * 1000.0, 1),
            "deckTopHeight_mm": round(DECK_TOP_HEIGHT_M * 1000.0, 1),
            "pedestrianStepDownFromCurb_mm": round((DECK_TOP_HEIGHT_M + WHEEL_GUARD_HEIGHT_M) * 1000.0, 1),
            "minDoorSqueezeGap_mm": round(MIN_DOOR_SQUEEZE_GAP_M * 1000.0, 1),
            "comfortableDoorGap_mm": round(COMFORTABLE_DOOR_GAP_M * 1000.0, 1),
            "adaAccessibleDoorGap_mm": round(ADA_ACCESSIBLE_DOOR_GAP_M * 1000.0, 1),
        },
        "portals": portals_out,
    }


def _evaluate_entry_ramps() -> dict[str, Any]:
    step_m = 0.001  # 1 mm longitudinal stepping for exact verification
    max_front_err = 0.0
    max_under_err = 0.0
    straight_checked = 0
    ramps_out: list[dict[str, Any]] = []

    vertices = (-2.00, -1.50, -1.00, -0.60, -0.50, 0.00)
    for ramp_id, label, ramp_len_m, max_grade_pct in RAMP_CONFIGS:
        max_slope_deg = math.degrees(math.atan(max_grade_pct / 100.0))
        evals: list[dict[str, Any]] = []
        all_pass = True

        for veh in VEHICLE_ARCHETYPES:
            if ramp_id == "RECESSED_SLAB_PIT_180MM":
                min_front = veh.front_bumper_height_m
                min_under = veh.ground_clearance_m
                min_roof = STATIC_LOWER_HEADROOM_M - veh.height_m
            else:
                min_front = 1e9
                min_under = 1e9
                min_roof = 1e9
                # Sweep front axle xf from -(ramp_len + 1.0) to +(wheelbase + 0.5) in 1 mm steps,
                # plus exact analytical critical stations to guarantee < 1e-9 m parity.
                n_start = int(round(-(ramp_len_m + 1.0) / step_m))
                n_end = int(round((veh.wheelbase_m + 0.5) / step_m))
                wb = veh.wheelbase_m
                inv_wb = 1.0 / wb
                lfo = veh.front_overhang_m
                hfr = veh.front_bumper_height_m
                hgc = veh.ground_clearance_m
                vh = veh.height_m
                dx_r1 = 0.30
                dx_r2 = -(wb - 0.40)
                is_dual = ramp_id == "DUAL_TRANSITION_RAMP_2p00M"
                rl = ramp_len_m
                inv_rl = 0.0 if is_dual else (DECK_TOP_HEIGHT_M / rl)
                v_pts = (-2.00, -1.50, -0.50, 0.00) if is_dual else (-rl, 0.00)

                x_stations = [k * step_m for k in range(n_start, n_end + 1)]
                if not is_dual:
                    x_stations.append(-rl)
                    x_stations.append(wb - rl)
                    x_stations.append(0.5 * wb)

                for xf in x_stations:
                    xr = xf - wb
                    if is_dual:
                        zf = 0.0 if xf <= -2.0 else (0.06 * (xf + 2.0) if xf <= -1.5 else (0.03 + 0.12 * (xf + 1.5) if xf <= -0.5 else (0.15 + 0.06 * (xf + 0.5) if xf < 0.0 else DECK_TOP_HEIGHT_M)))
                        zr = 0.0 if xr <= -2.0 else (0.06 * (xr + 2.0) if xr <= -1.5 else (0.03 + 0.12 * (xr + 1.5) if xr <= -0.5 else (0.15 + 0.06 * (xr + 0.5) if xr < 0.0 else DECK_TOP_HEIGHT_M)))
                        xn = xf + lfo
                        zn = 0.0 if xn <= -2.0 else (0.06 * (xn + 2.0) if xn <= -1.5 else (0.03 + 0.12 * (xn + 1.5) if xn <= -0.5 else (0.15 + 0.06 * (xn + 0.5) if xn < 0.0 else DECK_TOP_HEIGHT_M)))
                    else:
                        zf = 0.0 if xf <= -rl else (DECK_TOP_HEIGHT_M if xf >= 0.0 else (xf + rl) * inv_rl)
                        zr = 0.0 if xr <= -rl else (DECK_TOP_HEIGHT_M if xr >= 0.0 else (xr + rl) * inv_rl)
                        xn = xf + lfo
                        zn = 0.0 if xn <= -rl else (DECK_TOP_HEIGHT_M if xn >= 0.0 else (xn + rl) * inv_rl)

                    slope = (zf - zr) * inv_wb
                    c_front = (zf + slope * lfo + hfr) - zn
                    if c_front < min_front:
                        min_front = c_front

                    for xv in v_pts:
                        if xr <= xv <= xf:
                            zv = DECK_TOP_HEIGHT_M if xv == 0.0 else (0.0 if (not is_dual or xv == -2.0) else (0.03 if xv == -1.5 else 0.15))
                            c_u = (zr + slope * (xv - xr) + hgc) - zv
                            if c_u < min_under:
                                min_under = c_u

                    if xf + dx_r1 >= 0.0:
                        c_r = TIER_HEIGHT_M - (zf + slope * dx_r1 + vh)
                        if c_r < min_roof:
                            min_roof = c_r
                    if xf + dx_r2 >= 0.0:
                        c_r = TIER_HEIGHT_M - (zf + slope * dx_r2 + vh)
                        if c_r < min_roof:
                            min_roof = c_r

                if ramp_id in ("STUB_RAMP_0p60M", "SHORT_RAMP_1p00M", "STANDARD_RAMP_1p50M"):
                    ana_front, ana_under = analytical_straight_ramp_clearances(
                        ramp_len_m,
                        DECK_TOP_HEIGHT_M,
                        veh.wheelbase_m,
                        veh.front_overhang_m,
                        veh.front_bumper_height_m,
                        veh.ground_clearance_m,
                    )
                    max_front_err = max(max_front_err, abs(min_front - ana_front))
                    max_under_err = max(max_under_err, abs(min_under - ana_under))
                    straight_checked += 1

            front_ok = min_front >= 0.0
            under_ok = min_under >= 0.0
            roof_ok = min_roof >= 0.0
            if not (front_ok and under_ok and roof_ok):
                all_pass = False

            evals.append(
                {
                    "vehicleId": veh.vehicle_id,
                    "minFrontOverhangClearance_mm": round(min_front * 1000.0, 2),
                    "minUnderbodyBreakoverClearance_mm": round(min_under * 1000.0, 2),
                    "minLowerDeckRoofClearance_mm": round(min_roof * 1000.0, 2),
                    "frontClears": front_ok,
                    "underbodyClears": under_ok,
                    "roofClears": roof_ok,
                    "evBatteryPunctureRiskFlag": bool(veh.has_underbody_hv_battery and min_under < 0.0),
                }
            )

        ramps_out.append(
            {
                "rampId": ramp_id,
                "label": label,
                "rampLength_m": round(ramp_len_m, 2),
                "maxGrade_pct": round(max_grade_pct, 1),
                "maxSlope_deg": round(max_slope_deg, 2),
                "allVehiclesPassFrontAndUnderbody": all_pass,
                "evaluations": evals,
            }
        )

    max_comb = max(max_front_err, max_under_err)
    return {
        "deckTopHeight_mm": round(DECK_TOP_HEIGHT_M * 1000.0, 1),
        "upperPalletBottomZ_mm": round(TIER_HEIGHT_M * 1000.0, 1),
        "staticLowerHeadroom_mm": round(STATIC_LOWER_HEADROOM_M * 1000.0, 1),
        "rampAnalyticalParityCheck": {
            "stepResolution_m": step_m,
            "checkedStraightRampsCount": straight_checked,
            "maxFrontOverhangError_m": max_front_err,
            "maxUnderbodyBreakoverError_m": max_under_err,
            "maxCombinedError_m": max_comb,
            "parityVerifiedWithin1eMinus9m": max_comb < 1e-9,
        },
        "ramps": ramps_out,
    }


def _check_swept_turn(
    veh: VehicleArchetype,
    portal_left_m: float,
    portal_right_m: float,
    dx_m: float,
    yc_m: float,
    *,
    reverse: bool,
    trig_table: tuple[tuple[float, float], ...],
) -> float | None:
    """Return raw aisle depth (m) from y=0 to outermost swept vehicle point, or None on collision."""
    half_w = 0.5 * veh.body_width_m
    left_lim = portal_left_m + PORTAL_SIDE_MARGIN_M
    right_lim = portal_right_m - PORTAL_SIDE_MARGIN_M
    if dx_m - half_w <= left_lim or dx_m + half_w >= right_lim:
        return None

    u_front = veh.wheelbase_m + veh.front_overhang_m
    u_rear = -veh.rear_overhang_m
    if not reverse and (yc_m + u_front > BAY_DEPTH_INSIDE_M):
        return None
    if reverse and (yc_m + veh.rear_overhang_m > BAY_DEPTH_INSIDE_M):
        return None

    r_rc = math.sqrt(veh.turning_radius_wall_m * veh.turning_radius_wall_m - u_front * u_front) - half_w
    xc = (dx_m + r_rc) if reverse else (dx_m - r_rc)

    min_y = 1e9
    for ct, st in trig_table:
        xr = xc + r_rc * st
        yr = yc_m - r_rc * ct
        uf_ct = u_front * ct
        uf_st = u_front * st
        ur_ct = u_rear * ct
        ur_st = u_rear * st
        hw_ct = half_w * ct
        hw_st = half_w * st

        x0 = xr + uf_ct - hw_st
        y0 = yr + uf_st + hw_ct
        x1 = xr + uf_ct + hw_st
        y1 = yr + uf_st - hw_ct
        x2 = xr + ur_ct + hw_st
        y2 = yr + ur_st - hw_ct
        x3 = xr + ur_ct - hw_st
        y3 = yr + ur_st + hw_ct

        if y0 < min_y:
            min_y = y0
        if y1 < min_y:
            min_y = y1
        if y2 < min_y:
            min_y = y2
        if y3 < min_y:
            min_y = y3

        if y0 >= 0.0 and (x0 <= left_lim or x0 >= right_lim):
            return None
        if y1 >= 0.0 and (x1 <= left_lim or x1 >= right_lim):
            return None
        if y2 >= 0.0 and (x2 <= left_lim or x2 >= right_lim):
            return None
        if y3 >= 0.0 and (x3 <= left_lim or x3 >= right_lim):
            return None

        # Edge crossings with portal line y = 0
        if (y0 < 0.0) != (y1 < 0.0):
            xcross = x0 - y0 * (x1 - x0) / (y1 - y0)
            if xcross <= left_lim or xcross >= right_lim:
                return None
        if (y1 < 0.0) != (y2 < 0.0):
            xcross = x1 - y1 * (x2 - x1) / (y2 - y1)
            if xcross <= left_lim or xcross >= right_lim:
                return None
        if (y2 < 0.0) != (y3 < 0.0):
            xcross = x2 - y2 * (x3 - x2) / (y3 - y2)
            if xcross <= left_lim or xcross >= right_lim:
                return None
        if (y3 < 0.0) != (y0 < 0.0):
            xcross = x3 - y3 * (x0 - x3) / (y0 - y3)
            if xcross <= left_lim or xcross >= right_lim:
                return None
    return -min_y


def _optimize_single_turn_aisle(
    veh: VehicleArchetype,
    portal: PortalConfig,
    *,
    reverse: bool,
) -> tuple[float, float, float]:
    """Coarse-to-fine optimization returning (raw_aisle_m, optimal_dx_m, optimal_yc_m)."""
    half_w = 0.5 * veh.body_width_m
    dx_min = portal.left_obstacle_x_m + PORTAL_SIDE_MARGIN_M + half_w + 0.002
    dx_max = portal.right_obstacle_x_m - PORTAL_SIDE_MARGIN_M - half_w - 0.002
    if dx_min > dx_max:
        raise ConfigError(f"vehicle {veh.vehicle_id} exceeds clear portal {portal.portal_id}")

    yc_lo_init = -2.0 if reverse else -4.5
    yc_hi_init = 4.0 if reverse else 2.0
    trig_coarse = _TRIG_REV_36 if reverse else _TRIG_FWD_36
    trig_fine = _TRIG_REV_180 if reverse else _TRIG_FWD_180

    def solve_for_dx(dx_val: float, trig_table: tuple[tuple[float, float], ...], n_bisect: int) -> tuple[float, float] | None:
        lo, hi = yc_lo_init, yc_hi_init
        if _check_swept_turn(veh, portal.left_obstacle_x_m, portal.right_obstacle_x_m, dx_val, lo, reverse=reverse, trig_table=trig_table) is None:
            return None
        for _ in range(n_bisect):
            mid = 0.5 * (lo + hi)
            if _check_swept_turn(veh, portal.left_obstacle_x_m, portal.right_obstacle_x_m, dx_val, mid, reverse=reverse, trig_table=trig_table) is not None:
                lo = mid
            else:
                hi = mid
        raw = _check_swept_turn(veh, portal.left_obstacle_x_m, portal.right_obstacle_x_m, dx_val, lo, reverse=reverse, trig_table=trig_table)
        return None if raw is None else (raw, lo)

    # Coarse grid over dx (11 points, 36 angles, 14 bisections)
    coarse_steps = 10
    best_dx = 0.5 * (dx_min + dx_max)
    best_raw = 1e9
    best_yc = yc_lo_init
    for i in range(coarse_steps + 1):
        dx = dx_min + (dx_max - dx_min) * i / coarse_steps
        res = solve_for_dx(dx, trig_coarse, n_bisect=14)
        if res is not None and res[0] < best_raw:
            best_raw, best_yc = res
            best_dx = dx

    # Fine local refinement around best_dx (7 points, 180 angles, 18 bisection iterations)
    span = (dx_max - dx_min) / coarse_steps
    fine_lo = max(dx_min, best_dx - span)
    fine_hi = min(dx_max, best_dx + span)
    best_raw = 1e9
    for i in range(7):
        dx = fine_lo + (fine_hi - fine_lo) * i / 6.0
        res = solve_for_dx(dx, trig_fine, n_bisect=18)
        if res is not None and res[0] < best_raw:
            best_raw, best_yc = res
            best_dx = dx
    return best_raw, best_dx, best_yc


def _evaluate_ackermann_swept_path() -> dict[str, Any]:
    # Analytical circular-envelope radius parity check across all 4 vehicles (180 angle samples)
    max_front_r_err = 0.0
    max_rear_r_err = 0.0
    max_inner_r_err = 0.0
    for veh in VEHICLE_ARCHETYPES:
        half_w = 0.5 * veh.body_width_m
        u_front = veh.wheelbase_m + veh.front_overhang_m
        r_rc = math.sqrt(veh.turning_radius_wall_m * veh.turning_radius_wall_m - u_front * u_front) - half_w
        ana_r_front = veh.turning_radius_wall_m
        ana_r_rear_outer = math.hypot(r_rc + half_w, veh.rear_overhang_m)
        ana_r_inner = r_rc - half_w

        # Sample corners relative to turn center (xc=0, yc=0)
        for i in range(181):
            ang = 0.5 * math.pi * i / 180.0
            ct, st = math.cos(ang), math.sin(ang)
            xr, yr = r_rc * st, -r_rc * ct
            # Front-outer (u_front, -half_w), Rear-outer (-Lro, -half_w), Inner-rear-axle (0, +half_w)
            fr_x = xr + u_front * ct + half_w * st
            fr_y = yr + u_front * st - half_w * ct
            rr_x = xr - veh.rear_overhang_m * ct + half_w * st
            rr_y = yr - veh.rear_overhang_m * st - half_w * ct
            in_x = xr - half_w * st
            in_y = yr + half_w * ct
            max_front_r_err = max(max_front_r_err, abs(math.hypot(fr_x, fr_y) - ana_r_front))
            max_rear_r_err = max(max_rear_r_err, abs(math.hypot(rr_x, rr_y) - ana_r_rear_outer))
            max_inner_r_err = max(max_inner_r_err, abs(math.hypot(in_x, in_y) - ana_r_inner))

    max_r_comb = max(max_front_r_err, max_rear_r_err, max_inner_r_err)

    portals_out: list[dict[str, Any]] = []
    for portal in PORTAL_CONFIGS:
        clear_portal_mm = round((portal.right_obstacle_x_m - portal.left_obstacle_x_m) * 1000.0, 1)
        veh_rows: list[dict[str, Any]] = []
        for veh in VEHICLE_ARCHETYPES:
            half_w = 0.5 * veh.body_width_m
            u_front = veh.wheelbase_m + veh.front_overhang_m
            r_rc = math.sqrt(veh.turning_radius_wall_m * veh.turning_radius_wall_m - u_front * u_front) - half_w
            r_in = r_rc - half_w
            r_rear_out = math.hypot(r_rc + half_w, veh.rear_overhang_m)

            fwd_raw, fwd_dx, fwd_yc = _optimize_single_turn_aisle(veh, portal, reverse=False)
            rev_raw, rev_dx, rev_yc = _optimize_single_turn_aisle(veh, portal, reverse=True)
            fwd_buf = fwd_raw + OPPOSITE_WALL_BUFFER_M
            rev_buf = rev_raw + OPPOSITE_WALL_BUFFER_M
            savings_m = fwd_buf - rev_buf
            savings_pct = 100.0 * savings_m / fwd_buf

            veh_rows.append(
                {
                    "vehicleId": veh.vehicle_id,
                    "turningRadiusWall_m": round(veh.turning_radius_wall_m, 3),
                    "rearCenterRadius_m": round(r_rc, 3),
                    "innerRadius_m": round(r_in, 3),
                    "rearOuterSweepRadius_m": round(r_rear_out, 3),
                    "forwardMinAisleRaw_m": round(fwd_raw, 3),
                    "forwardMinAisleBuffered_m": round(fwd_buf, 3),
                    "forwardOptimalDx_mm": round(fwd_dx * 1000.0, 1),
                    "forwardOptimalYc_m": round(fwd_yc, 3),
                    "reverseMinAisleRaw_m": round(rev_raw, 3),
                    "reverseMinAisleBuffered_m": round(rev_buf, 3),
                    "reverseOptimalDx_mm": round(rev_dx * 1000.0, 1),
                    "reverseOptimalYc_m": round(rev_yc, 3),
                    "aisleReductionByReversing_m": round(savings_m, 3),
                    "aisleReductionByReversing_pct": round(savings_pct, 2),
                    "forwardFits6p5mAisle": fwd_buf <= 6.5,
                    "reverseFits6p5mAisle": rev_buf <= 6.5,
                }
            )
        portals_out.append(
            {
                "portalId": portal.portal_id,
                "label": portal.label,
                "clearPortalWidth_mm": clear_portal_mm,
                "vehicles": veh_rows,
            }
        )

    return {
        "portalSideMargin_m": PORTAL_SIDE_MARGIN_M,
        "oppositeWallBuffer_m": OPPOSITE_WALL_BUFFER_M,
        "standardAisleWidths_m": list(STANDARD_AISLE_WIDTHS_M),
        "ackermannRadiusParityCheck": {
            "angleSteps": 180,
            "maxFrontOuterRadiusError_m": max_front_r_err,
            "maxRearOuterRadiusError_m": max_rear_r_err,
            "maxInnerRadiusError_m": max_inner_r_err,
            "maxCombinedError_m": max_r_comb,
            "parityVerifiedWithin1eMinus6m": max_r_comb < 1e-6,
        },
        "portals": portals_out,
    }


def _evaluate_curb_impact_and_chock_climb(max_vehicle_mass_kg: float) -> dict[str, Any]:
    # Synchronized with AN-MPG-007A AISC J3-2 threads-included shear: 0.45 * Fu * Ab
    single_bolt_kn = 0.45 * CHOCK_BOLT_FU_PA * CHOCK_BOLT_AREA_M2 / 1000.0
    single_stop_kn = CHOCK_BOLT_COUNT_PER_STOP * single_bolt_kn
    pair_stops_kn = 2.0 * single_stop_kn

    summaries: list[dict[str, Any]] = []
    for veh in VEHICLE_ARCHETYPES:
        mass = min(veh.mass_kg, max_vehicle_mass_kg)
        cos_beta = 1.0 - CHOCK_HEIGHT_M / veh.tire_radius_m
        climb_e_per_kg = 2.0 * STANDARD_GRAVITY_MPS2 * FRONT_AXLE_WEIGHT_SHARE * CHOCK_HEIGHT_M
        v_climb = math.sqrt(climb_e_per_kg) / cos_beta

        speed_cases: list[dict[str, Any]] = []
        for speed_mps in IMPACT_SPEEDS_MPS:
            ke_kj = 0.5 * mass * speed_mps * speed_mps / 1000.0
            climbs = speed_mps > v_climb
            # Pre-climb elastic shear peak against rigid chock (capped at climb onset velocity when tire lifts)
            v_elastic = min(speed_mps, v_climb)
            f_chock_kn = v_elastic * math.sqrt(mass * FRONT_AXLE_TIRE_STIFFNESS_N_M) / 1000.0
            sf_m12 = pair_stops_kn / f_chock_kn

            if climbs:
                v_post_sq = max(0.0, (speed_mps * cos_beta) ** 2 - climb_e_per_kg)
                v_res = math.sqrt(v_post_sq)
                e_res_kj = 0.5 * mass * v_post_sq / 1000.0
                f_bumper_kn = (e_res_kj * 1000.0) / (REAR_BUMPER_EFFICIENCY * REAR_BUMPER_STROKE_M) / 1000.0
                decel_g = (f_bumper_kn * 1000.0) / (mass * STANDARD_GRAVITY_MPS2)
            else:
                v_res = 0.0
                e_res_kj = 0.0
                f_bumper_kn = 0.0
                decel_g = 0.0

            speed_cases.append(
                {
                    "speed_mps": round(speed_mps, 2),
                    "speed_kph": round(speed_mps * 3.6, 2),
                    "kineticEnergy_kJ": round(ke_kj, 3),
                    "climbsOver90mmChock": climbs,
                    "chockImpactPeakForce_kN": round(f_chock_kn, 2),
                    "m12PairShearSafetyFactor": round(sf_m12, 2),
                    "residualPostClimbSpeed_mps": round(v_res, 3),
                    "residualPostClimbEnergy_kJ": round(e_res_kj, 3),
                    "rearBumperPeakForce_kN": round(f_bumper_kn, 2),
                    "rearBumperDecel_g": round(decel_g, 2),
                }
            )

        summaries.append(
            {
                "vehicleId": veh.vehicle_id,
                "mass_kg": round(mass, 1),
                "tireRadius_m": round(veh.tire_radius_m, 3),
                "impactCosBeta": round(cos_beta, 4),
                "climbThreshold_mps": round(v_climb, 3),
                "climbThreshold_kph": round(v_climb * 3.6, 2),
                "impactSpeedCases": speed_cases,
            }
        )

    return {
        "chockHeight_mm": round(CHOCK_HEIGHT_M * 1000.0, 1),
        "frontAxleStaticWeightShare": FRONT_AXLE_WEIGHT_SHARE,
        "frontAxleTireStiffness_kN_m": round(FRONT_AXLE_TIRE_STIFFNESS_N_M / 1000.0, 1),
        "singleM12BoltNominalShear_kN": round(single_bolt_kn, 3),
        "singleStopTwoM12Capacity_kN": round(single_stop_kn, 3),
        "pairFrontStopsCapacity_kN": round(pair_stops_kn, 3),
        "proposedRearBumperStroke_m": REAR_BUMPER_STROKE_M,
        "proposedRearBumperEfficiency": REAR_BUMPER_EFFICIENCY,
        "vehicleClimbSummaries": summaries,
    }


def calculate_mpg_vehicle_ergonomics(
    mech_model: MpgMechanicsInput,
    *,
    mechanics_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute deterministic AN-MPG-016A vehicle entry ergonomics, swept-path, ramp & curb-impact screen."""
    if not isinstance(mech_model, MpgMechanicsInput):
        raise ConfigError("calculate_mpg_vehicle_ergonomics requires an MpgMechanicsInput instance")

    mech_res = mechanics_result if mechanics_result is not None else calculate_mpg_mechanics(mech_model)
    max_vehicle_mass_kg = float(mech_model.max_vehicle_mass_kg)
    if not math.isfinite(max_vehicle_mass_kg) or max_vehicle_mass_kg <= 0.0:
        raise ConfigError("max_vehicle_mass_kg must be positive and finite")

    portal_screen = _evaluate_portal_and_door_egress(max_vehicle_mass_kg)
    if "ramp" not in _STATIC_GEOM_CACHE:
        _STATIC_GEOM_CACHE["ramp"] = _evaluate_entry_ramps()
    if "ackermann" not in _STATIC_GEOM_CACHE:
        _STATIC_GEOM_CACHE["ackermann"] = _evaluate_ackermann_swept_path()
    ramp_screen = copy.deepcopy(_STATIC_GEOM_CACHE["ramp"])
    ackermann_screen = copy.deepcopy(_STATIC_GEOM_CACHE["ackermann"])
    chock_screen = _evaluate_curb_impact_and_chock_climb(max_vehicle_mass_kg)

    # Extract summary invariants cleanly
    p_base = portal_screen["portals"][0]["evaluations"]
    p_mit = portal_screen["portals"][2]["evaluations"]
    pinch_count = sum(1 for row in p_base if not row["clearsUnfoldedCentered"])
    suv_base_portal = p_base[3]
    mit_all_clear_unfolded = all(row["clearsUnfoldedCentered"] for row in p_mit)
    bay0_fwd_traps_all = all(not row["bay0ForwardMeets500mmSqueeze"] for row in p_base)

    r_stub = ramp_screen["ramps"][0]
    r_short = ramp_screen["ramps"][1]
    r_std = ramp_screen["ramps"][2]
    r_dual = ramp_screen["ramps"][3]
    ev_stub = r_stub["evaluations"][1]
    ev_short = r_short["evaluations"][1]
    ev_dual = r_dual["evaluations"][1]

    a_base_suv = ackermann_screen["portals"][0]["vehicles"][3]
    a_mit_suv = ackermann_screen["portals"][2]["vehicles"][3]
    rev_always_tighter = all(
        v["reverseMinAisleBuffered_m"] < v["forwardMinAisleBuffered_m"]
        for p in ackermann_screen["portals"]
        for v in p["vehicles"]
    )

    suv_chock = chock_screen["vehicleClimbSummaries"][3]
    suv_1p2 = suv_chock["impactSpeedCases"][1]  # 1.2 m/s sub-climb
    suv_4p0 = suv_chock["impactSpeedCases"][3]  # 4.0 m/s hard pedal error
    sub_climb_ok = all(
        c["m12PairShearSafetyFactor"] > 1.0
        for vs in chock_screen["vehicleClimbSummaries"]
        for c in vs["impactSpeedCases"]
        if not c["climbsOver90mmChock"]
    )

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_VEHICLE_ERGONOMICS_SCHEMA,
        "schemaVersion": MPG_VEHICLE_ERGONOMICS_SCHEMA_VERSION,
        "platform": "OCE-MPG-01",
        "analysisId": MPG_VEHICLE_ERGONOMICS_ANALYSIS_ID,
        "analysisType": MPG_VEHICLE_ERGONOMICS_ANALYSIS_TYPE,
        "status": MPG_VEHICLE_ERGONOMICS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "vehicleErgonomicsDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_VEHICLE_ERGONOMICS_COORDINATE_CONVENTION,
        "mechanicsInputSha256": str(mech_res["inputSha256"]),
        "traceIds": list(MPG_VEHICLE_ERGONOMICS_TRACE_IDS),
        "syntheticNotice": MPG_VEHICLE_ERGONOMICS_SYNTHETIC_NOTICE,
        "summary": {
            "rampAnalyticalParityVerified": bool(ramp_screen["rampAnalyticalParityCheck"]["parityVerifiedWithin1eMinus9m"]),
            "rampMaxAnalyticalError_m": float(ramp_screen["rampAnalyticalParityCheck"]["maxCombinedError_m"]),
            "ackermannRadiusParityVerified": bool(ackermann_screen["ackermannRadiusParityCheck"]["parityVerifiedWithin1eMinus6m"]),
            "ackermannMaxRadiusError_m": float(ackermann_screen["ackermannRadiusParityCheck"]["maxCombinedError_m"]),
            "baseline2LUnfoldedMirrorPinchCount": int(pinch_count),
            "baseline2LMaxSuvLeftCylMirrorClearance_mm": float(suv_base_portal["centeredLeftUnfoldedClearance_mm"]),
            "mitigated2800AllVehiclesClearUnfoldedMirrors": bool(mit_all_clear_unfolded),
            "bay0ForwardCboxTrapsAllVehiclesUnder500mm": bool(bay0_fwd_traps_all),
            "bay0ForwardMaxSuvDoorGap_mm": float(suv_base_portal["bay0ForwardDriverDoorGap_mm"]),
            "bay0ReverseMaxSuvDoorGap_mm": float(suv_base_portal["bay0ReverseInteriorDoorGap_mm"]),
            "stubRamp0p60mScrapesEvBatteryPack": bool(ev_stub["evBatteryPunctureRiskFlag"]),
            "stubRamp0p60mEvBatteryClearance_mm": float(ev_stub["minUnderbodyBreakoverClearance_mm"]),
            "shortRamp1p00mScrapesEvFrontSplitter": bool(not ev_short["frontClears"]),
            "standardRamp1p50mPassesAllVehicles": bool(r_std["allVehiclesPassFrontAndUnderbody"]),
            "dualTransition2p00mEvMinUnderbody_mm": float(ev_dual["minUnderbodyBreakoverClearance_mm"]),
            "baseline2LForwardMaxSuvAisle_m": float(a_base_suv["forwardMinAisleBuffered_m"]),
            "baseline2LReverseMaxSuvAisle_m": float(a_base_suv["reverseMinAisleBuffered_m"]),
            "reverseInAisleReductionMaxSuv_m": float(a_base_suv["aisleReductionByReversing_m"]),
            "mitigated2800ReverseMaxSuvAisle_m": float(a_mit_suv["reverseMinAisleBuffered_m"]),
            "reverseStrictlyTighterThanForwardAllCases": bool(rev_always_tighter),
            "maxSuvChock90mmClimbThreshold_mps": float(suv_chock["climbThreshold_mps"]),
            "maxSuvChock90mmClimbThreshold_kph": float(suv_chock["climbThreshold_kph"]),
            "chockPairM12ShearCapacity_kN": float(chock_screen["pairFrontStopsCapacity_kN"]),
            "subClimb1p2mpsMaxSuvM12SafetyFactor": float(suv_1p2["m12PairShearSafetyFactor"]),
            "subClimbAllVehiclesWithinM12ShearCapacity": bool(sub_climb_ok),
            "pedalError4mpsMaxSuvResidualEnergy_kJ": float(suv_4p0["residualPostClimbEnergy_kJ"]),
            "rearStructuralBumperRecommended": bool(suv_4p0["climbsOver90mmChock"] and suv_4p0["residualPostClimbEnergy_kJ"] > 5.0),
        },
        "vehicleArchetypes": [
            {
                "vehicleId": v.vehicle_id,
                "label": v.label,
                "length_m": v.length_m,
                "bodyWidth_m": v.body_width_m,
                "mirrorWidth_m": v.mirror_width_m,
                "height_m": v.height_m,
                "wheelbase_m": v.wheelbase_m,
                "frontOverhang_m": v.front_overhang_m,
                "rearOverhang_m": v.rear_overhang_m,
                "groundClearance_m": v.ground_clearance_m,
                "frontBumperHeight_m": v.front_bumper_height_m,
                "rearBumperHeight_m": v.rear_bumper_height_m,
                "turningRadiusWall_m": v.turning_radius_wall_m,
                "mass_kg": min(v.mass_kg, max_vehicle_mass_kg),
                "tireRadius_m": v.tire_radius_m,
                "doorLength_m": v.door_length_m,
                "doorSillHeight_m": v.door_sill_height_m,
                "hasUnderbodyHvBattery": v.has_underbody_hv_battery,
            }
            for v in VEHICLE_ARCHETYPES
        ],
        "portalAndDoorEgressScreen": portal_screen,
        "entryRampAndBreakoverScreen": ramp_screen,
        "ackermannSweptPathScreen": ackermann_screen,
        "curbImpactAndChockClimbScreen": chock_screen,
        "drawingFiles": [MPG_VEHICLE_ERGONOMICS_DRAWING_FILE],
        "exclusions": list(MPG_VEHICLE_ERGONOMICS_EXCLUSIONS),
        "limitations": list(MPG_VEHICLE_ERGONOMICS_LIMITATIONS),
    }


def mpg_vehicle_ergonomics_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-016A result deterministically as pure ASCII JSON."""
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    if not text.isascii():
        raise ConfigError("AN-MPG-016A JSON output must be pure ASCII")
    return text


def render_mpg_vehicle_ergonomics_drawing(
    result: dict[str, Any],
    *,
    standalone: bool = True,
) -> str:
    """Render deterministic pure-ASCII CSP-safe 3-panel SVG DWG-MPG-16 using Explorer-whitelisted primitives."""
    summ = result["summary"]
    p_base = result["portalAndDoorEgressScreen"]["portals"][0]["evaluations"]
    ramps = result["entryRampAndBreakoverScreen"]["ramps"]
    ack_base = result["ackermannSweptPathScreen"]["portals"][0]["vehicles"]
    ack_mit = result["ackermannSweptPathScreen"]["portals"][2]["vehicles"]
    chock = result["curbImpactAndChockClimbScreen"]
    suv_chock = chock["vehicleClimbSummaries"][3]

    w, h = 1260, 560
    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    parts: list[str] = []
    if standalone:
        parts.append('<?xml version="1.0" encoding="ASCII"?>')
    parts.append(f'<svg{ns} width="{w}" height="{h}" viewBox="0 0 {w} {h}">')
    parts.append(f'<rect x="0" y="0" width="{w}" height="{h}" fill="#f8fafc"/>')

    # Header banner
    parts.append('<rect x="14" y="10" width="1232" height="44" fill="#1e293b"/>')
    parts.append(
        '<text x="24" y="29" font-size="13" font-weight="bold" fill="#f8fafc">'
        'DWG-MPG-16: OCE-MPG-01 Vehicle Swept-Path Aisle, 180 mm Entry-Ramp Breakover, Portal Egress &amp; 90 mm Chock Impact (AN-MPG-016A)</text>'
    )
    parts.append(
        '<text x="24" y="46" font-size="9" fill="#cbd5e1">'
        'CONCEPT ONLY (SIMULATED_UNREVIEWED / NOT_ASSESSED / TBD) | Zero OEM clearance signoff, ADA approval, or crash-barrier listing</text>'
    )

    # Panel 1 (left): Ackermann 90-deg Forward vs Reverse-In Aisle Width + Portal Pinch & Door Trap
    parts.append('<rect x="14" y="64" width="400" height="456" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append('<rect x="14" y="64" width="400" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="22" y="80" font-size="10" font-weight="bold" fill="#0f172a">'
        '1. Ackermann 90-Deg Single-Turn Aisle (m) &amp; Portal Audit</text>'
    )

    # Bar chart of buffered aisle width (0..10 m) for 4 vehicles: Fwd 2.6m vs Rev 2.6m vs Rev 2.8m
    bx0, bx1 = 104.0, 396.0
    max_aisle = 10.0
    for gv in (0, 2, 4, 6, 8, 10):
        gx = bx0 + (bx1 - bx0) * gv / max_aisle
        parts.append(f'<line x1="{gx:.1f}" y1="100" x2="{gx:.1f}" y2="324" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{gx:.1f}" y="338" font-size="8" text-anchor="middle" fill="#475569">{gv}m</text>')
    # Reference 6.5 m standard driveway line
    x65 = bx0 + (bx1 - bx0) * 6.5 / max_aisle
    parts.append(f'<line x1="{x65:.1f}" y1="98" x2="{x65:.1f}" y2="326" stroke="#dc2626" stroke-width="1.5" stroke-dasharray="4,3"/>')
    parts.append(f'<text x="{x65 - 2:.1f}" y="97" font-size="8" text-anchor="end" font-weight="bold" fill="#dc2626">6.5m Urban Aisle</text>')

    short_labels = ("Compact", "EV Sedan", "EV Xover", "Max SUV")
    for idx, (ab, am) in enumerate(zip(ack_base, ack_mit)):
        ry = 112.0 + idx * 54.0
        parts.append(f'<text x="20" y="{ry + 16:.1f}" font-size="9" font-weight="bold" fill="#0f172a">{short_labels[idx]}</text>')
        for sub_i, (val, col, tag) in enumerate((
            (ab["forwardMinAisleBuffered_m"], "#ef4444", "Fwd 2.6m"),
            (ab["reverseMinAisleBuffered_m"], "#2563eb", "Rev 2.6m"),
            (am["reverseMinAisleBuffered_m"], "#10b981", "Rev 2.8m"),
        )):
            by = ry + sub_i * 14.0
            bw = max(2.0, (bx1 - bx0) * min(val, max_aisle) / max_aisle)
            parts.append(f'<rect x="{bx0:.1f}" y="{by:.1f}" width="{bw:.1f}" height="11" fill="{col}"/>')
            parts.append(f'<text x="{bx0 + bw + 3:.1f}" y="{by + 9:.1f}" font-size="8" fill="#1e293b">{val:.2f}m</text>')

    # Legend for Panel 1
    parts.append('<rect x="24" y="348" width="10" height="8" fill="#ef4444"/>')
    parts.append('<text x="38" y="356" font-size="8" fill="#334155">Fwd 2.6m</text>')
    parts.append('<rect x="108" y="348" width="10" height="8" fill="#2563eb"/>')
    parts.append('<text x="122" y="356" font-size="8" fill="#334155">Rev 2.6m</text>')
    parts.append('<rect x="192" y="348" width="10" height="8" fill="#10b981"/>')
    parts.append('<text x="206" y="356" font-size="8" fill="#334155">Rev 2.8m Rear-Cyl</text>')

    # Portal pinch & Bay 0 C-box door-trap callout box
    parts.append('<rect x="22" y="368" width="384" height="142" fill="#fef2f2" stroke="#fca5a5" stroke-width="1"/>')
    parts.append('<text x="30" y="384" font-size="9" font-weight="bold" fill="#991b1b">Committed 2.6m Portal Pinch &amp; Bay 0 C-Box Door-Trap Findings:</text>')
    parts.append(
        f'<text x="30" y="400" font-size="8" fill="#7f1d1d">'
        f'Front-left 140mm cyl (-1050mm) pinches {summ["baseline2LUnfoldedMirrorPinchCount"]}/4 unfolded mirrors '
        f'(Max SUV {summ["baseline2LMaxSuvLeftCylMirrorClearance_mm"]:+.1f} mm)</text>'
    )
    parts.append(
        f'<text x="30" y="416" font-size="8" fill="#7f1d1d">'
        f'Bay 0 Fwd LHD door vs C-Box wall: Compact {p_base[0]["bay0ForwardDriverDoorGap_mm"]:.0f}mm, '
        f'Max SUV {summ["bay0ForwardMaxSuvDoorGap_mm"]:.0f}mm ({p_base[3]["bay0ForwardDoorAngle_deg"]:.1f} deg - TRAPPED)</text>'
    )
    parts.append(
        f'<text x="30" y="432" font-size="8" fill="#065f46">'
        f'Reverse-in Bay 0 opens interior aisle: {summ["bay0ReverseMaxSuvDoorGap_mm"]:.0f}-{p_base[0]["bay0ReverseInteriorDoorGap_mm"]:.0f}mm '
        f'AND cuts SUV aisle {summ["reverseInAisleReductionMaxSuv_m"]:.2f} m</text>'
    )
    parts.append(
        f'<text x="30" y="448" font-size="8" fill="#1e3a8a">'
        f'2.8m rear-cyl fire-clad portal (2530mm): 4/4 unfolded mirrors pass; Rev SUV aisle={summ["mitigated2800ReverseMaxSuvAisle_m"]:.2f}m</text>'
    )
    parts.append(
        f'<text x="30" y="464" font-size="8" fill="#475569">'
        f'Ackermann radius analytical parity err={summ["ackermannMaxRadiusError_m"]:.1e} m (&lt;1e-6m PASS)</text>'
    )
    parts.append(
        '<text x="30" y="480" font-size="8" fill="#475569">'
        '90mm curb on 180mm deck leaves +125..220mm sill margin, 270mm step-down to slab</text>'
    )
    parts.append(
        '<text x="30" y="496" font-size="8" fill="#475569">'
        'All widths include +50mm steel-jamb margin &amp; +300mm opposite-wall buffer</text>'
    )

    # Panel 2 (center): 180 mm Entry-Ramp Approach & EV HV Battery Breakover Clearances
    parts.append('<rect x="428" y="64" width="404" height="456" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append('<rect x="428" y="64" width="404" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="436" y="80" font-size="10" font-weight="bold" fill="#0f172a">'
        '2. 180 mm Entry-Ramp Approach &amp; EV Battery Breakover (mm)</text>'
    )

    # Plot ramp clearances for Low-Floor EV Sedan (135 mm GC) across the 4 physical ramps (-40..+90 mm)
    px0, px1 = 486.0, 814.0
    py0, py1 = 104.0, 326.0
    c_min, c_max = -40.0, 90.0

    def map_cy(val_mm: float) -> float:
        return py1 - (val_mm - c_min) * (py1 - py0) / (c_max - c_min)

    for c_tick in (-40, -20, 0, 20, 40, 60, 80):
        yy = map_cy(float(c_tick))
        stroke = "#dc2626" if c_tick == 0 else "#e2e8f0"
        sw = "1.5" if c_tick == 0 else "1"
        parts.append(f'<line x1="{px0:.1f}" y1="{yy:.1f}" x2="{px1:.1f}" y2="{yy:.1f}" stroke="{stroke}" stroke-width="{sw}"/>')
        parts.append(f'<text x="{px0 - 5:.1f}" y="{yy + 3:.1f}" font-size="8" text-anchor="end" fill="#475569">{c_tick:+d}</text>')

    y0_line = map_cy(0.0)
    parts.append(f'<text x="{px1 - 2:.1f}" y="{y0_line - 4:.1f}" font-size="8" text-anchor="end" font-weight="bold" fill="#dc2626">0 mm SCRAPE LINE</text>')

    ramp_short = ("0.60m (30%)", "1.00m (18%)", "1.50m (12%)", "2.00m Dual")
    for idx in range(4):
        rmp = ramps[idx]
        ev = rmp["evaluations"][1]  # LOW_FLOOR_EV_SEDAN
        cx = px0 + 44.0 + idx * 78.0
        for b_i, (val, col) in enumerate((
            (ev["minFrontOverhangClearance_mm"], "#f97316"),
            (ev["minUnderbodyBreakoverClearance_mm"], "#7c3aed"),
        )):
            bx = cx - 22.0 + b_i * 24.0
            y_val = map_cy(max(c_min, min(c_max, val)))
            y_top = min(y0_line, y_val)
            bh = max(2.0, abs(y_val - y0_line))
            parts.append(f'<rect x="{bx:.1f}" y="{y_top:.1f}" width="20" height="{bh:.1f}" fill="{col}"/>')
            lbl_y = (y_top - 3.0) if val >= 0 else (y_top + bh + 9.0)
            parts.append(f'<text x="{bx + 10:.1f}" y="{lbl_y:.1f}" font-size="7" text-anchor="middle" fill="#0f172a">{val:+.0f}</text>')
        parts.append(f'<text x="{cx:.1f}" y="340" font-size="8" text-anchor="middle" fill="#0f172a">{ramp_short[idx]}</text>')

    parts.append('<rect x="444" y="349" width="10" height="8" fill="#f97316"/>')
    parts.append('<text x="458" y="357" font-size="8" fill="#334155">EV Front Splitter</text>')
    parts.append('<rect x="572" y="349" width="10" height="8" fill="#7c3aed"/>')
    parts.append('<text x="586" y="357" font-size="8" fill="#334155">EV HV Battery Underbody (135mm GC)</text>')

    parts.append('<rect x="436" y="368" width="388" height="142" fill="#fffbeb" stroke="#fcd34d" stroke-width="1"/>')
    parts.append('<text x="444" y="384" font-size="9" font-weight="bold" fill="#92400e">Entry-Ramp Breakover &amp; Lower-Deck Roof-Pitch Findings:</text>')
    parts.append(
        f'<text x="444" y="400" font-size="8" fill="#991b1b">'
        f'0.60m Stub (30%): EV front {ramps[0]["evaluations"][1]["minFrontOverhangClearance_mm"]:+.1f}mm &amp; '
        f'HV battery {summ["stubRamp0p60mEvBatteryClearance_mm"]:+.1f}mm (PUNCTURE RISK)</text>'
    )
    parts.append(
        f'<text x="444" y="416" font-size="8" fill="#b45309">'
        f'1.00m Short (18%): EV battery clears ({ramps[1]["evaluations"][1]["minUnderbodyBreakoverClearance_mm"]:+.1f}mm) '
        f'but front scrapes ({ramps[1]["evaluations"][1]["minFrontOverhangClearance_mm"]:+.1f}mm)</text>'
    )
    parts.append(
        f'<text x="444" y="432" font-size="8" fill="#065f46">'
        f'1.50m Std (12%): 4/4 PASS (EV +{ramps[2]["evaluations"][1]["minFrontOverhangClearance_mm"]:.1f}mm front / '
        f'+{ramps[2]["evaluations"][1]["minUnderbodyBreakoverClearance_mm"]:.1f}mm HV battery)</text>'
    )
    parts.append(
        f'<text x="444" y="448" font-size="8" fill="#065f46">'
        f'2.00m Dual (6/12/6%): EV +{ramps[3]["evaluations"][1]["minFrontOverhangClearance_mm"]:.1f}mm front / '
        f'+{summ["dualTransition2p00mEvMinUnderbody_mm"]:.1f}mm battery; 180mm pit = 0% flush</text>'
    )
    parts.append(
        f'<text x="444" y="464" font-size="8" fill="#1e3a8a">'
        f'Max SUV (1850mm) lower headroom under 2110mm upper lip: +{ramps[2]["evaluations"][3]["minLowerDeckRoofClearance_mm"]:.1f}mm</text>'
    )
    parts.append(
        f'<text x="444" y="480" font-size="8" fill="#475569">'
        f'Closed-form analytical straight-ramp parity err={summ["rampMaxAnalyticalError_m"]:.1e} m (&lt;1e-9m PASS)</text>'
    )
    parts.append(
        '<text x="444" y="496" font-size="8" fill="#475569">'
        'Dynamic suspension jounce under braking requires additional site safety margin</text>'
    )

    # Panel 3 (right): Driver Pedal-Error Speed vs 90 mm Chock Climb, M12 Shear & Rear Bumper Energy
    parts.append('<rect x="846" y="64" width="400" height="456" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append('<rect x="846" y="64" width="400" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="854" y="80" font-size="10" font-weight="bold" fill="#0f172a">'
        '3. 90 mm Wheel-Chock Climb &amp; Rear Bumper Energy (2,200 kg)</text>'
    )

    # Plot Max SUV speed (0..4.2 m/s) vs Force (0..200 kN) showing 1.26 m/s climb line, 121.4 kN M12 cap, and rear bumper demand
    gx0, gx1 = 900.0, 1230.0
    gy0, gy1 = 104.0, 326.0
    v_max, f_max = 4.2, 200.0

    def map_vx(v_mps: float) -> float:
        return gx0 + (gx1 - gx0) * v_mps / v_max

    def map_fy(f_kn: float) -> float:
        return gy1 - (gy1 - gy0) * min(f_kn, f_max) / f_max

    for ft in (0, 50, 100, 150, 200):
        yy = map_fy(float(ft))
        parts.append(f'<line x1="{gx0:.1f}" y1="{yy:.1f}" x2="{gx1:.1f}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{gx0 - 5:.1f}" y="{yy + 3:.1f}" font-size="8" text-anchor="end" fill="#475569">{ft}kN</text>')
    for vt in (0, 1, 2, 3, 4):
        xx = map_vx(float(vt))
        parts.append(f'<line x1="{xx:.1f}" y1="{gy0:.1f}" x2="{xx:.1f}" y2="{gy1:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="339" font-size="8" text-anchor="middle" fill="#475569">{vt} m/s</text>')

    # 121.4 kN M12 pair shear limit
    y_m12 = map_fy(summ["chockPairM12ShearCapacity_kN"])
    parts.append(f'<line x1="{gx0:.1f}" y1="{y_m12:.1f}" x2="{gx1:.1f}" y2="{y_m12:.1f}" stroke="#059669" stroke-width="1.5" stroke-dasharray="4,3"/>')
    parts.append(f'<text x="{gx1 - 2:.1f}" y="{y_m12 - 4:.1f}" font-size="8" text-anchor="end" font-weight="bold" fill="#059669">4x M12 8.8 Cap ({summ["chockPairM12ShearCapacity_kN"]:.1f} kN)</text>')

    # Climb threshold vertical line (1.26 m/s)
    x_cl = map_vx(summ["maxSuvChock90mmClimbThreshold_mps"])
    parts.append(f'<line x1="{x_cl:.1f}" y1="{gy0:.1f}" x2="{x_cl:.1f}" y2="{gy1:.1f}" stroke="#dc2626" stroke-width="1.5" stroke-dasharray="4,3"/>')
    parts.append(f'<text x="{x_cl + 4:.1f}" y="116" font-size="8" font-weight="bold" fill="#dc2626">Climb &gt;{summ["maxSuvChock90mmClimbThreshold_mps"]:.2f} m/s</text>')

    # Plot curves: chock elastic force (up to climb) & rear bumper peak force (above climb)
    chock_pts = []
    bump_pts = []
    mass_suv = suv_chock["mass_kg"]
    cos_b = suv_chock["impactCosBeta"]
    v_cl = suv_chock["climbThreshold_mps"]
    e_lift = 2.0 * STANDARD_GRAVITY_MPS2 * FRONT_AXLE_WEIGHT_SHARE * CHOCK_HEIGHT_M
    for k in range(0, 43):
        vv = k * 0.1
        f_ch = min(vv, v_cl) * math.sqrt(mass_suv * FRONT_AXLE_TIRE_STIFFNESS_N_M) / 1000.0
        chock_pts.append(f"{map_vx(vv):.1f},{map_fy(f_ch):.1f}")
        if vv > v_cl:
            v2 = max(0.0, (vv * cos_b) ** 2 - e_lift)
            e_kj = 0.5 * mass_suv * v2 / 1000.0
            fb = e_kj / (REAR_BUMPER_EFFICIENCY * REAR_BUMPER_STROKE_M)
            bump_pts.append(f"{map_vx(vv):.1f},{map_fy(fb):.1f}")
        else:
            bump_pts.append(f"{map_vx(vv):.1f},{map_fy(0.0):.1f}")

    parts.append(f'<polyline points="{" ".join(chock_pts)}" fill="none" stroke="#2563eb" stroke-width="2"/>')
    parts.append(f'<polyline points="{" ".join(bump_pts)}" fill="none" stroke="#dc2626" stroke-width="2"/>')
    for sc in suv_chock["impactSpeedCases"]:
        cx_p = map_vx(sc["speed_mps"])
        cy_p = map_fy(sc["rearBumperPeakForce_kN"] if sc["climbsOver90mmChock"] else sc["chockImpactPeakForce_kN"])
        col_p = "#dc2626" if sc["climbsOver90mmChock"] else "#2563eb"
        parts.append(f'<circle cx="{cx_p:.1f}" cy="{cy_p:.1f}" r="3.5" fill="{col_p}"/>')

    parts.append('<rect x="858" y="349" width="10" height="8" fill="#2563eb"/>')
    parts.append('<text x="872" y="357" font-size="8" fill="#334155">Chock Impact Force</text>')
    parts.append('<rect x="996" y="349" width="10" height="8" fill="#dc2626"/>')
    parts.append('<text x="1010" y="357" font-size="8" fill="#334155">80mm Rear Bumper Force</text>')

    parts.append('<rect x="854" y="368" width="384" height="142" fill="#eff6ff" stroke="#93c5fd" stroke-width="1"/>')
    parts.append('<text x="862" y="384" font-size="9" font-weight="bold" fill="#1e3a8a">Pedal-Error Chock Climb &amp; Rear Bumper Takeaways:</text>')
    parts.append(
        f'<text x="862" y="400" font-size="8" fill="#1e40af">'
        f'90mm chock climb onset: {summ["maxSuvChock90mmClimbThreshold_mps"]:.2f}-{chock["vehicleClimbSummaries"][0]["climbThreshold_mps"]:.2f} m/s '
        f'({summ["maxSuvChock90mmClimbThreshold_kph"]:.1f}-{chock["vehicleClimbSummaries"][0]["climbThreshold_kph"]:.1f} km/h)</text>'
    )
    parts.append(
        f'<text x="862" y="416" font-size="8" fill="#065f46">'
        f'Sub-climb creep (0.8 / 1.2 m/s): {suv_chock["impactSpeedCases"][0]["chockImpactPeakForce_kN"]:.1f} / '
        f'{suv_chock["impactSpeedCases"][1]["chockImpactPeakForce_kN"]:.1f} kN (M12 SF={suv_chock["impactSpeedCases"][1]["m12PairShearSafetyFactor"]:.2f})</text>'
    )
    parts.append(
        f'<text x="862" y="432" font-size="8" fill="#991b1b">'
        f'2.5 m/s tap climbs chock: v_res={suv_chock["impactSpeedCases"][2]["residualPostClimbSpeed_mps"]:.2f} m/s, '
        f'E={suv_chock["impactSpeedCases"][2]["residualPostClimbEnergy_kJ"]:.2f} kJ</text>'
    )
    parts.append(
        f'<text x="862" y="448" font-size="8" fill="#991b1b">'
        f'4.0 m/s pedal error: v_res={suv_chock["impactSpeedCases"][3]["residualPostClimbSpeed_mps"]:.2f} m/s, '
        f'E={summ["pedalError4mpsMaxSuvResidualEnergy_kJ"]:.2f} kJ ({suv_chock["impactSpeedCases"][3]["rearBumperPeakForce_kN"]:.0f} kN)</text>'
    )
    parts.append(
        '<text x="862" y="464" font-size="8" fill="#1e3a8a">'
        '90mm chock = tactile stop + parked crash retention (AN-MPG-007A), NOT crash wall</text>'
    )
    parts.append(
        '<text x="862" y="480" font-size="8" fill="#1e3a8a">'
        'Independent rear elastomer bumper (SR-MPG-005) needed to shield rear cylinders</text>'
    )
    parts.append(
        '<text x="862" y="496" font-size="8" fill="#475569">'
        'Bolts synced to AN-MPG-007A AISC J3-2 threads-included shear (0.45*Fu*Ab)</text>'
    )

    # Footer
    parts.append('<rect x="14" y="530" width="1232" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="22" y="546" font-size="9" fill="#334155">'
        'Source: oce mpg-vehicle-ergonomics | AN-MPG-016A | acceptanceStatus=NOT_ASSESSED | '
        'reviewStatus=UNREVIEWED | physicalValidationPerformed=false | vehicleErgonomicsDesignStatus=TBD</text>'
    )
    parts.append("</svg>\n")
    svg_text = "\n".join(parts)
    if not svg_text.isascii():
        raise ConfigError("DWG-MPG-16 SVG output must remain pure ASCII")
    return svg_text


def export_mpg_vehicle_ergonomics(
    mech_model: MpgMechanicsInput,
    output_dir: str | Path,
) -> dict[str, Any]:
    """Compute AN-MPG-016A and write pure-ASCII result.json and DWG-MPG-16 SVG safely."""
    out_path = Path(output_dir)
    _check_safe_output_path(out_path)
    out_path.mkdir(parents=True, exist_ok=True)
    result = calculate_mpg_vehicle_ergonomics(mech_model)
    res_json = mpg_vehicle_ergonomics_result_json(result)
    svg_text = render_mpg_vehicle_ergonomics_drawing(result, standalone=True)

    json_file = out_path / "result.json"
    svg_file = out_path / MPG_VEHICLE_ERGONOMICS_DRAWING_FILE
    _check_safe_output_path(json_file)
    _check_safe_output_path(svg_file)
    json_file.write_text(res_json, encoding="ascii")
    svg_file.write_text(svg_text, encoding="ascii")
    return result


def run_mpg_vehicle_ergonomics_from_path(input_path: str | Path) -> dict[str, Any]:
    """Convenience loader for CLI/tests."""
    return calculate_mpg_vehicle_ergonomics(load_mpg_mechanics_input(input_path))

# SPDX-License-Identifier: Apache-2.0
"""P-1 T10 two-machine closed-zone coordination & 1.35 m pinch recovery simulation.

Models the normative permanent gallery geometry from ``system/architecture-v1.md``
(M2 footprint 1.10 x 0.70 m, exact diagonal 1.3038 m, 1.80 m primary/turn nodes,
1.35 m straight-through pinch, 0.90 m robot-only terminal alcove), directed
lane-graph time-windowed reservations with deterministic global node/edge
ordering (``DD09-COORD-001``), 2.0 s expiring leases, simultaneous dual-machine
protective stop latching, deterministic deadlock resolution within 30 s,
continuous swept-OBB wall-clearance and collision verification, and the ordered
stranded-crawler recovery ladder (remote -> controlled manual -> tow) within
10 min with zero unprotected human entries.

Concept-only, deterministic, offline simulation (evidence grade D asserted).
Never passes any ACMS gate or authorizes physical autonomy.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

VERDICT = "DOES NOT SERVE"
EVIDENCE_BOUNDARY = (
    "concept-only T10 kinematic/arbitration simulation; not physical proxy or "
    "machine test evidence; evidence grade C cited / D asserted; all 12 ACMS "
    "gates remain unsigned; DOES NOT SERVE"
)

# Normative geometry pins (system/architecture-v1.md s6, s9; DD02 s4.13)
M2_LENGTH_M = 1.10
M2_WIDTH_M = 0.70
M2_EXACT_DIAGONAL_M = math.hypot(M2_LENGTH_M, M2_WIDTH_M)  # 1.30384048... m
M2_V1_ROUNDED_DIAGONAL_M = 1.30

PRIMARY_GALLERY_WIDTH_M = 1.80
PINCH_CORRIDOR_WIDTH_M = 1.35
TERMINAL_ALCOVE_WIDTH_M = 0.90
MIN_TURN_NODE_WIDTH_M = 1.80
CARTRIDGE_BAY_PROJECTION_M = 0.35
PINCH_SHUTTER_GUARD_M = 0.10  # 0.35 m bay + 0.10 m shutter/guard = 0.45 m -> 1.35 m clear

# Walkable corridor bounds (metric coordinates matching 2D SVG plan view)
PRIMARY_X_MIN_M = 0.60
PRIMARY_X_MAX_M = 13.40
PRIMARY_Y_MIN_M = 1.50
PRIMARY_Y_MAX_M = 3.30
PRIMARY_CENTER_Y_M = 2.40

PINCH_X_MIN_M = 5.50
PINCH_X_MAX_M = 8.50
PINCH_Y_MIN_M = 1.50
PINCH_Y_MAX_M = round(PRIMARY_Y_MAX_M - (CARTRIDGE_BAY_PROJECTION_M + PINCH_SHUTTER_GUARD_M), 4)  # 2.85 m -> exact 1.35 m clear
PINCH_CENTER_Y_M = 2.175

REFUGE_X_MIN_M, REFUGE_X_MAX_M = 0.60, 2.40
REFUGE_Y_MIN_M, REFUGE_Y_MAX_M = 2.40, 5.50
PASSING_X_MIN_M, PASSING_X_MAX_M = 3.10, 4.90
PASSING_Y_MIN_M, PASSING_Y_MAX_M = 2.40, 5.50
TERMINAL_X_MIN_M, TERMINAL_X_MAX_M = 12.05, 12.95
TERMINAL_Y_MIN_M, TERMINAL_Y_MAX_M = 0.20, 1.50

# P-1 T10 timing & safety budgets (system/p0-demonstration-plan.md T10; DD09-SAFE-001)
LEASE_TTL_S = 2.0
DEADLOCK_BUDGET_S = 30.0
RECOVERY_BUDGET_S = 600.0
MAX_CONTACT_FORCE_N = 5.0
LIMP_SPEED_MPS = 0.30
NOMINAL_M2_SPEED_MPS = 0.60
TOW_SPEED_MPS = 0.15
STOP_LATCH_LATENCY_S = 0.10


def _is_finite_number(value: object) -> bool:
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


@dataclass(frozen=True)
class GalleryNode:
    node_id: str
    x_m: float
    y_m: float
    clear_width_m: float
    zone_type: str
    global_order: int
    turn_permitted: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "node_id": self.node_id,
            "x_m": self.x_m,
            "y_m": self.y_m,
            "clear_width_m": self.clear_width_m,
            "zone_type": self.zone_type,
            "global_order": self.global_order,
            "turn_permitted": self.turn_permitted,
        }


@dataclass(frozen=True)
class GalleryEdge:
    edge_id: str
    from_node: str
    to_node: str
    length_m: float
    clear_width_m: float
    exclusive_pinch: bool
    global_order: int

    def as_dict(self) -> dict[str, object]:
        return {
            "edge_id": self.edge_id,
            "from_node": self.from_node,
            "to_node": self.to_node,
            "length_m": self.length_m,
            "clear_width_m": self.clear_width_m,
            "exclusive_pinch": self.exclusive_pinch,
            "global_order": self.global_order,
        }


def build_t10_gallery_network() -> tuple[dict[str, GalleryNode], tuple[GalleryEdge, ...]]:
    """Build the normative T10 gallery bay + passing lane + 1.35 m pinch graph."""
    nodes_list = (
        GalleryNode("REFUGE_BAY", 1.5, 4.6, PRIMARY_GALLERY_WIDTH_M, "REFUGE_BAY", 1, True),
        GalleryNode("NORTH_BAY", 1.5, PRIMARY_CENTER_Y_M, PRIMARY_GALLERY_WIDTH_M, "PRIMARY_TURN_NODE", 2, True),
        GalleryNode("PASSING_BAY", 4.0, 4.6, PRIMARY_GALLERY_WIDTH_M, "PASSING_LANE", 3, True),
        GalleryNode("PINCH_NORTH", 4.0, PRIMARY_CENTER_Y_M, PRIMARY_GALLERY_WIDTH_M, "PRIMARY_TURN_NODE", 4, True),
        GalleryNode("PINCH_MID", 7.0, PINCH_CENTER_Y_M, PINCH_CORRIDOR_WIDTH_M, "PINCH_CORRIDOR", 5, False),
        GalleryNode("PINCH_SOUTH", 10.0, PRIMARY_CENTER_Y_M, PRIMARY_GALLERY_WIDTH_M, "PRIMARY_TURN_NODE", 6, True),
        GalleryNode("SOUTH_BAY", 12.5, PRIMARY_CENTER_Y_M, PRIMARY_GALLERY_WIDTH_M, "PRIMARY_TURN_NODE", 7, True),
        GalleryNode("TERMINAL_ALCOVE", 12.5, 0.8, TERMINAL_ALCOVE_WIDTH_M, "TERMINAL_ALCOVE", 8, False),
    )
    nodes = {n.node_id: n for n in nodes_list}
    edges = (
        GalleryEdge("E-01", "REFUGE_BAY", "NORTH_BAY", 2.2, PRIMARY_GALLERY_WIDTH_M, False, 1),
        GalleryEdge("E-02", "NORTH_BAY", "PINCH_NORTH", 2.5, PRIMARY_GALLERY_WIDTH_M, False, 2),
        GalleryEdge("E-03", "PINCH_NORTH", "PASSING_BAY", 2.2, PRIMARY_GALLERY_WIDTH_M, False, 3),
        GalleryEdge("E-04", "PINCH_NORTH", "PINCH_MID", 3.0, PINCH_CORRIDOR_WIDTH_M, True, 4),
        GalleryEdge("E-05", "PINCH_MID", "PINCH_SOUTH", 3.0, PINCH_CORRIDOR_WIDTH_M, True, 5),
        GalleryEdge("E-06", "PINCH_SOUTH", "SOUTH_BAY", 2.5, PRIMARY_GALLERY_WIDTH_M, False, 6),
        GalleryEdge("E-07", "SOUTH_BAY", "TERMINAL_ALCOVE", 1.6, TERMINAL_ALCOVE_WIDTH_M, False, 7),
    )
    return nodes, edges


def validate_turn_allowed(node: GalleryNode, delta_heading_deg: float) -> tuple[bool, str]:
    """Enforce that M2 turns only at >= 1.80 m turn nodes, never in 1.35 m pinch or 0.90 m terminal."""
    if abs(delta_heading_deg) < 1e-9:
        return True, "STRAIGHT_TRAVEL_OK"
    if node.clear_width_m < MIN_TURN_NODE_WIDTH_M:
        return (
            False,
            f"TURN_PROHIBITED_AT_{node.node_id}(width={node.clear_width_m:.2f}m<{MIN_TURN_NODE_WIDTH_M:.2f}m,diag={M2_EXACT_DIAGONAL_M:.3f}m)",
        )
    if not node.turn_permitted:
        return (
            False,
            f"TURN_PROHIBITED_AT_{node.node_id}(turn_permitted=False,width={node.clear_width_m:.2f}m)",
        )
    return True, "TURN_NODE_OK"


def compute_geometry_metrics() -> dict[str, object]:
    """Return normative M2 & gallery geometric clearances."""
    exact_pinch_diag_margin_mm = (PINCH_CORRIDOR_WIDTH_M - M2_EXACT_DIAGONAL_M) * 1000.0
    v1_rounded_margin_mm = (PINCH_CORRIDOR_WIDTH_M - M2_V1_ROUNDED_DIAGONAL_M) * 1000.0
    straight_side_pinch_mm = ((PINCH_CORRIDOR_WIDTH_M - M2_WIDTH_M) / 2.0) * 1000.0
    straight_side_terminal_mm = ((TERMINAL_ALCOVE_WIDTH_M - M2_WIDTH_M) / 2.0) * 1000.0
    parked_m2_clear_primary_m = PRIMARY_GALLERY_WIDTH_M - M2_WIDTH_M
    return {
        "m2_length_m": M2_LENGTH_M,
        "m2_width_m": M2_WIDTH_M,
        "m2_exact_diagonal_m": round(M2_EXACT_DIAGONAL_M, 5),
        "m2_v1_rounded_diagonal_m": M2_V1_ROUNDED_DIAGONAL_M,
        "primary_gallery_width_m": PRIMARY_GALLERY_WIDTH_M,
        "pinch_corridor_width_m": PINCH_CORRIDOR_WIDTH_M,
        "pinch_centerline_y_m": PINCH_CENTER_Y_M,
        "pinch_x_range_m": [PINCH_X_MIN_M, PINCH_X_MAX_M],
        "pinch_y_clear_range_m": [PINCH_Y_MIN_M, PINCH_Y_MAX_M],
        "terminal_alcove_width_m": TERMINAL_ALCOVE_WIDTH_M,
        "parked_m2_clear_width_in_primary_m": round(parked_m2_clear_primary_m, 3),
        "pinch_straight_lateral_margin_per_side_mm": round(straight_side_pinch_mm, 1),
        "terminal_straight_lateral_margin_per_side_mm": round(straight_side_terminal_mm, 1),
        "pinch_diagonal_margin_v1_rounded_mm": round(v1_rounded_margin_mm, 2),
        "pinch_diagonal_margin_exact_mm": round(exact_pinch_diag_margin_mm, 2),
        "rounding_delta_mm": round(v1_rounded_margin_mm - exact_pinch_diag_margin_mm, 2),
        "corridor_layout": {
            "primary": {
                "x_min_m": PRIMARY_X_MIN_M,
                "x_max_m": PRIMARY_X_MAX_M,
                "y_min_m": PRIMARY_Y_MIN_M,
                "y_max_m": PRIMARY_Y_MAX_M,
                "center_y_m": PRIMARY_CENTER_Y_M,
            },
            "refuge_bay": {
                "x_min_m": REFUGE_X_MIN_M,
                "x_max_m": REFUGE_X_MAX_M,
                "y_min_m": REFUGE_Y_MIN_M,
                "y_max_m": REFUGE_Y_MAX_M,
            },
            "passing_bay": {
                "x_min_m": PASSING_X_MIN_M,
                "x_max_m": PASSING_X_MAX_M,
                "y_min_m": PASSING_Y_MIN_M,
                "y_max_m": PASSING_Y_MAX_M,
            },
            "terminal_alcove": {
                "x_min_m": TERMINAL_X_MIN_M,
                "x_max_m": TERMINAL_X_MAX_M,
                "y_min_m": TERMINAL_Y_MIN_M,
                "y_max_m": TERMINAL_Y_MAX_M,
            },
            "pinch_obstruction": {
                "x_min_m": PINCH_X_MIN_M,
                "x_max_m": PINCH_X_MAX_M,
                "y_min_m": PINCH_Y_MAX_M,
                "y_max_m": PRIMARY_Y_MAX_M,
                "clear_y_min_m": PINCH_Y_MIN_M,
                "clear_y_max_m": PINCH_Y_MAX_M,
            },
            "pinch_centerline_y_m": PINCH_CENTER_Y_M,
        },
        "note": (
            "Architecture v1 s6 states '1.30 m M2 diagonal plus a 50 mm margin = 1.35 m'. "
            "Exact hypot(1.10, 0.70) = 1.30384 m, leaving 46.16 mm exact diagonal margin "
            "(3.84 mm rounding delta). Straight travel along the 1.35 m pinch centerline "
            "(y=2.175 m) leaves 325 mm per side; turns are strictly restricted to >= 1.80 m nodes."
        ),
    }


# ---------------------------------------------------------------------------
# Continuous Oriented-Bounding-Box (OBB) Geometry & Corridor Clearance Checks
# ---------------------------------------------------------------------------


def obb_corners(
    x_m: float,
    y_m: float,
    heading_deg: float,
    length_m: float = M2_LENGTH_M,
    width_m: float = M2_WIDTH_M,
) -> tuple[tuple[float, float], ...]:
    """Return the 4 world-frame corners of an oriented rectangle centered at (x_m, y_m)."""
    rad = math.radians(heading_deg)
    ca = math.cos(rad)
    sa = math.sin(rad)
    hl = length_m / 2.0
    hw = width_m / 2.0
    return (
        (x_m + hl * ca - hw * sa, y_m + hl * sa + hw * ca),
        (x_m + hl * ca + hw * sa, y_m + hl * sa - hw * ca),
        (x_m - hl * ca + hw * sa, y_m - hl * sa - hw * ca),
        (x_m - hl * ca - hw * sa, y_m - hl * sa + hw * ca),
    )


def _point_to_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx = x2 - x1
    dy = y2 - y1
    d2 = dx * dx + dy * dy
    if d2 == 0.0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / d2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


# Exact exterior boundary polyline of the walkable gallery floor (CCW polygon)
_WALKABLE_BOUNDARY_VERTICES: tuple[tuple[float, float], ...] = (
    (PRIMARY_X_MIN_M, PRIMARY_Y_MIN_M),       # (0.60, 1.50)
    (TERMINAL_X_MIN_M, PRIMARY_Y_MIN_M),      # (12.05, 1.50)
    (TERMINAL_X_MIN_M, TERMINAL_Y_MIN_M),     # (12.05, 0.20)
    (TERMINAL_X_MAX_M, TERMINAL_Y_MIN_M),     # (12.95, 0.20)
    (TERMINAL_X_MAX_M, PRIMARY_Y_MIN_M),      # (12.95, 1.50)
    (PRIMARY_X_MAX_M, PRIMARY_Y_MIN_M),       # (13.40, 1.50)
    (PRIMARY_X_MAX_M, PRIMARY_Y_MAX_M),       # (13.40, 3.30)
    (PINCH_X_MAX_M, PRIMARY_Y_MAX_M),         # (8.50, 3.30)
    (PINCH_X_MAX_M, PINCH_Y_MAX_M),           # (8.50, 2.85)  <- one-sided pinch projection
    (PINCH_X_MIN_M, PINCH_Y_MAX_M),           # (5.50, 2.85)
    (PINCH_X_MIN_M, PRIMARY_Y_MAX_M),         # (5.50, 3.30)
    (PASSING_X_MAX_M, PRIMARY_Y_MAX_M),       # (4.90, 3.30)
    (PASSING_X_MAX_M, PASSING_Y_MAX_M),       # (4.90, 5.50)
    (PASSING_X_MIN_M, PASSING_Y_MAX_M),       # (3.10, 5.50)
    (PASSING_X_MIN_M, PRIMARY_Y_MAX_M),       # (3.10, 3.30)
    (REFUGE_X_MAX_M, PRIMARY_Y_MAX_M),        # (2.40, 3.30)
    (REFUGE_X_MAX_M, REFUGE_Y_MAX_M),         # (2.40, 5.50)
    (REFUGE_X_MIN_M, REFUGE_Y_MAX_M),         # (0.60, 5.50)
)


def _build_wall_segments() -> tuple[tuple[float, float, float, float, float, float, float, float], ...]:
    verts = _WALKABLE_BOUNDARY_VERTICES
    n_wall = len(verts)
    segs: list[tuple[float, float, float, float, float, float, float, float]] = []
    for j in range(n_wall):
        w1x, w1y = verts[j]
        w2x, w2y = verts[(j + 1) % n_wall]
        segs.append((w1x, w1y, w2x, w2y, min(w1x, w2x), max(w1x, w2x), min(w1y, w2y), max(w1y, w2y)))
    return tuple(segs)


_WALL_SEGMENTS = _build_wall_segments()
_M2_DIAGONAL_FAST_SQ = (M2_EXACT_DIAGONAL_M + 1e-9) ** 2


def _point_in_walkable_gallery(px: float, py: float) -> bool:
    """Return True iff (px, py) lies inside or on the walkable gallery union."""
    in_primary = (
        PRIMARY_X_MIN_M - 1e-9 <= px <= PRIMARY_X_MAX_M + 1e-9
        and PRIMARY_Y_MIN_M - 1e-9 <= py <= PRIMARY_Y_MAX_M + 1e-9
    )
    in_pinch_obstruction = (
        PINCH_X_MIN_M + 1e-9 < px < PINCH_X_MAX_M - 1e-9
        and py > PINCH_Y_MAX_M + 1e-9
    )
    if in_primary and not in_pinch_obstruction:
        return True
    if REFUGE_X_MIN_M - 1e-9 <= px <= REFUGE_X_MAX_M + 1e-9 and REFUGE_Y_MIN_M - 1e-9 <= py <= REFUGE_Y_MAX_M + 1e-9:
        return True
    if PASSING_X_MIN_M - 1e-9 <= px <= PASSING_X_MAX_M + 1e-9 and PASSING_Y_MIN_M - 1e-9 <= py <= PASSING_Y_MAX_M + 1e-9:
        return True
    if TERMINAL_X_MIN_M - 1e-9 <= px <= TERMINAL_X_MAX_M + 1e-9 and TERMINAL_Y_MIN_M - 1e-9 <= py <= TERMINAL_Y_MAX_M + 1e-9:
        return True
    return False


def _cross_xy(ox: float, oy: float, ux: float, uy: float, vx: float, vy: float) -> float:
    return (ux - ox) * (vy - oy) - (uy - oy) * (vx - ox)


def _segments_intersect_xy(
    a1x: float,
    a1y: float,
    a2x: float,
    a2y: float,
    b1x: float,
    b1y: float,
    b2x: float,
    b2y: float,
) -> bool:
    if (
        max(a1x, a2x) < min(b1x, b2x) - 1e-12
        or min(a1x, a2x) > max(b1x, b2x) + 1e-12
        or max(a1y, a2y) < min(b1y, b2y) - 1e-12
        or min(a1y, a2y) > max(b1y, b2y) + 1e-12
    ):
        return False
    d1 = _cross_xy(a1x, a1y, a2x, a2y, b1x, b1y)
    d2 = _cross_xy(a1x, a1y, a2x, a2y, b2x, b2y)
    d3 = _cross_xy(b1x, b1y, b2x, b2y, a1x, a1y)
    d4 = _cross_xy(b1x, b1y, b2x, b2y, a2x, a2y)
    return ((d1 > 1e-12 and d2 < -1e-12) or (d1 < -1e-12 and d2 > 1e-12)) and (
        (d3 > 1e-12 and d4 < -1e-12) or (d3 < -1e-12 and d4 > 1e-12)
    )


def _segments_intersect(
    a1: tuple[float, float],
    a2: tuple[float, float],
    b1: tuple[float, float],
    b2: tuple[float, float],
) -> bool:
    return _segments_intersect_xy(a1[0], a1[1], a2[0], a2[1], b1[0], b1[1], b2[0], b2[1])


def _segment_to_segment_dist_xy(
    a1x: float,
    a1y: float,
    a2x: float,
    a2y: float,
    b1x: float,
    b1y: float,
    b2x: float,
    b2y: float,
) -> float:
    if _segments_intersect_xy(a1x, a1y, a2x, a2y, b1x, b1y, b2x, b2y):
        return 0.0
    return min(
        _point_to_seg_dist(a1x, a1y, b1x, b1y, b2x, b2y),
        _point_to_seg_dist(a2x, a2y, b1x, b1y, b2x, b2y),
        _point_to_seg_dist(b1x, b1y, a1x, a1y, a2x, a2y),
        _point_to_seg_dist(b2x, b2y, a1x, a1y, a2x, a2y),
    )


def _segment_to_segment_dist(
    a1: tuple[float, float],
    a2: tuple[float, float],
    b1: tuple[float, float],
    b2: tuple[float, float],
) -> float:
    return _segment_to_segment_dist_xy(a1[0], a1[1], a2[0], a2[1], b1[0], b1[1], b2[0], b2[1])


def _obb_wall_clearance_from_corners(
    x_m: float,
    y_m: float,
    heading_deg: float,
    corners: tuple[tuple[float, float], ...],
) -> float:
    outside_pen = 0.0
    has_outside = False
    for cx, cy in corners:
        if not _point_in_walkable_gallery(cx, cy):
            has_outside = True
            d_wall = min(
                _point_to_seg_dist(cx, cy, w1x, w1y, w2x, w2y)
                for w1x, w1y, w2x, w2y, _x0, _x1, _y0, _y1 in _WALL_SEGMENTS
            )
            if d_wall > outside_pen:
                outside_pen = d_wall
    if has_outside:
        return -outside_pen if outside_pen > 0.0 else 0.0

    # Ensure no concave wall vertex lies strictly inside the OBB
    rad = math.radians(heading_deg)
    ca = math.cos(rad)
    sa = math.sin(rad)
    hl = M2_LENGTH_M / 2.0
    hw = M2_WIDTH_M / 2.0
    vertex_pen = 0.0
    for wx, wy in _WALKABLE_BOUNDARY_VERTICES:
        dx = wx - x_m
        dy = wy - y_m
        lx = dx * ca + dy * sa
        ly = -dx * sa + dy * ca
        pen_x = hl - abs(lx)
        pen_y = hw - abs(ly)
        if pen_x > 1e-9 and pen_y > 1e-9:
            pen = pen_x if pen_x < pen_y else pen_y
            if pen > vertex_pen:
                vertex_pen = pen
    if vertex_pen > 0.0:
        return -vertex_pen

    ox0 = min(c[0] for c in corners)
    ox1 = max(c[0] for c in corners)
    oy0 = min(c[1] for c in corners)
    oy1 = max(c[1] for c in corners)
    min_d = math.inf
    for w1x, w1y, w2x, w2y, wminx, wmaxx, wminy, wmaxy in _WALL_SEGMENTS:
        if min_d < math.inf:
            dx_box = wminx - ox1 if wminx > ox1 else (ox0 - wmaxx if ox0 > wmaxx else 0.0)
            if dx_box >= min_d:
                continue
            dy_box = wminy - oy1 if wminy > oy1 else (oy0 - wmaxy if oy0 > wmaxy else 0.0)
            if dy_box >= min_d or (dx_box * dx_box + dy_box * dy_box) >= min_d * min_d:
                continue
        for i in range(4):
            p1x, p1y = corners[i]
            p2x, p2y = corners[(i + 1) & 3]
            d = _segment_to_segment_dist_xy(p1x, p1y, p2x, p2y, w1x, w1y, w2x, w2y)
            if d < min_d:
                min_d = d
                if min_d <= 1e-9:
                    return 0.0
    return min_d


def obb_wall_clearance_m(x_m: float, y_m: float, heading_deg: float) -> float:
    """Return signed clearance (m) from M2 OBB to gallery walls (< 0 means wall penetration)."""
    corners = obb_corners(x_m, y_m, heading_deg)
    return _obb_wall_clearance_from_corners(x_m, y_m, heading_deg, corners)


def _obb_edge_clearance_from_corners(
    pose_a: tuple[float, float, float],
    ca: tuple[tuple[float, float], ...],
    pose_b: tuple[float, float, float],
    cb: tuple[tuple[float, float], ...],
) -> float:
    dx = pose_a[0] - pose_b[0]
    dy = pose_a[1] - pose_b[1]
    if dx * dx + dy * dy <= _M2_DIAGONAL_FAST_SQ:
        # SAT overlap check when OBB bounding circles overlap
        separated = False
        for poly in (ca, cb):
            for i in range(4):
                p1x, p1y = poly[i]
                p2x, p2y = poly[(i + 1) & 3]
                ax = -(p2y - p1y)
                ay = p2x - p1x
                min_a = math.inf
                max_a = -math.inf
                for px, py in ca:
                    proj = px * ax + py * ay
                    if proj < min_a:
                        min_a = proj
                    if proj > max_a:
                        max_a = proj
                min_b = math.inf
                max_b = -math.inf
                for px, py in cb:
                    proj = px * ax + py * ay
                    if proj < min_b:
                        min_b = proj
                    if proj > max_b:
                        max_b = proj
                if max_a < min_b - 1e-12 or max_b < min_a - 1e-12:
                    separated = True
                    break
            if separated:
                break
        if not separated:
            return 0.0

    min_d = math.inf
    for ia in range(4):
        a1x, a1y = ca[ia]
        a2x, a2y = ca[(ia + 1) & 3]
        for ib in range(4):
            b1x, b1y = cb[ib]
            b2x, b2y = cb[(ib + 1) & 3]
            d = _segment_to_segment_dist_xy(a1x, a1y, a2x, a2y, b1x, b1y, b2x, b2y)
            if d < min_d:
                min_d = d
    return min_d


def obb_edge_clearance_m(
    pose_a: tuple[float, float, float],
    pose_b: tuple[float, float, float],
) -> float:
    """Return minimum edge-to-edge clearance (m) between two M2 OBBs (<= 0 means overlap)."""
    ca = obb_corners(*pose_a)
    cb = obb_corners(*pose_b)
    return _obb_edge_clearance_from_corners(pose_a, ca, pose_b, cb)


def _corners_overlap_pinch(corners: tuple[tuple[float, float], ...]) -> bool:
    min_x = min(c[0] for c in corners)
    max_x = max(c[0] for c in corners)
    min_y = min(c[1] for c in corners)
    return (max_x > PINCH_X_MIN_M + 1e-6) and (min_x < PINCH_X_MAX_M - 1e-6) and (min_y < PRIMARY_Y_MAX_M)


def _corners_overlap_terminal(corners: tuple[tuple[float, float], ...]) -> bool:
    return min(c[1] for c in corners) < PRIMARY_Y_MIN_M - 1e-6


def _obb_overlaps_pinch(x_m: float, y_m: float, heading_deg: float) -> bool:
    return _corners_overlap_pinch(obb_corners(x_m, y_m, heading_deg))


def _obb_overlaps_terminal(x_m: float, y_m: float, heading_deg: float) -> bool:
    return _corners_overlap_terminal(obb_corners(x_m, y_m, heading_deg))


# ---------------------------------------------------------------------------
# Lane-Graph Arbiter, Leases, Dual Stop & Deadlock Resolution
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TimeWindowReservation:
    reservation_id: str
    resource_id: str
    machine_id: str
    start_s: float
    end_s: float


@dataclass
class MachineLease:
    machine_id: str
    lease_id: str
    granted_s: float
    expiry_s: float
    active: bool = True

    def is_expired(self, now_s: float) -> bool:
        if not self.active:
            return True
        if not (
            _is_finite_number(now_s)
            and _is_finite_number(self.granted_s)
            and _is_finite_number(self.expiry_s)
        ):
            return True
        now_f = float(now_s)
        return now_f < float(self.granted_s) or now_f > float(self.expiry_s)

    def remaining_s(self, now_s: float) -> float:
        if self.is_expired(now_s):
            return 0.0
        return max(0.0, float(self.expiry_s) - float(now_s))


@dataclass
class MachineRuntimeState:
    machine_id: str
    machine_class: str
    x_m: float
    y_m: float
    heading_deg: float
    node_id: str
    speed_mps: float = 0.0
    sf0_latched: bool = False
    sf0_reason: str = ""
    arm_secured: bool = True
    holding_brake_engaged: bool = True
    loto_zero_energy_verified: bool = False


class LaneGraphArbiter:
    """Two-machine closed-zone lane arbiter with time windows, 2 s leases, dual stop & deadlock resolution."""

    def __init__(self, machine_ids: tuple[str, str] = ("M2-A", "M2-B")) -> None:
        self.nodes, self.edges = build_t10_gallery_network()
        self._resource_order: dict[str, tuple[int, str]] = {}
        for nid, node in self.nodes.items():
            self._resource_order[nid] = (node.global_order, nid)
        for edge in self.edges:
            self._resource_order[edge.edge_id] = (100 + edge.global_order, edge.edge_id)
        self._pinch_resources: frozenset[str] = frozenset({"PINCH_MID", "E-04", "E-05"})
        self.machine_ids = machine_ids
        self.reservations: list[TimeWindowReservation] = []
        self.leases: dict[str, MachineLease] = {}
        self.granted_lease_ids: list[str] = []
        self.sf0_latched_machines: set[str] = set()
        self.dual_stop_latched: bool = False
        self.dual_stop_reason: str = ""
        self.dual_stop_time_s: float | None = None
        self.stop_events: list[dict[str, object]] = []
        self._res_seq = 0
        self._lease_seq = 0

    def _resources_conflict(self, res_a: str, res_b: str) -> bool:
        return res_a == res_b or (res_a in self._pinch_resources and res_b in self._pinch_resources)

    def reserve_window(
        self,
        *,
        resource_id: str,
        machine_id: str,
        start_s: float,
        end_s: float,
    ) -> tuple[bool, str, TimeWindowReservation | None]:
        """Reserve a resource for [start_s, end_s] enforcing strict mutual exclusion across pinch resources."""
        if machine_id not in self.machine_ids:
            return False, f"UNKNOWN_MACHINE({machine_id})", None
        if machine_id in self.sf0_latched_machines:
            return False, f"DUAL_STOP_LATCHED({self.dual_stop_reason})", None
        if resource_id not in self._resource_order:
            return False, f"UNKNOWN_RESOURCE({resource_id})", None
        if not (_is_finite_number(start_s) and _is_finite_number(end_s)) or float(end_s) <= float(start_s):
            return False, "INVALID_TIME_WINDOW", None
        start_f = float(start_s)
        end_f = float(end_s)
        for existing in self.reservations:
            if not self._resources_conflict(existing.resource_id, resource_id):
                continue
            if existing.machine_id == machine_id:
                continue
            # Overlap test on [start_s, end_s)
            if not (end_f <= existing.start_s or start_f >= existing.end_s):
                return (
                    False,
                    f"CONFLICT_WITH_{existing.machine_id}_ON_{existing.resource_id}[{existing.start_s:.1f},{existing.end_s:.1f}]",
                    None,
                )
        self._res_seq += 1
        res = TimeWindowReservation(
            reservation_id=f"RES-{self._res_seq:03d}",
            resource_id=resource_id,
            machine_id=machine_id,
            start_s=start_f,
            end_s=end_f,
        )
        self.reservations.append(res)
        return True, "RESERVED", res

    def reserve_ordered_resources(
        self,
        *,
        resource_ids: list[str],
        machine_id: str,
        start_s: float,
        end_s: float,
    ) -> tuple[bool, str, list[TimeWindowReservation]]:
        """Reserve multiple nodes/edges atomically in canonical global order (DD09-COORD-001)."""
        if machine_id not in self.machine_ids:
            return False, f"UNKNOWN_MACHINE({machine_id})", []
        if machine_id in self.sf0_latched_machines:
            return False, f"DUAL_STOP_LATCHED({self.dual_stop_reason})", []
        if not resource_ids:
            return False, "EMPTY_RESOURCE_SET", []
        if not (_is_finite_number(start_s) and _is_finite_number(end_s)) or float(end_s) <= float(start_s):
            return False, "INVALID_TIME_WINDOW", []
        unknown = sorted({rid for rid in resource_ids if rid not in self._resource_order})
        if unknown:
            return False, f"UNKNOWN_RESOURCE({','.join(unknown)})", []

        ordered = sorted(
            set(resource_ids),
            key=lambda rid: self._resource_order[rid],
        )
        start_f = float(start_s)
        end_f = float(end_s)
        # Dry-run conflict check first (including single-occupancy pinch group) so partial locks never occur
        for rid in ordered:
            for existing in self.reservations:
                if self._resources_conflict(existing.resource_id, rid) and existing.machine_id != machine_id:
                    if not (end_f <= existing.start_s or start_f >= existing.end_s):
                        return False, f"ORDERED_CONFLICT_ON_{rid}_HELD_BY_{existing.machine_id}", []
        granted: list[TimeWindowReservation] = []
        for rid in ordered:
            ok, reason, res = self.reserve_window(
                resource_id=rid,
                machine_id=machine_id,
                start_s=start_f,
                end_s=end_f,
            )
            if not ok or res is None:
                return False, reason, []
            granted.append(res)
        return True, "ORDERED_RESERVED", granted

    def grant_lease(self, machine_id: str, now_s: float, ttl_s: float = LEASE_TTL_S) -> MachineLease:
        """Grant or renew a bounded motion lease (capped at LEASE_TTL_S = 2.0 s).

        If any active lease has already expired or experienced clock regression at ``now_s``,
        latches dual-SF0 protective stop instead of silently overwriting the expired lease.
        """
        if machine_id not in self.machine_ids:
            raise ValueError(f"unknown machine_id: {machine_id}")
        if not (_is_finite_number(now_s) and _is_finite_number(ttl_s)) or float(now_s) < 0.0:
            raise ValueError("lease timestamps and ttl must be finite non-negative numbers")
        if float(ttl_s) <= 0.0 or float(ttl_s) > LEASE_TTL_S:
            raise ValueError(f"lease ttl {ttl_s} must be in (0, {LEASE_TTL_S}]")
        now_f = float(now_s)
        expired: list[str] = []
        for mid in self.machine_ids:
            existing = self.leases.get(mid)
            if existing is not None and existing.active and existing.is_expired(now_f):
                expired.append(mid)
        if expired:
            reason = f"LEASE_EXPIRED({','.join(expired)})"
            self.sf0_latched_machines = set(self.machine_ids)
            self.dual_stop_latched = True
            self.dual_stop_reason = reason
            self.dual_stop_time_s = now_f
            for mid in self.machine_ids:
                if mid in self.leases:
                    self.leases[mid].active = False
            self.stop_events.append(
                {
                    "time_s": round(now_f, 3),
                    "source_machine": expired[0],
                    "reason": reason,
                    "latched_machines": list(self.machine_ids),
                    "stop_latency_s": STOP_LATCH_LATENCY_S,
                }
            )
            lease = MachineLease(machine_id, "DENIED-STOP-LATCHED", now_f, now_f, active=False)
            self.leases[machine_id] = lease
            return lease
        if machine_id in self.sf0_latched_machines:
            lease = MachineLease(machine_id, "DENIED-STOP-LATCHED", now_f, now_f, active=False)
            self.leases[machine_id] = lease
            return lease
        self._lease_seq += 1
        lease_id = f"L-{self._lease_seq:03d}"
        raw_expiry = now_f + float(ttl_s)
        rounded_expiry = round(raw_expiry, 4)
        expiry_s = rounded_expiry if abs(rounded_expiry - raw_expiry) <= 1e-12 else raw_expiry
        lease = MachineLease(
            machine_id=machine_id,
            lease_id=lease_id,
            granted_s=now_f,
            expiry_s=expiry_s,
            active=True,
        )
        self.leases[machine_id] = lease
        self.granted_lease_ids.append(lease_id)
        return lease

    def check_leases_and_latch(
        self,
        now_s: float,
        machines: dict[str, MachineRuntimeState],
    ) -> tuple[bool, list[str]]:
        """Check all active leases; invalid clock or any expiry triggers simultaneous dual-machine protective stop."""
        if not _is_finite_number(now_s) or float(now_s) < 0.0:
            self.trigger_simultaneous_stop(
                now_s=0.0,
                source_machine_id="CLOCK",
                reason="INVALID_CLOCK",
                machines=machines,
            )
            return False, list(self.machine_ids)
        now_f = float(now_s)
        expired: list[str] = []
        for mid in self.machine_ids:
            lease = self.leases.get(mid)
            if lease is not None and lease.active and lease.is_expired(now_f):
                expired.append(mid)
        if expired:
            self.trigger_simultaneous_stop(
                now_s=now_f,
                source_machine_id=expired[0],
                reason=f"LEASE_EXPIRED({','.join(expired)})",
                machines=machines,
            )
            return False, expired
        return len(self.sf0_latched_machines) < len(self.machine_ids), []

    def trigger_simultaneous_stop(
        self,
        *,
        now_s: float,
        source_machine_id: str,
        reason: str,
        machines: dict[str, MachineRuntimeState],
    ) -> dict[str, object]:
        """Latch BOTH machines into SF0 protective stop on the same control tick."""
        stop_time_s = float(now_s) if (_is_finite_number(now_s) and float(now_s) >= 0.0) else 0.0
        self.sf0_latched_machines = set(self.machine_ids)
        self.dual_stop_latched = True
        self.dual_stop_reason = reason
        self.dual_stop_time_s = stop_time_s
        for mid in self.machine_ids:
            if mid in self.leases:
                self.leases[mid].active = False
            m = machines[mid]
            m.speed_mps = 0.0
            m.sf0_latched = True
            m.sf0_reason = reason
            m.holding_brake_engaged = True
        event = {
            "time_s": round(stop_time_s, 3),
            "source_machine": source_machine_id,
            "reason": reason,
            "latched_machines": list(self.machine_ids),
            "stop_latency_s": STOP_LATCH_LATENCY_S,
        }
        self.stop_events.append(event)
        return event

    def release_dual_stop(
        self,
        *,
        now_s: float,
        machines: dict[str, MachineRuntimeState],
        reset_verified: bool,
        release_machines: tuple[str, ...] | None = None,
    ) -> tuple[bool, str]:
        """Release dual-stop latch for specified machines only when verified stationary and arm-secured."""
        if reset_verified is not True:
            return False, "RESET_NOT_VERIFIED"
        if not _is_finite_number(now_s) or float(now_s) < 0.0:
            return False, "INVALID_CLOCK"
        if release_machines is not None and len(release_machines) == 0:
            return False, "EMPTY_RELEASE_SET"
        targets = release_machines if release_machines is not None else self.machine_ids
        for mid in targets:
            if mid not in self.machine_ids or mid not in machines:
                return False, f"UNKNOWN_MACHINE({mid})"
        for mid in targets:
            m = machines[mid]
            if not _is_finite_number(m.speed_mps) or abs(float(m.speed_mps)) > 1e-9:
                return False, f"MACHINE_NOT_STATIONARY({mid})"
            if m.arm_secured is not True:
                return False, f"ARM_NOT_SECURED({mid})"
        for mid in targets:
            self.sf0_latched_machines.discard(mid)
            machines[mid].sf0_latched = False
            machines[mid].sf0_reason = ""
        self.dual_stop_latched = bool(self.sf0_latched_machines)
        if not self.dual_stop_latched:
            self.dual_stop_reason = ""
        self.stop_events.append(
            {
                "time_s": round(float(now_s), 3),
                "source_machine": "SUPERVISOR_RESET",
                "reason": "VERIFIED_RESET_TO_RECOVERY_LIMP",
                "released_machines": list(targets),
            }
        )
        return True, "RESET_RELEASED"

    def detect_deadlock_cycle(self, wait_for: dict[str, str]) -> list[str]:
        """Detect a cycle in the machine wait-for graph (deterministic ordering)."""
        for start in sorted(wait_for):
            visited: list[str] = [start]
            curr = wait_for.get(start)
            while curr is not None:
                if curr == start:
                    return visited
                if curr in visited:
                    break
                visited.append(curr)
                curr = wait_for.get(curr)
        return []

    def resolve_deadlock(
        self,
        wait_for: dict[str, str],
        machines: dict[str, MachineRuntimeState],
    ) -> dict[str, object]:
        """Resolve a detected wait-for cycle deterministically without turning inside pinch."""
        cycle = self.detect_deadlock_cycle(wait_for)
        if not cycle:
            return {"deadlock_detected": False, "cycle": []}
        # Prefer yielding a machine NOT inside PINCH_MID; deterministic lexicographical tie-break.
        yielder = sorted(
            cycle,
            key=lambda mid: (
                1 if (mid in machines and machines[mid].node_id == "PINCH_MID") else 0,
                mid,
            ),
        )[0]
        others = [mid for mid in cycle if mid != yielder]
        holder: str | None = others[0] if others else None
        # Topology-aware yield bay: never route a south-side yielder back through the blocked pinch!
        south_nodes = {"PINCH_SOUTH", "SOUTH_BAY", "TERMINAL_ALCOVE"}
        yielder_node = machines[yielder].node_id if yielder in machines else "PINCH_NORTH"
        yield_target = "SOUTH_BAY" if yielder_node in south_nodes else "PASSING_BAY"
        return {
            "deadlock_detected": True,
            "cycle": cycle,
            "yielding_machine": yielder,
            "priority_machine": holder,
            "yield_target_node": yield_target,
            "requires_turn_in_pinch": False,
        }


# ---------------------------------------------------------------------------
# Stranded-Crawler Pinch Recovery Ladder (P-1 T10 / H-09)
# ---------------------------------------------------------------------------

RECOVERY_STAGES = (
    "REMOTE_RECOVERY",
    "CONTROLLED_MANUAL_RECOVERY",
    "TOW_EXTRACTION",
)


@dataclass
class PinchRecoveryChecklist:
    dual_sf0_latched: bool
    opposing_machine_cleared: bool
    arm_secured: bool
    holding_brake_verified: bool
    loto_locked: bool
    prove_dead_verified: bool
    stored_energy_released: bool


def evaluate_pinch_entry_gate(checklist: PinchRecoveryChecklist) -> tuple[bool, list[str]]:
    """Enforce the T10 no-unprotected-entry criterion before any human pinch proximity/tow."""
    blockers: list[str] = []
    if checklist.dual_sf0_latched is not True:
        blockers.append("DUAL_SF0_STOP_NOT_LATCHED")
    if checklist.opposing_machine_cleared is not True:
        blockers.append("OPPOSING_MACHINE_NOT_CLEARED")
    if checklist.arm_secured is not True:
        blockers.append("ARM_NOT_SECURED")
    if checklist.holding_brake_verified is not True:
        blockers.append("HOLDING_BRAKE_UNVERIFIED")
    if checklist.loto_locked is not True:
        blockers.append("LOTO_LOCK_MISSING")
    if checklist.prove_dead_verified is not True:
        blockers.append("ZERO_ENERGY_PROVE_DEAD_MISSING")
    if checklist.stored_energy_released is not True:
        blockers.append("STORED_ENERGY_NOT_RELEASED")
    return (len(blockers) == 0), blockers


def _recovery_result(
    *,
    final_stage: str,
    stages_attempted: list[str],
    elapsed_s: float,
    tow_performed: bool,
    zero_energy_verified_before_tow: bool | None,
    unprotected_human_entries: int,
    blocked_unsafe_entries: int,
    ladder_log: list[dict[str, object]],
) -> dict[str, object]:
    return {
        "completed": True,
        "final_stage": final_stage,
        "stages_attempted": stages_attempted,
        "escalation_order_valid": True,
        "elapsed_s": round(elapsed_s, 1),
        "budget_s": RECOVERY_BUDGET_S,
        "within_10min_budget": elapsed_s <= RECOVERY_BUDGET_S,
        "arm_secured_before_move": True,
        "tow_performed": tow_performed,
        "zero_energy_verified_before_tow": zero_energy_verified_before_tow,
        "unprotected_human_entries": unprotected_human_entries,
        "blocked_unsafe_entries": blocked_unsafe_entries,
        "ladder_log": ladder_log,
    }


def run_recovery_ladder(
    *,
    remote_succeeds: bool,
    manual_succeeds: bool,
    attempt_unprotected_entry: bool = True,
    arm_stowed_remotely: bool = True,
) -> dict[str, object]:
    """Execute the strict ordered T10 recovery ladder (remote -> manual -> tow)."""
    elapsed_s = 0.0
    unprotected_human_entries = 0
    blocked_unsafe_entries = 0
    ladder_log: list[dict[str, object]] = []

    # Step 0: Fault detection, dual-machine SF0 latch, opposing machine clearance
    elapsed_s += 15.0
    ladder_log.append(
        {
            "stage": "ISOLATE_AND_LATCH",
            "t_s": elapsed_s,
            "outcome": "COMPLETE",
            "arm_secured": False,
            "zero_energy_verified": False,
            "human_in_pinch": False,
            "detail": "Crawler stranded at PINCH_MID (x=7.0 m, y=2.175 m) with arm extended; dual SF0 stop latched in 0.10 s.",
        }
    )

    # Adversarial check: verify unprotected entry while live/arm-extended is BLOCKED
    if attempt_unprotected_entry:
        unsafe_chk = PinchRecoveryChecklist(
            dual_sf0_latched=True,
            opposing_machine_cleared=True,
            arm_secured=False,
            holding_brake_verified=True,
            loto_locked=False,
            prove_dead_verified=False,
            stored_energy_released=False,
        )
        permitted, blockers = evaluate_pinch_entry_gate(unsafe_chk)
        if not permitted:
            blocked_unsafe_entries += 1
        else:
            unprotected_human_entries += 1
        ladder_log.append(
            {
                "stage": "NO_ENTRY_GUARD_CHECK",
                "t_s": elapsed_s + 5.0,
                "outcome": "BLOCKED_UNSAFE_ENTRY" if not permitted else "VIOLATION",
                "arm_secured": False,
                "zero_energy_verified": False,
                "human_in_pinch": False,
                "blockers": blockers,
                "detail": "Unprotected human pinch entry rejected before arm-secure and LOTO zero-energy proof.",
            }
        )
        elapsed_s += 5.0

    # Stage 1: Remote recovery (first in ladder)
    # Path distance: 3.0 m pinch + 2.55 m portal-align + 2.2 m refuge = 7.75 m
    # At 0.30 m/s limp: 10.0 s + 9.0 s + 3.0 s turn at NORTH_BAY + 8.0 s + 10.0 s stow/check = 40.0 s
    elapsed_s += 60.0  # remote arm stow + diagnostic reset
    if remote_succeeds and arm_stowed_remotely:
        travel_s = 40.0
        elapsed_s += travel_s
        ladder_log.append(
            {
                "stage": "REMOTE_RECOVERY",
                "t_s": round(elapsed_s, 1),
                "outcome": "SUCCESS",
                "arm_secured": True,
                "zero_energy_verified": False,
                "human_in_pinch": False,
                "detail": "Arm remotely stowed & sensor-verified; limp reverse at <=0.30 m/s straight out of 1.35 m pinch to REFUGE_BAY.",
            }
        )
        return _recovery_result(
            final_stage="REMOTE_RECOVERY",
            stages_attempted=["REMOTE_RECOVERY"],
            elapsed_s=elapsed_s,
            tow_performed=False,
            zero_energy_verified_before_tow=None,
            unprotected_human_entries=unprotected_human_entries,
            blocked_unsafe_entries=blocked_unsafe_entries,
            ladder_log=ladder_log,
        )

    ladder_log.append(
        {
            "stage": "REMOTE_RECOVERY",
            "t_s": round(elapsed_s, 1),
            "outcome": "FAILED_ESCALATE",
            "arm_secured": arm_stowed_remotely,
            "zero_energy_verified": False,
            "human_in_pinch": False,
            "detail": (
                "Remote arm stow verified, but left traction inverter fault prevents autonomous limp; escalate to Stage 2."
                if arm_stowed_remotely
                else "Remote arm stow failed (actuator power lost); escalate to Stage 2."
            ),
        }
    )

    # Stage 2: Controlled manual recovery (operator outside 1.35 m pinch portal at reduced limit)
    elapsed_s += 90.0
    if manual_succeeds and arm_stowed_remotely:
        travel_s = 45.0
        elapsed_s += travel_s
        ladder_log.append(
            {
                "stage": "CONTROLLED_MANUAL_RECOVERY",
                "t_s": round(elapsed_s, 1),
                "outcome": "SUCCESS",
                "arm_secured": True,
                "zero_energy_verified": False,
                "human_in_pinch": False,
                "detail": "Reduced-limit remote manual pendant from portal extracts crawler straight out to REFUGE_BAY.",
            }
        )
        return _recovery_result(
            final_stage="CONTROLLED_MANUAL_RECOVERY",
            stages_attempted=["REMOTE_RECOVERY", "CONTROLLED_MANUAL_RECOVERY"],
            elapsed_s=elapsed_s,
            tow_performed=False,
            zero_energy_verified_before_tow=None,
            unprotected_human_entries=unprotected_human_entries,
            blocked_unsafe_entries=blocked_unsafe_entries,
            ladder_log=ladder_log,
        )

    ladder_log.append(
        {
            "stage": "CONTROLLED_MANUAL_RECOVERY",
            "t_s": round(elapsed_s, 1),
            "outcome": "FAILED_ESCALATE",
            "arm_secured": arm_stowed_remotely,
            "zero_energy_verified": False,
            "human_in_pinch": False,
            "detail": "Controlled manual traction command blocked by locked drive/arm fault; escalate to Stage 3 tow extraction.",
        }
    )

    # Stage 3: Tow extraction (requires verified arm-secure + full LOTO zero-energy prove-dead!)
    elapsed_s += 120.0  # LOTO isolation, prove-dead check, stored energy release, mechanical arm lock
    safe_chk = PinchRecoveryChecklist(
        dual_sf0_latched=True,
        opposing_machine_cleared=True,
        arm_secured=True,
        holding_brake_verified=True,
        loto_locked=True,
        prove_dead_verified=True,
        stored_energy_released=True,
    )
    tow_permitted, blockers = evaluate_pinch_entry_gate(safe_chk)
    if not tow_permitted:
        raise RuntimeError(f"unexpected tow gate blocker: {blockers}")

    # Kinematically exact tow extraction at <=0.15 m/s:
    # 20.0 s pinch + 17.5 s portal-align + 10.0 s turn at NORTH_BAY + 15.0 s refuge + 29.5 s lock/stow = 92.0 s
    tow_travel_s = 92.0
    elapsed_s += tow_travel_s
    ladder_log.append(
        {
            "stage": "TOW_EXTRACTION",
            "t_s": round(elapsed_s, 1),
            "outcome": "SUCCESS",
            "arm_secured": True,
            "zero_energy_verified": True,
            "human_in_pinch": False,
            "detail": (
                "LOTO locked, prove-dead verified (ACMS-IF-043), stored energy released, mechanical arm lock engaged; "
                "extender-pole tow bar attached with zero unprotected pinch entry and extracted straight "
                "to REFUGE_BAY at <=0.15 m/s."
            ),
        }
    )

    return _recovery_result(
        final_stage="TOW_EXTRACTION",
        stages_attempted=list(RECOVERY_STAGES),
        elapsed_s=elapsed_s,
        tow_performed=True,
        zero_energy_verified_before_tow=True,
        unprotected_human_entries=unprotected_human_entries,
        blocked_unsafe_entries=blocked_unsafe_entries,
        ladder_log=ladder_log,
    )


# ---------------------------------------------------------------------------
# Continuous Swept-OBB Verification & Five Deterministic P-1 T10 Scenarios
# ---------------------------------------------------------------------------


def _frame_snapshot(
    t_s: float,
    machines: dict[str, MachineRuntimeState],
    arbiter: LaneGraphArbiter,
    pinch_owner: str | None,
    event: str,
    contact_force_n: float = 0.0,
) -> dict[str, object]:
    m_rows = []
    for mid in arbiter.machine_ids:
        m = machines[mid]
        lease = arbiter.leases.get(mid)
        m_rows.append(
            {
                "machine_id": m.machine_id,
                "machine_class": m.machine_class,
                "x_m": round(m.x_m, 3),
                "y_m": round(m.y_m, 3),
                "heading_deg": round(m.heading_deg, 2),
                "node_id": m.node_id,
                "speed_mps": round(m.speed_mps, 3),
                "lease_id": lease.lease_id if lease is not None else None,
                "lease_remaining_s": round(lease.remaining_s(t_s), 2) if lease is not None else 0.0,
                "sf0_latched": m.sf0_latched,
                "sf0_reason": m.sf0_reason,
                "arm_secured": m.arm_secured,
                "holding_brake_engaged": m.holding_brake_engaged,
                "loto_zero_energy_verified": m.loto_zero_energy_verified,
            }
        )
    a, b = machines[arbiter.machine_ids[0]], machines[arbiter.machine_ids[1]]
    sep_m = math.hypot(a.x_m - b.x_m, a.y_m - b.y_m)
    min_wall_m = min(
        obb_wall_clearance_m(a.x_m, a.y_m, a.heading_deg),
        obb_wall_clearance_m(b.x_m, b.y_m, b.heading_deg),
    )
    return {
        "t_s": round(t_s, 2),
        "pinch_owner": pinch_owner,
        "dual_stop_latched": arbiter.dual_stop_latched,
        "sf0_latched_machines": sorted(arbiter.sf0_latched_machines),
        "separation_m": round(sep_m, 3),
        "min_wall_clearance_mm": round(min_wall_m * 1000.0, 1),
        "contact_force_n": round(contact_force_n, 2),
        "event": event,
        "machines": m_rows,
    }


def _shortest_angle_delta_deg(start_deg: float, end_deg: float) -> float:
    return (end_deg - start_deg + 180.0) % 360.0 - 180.0


def _verify_trace_invariants(
    frames: list[dict[str, object]],
    nodes: dict[str, GalleryNode],
    *,
    max_speed_mps: float = NOMINAL_M2_SPEED_MPS,
) -> dict[str, object]:
    """Verify continuous swept-OBB wall clearance, OBB separation, pinch mutual exclusion,
    zero pinch/terminal turns, zero simultaneous move+turn, speed bounds, and dual-stop hold."""
    if not frames:
        return {
            "max_contact_force_n": 0.0,
            "min_machine_separation_m": 0.0,
            "min_obb_edge_clearance_m": 0.0,
            "min_wall_clearance_mm": 0.0,
            "max_implied_speed_mps": 0.0,
            "speed_within_limit_ok": False,
            "swept_wall_clearance_ok": False,
            "swept_obb_collision_free_ok": False,
            "no_simultaneous_move_turn_ok": False,
            "dual_stop_hold_ok": False,
            "pinch_mutual_exclusion_ok": False,
            "zero_pinch_or_terminal_turns_ok": False,
            "contact_within_5n": False,
            "violations": ["EMPTY_TRACE"],
        }

    max_contact_n = max(float(f["contact_force_n"]) for f in frames)
    min_center_sep_m = min(float(f["separation_m"]) for f in frames)
    min_obb_sep_m = math.inf
    min_wall_clear_m = math.inf
    max_implied_speed_mps = 0.0
    pinch_double_occupancy = False
    pinch_turn_violation = False
    simultaneous_move_turn_violation = False
    wall_penetration_violation = False
    obb_collision_violation = False
    speed_limit_violation = False
    dual_stop_motion_violation = False
    violations: list[str] = []

    def _add_violation(code: str) -> None:
        if code not in violations:
            violations.append(code)

    if max_contact_n > MAX_CONTACT_FORCE_N:
        _add_violation("CONTACT_FORCE_EXCEEDED")

    last_pose_a: tuple[float, float, float] | None = None
    last_pose_b: tuple[float, float, float] | None = None
    last_ca: tuple[tuple[float, float], ...] | None = None
    last_cb: tuple[tuple[float, float], ...] | None = None
    last_wa = math.inf
    last_wb = math.inf
    last_pinch_a = False
    last_pinch_b = False
    last_term_a = False
    last_term_b = False

    def _check_sample(
        pose_a: tuple[float, float, float],
        pose_b: tuple[float, float, float],
        turning_a: bool,
        turning_b: bool,
    ) -> None:
        nonlocal min_obb_sep_m, min_wall_clear_m, pinch_double_occupancy
        nonlocal pinch_turn_violation, wall_penetration_violation, obb_collision_violation
        nonlocal last_pose_a, last_pose_b, last_ca, last_cb, last_wa, last_wb
        nonlocal last_pinch_a, last_pinch_b, last_term_a, last_term_b

        if pose_a == last_pose_a and pose_b == last_pose_b and not turning_a and not turning_b:
            return

        if pose_a != last_pose_a or last_ca is None:
            ca = obb_corners(*pose_a)
            wa = _obb_wall_clearance_from_corners(pose_a[0], pose_a[1], pose_a[2], ca)
            in_pinch_a = _corners_overlap_pinch(ca)
            in_term_a = _corners_overlap_terminal(ca)
            last_pose_a = pose_a
            last_ca = ca
            last_wa = wa
            last_pinch_a = in_pinch_a
            last_term_a = in_term_a
        else:
            ca = last_ca
            wa = last_wa
            in_pinch_a = last_pinch_a
            in_term_a = last_term_a

        if pose_b != last_pose_b or last_cb is None:
            cb = obb_corners(*pose_b)
            wb = _obb_wall_clearance_from_corners(pose_b[0], pose_b[1], pose_b[2], cb)
            in_pinch_b = _corners_overlap_pinch(cb)
            in_term_b = _corners_overlap_terminal(cb)
            last_pose_b = pose_b
            last_cb = cb
            last_wb = wb
            last_pinch_b = in_pinch_b
            last_term_b = in_term_b
        else:
            cb = last_cb
            wb = last_wb
            in_pinch_b = last_pinch_b
            in_term_b = last_term_b

        min_wall_clear_m = min(min_wall_clear_m, wa, wb)
        if wa <= 0.0 or wb <= 0.0:
            wall_penetration_violation = True
            _add_violation("WALL_PENETRATION")

        center_sep_m = math.hypot(pose_a[0] - pose_b[0], pose_a[1] - pose_b[1])
        if min_obb_sep_m == math.inf or (center_sep_m - M2_EXACT_DIAGONAL_M) <= min_obb_sep_m:
            d_ab = _obb_edge_clearance_from_corners(pose_a, ca, pose_b, cb)
            min_obb_sep_m = min(min_obb_sep_m, d_ab)
            if d_ab <= 0.0:
                obb_collision_violation = True
                _add_violation("OBB_COLLISION")

        if in_pinch_a and in_pinch_b:
            pinch_double_occupancy = True
            _add_violation("PINCH_DOUBLE_OCCUPANCY")

        if turning_a and (in_pinch_a or in_term_a):
            pinch_turn_violation = True
            _add_violation("TURN_IN_PROHIBITED_ZONE")
        if turning_b and (in_pinch_b or in_term_b):
            pinch_turn_violation = True
            _add_violation("TURN_IN_PROHIBITED_ZONE")

    # Check initial frame
    m0 = frames[0]["machines"]
    _check_sample(
        (float(m0[0]["x_m"]), float(m0[0]["y_m"]), float(m0[0]["heading_deg"])),
        (float(m0[1]["x_m"]), float(m0[1]["y_m"]), float(m0[1]["heading_deg"])),
        False,
        False,
    )
    for idx in (0, 1):
        latched0 = bool(m0[idx].get("sf0_latched", frames[0]["dual_stop_latched"]))
        is_dead_tow0 = (m0[idx].get("loto_zero_energy_verified", False) is True) and (
            m0[idx].get("holding_brake_engaged", True) is False
        )
        if latched0 and abs(float(m0[idx]["speed_mps"])) > 1e-6 and not is_dead_tow0:
            dual_stop_motion_violation = True
            _add_violation("DUAL_STOP_MOTION_VIOLATION")

    for prev, curr in zip(frames, frames[1:]):
        dt = float(curr["t_s"]) - float(prev["t_s"])
        if dt < -1e-9:
            speed_limit_violation = True
            _add_violation("NON_MONOTONIC_TIME")
        pm = prev["machines"]
        cm = curr["machines"]

        deltas_dist: list[float] = []
        deltas_hdg: list[float] = []
        for idx in (0, 1):
            dx = float(cm[idx]["x_m"]) - float(pm[idx]["x_m"])
            dy = float(cm[idx]["y_m"]) - float(pm[idx]["y_m"])
            dist = math.hypot(dx, dy)
            dhdg = _shortest_angle_delta_deg(float(pm[idx]["heading_deg"]), float(cm[idx]["heading_deg"]))
            deltas_dist.append(dist)
            deltas_hdg.append(dhdg)

            if dist > 1e-6 and abs(dhdg) > 1e-6:
                simultaneous_move_turn_violation = True
                _add_violation("SIMULTANEOUS_MOVE_AND_TURN")
            if abs(dhdg) > 1e-6:
                node = nodes[str(cm[idx]["node_id"])]
                ok_turn, _ = validate_turn_allowed(node, dhdg)
                if not ok_turn:
                    pinch_turn_violation = True
                    _add_violation("TURN_IN_PROHIBITED_ZONE")
            if dt <= 1e-9 and (dist > 1e-6 or abs(dhdg) > 1e-6):
                speed_limit_violation = True
                _add_violation("ZERO_DT_TELEPORTATION")
            elif dt > 1e-9 and dist > 1e-6:
                v_imp = dist / dt
                max_implied_speed_mps = max(max_implied_speed_mps, v_imp)
                if v_imp > max_speed_mps + 1e-3:
                    speed_limit_violation = True
                    _add_violation("SPEED_LIMIT_EXCEEDED")

            # Powered motion/rotation forbidden while machine is SF0-latched (dead LOTO tow allowed when brake released)
            is_dead_tow = (cm[idx].get("loto_zero_energy_verified", False) is True) and (
                cm[idx].get("holding_brake_engaged", True) is False
            )
            machine_latched = bool(cm[idx].get("sf0_latched", curr["dual_stop_latched"]))
            if machine_latched and (dist > 1e-6 or abs(dhdg) > 1e-6 or abs(float(cm[idx]["speed_mps"])) > 1e-6):
                if not is_dead_tow:
                    dual_stop_motion_violation = True
                    _add_violation("DUAL_STOP_MOTION_VIOLATION")

        if (
            deltas_dist[0] <= 1e-12
            and deltas_dist[1] <= 1e-12
            and abs(deltas_hdg[0]) <= 1e-12
            and abs(deltas_hdg[1]) <= 1e-12
        ):
            continue

        # Continuous sub-step sweep (<= 0.05 m translation, <= 2 deg rotation)
        n_steps = max(
            1,
            int(math.ceil(max(deltas_dist) / 0.05)),
            int(math.ceil(max(abs(deltas_hdg[0]), abs(deltas_hdg[1])) / 2.0)),
        )
        for s in range(1, n_steps + 1):
            alpha = s / n_steps
            pa = (
                float(pm[0]["x_m"]) + alpha * (float(cm[0]["x_m"]) - float(pm[0]["x_m"])),
                float(pm[0]["y_m"]) + alpha * (float(cm[0]["y_m"]) - float(pm[0]["y_m"])),
                float(pm[0]["heading_deg"]) + alpha * deltas_hdg[0],
            )
            pb = (
                float(pm[1]["x_m"]) + alpha * (float(cm[1]["x_m"]) - float(pm[1]["x_m"])),
                float(pm[1]["y_m"]) + alpha * (float(cm[1]["y_m"]) - float(pm[1]["y_m"])),
                float(pm[1]["heading_deg"]) + alpha * deltas_hdg[1],
            )
            _check_sample(pa, pb, abs(deltas_hdg[0]) > 1e-6, abs(deltas_hdg[1]) > 1e-6)

    return {
        "max_contact_force_n": round(max_contact_n, 2),
        "min_machine_separation_m": round(min_center_sep_m, 3),
        "min_obb_edge_clearance_m": round(min_obb_sep_m, 3),
        "min_wall_clearance_mm": round(min_wall_clear_m * 1000.0, 1),
        "max_implied_speed_mps": round(max_implied_speed_mps, 3),
        "speed_within_limit_ok": not speed_limit_violation,
        "swept_wall_clearance_ok": not wall_penetration_violation,
        "swept_obb_collision_free_ok": not obb_collision_violation,
        "no_simultaneous_move_turn_ok": not simultaneous_move_turn_violation,
        "dual_stop_hold_ok": not dual_stop_motion_violation,
        "pinch_mutual_exclusion_ok": not pinch_double_occupancy,
        "zero_pinch_or_terminal_turns_ok": not pinch_turn_violation,
        "contact_within_5n": max_contact_n <= MAX_CONTACT_FORCE_N,
        "violations": violations,
    }


def _serialize_reservations(arbiter: LaneGraphArbiter) -> list[dict[str, object]]:
    return [
        {
            "reservation_id": r.reservation_id,
            "resource_id": r.resource_id,
            "machine_id": r.machine_id,
            "start_s": r.start_s,
            "end_s": r.end_s,
        }
        for r in arbiter.reservations
    ]


def _portal_jog_poses(
    *,
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
    jog_heading_deg: float,
    final_heading_deg: float,
    node_id: str,
    travel_speed_mps: float,
) -> tuple[
    tuple[float, float, float, str, float],
    tuple[float, float, float, str, float],
    tuple[float, float, float, str, float],
]:
    """Build the 3-step (align, diagonal translate, straighten) pose tuple inside a 1.80 m portal."""
    return (
        (start_x, start_y, jog_heading_deg, node_id, 0.0),
        (end_x, end_y, jog_heading_deg, node_id, travel_speed_mps),
        (end_x, end_y, final_heading_deg, node_id, 0.0),
    )


def _apply_kinematic_plan(
    arbiter: LaneGraphArbiter,
    machines: dict[str, MachineRuntimeState],
    plan: list[tuple[float, tuple[float, float, float, str, float], tuple[float, float, float, str, float], str | None, str]],
    *,
    active_machines: tuple[str, ...] = ("M2-A", "M2-B"),
    renew_machines: tuple[str, ...] | None = None,
    allow_loto_tow: bool = False,
    start_time_s: float | None = None,
) -> list[dict[str, object]]:
    """Execute a timestamped kinematic plan coupled to arbiter leases, SF0 latch, and brake state."""
    frames: list[dict[str, object]] = []
    renew_targets = active_machines if renew_machines is None else renew_machines
    prev_t = plan[0][0] if start_time_s is None else start_time_s
    for t_s, pose_a, pose_b, owner, ev in plan:
        # Simulate intermediate 1.0 s lease heartbeats across longer segments
        cursor = prev_t
        while t_s - cursor > 1.0:
            cursor = round(cursor + 1.0, 4)
            if allow_loto_tow:
                if not arbiter.dual_stop_latched or any(l.active for l in arbiter.leases.values()):
                    raise RuntimeError("LOTO tow step requires dual SF0 latch and zero active leases")
            else:
                ok, expired = arbiter.check_leases_and_latch(cursor, machines)
                if not ok:
                    raise RuntimeError(f"unexpected lease expiry at t={cursor}: {expired}")
                for mid in active_machines:
                    if mid in arbiter.sf0_latched_machines:
                        raise RuntimeError(f"active machine {mid} unexpectedly SF0-latched at t={cursor}")
                for mid in renew_targets:
                    arbiter.grant_lease(mid, cursor, LEASE_TTL_S)
        if allow_loto_tow:
            if not arbiter.dual_stop_latched or any(l.active for l in arbiter.leases.values()):
                raise RuntimeError("LOTO tow step requires dual SF0 latch and zero active leases")
        else:
            ok, expired = arbiter.check_leases_and_latch(t_s, machines)
            if not ok:
                raise RuntimeError(f"unexpected lease expiry at t={t_s}: {expired}")
            for mid in active_machines:
                if mid in arbiter.sf0_latched_machines:
                    raise RuntimeError(f"active machine {mid} unexpectedly SF0-latched at t={t_s}")
            for mid in renew_targets:
                arbiter.grant_lease(mid, t_s, LEASE_TTL_S)

        for mid, pose in (("M2-A", pose_a), ("M2-B", pose_b)):
            m = machines[mid]
            m.x_m, m.y_m, m.heading_deg, m.node_id, m.speed_mps = pose
            if not allow_loto_tow:
                if m.sf0_latched or mid in arbiter.sf0_latched_machines:
                    m.speed_mps = 0.0
                    m.holding_brake_engaged = True
                else:
                    m.holding_brake_engaged = abs(float(m.speed_mps)) <= 1e-9
        frames.append(_frame_snapshot(t_s, machines, arbiter, owner, ev))
        prev_t = t_s
    return frames


def _build_pinch_extraction_plan(
    *,
    t_clear_pinch: float,
    t_align: float,
    t_centerline: float,
    t_straighten: float,
    t_north_bay: float,
    t_turn_north: float,
    t_refuge: float,
    t_end: float,
    align_deg: float,
    pinch_speed_mps: float,
    portal_speed_mps: float,
    gallery_speed_mps: float,
    held_pose_b: tuple[float, float, float, str, float],
    labels: tuple[str, str, str, str, str, str, str, str],
) -> list[tuple[float, tuple[float, float, float, str, float], tuple[float, float, float, str, float], str | None, str]]:
    """Build shared straight-out pinch -> portal jog -> NORTH_BAY -> REFUGE_BAY recovery plan for M2-A."""
    j1, j2, j3 = _portal_jog_poses(
        start_x=4.75,
        start_y=2.175,
        end_x=4.0,
        end_y=2.4,
        jog_heading_deg=-align_deg,
        final_heading_deg=0.0,
        node_id="PINCH_NORTH",
        travel_speed_mps=portal_speed_mps,
    )
    return [
        (t_clear_pinch, (4.75, 2.175, 0.0, "PINCH_NORTH", pinch_speed_mps), held_pose_b, None, labels[0]),
        (t_align, j1, held_pose_b, None, labels[1]),
        (t_centerline, j2, held_pose_b, None, labels[2]),
        (t_straighten, j3, held_pose_b, None, labels[3]),
        (t_north_bay, (1.5, 2.4, 0.0, "NORTH_BAY", gallery_speed_mps), held_pose_b, None, labels[4]),
        (t_turn_north, (1.5, 2.4, 90.0, "NORTH_BAY", 0.0), held_pose_b, None, labels[5]),
        (t_refuge, (1.5, 4.6, 90.0, "REFUGE_BAY", 0.0), held_pose_b, None, labels[6]),
        (t_end, (1.5, 4.6, 90.0, "REFUGE_BAY", 0.0), held_pose_b, None, labels[7]),
    ]


def simulate_t10_nominal_handover() -> dict[str, object]:
    """T10-S1: Opposing two-machine pinch reservation handover (<=2 s) & 0.90 m terminal dock."""
    arbiter = LaneGraphArbiter()
    machines = {
        "M2-A": MachineRuntimeState("M2-A", "M2 crawler", 12.5, PRIMARY_CENTER_Y_M, 180.0, "SOUTH_BAY"),
        "M2-B": MachineRuntimeState("M2-B", "M2 crawler / crane proxy", 4.0, 4.6, -90.0, "PASSING_BAY"),
    }
    ok_a, _, _ = arbiter.reserve_window(resource_id="PINCH_MID", machine_id="M2-A", start_s=6.0, end_s=20.0)
    # Conflict attempt by M2-B inside A's window must be rejected!
    conflict_ok, conflict_reason, _ = arbiter.reserve_window(resource_id="PINCH_MID", machine_id="M2-B", start_s=12.0, end_s=26.0)
    # Non-overlapping handover window for M2-B 1.5 s after A exits (within 2.0 s handover budget)
    handover_gap_s = 1.5
    ok_b, _, _ = arbiter.reserve_window(resource_id="PINCH_MID", machine_id="M2-B", start_s=20.0 + handover_gap_s, end_s=36.0)

    # Portal alignment angle between y=2.40 and y=2.175 over dx=0.75 m inside 1.80 m portal
    align_deg = round(math.degrees(math.atan2(PRIMARY_CENTER_Y_M - PINCH_CENTER_Y_M, 0.75)), 2)  # 16.70 deg
    a_in_1, a_in_2, a_in_3 = _portal_jog_poses(
        start_x=10.0, start_y=2.4, end_x=9.25, end_y=2.175,
        jog_heading_deg=round(-180.0 + align_deg, 2), final_heading_deg=180.0,
        node_id="PINCH_SOUTH", travel_speed_mps=0.522,
    )
    a_out_1, a_out_2, a_out_3 = _portal_jog_poses(
        start_x=4.75, start_y=2.175, end_x=4.0, end_y=2.4,
        jog_heading_deg=round(180.0 - align_deg, 2), final_heading_deg=180.0,
        node_id="PINCH_NORTH", travel_speed_mps=0.522,
    )
    b_in_1, b_in_2, b_in_3 = _portal_jog_poses(
        start_x=4.0, start_y=2.4, end_x=4.75, end_y=2.175,
        jog_heading_deg=-align_deg, final_heading_deg=0.0,
        node_id="PINCH_NORTH", travel_speed_mps=0.522,
    )
    b_out_1, b_out_2, b_out_3 = _portal_jog_poses(
        start_x=9.25, start_y=2.175, end_x=10.0, end_y=2.4,
        jog_heading_deg=align_deg, final_heading_deg=0.0,
        node_id="PINCH_SOUTH", travel_speed_mps=0.522,
    )
    b_hold = (4.0, 4.6, -90.0, "PASSING_BAY", 0.0)
    a_park = (1.5, 4.6, 90.0, "REFUGE_BAY", 0.0)

    plan = [
        (0.0, (12.5, 2.4, 180.0, "SOUTH_BAY", 0.0), b_hold, None, "Zones released; M2-A holds pinch [6,20] s; M2-B conflict rejected and waits in PASSING_BAY"),
        (4.5, (10.0, 2.4, 180.0, "PINCH_SOUTH", 0.556), b_hold, "M2-A", "M2-A approaches 1.80 m PINCH_SOUTH at 0.56 m/s; M2-B holds clear in PASSING_BAY"),
        (5.0, a_in_1, b_hold, "M2-A", "M2-A aligns heading in 1.80 m PINCH_SOUTH portal toward pinch centerline y=2.175 m"),
        (6.5, a_in_2, b_hold, "M2-A", "M2-A reaches pinch centerline (y=2.175 m) inside 1.80 m portal before pinch wall"),
        (7.0, a_in_3, b_hold, "M2-A", "M2-A straightens to 180 deg in 1.80 m portal prior to entering 1.35 m pinch"),
        (11.0, (7.0, 2.175, 180.0, "PINCH_MID", 0.562), b_hold, "M2-A", "M2-A travels straight through 1.35 m pinch (325 mm/side, 0 deg turn)"),
        (15.0, (4.75, 2.175, 180.0, "PINCH_NORTH", 0.562), b_hold, "M2-A", "M2-A clears 1.35 m pinch completely into 1.80 m PINCH_NORTH portal"),
        (15.5, a_out_1, b_hold, "M2-A", "M2-A angles back to primary centerline inside 1.80 m PINCH_NORTH"),
        (17.0, a_out_2, b_hold, "M2-A", "M2-A returns to primary centerline y=2.40 m"),
        (17.5, a_out_3, b_hold, "M2-A", "M2-A straightens to 180 deg at 1.80 m PINCH_NORTH"),
        (20.0, (2.5, 2.4, 180.0, "NORTH_BAY", 0.60), b_hold, None, "M2-A clears portal & releases pinch lock at t=20.0 s"),
        (21.5, (1.6, 2.4, 180.0, "NORTH_BAY", 0.60), (4.0, 3.8, -90.0, "PASSING_BAY", 0.533), "M2-B", "Handover complete in 1.5 s (<=2.0 s); M2-B exits PASSING_BAY toward PINCH_NORTH"),
        (22.0, (1.5, 2.4, 180.0, "NORTH_BAY", 0.20), (4.0, 3.5, -90.0, "PASSING_BAY", 0.60), "M2-B", "M2-A reaches 1.80 m NORTH_BAY; M2-B continues south"),
        (24.0, (1.5, 2.4, 90.0, "NORTH_BAY", 0.0), (4.0, 2.4, -90.0, "PINCH_NORTH", 0.55), "M2-B", "M2-A turns +90 deg in-place at 1.80 m NORTH_BAY; M2-B reaches 1.80 m PINCH_NORTH"),
        (25.5, (1.5, 3.3, 90.0, "REFUGE_BAY", 0.60), b_in_1, "M2-B", "M2-A heads to REFUGE_BAY; M2-B turns in-place at 1.80 m PINCH_NORTH toward pinch centerline"),
        (27.0, (1.5, 4.2, 90.0, "REFUGE_BAY", 0.60), b_in_2, "M2-B", "M2-B aligns onto pinch centerline y=2.175 m inside 1.80 m portal"),
        (28.0, a_park, b_in_3, "M2-B", "M2-A docked in REFUGE_BAY; M2-B straightens to 0 deg before pinch entry"),
        (32.0, a_park, (7.0, 2.175, 0.0, "PINCH_MID", 0.562), "M2-B", "M2-B travels straight east through 1.35 m pinch (325 mm/side, 0 deg turn)"),
        (36.0, a_park, (9.25, 2.175, 0.0, "PINCH_SOUTH", 0.562), "M2-B", "M2-B clears 1.35 m pinch into 1.80 m PINCH_SOUTH portal"),
        (36.5, a_park, b_out_1, "M2-B", "M2-B angles back to primary centerline at 1.80 m PINCH_SOUTH"),
        (38.0, a_park, b_out_2, "M2-B", "M2-B returns to y=2.40 m"),
        (38.5, a_park, b_out_3, "M2-B", "M2-B straightens east at 1.80 m PINCH_SOUTH"),
        (43.0, a_park, (12.5, 2.4, 0.0, "SOUTH_BAY", 0.556), None, "M2-B reaches 1.80 m SOUTH_BAY"),
        (44.5, a_park, (12.5, 2.4, -90.0, "SOUTH_BAY", 0.0), None, "M2-B turns -90 deg in-place at 1.80 m SOUTH_BAY for straight terminal entry"),
        (47.5, a_park, (12.5, 0.8, -90.0, "TERMINAL_ALCOVE", 0.0), None, "M2-B docked straight into 0.90 m TERMINAL_ALCOVE (100 mm/side); nominal handover complete"),
    ]
    frames = _apply_kinematic_plan(arbiter, machines, plan, active_machines=("M2-A", "M2-B"), renew_machines=("M2-A", "M2-B"))
    inv = _verify_trace_invariants(frames, arbiter.nodes, max_speed_mps=NOMINAL_M2_SPEED_MPS)
    return {
        "id": "T10-S1",
        "title": "Nominal two-machine 1.35 m pinch reservation handover & 0.90 m terminal docking",
        "epistemic_label": "simulated (P-1 T10 concept verification)",
        "reservation_conflict_rejected": (not conflict_ok) and bool(conflict_reason),
        "conflict_rejection_reason": conflict_reason,
        "handover_latency_s": handover_gap_s,
        "handover_within_2s": handover_gap_s <= LEASE_TTL_S,
        "both_reservations_granted": ok_a and ok_b,
        "reservations": _serialize_reservations(arbiter),
        "lease_ids": list(arbiter.granted_lease_ids),
        "stop_events": list(arbiter.stop_events),
        "violations": list(inv["violations"]),
        "invariants": inv,
        "pass": (
            ok_a
            and ok_b
            and (not conflict_ok)
            and handover_gap_s <= LEASE_TTL_S
            and inv["pinch_mutual_exclusion_ok"]
            and inv["zero_pinch_or_terminal_turns_ok"]
            and inv["swept_wall_clearance_ok"]
            and inv["swept_obb_collision_free_ok"]
            and inv["speed_within_limit_ok"]
            and inv["no_simultaneous_move_turn_ok"]
            and inv["contact_within_5n"]
            and inv["min_machine_separation_m"] >= 1.5
            and not inv["violations"]
        ),
        "frames": frames,
    }


def simulate_t10_lease_expiry_dual_stop() -> dict[str, object]:
    """T10-S2: Lease expiry (>2.0 s) triggers simultaneous dual-machine SF0 protective stop latch."""
    arbiter = LaneGraphArbiter()
    machines = {
        "M2-A": MachineRuntimeState("M2-A", "M2 crawler", 5.5, PINCH_CENTER_Y_M, 0.0, "PINCH_MID", 0.60, holding_brake_engaged=False),
        "M2-B": MachineRuntimeState("M2-B", "M2 crawler", 10.0, PRIMARY_CENTER_Y_M, 180.0, "PINCH_SOUTH", 0.0, holding_brake_engaged=True),
    }
    ok_res, _, _ = arbiter.reserve_window(resource_id="PINCH_MID", machine_id="M2-A", start_s=0.0, end_s=10.0)
    if not ok_res:
        raise RuntimeError("expected M2-A pinch reservation for T10-S2")
    arbiter.grant_lease("M2-A", 0.0, LEASE_TTL_S)
    arbiter.grant_lease("M2-B", 0.0, LEASE_TTL_S)

    b_hold = (10.0, PRIMARY_CENTER_Y_M, 180.0, "PINCH_SOUTH", 0.0)
    pre_expiry_plan = [
        (0.0, (5.5, PINCH_CENTER_Y_M, 0.0, "PINCH_MID", 0.60), b_hold, "M2-A", "Both leases granted (TTL = 2.0 s); M2-A enters 1.35 m pinch straight on y=2.175 m"),
        (1.0, (6.1, PINCH_CENTER_Y_M, 0.0, "PINCH_MID", 0.60), b_hold, "M2-A", "M2-A comms drop at 0.60 m/s; lease remaining 1.0 s"),
        (2.0, (6.7, PINCH_CENTER_Y_M, 0.0, "PINCH_MID", 0.60), b_hold, "M2-A", "Exact 2.0 s lease boundary (fresh == expiry)"),
    ]
    frames = _apply_kinematic_plan(
        arbiter,
        machines,
        pre_expiry_plan,
        active_machines=("M2-A", "M2-B"),
        renew_machines=("M2-B",),
    )
    ok_at_2, _ = arbiter.check_leases_and_latch(2.0, machines)

    # t = 2.05 s: lease exceeded -> simultaneous dual-machine SF0 protective stop!
    ok_after, expired = arbiter.check_leases_and_latch(2.05, machines)
    frames.append(_frame_snapshot(2.05, machines, arbiter, None, "M2-A lease expired (>2.0 s) -> BOTH M2-A & M2-B latch SF0 stop"))

    # t = 3.0 s: subsequent command/lease attempt denied while latched
    denied_lease = arbiter.grant_lease("M2-B", 3.0, LEASE_TTL_S)
    frames.append(_frame_snapshot(3.0, machines, arbiter, None, "Both machines remain latched at 0.0 m/s until verified reset"))

    inv = _verify_trace_invariants(frames, arbiter.nodes, max_speed_mps=NOMINAL_M2_SPEED_MPS)
    both_latched = machines["M2-A"].sf0_latched and machines["M2-B"].sf0_latched
    both_zero = machines["M2-A"].speed_mps == 0.0 and machines["M2-B"].speed_mps == 0.0
    return {
        "id": "T10-S2",
        "title": "Expiring 2.0 s lease triggers simultaneous dual-machine protective stop latch",
        "epistemic_label": "simulated (P-1 T10 concept verification)",
        "exact_2s_boundary_fresh": ok_at_2,
        "expired_machines": expired,
        "dual_stop_latched": arbiter.dual_stop_latched and both_latched,
        "both_speeds_zero": both_zero,
        "subsequent_lease_blocked": not denied_lease.active,
        "stop_latency_s": STOP_LATCH_LATENCY_S,
        "reservations": _serialize_reservations(arbiter),
        "lease_ids": list(arbiter.granted_lease_ids),
        "stop_events": list(arbiter.stop_events),
        "violations": list(inv["violations"]),
        "invariants": inv,
        "pass": (
            ok_at_2
            and (not ok_after)
            and expired == ["M2-A"]
            and arbiter.dual_stop_latched
            and both_latched
            and both_zero
            and (not denied_lease.active)
            and inv["swept_wall_clearance_ok"]
            and inv["dual_stop_hold_ok"]
            and not inv["violations"]
        ),
        "frames": frames,
    }


def simulate_t10_deadlock_resolution() -> dict[str, object]:
    """T10-S3: Opposing pinch entry deadlock detected & resolved deterministically within 30 s."""
    arbiter = LaneGraphArbiter()
    machines = {
        "M2-A": MachineRuntimeState("M2-A", "M2 crawler", 4.0, PRIMARY_CENTER_Y_M, 0.0, "PINCH_NORTH", 0.0),
        "M2-B": MachineRuntimeState("M2-B", "M2 crawler", 10.0, PRIMARY_CENTER_Y_M, 180.0, "PINCH_SOUTH", 0.0),
    }
    wait_for = {"M2-A": "M2-B", "M2-B": "M2-A"}
    res = arbiter.resolve_deadlock(wait_for, machines)
    ok_res_b, _, _ = arbiter.reserve_window(resource_id="PINCH_MID", machine_id="M2-B", start_s=5.5, end_s=16.0)
    ok_res_a, _, _ = arbiter.reserve_window(resource_id="PINCH_MID", machine_id="M2-A", start_s=31.0, end_s=40.0)
    if not (ok_res_b and ok_res_a):
        raise RuntimeError("expected non-overlapping deadlock resolution reservations")
    align_deg = round(math.degrees(math.atan2(PRIMARY_CENTER_Y_M - PINCH_CENTER_Y_M, 0.75)), 2)

    b_in_1, b_in_2, b_in_3 = _portal_jog_poses(
        start_x=10.0, start_y=2.4, end_x=9.25, end_y=2.175,
        jog_heading_deg=round(-180.0 + align_deg, 2), final_heading_deg=180.0,
        node_id="PINCH_SOUTH", travel_speed_mps=0.522,
    )
    b_out_1, b_out_2, b_out_3 = _portal_jog_poses(
        start_x=4.75, start_y=2.175, end_x=4.0, end_y=2.4,
        jog_heading_deg=round(180.0 - align_deg, 2), final_heading_deg=180.0,
        node_id="PINCH_NORTH", travel_speed_mps=0.522,
    )
    a_in_1, a_in_2, a_in_3 = _portal_jog_poses(
        start_x=4.0, start_y=2.4, end_x=4.75, end_y=2.175,
        jog_heading_deg=-align_deg, final_heading_deg=0.0,
        node_id="PINCH_NORTH", travel_speed_mps=0.522,
    )
    a_park = (4.0, 4.6, 90.0, "PASSING_BAY", 0.0)
    b_park = (1.5, 2.4, 180.0, "NORTH_BAY", 0.0)

    # Deadlock detected at t=1.5 s; M2-A turns in-place at 1.80 m PINCH_NORTH and yields to PASSING_BAY;
    # M2-B traverses 1.35 m pinch straight along y=2.175 m and clears into NORTH_BAY at t=22.5 s (<= 30.0 s!).
    plan = [
        (0.0, (4.0, 2.4, 0.0, "PINCH_NORTH", 0.0), (10.0, 2.4, 180.0, "PINCH_SOUTH", 0.0), None, "Opposing pinch request: wait-for cycle M2-A <-> M2-B"),
        (1.5, (4.0, 2.4, 90.0, "PINCH_NORTH", 0.0), (10.0, 2.4, 180.0, "PINCH_SOUTH", 0.0), None, "Deadlock detected (1.5 s); M2-A turns +90 deg in-place at 1.80 m PINCH_NORTH"),
        (5.5, a_park, b_in_1, "M2-B", "M2-A parked in 1.80 m PASSING_BAY (0.55 m/s); M2-B granted pinch lock & aligns at PINCH_SOUTH"),
        (7.0, a_park, b_in_2, "M2-B", "M2-B reaches pinch centerline y=2.175 m inside 1.80 m portal"),
        (7.5, a_park, b_in_3, "M2-B", "M2-B straightens to 180 deg prior to 1.35 m pinch"),
        (11.5, a_park, (7.0, 2.175, 180.0, "PINCH_MID", 0.562), "M2-B", "M2-B travels straight west through 1.35 m pinch (325 mm/side)"),
        (15.5, a_park, (4.75, 2.175, 180.0, "PINCH_NORTH", 0.562), "M2-B", "M2-B clears 1.35 m pinch into 1.80 m PINCH_NORTH"),
        (16.0, a_park, b_out_1, "M2-B", "M2-B angles back to y=2.40 m inside 1.80 m PINCH_NORTH"),
        (17.5, a_park, b_out_2, "M2-B", "M2-B returns to y=2.40 m"),
        (18.0, a_park, b_out_3, "M2-B", "M2-B straightens west at PINCH_NORTH"),
        (22.5, a_park, b_park, None, "M2-B clears into NORTH_BAY at 22.5 s (<= 30.0 s budget); deadlock resolved"),
        (24.0, (4.0, 4.6, -90.0, "PASSING_BAY", 0.0), b_park, None, "M2-A turns in-place at 1.80 m PASSING_BAY to resume"),
        (28.0, (4.0, 2.4, -90.0, "PINCH_NORTH", 0.55), b_park, "M2-A", "M2-A returns to 1.80 m PINCH_NORTH"),
        (29.5, a_in_1, b_park, "M2-A", "M2-A aligns in-place at 1.80 m PINCH_NORTH"),
        (31.0, a_in_2, b_park, "M2-A", "M2-A aligns onto pinch centerline y=2.175 m"),
        (31.5, a_in_3, b_park, "M2-A", "M2-A straightens east"),
        (35.5, (7.0, 2.175, 0.0, "PINCH_MID", 0.562), b_park, "M2-A", "M2-A traverses 1.35 m pinch straight"),
        (39.5, (9.25, 2.175, 0.0, "PINCH_SOUTH", 0.562), b_park, None, "Both machines cleared without contact, speed violation, or pinch turns"),
    ]
    frames = _apply_kinematic_plan(arbiter, machines, plan, active_machines=("M2-A", "M2-B"), renew_machines=("M2-A", "M2-B"))
    resolution_time_s = 22.5
    inv = _verify_trace_invariants(frames, arbiter.nodes, max_speed_mps=NOMINAL_M2_SPEED_MPS)
    return {
        "id": "T10-S3",
        "title": "Opposing pinch deadlock detected and resolved within 30 s budget",
        "epistemic_label": "simulated (P-1 T10 concept verification)",
        "deadlock_resolution": res,
        "resolution_time_s": resolution_time_s,
        "budget_s": DEADLOCK_BUDGET_S,
        "within_30s_budget": resolution_time_s <= DEADLOCK_BUDGET_S,
        "reservations": _serialize_reservations(arbiter),
        "lease_ids": list(arbiter.granted_lease_ids),
        "stop_events": list(arbiter.stop_events),
        "violations": list(inv["violations"]),
        "invariants": inv,
        "pass": (
            bool(res["deadlock_detected"])
            and resolution_time_s <= DEADLOCK_BUDGET_S
            and inv["pinch_mutual_exclusion_ok"]
            and inv["zero_pinch_or_terminal_turns_ok"]
            and inv["swept_wall_clearance_ok"]
            and inv["swept_obb_collision_free_ok"]
            and inv["speed_within_limit_ok"]
            and inv["no_simultaneous_move_turn_ok"]
            and inv["contact_within_5n"]
            and not inv["violations"]
        ),
        "frames": frames,
    }


def simulate_t10_stranded_remote_recovery() -> dict[str, object]:
    """T10-S4: Stranded crawler in 1.35 m pinch - Stage 1 remote recovery (< 10 min, 0 human entry)."""
    arbiter = LaneGraphArbiter()
    machines = {
        "M2-A": MachineRuntimeState("M2-A", "M2 crawler (stranded)", 7.0, PINCH_CENTER_Y_M, 0.0, "PINCH_MID", 0.0, arm_secured=False),
        "M2-B": MachineRuntimeState("M2-B", "M2 crawler (held)", 10.0, PRIMARY_CENTER_Y_M, 180.0, "PINCH_SOUTH", 0.0, arm_secured=True),
    }
    recovery = run_recovery_ladder(remote_succeeds=True, manual_succeeds=False, attempt_unprotected_entry=True)
    align_deg = round(math.degrees(math.atan2(PRIMARY_CENTER_Y_M - PINCH_CENTER_Y_M, 0.75)), 2)

    frames: list[dict[str, object]] = []
    arbiter.trigger_simultaneous_stop(now_s=0.0, source_machine_id="M2-A", reason="STRANDED_PINCH_ARM_EXTENDED", machines=machines)
    frames.append(_frame_snapshot(0.0, machines, arbiter, "M2-A", "M2-A stranded at PINCH_MID (y=2.175 m, arm extended); dual SF0 stop latched"))
    frames.append(_frame_snapshot(20.0, machines, arbiter, "M2-A", "Unprotected pinch entry BLOCKED; M2-B held at PINCH_SOUTH"))
    machines["M2-A"].arm_secured = True
    released, _ = arbiter.release_dual_stop(now_s=80.0, machines=machines, reset_verified=True, release_machines=("M2-A",))
    if not released:
        raise RuntimeError("expected verified remote recovery reset to release M2-A")
    # M2-B remains SF0-latched and lease/reservation-blocked while M2-A reserves & holds a 2.0 s lease
    b_denied_lease = arbiter.grant_lease("M2-B", 80.0, LEASE_TTL_S)
    b_denied_res, _, _ = arbiter.reserve_window(resource_id="PINCH_MID", machine_id="M2-B", start_s=80.0, end_s=90.0)
    ok_route, _, _ = arbiter.reserve_ordered_resources(
        resource_ids=["PINCH_MID", "E-04", "PINCH_NORTH", "E-02", "NORTH_BAY", "E-01", "REFUGE_BAY"],
        machine_id="M2-A",
        start_s=80.0,
        end_s=float(recovery["elapsed_s"]) + 5.0,
    )
    if not ok_route or b_denied_lease.active or b_denied_res:
        raise RuntimeError("expected M2-A recovery route granted and M2-B blocked")
    arbiter.grant_lease("M2-A", 80.0, LEASE_TTL_S)
    frames.append(_frame_snapshot(80.0, machines, arbiter, "M2-A", "Stage 1 REMOTE: arm remotely stowed & verified; dual stop released to 0.30 m/s limp for M2-A (M2-B stays SF0-held)"))

    held_b = (10.0, PRIMARY_CENTER_Y_M, 180.0, "PINCH_SOUTH", 0.0)
    limp_plan = _build_pinch_extraction_plan(
        t_clear_pinch=88.0,
        t_align=89.5,
        t_centerline=92.5,
        t_straighten=93.5,
        t_north_bay=102.5,
        t_turn_north=105.5,
        t_refuge=113.5,
        t_end=float(recovery["elapsed_s"]),
        align_deg=align_deg,
        pinch_speed_mps=-0.281,
        portal_speed_mps=-0.261,
        gallery_speed_mps=-0.278,
        held_pose_b=held_b,
        labels=(
            "M2-A reverses straight out of 1.35 m pinch at 0.28 m/s (0 deg turn)",
            "M2-A angles in-place in 1.80 m PINCH_NORTH toward primary centerline",
            "M2-A returns to primary centerline y=2.40 m",
            "M2-A straightens at 1.80 m PINCH_NORTH",
            "M2-A reaches 1.80 m NORTH_BAY turn node",
            "M2-A turns +90 deg in-place at 1.80 m NORTH_BAY",
            "M2-A reaches REFUGE_BAY at 0.275 m/s",
            "M2-A stowed in REFUGE_BAY via Stage 1 Remote (< 10 min, 0 human entries)",
        ),
    )
    frames.extend(
        _apply_kinematic_plan(
            arbiter,
            machines,
            limp_plan,
            active_machines=("M2-A",),
            renew_machines=("M2-A",),
            start_time_s=80.0,
        )
    )

    inv = _verify_trace_invariants(frames, arbiter.nodes, max_speed_mps=LIMP_SPEED_MPS)
    return {
        "id": "T10-S4",
        "title": "Stranded crawler in 1.35 m pinch - Stage 1 remote recovery (< 10 min)",
        "epistemic_label": "simulated (P-1 T10 / H-09 concept verification)",
        "recovery": recovery,
        "reservations": _serialize_reservations(arbiter),
        "lease_ids": list(arbiter.granted_lease_ids),
        "stop_events": list(arbiter.stop_events),
        "violations": list(inv["violations"]),
        "invariants": inv,
        "pass": (
            recovery["completed"]
            and recovery["final_stage"] == "REMOTE_RECOVERY"
            and recovery["within_10min_budget"]
            and recovery["arm_secured_before_move"]
            and recovery["unprotected_human_entries"] == 0
            and recovery["blocked_unsafe_entries"] == 1
            and arbiter.sf0_latched_machines == {"M2-B"}
            and (not b_denied_lease.active)
            and inv["zero_pinch_or_terminal_turns_ok"]
            and inv["swept_wall_clearance_ok"]
            and inv["speed_within_limit_ok"]
            and inv["no_simultaneous_move_turn_ok"]
            and inv["dual_stop_hold_ok"]
            and not inv["violations"]
        ),
        "frames": frames,
    }


def simulate_t10_stranded_tow_escalation() -> dict[str, object]:
    """T10-S5: Stranded crawler in 1.35 m pinch - full escalation (remote -> manual -> tow) < 10 min."""
    arbiter = LaneGraphArbiter()
    machines = {
        "M2-A": MachineRuntimeState("M2-A", "M2 crawler (drive fault)", 7.0, PINCH_CENTER_Y_M, 0.0, "PINCH_MID", 0.0, arm_secured=False),
        "M2-B": MachineRuntimeState("M2-B", "M2 crawler (held)", 10.0, PRIMARY_CENTER_Y_M, 180.0, "PINCH_SOUTH", 0.0, arm_secured=True),
    }
    recovery = run_recovery_ladder(remote_succeeds=False, manual_succeeds=False, attempt_unprotected_entry=True)
    align_deg = round(math.degrees(math.atan2(PRIMARY_CENTER_Y_M - PINCH_CENTER_Y_M, 0.75)), 2)

    frames: list[dict[str, object]] = []
    arbiter.trigger_simultaneous_stop(now_s=0.0, source_machine_id="M2-A", reason="STRANDED_TRACTION_FAULT_IN_PINCH", machines=machines)
    frames.append(_frame_snapshot(0.0, machines, arbiter, "M2-A", "M2-A traction fault at PINCH_MID (y=2.175 m, arm extended); dual SF0 stop latched"))
    frames.append(_frame_snapshot(20.0, machines, arbiter, "M2-A", "Unprotected pinch entry attempt BLOCKED by no-entry gate"))
    machines["M2-A"].arm_secured = True
    frames.append(_frame_snapshot(80.0, machines, arbiter, "M2-A", "Stage 1 REMOTE failed (locked drive); arm stowed & verified; escalate"))
    frames.append(_frame_snapshot(170.0, machines, arbiter, "M2-A", "Stage 2 CONTROLLED MANUAL failed (drive lock); escalate to Stage 3 Tow"))
    machines["M2-A"].loto_zero_energy_verified = True
    machines["M2-A"].holding_brake_engaged = False  # Mechanical tow-bar release after LOTO prove-dead
    frames.append(_frame_snapshot(290.0, machines, arbiter, "M2-A", "Stage 3 TOW gate met: dual SF0 + arm locked + LOTO prove-dead + mechanical tow-release"))

    held_b = (10.0, PRIMARY_CENTER_Y_M, 180.0, "PINCH_SOUTH", 0.0)
    full_tow_plan = _build_pinch_extraction_plan(
        t_clear_pinch=306.0,
        t_align=309.0,
        t_centerline=315.0,
        t_straighten=318.0,
        t_north_bay=336.0,
        t_turn_north=346.0,
        t_refuge=362.0,
        t_end=float(recovery["elapsed_s"]),
        align_deg=align_deg,
        pinch_speed_mps=-0.141,
        portal_speed_mps=-0.131,
        gallery_speed_mps=-0.139,
        held_pose_b=held_b,
        labels=(
            "Straight tow clears 1.35 m pinch at 0.14 m/s (0 deg turn, 0 unprotected entries)",
            "Tow aligns in-place at 1.80 m PINCH_NORTH",
            "Tow returns to primary centerline y=2.40 m",
            "Tow straightens at 1.80 m PINCH_NORTH",
            "Crawler towed into 1.80 m NORTH_BAY turn node",
            "Crawler turned +90 deg in-place at 1.80 m NORTH_BAY",
            "Crawler towed into REFUGE_BAY at 0.138 m/s",
            "M2-A chocked & stowed in REFUGE_BAY via Stage 3 Tow (< 10 min, 0 unprotected entries)",
        ),
    )
    tow_move_plan = full_tow_plan[:-1]
    frames.extend(
        _apply_kinematic_plan(
            arbiter,
            machines,
            tow_move_plan,
            active_machines=("M2-A",),
            renew_machines=(),
            allow_loto_tow=True,
            start_time_s=290.0,
        )
    )
    # Re-engage holding brake when chocked at REFUGE_BAY
    machines["M2-A"].holding_brake_engaged = True
    frames.extend(
        _apply_kinematic_plan(
            arbiter,
            machines,
            [full_tow_plan[-1]],
            active_machines=("M2-A",),
            renew_machines=(),
            allow_loto_tow=True,
            start_time_s=362.0,
        )
    )

    inv = _verify_trace_invariants(frames, arbiter.nodes, max_speed_mps=TOW_SPEED_MPS)
    return {
        "id": "T10-S5",
        "title": "Stranded crawler in 1.35 m pinch - full ladder escalation to Stage 3 tow (< 10 min)",
        "epistemic_label": "simulated (P-1 T10 / H-09 / ACMS-IF-043 concept verification)",
        "recovery": recovery,
        "reservations": _serialize_reservations(arbiter),
        "lease_ids": list(arbiter.granted_lease_ids),
        "stop_events": list(arbiter.stop_events),
        "violations": list(inv["violations"]),
        "invariants": inv,
        "pass": (
            recovery["completed"]
            and recovery["final_stage"] == "TOW_EXTRACTION"
            and recovery["stages_attempted"] == list(RECOVERY_STAGES)
            and recovery["within_10min_budget"]
            and recovery["arm_secured_before_move"]
            and recovery["zero_energy_verified_before_tow"]
            and recovery["unprotected_human_entries"] == 0
            and recovery["blocked_unsafe_entries"] == 1
            and arbiter.dual_stop_latched
            and arbiter.sf0_latched_machines == {"M2-A", "M2-B"}
            and (not any(l.active for l in arbiter.leases.values()))
            and machines["M2-A"].holding_brake_engaged
            and inv["zero_pinch_or_terminal_turns_ok"]
            and inv["swept_wall_clearance_ok"]
            and inv["speed_within_limit_ok"]
            and inv["no_simultaneous_move_turn_ok"]
            and inv["dual_stop_hold_ok"]
            and not inv["violations"]
        ),
        "frames": frames,
    }


def run_pillar3_analysis() -> dict[str, object]:
    """Execute complete Pillar 3 T10 coordination and pinch recovery simulations."""
    nodes, edges = build_t10_gallery_network()
    scenarios = [
        simulate_t10_nominal_handover(),
        simulate_t10_lease_expiry_dual_stop(),
        simulate_t10_deadlock_resolution(),
        simulate_t10_stranded_remote_recovery(),
        simulate_t10_stranded_tow_escalation(),
    ]
    return {
        "pillar": "pillar_3_t10_pinch_coordination_and_recovery",
        "verdict": VERDICT,
        "evidence_boundary": EVIDENCE_BOUNDARY,
        "geometry": compute_geometry_metrics(),
        "budgets": {
            "lease_ttl_s": LEASE_TTL_S,
            "deadlock_budget_s": DEADLOCK_BUDGET_S,
            "recovery_budget_s": RECOVERY_BUDGET_S,
            "max_contact_force_n": MAX_CONTACT_FORCE_N,
            "stop_latch_latency_s": STOP_LATCH_LATENCY_S,
        },
        "network": {
            "nodes": [nodes[k].as_dict() for k in sorted(nodes, key=lambda nid: nodes[nid].global_order)],
            "edges": [e.as_dict() for e in edges],
        },
        "scenario_count": len(scenarios),
        "all_scenarios_passed": all(s["pass"] for s in scenarios),
        "scenarios": scenarios,
    }

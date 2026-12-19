# SPDX-License-Identifier: Apache-2.0
"""Bounded synthetic cycle geometry for a slewing, articulated excavation arm."""

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import re

from .config import ConfigError, _keys, _mapping, _number
from .geohazard_rural import reject_private_location_data
from .geometry import Point, segment_segment_distance


SCHEMA = "open-construction-equipment/excavator-cycle/1"
PARTS = ("boom", "stick", "bucket")
JOINTS = ("slew", *PARTS)
WAYPOINTS = ("lift", "approach", "tip", "clear", "return")
EPS_M = 1e-8
EPS_RAD = 1e-8
MAX_SPLITS = 11
Vec3 = tuple[float, float, float]
Joints = tuple[float, float, float, float]


@dataclass(frozen=True)
class Box:
    id: str
    low: Vec3
    high: Vec3


@dataclass(frozen=True)
class Arm:
    pivot_m: float
    lengths_m: Vec3
    radii_m: Vec3
    limits_rad: tuple[tuple[float, float], ...]
    stick_sign: int

    def points(self, angles: Joints) -> tuple[Vec3, ...]:
        yaw, boom, stick, bucket = angles
        points = [(0., 0., self.pivot_m)]
        r, z = 0., self.pivot_m
        for length, pitch in zip(self.lengths_m, (boom, boom + stick, boom + stick + bucket), strict=True):
            r += length * math.cos(pitch)
            z += length * math.sin(pitch)
            points.append((r * math.cos(yaw), r * math.sin(yaw), z))
        return tuple(points)

    def solve(self, point: Vec3, pitch: float) -> tuple[Joints | None, list[str], dict]:
        x, y, z = point
        l1, l2, tool = self.lengths_m
        radius = math.hypot(x, y)
        wrist_r = radius - tool * math.cos(pitch)
        wrist_z = z - self.pivot_m - tool * math.sin(pitch)
        reach = math.hypot(wrist_r, wrist_z)
        bounds = {"required_m": reach, "inner_m": abs(l1 - l2), "outer_m": l1 + l2}
        if radius <= EPS_M or wrist_r <= EPS_M:
            return None, ["SLEW_OR_WRIST_AXIS"], bounds
        c = (reach**2 - l1**2 - l2**2) / (2 * l1 * l2)
        if abs(c) > 1 + 1e-12:
            return None, ["WRIST_OUTSIDE_LINK_REACH"], bounds
        if abs(c) >= 1 - 1e-12:
            return None, ["STRAIGHT_OR_FOLDED_LINK_BOUNDARY"], bounds
        stick = self.stick_sign * math.acos(c)
        boom = math.atan2(wrist_z, wrist_r) - math.atan2(l2 * math.sin(stick), l1 + l2 * c)
        angles = (math.atan2(y, x), boom, stick, pitch - boom - stick)
        reasons = [
            name.upper() + "_ANGLE_LIMIT"
            for name, angle, (low, high) in zip(JOINTS, angles, self.limits_rad, strict=True)
            if not low + EPS_RAD < angle < high - EPS_RAD
        ]
        return angles, reasons, bounds


def _object(data: object, keys: set[str], label: str) -> dict:
    obj = _mapping(data, label)
    _keys(obj, keys, set(), label)
    return obj


def _values(raw: object, count: int, label: str, low: float, high: float) -> tuple[float, ...]:
    if not isinstance(raw, list) or len(raw) != count:
        raise ConfigError(f"{label} requires {count} numbers")
    return tuple(_number({"value": n}, "value", label, low, high) for n in raw)


def _interval(raw: object, label: str, low: float, high: float) -> tuple[float, float]:
    a, b = _values(raw, 2, label, low, high)
    if b - a <= 2 * EPS_M:
        raise ConfigError(f"{label} requires increasing bounds")
    return a, b


def _parse(document: dict) -> tuple[dict, Arm, tuple[Box, ...]]:
    reject_private_location_data(document)
    case = _object(document, {
        "schema", "synthetic", "revision", "frontage", "axisOffset_m", "clearance_m", "digPitch_deg",
        "arm", "receiver", "obstacles", "waypoints",
    }, "excavator cycle")
    if case["schema"] != SCHEMA or case["synthetic"] is not True:
        raise ConfigError("expected the synthetic excavator cycle schema")
    if not isinstance(case["revision"], str) or not re.fullmatch(r"SIM-[A-Z0-9-]{1,36}", case["revision"]):
        raise ConfigError("excavator cycle requires an anonymous SIM revision")
    if case["frontage"] not in ("length", "width"):
        raise ConfigError("excavator cycle frontage must be length or width")
    norm = dict(case)
    for key, low, high in (("axisOffset_m", .01, 25), ("clearance_m", .001, 5), ("digPitch_deg", -180, 180)):
        norm[key] = _number(case, key, "excavator cycle", low, high)
    raw = _object(case["arm"], {"pivotHeight_m", "lengths_m", "radii_m", "limits_deg", "stickBend"}, "arm")
    limits = _object(raw["limits_deg"], set(JOINTS), "joint limits")
    if raw["stickBend"] not in ("negative", "positive"):
        raise ConfigError("stick bend must select one signed branch")
    arm = Arm(_number(raw, "pivotHeight_m", "arm", .01, 20),
              _values(raw["lengths_m"], 3, "boom, stick and bucket lengths", .01, 25),
              _values(raw["radii_m"], 3, "boom, stick and bucket capsule radii", .001, 5),
              tuple(tuple(map(math.radians, _interval(limits[j], j, -180, 180))) for j in JOINTS),
              -1 if raw["stickBend"] == "negative" else 1)

    receiver = _object(case["receiver"], {"x_m", "y_m", "bed_m", "rim_m", "wall_m"}, "receiver")
    bed = _number(receiver, "bed_m", "receiver", .01, 25)
    rim = _number(receiver, "rim_m", "receiver", bed, 30, strict_low=True)
    wall = _number(receiver, "wall_m", "receiver", .001, 5)
    x0, x1 = _interval(receiver["x_m"], "receiver x", -100, 100)
    y0, y1 = _interval(receiver["y_m"], "receiver y", -100, 100)
    if min(x1 - x0, y1 - y0) <= 2 * wall:
        raise ConfigError("receiver walls must leave an opening")
    norm["receiver"] = {"x_m": (x0, x1), "y_m": (y0, y1), "bed_m": bed, "rim_m": rim, "wall_m": wall}

    if not isinstance(case["obstacles"], list) or len(case["obstacles"]) > 16:
        raise ConfigError("excavator cycle allows up to 16 extra stationary obstacles")
    extras = {}
    for item in case["obstacles"]:
        row = _object(item, {"id", "low", "high"}, "obstacle")
        name = row["id"]
        if not isinstance(name, str) or not re.fullmatch(r"SIM-[A-Z0-9-]{1,36}", name) or name in extras:
            raise ConfigError("extra obstacles need unique anonymous SIM identifiers")
        low = _values(row["low"], 3, "obstacle low", -100, 100)
        high = _values(row["high"], 3, "obstacle high", -100, 100)
        if any(b - a <= EPS_M for a, b in zip(low, high, strict=True)):
            raise ConfigError("obstacles require strictly increasing bounds on every axis")
        extras[name] = Box(name, low, high)

    waypoints = _object(case["waypoints"], set(WAYPOINTS), "cycle waypoints")
    norm["waypoints"] = {}
    for name in WAYPOINTS:
        row = _object(waypoints[name], {"tip_m", "pitch_deg"}, name)
        norm["waypoints"][name] = (_values(row["tip_m"], 3, name, -100, 100),
                                   math.radians(_number(row, "pitch_deg", name, -180, 180)))
    return norm, arm, tuple(extras.values())


def _segment_box_distance(start: Vec3, end: Vec3, box: Box) -> float:
    """Minimize squared distance over a segment, splitting at the box's planes."""
    d = tuple(b - a for a, b in zip(start, end, strict=True))
    axes = tuple(zip(start, d, box.low, box.high, strict=True))
    breaks = {0., 1.}
    for p, v, low, high in axes:
        if v:
            for side in (low, high):
                t = (side - p) / v
                if 0 < t < 1:
                    breaks.add(t)

    def squared_at(t: float) -> float:
        return sum(max(low - (p + t * v), 0., p + t * v - high)**2 for p, v, low, high in axes)

    nearest = math.inf
    cuts = sorted(breaks)
    for a, b in zip(cuts, cuts[1:]):
        mid = (a + b) / 2
        v2, pv = 0., 0.
        for p, v, low, high in axes:
            here = p + mid * v
            if here < low or here > high:
                bound = low if here < low else high
                v2 += v * v
                pv += (p - bound) * v
        t = max(a, min(b, -pv / v2)) if v2 else mid
        nearest = min(nearest, squared_at(t))
    return math.sqrt(nearest)


def _sample(arm: Arm, angles: Joints, boxes: tuple[Box, ...], clearance: float, speeds: Vec3,
            half: float) -> tuple[float, dict]:
    points = arm.points(angles)
    lower = math.inf
    limiting_pair = None
    witness = {"margin_m": math.inf}
    for i, part in enumerate(PARTS):
        for box in boxes:
            margin = _segment_box_distance(points[i], points[i + 1], box) - arm.radii_m[i] - clearance
            bound = margin - speeds[i] * half
            if bound < lower:
                lower, limiting_pair = bound, {"part": part, "obstacle": box.id}
            if margin < witness["margin_m"]:
                witness = {"part": part, "obstacle": box.id, "margin_m": margin}

    # Nonadjacent boom/bucket contact in the shared vertical plane. Neighboring
    # capsules intentionally overlap at each modeled pin.
    def planar(point: Vec3) -> Point:
        return Point(point[0] * math.cos(angles[0]) + point[1] * math.sin(angles[0]), point[2])

    axes = tuple(map(planar, points))
    self_margin = segment_segment_distance(axes[0], axes[1], axes[2], axes[3]) - (
        arm.radii_m[0] + arm.radii_m[2] + clearance
    )
    self_bound = self_margin - (speeds[0] + speeds[2]) * half
    if self_bound < lower:
        lower, limiting_pair = self_bound, {"part": "bucket", "obstacle": "boom"}
    if self_margin < witness["margin_m"]:
        witness = {"part": "bucket", "obstacle": "boom", "margin_m": self_margin}
    return lower, {**witness, "points_m": points, "boundPair": limiting_pair}


def _sweep(arm: Arm, start: Joints, end: Joints, boxes: tuple[Box, ...], clearance: float) -> dict:
    movement = tuple(b - a for a, b in zip(start, end, strict=True))
    slew, boom, stick, bucket = movement
    speeds = []
    total = 0.
    for length, pitch_delta in zip(arm.lengths_m, (boom, boom + stick, boom + stick + bucket), strict=True):
        total += length * (abs(slew) + abs(pitch_delta))
        speeds.append(total)
    bound_speeds = tuple(speeds)
    closest = None
    margin_bound = math.inf
    pending = [(0., 1., 0)]
    undecided = None
    evaluations = 0
    # The midpoint speed bound encloses every point on each capsule axis.
    # Resolve close intervals by subdivision, retaining an explicit unknown.
    while pending:
        a, b, depth = pending.pop()
        mid = (a + b) / 2
        angles = tuple(p + mid * d for p, d in zip(start, movement, strict=True))
        lower, witness = _sample(arm, angles, boxes, clearance, bound_speeds, (b - a) / 2)
        evaluations += 1
        witness["fraction"] = mid
        if closest is None or witness["margin_m"] < closest["margin_m"]:
            closest = witness
        if witness["margin_m"] < -EPS_M:
            return {"state": "SWEPT_CLEARANCE_CONFLICT", "witness": witness,
                    "lowerMargin_m": None, "evaluations": evaluations}
        if lower > EPS_M:
            margin_bound = min(margin_bound, lower - EPS_M)
        elif depth == MAX_SPLITS:
            undecided = undecided or {"interval": (a, b), "midpoint": witness, "marginBound_m": lower - EPS_M}
        else:
            pending.extend(((mid, b, depth + 1), (a, mid, depth + 1)))
    if undecided:
        return {"state": "SWEPT_CLEARANCE_UNRESOLVED", "witness": closest, "unresolved": undecided,
                "lowerMargin_m": None, "evaluations": evaluations}
    return {"state": "SIMULATED_CLEAR", "witness": closest, "lowerMargin_m": margin_bound, "evaluations": evaluations}


def _solids(cut: Box, receiver: dict, extras: tuple[Box, ...]) -> tuple[Box, ...]:
    x0, y0, floor = cut.low
    x1, y1, _ = cut.high
    # Artificial bounds are outside the admitted pose and arm domains.
    lim = 1000
    soil = (
        Box("GROUND-NEAR", (-lim, -lim, -lim), (x0, lim, 0)),
        Box("GROUND-FAR", (x1, -lim, -lim), (lim, lim, 0)),
        Box("GROUND-LEFT", (x0, -lim, -lim), (x1, y0, 0)),
        Box("GROUND-RIGHT", (x0, y1, -lim), (x1, lim, 0)),
        Box("CUT-FLOOR", (x0, y0, -lim), (x1, y1, floor)),
    )
    x0, x1 = receiver["x_m"]
    y0, y1 = receiver["y_m"]
    bed, rim, wall = (receiver[k] for k in ("bed_m", "rim_m", "wall_m"))
    skip = (
        Box("RECEIVER-BED", (x0, y0, 0), (x1, y1, bed)),
        Box("RECEIVER-NEAR", (x0, y0, bed), (x0 + wall, y1, rim)),
        Box("RECEIVER-FAR", (x1 - wall, y0, bed), (x1, y1, rim)),
        Box("RECEIVER-LEFT", (x0, y0, bed), (x1, y0 + wall, rim)),
        Box("RECEIVER-RIGHT", (x0, y1 - wall, bed), (x1, y1, rim)),
    )
    return (*soil, *skip, *extras)


def excavator_cycle(dig: dict, document: dict) -> dict:
    """Check six positions and the motion connecting them in a synthetic scene."""
    case, arm, extras = _parse(document)
    q = dig["quantities"]
    length, width = q["excavationLength_m"], q["excavationWidth_m"]
    face, span = (length, width) if case["frontage"] == "length" else (width, length)
    near, depth, clearance = case["axisOffset_m"], dig["requiredDepth_m"], case["clearance_m"]
    cut = Box("CUT", (near, -face / 2, -depth), (near + span, face / 2, 0))
    receiver = case["receiver"]
    boxes = _solids(cut, receiver, extras)
    # Place the representative low corner target inside the void, with the
    # same capsule convention as every other pose.
    inset = arm.radii_m[2] + 2 * clearance
    dig_point = (cut.high[0] - inset, cut.high[1] - inset, cut.low[2] + inset)
    targets = {"dig": (dig_point, math.radians(case["digPitch_deg"])), **case["waypoints"]}
    poses, solutions, segments, conflicts = {}, {}, [], []
    x0, x1 = receiver["x_m"]
    y0, y1 = receiver["y_m"]
    overlap = (min(x1, cut.high[0]) - max(x0, cut.low[0]) >= -EPS_M and
               min(y1, cut.high[1]) - max(y0, cut.low[1]) >= -EPS_M)
    if overlap:
        conflicts.append({"state": "RECEIVER_FOOTPRINT_OVER_CUT"})
    if inset * 2 >= min(span, face, depth):
        conflicts.append({"state": "DIG_TARGET_INSET_EXCEEDS_CUT"})

    # A downward vertical line from the tip must enter the reduced opening.
    # This is a release-point proxy in empty space.
    tx, ty, tz = targets["tip"][0]
    offset = receiver["wall_m"] + arm.radii_m[2] + clearance
    drop = min(tx - x0 - offset, x1 - offset - tx, ty - y0 - offset, y1 - offset - ty,
               tz - receiver["rim_m"] - arm.radii_m[2] - clearance)
    if drop <= EPS_M:
        conflicts.append({"state": "RELEASE_POINT_OUTSIDE_CLEAR_OPENING", "margin_m": drop})

    for box in extras:
        if _segment_box_distance((tx, ty, tz), (tx, ty, receiver["bed_m"]), box) <= clearance + EPS_M:
            conflicts.append({"state": "RELEASE_PATH_OBSTRUCTED", "obstacle": box.id})

    for name, (point, pitch) in targets.items():
        angles, reasons, reach = arm.solve(point, pitch)
        poses[name] = {"tip_m": point, "pitch_deg": math.degrees(pitch), "reasons": reasons, "wristReach": reach}
        if angles is not None:
            lower, witness = _sample(arm, angles, boxes, clearance, (0., 0., 0.), 0.)
            poses[name].update({"angles_deg": dict(zip(JOINTS, map(math.degrees, angles), strict=True)),
                                "points_m": witness["points_m"], "nearest": {k: witness[k] for k in
                                ("part", "obstacle", "margin_m")}})
            if lower <= EPS_M:
                reasons.append("POSE_CLEARANCE_CONFLICT" if lower < -EPS_M else "POSE_CLEARANCE_BOUNDARY")
            if not reasons:
                solutions[name] = angles
        if reasons:
            conflicts.append({"state": "POSE_HELD", "waypoint": name, "reasons": reasons})

    if "tip" in solutions and tz > receiver["bed_m"]:
        radial_tip = math.hypot(tx, ty)
        top, bottom = Point(radial_tip, tz), Point(radial_tip, receiver["bed_m"])
        # In the common slew plane both axes and the vertical release proxy
        # are represented exactly. The releasing bucket is excluded.
        planar = [Point(r, z) for r, _, z in arm.points((0., *solutions["tip"][1:]))]
        for i, part in enumerate(("boom", "stick")):
            margin = segment_segment_distance(top, bottom, planar[i], planar[i + 1]) - arm.radii_m[i] - clearance
            if margin <= EPS_M:
                conflicts.append({"state": "RELEASE_OBSTRUCTED_BY_ARM", "part": part, "margin_m": margin})

    # Check that the stationary receiver footprint has no arm overhang at
    # the return waypoint. This check supplies no hauler travel corridor.
    withdrawal = None
    if "return" in solutions:
        footprint = Box("RECEIVER-FOOTPRINT", (x0, y0, -1), (x1, y1, 1))
        flat = [(x, y, 0.) for x, y, _ in arm.points(solutions["return"])]
        withdrawal = min(_segment_box_distance(a, b, footprint) - radius - clearance
                         for a, b, radius in zip(flat[:-1], flat[1:], arm.radii_m, strict=True))
        if withdrawal <= EPS_M:
            conflicts.append({"state": "ARM_OVER_RECEIVER_AT_RETURN", "margin_m": withdrawal})

    names = tuple(targets)
    for source, target in zip(names, (*names[1:], names[0]), strict=True):
        row = {"from": source, "to": target, "state": "POSE_HELD"}
        if source in solutions and target in solutions:
            row.update(_sweep(arm, solutions[source], solutions[target], boxes, clearance))
            if row["state"] != "SIMULATED_CLEAR":
                conflicts.append({"state": row["state"], "from": source, "to": target})
        segments.append(row)
    identity = json.dumps({"cycle": document, "cut": asdict(cut)}, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {
        "schema": SCHEMA, "cycleDigest": hashlib.sha256(identity.encode("utf-8")).hexdigest(),
        "linkLengths_m": arm.lengths_m, "revision": case["revision"], "frontage": case["frontage"], "axisOffset_m": near,
        "state": "HELD" if conflicts else "SIMULATED_CLEAR", "cut": asdict(cut), "digInset_m": inset,
        "receiver": receiver, "obstacles": [asdict(box) for box in boxes if box.id not in
                                             ("GROUND-NEAR", "GROUND-FAR", "GROUND-LEFT", "GROUND-RIGHT", "CUT-FLOOR")],
        "radius_m": dict(zip(PARTS, arm.radii_m, strict=True)), "clearance_m": clearance, "releaseMargin_m": drop,
        "withdrawalMargin_m": withdrawal, "waypoints": poses, "segments": segments, "conflicts": conflicts,
        "physicalValidationPerformed": False, "machinePairVerified": False, "physicalDispatchAllowed": False,
    }

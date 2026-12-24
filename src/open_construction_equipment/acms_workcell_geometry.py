# SPDX-License-Identifier: Apache-2.0
"""Synthetic service-bay parameters and conservative swept-box checks."""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
from math import cos, hypot, isfinite, radians, sin
from typing import Iterable


Vec3 = tuple[float, float, float]
Point = tuple[float, float]


@dataclass(frozen=True)
class Geometry:
    """Editable model inputs in metres, except the keyed yaw tolerance."""

    aisle_width_m: float = 1.40
    crawler_length_m: float = 0.94
    crawler_width_m: float = 0.72
    opening_width_m: float = 0.63
    opening_height_m: float = 0.46
    cartridge_depth_m: float = 0.56
    cartridge_width_m: float = 0.51
    cartridge_height_m: float = 0.28
    tool_stroke_m: float = 1.12
    clearance_m: float = 0.02
    keyed_lateral_tolerance_m: float = 0.02
    keyed_yaw_tolerance_deg: float = 3.0

    @classmethod
    def from_values(cls, values: object) -> Geometry:
        if not isinstance(values, dict):
            raise ValueError("geometry must be a JSON object")
        defaults = cls()
        expected = {field.name for field in fields(cls)}
        unknown = values.keys() - expected
        if unknown:
            raise ValueError("unknown geometry parameter: " + ", ".join(sorted(unknown)))
        for name, value in values.items():
            if type(value) not in (int, float) or not 0 < value <= 2 * getattr(defaults, name) or not isfinite(value):
                raise ValueError(f"{name} must be positive and at most twice its default")
        result = cls(**values)
        if result.opening_width_m > 1.05 or result.opening_height_m > 0.52:
            raise ValueError("the rack opening must fit within the study's 1.05 m x 0.52 m frame")
        return result


@dataclass(frozen=True)
class Box:
    id: str
    label: str
    xyz: Vec3
    size: Vec3
    material: str
    yaw_deg: float = 0.0

    def at(self, xyz: Vec3, yaw_deg: float | None = None) -> Box:
        return Box(
            self.id,
            self.label,
            xyz,
            self.size,
            self.material,
            self.yaw_deg if yaw_deg is None else yaw_deg,
        )

    def footprint(self) -> list[Vec3]:
        return [Pose(self.xyz, self.yaw_deg).map_point((x, y, 0))
                for x, y in ((-self.size[0]/2, -self.size[1]/2), (self.size[0]/2, -self.size[1]/2),
                             (self.size[0]/2, self.size[1]/2), (-self.size[0]/2, self.size[1]/2))]


@dataclass(frozen=True)
class Pose:
    xyz: Vec3
    yaw_deg: float = 0.0

    def map_point(self, local: Vec3) -> Vec3:
        x, y, z = self.xyz
        dx, dy, dz = local
        yaw = self.yaw_deg
        if yaw == 0.0:
            return (x + dx, y + dy, z + dz)
        angle = radians(yaw)
        c, s = cos(angle), sin(angle)
        return (x + dx * c - dy * s, y + dx * s + dy * c, z + dz)

    def place(self, local: Box) -> Box:
        return local.at(self.map_point(local.xyz), self.yaw_deg + local.yaw_deg)

    def toward(self, end: Pose, t: float) -> Pose:
        sx, sy, sz = self.xyz
        ex, ey, ez = end.xyz
        return Pose(
            (sx + (ex - sx) * t, sy + (ey - sy) * t, sz + (ez - sz) * t),
            self.yaw_deg + (end.yaw_deg - self.yaw_deg) * t,
        )


def axes(yaw_deg: float) -> tuple[Point, Point]:
    angle = radians(yaw_deg)
    c, s = cos(angle), sin(angle)
    return (c, s), (-s, c)


def dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def separation(a: Box, b: Box) -> float:
    """Greatest signed projection gap on the separating axes of two boxes."""
    ax, ay, az = a.xyz
    bx, by, bz = b.xyz
    dx = bx - ax
    dy = by - ay
    dz = bz - az
    asx, asy, asz = a.size
    bsx, bsy, bsz = b.size
    gz = abs(dz) - (asz + bsz) * 0.5
    ayaw = a.yaw_deg
    byaw = b.yaw_deg
    if ayaw == 0.0 and byaw == 0.0:
        gx = abs(dx) - (asx + bsx) * 0.5
        gy = abs(dy) - (asy + bsy) * 0.5
        return gz if (gz >= gx and gz >= gy) else (gx if gx >= gy else gy)
    if ayaw == 0.0:
        ca, sa = 1.0, 0.0
    else:
        ra = radians(ayaw)
        ca, sa = cos(ra), sin(ra)
    if byaw == 0.0:
        cb, sb = 1.0, 0.0
    else:
        rb = radians(byaw)
        cb, sb = cos(rb), sin(rb)
    # Four planar separating axes: a_u=(ca,sa), a_v=(-sa,ca), b_u=(cb,sb), b_v=(-sb,cb)
    c_ab = abs(ca * cb + sa * sb)
    s_ab = abs(sb * ca - cb * sa)
    g0 = abs(ca * dx + sa * dy) - (asx + c_ab * bsx + s_ab * bsy) * 0.5
    g1 = abs(-sa * dx + ca * dy) - (asy + s_ab * bsx + c_ab * bsy) * 0.5
    g2 = abs(cb * dx + sb * dy) - (c_ab * asx + s_ab * asy + bsx) * 0.5
    g3 = abs(-sb * dx + cb * dy) - (s_ab * asx + c_ab * asy + bsy) * 0.5
    best = gz
    if g0 > best:
        best = g0
    if g1 > best:
        best = g1
    if g2 > best:
        best = g2
    if g3 > best:
        best = g3
    return best


@dataclass(frozen=True)
class Clearance:
    lower_m: float
    witness_m: float
    required_m: float
    moving: Box
    blocker: Box
    t: float

    @property
    def status(self) -> str:
        threshold = self.required_m - min(1e-10, self.required_m * 1e-9)
        if self.witness_m < threshold:
            return "held"
        if self.lower_m < threshold:
            return "uncertified"
        return "clear"

    def priority(self) -> tuple[int, float]:
        return {"held": 0, "uncertified": 1, "clear": 2}[self.status], self.lower_m

    def as_record(self) -> dict:
        return {
            "kind": "clearance", "status": self.status,
            "lower_m": round(self.lower_m, 7), "witness_m": round(self.witness_m, 7),
            "required_m": self.required_m, "component": self.moving.label,
            "blocker": self.blocker.label, "blocker_id": self.blocker.id,
            "t": round(self.t, 6), "outline_m": self.moving.footprint(),
            "blocker_outline_m": self.blocker.footprint(),
        }


@dataclass(frozen=True)
class Motion:
    start: Pose
    end: Pose
    parts: tuple[Box, ...]

    def poses(self, t: float) -> list[Box]:
        pose = self.start.toward(self.end, t)
        return [pose.place(part) for part in self.parts]

    def check(self, obstacles: Iterable[Box], required_m: float) -> Clearance:
        obstacles = tuple(obstacles)
        best: Clearance | None = None
        for part in self.parts:
            for obstacle in obstacles:
                candidate = self._against(part, obstacle, required_m, best=best)
                if best is None or candidate.priority() < best.priority():
                    best = candidate
        if best is None:
            raise ValueError("Motion.check() requires at least one part and one obstacle")
        return best

    def _against(
        self,
        part: Box,
        blocker: Box,
        required: float,
        *,
        best: Clearance | None = None,
    ) -> Clearance:
        sx, sy, sz = self.start.xyz
        ex, ey, ez = self.end.xyz
        dx, dy, dz = ex - sx, ey - sy, ez - sz
        delta = (dx, dy, dz)
        syaw = self.start.yaw_deg
        dyaw = self.end.yaw_deg - syaw
        angle = radians(abs(dyaw))
        px, py, pz = part.xyz
        pyaw = part.yaw_deg
        asx, asy, asz = part.size
        pid, plabel, psize, pmat = part.id, part.label, part.size, part.material
        speed_bound = hypot(dx, dy, dz) + angle * (hypot(px, py) + hypot(asx, asy) * 0.5)

        bx, by, bz = blocker.xyz
        bsx, bsy, bsz = blocker.size
        byaw = blocker.yaw_deg
        if byaw == 0.0:
            cb, sb = 1.0, 0.0
        else:
            rb = radians(byaw)
            cb, sb = cos(rb), sin(rb)
        half_sz = (asz + bsz) * 0.5
        half_sx = (asx + bsx) * 0.5
        half_sy = (asy + bsy) * 0.5
        threshold = required - min(1e-10, required * 1e-9)

        def sample_pose_xyz_yaw(t: float) -> tuple[float, float, float, float]:
            yaw = syaw + dyaw * t
            if yaw == 0.0:
                return (sx + dx * t + px, sy + dy * t + py, sz + dz * t + pz, pyaw)
            rad = radians(yaw)
            c, s = cos(rad), sin(rad)
            return (sx + dx * t + px * c - py * s, sy + dy * t + px * s + py * c, sz + dz * t + pz, yaw + pyaw)

        def sample(t: float) -> Box:
            wx, wy, wz, wyaw = sample_pose_xyz_yaw(t)
            return Box(pid, plabel, (wx, wy, wz), psize, pmat, wyaw)

        # A box translating along one of its axes sweeps out a single, exact box.
        moving = sample(0.5)
        u, v = axes(moving.yaw_deg)
        travel = abs(dot(u, (dx, dy))), abs(dot(v, (dx, dy))), abs(dz)
        if angle == 0 and sum(length > 1e-10 for length in travel) <= 1:
            swept = Box(pid, plabel, moving.xyz, (asx + travel[0], asy + travel[1], asz + travel[2]), pmat, moving.yaw_deg)
            start = sample(0.0)
            distance_squared = dx * dx + dy * dy + dz * dz
            projected = (bx - start.xyz[0]) * dx + (by - start.xyz[1]) * dy + (bz - start.xyz[2]) * dz
            t = min(1.0, max(0.0, projected / distance_squared)) if distance_squared else 0.0
            witness = sample(t)
            return Clearance(separation(swept, blocker), separation(witness, blocker),
                             required, witness, blocker, t)

        # When angle == 0 all candidate separating axes (*a_axes, *b_axes, z) are fixed,
        # so separation(sample(t), blocker) is Lipschitz with constant speed_bound and
        # every subinterval's lower bound is >= the [0, 1] midpoint bound. When angle > 0,
        # a_axes(t) rotates so mid_gap - speed_bound * 0.5 is not a valid lower bound on
        # separation(sample(t), blocker) and must not short-circuit subdivision.
        if angle == 0:
            mid_gap = separation(moving, blocker)
            mid_bound = mid_gap - speed_bound * 0.5
            coarse = Clearance(mid_bound, mid_gap, required, moving, blocker, 0.5)
            if coarse.status == "clear" and best is not None and (
                best.status != "clear" or coarse.lower_m > best.lower_m
            ):
                return coarse

        def visit(lo: float, hi: float, depth: int) -> tuple[int, float, float, float, float, float, float, float]:
            t = (lo + hi) * 0.5
            wx, wy, wz, wyaw = sample_pose_xyz_yaw(t)
            ddx = bx - wx
            ddy = by - wy
            gz = abs(bz - wz) - half_sz
            if wyaw == 0.0 and byaw == 0.0:
                gx = abs(ddx) - half_sx
                gy = abs(ddy) - half_sy
                gap = gz if (gz >= gx and gz >= gy) else (gx if gx >= gy else gy)
            else:
                if wyaw == 0.0:
                    ca, sa = 1.0, 0.0
                else:
                    ra = radians(wyaw)
                    ca, sa = cos(ra), sin(ra)
                c_ab = abs(ca * cb + sa * sb)
                s_ab = abs(sb * ca - cb * sa)
                g0 = abs(ca * ddx + sa * ddy) - (asx + c_ab * bsx + s_ab * bsy) * 0.5
                g1 = abs(-sa * ddx + ca * ddy) - (asy + s_ab * bsx + c_ab * bsy) * 0.5
                g2 = abs(cb * ddx + sb * ddy) - (c_ab * asx + s_ab * asy + bsx) * 0.5
                g3 = abs(-sb * ddx + cb * ddy) - (s_ab * asx + c_ab * asy + bsy) * 0.5
                gap = gz
                if g0 > gap:
                    gap = g0
                if g1 > gap:
                    gap = g1
                if g2 > gap:
                    gap = g2
                if g3 > gap:
                    gap = g3
            bound = gap - speed_bound * (hi - lo) * 0.5
            if gap < threshold:
                return (0, bound, gap, t, wx, wy, wz, wyaw)
            if bound >= threshold:
                return (2, bound, gap, t, wx, wy, wz, wyaw)
            if depth == 8:
                return (1, bound, gap, t, wx, wy, wz, wyaw)
            left = visit(lo, t, depth + 1)
            right = visit(t, hi, depth + 1)
            return left if (left[0], left[1]) <= (right[0], right[1]) else right

        best_leaf = visit(0.0, 1.0 / 16.0, 0)
        for i in range(1, 16):
            cand = visit(i / 16.0, (i + 1) / 16.0, 0)
            if (cand[0], cand[1]) < (best_leaf[0], best_leaf[1]):
                best_leaf = cand
        _, bound, gap, t, wx, wy, wz, wyaw = best_leaf
        return Clearance(bound, gap, required, Box(pid, plabel, (wx, wy, wz), psize, pmat, wyaw), blocker, t)

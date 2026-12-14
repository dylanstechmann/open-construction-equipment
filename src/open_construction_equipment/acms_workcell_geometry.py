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
        return replace(self, xyz=xyz, yaw_deg=self.yaw_deg if yaw_deg is None else yaw_deg)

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
        (ux, uy), (vx, vy) = axes(self.yaw_deg)
        return (x + dx * ux + dy * vx, y + dx * uy + dy * vy, z + dz)

    def place(self, local: Box) -> Box:
        return local.at(self.map_point(local.xyz), self.yaw_deg + local.yaw_deg)

    def toward(self, end: Pose, t: float) -> Pose:
        x, y, z = (a + (b - a) * t for a, b in zip(self.xyz, end.xyz, strict=True))
        return Pose((x, y, z), self.yaw_deg + (end.yaw_deg - self.yaw_deg) * t)


def axes(yaw_deg: float) -> tuple[Point, Point]:
    angle = radians(yaw_deg)
    c, s = cos(angle), sin(angle)
    return (c, s), (-s, c)


def dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def separation(a: Box, b: Box) -> float:
    """Greatest signed projection gap on the separating axes of two boxes."""
    dx, dy, dz = (q - p for p, q in zip(a.xyz, b.xyz, strict=True))
    a_axes, b_axes = axes(a.yaw_deg), axes(b.yaw_deg)
    gaps = [abs(dz) - (a.size[2] + b.size[2]) / 2]
    for axis in (*a_axes, *b_axes):
        a_radius = (abs(dot(axis, a_axes[0])) * a.size[0] + abs(dot(axis, a_axes[1])) * a.size[1]) / 2
        b_radius = (abs(dot(axis, b_axes[0])) * b.size[0] + abs(dot(axis, b_axes[1])) * b.size[1]) / 2
        gaps.append(abs(dot(axis, (dx, dy))) - a_radius - b_radius)
    return max(gaps)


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
        delta = tuple(b - a for a, b in zip(self.start.xyz, self.end.xyz, strict=True))
        angle = radians(abs(self.end.yaw_deg - self.start.yaw_deg))
        speed_bound = hypot(*delta) + angle * (hypot(*part.xyz[:2]) + hypot(*part.size[:2]) / 2)

        def sample(t: float) -> Box:
            return self.start.toward(self.end, t).place(part)

        # A box translating along one of its axes sweeps out a single, exact box.
        moving = sample(0.5)
        u, v = axes(moving.yaw_deg)
        travel = abs(dot(u, delta[:2])), abs(dot(v, delta[:2])), abs(delta[2])
        if angle == 0 and sum(length > 1e-10 for length in travel) <= 1:
            swept = replace(moving, size=tuple(a + b for a, b in zip(moving.size, travel, strict=True)))
            start = sample(0)
            distance_squared = dot(delta[:2], delta[:2]) + delta[2] ** 2
            projected = sum((q - p) * d for p, q, d in zip(start.xyz, blocker.xyz, delta, strict=True))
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

        def visit(lo: float, hi: float, depth: int) -> Clearance:
            t = (lo + hi) / 2
            witness = sample(t)
            gap = separation(witness, blocker)
            # The separating plane at the midpoint stays valid if no moving point
            # can reach it within this interval. This includes off-centre payloads.
            bound = gap - speed_bound * (hi - lo) / 2
            result = Clearance(bound, gap, required, witness, blocker, t)
            if result.status != "uncertified" or depth == 8:
                return result
            halves = (visit(lo, t, depth + 1), visit(t, hi, depth + 1))
            return min(halves, key=Clearance.priority)

        # Coarse intervals keep the reported lower bound useful even well clear.
        results = (visit(i / 16, (i + 1) / 16, 0) for i in range(16))
        return min(results, key=Clearance.priority)

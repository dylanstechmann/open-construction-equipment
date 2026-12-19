# SPDX-License-Identifier: Apache-2.0
"""Gravity-only cylinder and track contact screening on a synthetic arm path."""

from dataclasses import dataclass
import math
import re

from .config import ConfigError, _keys, _mapping, _number
from .excavator_cycle import JOINTS, PARTS, WAYPOINTS, _interval, _values
from .geohazard_rural import reject_private_location_data


SCHEMA = "open-construction-equipment/excavator-load/1"
G = 9.80665 / 1000  # kN/kg
EPS = 1e-8
MAX_DEPTH = 12
CM3_PER_M3 = 1_000_000


@dataclass(frozen=True)
class Tracks:
    center: tuple[float, float]
    a: float                     # half contact length
    b: float                     # half shoe width
    d: float                     # half track-center spacing
    allowance: float            # synthetic pressure comparator, kPa

    @property
    def area(self) -> float:
        return 8 * self.a * self.b

    @property
    def jx(self) -> float:
        return self.area * self.a**2 / 3

    @property
    def jy(self) -> float:
        return self.area * (self.d**2 + self.b**2 / 3)

    def footprint(self) -> list[dict]:
        x, y = self.center
        return [{"side": side, "low_m": (x - self.a, yc - self.b), "high_m": (x + self.a, yc + self.b)}
                for side, yc in (("left", y + self.d), ("right", y - self.d))]

    def pressure(self, weight: float, mx: float, my: float) -> dict:
        """Affine full-contact fit. Moment inputs are vertical-load first moments."""
        peak = abs(mx) * self.a / self.jx + abs(my) * (self.d + self.b) / self.jy
        mean = weight / self.area
        lateral = my * self.d * self.area / (2 * self.jy)
        return {"mean_kPa": mean, "minimum_kPa": mean - peak, "maximum_kPa": mean + peak,
                "leftTrack_kN": weight / 2 + lateral, "rightTrack_kN": weight / 2 - lateral,
                "resultant_m": (mx / weight, my / weight),
                "longitudinalTipMargin_kNm": weight * self.a - abs(mx),
                "lateralTipMargin_kNm": weight * (self.d + self.b) - abs(my)}


@dataclass(frozen=True)
class Cylinder:
    parent: tuple[float, float]
    child: tuple[float, float]
    length: tuple[float, float]
    bore_area: float
    rod_side_area: float
    allowance: float

    def geometry(self, joint: float) -> tuple[float, float]:
        x, z = self.parent
        u, v = self.child
        c, s = math.cos(joint), math.sin(joint)
        dx, dz = c * u - s * v, s * u + c * v
        return math.hypot(dx - x, dz - z), x * dz - z * dx


@dataclass(frozen=True)
class Model:
    tracks: Tracks
    fixed_cg: tuple[float, float]
    fixed_kg: float
    house_kg: float
    house_r: float
    link_kg: tuple[float, ...]
    link_cg: tuple[float, ...]
    material_cg: float
    cylinders: tuple[Cylinder, ...]


def _obj(raw: object, fields: set[str], label: str) -> dict:
    data = _mapping(raw, label)
    _keys(data, fields, set(), label)
    return data


def _parse(raw: dict) -> Model:
    reject_private_location_data(raw)
    _obj(raw, {"schema", "synthetic", "cycleRevision", "cycleDigest", "tracks", "mass", "cylinders"}, "arm load case")
    if raw["schema"] != SCHEMA or raw["synthetic"] is not True:
        raise ConfigError("expected the synthetic excavator load schema")
    for key, pattern in (("cycleRevision", r"SIM-[A-Z0-9-]{1,36}"), ("cycleDigest", r"[0-9a-f]{64}")):
        if not isinstance(raw[key], str) or not re.fullmatch(pattern, raw[key]):
            raise ConfigError(f"invalid excavator load {key}")
    track = _obj(raw["tracks"], {"center_m", "contactLength_m", "shoeWidth_m", "centerSpacing_m", "bearingAllowance_kPa"},
                 "track contact")
    a, b, d = (_number(track, key, "track contact", .01, 40) / 2
               for key in ("contactLength_m", "shoeWidth_m", "centerSpacing_m"))
    if b >= d:
        raise ConfigError("two track footprints must be separated")
    tracks = Tracks(_values(track["center_m"], 2, "track center", -40, 40), a, b, d,
                    _number(track, "bearingAllowance_kPa", "track contact", .01, 1e6))
    mass = _obj(raw["mass"], {"fixedKg", "fixedCg_m", "houseKg", "houseRadialCg_m", "linkKg",
                             "linkCgFractions", "materialCgFraction"}, "mass")
    cyl = _obj(raw["cylinders"], set(PARTS), "cylinders")
    cylinders = []
    for part in PARTS:
        row = _obj(cyl[part], {"parentPin_m", "childPin_m", "lengthRange_m",
                               "bore_m", "rod_m", "differentialAllowance_MPa"}, part)
        parent = _values(row["parentPin_m"], 2, part + " parent pin", -25, 25)
        child = _values(row["childPin_m"], 2, part + " child pin", -25, 25)
        # A pivot on the joint axis gives no pitch authority.
        if min(math.hypot(*parent), math.hypot(*child)) <= .001:
            raise ConfigError(f"{part} cylinder pins must be away from the joint axis")
        length = _interval(row["lengthRange_m"], part + " length range", .001, 60)
        bore = _number(row, "bore_m", part, .002, 2)
        rod = _number(row, "rod_m", part, .001, bore - .001)
        area = math.pi * bore**2 / 4
        rod_side = math.pi * (bore**2 - rod**2) / 4
        cylinders.append(Cylinder(parent, child, length, area, rod_side,
                                  _number(row, "differentialAllowance_MPa", part, .001, 1e4)))
    return Model(tracks, _values(mass["fixedCg_m"], 2, "fixed CG", -40, 40),
                 _number(mass, "fixedKg", "mass", .1, 1e6), _number(mass, "houseKg", "mass", .1, 1e6),
                 _number(mass, "houseRadialCg_m", "mass", -40, 40),
                 _values(mass["linkKg"], 3, "boom, stick and bucket mass", .01, 1e6),
                 _values(mass["linkCgFractions"], 3, "link CG fractions", 0, 1),
                 _number(mass, "materialCgFraction", "mass", 0, 1),
                 tuple(cylinders))


def pass_loads(transfers: list[dict], bucket_cm3: int, density: float) -> dict:
    """Group full-first bucket passes, retaining a transfer witness for each volume."""
    _number({"density": density}, "density", "bucket pass", 0, 1e9, strict_low=True)
    if type(bucket_cm3) is not int or bucket_cm3 <= 0 or not transfers:
        raise ConfigError("a bucket-pass ledger needs a positive capacity and scheduled transfers")
    by_volume = {}
    for row in transfers:
        remaining, count = row["volume_cm3"], row["bucketPasses"]
        if (type(remaining) is not int or remaining <= 0 or type(count) is not int
                or count != (remaining + bucket_cm3 - 1) // bucket_cm3):
            raise ConfigError("earthwork schedule contains inconsistent bucket passes")
        for number in range(1, count + 1):
            volume = min(remaining, bucket_cm3)
            remaining -= volume
            band = by_volume.setdefault(volume, {"volume_cm3": volume,
                                                 "payload_kg": volume * density / CM3_PER_M3,
                                                 "passes": 0, "firstTransfer": row["transfer"],
                                                 "firstPass": number})
            band["passes"] += 1
    bands = [by_volume[k] for k in sorted(by_volume)]
    return {"looseDensity_kg_m3": density, "bucket_cm3": bucket_cm3, "bands": bands,
            "maximum": bands[-1], "totalPasses": sum(row["passes"] for row in bands)}


@dataclass(frozen=True)
class Leg:
    """Fixed mass and joint-space speed bounds for one angular interpolation."""

    model: Model
    coefficients: tuple[float, ...]  # kNm per cosine term
    house: float
    weight: float
    bias: tuple[float, float]
    move: tuple[float, ...]
    tip_rate: float
    pressure_rate: float
    torque_rates: tuple[float, ...]

    @classmethod
    def create(cls, model: Model, lengths: tuple, payload: float, start: tuple, end: tuple) -> "Leg":
        moving = model.house_kg + sum(model.link_kg) + payload
        coefficients = tuple(
            G * length * (cg * mass + sum(model.link_kg[i+1:]) + payload * (model.material_cg if i == 2 else 1))
            for i, (length, cg, mass) in enumerate(zip(lengths, model.link_cg, model.link_kg, strict=True))
        )
        house = G * model.house_kg * model.house_r
        move = tuple(y - x for x, y in zip(start, end, strict=True))
        pitch_rates = _pitches(move)
        terms = [c * abs(rate) for c, rate in zip(coefficients, pitch_rates, strict=True)]
        torque_rates = tuple(sum(terms[i:]) for i in range(3))
        tip_rate = torque_rates[0] + (abs(house) + sum(coefficients)) * abs(move[0])
        tracks = model.tracks
        pressure_rate = tip_rate * (tracks.a / tracks.jx + (tracks.d + tracks.b) / tracks.jy)
        weight = G * (model.fixed_kg + moving)
        bias = tuple(G * model.fixed_kg * cg - center * weight
                     for cg, center in zip(model.fixed_cg, tracks.center, strict=True))
        return cls(model, coefficients, house, weight, bias, move, tip_rate, pressure_rate, torque_rates)

    def inspect(self, angles: tuple, half: float) -> tuple[dict, dict, dict]:
        term = [c * math.cos(a) for c, a in zip(self.coefficients, _pitches(angles), strict=True)]
        torque = [sum(term[i:]) for i in range(3)]
        yaw = angles[0]
        radial = self.house + torque[0]
        mx = self.bias[0] + radial * math.cos(yaw)
        my = self.bias[1] + radial * math.sin(yaw)
        tracks = self.model.tracks
        ground = tracks.pressure(self.weight, mx, my)
        values = {
            "TRACK_CONTACT": ground["minimum_kPa"],
            "TRACK_PRESSURE_LIMIT": tracks.allowance - ground["maximum_kPa"],
            "LONGITUDINAL_TIP": ground["longitudinalTipMargin_kNm"],
            "LATERAL_TIP": ground["lateralTipMargin_kNm"],
        }
        safe = {k: v - half * (self.pressure_rate if k.startswith("TRACK_") else self.tip_rate)
                for k, v in values.items()}
        assemblies = {}
        for i, (part, cylinder) in enumerate(zip(PARTS, self.model.cylinders, strict=True)):
            length, cross = cylinder.geometry(angles[i+1])
            link_rate = abs(self.move[i+1]) * math.hypot(*cylinder.child)
            cross_rate = math.hypot(*cylinder.parent) * link_rate
            length_span = link_rate * half
            minimum_cross = abs(cross) - cross_rate * half
            stroke = min(length - cylinder.length[0], cylinder.length[1] - length)
            key = part.upper()
            values[key + "_STROKE"] = stroke
            safe[key + "_STROKE"] = stroke - length_span
            lever = cross / length if length > EPS else None
            values[key + "_LEVERAGE"] = abs(lever) if lever is not None else None
            safe[key + "_LEVERAGE"] = minimum_cross / (length + length_span) if minimum_cross > EPS else None

            # A negative sign requires the rod side even at positive joint torque.
            force = torque[i] / lever if lever is not None and abs(cross) > EPS else None
            row = {"length_m": length, "lever_m": lever, "torque_kNm": torque[i],
                   "force_kN": force, "extend_MPa": None, "retract_MPa": None}
            signed = math.copysign(1., cross) * torque[i]
            for direction, sign, area in (("extend", 1, cylinder.bore_area), ("retract", -1, cylinder.rod_side_area)):
                label = key + "_" + direction.upper() + "_PRESSURE"
                if force is not None:
                    pressure = max(0., sign * force) / (1000 * area)
                    row[direction + "_MPa"] = pressure
                    values[label] = cylinder.allowance - pressure
                else:
                    values[label] = None
                if minimum_cross > EPS:
                    adverse = max(0., sign * signed + self.torque_rates[i] * half)
                    upper = adverse * (length + length_span) / (1000 * area * minimum_cross)
                    safe[label] = cylinder.allowance - upper
                else:
                    safe[label] = None
            assemblies[part] = row
        return values, safe, {"ground": ground, "cylinders": assemblies,
                              "weight_kN": self.weight, "firstMoments_kNm": (mx, my)}


def _pitches(angles: tuple) -> tuple[float, float, float]:
    _, boom, stick, bucket = angles
    return boom, boom + stick, boom + stick + bucket


def _leg_check(leg: Leg, start: tuple, *, max_depth: int = MAX_DEPTH) -> dict:
    """Enclose loads over the whole slope of a joint-space segment."""
    worst, guaranteed, witness, undecided = {}, {}, None, None
    todo = [(0., 0., max_depth), (1., 1., max_depth), (0., 1., 0)]
    visits = 0
    while todo:
        lo, hi, depth = todo.pop()
        at = (lo + hi) / 2
        angles = tuple(a + at * move for a, move in zip(start, leg.move, strict=True))
        samples, bounds, pose = leg.inspect(angles, (hi - lo) / 2)
        visits += 1
        for key, margin in samples.items():
            if margin is not None and (key not in worst or margin < worst[key]["margin"]):
                worst[key] = {"margin": margin, "fraction": at, **pose}
        conflicts = [key for key, v in samples.items() if v is not None and v < -EPS]
        if conflicts:
            witness = {"fraction": at, "reasons": conflicts, **pose}
            break
        open_rules = [key for key, v in bounds.items() if v is None or v <= EPS]
        if not open_rules:
            for key, margin in bounds.items():
                guaranteed[key] = min(guaranteed.get(key, math.inf), margin - EPS)
        elif depth >= max_depth:
            undecided = undecided or {"interval": (lo, hi), "fraction": at, "reasons": open_rules, **pose}
        else:
            todo.extend(((at, hi, depth + 1), (lo, at, depth + 1)))
    if witness or undecided:
        return {"state": "LIMIT_CONFLICT" if witness else "UNRESOLVED_BOUNDS",
                "hold": witness or undecided, "visits": visits, "minBoundMargins": None, "samples": worst}
    return {"state": "SIMULATED_CLEAR", "hold": None, "visits": visits, "minBoundMargins": guaranteed, "samples": worst}


def loaded_arm(cycle: dict, raw: dict, payload: dict) -> dict:
    """Check the empty and maximum material mass on loaded legs, empty on return."""
    model = _parse(raw)
    peak = _number(_mapping(payload.get("maximum"), "bucket maximum"), "payload_kg", "bucket maximum",
                   0, 1e9, strict_low=True)
    tracks = model.tracks
    footprint = tracks.footprint()
    initial = []
    if raw["cycleRevision"] != cycle["revision"] or raw["cycleDigest"] != cycle["cycleDigest"]:
        initial.append("CYCLE_IDENTITY_MISMATCH")
    if cycle["state"] != "SIMULATED_CLEAR" or any(row["state"] != "SIMULATED_CLEAR" for row in cycle["segments"]):
        initial.append("ARM_GEOMETRY_HELD")
    poses = ("dig", *WAYPOINTS)
    expected_path = list(zip(poses, (*poses[1:], poses[0]), strict=True))
    if ([(row["from"], row["to"]) for row in cycle["segments"]] != expected_path
            or set(cycle["waypoints"]) != set(poses)):
        initial.append("INCOMPLETE_ARM_CYCLE")
    cut = cycle["cut"]
    support_conflicts = [row["side"] for row in footprint
                         if all(min(b, d) >= max(a, c) - EPS for a, b, c, d in
                                zip(row["low_m"], row["high_m"], cut["low"][:2], cut["high"][:2], strict=True))]
    if support_conflicts:
        initial.append("TRACK_FOOTPRINT_OVER_CUT")
    report = {
        "schema": SCHEMA, "cycleRevision": cycle["revision"], "cycleDigest": cycle["cycleDigest"],
        "loadCaseCycle": {"revision": raw["cycleRevision"], "digest": raw["cycleDigest"]},
        "payload": payload, "trackFootprints": footprint, "tracksOverCut": support_conflicts,
        "bearingAllowance_kPa": tracks.allowance, "trackArea_m2": tracks.area,
        "pressureAllowances_MPa": dict(zip(PARTS, (c.allowance for c in model.cylinders), strict=True)),
        "physicalValidationPerformed": False, "machineCapacityRated": False, "siteSupportVerified": False,
        "physicalDispatchAllowed": False, "legs": [], "reasons": initial,
    }
    if initial:
        return {**report, "state": "BLOCKED_BEFORE_ANALYSIS", "worstSamples": {}, "minBoundMargins": None}
    angles = {name: tuple(math.radians(pose["angles_deg"][joint]) for joint in JOINTS)
              for name, pose in cycle["waypoints"].items()}
    worst, bounds = {}, {}
    states = set()
    for route in cycle["segments"]:
        source, target = route["from"], route["to"]
        start, end = angles[source], angles[target]
        for material in (0., peak) if source in ("dig", "lift", "approach") else (0.,):
            leg = Leg.create(model, cycle["linkLengths_m"], material, start, end)
            outcome = _leg_check(leg, start)
            context = {"from": source, "to": target, "payload_kg": material}
            states.add(outcome["state"])
            report["legs"].append({**context, **{k: v for k, v in outcome.items() if k != "samples"}})
            for key, sample in outcome["samples"].items():
                if key not in worst or sample["margin"] < worst[key]["margin"]:
                    worst[key] = {**context, **sample}
            if outcome["hold"]:
                report["reasons"].extend(outcome["hold"]["reasons"])
            for key, margin in (outcome["minBoundMargins"] or {}).items():
                bounds[key] = min(bounds.get(key, math.inf), margin)
    clear = states == {"SIMULATED_CLEAR"}
    return {**report, "state": "SIMULATED_CLEAR" if clear else "HELD",
            "reasons": list(dict.fromkeys(report["reasons"])), "worstSamples": worst,
            "minBoundMargins": bounds if clear else None}

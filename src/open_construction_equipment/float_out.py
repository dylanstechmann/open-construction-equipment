# SPDX-License-Identifier: Apache-2.0
"""Synthetic wall-sided float-out and dock support screening. No machinery I/O."""

from dataclasses import dataclass
import math
import re

from .config import ConfigError, _keys, _mapping, _number
from .geohazard_rural import reject_private_location_data


SCHEMA = "open-construction-equipment/float-out/1"
RECORDS = ("WEIGHT", "BOUNDARY", "AFLOAT", "QUAY")
EPS = 1e-8


def _object(raw: object, fields: set[str], label: str) -> dict:
    data = _mapping(raw, label)
    _keys(data, fields, set(), label)
    return data


def _seq(raw: object, label: str, lo: int, hi: int) -> list:
    if not isinstance(raw, list) or not lo <= len(raw) <= hi:
        raise ConfigError(f"expected {lo} to {hi} {label}")
    return raw


def _num(value: object, label: str, low=-1000, high=1000) -> float:
    return _number({"value": value}, "value", label, low, high)


def _vector(raw: object, label: str, n: int, low=-1000, high=1000) -> tuple:
    return tuple(_num(x, label, low, high) for x in _seq(raw, label, n, n))


def _label(raw: object, pattern: str, name: str) -> str:
    if type(raw) is not str or not re.fullmatch(pattern, raw):
        raise ConfigError(f"invalid {name}")
    return raw


@dataclass(frozen=True)
class Band:
    aft: float
    fore: float
    beam: float

    @property
    def length(self) -> float:
        return self.fore - self.aft

    @property
    def center(self) -> float:
        return (self.fore + self.aft) / 2

    @property
    def area(self) -> float:
        return self.length * self.beam


@dataclass(frozen=True)
class Mass:
    identity: str
    kg: float
    cg: tuple[float, float, float]
    role: str


@dataclass(frozen=True)
class Tank:
    identity: str
    low: tuple[float, float, float]
    size: tuple[float, float, float]
    fill: float
    density: float

    @property
    def high(self) -> tuple:
        return tuple(p + d for p, d in zip(self.low, self.size, strict=True))

    @property
    def slack(self) -> bool:
        return 0 < self.fill < 1

    def mass(self) -> Mass:
        x, y, z = self.low
        length, beam, height = self.size
        fill_depth = height * self.fill
        return Mass(self.identity, length * beam * fill_depth * self.density,
                    (x + length / 2, y + beam / 2, z + fill_depth / 2), "ballast")

    def correction_moments(self) -> tuple[float, float]:
        length, beam, _ = self.size
        if not self.slack:
            return 0., 0.
        return self.density * length * beam**3 / 12, self.density * beam * length**3 / 12


def _bands(raw: object) -> tuple[Band, ...]:
    bands = []
    for row in _seq(raw, "hull sections", 1, 32):
        data = _object(row, {"aft_m", "fore_m", "beam_m"}, "hull section")
        a, b = (_num(data[k], k) for k in ("aft_m", "fore_m"))
        if b - a < .01 or (bands and bands[-1].fore != a):
            raise ConfigError("hull sections must be contiguous, ordered and positive in length")
        bands.append(Band(a, b, _num(data["beam_m"], "beam", .01)))
    return tuple(bands)


def _tanks(raw: object, bands: tuple[Band, ...], depth: float) -> tuple[Tank, ...]:
    tanks = []
    for row in _seq(raw, "ballast tanks", 0, 32):
        data = _object(row, {"id", "low_m", "size_m", "fill_ppm", "density_kg_m3"}, "ballast tank")
        key = _label(data["id"], r"T[1-9][0-9]{0,2}", "tank ID")
        fill = data["fill_ppm"]
        if type(fill) is not int or not 0 <= fill <= 1_000_000:
            raise ConfigError("tank fill needs integer parts per million")
        tank = Tank(key, _vector(data["low_m"], "tank origin", 3),
                    _vector(data["size_m"], "tank size", 3, .01), fill / 1e6,
                    _num(data["density_kg_m3"], "liquid density", 1, 3000))
        x, y, z = tank.low
        hi_x, hi_y, hi_z = tank.high
        if not (bands[0].aft <= x < hi_x <= bands[-1].fore and 0 <= z < hi_z <= depth):
            raise ConfigError("ballast tank exceeds modeled hull bounds")
        if any(x < b.fore and hi_x > b.aft and max(abs(y), abs(hi_y)) > b.beam / 2 for b in bands):
            raise ConfigError("ballast tank exceeds modeled local breadth")
        if any(old.identity == key or all(min(b, d) - max(a, c) > EPS for a, b, c, d in
                   zip(tank.low, tank.high, old.low, old.high, strict=True)) for old in tanks):
            raise ConfigError("ballast tanks must have distinct identities and disjoint interiors")
        tanks.append(tank)
    return tuple(tanks)


def _dock(raw: object, bands: tuple[Band, ...]) -> dict:
    fields = {"length_m", "width_m", "supportTop_m", "basinDepth_m", "sillDepth_m",
              "supportStations_m", "supportLimits_kg", "supportHalfWidth_m", "checkpoints_m", "netFillRate_m3_h",
              "minSideClearance_m", "minEndClearance_m", "minSillClearance_m", "minSupportClearance_m"}
    doc = _object(raw, fields, "float-out dock")
    vectors = {"supportStations_m", "supportLimits_kg", "checkpoints_m"}
    result = {key: _num(doc[key], key, .001, 1e9) for key in sorted(fields - vectors)}
    result["supportStations_m"] = _vector(doc["supportStations_m"], "support stations", 2)
    a, b = result["supportStations_m"]
    if b - a < .01 or not bands[0].aft <= a < b <= bands[-1].fore:
        raise ConfigError("ordered dock supports must lie under the modeled hull")
    for x in (a, b):
        if result["supportHalfWidth_m"] > min(band.beam / 2 for band in bands if band.aft <= x <= band.fore):
            raise ConfigError("support groups exceed modeled hull breadth")
    result["supportLimits_kg"] = _vector(doc["supportLimits_kg"], "support limits", 2, 1, 1e10)
    levels = tuple(_num(v, "flood checkpoint", 0, result["basinDepth_m"]) for v in
                   _seq(doc["checkpoints_m"], "flood checkpoints", 2, 32))
    if levels[0] != 0 or any(a >= b for a, b in zip(levels, levels[1:])) or levels[-1] >= result["basinDepth_m"]:
        raise ConfigError("flood checkpoints must rise strictly from dry below the final basin level")
    result["checkpoints_m"] = levels
    return result


def _record(raw: object, role: str, project: str, revision: str) -> str | None:
    if raw is None:
        return role + "_RECORD_MISSING"
    row = _object(raw, {"project", "revision", "role", "result"}, "float-out record")
    if row["project"] not in ("yacht", "cruise") or row["role"] not in RECORDS:
        raise ConfigError("invalid float-out record project or role")
    _label(row["revision"], r"SIM-[A-Z0-9-]{1,35}", "float-out record revision")
    if row["result"] not in ("SIMULATED_PASS", "REJECTED"):
        raise ConfigError("invalid float-out record result")
    if (row["project"], row["revision"], row["role"]) != (project, revision, role):
        return role + "_RECORD_MISMATCH"
    return role + "_RECORD_REJECTED" if row["result"] == "REJECTED" else None


def _mass_ledger(raw: dict, blocks: dict, tanks: tuple[Tank, ...]) -> tuple[list[Mass], list[str]]:
    placements = _seq(raw["placements"], "block placements", len(blocks["blocks"]), len(blocks["blocks"]))
    seen, masses, issues = set(), [], []
    handling = blocks.get("dockHandling")
    for row in placements:
        row = _object(row, {"block", "revision", "loadDigest", "origin_m"}, "block placement")
        key = _label(row["block"], r"B[1-9][0-9]{0,2}", "block ID")
        digest = _label(row["loadDigest"], r"[0-9a-f]{64}", "block digest")
        origin = _vector(row["origin_m"], "block origin", 3)
        if key not in blocks["blocks"] or key in seen or type(row["revision"]) is not int or row["revision"] <= 0:
            raise ConfigError("float-out placements must name each planned block once with a positive revision")
        seen.add(key)
        line = blocks["blocks"][key]
        if (row["revision"] != line["revision"]
                or (handling and digest != handling["blocks"][key]["loadDigest"])):
            issues.append("PLACEMENT_IDENTITY_MISMATCH_" + key)
        cg = tuple(o + line["centroidOffset_m"][axis] for o, axis in zip(origin, ("x", "y", "z"), strict=True))
        masses.append(Mass(key, line["assembled_kg"], cg, "planned_block"))
    for row in _seq(raw["remainingMass"], "remaining mass groups", 1, 64):
        row = _object(row, {"id", "mass_kg", "cg_m"}, "remaining mass")
        key = _label(row["id"], r"M[1-9][0-9]{0,2}", "mass group ID")
        if key in seen:
            raise ConfigError("duplicate remaining mass group")
        seen.add(key)
        masses.append(Mass(key, _num(row["mass_kg"], "remaining mass", 1, 1e10),
                           _vector(row["cg_m"], "remaining mass centroid", 3), "other_installed_mass"))
    masses.extend(t.mass() for t in tanks)
    return masses, issues


def waterplane(bands: tuple[Band, ...]) -> tuple[float, float, float, float]:
    """Area, center of flotation, transverse and centered longitudinal inertia."""
    area = math.fsum(b.area for b in bands)
    x = math.fsum(b.area * b.center for b in bands) / area
    iy = math.fsum(b.length * b.beam**3 / 12 for b in bands)
    ix = math.fsum(b.area * (b.length**2 / 12 + (b.center - x)**2) for b in bands)
    return area, x, iy, ix


def _afloat(bands: tuple[Band, ...], depth: float, totals: dict, tanks: tuple[Tank, ...],
            density: float, dock: dict | None, limits: dict) -> tuple[dict, list[str], list[str]]:
    area, lcf, itr, ilong = waterplane(bands)
    mass = totals["mass_kg"]
    x, y, kg = totals["cg_m"]
    volume = mass / density
    draft = volume / area
    fs_t = math.fsum(t.correction_moments()[0] for t in tanks) / mass
    fs_l = math.fsum(t.correction_moments()[1] for t in tanks) / mass
    raw_t = draft / 2 + itr / volume - kg
    gm_t, gm_l = raw_t - fs_t, draft / 2 + ilong / volume - kg - fs_l
    result = {"displacement_m3": volume, "levelDraft_m": draft, "centerOfFlotationX_m": lcf,
              "initialUncorrectedGM_m": raw_t, "initialCorrectedGM_m": gm_t, "longitudinalGM_m": gm_l,
              "freeSurfaceCorrection_m": fs_t, "longitudinalFreeSurfaceCorrection_m": fs_l,
              "heel_deg": None, "trim_deg": None, "minDraft_m": None, "maxDraft_m": None, "profiles": []}
    reasons = []
    if gm_t < limits["minInitialGM_m"] + EPS:
        reasons.append("INITIAL_GM_BELOW_INPUT")
    if gm_l <= EPS:
        reasons.append("LONGITUDINAL_RESTORING_UNRESOLVED")
    if draft >= depth - EPS:
        reasons.append("INSUFFICIENT_WALL_SIDED_VOLUME")
    if min(gm_t, gm_l) <= EPS or draft >= depth - EPS:
        return result, reasons, []
    trim, heel = (x - lcf) / gm_l, y / gm_t
    pitch, roll = map(lambda s: math.degrees(math.atan(s)), (trim, heel))
    if abs(pitch) > limits["maxTrim_deg"]:
        reasons.append("TRIM_OUTSIDE_INPUT")
    if abs(roll) > limits["maxHeel_deg"]:
        reasons.append("HEEL_OUTSIDE_INPUT")
    profiles = []
    for b in bands:
        center_drafts = tuple(draft + trim * (t - lcf) for t in (b.aft, b.fore))
        rise = abs(heel) * b.beam / 2
        profiles.append({"x_m": (b.aft, b.fore), "centerDraft_m": center_drafts,
                         "minDraft_m": min(center_drafts) - rise, "maxDraft_m": max(center_drafts) + rise})
    low = min(p["minDraft_m"] for p in profiles)
    high = max(p["maxDraft_m"] for p in profiles)
    result.update({"heel_deg": roll, "trim_deg": pitch, "profiles": profiles, "minDraft_m": low, "maxDraft_m": high,
                   "freeboard_m": depth - high})
    if low <= EPS or high >= depth - EPS:
        reasons.append("WATERLINE_OUTSIDE_WALL_SIDED_MODEL")
    if depth - high < limits["minFreeboard_m"]:
        reasons.append("FREEBOARD_BELOW_INPUT")
    for tank in tanks:
        length, breadth, height = tank.size
        if tank.slack and (abs(trim) * length + abs(heel) * breadth) / 2 >= height * min(tank.fill, 1 - tank.fill):
            reasons.append("SLACK_SURFACE_OUTSIDE_MODEL_" + tank.identity)
    departure = []
    if dock is not None:
        support_clearance = dock["basinDepth_m"] - dock["supportTop_m"] - high
        sill_clearance = dock["sillDepth_m"] - high
        result.update({"supportClearance_m": support_clearance, "sillClearance_m": sill_clearance})
        if support_clearance < dock["minSupportClearance_m"]:
            reasons.append("BLOCK_CLEARANCE_BELOW_INPUT")
        if sill_clearance < dock["minSillClearance_m"]:
            departure.append("SILL_CLEARANCE_BELOW_INPUT")
    return result, reasons, departure


def quay_hydrostatics(document: dict, totals: dict, limits: dict) -> tuple[dict, list[str]]:
    """Use the validated float-out hull/tanks with quay-specific comparison limits."""
    bands = _bands(document["sections"])
    depth = _num(document["hullDepth_m"], "hull depth", .01)
    tanks = _tanks(document["tanks"], bands, depth)
    density = _num(document["waterDensity_kg_m3"], "dock water density", 1, 3000)
    hydro, reasons, _ = _afloat(bands, depth, totals, tanks, density, None, limits)
    return hydro, reasons


def float_out(document: dict, blocks: dict, project: str, *, unavailable: set[str], quay_unavailable: set[str]) -> dict:
    reject_private_location_data(document)
    fields = {"schema", "synthetic", "project", "revision", "hullDepth_m", "sections", "waterDensity_kg_m3",
              "dock", "placements", "remainingMass", "tanks", "limits", "records"}
    raw = _object(document, fields, "float-out case")
    if raw["schema"] != SCHEMA or raw["synthetic"] is not True or raw["project"] != project or project not in ("yacht", "cruise"):
        raise ConfigError("expected a matching synthetic float-out case")
    revision = _label(raw["revision"], r"SIM-[A-Z0-9-]{1,35}", "float-out revision")
    bands, depth = _bands(raw["sections"]), _num(raw["hullDepth_m"], "hull depth", .01)
    density = _num(raw["waterDensity_kg_m3"], "dock water density", 1, 3000)
    dock, tanks = _dock(raw["dock"], bands), _tanks(raw["tanks"], bands, depth)
    limit_keys = {"minInitialGM_m", "minFreeboard_m", "maxTrim_deg", "maxHeel_deg"}
    limits = _object(raw["limits"], limit_keys, "float-out limits")
    limits = {k: _num(limits[k], k, .001, 5 if k.endswith("_deg") else 1000) for k in sorted(limit_keys)}
    inputs = _object(raw["records"], set(RECORDS), "float-out records")
    evidence = {role: _record(inputs[role], role, project, revision) for role in RECORDS}
    masses, issues = _mass_ledger(raw, blocks, tanks)
    baseline = blocks["baseline"]
    ledger = {row["id"]: row["state"] for row in baseline["ledger"]}
    required = [*(key + "/HULL" for key in blocks["blocks"]), *(key + "/CLOSE" for key in blocks["seams"])]
    if baseline["state"] != "SIMULATED_BLOCK_SET_COMPLETE" or any(ledger.get(k) != "REPLAYED" for k in required):
        issues.append("BLOCK_SET_OR_SEAM_WORK_HELD")
    handling = blocks.get("dockHandling")
    releases = handling["custody"]["blocks"] if handling else {}
    if any(releases.get(key, {}).get("releaseConfirmed") is not True for key in blocks["blocks"]):
        issues.append("BLOCK_DOCK_RELEASES_UNCONFIRMED")
    issues.extend("UNAVAILABLE_" + key for key in sorted(unavailable))
    issues.extend(evidence[role] for role in RECORDS[:2] if evidence[role])
    length, breadth = bands[-1].fore - bands[0].aft, max(b.beam for b in bands)
    if (dock["length_m"] < length + 2 * dock["minEndClearance_m"] or
            dock["width_m"] < breadth + 2 * dock["minSideClearance_m"]):
        issues.append("BASIN_PLAN_CLEARANCE_BELOW_INPUT")
    mass = math.fsum(item.kg for item in masses)
    cg = tuple(math.fsum(item.kg * item.cg[i] for item in masses) / mass for i in range(3))
    totals = {"mass_kg": mass, "cg_m": cg}
    report = {
        "schema": SCHEMA, "project": project, "revision": revision, "hullDepth_m": depth,
        "sections": [{"aft_m": b.aft, "fore_m": b.fore, "beam_m": b.beam} for b in bands],
        "basisMass": [{key: getattr(item, key) for key in ("identity", "kg", "cg", "role")} for item in masses],
        "totals": totals, "dock": dock, "limits": limits, "waterDensity_kg_m3": density,
        "checkpoints": [], "equilibrium": None, "fillWater_m3": None, "idealFill_h": None,
        "hold": None, "afloatConfirmed": False, "quayConfirmed": False, "transitionReviewRequired": True,
        "recordStates": {role: "NOT_REACHED" for role in RECORDS},
        "launchAuthorized": False, "physicalValidationPerformed": False, "stabilityVerified": False,
        "automaticRestart": False,
    }

    def held(stage: str, reasons: list[str]) -> dict:
        return {**report, "state": "HOLD", "hold": {"stage": stage, "reasons": reasons}}

    for role in RECORDS[:2]:
        report["recordStates"][role] = "HELD" if evidence[role] else "MATCHED"
    if issues:
        return held("PREFLOOD", issues)
    area, lcf, _, _ = waterplane(bands)
    a, b = dock["supportStations_m"]
    dock_area = dock["length_m"] * dock["width_m"]
    for level in dock["checkpoints_m"]:
        draft = max(0., level - dock["supportTop_m"])
        buoyancy = density * area * draft
        residual = mass - buoyancy
        r_fore = (mass * (cg[0] - a) - buoyancy * (lcf - a)) / (b - a)
        reactions = residual - r_fore, r_fore
        water = dock_area * level - buoyancy / density
        reasons = []
        if draft >= depth - EPS:
            reasons.append("SUPPORTED_WATERLINE_OUTSIDE_MODEL")
        if min(reactions) <= EPS:
            reasons.append("SUPPORT_CONTACT_UNRESOLVED")
        if abs(mass * cg[1]) >= residual * dock["supportHalfWidth_m"] - EPS:
            reasons.append("SUPPORTED_TRANSVERSE_RESULTANT_OUTSIDE_FOOTPRINT")
        if any(r > bound for r, bound in zip(reactions, dock["supportLimits_kg"], strict=True)):
            reasons.append("SUPPORT_REACTION_EXCEEDS_INPUT")
        report["checkpoints"].append({"waterLevel_m": level, "onBlocksDraft_m": draft, "buoyancy_kgEquivalent": buoyancy,
                                      "supportReactions_kgEquivalent": reactions, "dockWater_m3": water, "reasons": reasons})
        if reasons:
            return held("SUPPORTED", reasons)
    fit, reasons, departure = _afloat(bands, depth, totals, tanks, density, dock, limits)
    report["equilibrium"] = fit
    if reasons:
        return held("AFLOAT_SCREEN", reasons)
    water = dock_area * dock["basinDepth_m"] - fit["displacement_m3"]
    report["fillWater_m3"] = water
    report["idealFill_h"] = water / dock["netFillRate_m3_h"]
    if evidence["AFLOAT"]:
        report["recordStates"]["AFLOAT"] = "HELD"
        return held("AFLOAT_RECEIPT", [evidence["AFLOAT"]])
    report["recordStates"]["AFLOAT"] = "MATCHED"
    report["afloatConfirmed"] = True
    departure.extend("UNAVAILABLE_" + key for key in sorted(quay_unavailable))
    if departure:
        return held("QUAY_SCREEN", departure)
    if evidence["QUAY"]:
        report["recordStates"]["QUAY"] = "HELD"
        return held("QUAY_RECEIPT", [evidence["QUAY"]])
    report["recordStates"]["QUAY"] = "MATCHED"
    return {**report, "state": "SIMULATED_QUAY_HANDOFF", "quayConfirmed": True}

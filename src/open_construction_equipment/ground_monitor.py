# SPDX-License-Identifier: Apache-2.0
"""Synthetic investigation and per-storey monitoring. No field I/O."""

from __future__ import annotations

from fractions import Fraction
from itertools import combinations
import re

from .config import ConfigError, _keys, _mapping, _number
from .geohazard_rural import reject_private_location_data

_READINGS = {"reference", "water", "marks"}
_METHOD_RESULTS = {
    "geophysics": {"MISSING", "INCONCLUSIVE", "NO_INDICATION", "ANOMALY"},
    "boring": {"MISSING", "INCONCLUSIVE", "PROFILE_LOGGED", "VOID_INDICATION"},
    "laboratory": {"MISSING", "INCONCLUSIVE", "RESULTS_LOGGED"},
}
_LIMITS = {"reference_mm", "water_m", "movement_mm", "differential_mm"}


def _reading(item: object) -> tuple[Fraction, Fraction] | None:
    if item is None:
        return None
    _keys(_mapping(item, "reading"), {"value", "uncertainty"}, set(), "reading")
    value = _number(item, "value", "reading", -1e6, 1e6)
    uncertainty = _number(item, "uncertainty", "reading", 0, 1e6)
    return Fraction(str(value)), Fraction(str(uncertainty))


def _epoch(item: dict, mark_ids: set[str] | None) -> dict:
    _keys(_mapping(item, "monitoring epoch"), _READINGS, set(), "monitoring epoch")
    marks = _mapping(item["marks"], "marks")
    if mark_ids is None:
        if not 2 <= len(marks) <= 16 or any(not re.fullmatch(r"P(?:[1-9]|1[0-6])", k) for k in marks):
            raise ConfigError("baseline needs 2 to 16 distinct mark IDs from P1 to P16")
    elif marks.keys() - mark_ids:
        raise ConfigError("unknown mark in monitoring epoch")
    return {"reference": _reading(item["reference"]), "water": _reading(item["water"]),
            "marks": {key: _reading(marks.get(key)) for key in sorted(mark_ids if mark_ids is not None else marks)}}


def _read_case(document: dict, storeys: int) -> tuple[list, dict, dict, list]:
    reject_private_location_data(document)
    _keys(_mapping(document, "ground case"), {"synthetic", "zones", "limits", "baseline", "levels"}, set(), "ground case")
    if document["synthetic"] is not True:
        raise ConfigError("only synthetic ground cases are accepted")
    zones = document["zones"]
    if not isinstance(zones, list) or not 1 <= len(zones) <= 32:
        raise ConfigError("expected 1 to 32 synthetic zones")
    for zone in zones:
        _keys(_mapping(zone, "zone"), set(_METHOD_RESULTS), set(), "zone")
        for field, choices in _METHOD_RESULTS.items():
            if not isinstance(zone[field], str) or zone[field] not in choices:
                raise ConfigError(f"invalid {field} result")
    limits = document["limits"]
    _keys(_mapping(limits, "limits"), _LIMITS, set(), "limits")
    bounds = {k: Fraction(str(_number(limits, k, "limits", 0, 1e6, strict_low=True))) for k in sorted(limits)}
    base = _epoch(document["baseline"], None)
    levels = document["levels"]
    if not isinstance(levels, list) or len(levels) > storeys:
        raise ConfigError("expected at most one monitoring epoch for each storey")
    parsed = [_epoch(level, set(base["marks"])) if level is not None else None for level in levels]
    return zones, bounds, base, parsed


def _investigation(zones: list[dict]) -> tuple[list, list[str]]:
    results = []
    reasons: set[str] = set()
    for index, zone in enumerate(zones, 1):
        gaps = []
        for key, required in (("geophysics", "NO_INDICATION"), ("boring", "PROFILE_LOGGED"),
                              ("laboratory", "RESULTS_LOGGED")):
            if zone[key] != required:
                gaps.append(f"{key.upper()}_{zone[key]}")
        results.append({"zone": f"ZONE-{index}", **zone, "gaps": gaps})
        reasons.update(gaps)
    return results, sorted(reasons)


def _change(base: tuple, reading: tuple) -> tuple[Fraction, Fraction]:
    return reading[0] - base[0], base[1] + reading[1]


def _interval(change: Fraction, uncertainty: Fraction) -> tuple[Fraction, Fraction]:
    return max(Fraction(0), abs(change) - uncertainty), abs(change) + uncertainty


def _metric(interval: tuple[Fraction, Fraction], limit: Fraction, name: str, gaps: list[str]) -> dict:
    lower, upper = interval
    if lower > limit:
        gaps.append(name + "_EXCEEDS")
    elif upper > limit:
        gaps.append(name + "_UNCERTAIN")
    return {"lower": float(lower), "upper": float(upper), "limit": float(limit)}


def _compare(base: dict, level: dict, limits: dict) -> tuple[dict, list[str]]:
    report, gaps = {}, []
    for key, unit in (("reference", "mm"), ("water", "m")):
        code = key.upper()
        if level[key] is None:
            gaps.append(code + "_MISSING")
        else:
            change = _change(base[key], level[key])
            report[f"{key}_{unit}"] = _metric(_interval(*change), limits[f"{key}_{unit}"], code, gaps)
    missing = [key for key, reading in level["marks"].items() if reading is None]
    if missing:
        report["missingMarks"] = missing
        gaps.append("MARKS_MISSING")
    if missing or any(gap.startswith("REFERENCE_") for gap in gaps):
        return report, gaps

    # Positive values represent downward movement from baseline. The reference
    # is an independent quality check, never used to erase common movement.
    motions = {}
    for key, reading in level["marks"].items():
        change, uncertainty = _change(base["marks"][key], reading)
        motions[key] = (-change, uncertainty)
    report["signedMovements_mm"] = {key: float(v[0]) for key, v in motions.items()}
    bounds = [_interval(*v) for v in motions.values()]
    report["movement_mm"] = _metric((max(v[0] for v in bounds), max(v[1] for v in bounds)),
                                    limits["movement_mm"], "MOVEMENT", gaps)
    # Distinct contemporaneous points. A point's uncertainty never contributes
    # twice to its difference from itself.
    pairs = [(_interval(a[0] - b[0], a[1] + b[1]), p, q)
             for (p, a), (q, b) in combinations(motions.items(), 2)]
    worst_upper = max(pairs, key=lambda row: row[0][1])
    differential = (max(row[0][0] for row in pairs), worst_upper[0][1])
    report["differential_mm"] = _metric(differential, limits["differential_mm"], "DIFFERENTIAL", gaps)
    report["upperDifferentialPair"] = list(worst_upper[1:])
    return report, gaps


def ground_monitor(document: dict | None, storeys: int, *, upstream: list[str], pressure: dict) -> dict:
    """A hold is latched for this replay, including after later benign readings."""
    result = {
        "schema": "open-construction-equipment/mansion-ground/1",
        "status": "UNMODELED",
        "siteCleared": False, "voidsExcluded": False, "automaticRestart": False, "locationDataRetained": False,
        "physicalLoadingAllowed": False, "hold": None, "zones": [], "levels": [],
    }
    if document is None:
        return result
    zones, limits, base, levels = _read_case(document, storeys)
    result["zones"], investigation = _investigation(zones)
    result["limits"] = {key: float(v) for key, v in limits.items()}
    pressure_gaps = {r["storey"]: r["exceeded"] for r in pressure["levels"]}
    hold = None
    if upstream or investigation:
        hold = {"task": "GROUND", "reasons": sorted(set(upstream + investigation))}
    else:
        missing_baseline = [key.upper() + "_BASELINE_MISSING" for key in ("reference", "water") if base[key] is None]
        if any(value is None for value in base["marks"].values()):
            missing_baseline.append("MARKS_BASELINE_MISSING")
        if missing_baseline:
            hold = {"task": "MON-BASE", "reasons": missing_baseline}

    for index in range(1, storeys + 1):
        row = {"storey": index, "state": "NOT_REPLAYED", "metrics": {}}
        result["levels"].append(row)
        if hold is not None:
            continue
        level = levels[index - 1] if index <= len(levels) else None
        if level is None:
            metrics, gaps = {}, ["MONITORING_EPOCH_MISSING"]
        else:
            metrics, gaps = _compare(base, level, limits)
        if pressure_gaps.get(index):
            gaps.extend("FOUNDATION_" + name for name in pressure_gaps[index])
        row["metrics"] = metrics
        row["state"] = "HOLD" if gaps else "REVIEW_REQUIRED"
        if gaps:
            hold = {"task": f"CHECK-{index}", "reasons": gaps}
    result["hold"] = hold
    result["status"] = "HOLD" if hold is not None else "REVIEW_REQUIRED"
    return result

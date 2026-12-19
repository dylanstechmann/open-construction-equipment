# SPDX-License-Identifier: Apache-2.0
"""EXC-D01 and EXC-D03. Synthetic radial bounds and energy budgets only."""

from __future__ import annotations

from fractions import Fraction
import math

from .config import ConfigError, _keys, _mapping, _number
from .geohazard_rural import reject_private_location_data
from .powertrain import LfpBatterySystem


def _case(data: dict) -> dict:
    """Strict anonymous inputs. No machine ID, site data or release flags."""
    reject_private_location_data(data)
    _keys(_mapping(data, "excavator case"), {
        "synthetic", "axisOffset_m", "dumpRadius_m", "dumpHeight_m", "nominalEnergy_kWh", "workingRange",
    }, set(), "excavator case")
    if data["synthetic"] is not True:
        raise ConfigError("only synthetic excavator comparisons are accepted")
    case = {key: _number(data, key, "excavator", 0, 1e6, strict_low=True)
            for key in ("axisOffset_m", "dumpRadius_m", "dumpHeight_m", "nominalEnergy_kWh")}
    rows = data["workingRange"]
    if not isinstance(rows, list) or not 2 <= len(rows) <= 512:
        raise ConfigError("workingRange requires 2 to 512 increasing elevation rows")
    bands = []
    for row in rows:
        _keys(_mapping(row, "range row"), {"elevation_m", "inner_m", "outer_m"}, set(), "range row")
        z = _number(row, "elevation_m", "range row", -1e6, 1e6)
        inner = _number(row, "inner_m", "range row", 0, 1e6)
        outer = _number(row, "outer_m", "range row", inner, 1e6, strict_low=True)
        if bands and bands[-1]["elevation_m"] >= z:
            raise ConfigError("workingRange elevations must strictly increase")
        bands.append({"elevation_m": z, "inner_m": inner, "outer_m": outer})
    return {**case, "workingRange": bands}


def _band(rows: list[dict], z: float) -> tuple[float, float] | None:
    for lo, hi in zip(rows, rows[1:]):
        if lo["elevation_m"] <= z <= hi["elevation_m"]:
            if z == hi["elevation_m"]:
                return hi["inner_m"], hi["outer_m"]
            f = (z - lo["elevation_m"]) / (hi["elevation_m"] - lo["elevation_m"])
            return (lo["inner_m"] + f * (hi["inner_m"] - lo["inner_m"]),
                    lo["outer_m"] + f * (hi["outer_m"] - lo["outer_m"]))
    return None


def _coverage(case: dict, depth: float, far: float) -> dict:
    """Check all cut radii and a fixed-radius lift over continuous height intervals.

    Linear band edges have extrema at segment ends. Include clipped endpoints
    even if they are not chart knots. Never extend an incomplete chart.
    """
    bands = case["workingRange"]
    gaps, unknown, samples = [], [], []
    dump = case["dumpRadius_m"]
    for stage, bottom, top, near, outer in (
        ("CUT", -depth, 0.0, case["axisOffset_m"], far),
        ("LIFT", 0.0, case["dumpHeight_m"], dump, dump),
    ):
        levels = {bottom, top, *(b["elevation_m"] for b in bands if bottom < b["elevation_m"] < top)}
        for z in sorted(levels):
            limits = _band(bands, z)
            if limits is None:
                unknown.append({"stage": stage, "elevation_m": z})
                continue
            inner_gap, outer_gap = limits[0] - near, outer - limits[1]
            sample = {"stage": stage, "elevation_m": z, "innerMargin_m": -inner_gap, "outerMargin_m": -outer_gap}
            samples.append(sample)
            if inner_gap > 0 or outer_gap > 0:
                gaps.append(sample)
    return {
        "status": "RANGE_CONFLICT" if gaps else "INCOMPLETE_CHART" if unknown else "REVIEW_REQUIRED",
        "checks": samples, "conflicts": gaps, "uncoveredElevations": unknown,
        "pathVerified": False, "clearanceVerified": False,
    }


def range_study(dig: dict, document: dict | None) -> dict:
    case = _case(document) if document is not None else None
    q = dig["quantities"]
    length, width = q["excavationLength_m"], q["excavationWidth_m"]
    depth = dig["requiredDepth_m"]
    frontages = {}
    for side, face, span in (("length", length, width), ("width", width, length)):
        lower = math.hypot(face / 2, span)
        far = math.hypot(face / 2, span + case["axisOffset_m"]) if case else None
        frontages[side] = {
            "frontage_m": face, "span_m": span, "farRadiusLowerBound_m": lower,
            "caseFarRadius_m": far, "caseCoverage": _coverage(case, depth, far) if case else None,
        }
    return {
        "depth_m": depth, "frontages": frontages, "inputCase": case,
        "basis": "Centered single-axis lower bounds only. Actual support offset and machine pose unknown.",
        "skipHeightReference_m": {"highTip": 1.408, "swivel": 1.340},
        "loadingLipVerified": False, "positionSelected": False, "machinePairVerified": False,
    }


def reference_ranges(ref: dict, geometry: dict) -> dict:
    """Independent manufacturer maxima. Do not interpolate between them."""
    # Maximum horizontal reach, ground reach, depth over 2.44 m, dump height.
    maxima = {
        "OCE-EXC-01": (None, None, None, None),
        "ZX85-6EB": (6.92, None, None, 5.51),
        "EC230-264": (9.93, 9.77, 6.54, 6.65),
    }
    reach, ground, level, dump = maxima[ref["id"]]
    results = {}
    for name, side in geometry["frontages"].items():
        radius = side["caseFarRadius_m"] if side["caseFarRadius_m"] is not None else side["farRadiusLowerBound_m"]
        conflicts = []
        if ref["depthDifference_m"] < 0:
            conflicts.append("DEPTH")
        if reach is not None and radius > reach:
            conflicts.append("MAX_REACH")
        if ground is not None and radius > ground:
            conflicts.append("GROUND_REACH")
        if geometry["inputCase"] and dump is not None and geometry["inputCase"]["dumpHeight_m"] > dump:
            conflicts.append("DUMP_HEIGHT")
        results[name] = {"conflicts": conflicts, "status": "CONFLICT" if conflicts else "COMBINED_RANGE_UNKNOWN"}
    return {"maxReach_m": reach, "groundReach_m": ground, "depthAt2440mmLevel_m": level,
            "maxDumpHeight_m": dump, "frontages": results, "reachAtCutDepth_m": None}


def _ratio(n: float) -> Fraction:
    return Fraction(str(n))


def storage_window(battery: LfpBatterySystem) -> Fraction:
    return (_ratio(battery.maximum_stored_energy_kwh) - _ratio(battery.minimum_stored_energy_kwh)) / _ratio(
        battery.nominal_energy_kwh)


def energy_study(refs: list[dict], case: dict | None, battery: LfpBatterySystem, demand: float,
                 passes: int, transfers: list[dict]) -> dict:
    """Apply the same AN-PWR-001 storage sensitivity to each nominal scale.

    Compare energy in exact ratios, including at the last affordable whole load.
    No motor, charging compatibility, route consumption or duty curve is assumed.
    """
    window = storage_window(battery)
    discharge, charge = _ratio(battery.discharge_efficiency), _ratio(battery.charge_efficiency)
    required = _ratio(demand)
    delivered_fraction = window * discharge
    capacities = {ref["id"]: ref["battery_kWh"] for ref in refs}
    capacities["ZX85-6EB-PLUS"] = capacities["ZX85-6EB"] + 33
    if case:
        capacities["INPUT"] = case["nominalEnergy_kWh"]
    rows = {}
    for key, nominal in capacities.items():
        available = _ratio(nominal) * delivered_fraction
        deficit = max(Fraction(0), required - available)
        makeup = deficit / (charge * discharge)
        affordable = min(passes, available * passes // required) if required else passes
        spent, first = 0, None
        for t in transfers:
            if spent + t["bucketPasses"] > affordable:
                first = t["transfer"]
                break
            spent += t["bucketPasses"]
        rows[key] = {
            "nominal_kWh": nominal, "delivered_kWh": float(available), "deficit_kWh": float(deficit),
            "minimumExtraInput_kWh": float(makeup), "idealExtraInput_s": math.ceil(
                3600 * makeup / _ratio(battery.maximum_charge_power_kw)),
            "wholeLoadPasses": spent, "firstUnfundedTransfer": first, "dutyVerified": False,
        }
    return {
        "basis": "AN-PWR-001 storage sensitivity starting at the upper bound. Fixed BF-002 allowance per study.",
        "storedWindowFraction": float(window), "chargeEfficiency": float(charge), "dischargeEfficiency": float(discharge),
        "inputPowerProxy_kW": battery.maximum_charge_power_kw, "allowance_kWh": demand,
        "minimumNominal_kWh": float(required / delivered_fraction),
        "allowancePerPass_kWh": float(required / passes), "cases": rows, "chargingPlanVerified": False,
    }

# SPDX-License-Identifier: Apache-2.0
"""Synthetic fill stock, compactor coverage and independent lift acceptance."""

from dataclasses import dataclass
from fractions import Fraction
import math
import re

from .config import ConfigError, _keys, _mapping
from .geohazard_rural import reject_private_location_data


SCHEMA = "open-construction-equipment/backfill/1"
ROLES = ("reclaim", "borrow")


@dataclass(frozen=True)
class Strip:
    key: str
    length: int
    width: int


@dataclass(frozen=True)
class Lift:
    key: str
    zone: str
    thickness: int
    delivery: dict | None
    coverage: dict | None
    tests: list


def _record(value: object, fields: str, label: str) -> dict:
    row = _mapping(value, label)
    _keys(row, set(fields.split()), set(), label)
    return row


def _int(value: object, label: str, low: int = 1, high: int = 10**12) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{label} expects a whole number from {low} to {high}")
    return value


def _tag(value: object, pattern: str, label: str) -> str:
    if type(value) is not str or not re.fullmatch(pattern, value):
        raise ConfigError(f"invalid anonymous {label}")
    return value


def _optional(value: object, fields: str, label: str) -> dict | None:
    if value is None:
        return None
    row = _record(value, fields + " result", label)
    if row["result"] not in ("SIMULATED_PASS", "REJECTED"):
        raise ConfigError(f"invalid {label} result")
    return row


def _status(row: dict | None, expected: dict, label: str) -> str | None:
    if row is None:
        return label + "_MISSING"
    if any(row[key] != value or type(row[key]) is not type(value) for key, value in expected.items()):
        return label + "_MISMATCH"
    return label + "_REJECTED" if row["result"] == "REJECTED" else None


def _whole(value: Fraction, label: str) -> int:
    if value.denominator != 1:
        raise ConfigError(f"{label} does not fit model resolution")
    return int(value)


def _cm3(value: float) -> int:
    return _whole(Fraction(str(round(value, 9))) * 1_000_000, "volume in cm³")


def _geometry(geometry: dict) -> tuple[dict, dict]:
    length, width, outer_l, outer_w, height = (
        _whole(Fraction(str(round(geometry[key], 9))) * 1000, key) for key in
        ("excavationLength_m", "excavationWidth_m", "externalLength_m", "externalWidth_m", "totalStructureHeight_m"))
    side_l, side_w = _whole(Fraction(length - outer_l, 2), "end strip width"), _whole(
        Fraction(width - outer_w, 2), "side strip width")
    strips = {
        "SIDE": tuple(Strip(k, a, b) for k, a, b in
                      (("S1", length, side_w), ("S2", length, side_w), ("S3", outer_w, side_l), ("S4", outer_w, side_l))),
        "COVER": (Strip("C1", length, width),),
    }
    if min(side_l, side_w, height) <= 0:
        raise ConfigError("backfill study requires side strips and a positive structure height")
    total = _cm3(geometry["compactedBackfill_m3"]) * 1000
    ring_area = sum(s.width * s.length for s in strips["SIDE"])
    cover = _whole(Fraction(total - ring_area * height, length * width), "cover thickness")
    if cover <= 0:
        raise ConfigError("backfill study requires positive nominal cover")
    return strips, {"SIDE": height, "COVER": cover}


def _read(document: dict, heights: dict) -> tuple:
    reject_private_location_data(document)
    case = _record(document, "schema synthetic revision stockpile borrow cure barrier process compactors selected lifts",
                   "backfill case")
    if case["schema"] != SCHEMA or case["synthetic"] is not True:
        raise ConfigError("expected a synthetic backfill case")
    revision = _tag(case["revision"], r"SIM-[A-Z0-9-]{1,35}", "backfill revision")
    stock = _record(case["stockpile"], "wetDensity_kg_m3 moisture_permille retained_permille dryThroughput_kg_h receipt",
                    "stockpile treatment")
    for key in ("wetDensity_kg_m3", "dryThroughput_kg_h"):
        _int(stock[key], key)
    for key in ("moisture_permille", "retained_permille"):
        _int(stock[key], key, 0, 1000)
    _optional(stock["receipt"], "revision missionRevision confirmed_cm3", "stockpile suitability")
    borrow = _record(case["borrow"], "dry_kg arrivalAfterMission_s receipt", "borrow supply")
    _int(borrow["dry_kg"], "borrow dry kg", 0)
    _int(borrow["arrivalAfterMission_s"], "borrow arrival", 0)
    _optional(borrow["receipt"], "revision source dry_kg", "borrow suitability")
    cure = _optional(case["cure"], "revision loads wait_s", "concrete cure record")
    barrier = _optional(case["barrier"], "revision loads area_mm2 work_s drainage protection", "barrier record")
    if cure is not None:
        _int(cure["wait_s"], "synthetic cure delay")
    if barrier is not None:
        _int(barrier["area_mm2"], "barrier net area")
        _int(barrier["work_s"], "barrier work duration")
    for record in (cure, barrier):
        if record is not None:
            for key, value in _mapping(record["loads"], "concrete load revisions").items():
                _tag(key, r"C[1-9][0-9]{0,2}", "concrete load")
                _int(value, "concrete load revision")
    positive = "plannedDryDensity_kg_m3 labMaxDryDensity_kg_m3 looseDryDensity_kg_m3 minRelative_permille passes transfer_s spread_s test_s"
    levels = "placementMoisture_permille minMoisture_permille maxMoisture_permille"
    process = _record(case["process"], positive + " " + levels, "backfill process")
    for key in positive.split():
        _int(process[key], key)
    for key in levels.split():
        _int(process[key], key, 0, 1000)
    if (process["minRelative_permille"] > 1000 or
            process["plannedDryDensity_kg_m3"] * 1000 < process["labMaxDryDensity_kg_m3"] * process["minRelative_permille"]
            or not process["minMoisture_permille"] <= process["placementMoisture_permille"] <= process["maxMoisture_permille"]):
        raise ConfigError("inconsistent planning density, test or conditioning inputs")
    compactors = _mapping(case["compactors"], "compactors")
    if not 2 <= len(compactors) <= 8:
        raise ConfigError("expected two to eight simulated compactors")
    for key, spec in compactors.items():
        _tag(key, r"M[1-9][0-9]{0,2}", "compactor identifier")
        values = _record(spec, "workingWidth_mm drumWidth_mm overlap_mm maxLift_mm speed_mm_s reset_s", "compactor")
        for field, value in values.items():
            _int(value, field, 0 if field in ("overlap_mm", "reset_s") else 1)
        if not values["overlap_mm"] < values["drumWidth_mm"] <= values["workingWidth_mm"]:
            raise ConfigError("compactor width or overlap is inconsistent")
    selected = _record(case["selected"], "SIDE COVER", "assigned compactors")
    if any(type(value) is not str or value not in compactors for value in selected.values()):
        raise ConfigError("assigned compactor must be in the equipment case")
    lifts, used, samples, totals = [], set(), set(), dict.fromkeys(heights, 0)
    if not isinstance(case["lifts"], list) or not 2 <= len(case["lifts"]) <= 64:
        raise ConfigError("expected two to sixty-four ordered fill lifts")
    for item in case["lifts"]:
        row = _record(item, "id zone thickness_mm delivery coverage tests", "fill lift")
        key, zone = _tag(row["id"], r"L[1-9][0-9]{0,2}", "lift identifier"), row["zone"]
        if key in used or zone not in ("SIDE", "COVER") or (zone == "SIDE" and totals["COVER"]):
            raise ConfigError("unique side lifts must precede cover lifts")
        used.add(key)
        thickness = _int(row["thickness_mm"], "compacted lift thickness", high=heights[zone])
        totals[zone] += thickness
        delivery = _optional(row["delivery"], "revision lift reclaim_g borrow_g", "delivery record")
        coverage = _optional(row["coverage"], "revision lift compactor traverses", "coverage record")
        tests = row["tests"]
        if not isinstance(tests, list) or len(tests) > 4:
            raise ConfigError("expected up to four field density test records per lift")
        for value in tests:
            test = _optional(value, "revision lift strip sample wetDensity_kg_m3 moisture_permille", "field test record")
            if test is None:
                raise ConfigError("omit an unavailable field test record")
            sample = _tag(test["sample"], r"T[1-9][0-9]{0,3}", "field sample")
            if sample in samples:
                raise ConfigError("duplicate field sample in backfill evidence")
            samples.add(sample)
            _tag(test["strip"], r"[SC][1-4]", "field test strip")
            _int(test["wetDensity_kg_m3"], "sample wet density")
            _int(test["moisture_permille"], "sample moisture", 0, 1000)
        lifts.append(Lift(key, zone, thickness, delivery, coverage, tests))
    if totals != heights:
        raise ConfigError("backfill lifts must account for both nominal side and cover thickness")
    return revision, stock, borrow, cure, barrier, process, compactors, selected, lifts


def _stockpile(mission: dict) -> tuple[int, bool]:
    tickets = {row["transfer"]: row for row in mission["tickets"]}
    receipts = [row["transfer"] for row in mission["trace"] if row["event"] == "destination" and row["accepted"]]
    if len(receipts) != len(set(receipts)):
        raise ConfigError("backfill source has duplicate destination receipts")
    received = sum(tickets[n]["volume_cm3"] for n in receipts if tickets[n]["lot"] == "potentialBackfill"
                   and tickets[n]["destination"] == "SIM-STOCKPILE")
    if received != mission["balanceByLot_cm3"]["potentialBackfill"]["confirmed"]:
        raise ConfigError("backfill stockpile receipts disagree with the selected mission balance")
    complete = (mission["state"] == "SIMULATED_MISSION_COMPLETE" and mission["hold"] is None
                and len(tickets) == len(receipts) == mission["returnedTrips"] == mission["startedTrips"]
                and mission["reservationAtHold"]["loadingBay"] is None and not mission["reservationAtHold"]["haulers"])
    return received, complete


def _coverage(lift: Lift, strips: tuple, machine: dict, passes: int) -> dict:
    details = []
    for strip in strips:
        extra = max(0, strip.width - machine["drumWidth_mm"])
        lanes = 1 + math.ceil(Fraction(extra, machine["drumWidth_mm"] - machine["overlap_mm"]))
        details.append({"strip": strip.key, "width_mm": strip.width, "lanes": lanes, "traverses": lanes * passes,
                        "distance_mm": lanes * passes * strip.length})
    traverses = sum(row["traverses"] for row in details)
    distance = sum(row["distance_mm"] for row in details)
    reasons = []
    if any(s.width < machine["workingWidth_mm"] for s in strips):
        reasons.append("COMPACTOR_ACCESS_WIDTH")
    if lift.thickness > machine["maxLift_mm"]:
        reasons.append("COMPACTOR_LIFT_THICKNESS")
    return {"strips": details, "traverses": traverses, "distance_mm": distance, "reasons": reasons,
            "work_s": math.ceil(Fraction(distance, machine["speed_mm_s"])) + traverses * machine["reset_s"]}


def _quality(lift: Lift, strips: tuple, revision: str, process: dict) -> tuple[list, list]:
    measurements, reasons = [], []
    samples = {row["strip"]: row for row in lift.tests}
    if len(samples) != len(lift.tests) or set(samples) - {s.key for s in strips}:
        reasons.append("FIELD_TEST_SCOPE_MISMATCH")
    for strip in strips:
        record = samples.get(strip.key)
        reason = _status(record, {"lift": lift.key, "revision": revision}, "FIELD_TEST")
        if reason:
            reasons.append(reason + "_" + strip.key)
            continue
        moisture = record["moisture_permille"]
        dry = Fraction(record["wetDensity_kg_m3"] * 1000, 1000 + moisture)
        relative = dry * 1000 / process["labMaxDryDensity_kg_m3"]
        measurements.append({"strip": strip.key, "sample": record["sample"], "dryDensity_kg_m3": float(dry),
                             "relativeCompaction_permille": float(relative), "moisture_permille": moisture})
        if relative < process["minRelative_permille"]:
            reasons.append("DRY_DENSITY_BELOW_INPUT_" + strip.key)
        if not process["minMoisture_permille"] <= moisture <= process["maxMoisture_permille"]:
            reasons.append("MOISTURE_OUTSIDE_INPUT_" + strip.key)
    return measurements, reasons


def _gate(concrete: dict, geometry: dict, revision: str, cure: dict | None, barrier: dict | None,
          unavailable: dict) -> tuple[dict | None, int]:
    baseline = concrete["baseline"]
    if (baseline["state"] != "SIMULATED_REVIEWS_COMPLETE" or baseline["hold"] or
            _cm3(baseline["reviewed_m3"]) != _cm3(concrete["targetPlacement_m3"])):
        return {"task": "BW-014", "reasons": ["CONCRETE_REVIEW_UNCONFIRMED"]}, 0
    loads = {row["id"]: row["revision"] for row in baseline["timeline"]}
    identity = {"revision": revision, "loads": loads}
    if reason := _status(cure, identity, "CURE_RECORD"):
        return {"task": "BW-014", "reasons": [reason]}, 0
    if unavailable["BW-015"]:
        return {"task": "BW-015", "reasons": sorted(unavailable["BW-015"])}, 0
    area = _whole(Fraction(str(geometry["netWaterproofing_m2"])) * 1_000_000, "membrane net area")
    if reason := _status(barrier, {**identity, "area_mm2": area, "drainage": "SIMULATED_PASS",
                                  "protection": "SIMULATED_PASS"}, "BARRIER_RECORD"):
        return {"task": "BW-015", "reasons": [reason]}, 0
    return None, baseline["elapsed_min"] * 60 + cure["wait_s"] + barrier["work_s"]


def backfill(document: dict, geometry: dict, earthworks: dict, concrete: dict, *,
             unavailable: dict, native: bool, site_held: bool) -> dict:
    strips, heights = _geometry(geometry)
    revision, stock, borrow, cure, barrier, process, compactors, selected, lifts = _read(document, heights)
    mission = earthworks["mission"]
    confirmed, complete = _stockpile(mission)
    held = [] if complete else ["EARTHWORK_CUSTODY_UNCONFIRMED"]
    if site_held:
        held.append("SITE_ENGINEERING_REVIEW")
    wet = Fraction(str(earthworks["inputs"]["looseDensity_kg_m3"]))
    raw = math.floor(confirmed * wet / (1000 + stock["moisture_permille"]))
    origin = mission["elapsed_s"]
    check = _status(stock["receipt"], {"revision": revision, "missionRevision": mission["revision"],
                                      "confirmed_cm3": confirmed}, "STOCKPILE_SUITABILITY")
    if wet != stock["wetDensity_kg_m3"]:
        check = "STOCKPILE_DENSITY_BASIS_MISMATCH"
    preparation = list(held) + sorted({"FILL-SCREEN", "FILL-LAB"} & unavailable["BW-016"])
    screen = not preparation and check is None
    screened, available = (raw, raw * stock["retained_permille"] // 1000) if screen else (0, 0)
    screen_done = origin + math.ceil(Fraction(screened * 3600, 1000 * stock["dryThroughput_kg_h"]))
    borrow_issue = _status(borrow["receipt"], {"revision": revision, "source": "SIM-BORROW",
                                              "dry_kg": borrow["dry_kg"]}, "BORROW_SUITABILITY")
    borrowed = borrow["dry_kg"] * 1000 if not borrow_issue else 0
    balance = {"reclaim": {"available_g": available, "inDoubt_g": 0, "placedPending_g": 0, "reviewed_g": 0},
               "borrow": {"available_g": borrowed, "inDoubt_g": 0, "placedPending_g": 0, "reviewed_g": 0}}
    hold, readiness = _gate(concrete, geometry, revision, cure, barrier, unavailable)
    arrival = origin + borrow["arrivalAfterMission_s"]
    if held:
        hold = {"task": "BW-016", "reasons": held}
    elif hold is None and (unavailable["BW-016"] or not native):
        hold = {"task": "BW-016", "reasons": sorted(unavailable["BW-016"]) +
                ([] if native else ["NATIVE_COMPACTOR_AUTHORITY_UNAVAILABLE"])}
    clock = max(origin + readiness, screen_done) if hold is None else origin
    dry_payload = math.floor(min(Fraction(earthworks["inputs"]["payload_kg"] * 1_000_000,
                                          1000 + process["placementMoisture_permille"]),
                                 Fraction(_cm3(earthworks["inputs"]["body_m3"]) * process["looseDryDensity_kg_m3"], 1000)))
    if not dry_payload:
        raise ConfigError("conditioned fill has no modeled dry payload capacity")
    ledger = []
    for lift in lifts:
        region = strips[lift.zone]
        volume = _whole(Fraction(sum(s.width * s.length for s in region) * lift.thickness, 1000), "lift volume")
        demand = math.ceil(Fraction(volume * process["plannedDryDensity_kg_m3"], 1000))
        key = selected[lift.zone]
        coverage = _coverage(lift, region, compactors[key], process["passes"])
        row = {"lift": lift.key, "zone": lift.zone, "thickness_mm": lift.thickness, "volume_cm3": volume,
               "requiredDry_g": demand, "compactor": key, "coverage": coverage, "state": "NOT_REACHED"}
        ledger.append(row)
        if hold:
            continue
        def fail(stage: str, reasons: list[str]) -> dict:
            row.update({"state": stage, "reasons": reasons})
            return {"task": "BW-016", "lift": lift.key, "phase": stage, "at_s": clock, "reasons": reasons}

        issued = min(demand, balance["reclaim"]["available_g"])
        portions = {"reclaim_g": issued, "borrow_g": demand - issued}
        if coverage["reasons"]:
            hold = fail("HELD_BEFORE_DISPATCH", coverage["reasons"])
            continue
        if portions["borrow_g"] > balance["borrow"]["available_g"]:
            reasons = ["SUITABLE_DRY_STOCK_SHORT"] + [r for r in (check, borrow_issue) if r]
            hold = fail("HELD_BEFORE_DISPATCH", reasons)
            continue
        if portions["borrow_g"]:
            clock = max(clock, arrival)
        # Keep reclaimed and borrowed deliveries separate even within one lift.
        trips = sum(math.ceil(Fraction(amount, dry_payload)) for amount in portions.values())
        row.update({"start_s": clock, "issued": portions, "trips": trips})
        for role in ROLES:
            balance[role]["available_g"] -= portions[role + "_g"]
        clock += trips * process["transfer_s"]
        identity = {"revision": revision, "lift": lift.key}
        reason = _status(lift.delivery, {**identity, **portions}, "FILL_DELIVERY")
        if reason:
            for role in ROLES:
                balance[role]["inDoubt_g"] += portions[role + "_g"]
            hold = fail("DELIVERY_HELD", [reason])
            continue
        row["placed_s"] = clock + process["spread_s"]
        clock = row["placed_s"] + coverage["work_s"]
        reason = _status(lift.coverage, {**identity, "compactor": key, "traverses": coverage["traverses"]}, "COVERAGE_RECORD")
        measurements, reasons = [], [reason] if reason else []
        if not reasons:
            clock += process["test_s"]
            measurements, reasons = _quality(lift, region, revision, process)
        row["measurements"] = measurements
        for role in ROLES:
            balance[role]["placedPending_g" if reasons else "reviewed_g"] += portions[role + "_g"]
        if reasons:
            hold = fail("PLACED_REVIEW_HELD", reasons)
        else:
            row.update({"state": "SIMULATED_REVIEW_COMPLETE", "reviewed_s": clock})

    cover_options = {}
    for key, machine in sorted(compactors.items()):
        runs = [_coverage(lift, strips["COVER"], machine, process["passes"]) for lift in lifts if lift.zone == "COVER"]
        reasons = sorted({reason for run in runs for reason in run["reasons"]})
        cover_options[key] = {"reasons": reasons, "coverageWork_s": None if reasons else sum(r["work_s"] for r in runs)}
    return {"schema": SCHEMA, "revision": revision, "state": "HOLD" if hold else "SIMULATED_REVIEWS_COMPLETE",
            "hold": hold, "stockpile": {"confirmedLoose_cm3": confirmed, "dryBasis_g": raw,
                                       "retainedUsable_g": available, "screenRejected_g": screened - available,
                                       "unprocessed_g": raw - screened, "screenFinished_s": screen_done if screen else None,
                                       "suitabilityIssue": check, "preparationBlockers": preparation},
            "borrow": {"matchedDry_g": borrowed, "issue": borrow_issue, "available_s": arrival},
            "conditionedDryPayload_g": dry_payload, "balance": balance, "lifts": ledger, "coverEquipment": cover_options,
            "targetVolume_cm3": sum(row["volume_cm3"] for row in ledger),
            "reviewedVolume_cm3": sum(row["volume_cm3"] for row in ledger if row["state"] == "SIMULATED_REVIEW_COMPLETE"),
            "physicalBackfillAllowed": False, "materialReuseApproved": False, "automaticRestart": False}

# SPDX-License-Identifier: Apache-2.0
"""Synthetic mansion steel stock and staged kit custody. No machine output."""

from dataclasses import dataclass
import re

from .config import ConfigError, _keys, _mapping
from .frame_cuts import allocate
from .geohazard_rural import reject_private_location_data


SCHEMA = "open-construction-equipment/frame-shop/1"
MG_PER_KG = 1_000_000  # mm times g/m gives mg


@dataclass(frozen=True)
class Profile:
    line_mass: int
    envelope: tuple[int, int]


@dataclass(frozen=True)
class Bar:
    lot: str
    heat: str
    profile: str
    length: int
    arrival: int | None


@dataclass(frozen=True)
class Member:
    storey: int
    profile: str
    length: int
    holes: int
    inspection: dict | None


def _object(value: object, fields: set[str], label: str) -> dict:
    row = _mapping(value, label)
    _keys(row, fields, set(), label)
    return row


def _int(value: object, label: str, low: int = 1, high: int = 1_000_000) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{label} needs a whole number from {low} to {high}")
    return value


def _id(value: object, prefix: str) -> str:
    if type(value) is not str or not re.fullmatch(prefix + r"[1-9][0-9]{0,3}", value):
        raise ConfigError(f"expected anonymous {prefix} identifier")
    return value


def _items(value: object, label: str, low: int, high: int) -> list:
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise ConfigError(f"expected {low} to {high} {label}")
    return value


def _pair(value: object, label: str) -> tuple:
    return tuple(_int(n, label) for n in _items(value, label, 2, 2))


def _result(row: dict) -> str:
    value = row["result"]
    if value not in ("SIMULATED_PASS", "REJECTED"):
        raise ConfigError("expected SIMULATED_PASS or REJECTED frame record")
    return value


def _revision(value: object) -> str:
    if type(value) is not str or not re.fullmatch(r"SIM-[A-Z0-9-]{1,35}", value):
        raise ConfigError("expected anonymous SIM drawing revision")
    return value


def _read(document: dict, storeys: int) -> tuple:
    reject_private_location_data(document)
    case = _object(document, {"schema", "synthetic", "revision", "profiles", "stock", "members", "shop", "siteRecords"},
                   "frame shop case")
    if case["schema"] != SCHEMA or case["synthetic"] is not True:
        raise ConfigError("expected a synthetic frame shop case")
    revision = _revision(case["revision"])
    profiles = {}
    for row in _items(case["profiles"], "profile families", 1, 16):
        data = _object(row, {"id", "linearMass_g_m", "sectionEnvelope_mm"}, "profile")
        key = _id(data["id"], "P")
        if key in profiles:
            raise ConfigError("duplicate frame profile")
        profiles[key] = Profile(_int(data["linearMass_g_m"], "profile mass per metre"),
                                _pair(data["sectionEnvelope_mm"], "profile width and height"))
    stock, local_issues = {}, {}
    for row in _items(case["stock"], "stock lots", 1, 32):
        data = _object(row, {"lot", "heat", "profile", "length_mm", "bars", "arrival_min", "receipt"}, "frame stock")
        key, heat, profile = (_id(data[name], prefix) for name, prefix in (("lot", "S"), ("heat", "H"), ("profile", "P")))
        if key in local_issues or profile not in profiles:
            raise ConfigError("duplicate frame lot or unknown profile")
        arrival = _int(data["arrival_min"], "local arrival", 0) if data["arrival_min"] is not None else None
        length, count = _int(data["length_mm"], "stock length"), _int(data["bars"], "stock bars", 1, 96)
        receipt = data["receipt"]
        reason = None
        if receipt is None or arrival is None:
            reason = "LOCAL_STOCK_RECEIPT_MISSING"
        if receipt is not None:
            receipt = _object(receipt, {"lot", "heat", "profile", "result"}, "steel receipt")
            cited = tuple(_id(receipt[k], p) for k, p in (("lot", "S"), ("heat", "H"), ("profile", "P")))
            result = _result(receipt)
            if cited != (key, heat, profile):
                reason = "LOCAL_STOCK_IDENTITY_MISMATCH"
            elif result == "REJECTED":
                reason = "LOCAL_STOCK_RECEIPT_REJECTED"
        local_issues[key] = reason
        for i in range(1, count + 1):
            stock[key + "/" + str(i)] = Bar(key, heat, profile, length, arrival)
    if len(stock) > 160:
        raise ConfigError("frame stock comparison supports up to 160 bars")
    members = {}
    for row in _items(case["members"], "frame members", storeys, 96):
        data = _object(row, {"id", "storey", "profile", "length_mm", "holes", "inspection"}, "member")
        key, profile = _id(data["id"], "M"), _id(data["profile"], "P")
        if key in members or profile not in profiles:
            raise ConfigError("duplicate member or unknown profile")
        inspection = data["inspection"]
        if inspection is not None:
            inspection = _object(inspection, {"member", "revision", "profile", "heat", "length_mm", "holes", "result"},
                                 "member inspection")
            for field, prefix in (("member", "M"), ("profile", "P"), ("heat", "H")):
                _id(inspection[field], prefix)
            _revision(inspection["revision"])
            _int(inspection["length_mm"], "inspected length")
            _int(inspection["holes"], "inspected holes", 0, 100)
            _result(inspection)
        members[key] = Member(_int(data["storey"], "member storey", 1, storeys), profile,
                              _int(data["length_mm"], "member length"), _int(data["holes"], "hole count", 0, 100),
                              inspection)
    if {m.storey for m in members.values()} != set(range(1, storeys + 1)):
        raise ConfigError("the cut list needs a member for each planned storey")
    pairs = {"sawEnvelope_mm", "drillEnvelope_mm"}
    independent = {"maxStockLength_mm", "maxStockMass_kg", "maxDrillLength_mm", "barSetup_min",
                   "cut_min", "drillSetup_min", "hole_min", "inspect_min", "minRemnant_mm"}
    zero_allowed = {"kerf_mm", "endTrim_mm", "inspectionTolerance_mm"}
    shop = _object(case["shop"], pairs | independent | zero_allowed, "frame shop equipment")
    shop = {**{k: _int(shop[k], k, 0 if k in zero_allowed else 1) for k in independent | zero_allowed},
            **{k: _pair(shop[k], k) for k in pairs}}
    receipts = _items(case["siteRecords"], "site record rows", storeys, storeys)
    site = {}
    for row in receipts:
        data = _object(row, {"storey", "delivery", "connection"}, "site records")
        floor = _int(data["storey"], "record storey", 1, storeys)
        if floor in site:
            raise ConfigError("duplicate site records for one storey")
        expected = sorted(key for key, member in members.items() if member.storey == floor)
        checks = {}
        for key in ("delivery", "connection"):
            record = data[key]
            role = key.upper()
            if record is None:
                checks[role] = role + "_RECORD_MISSING"
                continue
            record = _object(record, {"storey", "revision", "role", "members", "result"}, "site receipt")
            listed = sorted(_id(item, "M") for item in _items(record["members"], "receipt members", 1, 96))
            cited = (_int(record["storey"], "receipt storey", 1, storeys), _revision(record["revision"]),
                     record["role"], listed)
            if record["role"] not in ("DELIVERY", "CONNECTION"):
                raise ConfigError("unknown frame site record role")
            result = _result(record)
            checks[role] = (role + "_RECORD_MISMATCH" if cited != (floor, revision, role, expected)
                            else role + "_RECORD_REJECTED" if result == "REJECTED" else None)
        site[floor] = checks
    return revision, profiles, stock, local_issues, members, shop, site


def _fits(shape: tuple, opening: tuple) -> bool:
    return all(a <= b for a, b in zip(shape, opening, strict=True))


def _profile_plan(members: dict, stock: dict, profiles: dict, shop: dict, n: int) -> tuple[dict, dict, list]:
    patterns, outcomes, reasons = {}, {}, []
    for profile in sorted(profiles):
        demand = {key: m.length for key, m in members.items() if m.profile == profile and m.storey <= n}
        if not demand:
            continue
        drill = sorted(key for key in demand if members[key].holes and (
            members[key].length > shop["maxDrillLength_mm"]
            or not _fits(profiles[profile].envelope, shop["drillEnvelope_mm"])))
        stock_lengths = [(key, bar.length) for key, bar in stock.items() if bar.profile == profile]
        if drill:
            reasons.extend("DRILL_ENVELOPE_" + key for key in drill)
            continue
        plan = allocate(demand, stock_lengths, shop["kerf_mm"], shop["endTrim_mm"])
        outcomes[profile] = {k: plan[k] for k in ("state", "nodes")}
        if not plan["patterns"]:
            marker = "CUT_SEARCH_UNRESOLVED_" if plan["state"] == "UNRESOLVED" else "COMPATIBLE_STOCK_SHORT_"
            reasons.append(marker + profile)
        patterns.update(plan["patterns"])
    return patterns, outcomes, reasons


def _inspection(member_id: str, member: Member, bar: Bar, revision: str, tolerance: int) -> str | None:
    row = member.inspection
    if row is None:
        return "MEMBER_INSPECTION_MISSING"
    if (row["member"], row["revision"], row["profile"], row["heat"]) != (member_id, revision, bar.profile, bar.heat):
        return "MEMBER_INSPECTION_IDENTITY_MISMATCH"
    if row["result"] == "REJECTED":
        return "MEMBER_INSPECTION_REJECTED"
    if abs(row["length_mm"] - member.length) > tolerance or row["holes"] != member.holes:
        return "MEMBER_MEASUREMENT_OUTSIDE_INPUT"
    return None


def _run_shop(patterns: dict, bars: dict, members: dict, revision: str, shop: dict) -> tuple[list, dict]:
    ledger, made, ready_cut = [], {}, []
    saw, drill, inspect = 0, 0, 0
    kerf, trim = shop["kerf_mm"], 2 * shop["endTrim_mm"]
    pending = set(patterns)
    while pending:
        bar_id = min(pending, key=lambda k: (max(saw, bars[k].arrival),
                                             min(members[m].storey for m in patterns[k]), k))
        pending.remove(bar_id)
        bar = bars[bar_id]
        pieces = patterns[bar_id]
        net = sum(members[k].length for k in pieces)
        exact = net + (len(pieces) - 1) * kerf == bar.length - trim
        cuts = len(pieces) - int(exact)
        tail = bar.length - trim - net - cuts * kerf
        start = max(saw, bar.arrival)
        saw = start + shop["barSetup_min"] + cuts * shop["cut_min"]
        ledger.append({"bar": bar_id, "lot": bar.lot, "heat": bar.heat, "profile": bar.profile,
                       "stock_mm": bar.length, "trim_mm": trim, "kerf_mm": cuts * kerf,
                       "reusableTail_mm": tail if tail >= shop["minRemnant_mm"] else 0,
                       "scrapTail_mm": tail if tail < shop["minRemnant_mm"] else 0,
                       "sawStart_min": start, "sawEnd_min": saw, "members": pieces})
        ready_cut.extend((saw, members[k].storey, k, bar_id) for k in pieces)
    ready_inspect = []
    for cut, storey, key, bar_id in sorted(ready_cut):
        member = members[key]
        finished = cut
        if member.holes:
            drill = max(drill, cut) + shop["drillSetup_min"] + member.holes * shop["hole_min"]
            finished = drill
        ready_inspect.append((finished, storey, key, bar_id))
    for finished, _, key, bar_id in sorted(ready_inspect):
        inspect = max(inspect, finished) + shop["inspect_min"]
        bar = bars[bar_id]
        reason = _inspection(key, members[key], bar, revision, shop["inspectionTolerance_mm"])
        made[key] = {"state": "QUARANTINED" if reason else "INSPECTED", "reason": reason,
                     "bar": bar_id, "heat": bar.heat, "inspection_min": inspect}
    return ledger, made


def frame_shop(document: dict, storeys: int, *, profile_receipt: dict | None,
               shop_reasons: list[str], site_reasons: list[str], reviews: dict[int, list[str]]) -> dict:
    revision, profiles, bars, local, members, shop, site = _read(document, storeys)
    blockers = list(shop_reasons)
    admitted_time = (profile_receipt["usableArrival_min"]
                     if profile_receipt and profile_receipt.get("product") == "PROFILE" else None)
    if admitted_time is None:
        blockers.append("PROFILE_SOURCE_RECEIPT_UNCONFIRMED")
    admitted_mass = sum(b.length * profiles[b.profile].line_mass for b in bars.values() if local[b.lot] is None)
    if profile_receipt and admitted_time is not None and admitted_mass > profile_receipt["received_kg"] * MG_PER_KG:
        blockers.append("PROFILE_RECEIPT_MASS_OVERALLOCATED")
    eligible, unused_reasons = {}, {}
    for key, b in sorted(bars.items(), key=lambda row: (row[1].arrival is None, row[1].arrival, row[0])):
        profile = profiles[b.profile]
        reason = local[b.lot]
        if reason is None and (b.length > shop["maxStockLength_mm"]
                               or b.length * profile.line_mass > shop["maxStockMass_kg"] * MG_PER_KG
                               or not _fits(profile.envelope, shop["sawEnvelope_mm"])):
            reason = "SAW_STOCK_ENVELOPE"
        if reason:
            unused_reasons[key] = reason
        elif not blockers:
            eligible[key] = Bar(b.lot, b.heat, b.profile, b.length, max(admitted_time, b.arrival))

    prefix, patterns, outcomes, future, failed_outcomes = 0, {}, {}, [], {}
    if not blockers:
        lo, hi = 0, storeys + 1
        while hi - lo > 1:
            n = (hi + lo) // 2
            trial, result, issues = _profile_plan(members, eligible, profiles, shop, n)
            if issues:
                hi, future, failed_outcomes = n, issues, result
            else:
                lo, patterns, outcomes = n, trial, result
        prefix = lo
    ledger, made = _run_shop(patterns, eligible, members, revision, shop)
    balances = {}
    for profile, section in sorted(profiles.items()):
        rows = [b for b in ledger if b["profile"] == profile]
        values = {
            "leftUncut_mm": sum(b.length for k, b in eligible.items() if b.profile == profile and k not in patterns),
            "heldStock_mm": sum(b.length for k, b in bars.items() if b.profile == profile and k not in eligible),
            "trim_mm": sum(b["trim_mm"] for b in rows), "kerf_mm": sum(b["kerf_mm"] for b in rows),
            "reusableTail_mm": sum(b["reusableTail_mm"] for b in rows),
            "scrapTail_mm": sum(b["scrapTail_mm"] for b in rows),
            "inspected_mm": sum(members[k].length for k, m in made.items()
                                if members[k].profile == profile and m["state"] == "INSPECTED"),
            "quarantined_mm": sum(members[k].length for k, m in made.items()
                                  if members[k].profile == profile and m["state"] == "QUARANTINED"),
        }
        stock_length = sum(bar.length for bar in bars.values() if bar.profile == profile)
        if sum(values.values()) != stock_length:
            raise ConfigError("frame stock ledger does not close")
        balances[profile] = {"input_mm": stock_length, **values, "linearMass_g_m": section.line_mass}
    opened_mass = sum(b["stock_mm"] * profiles[b["profile"]].line_mass for b in ledger)
    dedicated_mass = []
    for key in made:
        member = members[key]
        exact = member.length + 2 * shop["endTrim_mm"]
        length = min((b.length for b in eligible.values()
                      if b.profile == member.profile and (b.length == exact or b.length >= exact + shop["kerf_mm"])),
                     default=None)
        if length is not None:
            dedicated_mass.append(length * profiles[member.profile].line_mass)
    reference_kg = sum(dedicated_mass) / MG_PER_KG if made and len(dedicated_mass) == len(made) else None
    kit = {}
    for n in range(1, storeys + 1):
        keys = sorted(k for k, m in members.items() if m.storey == n)
        lines = {k: made.get(k) for k in keys}
        reasons = list(blockers or future) if n > prefix else sorted({
            row["reason"] for row in lines.values() if row["reason"] is not None})
        kit[n] = {"members": keys, "state": "HOLD" if reasons else "INSPECTED",
                  "ready_min": None if reasons else max(row["inspection_min"] for row in lines.values()),
                  "reasons": reasons}

    levels, hold = {}, None
    for n in range(1, storeys + 1):
        level = levels[n] = {"state": "NOT_REACHED", "placed": False, "reviewed": False}
        if hold:
            continue
        entry = (list(site_reasons) if n == 1 else []) + kit[n]["reasons"]
        if not entry and site[n]["DELIVERY"]:
            entry = [site[n]["DELIVERY"]]
        if entry:
            level["state"] = "HELD_BEFORE_PLACEMENT"
            hold = {"task": f"LEVEL-{n}", "reasons": list(dict.fromkeys(entry))}
            continue
        level["placed"] = True
        reasons = list(reviews.get(n, []))
        if site[n]["CONNECTION"]:
            reasons.append(site[n]["CONNECTION"])
        if reasons:
            level["state"] = "PLACED_REVIEW_HELD"
            hold = {"task": f"CHECK-{n}", "reasons": list(dict.fromkeys(reasons))}
        else:
            level.update({"state": "SIMULATED_REVIEW_COMPLETE", "reviewed": True})
    return {"schema": SCHEMA, "revision": revision, "shopBlockers": blockers, "stockExclusions": unused_reasons,
            "admittedStock_kg": admitted_mass / MG_PER_KG if not blockers else 0,
            "profileReceipt_min": admitted_time,
            "equipmentInputs": {key: shop[key] for key in ("maxStockLength_mm", "maxStockMass_kg", "sawEnvelope_mm",
                                                           "maxDrillLength_mm", "drillEnvelope_mm")},
            "completeCutListThroughStorey": prefix, "optimization": outcomes, "cutting": ledger,
            "nextUnplannedStorey": {"storey": prefix + 1, "reasons": future, "optimization": failed_outcomes}
            if future else None,
            "lengthBalance": balances, "openedStock_kg": opened_mass / MG_PER_KG,
            "oneNewBarPerMember_kg": reference_kg,
            "members": {key: {"length_mm": m.length, "profile": m.profile, "storey": m.storey, "holes": m.holes,
                              **made.get(key, {"state": "NOT_CUT"})} for key, m in sorted(members.items())},
            "kits": kit, "siteReplay": {"levels": levels, "hold": hold,
                                         "placedStoreys": sum(row["placed"] for row in levels.values()),
                                         "reviewedStoreys": sum(row["reviewed"] for row in levels.values())},
            "physicalStartAllowed": False, "structuralRelease": False, "automaticRestart": False}

# SPDX-License-Identifier: Apache-2.0
"""Synthetic accommodation manufacturing, quay custody and onboard loading."""

from collections import Counter
import hashlib
import heapq
import json
import math
import re

from .config import ConfigError, _keys, _mapping, _number
from .float_out import quay_hydrostatics
from .geohazard_rural import reject_private_location_data


SCHEMA = "open-construction-equipment/quay-outfit/1"
STEPS = ("FACTORY", "ARRIVAL", "LANDED", "CRANE_CLEAR", "SEATED", "SERVICES", "BOUNDARY")
MATERIALS = ("PANELS", "FIXTURES", "SERVICES")


def _object(raw: object, fields: str, label: str) -> dict:
    item = _mapping(raw, label)
    _keys(item, set(fields.split()), set(), label)
    return item


def _seq(raw: object, minimum: int, maximum: int, label: str) -> list:
    if not isinstance(raw, list) or not minimum <= len(raw) <= maximum:
        raise ConfigError(f"expected {minimum} to {maximum} {label}")
    return raw


def _int(raw: object, label: str, low: int = 1, high: int = 10**9) -> int:
    if type(raw) is not int or not low <= raw <= high:
        raise ConfigError(f"{label} expects an integer from {low} to {high}")
    return raw


def _label(raw: object, pattern: str, label: str) -> str:
    if type(raw) is not str or not re.fullmatch(pattern, raw):
        raise ConfigError(f"invalid anonymous {label}")
    return raw


def _vector(raw: object, label: str, low: int = 1) -> tuple:
    return tuple(_int(n, label, low) for n in _seq(raw, 3, 3, label))


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def outfit_basis(afloat: dict, floating: dict) -> str:
    basis = {key: floating[key] for key in ("project", "revision", "hullDepth_m", "sections", "waterDensity_kg_m3", "tanks")}
    basis["mass"] = sorted(afloat["basisMass"], key=lambda row: row["identity"])
    return _digest(basis)


def module_digest(row: dict) -> str:
    basis = {key: value for key, value in row.items() if key != "records"}
    basis["materials_gross_kg"] = dict(sorted(basis["materials_gross_kg"].items()))
    return _digest(basis)


def _record(raw: object, expected: dict, role: str) -> str | None:
    if raw is None:
        return role + "_RECORD_MISSING"
    row = _object(raw, " ".join(expected) + " result", "outfit record")
    if row["result"] not in ("SIMULATED_PASS", "REJECTED"):
        raise ConfigError("expected a synthetic outfit record")
    if any(row[key] != value or type(row[key]) is not type(value) for key, value in expected.items()):
        return role + "_RECORD_MISMATCH"
    return role + "_RECORD_REJECTED" if row["result"] == "REJECTED" else None


def _read(document: dict, project: str) -> tuple:
    reject_private_location_data(document)
    c = _object(document, "schema synthetic project revision floatBasisDigest quayReady_min factoryCells "
                "lots modules routes equipment limits finalReview", "outfit case")
    if c["schema"] != SCHEMA or c["synthetic"] is not True or c["project"] != project:
        raise ConfigError("expected a matching synthetic quay outfit case")
    revision = _label(c["revision"], r"SIM-[A-Z0-9-]{1,35}", "outfit revision")
    _label(c["floatBasisDigest"], r"[0-9a-f]{64}", "float basis identity")
    _int(c["quayReady_min"], "quay availability", 0)
    _int(c["factoryCells"], "factory cells", high=6)
    lots, routes, units, recalls, used_slots = {}, {}, {}, {}, set()
    for row in _seq(c["lots"], 3, 48, "outfit supply lots"):
        lot = _object(row, "id material dry_kg arrival_min receipt", "outfit supply")
        key = _label(lot["id"], r"L[1-9][0-9]{0,2}", "stock lot")
        if key in lots or lot["material"] not in MATERIALS:
            raise ConfigError("expected unique outfit lots with known materials")
        kg = _int(lot["dry_kg"], "supply mass")
        _int(lot["arrival_min"], "supply arrival", 0)
        issue = _record(lot["receipt"], {"lot": key, "revision": revision, "dry_kg": kg}, "SUPPLY")
        lots[key] = {**lot, "issue": issue}
    for row in _seq(c["routes"], 1, 20, "onboard routes"):
        route = _object(row, "id opening_mm deckGrossLimit_kg waypoints", "onboard route")
        key = _label(route["id"], r"R[1-9][0-9]{0,2}", "route")
        if key in routes:
            raise ConfigError("duplicate outfit route")
        opening = _vector(route["opening_mm"], "loading opening")
        _int(route["deckGrossLimit_kg"], "transient deck cargo allowance")
        points = []
        for raw in _seq(route["waypoints"], 1, 12, "loading waypoints"):
            point = _object(raw, "cg_mm width_mm height_mm across turnSquare_mm", "loading waypoint")
            _vector(point["cg_mm"], "loading center", -1_000_000)
            for name in ("width_mm", "height_mm", "turnSquare_mm"):
                _int(point[name], name, 0 if name == "turnSquare_mm" else 1)
            if type(point["across"]) is not bool:
                raise ConfigError("expected a declared waypoint orientation")
            points.append(point)
        routes[key] = {**route, "opening_mm": opening, "waypoints": points}
    for row in _seq(c["modules"], 1, 32, "outfit modules"):
        unit = _object(row, "id revision slot route envelope_mm rigging_kg installedCG_mm materials_gross_kg "
                       "newAfterFloat minutes records", "outfit module")
        key = _label(unit["id"], r"U[1-9][0-9]{0,2}", "module")
        slot = _label(unit["slot"], r"D[1-9][0-9]{0,2}", "deck slot")
        route = _label(unit["route"], r"R[1-9][0-9]{0,2}", "route")
        if key in units or slot in used_slots or route not in routes or unit["newAfterFloat"] is not True:
            raise ConfigError("each new outfit module needs a distinct slot and known route")
        used_slots.add(slot)
        _int(unit["revision"], "module revision")
        _vector(unit["envelope_mm"], "module envelope")
        _vector(unit["installedCG_mm"], "installed center", -1_000_000)
        _int(unit["rigging_kg"], "removable rigging")
        materials = _mapping(unit["materials_gross_kg"], "whole-module stock")
        if materials.keys() - lots.keys() or {lots[key]["material"] for key in materials} != set(MATERIALS):
            raise ConfigError("module needs panel, fixture and service stock from known lots")
        for n in materials.values():
            _int(n, "module lot withdrawal")
        minutes = _object(unit["minutes"], "factory move lift roll services boundary", "module durations")
        for field, n in minutes.items():
            _int(n, field + " minutes")
        raw_records = _object(unit["records"], " ".join(STEPS), "outfit module records")
        identity = {"caseRevision": revision, "module": key, "moduleDigest": module_digest(unit)}
        recalls[key] = {role: _record(raw_records[role], {**identity, "role": role}, role) for role in STEPS}
        units[key] = unit
    equip = _object(c["equipment"], "craneNetPlusRig_kg carrierTare_kg carrierHeight_mm margin_mm", "outfit equipment")
    for name, value in equip.items():
        _int(value, name, 0 if name == "margin_mm" else 1)
    limits = _object(c["limits"], "minInitialGM_m minFreeboard_m maxTrim_deg maxHeel_deg quayDepth_m minUnderKeel_m",
                     "quay comparison limits")
    limits = {key: _number(limits, key, "quay comparison limit", .001, 5 if key.endswith("_deg") else 1000)
              for key in sorted(limits)}
    return c, lots, units, routes, equip, limits, recalls


def _shop(lots: dict, units: dict, records: dict, cells: int, unavailable: set[str]) -> tuple[dict, dict]:
    inventory = {key: lot["dry_kg"] for key, lot in lots.items()}
    queue = [(0, i) for i in range(1, cells + 1)]
    results = {}
    due = {key: max(lots[lot]["arrival_min"] for lot in row["materials_gross_kg"]) for key, row in units.items()}
    for key in sorted(units, key=lambda n: (due[n], n)):
        unit = units[key]
        req = unit["materials_gross_kg"]
        reasons = ["UNAVAILABLE_" + name for name in sorted(unavailable)]
        reasons.extend(lots[lot]["issue"] + "_" + lot for lot in sorted(req) if lots[lot]["issue"])
        reasons.extend("OUTFIT_STOCK_SHORT_" + lot for lot in sorted(req) if req[lot] > inventory[lot])
        if reasons:
            results[key] = {"state": "HOLD", "reasons": reasons}
            continue
        free, bay = heapq.heappop(queue)
        start = max(free, due[key])
        end = start + unit["minutes"]["factory"]
        heapq.heappush(queue, (end, bay))
        for lot, kg in req.items():
            inventory[lot] -= kg
        issue = records[key]["FACTORY"]
        results[key] = {"state": "QUARANTINED" if issue else "READY", "reasons": [issue] if issue else [],
                        "bay": bay, "start_min": start, "end_min": end, "mass_kg": sum(req.values())}
    return results, {key: {"input_kg": lot["dry_kg"], "issued_kg": lot["dry_kg"] - inventory[key],
                           "unspent_kg": inventory[key], "receiptIssue": lot["issue"]}
                     for key, lot in sorted(lots.items())}


def _totals(basis: list, installed: list, mass: int = 0, cg_mm: tuple = (0, 0, 0)) -> dict:
    rows = [*basis, *installed]
    if mass:
        rows.append({"kg": mass, "cg": tuple(n / 1000 for n in cg_mm)})
    kg = math.fsum(row["kg"] for row in rows)
    cg = tuple(math.fsum(row["kg"] * row["cg"][axis] for row in rows) / kg for axis in range(3))
    return {"mass_kg": kg, "cg_m": cg}


def _screen(unit: dict, mass: int, route: dict, equipment: dict, limits: dict,
            float_doc: dict, basis: list, installed: list) -> tuple[list, list]:
    length, width, height = unit["envelope_mm"]
    margin = equipment["margin_mm"]
    gross = mass + equipment["carrierTare_kg"]
    carrier_height = height + equipment["carrierHeight_mm"]
    reasons, stations = [], []
    if mass + unit["rigging_kg"] > equipment["craneNetPlusRig_kg"]:
        reasons.append("QUAY_CRANE_CAPACITY")
    if gross > route["deckGrossLimit_kg"]:
        reasons.append("DECK_GROSS_ALLOWANCE")
    if any(a + 2 * margin > b for a, b in zip((length, width, carrier_height), route["opening_mm"], strict=True)):
        reasons.append("LOADING_OPENING_ENVELOPE")
    across = False
    diagonal = 1 + math.isqrt(length**2 + width**2 - 1)
    for n, mark in enumerate(route["waypoints"], 1):
        if (length if mark["across"] else width) + 2 * margin > mark["width_mm"] or (
                carrier_height + 2 * margin > mark["height_mm"]):
            reasons.append(f"ROUTE_ENVELOPE_{n}")
        if across != mark["across"] and mark["turnSquare_mm"] < diagonal + 2 * margin:
            reasons.append(f"ROUTE_TURN_ENVELOPE_{n}")
        across = mark["across"]
        stations.append((f"WAYPOINT-{n}", gross, mark["cg_mm"]))
    stations.append(("FINAL_SLOT", mass, unit["installedCG_mm"]))
    screens = []
    for label, kg, cg in stations:
        total = _totals(basis, installed, kg, cg)
        hydro, issues = quay_hydrostatics(float_doc, total, limits)
        under_keel = None if hydro["maxDraft_m"] is None else limits["quayDepth_m"] - hydro["maxDraft_m"]
        if under_keel is not None and under_keel < limits["minUnderKeel_m"]:
            issues.append("QUAY_UNDER_KEEL_BELOW_INPUT")
        screens.append({"point": label, "cargo_kg": kg, "totals": total, "initialGM_m": hydro["initialCorrectedGM_m"],
                        "heel_deg": hydro["heel_deg"], "trim_deg": hydro["trim_deg"], "underKeel_m": under_keel,
                        "reasons": issues})
        reasons.extend(label + "_" + issue for issue in issues)
    return screens, reasons


def _campaign(case: dict, units: dict, routes: dict, equipment: dict, limits: dict, stock: dict, records: dict,
              afloat: dict, floating: dict, fit_missing: set[str], test_missing: set[str], basis_id: str,
              final_issue: str | None) -> dict:
    basis = afloat["basisMass"]
    clock = case["quayReady_min"]
    installed, rows, onboard = [], {}, {}
    in_doubt, unknown_center, reserved, carrier = 0, False, None, []
    gate = ["QUAY_HANDOFF_UNCONFIRMED"] if not afloat["quayConfirmed"] or afloat["state"] != "SIMULATED_QUAY_HANDOFF" else []
    if case["floatBasisDigest"] != basis_id:
        gate.append("FLOAT_BASIS_MISMATCH")
    gate.extend("UNAVAILABLE_" + name for name in sorted(fit_missing))
    hold = {"task": "FIT", "stage": "PREFIT", "reasons": gate} if gate else None
    if not hold:
        for key, unit in units.items():
            row = rows[key] = {"state": "SHORE", "events": []}
            events, mins = row["events"], unit["minutes"]
            module = stock[key]
            route = routes[unit["route"]]
            mass = sum(unit["materials_gross_kg"].values())
            reasons = module["reasons"]
            if not reasons:
                row["loadScreens"], reasons = _screen(unit, mass, route, equipment, limits, floating, basis, installed)
            if reasons:
                hold = {"task": "FIT", "module": key, "stage": "DISPATCH", "reasons": reasons}
                break
            clock = max(clock, module["end_min"])
            row["start_min"] = clock
            duration = {"ARRIVAL": mins["move"], "LANDED": mins["lift"], "CRANE_CLEAR": 0,
                        "SEATED": mins["roll"], "SERVICES": mins["services"], "BOUNDARY": mins["boundary"]}
            for role in STEPS[1:]:
                clock += duration[role]
                reason = records[key][role]
                events.append({"role": role, "at_min": clock, "accepted": reason is None})
                if role == "LANDED":
                    reserved = key
                    if not reason:
                        onboard[key] = {"kg": mass, "cg": tuple(n / 1000 for n in route["waypoints"][0]["cg_mm"])}
                        carrier = [{"kg": equipment["carrierTare_kg"], "cg": onboard[key]["cg"]}]
                    else:
                        in_doubt = mass
                if role == "CRANE_CLEAR" and not reason:
                    reserved = None
                if role == "SEATED":
                    if reason:
                        unknown_center = True
                    else:
                        onboard[key]["cg"] = tuple(n / 1000 for n in unit["installedCG_mm"])
                        installed.append(onboard[key])
                        carrier = []
                if reason:
                    row["state"] = "HOLD"
                    hold = {"task": "FIT", "module": key, "stage": role, "reasons": [reason]}
                    break
            if hold:
                break
            row["state"] = "SIMULATED_BOUNDARY_AND_SERVICES"
    if not hold:
        reasons = ["UNAVAILABLE_" + name for name in sorted(test_missing)] + ([final_issue] if final_issue else [])
        if reasons:
            hold = {"task": "TESTS", "stage": "FINAL_WEIGHT", "reasons": reasons}
    return {"state": "HOLD" if hold else "SIMULATED_OUTFIT_CHECKS_COMPLETE", "hold": hold,
            "completion_min": None if hold else clock, "lastReached_min": clock, "modules": rows,
            "serviceReviewed": sum(row["state"] == "SIMULATED_BOUNDARY_AND_SERVICES" for row in rows.values()),
            "cargoSupportedByVessel_kg": sum(row["kg"] for row in onboard.values()),
            "cargoSeated_kg": sum(row["kg"] for row in installed), "cargoUnconfirmed_kg": in_doubt,
            "retainedCarrier_kg": sum(row["kg"] for row in carrier),
            "quayCraneReservedFor": reserved,
            "vesselCondition": None if in_doubt or unknown_center or not afloat["quayConfirmed"]
            else _totals(basis, [*onboard.values(), *carrier])}


def quay_outfit(document: dict, afloat: dict, floating: dict, project: str, *, factory_missing: set[str],
                fit_missing: set[str], test_missing: set[str]) -> dict:
    c, lots, units, routes, equip, limits, records = _read(document, project)
    known_base = {row["identity"] for row in afloat["basisMass"]}
    if known_base.intersection(units):
        raise ConfigError("new module conflicts with float-out installed mass identity")
    basis = outfit_basis(afloat, floating)
    final_issue = _record(c["finalReview"], {"revision": c["revision"], "basisDigest": basis,
                                             "modules": {key: module_digest(unit) for key, unit in units.items()}},
                          "FINAL_WEIGHT")
    shop, inputs = _shop(lots, units, records, c["factoryCells"], factory_missing)
    outcome = _campaign(c, units, routes, equip, limits, shop, records, afloat, floating, fit_missing, test_missing,
                        basis, final_issue)
    alternative = None
    if c["factoryCells"] < 6:
        more, _ = _shop(lots, units, records, c["factoryCells"] + 1, factory_missing)
        trial = _campaign(c, units, routes, equip, limits, more, records, afloat, floating, fit_missing, test_missing,
                          basis, final_issue)
        a, b = trial["completion_min"], outcome["completion_min"]
        alternative = {"completion_min": a, "change_min": a - b if a is not None and b is not None else None}
    return {"schema": SCHEMA, "revision": c["revision"], "project": project, "floatBasisDigest": basis,
            "quayReady_min": c["quayReady_min"], "factory": shop, "stock": inputs, "baseline": outcome,
            "manifest": {key: {"slot": unit["slot"], "route": unit["route"], "envelope_mm": unit["envelope_mm"],
                               "mass_kg": sum(unit["materials_gross_kg"].values())} for key, unit in units.items()},
            "additionalFactoryCell": alternative,
            "trialAuthorized": False, "stabilityVerified": False, "physicalValidationPerformed": False,
            "automaticRestart": False}

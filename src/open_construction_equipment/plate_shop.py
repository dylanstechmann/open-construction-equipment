# SPDX-License-Identifier: Apache-2.0
"""Sheet nesting, traceable cut blanks and yard handoff for synthetic hull blocks."""

from collections import Counter
from dataclasses import dataclass
import re

from .config import ConfigError, _keys, _mapping
from .geohazard_rural import reject_private_location_data
from .plate_nesting import Rectangle, place_blanks


SCHEMA = "open-construction-equipment/plate-shop/1"
GRAMS_PER_KG = 1000
AREA_SCALE = 1_000_000


@dataclass(frozen=True)
class Sheet:
    lot: str
    heat: str
    length: int
    width: int
    arrival: int | None
    receipt_reason: str | None


@dataclass(frozen=True)
class Blank:
    lot: str
    block: str
    length: int
    width: int
    rotate: bool
    inspection: dict | None


def _object(value: object, fields: str, label: str) -> dict:
    record = _mapping(value, label)
    _keys(record, set(fields.split()), set(), label)
    return record


def _int(value: object, label: str, low: int = 1, high: int = 100_000_000) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{label} requires a whole number from {low} to {high}")
    return value


def _id(value: object, family: str) -> str:
    if type(value) is not str or not re.fullmatch(family + r"[1-9][0-9]{0,3}", value):
        raise ConfigError(f"expected an anonymous {family} identifier")
    return value


def _items(value: object, label: str, low: int, high: int) -> list:
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise ConfigError(f"expected {low} to {high} {label}")
    return value


def _result(value: object) -> str:
    if value not in ("SIMULATED_PASS", "REJECTED"):
        raise ConfigError("expected a simulated plate shop result")
    return value


def _mass(area: int, area_mass: int) -> int:
    grams, remainder = divmod(area * area_mass, AREA_SCALE)
    if remainder:
        raise ConfigError("plate mass must be representable in whole grams")
    return grams


def _read(document: dict, sources: dict, blocks: dict) -> tuple:
    reject_private_location_data(document)
    case = _object(document, "schema synthetic lots sheets blanks equipment", "plate shop case")
    if case["schema"] != SCHEMA or case["synthetic"] is not True:
        raise ConfigError("expected a synthetic plate shop case")
    plate_lots = {key for key, row in sources.items() if row.kind == "PLATE"}
    lots = _mapping(case["lots"], "plate lot properties")
    if lots.keys() != plate_lots:
        raise ConfigError("plate shop must describe every planned plate lot")
    area_mass = {lot: _int(value, "areal mass g/m²") for lot, value in lots.items()}
    sheets, totals = {}, Counter(dict.fromkeys(lots, 0))
    for row in _items(case["sheets"], "stock sheets", 1, 96):
        item = _object(row, "id lot heat length_mm width_mm arrival_min receipt", "steel sheet")
        key, lot, heat = (_id(item[k], f) for k, f in (("id", "S"), ("lot", "L"), ("heat", "H")))
        if key in sheets or lot not in lots:
            raise ConfigError("duplicate sheet or unknown plate lot")
        length, width = (_int(item[n], n, high=50_000) for n in ("length_mm", "width_mm"))
        receipt = item["receipt"]
        reason = "SHEET_RECEIPT_MISSING"
        if receipt is not None:
            evidence = _object(receipt, "sheet lot heat result", "sheet receipt")
            cited = tuple(_id(evidence[k], f) for k, f in (("sheet", "S"), ("lot", "L"), ("heat", "H")))
            outcome = _result(evidence["result"])
            reason = ("SHEET_RECEIPT_MISMATCH" if cited != (key, lot, heat) else
                      "SHEET_RECEIPT_REJECTED" if outcome == "REJECTED" else None)
        arrival = _int(item["arrival_min"], "sheet arrival", 0) if item["arrival_min"] is not None else None
        sheets[key] = Sheet(lot, heat, length, width, arrival, reason)
        gross, rest = divmod(_mass(length * width, area_mass[lot]), GRAMS_PER_KG)
        if rest:
            raise ConfigError("stock sheet mass needs whole-kilogram resolution")
        totals[lot] += gross
        if totals[lot] > sources[lot].kg:
            raise ConfigError(f"proposed sheets exceed the parent plate lot {lot}")
    blanks, cut_totals = {}, Counter()
    for row in _items(case["blanks"], "cut blanks", len(blocks), 192):
        item = _object(row, "id lot block length_mm width_mm rotate inspection", "plate blank")
        key, lot, block = (_id(item[k], f) for k, f in (("id", "P"), ("lot", "L"), ("block", "B")))
        if key in blanks or lot not in lots or block not in blocks or type(item["rotate"]) is not bool:
            raise ConfigError("invalid blank identity, allocation or rotation input")
        length, width = (_int(item[n], n, high=50_000) for n in ("length_mm", "width_mm"))
        inspection = item["inspection"]
        if inspection is not None:
            inspection = _object(inspection, "blank sheet heat block revision length_mm width_mm result", "cut inspection")
            for field, family in (("blank", "P"), ("sheet", "S"), ("heat", "H"), ("block", "B")):
                _id(inspection[field], family)
            for field in ("revision", "length_mm", "width_mm"):
                _int(inspection[field], field)
            _result(inspection["result"])
        blanks[key] = Blank(lot, block, length, width, item["rotate"], inspection)
        cut_totals[block, lot] += _mass(length * width, area_mass[lot])
    target = Counter()
    for block in blocks.values():
        for allocation in block.allocations:
            if allocation.lot in lots:
                target[block.key, allocation.lot] += allocation.kg * GRAMS_PER_KG
    if cut_totals != target:
        raise ConfigError("net cut blank mass must equal each block's plate allocation")
    positive = "cutters maxLength_mm maxWidth_mm maxMass_kg setup_min contourRate_mm_min check_min"
    nonnegative = "edgeTrim_mm gap_mm tolerance_mm"
    equipment = _object(case["equipment"], positive + " " + nonnegative, "plate shop equipment")
    equipment = {**{k: _int(equipment[k], k, high=8 if k == "cutters" else 100_000_000) for k in positive.split()},
                 **{k: _int(equipment[k], k, 0, 50_000) for k in nonnegative.split()}}
    return area_mass, sheets, totals, blanks, equipment


def _review(key: str, blank: Blank, sheet_id: str, sheet: Sheet, revision: int, tolerance: int) -> str | None:
    record = blank.inspection
    if record is None:
        return "CUT_INSPECTION_MISSING"
    if (record["blank"], record["sheet"], record["heat"], record["block"], record["revision"]) != (
            key, sheet_id, sheet.heat, blank.block, revision):
        return "CUT_INSPECTION_IDENTITY_MISMATCH"
    if record["result"] == "REJECTED":
        return "CUT_INSPECTION_REJECTED"
    if abs(record["length_mm"] - blank.length) > tolerance or abs(record["width_mm"] - blank.width) > tolerance:
        return "CUT_DIMENSION_OUTSIDE_INPUT"
    return None


def plan_plates(document: dict, sources: dict, blocks: dict, order: list[str]) -> dict:
    area_mass, sheets, totals, blanks, equip = _read(document, sources, blocks)
    trim, gap = equip["edgeTrim_mm"], equip["gap_mm"]
    free, initial, arrivals, exclusions, gross = {}, {}, {}, {}, {}
    for key, sheet in sorted(sheets.items()):
        parent = sources[sheet.lot]
        gross[key] = _mass(sheet.length * sheet.width, area_mass[sheet.lot]) // GRAMS_PER_KG
        reason = sheet.receipt_reason
        if reason is None and (sheet.arrival is None or parent.arrival is None):
            reason = "PARENT_OR_LOCAL_STOCK_UNRECEIVED"
        if reason is None and (sheet.length > equip["maxLength_mm"] or sheet.width > equip["maxWidth_mm"]
                               or gross[key] > equip["maxMass_kg"] or min(sheet.length, sheet.width) <= 2 * trim):
            reason = "CUTTER_SHEET_ENVELOPE"
        if reason:
            exclusions[key] = reason
            continue
        rect = Rectangle(trim, trim, sheet.length - 2 * trim + gap, sheet.width - 2 * trim + gap)
        free[key] = initial[key] = (rect,)
        arrivals[key] = max(sheet.arrival, parent.arrival)
    pieces = {key: (b.length, b.width, b.rotate) for key, b in blanks.items()}
    by_lot = {lot: tuple(k for k in initial if sheets[k].lot == lot) for lot in area_mass}
    pattern, sheet_plans, kit = {}, {}, {}
    for block in order:
        keys = sorted((key for key, b in blanks.items() if b.block == block),
                      key=lambda key: (-blanks[key].length * blanks[key].width, key))
        demand = [(by_lot[blanks[key].lot], key) for key in keys]
        placements, free, failed = place_blanks(demand, free, pieces, arrivals, set(sheet_plans), gap)
        kit[block] = {"blanks": keys, "sheets": [], "layoutReasons": [], "inspectionReasons": []}
        entry = kit[block]
        if failed:
            lot = blanks[failed].lot
            reason = "NO_ELIGIBLE_SHEET_" + lot if not by_lot[lot] else "RECTANGULAR_LAYOUT_UNRESOLVED_" + failed
            entry["layoutReasons"].append(reason)
            continue
        for placement in placements:
            key, sheet_id = placement["blank"], placement["sheet"]
            blank, sheet = blanks[key], sheets[sheet_id]
            reason = _review(key, blank, sheet_id, sheet, blocks[block].revision, equip["tolerance_mm"])
            if reason:
                entry["inspectionReasons"].append(reason + "_" + key)
            pattern[key] = {**placement, "block": block, "lot": sheet.lot, "heat": sheet.heat,
                            "inspectionReason": reason,
                            "mass_g": _mass(blank.length * blank.width, area_mass[sheet.lot])}
            sheet_plans.setdefault(sheet_id, []).append(key)
        entry["sheets"] = sorted({placement["sheet"] for placement in placements})
    jobs = {}
    for key, parts in sorted(sheet_plans.items()):
        sheet = sheets[key]
        distance = sum(2 * (blanks[p].width + blanks[p].length) for p in parts)
        minutes = (equip["setup_min"] + (distance + equip["contourRate_mm_min"] - 1) // equip["contourRate_mm_min"]
                   + len(parts) * equip["check_min"])
        jobs[key] = {"lot": sheet.lot, "heat": sheet.heat, "length_mm": sheet.length, "width_mm": sheet.width,
                     "stock_kg": gross[key], "cutDistance_mm": distance, "minutes": minutes, "blanks": parts,
                     "earliest_min": arrivals[key],
                     "trim_g": _mass(sheet.length * sheet.width - (sheet.length - 2 * trim) *
                                     (sheet.width - 2 * trim), area_mass[sheet.lot])}
    return {"schema": SCHEMA, "sheets": jobs, "proposedSheets_kg": dict(totals),
            "sheetExclusions": exclusions, "blanks": pattern, "kits": kit, "equipmentInputs": equip,
            "physicalFabricationAllowed": False, "weldAcceptancePerformed": False, "automaticRestart": False}


def finish_plate_report(shop: dict, baseline: dict) -> None:
    events = {row["id"]: row for row in baseline["ledger"]}
    shop["issuedStock_kg"] = 0
    balances = {lot: {"proposedSheets_kg": kg, "opened_kg": 0, "usableBlank_g": 0,
                      "quarantinedBlank_g": 0, "trim_g": 0, "otherResidual_g": 0}
                for lot, kg in shop["proposedSheets_kg"].items()}
    for key, sheet in shop["sheets"].items():
        event = events[key + "/CUT"]
        sheet["state"] = event["state"]
        if "end_min" not in event:
            for part in sheet["blanks"]:
                shop["blanks"][part]["state"] = "NOT_CUT"
            continue
        sheet["finished_min"] = event["end_min"]
        balance = balances[sheet["lot"]]
        balance["opened_kg"] += sheet["stock_kg"]
        usable, quarantined = 0, 0
        for part in sheet["blanks"]:
            row = shop["blanks"][part]
            if row["inspectionReason"]:
                row["state"] = "QUARANTINED"
                quarantined += row["mass_g"]
            else:
                row["state"] = "INSPECTED"
                usable += row["mass_g"]
        balance["usableBlank_g"] += usable
        balance["quarantinedBlank_g"] += quarantined
        balance["trim_g"] += sheet["trim_g"]
        balance["otherResidual_g"] += sheet["stock_kg"] * GRAMS_PER_KG - usable - quarantined - sheet["trim_g"]
    for block, kit in shop["kits"].items():
        job = events[block + "/PLATE"]
        kit["state"] = job["state"]
        kit["heldBy"] = job.get("blockedBy", [])
        if "start_min" in job:
            kit["ready_min"] = job["ready_min"]
            kit["received_min"] = job["start_min"]
    for lot, balance in balances.items():
        balance["unopenedSheet_kg"] = balance["proposedSheets_kg"] - balance["opened_kg"]
        balance["parentUnmapped_kg"] = baseline["materialBalance"][lot]["input_kg"] - balance["proposedSheets_kg"]
        if balance["opened_kg"] != baseline["materialBalance"][lot]["consumedInReplay_kg"]:
            raise ConfigError("cut and yard stock ledgers disagree")
    shop["issuedStock_kg"] = sum(line["opened_kg"] for line in balances.values())
    shop["materialBalance"] = balances

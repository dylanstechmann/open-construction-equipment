# SPDX-License-Identifier: Apache-2.0
"""Synthetic concrete custody from source records to placement review."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import heapq
import re

from .config import ConfigError, _keys, _mapping, _number
from .geohazard_rural import reject_private_location_data

_CM3 = 1_000_000
_ROLES = {"COARSE", "FINE", "BINDER", "WATER"}
_RECEIPTS = {"MATCHED", "MISSING", "REJECTED"}
_TIMES = {"batch_min", "outbound_min", "return_min", "reviewLag_min", "queueLimit_min"}


@dataclass(frozen=True)
class SourceLot:
    role: str
    kg: int
    receipt: str


@dataclass(frozen=True)
class Load:
    key: str
    revision: int
    volume: int
    placed: int
    ingredients: dict[str, int]
    placement_minutes: int
    arrival: str
    placement: str
    review: str


def _integer(value: object, label: str, low: int = 0, high: int = 10**9) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{label} requires whole units from {low} to {high}")
    return value


def _volume(item: dict, key: str, *, positive: bool = False) -> int:
    number = _number(item, key, "concrete volume", 0, 100000, strict_low=positive)
    integral = Fraction(str(number)) * _CM3
    if integral.denominator != 1:
        raise ConfigError(f"{key} must use whole cubic centimetres")
    return int(integral)


def _id(value: object, prefix: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(prefix + r"[1-9][0-9]{0,2}", value):
        raise ConfigError(f"expected anonymous {prefix} identifier followed by a positive integer")
    return value


def _receipt(value: object) -> str:
    if not isinstance(value, str) or value not in _RECEIPTS:
        raise ConfigError("receipt must be MATCHED, MISSING or REJECTED")
    return value


def _read_stock(rows: list) -> dict[str, SourceLot]:
    if not isinstance(rows, list) or not 4 <= len(rows) <= 64:
        raise ConfigError("expected 4 to 64 ingredient lots")
    lots = {}
    for item in rows:
        _keys(_mapping(item, "ingredient lot"), {"id", "role", "mass_kg", "receipt"}, set(), "ingredient lot")
        key = _id(item["id"], "S")
        role = item["role"]
        if key in lots or not isinstance(role, str) or role not in _ROLES:
            raise ConfigError("identifier must be unique and ingredient role must be known")
        lots[key] = SourceLot(role, _integer(item["mass_kg"], "ingredient mass", 1), _receipt(item["receipt"]))
    return lots


def _read_loads(rows: list, stock: dict[str, SourceLot]) -> list[Load]:
    if not isinstance(rows, list) or not 1 <= len(rows) <= 128:
        raise ConfigError("expected 1 to 128 ordered load tickets")
    loads, ids = [], set()
    fields = {"id", "revision", "volume_m3", "plannedPlacement_m3", "withdrawals_kg", "placement_min",
              "arrivalReceipt", "placementReceipt", "qualityReceipt"}
    for raw in rows:
        _keys(_mapping(raw, "load ticket"), fields, set(), "load ticket")
        key = _id(raw["id"], "C")
        if key in ids:
            raise ConfigError("duplicate concrete load ID")
        ids.add(key)
        total = _volume(raw, "volume_m3", positive=True)
        placed = _volume(raw, "plannedPlacement_m3", positive=True)
        if placed > total:
            raise ConfigError("planned placement exceeds load volume")
        weights = _mapping(raw["withdrawals_kg"], "ticket withdrawals")
        if set(weights) - stock.keys() or {stock[lot].role for lot in weights} != _ROLES:
            raise ConfigError("each ticket needs known coarse, fine, binder and water withdrawals")
        ingredients = {lot: _integer(kg, "ticket mass", 1) for lot, kg in sorted(weights.items())}
        loads.append(Load(key, _integer(raw["revision"], "mix revision", 1), total, placed, ingredients,
                          _integer(raw["placement_min"], "placement minutes", 1, 10080),
                          _receipt(raw["arrivalReceipt"]), _receipt(raw["placementReceipt"]),
                          _receipt(raw["qualityReceipt"])))
    return loads


def _read_case(document: dict, project: str) -> tuple[dict, dict, list[Load], dict]:
    reject_private_location_data(document)
    fields = {"synthetic", "revision", "preplacementReceipt", "stock", "loads", "yard"}
    if project == "mansion":
        fields.add("mansionVolume_m3")
    _keys(_mapping(document, "concrete flow"), fields, set(), "concrete flow")
    if document["synthetic"] is not True:
        raise ConfigError("only synthetic concrete comparisons are accepted")
    demand = {"revision": _integer(document["revision"], "current mix revision", 1),
              "preplacement": _receipt(document["preplacementReceipt"])}
    if project == "mansion":
        demand["mansionVolume_cm3"] = _volume(document, "mansionVolume_m3", positive=True)
    stock = _read_stock(document["stock"])
    loads = _read_loads(document["loads"], stock)
    scene = _mapping(document["yard"], "concrete yard")
    _keys(scene, _TIMES | {"batchers", "mixers", "drum_m3", "payloadLimit_kg", "batchVolume_m3"}, set(), "concrete yard")
    yard = {name: _integer(scene[name], name, 0 if name == "queueLimit_min" else 1, 10080) for name in sorted(_TIMES)}
    yard["batchers"] = _integer(scene["batchers"], "batch units", 1, 8)
    yard["mixers"] = _integer(scene["mixers"], "mixers", 1, 8)
    yard["drum_cm3"] = _volume(scene, "drum_m3", positive=True)
    yard["batchVolume_cm3"] = _volume(scene, "batchVolume_m3", positive=True)
    yard["payloadLimit_kg"] = _integer(scene["payloadLimit_kg"], "mixer payload limit", 1)
    return demand, stock, loads, yard


def _schedule(loads: list[Load], yard: dict) -> list[dict]:
    """Book one ordered load on a batch unit, a mixer and the placement server."""
    batchers = [(0, n) for n in range(1, yard["batchers"] + 1)]
    mixers = [(0, n) for n in range(1, yard["mixers"] + 1)]
    pump_free = 0
    result = []
    for load in loads:
        batch_free, bay = heapq.heappop(batchers)
        mixer_free, mixer = heapq.heappop(mixers)
        start = max(batch_free, mixer_free)
        depart = start + yard["batch_min"]
        arrive = depart + yard["outbound_min"]
        placement = max(arrive, pump_free)
        pump_free = placement + load.placement_minutes
        returned = pump_free + yard["return_min"]
        heapq.heappush(batchers, (depart, bay))
        heapq.heappush(mixers, (returned, mixer))
        result.append({
            "id": load.key, "batcher": bay, "mixer": mixer, "start_min": start, "depart_min": depart,
            "arrival_min": arrive, "placementStart_min": placement, "placementDue_min": pump_free,
            "reviewDue_min": pump_free + yard["reviewLag_min"], "return_min": returned,
            "queue_min": placement - arrive, "batchWaitForMixer_min": max(0, mixer_free - batch_free),
            "mixerWaitForBatch_min": max(0, batch_free - mixer_free),
        })
    return result


def _first_hold(loads: list[Load], schedule: list[dict], stock: dict[str, SourceLot], yard: dict, pre: dict,
                blockers: list[str]) -> dict | None:
    initial = [f"PREPLACEMENT_{pre['preplacement']}"] if pre["preplacement"] != "MATCHED" else []
    initial.extend(blockers)
    if initial:
        return {"at_min": 0, "load": None, "stage": "PREPLACEMENT", "reasons": initial}

    def event(load_id: str, time: int, stage: str, reasons: list[str]) -> dict:
        return {"at_min": time, "load": load_id, "stage": stage, "reasons": reasons}

    remaining = {key: lot.kg for key, lot in stock.items()}
    first = None
    for load, slot in zip(loads, schedule):
        start = slot["start_min"]
        if first and first["at_min"] <= start:
            break
        reasons = []
        if load.revision != pre["revision"]:
            reasons.append("MIX_REVISION_MISMATCH")
        if load.volume > yard["batchVolume_cm3"]:
            reasons.append("BATCH_VOLUME_EXCEEDS_INPUT")
        if load.volume > yard["drum_cm3"]:
            reasons.append("MIXER_DRUM_EXCEEDS_INPUT")
        if sum(load.ingredients.values()) > yard["payloadLimit_kg"]:
            reasons.append("MIXER_PAYLOAD_EXCEEDS_INPUT")
        if slot["queue_min"] > yard["queueLimit_min"]:
            reasons.append("FORECAST_QUEUE_EXCEEDS_INPUT")
        for key, amount in load.ingredients.items():
            if stock[key].receipt != "MATCHED":
                reasons.append("INGREDIENT_" + stock[key].receipt + "_" + key)
            elif amount > remaining[key]:
                reasons.append("INGREDIENT_SHORT_" + key)
        if reasons:
            first = event(load.key, start, "BATCH", reasons)
            break
        for key, amount in load.ingredients.items():
            remaining[key] -= amount

        stops = []
        for stage, receipt, due in (
            ("ARRIVAL", load.arrival, slot["arrival_min"]),
            ("PLACEMENT", load.placement, slot["placementDue_min"]),
            ("QUALITY", load.review, slot["reviewDue_min"]),
        ):
            if receipt != "MATCHED":
                stops.append(event(load.key, due, stage, [stage + "_RECEIPT_" + receipt]))
        for candidate in stops:
            if first is None or candidate["at_min"] < first["at_min"]:
                first = candidate
    return first


def _replay(loads: list[Load], stock: dict[str, SourceLot], yard: dict, pre: dict, target: int,
            blockers: list[str]) -> dict:
    schedule = _schedule(loads, yard)
    hold = _first_hold(loads, schedule, stock, yard, pre, blockers)
    horizon = hold["at_min"] if hold else max(max(t["return_min"], t["reviewDue_min"]) for t in schedule)
    volume = {"placed": 0, "returned": 0, "inDoubt": 0, "unstarted": 0}
    spent = dict.fromkeys(stock, 0)
    received, reviewed = 0, 0
    ledger = []
    for load, t in zip(loads, schedule):
        if t["start_min"] >= horizon:
            volume["unstarted"] += load.volume
            continue
        for key, kg in load.ingredients.items():
            spent[key] += kg

        def occurred(event: str) -> bool:
            return t[event] < horizon or (not hold and t[event] == horizon)

        arrival = occurred("arrival_min")
        placed = load.placed if occurred("placementDue_min") else 0
        returned = load.volume - load.placed if occurred("return_min") else 0
        checked = placed if occurred("reviewDue_min") else 0
        volume["placed"] += placed
        volume["returned"] += returned
        volume["inDoubt"] += load.volume - placed - returned
        received += load.volume if arrival else 0
        reviewed += checked
        ledger.append({
            **t, "revision": load.revision, "volume_m3": load.volume / _CM3,
            "withdrawals_kg": dict(load.ingredients), "arrivalRecorded": arrival,
            "placed_m3": placed / _CM3, "returned_m3": returned / _CM3, "reviewed_m3": checked / _CM3,
        })
    if hold is None and reviewed < target:
        hold = {"at_min": horizon, "load": None, "stage": "QUANTITY", "reasons": ["PLACEMENT_QUANTITY_SHORT"]}
    return {
        "state": "HOLD" if hold else "SIMULATED_REVIEWS_COMPLETE", "elapsed_min": horizon, "hold": hold,
        "lastPlacement_min": max((e["placementDue_min"] for e in ledger if e["placed_m3"]), default=None),
        "placedShortfall_m3": (target - volume["placed"]) / _CM3,
        "arrived_m3": received / _CM3, "reviewed_m3": reviewed / _CM3,
        "volumeBalance_m3": {key: cm3 / _CM3 for key, cm3 in volume.items()},
        "stockBalance": {
            key: {"role": lot.role, "receipt": lot.receipt, "planned_kg": lot.kg,
                  "withdrawalReserved_kg": spent[key], "remainingMatched_kg": (lot.kg - spent[key])
                  if lot.receipt == "MATCHED" else 0}
            for key, lot in sorted(stock.items())
        },
        "maximumForecastQueue_min": max(s["queue_min"] for s in schedule),
        "totalForecastBatchWaitForMixer_min": sum(s["batchWaitForMixer_min"] for s in schedule),
        "timeline": ledger,
    }


def concrete_flow(document: dict, project: str, design: dict | None, blockers: list[str]) -> dict:
    if project not in ("bunker", "mansion") or (project == "bunker" and design is None):
        raise ConfigError("concrete flow requires a land project and the canonical bunker volume when applicable")
    pre, stock, loads, yard = _read_case(document, project)
    target = _volume(design, "grossConcrete_m3", positive=True) if project == "bunker" else pre["mansionVolume_cm3"]
    allowance = _volume(design, "theoreticalConcreteWithWaste_m3", positive=True) if project == "bunker" else None
    if sum(load.placed for load in loads) > target:
        raise ConfigError("planned placement exceeds synthetic project volume")
    baseline = _replay(loads, stock, yard, pre, target, blockers)
    alternatives = []
    for key in ("mixers", "batchers"):
        if yard[key] == 8:
            continue
        scenario = _replay(loads, stock, {**yard, key: yard[key] + 1}, pre, target, blockers)
        change = None
        if baseline["hold"] is None and scenario["hold"] is None:
            change = scenario["lastPlacement_min"] - baseline["lastPlacement_min"]
        alternatives.append({"addOne": key, "state": scenario["state"], "lastPlacementChange_min": change,
                             "maximumForecastQueue_min": scenario["maximumForecastQueue_min"]})
    return {
        "schema": "open-construction-equipment/concrete-flow/1",
        "targetPlacement_m3": target / _CM3,
        "theoreticalBunkerAllowanceIncluded_m3": allowance / _CM3 if allowance is not None else None,
        "plannedLoads_m3": sum(load.volume for load in loads) / _CM3, "inputs": yard,
        "baseline": baseline, "extraEquipment": alternatives,
        "automaticRestart": False, "physicalValidationPerformed": False, "mixApproved": False,
        "constructionAuthorized": False, "structuralRelease": False,
    }

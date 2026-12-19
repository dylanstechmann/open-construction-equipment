# SPDX-License-Identifier: Apache-2.0
"""Static longitudinal handling and receipt checks for a synthetic dock berth."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
from itertools import product
import json
import re
from typing import TYPE_CHECKING

from .config import ConfigError, _keys, _mapping, _number
from .geohazard_rural import reject_private_location_data

if TYPE_CHECKING:
    from .shipyard import Block


SCHEMA = "open-construction-equipment/dock-handling/1"
ROLES = ("DOCK_ARRIVAL", "SEATED", "UNLOADED_CLEAR")


def _obj(value: object, fields: set[str], label: str) -> dict:
    result = _mapping(value, label)
    _keys(result, fields, set(), label)
    return result


def _id(value: object, pattern: str, label: str) -> str:
    if type(value) is not str or not re.fullmatch(pattern, value):
        raise ConfigError(f"invalid {label}")
    return value


def _kg(value: object, label: str, low: int = 1) -> int:
    if type(value) is not int or not low <= value <= 10**9:
        raise ConfigError(f"{label} needs whole kg from {low} to 1000000000")
    return value


def _m(value: object, label: str, low: float = -1000, high: float = 1000) -> Fraction:
    return Fraction(str(_number({"m": value}, "m", label, low, high)))


def _series(value: object, label: str, count: tuple[int, int] = (2, 2), *, units: str = "m",
            low: float = -1000) -> tuple:
    if not isinstance(value, list) or not count[0] <= len(value) <= count[1]:
        raise ConfigError(f"invalid number of entries for {label}")
    if units == "kg":
        return tuple(_kg(item, label, int(low)) for item in value)
    return tuple(_m(item, label, low) for item in value)


def _ordered(value: object, label: str, low: float = -1000) -> tuple[Fraction, Fraction]:
    a, b = _series(value, label, low=low)
    if a >= b:
        raise ConfigError(f"{label} requires distinct positions in increasing order")
    return a, b


@dataclass(frozen=True)
class Transport:
    identity: str
    saddles: tuple[Fraction, Fraction]
    limits: tuple[int, int]
    opening: tuple[Fraction, Fraction]


@dataclass(frozen=True)
class Gantry:
    identity: str
    span: Fraction
    window: tuple[Fraction, Fraction]
    below_hook: Fraction
    bridge: int
    bridge_x: Fraction
    trolley: tuple[int, int]
    hoists: tuple[int, int]
    combined: int
    ends: tuple[int, int]
    simultaneous: bool


def block_load_digest(block: Block) -> str:
    manifest = [block.key, block.revision, block.rigging_kg, sorted(
        (line.lot, line.kg, tuple(str(value) for value in line.offset)) for line in block.allocations
    )]
    return hashlib.sha256(json.dumps(manifest, separators=(",", ":")).encode("ascii")).hexdigest()


def _equipment(raw: object) -> tuple[Transport, Gantry]:
    case = _obj(raw, {"transporter", "gantry"}, "handling equipment")
    t = _obj(case["transporter"], {"id", "saddles_m", "saddleLimits_kg", "routeOpening_m"}, "transporter")
    g = _obj(case["gantry"], {"id", "span_m", "trolleyWindow_m", "belowHookOpening_m", "bridgeMass_kg",
                             "bridgeCg_m", "trolleyMasses_kg", "hoistLimits_kg", "combinedLimit_kg",
                             "endLimits_kg", "simultaneous"}, "gantry")
    transport = Transport(_id(t["id"], r"SIM-[A-Z0-9-]{1,28}", "transporter ID"),
                          _ordered(t["saddles_m"], "transporter saddles"),
                          _series(t["saddleLimits_kg"], "saddle limits", units="kg", low=1),
                          _series(t["routeOpening_m"], "route width and height", low=.01))
    span = _m(g["span_m"], "bridge span", .01)
    window = _ordered(g["trolleyWindow_m"], "bridge trolley window", low=0)
    bridge_x = _m(g["bridgeCg_m"], "bridge centroid", 0)
    gantry_id = _id(g["id"], r"SIM-[A-Z0-9-]{1,28}", "gantry ID")
    if window[1] > span or bridge_x > span or type(g["simultaneous"]) is not bool or gantry_id == transport.identity:
        raise ConfigError("invalid gantry positions, simultaneous-use flag or equipment identity")
    gantry = Gantry(gantry_id, span, window, _m(g["belowHookOpening_m"], "below-hook opening", .01),
                    _kg(g["bridgeMass_kg"], "bridge mass"), bridge_x,
                    _series(g["trolleyMasses_kg"], "trolley masses", units="kg", low=0),
                    _series(g["hoistLimits_kg"], "individual hoist limits", units="kg", low=1),
                    _kg(g["combinedLimit_kg"], "simultaneous combined limit"),
                    _series(g["endLimits_kg"], "bridge end limits", units="kg", low=1), g["simultaneous"])
    return transport, gantry


def _receipt(row: object, *, block: Block, role: str, project: str, revision: str, machine: str,
             serials: set[str]) -> dict:
    if row is None:
        return {"serial": None, "reason": role + "_MISSING"}
    record = _obj(row, {"id", "project", "block", "blockRevision", "role", "handlingRevision", "equipment", "result"},
                  "dock receipt")
    serial = _id(record["id"], r"R[1-9][0-9]{0,3}", "receipt ID")
    if serial in serials:
        raise ConfigError("duplicate dock receipt identity")
    serials.add(serial)
    _id(record["block"], r"B[1-9][0-9]{0,2}", "receipt block")
    _kg(record["blockRevision"], "receipt block revision")
    _id(record["handlingRevision"], r"SIM-[A-Z0-9-]{1,28}", "receipt handling revision")
    _id(record["equipment"], r"SIM-[A-Z0-9-]{1,28}", "receipt equipment")
    if (record["role"] not in ROLES or record["result"] not in ("SIMULATED_PASS", "REJECTED")
            or record["project"] not in ("cruise", "yacht")):
        raise ConfigError("invalid dock receipt project, role or result")
    checks = (("project", project), ("block", block.key), ("blockRevision", block.revision), ("role", role),
              ("handlingRevision", revision), ("equipment", machine))
    mismatch = [key for key, expected in checks if record[key] != expected]
    reason = role + "_TICKET_MISMATCH" if mismatch else role + "_REJECTED" if record["result"] == "REJECTED" else None
    return {"serial": serial, "reason": reason, "mismatched": mismatch, "inputRecord": record}


def _split(mass: Fraction, cg: Fraction, points: tuple[Fraction, Fraction]) -> tuple[Fraction, Fraction]:
    left, right = points
    b = mass * (cg - left) / (right - left)
    return mass - b, b


def _demand(cases: list[tuple], limit: int) -> dict:
    peak, mass, cg, position = max(cases, key=lambda row: row[0])
    return {"maximum_kgEquivalent": float(peak), "limit_kgEquivalent": limit, "margin_kgEquivalent": float(limit - peak),
            "exceeded": peak > limit,
            "witness": {"blockMass_kg": mass, "blockCgX_m": float(cg),
                        "trolleyA_m": float(position) if position is not None else None}}


def _saddle_demands(masses: tuple[int, int], cg: tuple[Fraction, Fraction], equipment: Transport) -> dict:
    a, b = [], []
    for kg, x in product(masses, cg):
        left, right = _split(kg, x, equipment.saddles)
        a.append((left, kg, x, None))
        b.append((right, kg, x, None))
    return {"SADDLE_A": _demand(a, equipment.limits[0]), "SADDLE_B": _demand(b, equipment.limits[1])}


def _gantry_demands(masses: tuple[int, int], cg: tuple[Fraction, Fraction], picks: tuple[Fraction, Fraction],
                    path: tuple[Fraction, ...], rigging: tuple[int, int], equipment: Gantry) -> dict:
    names = ("HOIST_A", "HOIST_B", "COMBINED", "BRIDGE_LEFT", "BRIDGE_RIGHT")
    limits = (*equipment.hoists, equipment.combined, *equipment.ends)
    cases = {name: [] for name in names}
    spacing = picks[1] - picks[0]
    for kg, x, u in product(masses, cg, path):
        left, right = _split(kg, x, picks)
        ha, hb = left + rigging[0], right + rigging[1]
        qa, qb = ha + equipment.trolley[0], hb + equipment.trolley[1]
        end_b = (equipment.bridge * equipment.bridge_x + qa * u + qb * (u + spacing)) / equipment.span
        end_a = equipment.bridge + qa + qb - end_b
        for key, value in zip(names, (ha, hb, ha + hb, end_a, end_b), strict=True):
            cases[key].append((value, kg, x, u))
    return {name: _demand(cases[name], limit) for name, limit in zip(names, limits, strict=True)}


def _one(row: dict, block: Block, project: str, revision: str, transport: Transport, gantry: Gantry,
         serials: set[str]) -> dict:
    digest = _id(row["loadDigest"], r"[0-9a-f]{64}", "block load digest")
    load_digest = block_load_digest(block)
    tol = _kg(row["massTolerance_kg"], "mass tolerance", low=0)
    cg_error = _m(row["cgXUncertainty_m"], "centroid uncertainty", 0)
    masses = block.mass_kg - tol, block.mass_kg + tol
    center = block.centroid_m[0]
    cg = center - cg_error, center + cg_error
    rigging_a = _kg(row["riggingA_kg"], "rigging allocation", 0)
    if rigging_a > block.rigging_kg:
        raise ConfigError("hoist A rigging allocation exceeds total planned rigging mass")
    rigging = rigging_a, block.rigging_kg - rigging_a
    picks = _ordered(row["pickPoints_m"], "block pick stations")
    path = _series(row["trolleyAPath_m"], "trolley A path", count=(2, 24))
    width, height = _series(row["transportEnvelope_m"], "transport width and height", low=.01)
    lift_height = _m(row["liftEnvelopeHeight_m"], "lift envelope height", .01)
    receipts = _obj(row["receipts"], set(ROLES), "handling receipts")
    receipts = {role: _receipt(receipts[role], block=block, role=role, project=project, revision=revision,
                               machine=transport.identity if role == "DOCK_ARRIVAL" else gantry.identity,
                               serials=serials) for role in ROLES}
    transfer_issues, lift_issues = [], []
    if digest != load_digest:
        transfer_issues.append("BLOCK_LOAD_IDENTITY_MISMATCH")
    if masses[0] <= 0:
        transfer_issues.append("NONPOSITIVE_BLOCK_MASS_BOUND")
    if width > transport.opening[0]:
        transfer_issues.append("TRANSPORT_WIDTH_EXCEEDS_OPENING")
    if height > transport.opening[1]:
        transfer_issues.append("TRANSPORT_HEIGHT_EXCEEDS_OPENING")
    if not transport.saddles[0] < cg[0] <= cg[1] < transport.saddles[1]:
        transfer_issues.append("BLOCK_CG_OUTSIDE_SADDLES")
    if not picks[0] < cg[0] <= cg[1] < picks[1]:
        lift_issues.append("BLOCK_CG_OUTSIDE_PICKS")
    spacing = picks[1] - picks[0]
    if min(path) < gantry.window[0] or max(path) + spacing > gantry.window[1]:
        lift_issues.append("TROLLEY_TRAVEL_OUTSIDE_WINDOW")
    if lift_height > gantry.below_hook:
        lift_issues.append("BELOW_HOOK_OPENING_EXCEEDED")
    if not gantry.simultaneous:
        lift_issues.append("SIMULTANEOUS_HOISTS_UNAVAILABLE")
    # Do not calculate fictitious load splits with slack support, or apply a
    # stale record's configuration to a different manifest.
    valid_mass = digest == load_digest and masses[0] > 0
    saddle = (_saddle_demands(masses, cg, transport)
              if valid_mass and "BLOCK_CG_OUTSIDE_SADDLES" not in transfer_issues else {})
    bridge = (_gantry_demands(masses, cg, picks, path, rigging, gantry)
              if valid_mass and not {"BLOCK_CG_OUTSIDE_PICKS", "TROLLEY_TRAVEL_OUTSIDE_WINDOW"}.intersection(lift_issues) else {})
    transfer_issues.extend(key + "_LIMIT_EXCEEDED" for key, value in saddle.items() if value["exceeded"])
    lift_issues.extend(key + "_LIMIT_EXCEEDED" for key, value in bridge.items() if value["exceeded"])
    return {
        "loadDigest": load_digest, "caseLoadDigest": digest, "revision": block.revision,
        "massInterval_kg": masses, "cgXInterval_m": tuple(map(float, cg)), "rigging_kg": rigging,
        "transportEnvelope_m": (float(width), float(height)), "liftEnvelopeHeight_m": float(lift_height),
        "pickStationX_m": tuple(map(float, picks)), "trolleyAPath_m": tuple(map(float, path)),
        "transport": saddle, "lift": bridge, "transferReasons": transfer_issues, "liftReasons": lift_issues,
        "receipts": receipts,
    }


def dock_handling(document: dict, blocks: dict[str, Block], *, project: str | None) -> dict:
    """Compare the supplied longitudinal rig, equipment and simulated receipts."""
    reject_private_location_data(document)
    case = _obj(document, {"schema", "synthetic", "project", "revision", "equipment", "blocks"}, "dock handling")
    if case["schema"] != SCHEMA or case["synthetic"] is not True or project not in ("yacht", "cruise"):
        raise ConfigError("expected a synthetic shipyard dock handling case")
    if case["project"] != project:
        raise ConfigError("dock handling case belongs to a different vessel scenario")
    revision = _id(case["revision"], r"SIM-[A-Z0-9-]{1,28}", "handling revision")
    transport, gantry = _equipment(case["equipment"])
    inputs = case["blocks"]
    if not isinstance(inputs, list) or len(inputs) != len(blocks):
        raise ConfigError("dock handling requires a case for every planned block")
    results, serials = {}, set()
    for row in inputs:
        _obj(row, {"id", "loadDigest", "massTolerance_kg", "cgXUncertainty_m", "riggingA_kg", "pickPoints_m",
                   "trolleyAPath_m", "transportEnvelope_m", "liftEnvelopeHeight_m", "receipts"}, "block handling case")
        block_id = _id(row["id"], r"B[1-9][0-9]{0,2}", "handling block")
        if block_id in results or block_id not in blocks:
            raise ConfigError("handling records must name every planned block once")
        results[block_id] = _one(row, blocks[block_id], project, revision, transport, gantry, serials)
    return {
        "schema": SCHEMA, "revision": revision, "project": project, "blocks": results,
        "equipment": {"transporter": transport.identity, "gantry": gantry.identity,
                      "transporterSaddles_m": tuple(map(float, transport.saddles)),
                      "transportOpening_m": tuple(map(float, transport.opening)),
                      "bridgeSpan_m": float(gantry.span), "trolleyWindow_m": tuple(map(float, gantry.window)),
                      "belowHookOpening_m": float(gantry.below_hook), "simultaneousHoists": gantry.simultaneous},
        "singleUnbufferedBerth": True, "physicalValidationPerformed": False, "physicalDispatchAllowed": False,
        "automaticRestart": False, "liftVerified": False,
    }


def custody(ledger: list[dict], handling: dict, order: list[str]) -> dict:
    """Credit seat and release only when reached by the actual scheduled work."""
    events = {row["id"]: row for row in ledger}
    by_block = {}
    berth = None
    prior_released = True
    for block in order:
        transfer, lift = (events[f"{block}/{stage}"] for stage in ("TRANSFER", "HULL"))
        receipts = handling["blocks"][block]["receipts"]
        entered = "end_min" in transfer
        if entered and not prior_released:
            raise ConfigError("dock replay entered the berth before the previous release")
        arrived = entered and transfer["state"] == "REPLAYED" and receipts["DOCK_ARRIVAL"]["reason"] is None
        lift_booked = "end_min" in lift
        if lift_booked and not arrived:
            raise ConfigError("dock replay lifted without a matching arrival")
        seated = lift_booked and receipts["SEATED"]["reason"] is None
        released = seated and lift["state"] == "REPLAYED" and receipts["UNLOADED_CLEAR"]["reason"] is None
        evaluated = dict(zip(ROLES, (entered, lift_booked, seated), strict=True))
        prior_released = released
        if released:
            state = "SEATED_AND_CLEAR"
        elif seated:
            state = "SEATED_RELEASE_UNCONFIRMED"
        elif "end_min" in lift:
            state = "SETDOWN_UNCONFIRMED"
        elif arrived:
            state = "AT_BERTH_WAITING_FOR_LIFT"
        elif "end_min" in transfer:
            state = "DOCK_ARRIVAL_UNCONFIRMED"
        else:
            state = "BERTH_NOT_ENTERED"
        if state not in ("SEATED_AND_CLEAR", "BERTH_NOT_ENTERED"):
            berth = block
        by_block[block] = {
            "state": state, "arrivalConfirmed": arrived, "seatConfirmed": seated, "releaseConfirmed": released,
            "receiptStates": {role: "NOT_REACHED" if not evaluated[role] else
                              "HELD" if receipts[role]["reason"] else "MATCHED" for role in ROLES},
        }
    return {"blocks": by_block, "berthReservedFor": berth,
            "seatedBlocks": sum(v["seatConfirmed"] for v in by_block.values()),
            "releasedBlocks": sum(v["releaseConfirmed"] for v in by_block.values())}

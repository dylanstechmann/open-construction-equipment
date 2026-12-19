# SPDX-License-Identifier: Apache-2.0
"""Synthetic shipyard work packages, material balances and bay allocation."""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
import heapq
import re

from .config import ConfigError, _keys, _mapping, _number
from .dock_handling import custody, dock_handling
from .geohazard_rural import reject_private_location_data
from .plate_shop import finish_plate_report, plan_plates

STAGES = ("PLATE", "PANEL", "SURVEY", "BLOCK", "COAT", "TRANSFER", "HULL", "CLOSE")
LOT_STAGE = {"PLATE": "PLATE", "PROFILE": "PANEL", "OUTFIT": "BLOCK", "COATING": "COAT"}


@dataclass(frozen=True)
class Source:
    kind: str
    kg: int
    arrival: int | None


@dataclass(frozen=True)
class Allocation:
    lot: str
    kg: int
    offset: tuple[Fraction, ...]


@dataclass(frozen=True)
class Block:
    key: str
    revision: int
    allocations: tuple[Allocation, ...]
    rigging_kg: int
    durations: dict[str, int]
    inspection: str | None

    @property
    def mass_kg(self) -> int:
        return sum(a.kg for a in self.allocations)

    @property
    def centroid_m(self) -> tuple[Fraction, ...]:
        total = self.mass_kg
        return tuple(sum(a.kg * a.offset[i] for a in self.allocations) / total for i in range(3))


@dataclass(frozen=True)
class Seam:
    ends: tuple[str, str]
    minutes: int
    inspection: str | None
    tightness: str | None

    @property
    def key(self) -> str:
        return "-".join(self.ends)


@dataclass(frozen=True)
class Job:
    key: str
    stage: str
    scope: str
    needs: tuple[str, ...]
    minutes: int
    start_issues: tuple[str, ...] = ()
    output_issues: tuple[str, ...] = ()
    stock_time: int = 0
    stock: tuple[Allocation, ...] = ()


def _int(n: object, label: str, low: int = 1, high: int = 10**9) -> int:
    if type(n) is not int or not low <= n <= high:
        raise ConfigError(f"{label} requires an integer from {low} to {high}")
    return n


def _identifier(value: object, family: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(family + r"[1-9][0-9]{0,2}", value):
        raise ConfigError(f"expected an anonymous {family} identifier followed by a positive integer")
    return value


def _items(rows: object, low: int, high: int, label: str) -> list:
    if not isinstance(rows, list) or not low <= len(rows) <= high:
        raise ConfigError(f"expected {low} to {high} {label}")
    return rows


def _evidence(row: object, revisions: list[int], label: str) -> str | None:
    if row is None:
        return label + "_MISSING"
    _keys(_mapping(row, "evidence record"), {"revisions", "result"}, set(), "evidence record")
    cited = _items(row["revisions"], len(revisions), len(revisions), "evidence revisions")
    for value in cited:
        _int(value, "evidence revision")
    if row["result"] not in ("SIMULATED_PASS", "REJECTED"):
        raise ConfigError("expected SIMULATED_PASS or REJECTED evidence")
    if cited != revisions:
        return label + "_STALE"
    if row["result"] == "REJECTED":
        return label + "_REJECTED"
    return None


def _read_lots(rows: list) -> dict[str, Source]:
    sources = {}
    for row in _items(rows, 1, 128, "stock lots"):
        _keys(_mapping(row, "stock lot"), {"id", "kind", "mass_kg", "arrival_min"}, set(), "stock lot")
        key = _identifier(row["id"], "L")
        kind = row["kind"]
        if key in sources or type(kind) is not str or kind not in LOT_STAGE:
            raise ConfigError("expected unique stock IDs and known material kinds")
        arrival = _int(row["arrival_min"], "arrival minutes", low=0) if row["arrival_min"] is not None else None
        sources[key] = Source(kind, _int(row["mass_kg"], "lot mass"), arrival)
    return sources


def _read_blocks(rows: list, sources: dict[str, Source]) -> tuple[dict[str, Block], dict[str, int]]:
    totals = dict.fromkeys(sources, 0)
    blocks = {}
    for row in _items(rows, 2, 32, "blocks"):
        fields = {"id", "revision", "allocations", "rigging_kg", "minutes", "panelEvidence"}
        _keys(_mapping(row, "block"), fields, set(), "block")
        key = _identifier(row["id"], "B")
        if key in blocks:
            raise ConfigError("duplicate block ID")
        revision = _int(row["revision"], "block revision")
        allocation_list, seen = [], set()
        for part in _items(row["allocations"], 1, 64, "allocations per block"):
            _keys(_mapping(part, "allocation"), {"lot", "mass_kg", "offset_m"}, set(), "allocation")
            lot = _identifier(part["lot"], "L")
            if lot not in sources:
                raise ConfigError("unknown allocation lot")
            # A lot may supply several parts or blocks. Identical lines indicate a duplicate.
            point = _mapping(part["offset_m"], "offset")
            _keys(point, {"x", "y", "z"}, set(), "offset")
            offset = tuple(Fraction(str(_number(point, axis, "offset", -1e6, 1e6))) for axis in ("x", "y", "z"))
            allocation = Allocation(lot, _int(part["mass_kg"], "allocation mass"), offset)
            if allocation in seen:
                raise ConfigError("duplicate allocation in one block")
            allocation_list.append(allocation)
            seen.add(allocation)
            totals[lot] += allocation.kg
            if totals[lot] > sources[lot].kg:
                raise ConfigError(f"allocations exceed the mass of lot {lot}")
        if not {"PLATE", "PROFILE"} <= {sources[a.lot].kind for a in allocation_list}:
            raise ConfigError("every synthetic block needs plate and profile material")
        minutes = _mapping(row["minutes"], "block minutes")
        _keys(minutes, set(STAGES[:-1]), set(), "block minutes")
        blocks[key] = Block(key, revision, tuple(allocation_list), _int(row["rigging_kg"], "rigging mass"),
                            {stage: _int(minutes[stage], stage + " minutes") for stage in STAGES[:-1]},
                            _evidence(row["panelEvidence"], [revision], "PANEL_EVIDENCE"))
    return blocks, totals


def _read_seams(rows: list, blocks: dict[str, Block]) -> list[Seam]:
    seams = {}
    connected = {key: set() for key in blocks}
    for row in _items(rows, 1, 96, "modeled seams"):
        _keys(_mapping(row, "seam"), {"blocks", "minutes", "jointEvidence", "tightnessEvidence"}, set(), "seam")
        ends = tuple(_identifier(key, "B") for key in _items(row["blocks"], 2, 2, "seam ends"))
        if ends != tuple(sorted(set(ends))) or any(key not in blocks for key in ends) or ends in seams:
            raise ConfigError("each seam must name two distinct known blocks in lexical order, once")
        revisions = [blocks[key].revision for key in ends]
        seams[ends] = Seam(ends, _int(row["minutes"], "closure minutes"),
                           _evidence(row["jointEvidence"], revisions, "JOINT_EVIDENCE"),
                           _evidence(row["tightnessEvidence"], revisions, "TIGHTNESS_EVIDENCE"))
        connected[ends[0]].add(ends[1])
        connected[ends[1]].add(ends[0])
    reached = set()
    todo = [min(blocks)]
    while todo:
        key = todo.pop()
        if key not in reached:
            reached.add(key)
            todo.extend(connected[key] - reached)
    if reached != blocks.keys():
        raise ConfigError("modeled seams must connect all listed blocks")
    return [seams[ends] for ends in sorted(seams)]


def _jobs(blocks: dict[str, Block], order: list[str], seams: list[Seam], sources: dict[str, Source],
          limits: dict, availability: dict[str, list[str]], dock: dict | None,
          plates: dict | None = None) -> tuple[list[Job], dict]:
    margins = {}
    jobs = []
    if plates is not None:
        for key, sheet in plates["sheets"].items():
            jobs.append(Job(key + "/CUT", "CUT", key, (), sheet["minutes"], tuple(availability.get("PLATE", ())),
                            stock_time=sheet["earliest_min"],
                            stock=(Allocation(sheet["lot"], sheet["stock_kg"], (Fraction(0),) * 3),)))
    predecessor = {key: prior for prior, key in zip(order, order[1:])}
    for key, block in sorted(blocks.items()):
        total = block.mass_kg
        margins[key] = {
            "revision": block.revision, "assembled_kg": total, "rigging_kg": block.rigging_kg,
            "outfittedLift_kg": total + block.rigging_kg,
            "transporterMargin_kg": limits["transporter_kg"] - total,
            "gantryMargin_kg": limits["gantry_kg"] - total - block.rigging_kg,
            "centroidOffset_m": dict(zip(("x", "y", "z"), map(float, block.centroid_m), strict=True)),
            "allocatedStock": [{"lot": a.lot, "mass_kg": a.kg, "kind": sources[a.lot].kind} for a in block.allocations],
            "weightVerified": False, "handlingVerified": False,
        }
        issues_after = {"SURVEY": block.inspection}
        transfer_issues, lift_issues = [], []
        if dock is not None:
            case = dock["blocks"][key]
            transfer_issues = list(case["transferReasons"])
            lift_issues = list(case["liftReasons"])
            if case["massInterval_kg"][1] > limits["transporter_kg"]:
                transfer_issues.append("TRANSPORTER_UPPER_MASS_EXCEEDS_INPUT")
            if case["massInterval_kg"][1] + block.rigging_kg > limits["gantry_kg"]:
                lift_issues.append("GANTRY_UPPER_MASS_EXCEEDS_INPUT")
            if lift_issues or availability.get("HULL"):
                transfer_issues.append("BERTH_LIFT_UNAVAILABLE")
            receipts = case["receipts"]
            issues_after["TRANSFER"] = receipts["DOCK_ARRIVAL"]["reason"]
            issues_after["HULL"] = receipts["SEATED"]["reason"] or receipts["UNLOADED_CLEAR"]["reason"]
        prev = None
        for stage in STAGES[:-1]:
            job_id = f"{key}/{stage}"
            deps = [prev] if prev else []
            issues = list(availability.get(stage, []))
            if stage == "TRANSFER":
                if margins[key]["transporterMargin_kg"] < 0:
                    issues.append("TRANSPORTER_MASS_EXCEEDS_INPUT")
                issues.extend(transfer_issues)
                if dock is not None and key in predecessor:
                    deps.append(predecessor[key] + "/HULL")
            if stage == "HULL":
                issues.extend(lift_issues)
                if key in predecessor:
                    deps.append(predecessor[key] + "/HULL")
                if margins[key]["gantryMargin_kg"] < 0:
                    issues.append("GANTRY_MASS_EXCEEDS_INPUT")
            allocation = tuple(a for a in block.allocations if LOT_STAGE[sources[a.lot].kind] == stage)
            if plates is not None and stage == "PLATE":
                allocation = ()
                kit = plates["kits"][key]
                deps.extend(sheet + "/CUT" for sheet in kit["sheets"])
                issues.extend(kit["layoutReasons"])
                issues.extend(kit["inspectionReasons"])
            arrivals = {a.lot: sources[a.lot].arrival for a in allocation}
            issues.extend("STOCK_MISSING_" + k for k, t in sorted(arrivals.items()) if t is None)
            due = max((t for t in arrivals.values() if t is not None), default=0)
            outcomes = (issues_after[stage],) if issues_after.get(stage) else ()
            jobs.append(Job(job_id, stage, key, tuple(deps), block.durations[stage], tuple(issues), outcomes, due, allocation))
            prev = job_id
    for seam in seams:
        outcomes = tuple(v for v in (seam.inspection, seam.tightness) if v)
        jobs.append(Job(seam.key + "/CLOSE", "CLOSE", seam.key, tuple(key + "/HULL" for key in seam.ends),
                        seam.minutes, tuple(availability.get("CLOSE", [])), outcomes))
    return jobs, margins


def _calendar(jobs: list[Job], bays: dict[str, int], sources: dict[str, Source], reserved: dict[str, int]) -> dict:
    free = {stage: [(0, unit) for unit in range(1, count + 1)] for stage, count in bays.items()}
    pending = {j.key: j for j in jobs}
    ledger = {}
    consumed = {key: 0 for key in sources}
    stats = {stage: {"bays": count, "busy_min": 0, "queue_min": 0, "jobsRun": 0} for stage, count in bays.items()}
    while pending:
        feasible = []
        resolved_holds = []
        # Resolve start holds separately so dict iteration cannot change
        # which ready job gets the next resource.
        for job in pending.values():
            if not all(key in ledger for key in job.needs):
                continue
            held_deps = [key for key in job.needs if ledger[key]["state"] != "REPLAYED"]
            if job.start_issues or held_deps:
                resolved_holds.append((job, held_deps))
                continue
            ready = max([job.stock_time] + [ledger[key]["end_min"] for key in job.needs])
            start = max(ready, free[job.stage][0][0])
            feasible.append((start, ready, job.key, job))
        for job, held_deps in resolved_holds:
            ledger[job.key] = {"stage": job.stage, "scope": job.scope, "needs": list(job.needs),
                               "state": "HOLD" if job.start_issues else "UPSTREAM_HOLD",
                               "reasons": list(job.start_issues), "blockedBy": held_deps}
            del pending[job.key]
        if not feasible:
            if not resolved_holds:
                raise ConfigError("shipyard workflow has unresolved job dependencies")
            continue

        start, ready, _, job = min(feasible)
        _, unit = heapq.heappop(free[job.stage])
        end = start + job.minutes
        heapq.heappush(free[job.stage], (end, unit))
        ledger[job.key] = {
            "stage": job.stage, "scope": job.scope, "needs": list(job.needs),
            "state": "HOLD_AFTER_WORK" if job.output_issues else "REPLAYED",
            "reasons": list(job.output_issues), "ready_min": ready, "start_min": start, "end_min": end, "bay": unit,
        }
        del pending[job.key]
        for allocation in job.stock:
            consumed[allocation.lot] += allocation.kg
        stage = stats[job.stage]
        stage["busy_min"] += job.minutes
        stage["queue_min"] += start - ready
        stage["jobsRun"] += 1

    latest = max((event.get("end_min", 0) for event in ledger.values()), default=0)
    complete = all(event["state"] == "REPLAYED" for event in ledger.values())
    return {
        "state": "SIMULATED_BLOCK_SET_COMPLETE" if complete else "HOLD",
        "completion_min": latest if complete else None, "latestWork_min": latest,
        "bays": stats,
        "erectedBlocks": sum(e["stage"] == "HULL" and e["state"] == "REPLAYED" for e in ledger.values()),
        "ledger": [{"id": key, **event} for key, event in sorted(ledger.items(), key=lambda pair: (
            pair[1].get("start_min", latest + 1), pair[0]))],
        "materialBalance": {
            key: {"input_kg": source.kg, "assigned_kg": reserved[key], "consumedInReplay_kg": consumed[key],
                  "reservedUnspent_kg": reserved[key] - consumed[key], "unassigned_kg": source.kg - reserved[key]}
            for key, source in sorted(sources.items())
        },
    }


def planned_steel_lots(document: dict) -> dict[str, tuple[str, int]]:
    if "lots" not in document:
        raise ConfigError("ship steel flow requires the planned stock lots")
    return {key: (source.kind, source.kg) for key, source in _read_lots(document["lots"]).items()
            if source.kind in ("PLATE", "PROFILE")}


def block_plan(document: dict, availability: dict[str, list[str]], *,
               steel_arrivals: dict[str, int | None] | None = None,
               dock_case: dict | None = None, project: str | None = None, plate_case: dict | None = None) -> dict:
    reject_private_location_data(document)
    fields = {"synthetic", "lots", "blocks", "erectionOrder", "seams", "bays", "handling"}
    _keys(_mapping(document, "shipyard block plan"), fields, set(), "shipyard block plan")
    if document["synthetic"] is not True:
        raise ConfigError("only synthetic shipyard block plans are accepted")
    sources = _read_lots(document["lots"])
    if steel_arrivals is not None:
        steel_ids = {key for key, source in sources.items() if source.kind in ("PLATE", "PROFILE")}
        if steel_arrivals.keys() != steel_ids:
            raise ConfigError("steel flow and yard lot identities do not match")
        for key, earliest in steel_arrivals.items():
            local = sources[key].arrival
            arrival = max(local, earliest) if local is not None and earliest is not None else None
            sources[key] = replace(sources[key], arrival=arrival)
    blocks, reserved = _read_blocks(document["blocks"], sources)
    order = [_identifier(key, "B") for key in _items(document["erectionOrder"], len(blocks), len(blocks), "erection IDs")]
    if set(order) != blocks.keys():
        raise ConfigError("erection order must name each block exactly once")
    seams = _read_seams(document["seams"], blocks)
    handling = _mapping(document["handling"], "handling")
    keys = {"transporter_kg", "gantry_kg"}
    _keys(handling, keys, set(), "handling")
    limits = {key: _int(handling[key], key) for key in sorted(keys)}
    bays_in = _mapping(document["bays"], "bays")
    _keys(bays_in, set(STAGES), set(), "bays")
    # A single dock sequencer. Independent bays may serve the other stages.
    bays = {stage: _int(bays_in[stage], stage + " bays", high=1 if stage == "HULL" else 8) for stage in STAGES}
    dock = dock_handling(dock_case, blocks, project=project) if dock_case is not None else None
    plates = None
    if plate_case is not None:
        if steel_arrivals is None:
            raise ConfigError("plate shop requires linked steel arrivals")
        plates = plan_plates(plate_case, sources, blocks, order)
        bays["CUT"] = plates["equipmentInputs"]["cutters"]
        for lot in plates["proposedSheets_kg"]:
            reserved[lot] = sum(sheet["stock_kg"] for sheet in plates["sheets"].values() if sheet["lot"] == lot)
    jobs, margins = _jobs(blocks, order, seams, sources, limits, availability, dock, plates)
    baseline = _calendar(jobs, bays, sources, reserved)
    if plates is not None:
        finish_plate_report(plates, baseline)
    if dock is not None:
        dock["custody"] = custody(baseline["ledger"], dock, order)
    alternatives = []
    for stage in (("CUT",) if plates is not None else ()) + ("PLATE", "PANEL", "BLOCK"):
        if bays[stage] == 8:
            continue
        case = _calendar(jobs, {**bays, stage: bays[stage] + 1}, sources, reserved)
        duration, base = case["completion_min"], baseline["completion_min"]
        alternatives.append({"additionalBay": stage, "completion_min": duration,
                             "change_min": duration - base if duration is not None and base is not None else None,
                             "queue_min": case["bays"][stage]["queue_min"]})
    return {
        "schema": "open-construction-equipment/shipyard-blocks/1", "blocks": margins, "erectionOrder": order,
        "seams": {seam.key: {"blocks": list(seam.ends), "revisions": [blocks[key].revision for key in seam.ends]}
                  for seam in seams},
        "stock": {key: {"kind": source.kind, "arrival_min": source.arrival} for key, source in sorted(sources.items())},
        "handlingInputs": limits, "baseline": baseline, "additionalBays": alternatives,
        **({"dockHandling": dock} if dock is not None else {}),
        **({"plateShop": plates} if plates is not None else {}),
        "automaticRestart": False, "liftVerified": False, "launchAuthorized": False,
        "weldAcceptancePerformed": False, "physicalValidationPerformed": False,
    }

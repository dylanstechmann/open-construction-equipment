# SPDX-License-Identifier: Apache-2.0
"""Replay synthetic excavation handoffs without a machine command interface."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
import re

from .config import ConfigError
from .safety import Reason


SCHEMA = "open-construction-equipment/earthwork-mission/1"
EXCAVATOR = "OCE-EXC-01"
DESTINATIONS = {"potentialBackfill": "SIM-STOCKPILE", "excess": "SIM-RECEIVING"}
# Process completions before new admissions. Receipt and return are separate
# checkpoints at the same time because the plan uses one lumped shuttle interval.
EVENT_TIMES = {
    "loaded": "loaded_s", "destination": "receiptDue_s", "returned": "receiptDue_s", "admit": "start_s",
}
_EVENT_ORDER = {event: index for index, event in enumerate(
    ("loaded", "destination", "returned", "water", "discharge", "support", "admit"))}
_EVIDENCE = {
    "admit": ("BAY_READY", "PARKED_EMPTY"),
    "loaded": ("TOOL_CLEAR", "LOAD_VERIFIED"),
    "destination": ("TIP_COMPLETE", "LOT_ACCEPTED"),
    "returned": ("OUTSIDE_BAY_EMPTY",),
}
_FAULT_EVENTS = {
    "missing": EVENT_TIMES,
    "stale": EVENT_TIMES,
    "wrong-revision": EVENT_TIMES,
    "wrong-hauler": EVENT_TIMES,
    "manual": EVENT_TIMES,
    "protective-stop": EVENT_TIMES,
    "protection-unknown": EVENT_TIMES,
    "replay": ("loaded", "destination"),
    "wrong-lot": ("loaded", "destination"),
    "wrong-volume": ("loaded", "destination"),
    "wrong-destination": ("destination",),
    "bay-occupied": ("admit",),
    "destination-blocked": ("destination",),
    "return-unconfirmed": ("returned",),
}


@dataclass(frozen=True)
class Ticket:
    revision: str
    transfer: int
    excavator: str
    hauler: str
    lot: str
    destination: str
    volume_cm3: int


@dataclass(frozen=True)
class Observation:
    source: str
    at_s: int
    checkpoint: str
    ticket: Ticket
    state: str
    authority: str = "native"
    protection: str = "CLEAR"


def _mission_input(document: dict, energy: dict, count: int, missing: int | None) -> dict:
    expected = {"schema", "case", "revision", "excavatorEnergyCase", "haulerEnergyCase", "faults"}
    if not isinstance(document, dict) or set(document) != expected or document["schema"] != SCHEMA:
        raise ConfigError("invalid earthwork mission document or schema")
    for key in ("case", "revision"):
        if type(document[key]) is not str or not re.fullmatch(r"[A-Z][A-Z0-9-]{0,39}", document[key]):
            raise ConfigError(f"earthwork mission {key} must be an anonymous uppercase identifier")
    excavator, haul = document["excavatorEnergyCase"], document["haulerEnergyCase"]
    if type(haul) is not str or haul not in energy:
        raise ConfigError("unknown earthwork mission hauler energy case")
    if type(excavator) is not str or excavator not in energy[haul]["configurations"]:
        raise ConfigError("unknown earthwork mission excavator energy case")
    rows = document["faults"]
    if not isinstance(rows, list) or len(rows) > 4 * count:
        raise ConfigError("invalid earthwork mission fault list")
    if missing is not None and (type(missing) is not int or not 1 <= missing <= count):
        raise ConfigError("missing receipt must identify a scheduled earthwork mission transfer")
    faults = {(missing, "destination"): "missing"} if missing is not None else {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"transfer", "event", "kind"}:
            raise ConfigError("expected an earthwork mission fault with transfer, event and kind")
        number, event, kind = row["transfer"], row["event"], row["kind"]
        if (type(number) is not int or not 1 <= number <= count
                or type(kind) is not str or kind not in _FAULT_EVENTS
                or type(event) is not str or event not in _FAULT_EVENTS[kind]
                or (kind == "replay" and number == 1)):
            raise ConfigError("invalid earthwork mission fault transfer, event or kind")
        key = (number, event)
        if key in faults:
            raise ConfigError("earthwork mission checkpoint has more than one fault")
        faults[key] = kind
    return faults


def _expected(ticket: Ticket, event: str, now: int) -> tuple[Observation, ...]:
    sources = {
        "admit": (ticket.excavator, ticket.hauler),
        "loaded": (ticket.excavator, ticket.hauler),
        "destination": (ticket.hauler, ticket.destination),
        "returned": (ticket.hauler,),
    }
    return tuple(Observation(source, now, event, ticket, state)
                 for source, state in zip(sources[event], _EVIDENCE[event], strict=True))


def _observed(expected: tuple[Observation, ...], fault: str | None, prior: Ticket | None) -> tuple[Observation | None, ...]:
    if fault is None:
        return expected
    # Identity/custody faults affect the receiving witness. Loss of machine
    # authority or protection affects the first machine at the checkpoint.
    index = 0 if fault in ("manual", "protective-stop", "protection-unknown", "bay-occupied") else -1
    sample = expected[index]
    ticket = sample.ticket
    match fault:
        case "missing":
            sample = None
        case "stale":
            sample = replace(sample, at_s=sample.at_s - 1)
        case "replay":
            assert prior is not None  # Input checking requires a preceding ticket.
            sample = replace(sample, ticket=prior)
        case "wrong-revision":
            sample = replace(sample, ticket=replace(ticket, revision=ticket.revision + "-OTHER"))
        case "wrong-hauler":
            sample = replace(sample, ticket=replace(ticket, hauler="SIM-UNASSIGNED-HAULER"))
        case "wrong-lot":
            sample = replace(sample, ticket=replace(ticket, lot="SIM-OTHER-LOT"))
        case "wrong-volume":
            sample = replace(sample, ticket=replace(ticket, volume_cm3=ticket.volume_cm3 + 1))
        case "wrong-destination":
            sample = replace(sample, ticket=replace(ticket, destination="SIM-OTHER-DESTINATION"))
        case "manual":
            sample = replace(sample, authority="local")
        case "protective-stop":
            sample = replace(sample, protection="STOP")
        case "protection-unknown":
            sample = replace(sample, protection="UNKNOWN")
        case "bay-occupied" | "destination-blocked" | "return-unconfirmed":
            sample = replace(sample, state=fault.upper().replace("-", "_"))
    rows = list(expected)
    rows[index] = sample
    return tuple(rows)


def _reasons(expected: tuple[Observation, ...], observed: tuple[Observation | None, ...]) -> list[str]:
    reasons = []
    for want, got in zip(expected, observed, strict=True):
        if got is None:
            reasons.append("MISSING_OBSERVATION")
            continue
        if got.protection == "STOP":
            reasons.append(Reason.ESTOP.value)
        elif got.protection != "CLEAR":
            reasons.append("PROTECTION_UNCONFIRMED")
        if got.authority != "native":
            reasons.append(Reason.MANUAL_OVERRIDE.value)
        if got.at_s != want.at_s:
            reasons.append("STALE_OBSERVATION")
        if got.source != want.source or got.checkpoint != want.checkpoint:
            reasons.append("OBSERVATION_SOURCE_OR_CHECKPOINT_MISMATCH")
        for field in ("revision", "transfer", "hauler", "excavator", "lot", "destination", "volume_cm3"):
            if getattr(want.ticket, field) != getattr(got.ticket, field):
                reasons.append("TICKET_" + field.upper() + "_MISMATCH")
        if got.state != want.state:
            reasons.append("STATE_" + got.state)
    return list(dict.fromkeys(reasons))


def mission_replay(transfers: list[dict], document: dict, excavator_cases: dict, hauler_profiles: dict,
                   blockers: list[str], *, missing: int | None, native: bool,
                   site_events: Sequence[dict] = ()) -> dict:
    """Check each synthetic handoff, freezing the fleet on its first failed checkpoint."""
    if type(native) is not bool:
        raise ConfigError("earthwork mission machine authority must be explicit")
    if not transfers or any(type(row.get("transfer")) is not int or row["transfer"] != number
                            for number, row in enumerate(transfers, 1)):
        raise ConfigError("earthwork mission needs distinct transfers in scheduled order")
    faults = _mission_input(document, hauler_profiles, len(transfers), missing)
    exc, haul = document["excavatorEnergyCase"], document["haulerEnergyCase"]
    limits = {
        "EXCAVATOR_ENERGY_SHORT": excavator_cases[exc]["firstUnfundedTransfer"],
        "HAULER_ENERGY_SHORT": hauler_profiles[haul]["firstUnfundedTransfer"],
    }
    tickets = {row["transfer"]: Ticket(document["revision"], row["transfer"], EXCAVATOR,
                                      f"OCE-HAUL-01/{row['hauler']}", row["lot"], DESTINATIONS[row["lot"]],
                                      row["volume_cm3"]) for row in transfers}
    checkpoints = [(row[time], _EVENT_ORDER[event], row["transfer"], event)
                   for row in transfers for event, time in EVENT_TIMES.items()]
    checkpoints.extend((row["at_s"], _EVENT_ORDER[row["event"]], None, index)
                       for index, row in enumerate(site_events))
    checkpoints.sort()
    trace, admitted, credited, returned = [], set(), set(), set()
    busy = {}
    bay = None
    initial = blockers + ([] if native else ["NATIVE_MACHINE_AUTHORITY_UNAVAILABLE"])
    hold = {"at_s": 0, "transfer": None, "event": "preflight", "reasons": initial} if initial else None

    if not initial:
        for now, _, number, event in checkpoints:
            if number is None:
                observation = site_events[event]
                trace.append({**observation, "accepted": not observation["reasons"], "transfer": None})
                if observation["reasons"]:
                    hold = {**observation, "transfer": None}
                    break
                continue
            ticket = tickets[number]
            expected = _expected(ticket, event, now)
            observed = _observed(expected, faults.get((number, event)), tickets.get(number - 1))
            reasons = _reasons(expected, observed)
            if event == "admit":
                reasons.extend(reason for reason, limit in limits.items() if limit is not None and number >= limit)
                if bay is not None or ticket.hauler in busy:
                    reasons.append("RESOURCE_ALREADY_RESERVED")
            elif (busy.get(ticket.hauler) != number or (event == "loaded" and bay != number)
                  or (event == "destination" and bay == number) or (event == "returned" and number not in credited)):
                reasons.append("CUSTODY_SEQUENCE_MISMATCH")

            entry = {"at_s": now, "event": event, "transfer": number, "hauler": ticket.hauler,
                     "witnesses": [row.source for row in expected], "accepted": not reasons}
            trace.append(entry)
            if reasons:
                hold = {"at_s": now, "transfer": number, "event": event, "reasons": reasons,
                        "expected": [asdict(row) for row in expected],
                        "observed": [asdict(row) if row is not None else None for row in observed]}
                break

            match event:
                case "admit":
                    admitted.add(number)
                    bay = number
                    busy[ticket.hauler] = number
                case "loaded":
                    bay = None
                case "destination":
                    credited.add(number)
                case "returned":
                    returned.add(number)
                    del busy[ticket.hauler]

    balances = {lot: Counter(confirmed=0, inDoubt=0, unassigned=0) for lot in DESTINATIONS}
    for number, ticket in tickets.items():
        status = "confirmed" if number in credited else "inDoubt" if number in admitted else "unassigned"
        balances[ticket.lot][status] += ticket.volume_cm3
    totals = sum(balances.values(), Counter())
    return {
        "schema": SCHEMA, "case": document["case"], "revision": document["revision"],
        "state": "BLOCKED_BEFORE_REPLAY" if initial else "HELD" if hold else "SIMULATED_MISSION_COMPLETE",
        "energyCases": {"excavator": exc, "hauler": haul},
        "elapsed_s": hold["at_s"] if hold else trace[-1]["at_s"],
        "startedTrips": len(admitted), "confirmedTrips": len(credited), "returnedTrips": len(returned),
        "balance_cm3": {key: totals[key] for key in ("confirmed", "inDoubt", "unassigned")},
        "balanceByLot_cm3": {key: dict(value) for key, value in balances.items()},
        "reservationAtHold": {"loadingBay": bay, "haulers": busy},
        "hold": hold, "tickets": [asdict(ticket) for ticket in tickets.values()], "trace": trace,
        "automaticRestart": False, "humanoidTakeover": False, "physicalDispatchAllowed": False,
    }

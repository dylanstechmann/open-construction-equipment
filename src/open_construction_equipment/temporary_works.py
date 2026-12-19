# SPDX-License-Identifier: Apache-2.0
"""Synthetic support observations and exact sump accounting for staged digs."""

from dataclasses import dataclass

from .config import ConfigError, _keys, _mapping
from .geohazard_rural import reject_private_location_data


SCHEMA = "open-construction-equipment/temporary-works/1"


@dataclass(frozen=True)
class Stage:
    name: str
    depth_mm: int
    setup_s: int
    inflow_ml_s: int
    reasons: tuple[str, ...]
    discharge_reasons: tuple[str, ...]
    outage: dict | None


@dataclass(frozen=True)
class Setup:
    revision: str
    initial_ml: int
    limit_ml: int
    outlet_ml_s: int
    duty: dict
    standby: dict
    stages: tuple[Stage, ...]


def _record(value: object, fields: str, label: str) -> dict:
    item = _mapping(value, label)
    _keys(item, set(fields.split()), set(), label)
    return item


def _int(value: object, label: str, low: int = 0, high: int = 100_000_000) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{label} requires an integer from {low} to {high}")
    return value


def _tag(value: object, label: str) -> str:
    if type(value) is not str or not value.startswith("SIM-") or not 5 <= len(value) <= 40 or any(
            ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-" for ch in value):
        raise ConfigError(f"expected an anonymous SIM identifier for {label}")
    return value


def _pump(document: object, label: str) -> dict:
    item = _record(document, "flow_ml_s source", label)
    return {"flow_ml_s": _int(item["flow_ml_s"], label, 1), "source": _tag(item["source"], label)}


def _observation(value: object, stage: str, revision: str, depth: int, kind: str) -> list[str]:
    if value is None:
        return [kind + "_RECORD_MISSING"]
    identity = "stage revision depth_mm result"
    extra = " clearance_mm uncertainty_mm minimum_mm" if kind == "GROUNDWATER" else ""
    item = _record(value, identity + extra, kind)
    cited = (_tag(item["stage"], kind), _tag(item["revision"], kind), _int(item["depth_mm"], kind, 1))
    if item["result"] not in ("SIMULATED_PASS", "REJECTED"):
        raise ConfigError(f"invalid {kind} observation result")
    if kind == "GROUNDWATER":
        clearance = _int(item["clearance_mm"], "clearance", -100_000)
        uncertainty = _int(item["uncertainty_mm"], "uncertainty")
        minimum = _int(item["minimum_mm"], "minimum clearance")
    if cited != (stage, revision, depth):
        return [kind + "_RECORD_MISMATCH"]
    if item["result"] == "REJECTED":
        return [kind + "_RECORD_REJECTED"]
    if kind == "GROUNDWATER" and clearance - uncertainty < minimum:
        return ["GROUNDWATER_CLEARANCE_UNCONFIRMED"]
    return []


def read_case(document: dict, target_mm: int) -> Setup:
    reject_private_location_data(document)
    case = _record(document, "schema synthetic revision sump duty standby stages", "temporary works")
    if case["schema"] != SCHEMA or case["synthetic"] is not True:
        raise ConfigError("expected synthetic temporary works input")
    revision = _tag(case["revision"], "revision")
    sump = _record(case["sump"], "initial_ml holdLimit_ml outletLimit_ml_s", "sump")
    limit = _int(sump["holdLimit_ml"], "hold limit", 1)
    initial = _int(sump["initial_ml"], "initial water", 0, limit)
    if not isinstance(case["stages"], list) or not 2 <= len(case["stages"]) <= 12:
        raise ConfigError("expected two to twelve excavation stages")
    stages, names, previous = [], set(), 0
    for entry in case["stages"]:
        row = _record(entry, "id depth_mm setup_s inflow_ml_s support groundwater discharge outage", "excavation stage")
        name = _tag(row["id"], "stage")
        if name in names:
            raise ConfigError("duplicate excavation stage")
        names.add(name)
        depth = _int(row["depth_mm"], "stage depth", previous + 1, target_mm)
        previous = depth
        reasons = [reason for kind in ("support", "groundwater")
                   for reason in _observation(row[kind], name, revision, depth, kind.upper())]
        discharge = _observation(row["discharge"], name, revision, depth, "DISCHARGE")
        raw = row["outage"]
        outage = None
        if raw is not None:
            entry = _record(raw, "kind after_s standbyDelay_s", "pump outage")
            if entry["kind"] not in ("duty-pump", "duty-power"):
                raise ConfigError("expected a duty-pump or duty-power outage")
            outage = {"kind": entry["kind"], "after_s": _int(entry["after_s"], "outage time", 0, 86400),
                      "standbyDelay_s": _int(entry["standbyDelay_s"], "standby delay", 0, 86400)}
        stages.append(Stage(name, depth, _int(row["setup_s"], "setup duration", 1, 86400),
                            _int(row["inflow_ml_s"], "inflow"), tuple(reasons), tuple(discharge), outage))
    if previous != target_mm:
        raise ConfigError("temporary works stages must end at the planned cut depth")
    if sum(stage.outage is not None for stage in stages) > 1:
        raise ConfigError("the temporary works case models one persistent outage")
    return Setup(revision, initial, limit, _int(sump["outletLimit_ml_s"], "outlet capacity", 1),
                 _pump(case["duty"], "duty pump"),
                 _pump(case["standby"], "standby pump"), tuple(stages))


def stage_windows(transfers: list[dict], setup: Setup) -> list[dict]:
    """Build one continuous time window per stage, including its setup and haul drain."""
    rows, start = [], 0
    for stage in setup.stages:
        trips = [row for row in transfers if row["stage"] == stage.name]
        end = max(row["receiptDue_s"] for row in trips)
        rows.append({"stage": stage.name, "depth_mm": stage.depth_mm, "setupStart_s": start,
                     "digStart_s": trips[0]["start_s"], "end_s": end, "firstTransfer": trips[0]["transfer"],
                     "lastTransfer": trips[-1]["transfer"], "looseVolume_cm3": sum(row["volume_cm3"] for row in trips)})
        start = end
    return rows


def _segments(setup: Setup, stage: Stage, window: dict, prior_outage: tuple[int, int, bool] | None,
              cutoff: int) -> tuple[list[tuple], tuple[int, int, bool] | None]:
    start = window["setupStart_s"]
    end = min(window["end_s"], cutoff)
    outage = prior_outage
    if outage is None and (raw := stage.outage):
        loss = start + raw["after_s"]
        if loss < window["end_s"] and loss <= cutoff:
            available = raw["kind"] == "duty-pump" or setup.duty["source"] != setup.standby["source"]
            outage = loss, loss + raw["standbyDelay_s"], available
    duty = min(setup.duty["flow_ml_s"], setup.outlet_ml_s)
    standby = min(setup.standby["flow_ml_s"], setup.outlet_ml_s)
    if outage is None:
        return [(start, end, "duty", duty)], None
    loss, response, available = outage
    duty_end = min(end, max(start, loss))
    backup_start = min(end, max(duty_end, response)) if available else end
    backup_state = "standby" if available else "shared-power-loss"
    return [(start, duty_end, "duty", duty), (duty_end, backup_start, "outage" if available else backup_state, 0),
            (backup_start, end, backup_state, standby if available else 0)], outage


def water_ledger(setup: Setup, windows: list[dict], cutoff: int) -> dict:
    """Close the sump volume balance and report the first whole-second threshold hit."""
    volume, peak, incoming, discharged = setup.initial_ml, setup.initial_ml, 0, 0
    trace, outage, threshold = [], None, None
    for stage, window in zip(setup.stages, windows, strict=True):
        start = window["setupStart_s"]
        if cutoff < start:
            break
        if volume >= setup.limit_ml and threshold is None:
            threshold = {"at_s": start, "stage": stage.name, "state": "initial", "volume_ml": volume}
        segments, outage = _segments(setup, stage, window, outage, cutoff)
        for begin, end, state, flow in segments:
            if begin == end:
                continue
            elapsed, inflow = end - begin, stage.inflow_ml_s
            net = inflow - flow
            before = volume
            incoming += inflow * elapsed
            volume = max(0, volume + net * elapsed)
            out = before + inflow * elapsed - volume
            discharged += out
            peak = max(peak, volume)
            if threshold is None and net > 0 and volume >= setup.limit_ml:
                seconds = (setup.limit_ml - before + net - 1) // net
                threshold = {"at_s": begin + seconds, "stage": stage.name, "state": state,
                             "volume_ml": before + net * seconds}
            trace.append({"stage": stage.name, "from_s": begin, "to_s": end, "pump": state,
                          "inflow_ml_s": inflow, "availableFlow_ml_s": flow, "discharged_ml": out,
                          "startVolume_ml": before, "endVolume_ml": volume})
    return {"initial_ml": setup.initial_ml, "inflow_ml": incoming, "discharged_ml": discharged,
            "stored_ml": volume, "peak_ml": peak, "holdLimit_ml": setup.limit_ml, "outletLimit_ml_s": setup.outlet_ml_s,
            "trace": trace, "threshold": threshold}


def checkpoints(setup: Setup, windows: list[dict]) -> list[dict]:
    events = [{"event": "support", "at_s": window["digStart_s"], "stage": stage.name,
               "reasons": list(stage.reasons)} for stage, window in zip(setup.stages, windows, strict=True)]
    events.extend({"event": "discharge", "at_s": window["setupStart_s"], "stage": stage.name,
                   "reasons": list(stage.discharge_reasons)}
                  for stage, window in zip(setup.stages, windows, strict=True) if stage.discharge_reasons)
    if threshold := water_ledger(setup, windows, windows[-1]["end_s"])["threshold"]:
        reasons = ["SUMP_LIMIT_REACHED"]
        if threshold["state"] == "shared-power-loss":
            reasons.append("DUTY_AND_STANDBY_SHARED_POWER_LOSS")
        events.append({"event": "water", "at_s": threshold["at_s"], "stage": threshold["stage"], "reasons": reasons})
    return events


def temporary_report(setup: Setup, windows: list[dict], run: dict, transfers: list[dict],
                     pass_s: int, bucket_cm3: int) -> dict:
    cutoff = run["elapsed_s"]
    started = {row["transfer"] for row in run["trace"] if row["event"] == "admit" and row["accepted"]}
    returned = {row["transfer"] for row in run["trace"] if row["event"] == "returned" and row["accepted"]}
    supported = {row["stage"] for row in run["trace"] if row["event"] == "support" and row["accepted"]}
    for row in windows:
        trips = [t for t in transfers if t["stage"] == row["stage"]]
        row["completedPassVolume_cm3"] = sum(min(t["volume_cm3"], (cutoff - t["start_s"]) // pass_s * bucket_cm3)
                                             for t in trips if t["transfer"] in started)
        row["state"] = ("SIMULATED_TRANSFERS_COMPLETE" if all(t["transfer"] in returned for t in trips)
                        else "STARTED" if any(t["transfer"] in started for t in trips)
                        else "SUPPORT_CHECK_RECORDED" if row["stage"] in supported else "AWAITING_SUPPORT")
    return {"schema": SCHEMA, "revision": setup.revision, "stages": windows,
            "pumps": {"duty": setup.duty, "standby": setup.standby,
                      "independentPowerInCase": setup.duty["source"] != setup.standby["source"]},
            "water": water_ledger(setup, windows, cutoff),
            "completedPassVolume_cm3": sum(row["completedPassVolume_cm3"] for row in windows),
            "hold": run["hold"], "supportDesignVerified": False, "physicalExcavationAllowed": False,
            "automaticRestart": False}

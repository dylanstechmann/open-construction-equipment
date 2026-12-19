# SPDX-License-Identifier: Apache-2.0
"""Cash comparison for equivalent completed, synthetic staged earthwork runs."""

from fractions import Fraction
import math

from .config import ConfigError, _keys, _mapping
from .geohazard_rural import reject_private_location_data


SCHEMA = "open-construction-equipment/earthwork-costs/1"
ASSETS = ("excavator", "hauler", "temporaryWorks")
STAFF = ("fleetSupervisor", "excavationInspector", "waterMonitor")


def _record(value: object, fields: str, label: str) -> dict:
    row = _mapping(value, label)
    _keys(row, set(fields.split()), set(), label)
    return row


def _int(n: object, label: str, low: int = 0, high: int = 10**9) -> int:
    if type(n) is not int or not low <= n <= high:
        raise ConfigError(f"{label} expects an integer from {low} to {high}")
    return n


def read_cost_case(document: dict, revision: str, energy_cases: dict) -> dict:
    reject_private_location_data(document)
    case = _record(document, "schema synthetic missionRevision energyCases haulerCounts latestReturn_s assets "
                   "staff_cents_h electricity_cents_kWh pumpInput_W", "earthwork cost case")
    if case["schema"] != SCHEMA or case["synthetic"] is not True:
        raise ConfigError("expected synthetic earthwork cost input")
    if case["missionRevision"] != revision or case["energyCases"] != energy_cases:
        raise ConfigError("earthwork cost input must match the mission revision and both energy cases")
    counts = case["haulerCounts"]
    if not isinstance(counts, list) or not 1 <= len(counts) <= 12:
        raise ConfigError("expected one to twelve fleet sizes")
    counts = sorted(_int(n, "fleet size", 1, 100) for n in counts)
    if len(counts) != len(set(counts)):
        raise ConfigError("duplicate earthwork cost fleet size")
    latest = case["latestReturn_s"]
    if latest is not None:
        _int(latest, "latest return", 1)
    assets = _record(case["assets"], " ".join(ASSETS), "fleet costs")
    for key in ASSETS:
        rate = _record(assets[key], "purchase_cents ownedDispatch_cents ownWear_cents_h "
                       "ownedReserveLimit_s rental_cents_h rentalBlock_s rentalDispatch_cents", key)
        for field, amount in rate.items():
            _int(amount, key + " " + field, 1 if field in ("ownedReserveLimit_s", "rentalBlock_s") else 0)
    staff = _record(case["staff_cents_h"], " ".join(STAFF), "staff cost rates")
    for role, amount in staff.items():
        _int(amount, role + " rate", 1)
    pumps = _record(case["pumpInput_W"], "duty standby", "assumed pump input")
    for key, value in pumps.items():
        _int(value, key + " watts", 1)
    _int(case["electricity_cents_kWh"], "electricity price")
    return {**case, "haulerCounts": counts}


def _work_seconds(run: dict, haulers: int) -> tuple[int, list[int], list[int]]:
    admitted, loaded = {}, {}
    dig_s = 0
    shuttles, assigned = [0] * haulers, [0] * haulers
    for row in run["trace"]:
        if not row["accepted"] or row["event"] not in ("admit", "loaded", "returned"):
            continue
        transfer, now = row["transfer"], row["at_s"]
        if row["event"] == "admit":
            admitted[transfer] = now
        elif row["event"] == "loaded":
            dig_s += now - admitted[transfer]
            loaded[transfer] = now
        else:
            unit = int(row["hauler"].split("/")[1]) - 1
            shuttles[unit] += now - loaded[transfer]
            assigned[unit] += now - admitted[transfer]
    return dig_s, shuttles, assigned


def _asset_lines(rate: dict, active: int, count: int, elapsed: int) -> dict:
    block = rate["rentalBlock_s"]
    billed = ((elapsed + block - 1) // block) * block
    capital = count * rate["purchase_cents"]
    own_per_run = count * rate["ownedDispatch_cents"] + math.ceil(Fraction(active * rate["ownWear_cents_h"], 3600))
    rental_per_run = count * (rate["rentalDispatch_cents"] +
                              math.ceil(Fraction(billed * rate["rental_cents_h"], 3600)))
    max_runs = rate["ownedReserveLimit_s"] // elapsed
    advantage = rental_per_run - own_per_run
    threshold = max(1, (capital + advantage - 1) // advantage) if advantage > 0 else (
        1 if capital == 0 and advantage == 0 else None)
    return {"units": count, "active_s": active, "onsite_s": elapsed * count,
            "rentalBill_s_perUnit": billed, "capital_cents": capital,
            "ownedPerRun_cents": own_per_run, "rentalPerRun_cents": rental_per_run, "maxOwnedRuns": max_runs,
            "firstOwnedAtMostRental_runs": threshold if threshold is not None and threshold <= max_runs else None}


def cost_basis(case: dict, haulers: int, run: dict, works: dict, allowances: tuple[float, float],
               storage_efficiencies: tuple[float, float]) -> dict:
    trips, elapsed = len(run["tickets"]), run["elapsed_s"]
    reasons = []
    if (run["state"] != "SIMULATED_MISSION_COMPLETE" or run["hold"] is not None
            or run["startedTrips"] != trips or run["confirmedTrips"] != trips or run["returnedTrips"] != trips
            or run["balance_cm3"]["inDoubt"] or run["balance_cm3"]["unassigned"]
            or run["reservationAtHold"]["loadingBay"] is not None or run["reservationAtHold"]["haulers"]
            or any(row["state"] != "SIMULATED_TRANSFERS_COMPLETE" for row in works["stages"])
            or works["water"]["threshold"] is not None):
        reasons.append("STAGED_MISSION_INCOMPLETE")
        if run["hold"]:
            reasons.extend(run["hold"]["reasons"])
    if not reasons and case["latestReturn_s"] is not None and elapsed > case["latestReturn_s"]:
        reasons.append("MISSES_LATEST_RETURN")
    result = {"haulers": haulers, "elapsed_s": elapsed, "returnedTrips": run["returnedTrips"],
              "scheduledTrips": trips, "confirmedVolume_cm3": run["balance_cm3"]["confirmed"], "reasons": reasons}
    if reasons:
        return {**result, "eligible": False, "costTerms": None}

    dig, shuttles, assigned = _work_seconds(run, haulers)
    charge, discharge = (Fraction(str(value)) for value in storage_efficiencies)
    mobile = sum(Fraction(str(kwh)) for kwh in allowances) / (charge * discharge)
    pump_wh = {role: Fraction(0) for role in ("duty", "standby")}
    for interval in works["water"]["trace"]:
        role, flow = interval["pump"], interval["availableFlow_ml_s"]
        if role in pump_wh and flow:
            pump_wh[role] += Fraction(interval["discharged_ml"] * case["pumpInput_W"][role], flow * 3600)
    pump = sum(pump_wh.values()) / 1000
    staffing = {key: math.ceil(Fraction(value * elapsed, 3600)) for key, value in case["staff_cents_h"].items()}
    terms = {
        "assets": {key: _asset_lines(case["assets"][key], active, count, elapsed)
                   for key, active, count in (("excavator", dig, 1), ("hauler", sum(shuttles), haulers),
                                              ("temporaryWorks", elapsed, 1))},
        "staff_cents": staffing,
        "electricity_cents": math.ceil((mobile + pump) * case["electricity_cents_kWh"]),
        "mobileRecharge_kWh": float(mobile), "pump_kWh": float(pump),
        "haulerShuttle_s_byUnit": shuttles, "haulerAssigned_s_byUnit": assigned,
    }
    return {**result, "eligible": True, "costTerms": terms}


def price_runs(basis: dict, repeats: int) -> dict:
    terms = basis["costTerms"]
    if terms is None:
        return {**basis, "bestCampaign_cents": None}
    selected = {}
    for key, line in terms["assets"].items():
        rental = repeats * line["rentalPerRun_cents"]
        owned = line["capital_cents"] + repeats * line["ownedPerRun_cents"] if repeats <= line["maxOwnedRuns"] else None
        mode = "OWN" if owned is not None and owned < rental else "RENT"
        selected[key] = {"mode": mode, "rental_cents": rental, "owned_cents": owned,
                         "selected_cents": owned if mode == "OWN" else rental}
    common = sum(terms["staff_cents"].values()) + terms["electricity_cents"]
    campaign = sum(row["selected_cents"] for row in selected.values()) + common * repeats
    return {**basis, "bestCampaign_cents": campaign, "avgPerCompletedRun_usd": campaign / repeats / 100,
            "allRentalCampaign_cents": sum(row["rental_cents"] for row in selected.values()) + common * repeats,
            "selectedAssets": selected}


def cost_report(case: dict, bases: list[dict], repeats: int) -> dict:
    rows = [price_runs(row, repeats) for row in bases]
    winner = min((row["bestCampaign_cents"] for row in rows if row["eligible"]), default=None)
    return {"schema": SCHEMA, "repeats": repeats, "latestReturn_s": case["latestReturn_s"], "candidates": rows,
            "lowestCostHaulers": [row["haulers"] for row in rows if row["eligible"] and row["bestCampaign_cents"] == winner],
            "lowestCampaign_cents": winner, "projectCost_usd": None, "automationSavings_usd": None,
            "procurementAuthorized": False, "physicalValidationPerformed": False}

# SPDX-License-Identifier: Apache-2.0
"""Offline BF-002 / BF-003 sizing and receipt simulation. No field control.

The replay sizes a hypothetical loading cell independently of the blocked WBS.
Published dimensions are scale references, never an assignment of real machines.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import heapq
import math

from .config import ConfigError, _number
from .earthwork_costs import cost_basis, cost_report, read_cost_case
from .earthwork_mission import mission_replay
from .excavator import energy_study, range_study, reference_ranges, storage_window
from .excavator_load import loaded_arm, pass_loads
from .powertrain import LfpBatterySystem
from .temporary_works import checkpoints, read_case, stage_windows, temporary_report

# Integer cm³ keep lot tails exact. Never round a payload-limited load upwards.
_CM3 = 1_000_000
_MAX_LOADS = 4096
SKIP_M3 = {"levelled": 0.650, "heaped": 0.800}
LOOSE_DENSITIES = {"Damp loam": 1400, "Wet well-graded gravel": 2090}
DEFAULT_DENSITY = LOOSE_DENSITIES["Damp loam"]
_BUCKET_CM3 = 280_000
_DUMPER_KG = 1500
_DUMPER_KWH = 14
_SOURCES = {
    "ZX85-6EB": "https://www.hitachicm.com/content/dam/hitachicm/eu/en/docs/DATA_SHEET_ZX85-6EB.pdf",
    "EC230-264": "https://www.volvoce.com/-/media/volvoce/global/products/electric-machines/electric-excavators/"
                 "brochures/ec230-electric/product_guide_ec230_electric_stagev_en_21_20061489_b.pdf",
    "DW15e": "https://www.wackerneuson.com/cemea/products/dumpers/wheel-dumpers/dw15e/technical-data/tab",
    "DW15e-H1": "https://www.wackerneuson.com/cemea/products/dumpers/wheel-dumpers/dw15e/dimensions/tab",
    "ZX85-6EB-PLUS": "https://www.hitachicm.com/eu/en/machinery/excavators/medium-excavators/product.zx85-6eb/",
    "FHWA": "https://highways.fhwa.dot.gov/federal-lands/pddm/dpg/earthwork-design",
}


@dataclass(frozen=True)
class _Load:
    lot: str
    volume: int
    stage: str | None = None

    @property
    def passes(self) -> int:
        return (self.volume + _BUCKET_CM3 - 1) // _BUCKET_CM3


def _cm3(value: float) -> int:
    amount = Decimal(str(value)) * _CM3
    if amount < 0 or amount != amount.to_integral_value():
        raise ConfigError("expected nonnegative spoil quantities at cubic-centimetre resolution")
    return int(amount)


def _loads(quantities: dict, density: float, skip: str,
           depth_steps: tuple[tuple[str, int], ...] = ()) -> tuple[list[_Load], dict]:
    total = _cm3(quantities["looseSpoil_m3"])
    excess = _cm3(quantities["excessLoose_m3"])
    if not total or excess > total:
        raise ConfigError("inconsistent loose spoil and excess volumes")
    body = _cm3(SKIP_M3[skip])
    limit = Decimal(_DUMPER_KG * _CM3)
    body_mass = Decimal(str(density)) * body
    capacity = body if body_mass <= limit else int(limit // Decimal(str(density)))
    lots = {"potentialBackfill": total - excess, "excess": excess}
    if not capacity:
        raise ConfigError(f"earthworks comparison exceeds {_MAX_LOADS} transfers")
    stages = depth_steps or ((None, 1),)
    final_depth = stages[-1][1]
    previous, accounts = 0, []
    for stage, depth in stages:
        portions = {lot: volume * depth // final_depth - volume * previous // final_depth
                    for lot, volume in lots.items()}
        if not any(portions.values()):
            raise ConfigError("excavation stage has no loose spoil at the model resolution")
        accounts.extend((stage, lot, amount) for lot, amount in portions.items())
        previous = depth
    if sum((v + capacity - 1) // capacity for _, _, v in accounts) > _MAX_LOADS:
        raise ConfigError(f"earthworks comparison exceeds {_MAX_LOADS} transfers")
    loads = []
    for stage, lot, volume in accounts:
        full, tail = divmod(volume, capacity)
        loads.extend([_Load(lot, capacity, stage)] * full)
        if tail:
            loads.append(_Load(lot, tail, stage))
    return loads, {
        "looseVolume_m3": total / _CM3,
        "looseMass_kg": round(total / _CM3 * density, 6),
        "lots_m3": {k: v / _CM3 for k, v in lots.items()},
        "tripsByLot": {k: sum(load.lot == k for load in loads) for k in lots},
        "loadLimit": "payload" if body_mass > limit else "both" if body_mass == limit else "volume",
        "effectiveLoad_m3": capacity / _CM3,
        "pooledMinimumTrips": (total + capacity - 1) // capacity,
        "separateLotTrips": len(loads),
        "bucketPasses": sum(load.passes for load in loads),
    }


def _schedule(loads: list[_Load], count: int, pass_s: int, shuttle_s: int,
              stage_setup: dict[str, int] | None = None) -> list[dict]:
    """One loading server. Earliest free hauler wins, ties use stable unit IDs."""
    ready = [(0, unit) for unit in range(1, count + 1)]
    clock, stage = 0, None
    transfers = []
    for sequence, load in enumerate(loads, 1):
        if load.stage != stage:
            clock = max(at for at, _ in ready) + stage_setup[load.stage]
            stage = load.stage
        available, unit = heapq.heappop(ready)
        start = max(clock, available)
        clock = start + load.passes * pass_s
        receipt = clock + shuttle_s
        heapq.heappush(ready, (receipt, unit))
        transfers.append({
            "transfer": sequence, "hauler": unit, "lot": load.lot, "volume_cm3": load.volume,
            "bucketPasses": load.passes, "start_s": start, "loaded_s": clock, "receiptDue_s": receipt,
        })
        if stage is not None:
            transfers[-1]["stage"] = stage
    return transfers


def _fleet_row(transfers: list[dict], count: int, demand: float, nominal: float, haul: dict) -> dict:
    trips = [0] * count
    # Remove queue breaks to get ideal loading end times. A unit must be back
    # by the start of the transfer 'count' slots later, even across a lot tail.
    ends = []
    busy = 0
    for t in transfers:
        trips[t["hauler"] - 1] += 1
        busy += t["loaded_s"] - t["start_s"]
        ends.append(busy)
    shuttle_limit = min((ends[i + count - 1] - ends[i] for i in range(len(ends) - count)), default=None)
    # A fixed BF-003 allowance distributed by trip count, not an OEM energy model.
    amounts = [demand * n / len(transfers) for n in trips]
    return {
        "haulers": count, "tripsByUnit": trips, "loading_s": busy,
        "loaderWait_s": transfers[-1]["loaded_s"] - busy, "elapsed_s": transfers[-1]["receiptDue_s"],
        "maxShuttleWithoutWait_s": shuttle_limit,
        "highestUnitAllowance_kWh": round(max(amounts), 6),
        "catalogPackDeficit_kWh": round(sum(max(0, x - nominal) for x in amounts), 6),
        "referencePackDeficit_kWh": round(sum(max(0, x - _DUMPER_KWH) for x in amounts), 6),
        "addedCatalogShop_h": round((count - 1) * (haul["unit_fab_hours"] + haul["unit_assembly_hours"]), 2),
        "addedCatalogSubtotal_usd": round((count - 1) * haul["unit_synthetic_cost_usd"], 2),
    }


def _replay(transfers: list[dict], blockers: list[str], missing: int | None, unfunded: int | None = None, *,
            energy_state: str = "HOLD_EXCAVATOR_ENERGY") -> dict:
    """Process returns before admitting another load. A lost receipt takes priority at a tie."""
    if missing is not None and (type(missing) is not int or not 1 <= missing <= len(transfers)):
        raise ConfigError(f"missing receipt must be a transfer from 1 to {len(transfers)}")
    if blockers and missing is not None:
        raise ConfigError("cannot inject receipt loss when the replay is blocked before the first transfer")
    energy_stop = transfers[unfunded - 1]["start_s"] if unfunded is not None else None
    if blockers:
        stop, state = 0, "BLOCKED_BEFORE_REPLAY"
    elif energy_stop is not None and (missing is None or energy_stop < transfers[missing - 1]["receiptDue_s"]):
        stop, state = energy_stop, energy_state
    elif missing is not None:
        stop, state = transfers[missing - 1]["receiptDue_s"], "HOLD_MISSING_RECEIPT"
    else:
        stop, state = transfers[-1]["receiptDue_s"], "SIMULATED_RECEIPTS_COMPLETE"

    totals = {"confirmed": 0, "inDoubt": 0, "unassigned": 0}
    ledger = []
    for t in transfers:
        if t["start_s"] >= stop:
            totals["unassigned"] += t["volume_cm3"]
            continue
        if t["receiptDue_s"] < stop or (t["receiptDue_s"] == stop and state != "HOLD_MISSING_RECEIPT"):
            status = "CONFIRMED"
            totals["confirmed"] += t["volume_cm3"]
        else:
            # Reserve even a partially loaded lot in full until reconciled.
            status = "MISSING" if state == "HOLD_MISSING_RECEIPT" and t["transfer"] == missing else "PENDING_AT_HOLD"
            totals["inDoubt"] += t["volume_cm3"]
        ledger.append({**t, "receipt": status})
    return {
        "state": state, "blockingReasons": blockers, "missingReceipt": missing, "elapsed_s": stop,
        "receiptLossObserved": state == "HOLD_MISSING_RECEIPT",
        "confirmedTrips": sum(t["receipt"] == "CONFIRMED" for t in ledger),
        "balance_m3": {key: value / _CM3 for key, value in totals.items()},
        "ledger": ledger, "automaticRestart": False, "physicalDispatchAllowed": False,
    }


def _reference_depths(cut: float, placeholder: float, pack: float, allowance: float) -> list[dict]:
    cases = (
        ("OCE-EXC-01", "Catalog placeholder", placeholder, pack),
        ("ZX85-6EB", "Hitachi ZX85-6EB, standard battery", 4.61, 100),
        ("EC230-264", "Volvo EC230 Electric, 5.7 m boom and 2.9 m arm", 6.73, 264),
    )
    return [
        {"id": key, "name": label, "maxDepth_m": depth, "depthDifference_m": round(depth - cut, 6),
         "battery_kWh": nominal, "differenceFromAllowance_kWh": round(nominal - allowance, 6),
         "workingEnvelopeVerified": False, "dutyVerified": False}
        for key, label, depth, nominal in cases
    ]


def _fleet_energy(transfers: list[dict], count: int, hauler_kwh: float, excavator_energy: dict,
                  battery: LfpBatterySystem, packs: dict, blockers: list[str], missing: int | None) -> dict:
    """Replay the same loading queue with indivisible passes and shuttle allocations.

    Every return is delayed by the same interval after loading. Returns are
    strictly ordered, so the scheduler rotates units and all trip counts
    differ by at most one. Identical units exhausted after N trips cannot be
    reassigned after all N * count allocation slots have been used.
    """
    delivered_fraction = storage_window(battery) * Fraction(str(battery.discharge_efficiency))
    trip_energy = Fraction(str(hauler_kwh)) / len(transfers)
    allowance = Fraction(str(excavator_energy["allowance_kWh"]))
    pass_energy = allowance / sum(t["bucketPasses"] for t in transfers)
    profiles = {}
    for key, nominal in packs.items():
        delivered = Fraction(str(nominal)) * delivered_fraction
        per_unit = min(len(transfers), delivered // trip_energy) if trip_energy else len(transfers)
        slots = per_unit * count
        first_haul = slots + 1 if slots < len(transfers) else None
        configurations = {}
        for excavator_id, excavator in excavator_energy["cases"].items():
            first_dig = excavator["firstUnfundedTransfer"]
            first = min((n for n in (first_dig, first_haul) if n is not None), default=None)
            result = _replay(transfers, blockers, missing, first, energy_state="HOLD_FLEET_ENERGY")
            started = result.pop("ledger")
            by_unit = [0] * count
            for t in started:
                by_unit[t["hauler"] - 1] += 1
            limits = []
            if first is not None and result["state"] == "HOLD_FLEET_ENERGY":
                if first == first_dig:
                    limits.append("EXCAVATOR")
                if first == first_haul:
                    limits.append("HAULERS")
            configurations[excavator_id] = {
                **result, "limitingResources": limits, "heldBeforeTransfer": first if limits else None,
                "energyCoversAllTransfers": first is None,
                "installedNominal_kWh": excavator["nominal_kWh"] + nominal * count,
                "excavatorReserved_kWh": float(pass_energy * sum(t["bucketPasses"] for t in started)),
                "haulerTripsStartedByUnit": by_unit,
                "haulerReservedByUnit_kWh": [float(trip_energy * n) for n in by_unit],
            }
        profiles[key] = {
            "nominalPerUnit_kWh": nominal, "deliveredPerUnit_kWh": float(delivered),
            "tripBudgetPerUnit": per_unit,
            "fewestHaulersForEnergy": math.ceil(Fraction(len(transfers), per_unit)) if per_unit else None,
            "firstUnfundedTransfer": first_haul, "configurations": configurations,
        }
    return {"allowancePerTrip_kWh": float(trip_energy), "haulerProfiles": profiles}


def earthworks_study(plan: dict, catalog: dict, skip: str, *, battery: LfpBatterySystem,
                     excavator_case: dict | None = None, missing: int | None = None,
                     shuttle_seconds: int | None = None, mission_case: dict | None = None,
                     arm_load_case: dict | None = None, temporary_case: dict | None = None,
                     cost_case: dict | None = None) -> dict:
    """Size an abstract cell without substituting anything into the work register."""
    if plan["project"] != "bunker" or skip not in SKIP_M3:
        raise ConfigError("earthworks requires the bunker and a levelled or heaped comparison")
    details = plan["details"]
    dig = details["excavation"]
    density = dig["looseDensity_kg_m3"]
    if density is None:
        density = DEFAULT_DENSITY
    density = _number({"density": density}, "density", "earthworks", 0, 1e9, strict_low=True)
    loads, demand = _loads(dig["quantities"], density, skip)
    power = details["power"]["byEquipment"]
    excavator, hauler = power["OCE-EXC-01"], power["OCE-HAUL-01"]
    haul = next(s for s in plan["kit"]["selections"] if s["equipment_id"] == "OCE-HAUL-01")
    selected_count = haul["quantity"]
    if any(row[k] is None for row in (excavator, hauler) for k in ("modeledDemand_kWh", "catalogNominal_kWh")):
        raise ConfigError("earthworks comparison requires both fleet allowances and catalog pack references")
    cycles = [catalog[key]["applications"][0]["cycle_time_s"] for key in ("OCE-EXC-01", "OCE-HAUL-01")]
    if any(not 0 < t <= 86400 or not float(t).is_integer() for t in cycles):
        raise ConfigError("expected bounded whole-second catalog cycle times")
    pass_s, shuttle_s = map(int, cycles)
    if shuttle_seconds is not None:
        if type(shuttle_seconds) is not int or not 1 <= shuttle_seconds <= 86400:
            raise ConfigError("shuttle seconds must be an integer from 1 to 86400")
        shuttle_s = shuttle_seconds
    # Each transfer takes at least one pass. This many haulers is therefore
    # sufficient to hide a full round trip even after a partial lot.
    upper = min(len(loads), 1 + math.ceil(shuttle_s / pass_s), 100)
    counts = sorted({*range(1, upper + 1), selected_count})
    frontier = []
    for count in counts:
        transfers = _schedule(loads, count, pass_s, shuttle_s)
        frontier.append(_fleet_row(transfers, count, hauler["modeledDemand_kWh"],
                                   hauler["catalogNominal_kWh"] / selected_count, haul))
        if count == selected_count:
            selected = transfers

    blockers = sorted(key for key, machine in plan["equipment"].items()
                      if machine["excluded"] and "BW-009" in machine["affectedIfAbsent"])
    if details["site"]["decision"] == "REJECT_ON_MODELED_CONSTRAINT":
        blockers.append("SITE_REJECT_ON_MODELED_CONSTRAINT")
    ranges = range_study(dig, excavator_case)
    references = _reference_depths(dig["requiredDepth_m"], dig["placeholderDepth_m"],
                                   excavator["catalogNominal_kWh"], excavator["modeledDemand_kWh"])
    for ref in references:
        ref["ranges"] = reference_ranges(ref, ranges)
    energy = energy_study(references, ranges["inputCase"], battery, excavator["modeledDemand_kWh"],
                          demand["bucketPasses"], selected)
    comparison_missing = None if temporary_case is not None else missing
    replay = _replay(selected, blockers, comparison_missing)
    for row in energy["cases"].values():
        limited = _replay(selected, blockers, comparison_missing, row["firstUnfundedTransfer"])
        row["oneChargeReplay"] = {key: val for key, val in limited.items() if key != "ledger"}
    fleet_energy = _fleet_energy(selected, selected_count, hauler["modeledDemand_kWh"], energy, battery,
                                 {"OCE-HAUL-01": hauler["catalogNominal_kWh"] / selected_count,
                                  "DW15e": _DUMPER_KWH}, blockers, comparison_missing)
    mission_transfers, mission_energy, mission_fleet = selected, energy, fleet_energy
    temporary, windows = None, []
    haul_pack = hauler["catalogNominal_kWh"] / selected_count
    allowances = excavator["modeledDemand_kWh"], hauler["modeledDemand_kWh"]

    def staged_schedule(count: int) -> tuple:
        transfers = _schedule(staged, count, pass_s, shuttle_s, {s.name: s.setup_s for s in temporary.stages})
        stage_times = stage_windows(transfers, temporary)
        dig = energy_study(references, ranges["inputCase"], battery, allowances[0], staged_demand["bucketPasses"], transfers)
        fleet = _fleet_energy(transfers, count, allowances[1], dig, battery,
                              {"OCE-HAUL-01": haul_pack, "DW15e": _DUMPER_KWH}, blockers, None)
        return transfers, stage_times, dig, fleet

    if cost_case is not None and temporary_case is None:
        raise ConfigError("earthwork costs require the temporary works mission")
    if temporary_case is not None:
        if mission_case is None:
            raise ConfigError("temporary works requires a linked earthwork mission")
        target_mm = Decimal(str(dig["requiredDepth_m"])) * 1000
        if target_mm != target_mm.to_integral_value():
            raise ConfigError("temporary works requires a cut depth at whole-millimetre resolution")
        temporary = read_case(temporary_case, int(target_mm))
        staged, staged_demand = _loads(dig["quantities"], density, skip,
                                       tuple((s.name, s.depth_mm) for s in temporary.stages))
        mission_transfers, windows, mission_energy, mission_fleet = staged_schedule(selected_count)
    arm_load = None
    if arm_load_case is not None:
        if "excavatorCycle" not in details:
            raise ConfigError("excavator load screening requires a linked arm cycle")
        arm_load = details["excavatorLoad"] = loaded_arm(
            details["excavatorCycle"], arm_load_case, pass_loads(mission_transfers, _BUCKET_CM3, density)
        )
    mission = {}
    if mission_case is not None:
        machine_tasks = {row["key"] for row in plan["tasks"] if row["primaryOperatorConcept"] == "machine"}
        native = {"BW-008", "BW-009"} <= machine_tasks
        mission_blockers = list(blockers)
        if cycle := details.get("excavatorCycle"):
            if cycle["state"] != "SIMULATED_CLEAR":
                mission_blockers.append("EXCAVATOR_CYCLE_HELD")
            if cycle["revision"] != mission_case.get("revision"):
                mission_blockers.append("EXCAVATOR_CYCLE_REVISION_MISMATCH")
        if arm_load is not None and arm_load["state"] != "SIMULATED_CLEAR":
            mission_blockers.append("EXCAVATOR_LOAD_HELD")
        if temporary:
            if temporary.revision != mission_case.get("revision"):
                mission_blockers.append("TEMPORARY_WORKS_REVISION_MISMATCH")
            if details["site"]["decision"] == "ENGINEERING_REVIEW":
                mission_blockers.append("SITE_ENGINEERING_REVIEW")
        events = checkpoints(temporary, windows) if temporary else []
        run = mission["mission"] = mission_replay(mission_transfers, mission_case, mission_energy["cases"],
                                                mission_fleet["haulerProfiles"], mission_blockers,
                                                missing=missing, native=native, site_events=events)
        if temporary:
            mission["temporaryWorks"] = temporary_report(temporary, windows, run, mission_transfers, pass_s, _BUCKET_CM3)
        if cost_case is not None:
            case = read_cost_case(cost_case, run["revision"], run["energyCases"])
            efficiencies = battery.charge_efficiency, battery.discharge_efficiency
            bases = []
            for count in case["haulerCounts"]:
                candidate, works = run, mission["temporaryWorks"]
                if count != selected_count:
                    trips, stages, candidate_energy, candidate_fleet = staged_schedule(count)
                    candidate = mission_replay(trips, mission_case, candidate_energy["cases"], candidate_fleet["haulerProfiles"],
                                               mission_blockers, missing=missing, native=native,
                                               site_events=checkpoints(temporary, stages))
                    works = temporary_report(temporary, stages, candidate, trips, pass_s, _BUCKET_CM3)
                bases.append(cost_basis(case, count, candidate, works, allowances, efficiencies))
            mission["costStudy"] = cost_report(case, bases, plan["kit"]["repeatBuilds"])
    return {
        "schema": "open-construction-equipment/earthworks/1",
        "status": "SYNTHETIC_SIZING_ONLY",
        "notice": "Hypothetical flow with uninterrupted energy. No machine pairing, site, material reuse, "
                  "autonomy or equipment selection verified. All human gates remain unresolved.",
        "sources": dict(_SOURCES), "accessed": "2026-12-18",
        "inputs": {"looseDensity_kg_m3": density, "densitySource": "FHWA_DAMP_LOAM" if dig["looseDensity_kg_m3"] is None
                   else "SYNTHETIC_OVERRIDE", "skip": skip, "body_m3": SKIP_M3[skip],
                   "payload_kg": _DUMPER_KG, "referenceDumperPack_kWh": _DUMPER_KWH,
                   "bucket_m3": _BUCKET_CM3 / _CM3, "pass_s": pass_s, "shuttle_s": shuttle_s,
                   "shuttleSource": "CATALOG_CYCLE_PROXY" if shuttle_seconds is None else "SYNTHETIC_OVERRIDE",
                   "haulers": selected_count, "excavatorAllowance_kWh": excavator["modeledDemand_kWh"],
                   "haulerAllowance_kWh": hauler["modeledDemand_kWh"]},
        "excavators": references, "workingRange": ranges, "excavatorEnergy": energy, "fleetEnergy": fleet_energy,
        "demand": demand, "uninterruptedComparison": frontier,
        "fewestHaulersWithoutLoaderWait": next((r["haulers"] for r in frontier if r["loaderWait_s"] == 0), None),
        "replay": replay, **mission,
        "projectScheduleChanged": False, "equipmentSelected": False, "materialReuseApproved": False,
        "physicalValidationPerformed": False,
    }

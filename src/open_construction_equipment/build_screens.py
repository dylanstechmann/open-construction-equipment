# SPDX-License-Identifier: Apache-2.0
"""Demand and equipment mismatch checks. No review can be closed here."""

from __future__ import annotations

from decimal import Decimal, ROUND_CEILING
from pathlib import Path

from .config import ConfigError, _keys, _mapping, _number
from .geohazard_rural import load_geohazard_input, reject_private_location_data, screen_candidate_parcels

SITE_CASES = ("A", "B", "C")


def site_screen(root: Path, case: str | None) -> dict:
    result = {"case": case, "decision": "UNKNOWN", "risks": {}, "siteCleared": False,
              "voidsExcluded": False, "locationDataRetained": False}
    if case is None:
        return result
    candidates = load_geohazard_input(root / "examples/geohazard/synthetic-screen.json")
    if not isinstance(candidates, tuple) or case not in SITE_CASES:
        raise ConfigError("expected an anonymous synthetic candidate case A, B or C")
    for parcel in screen_candidate_parcels(candidates).parcels:
        if parcel.anonymous_label == f"CANDIDATE-{case}":
            return {**result, "decision": parcel.decision.value,
                    "risks": {risk.domain: risk.level.value for risk in parcel.risks},
                    "unresolvedGateIds": list(parcel.unresolved_gate_ids)}
    raise ConfigError("missing synthetic site case")


def foundation_screen(document: dict | None, storeys: int) -> dict:
    """Compare synthetic demands only. No soil model or sinkhole prediction."""
    out = {"storeys": storeys, "review": "UNKNOWN", "levels": [], "foundationSelected": False}
    if document is None:
        return out
    reject_private_location_data(document)
    fields = {"baseLoad_kN", "contactArea_m2", "pressureLimit_kPa", "settlementLimit_mm", "differenceLimit_mm"}
    _keys(_mapping(document, "foundation"), fields | {"synthetic", "levels"}, set(), "foundation")
    if document["synthetic"] is not True:
        raise ConfigError("only synthetic foundation comparisons are accepted")
    values = {k: _number(document, k, "foundation", 0, 1e12, strict_low=True) for k in sorted(fields)}
    levels = document["levels"]
    if not isinstance(levels, list) or len(levels) != storeys:
        raise ConfigError("expected one foundation comparison per storey")
    total = values["baseLoad_kN"]
    for index, level in enumerate(levels, 1):
        _keys(_mapping(level, "level"), {"addedLoad_kN", "settlement_mm", "difference_mm"}, set(), "level")
        total += _number(level, "addedLoad_kN", "level", 0, 1e12, strict_low=True)
        pressure = total / values["contactArea_m2"]
        if not 0 < pressure < float("inf"):
            raise ConfigError("invalid foundation pressure arithmetic")
        settlement = _number(level, "settlement_mm", "level", 0, 1e12)
        difference = _number(level, "difference_mm", "level", 0, 1e12)
        exceeded = [key for key, metric in (
            ("pressureLimit_kPa", pressure), ("settlementLimit_mm", settlement), ("differenceLimit_mm", difference)
        ) if metric > values[key]]
        out["levels"].append({"storey": index, "totalLoad_kN": total, "meanPressure_kPa": pressure,
                              "settlement_mm": settlement, "difference_mm": difference, "exceeded": exceeded})
    out["assumptions"] = values
    out["review"] = "EXCEEDS_INPUT" if any(row["exceeded"] for row in out["levels"]) else "REVIEW_REQUIRED"
    return out


def excavation_screen(quantities: dict, catalog: dict, density: float | None) -> dict:
    # These two targets exist only as text in the legacy catalog. Pin the
    # application AND label to prevent stale numeric assumptions after edits.
    for machine, app_id, label in (
        ("OCE-EXC-01", "APP-EXC-UTILITY-DIG", "Placeholder R0 concept (~2.5 m dig depth envelope)"),
        ("OCE-HAUL-01", "APP-HAUL-SPOIL", "Placeholder R0 concept (~1,500 kg target skip)"),
    ):
        app = catalog[machine]["applications"][0]
        if app["application_id"] != app_id or app["capacity_label"] != label:
            raise ConfigError(f"review changed {app_id} placeholder before comparing excavation")
    depth, payload = 2.5, 1500
    cut = quantities["geometry"]["excavationDepth_m"]
    loose = quantities["earthworks"]["looseExcavatedSpoilVolume_m3"]
    trips = None
    if density is not None:
        density = _number({"density": density}, "density", "loose spoil", 0, 1e9, strict_low=True)
        mass = Decimal(str(loose)) * Decimal(str(density))
        trips = int((mass / payload).to_integral_value(rounding=ROUND_CEILING))
    return {
        "requiredDepth_m": cut, "placeholderDepth_m": depth, "depthShortfall_m": round(max(0, cut - depth), 9),
        "reachVerified": False, "payloadTarget_kg": payload, "looseDensity_kg_m3": density,
        "allLooseSpoilPayloadOnlyMinimumTrips": trips,
        "constraint": "All loose spoil moved once. Skip volume, fill, stability, route and disposal remain unknown.",
        "quantities": {
            "excavationLength_m": quantities["geometry"]["excavationLength_m"],
            "excavationWidth_m": quantities["geometry"]["excavationWidth_m"],
            "externalLength_m": quantities["geometry"]["externalLength_m"],
            "externalWidth_m": quantities["geometry"]["externalWidth_m"],
            "totalStructureHeight_m": quantities["geometry"]["totalStructureHeight_m"],
            "excavation_m3": quantities["geometry"]["excavationVolume_m3"],
            "looseSpoil_m3": loose,
            "excessLoose_m3": quantities["earthworks"]["excessLooseHaulOffVolume_m3"],
            "compactedBackfill_m3": quantities["earthworks"]["nominalCompactedBackfillVolume_m3"],
            "grossConcrete_m3": quantities["concrete"]["grossVolume_m3"],
            "theoreticalConcreteWithWaste_m3": quantities["concrete"]["theoreticalAdjustedVolume_m3"],
            "netWaterproofing_m2": round(quantities["waterproofing"]["netArea_m2"], 9),
        },
    }


# Public scale references only. No inference of hull design, dock or block data.
_VESSELS = {
    "yacht": {
        "reference": "Feadship Project 824", "length_m": 100.0, "beam_m": 13.60,
        "source": "https://feadship.nl/press/feadship-project-824-emerges-from-the-facility-at-kaag",
    },
    "cruise": {
        "reference": "MEYER WERFT Carnival Jubilee", "length_m": 345.4, "beam_m": 42.0,
        "source": "https://www.meyerwerft.de/en/press/press_detail/meyer_werft_hands_over_cruise_ship_carnival_jubilee",
    },
}


def yard_screen(project: str, document: dict | None) -> dict:
    """Compare plan dimensions and separate block handling demands to user inputs."""
    vessel = _VESSELS[project]
    result = {
        "scaleOnly": dict(vessel), "review": "UNKNOWN", "liftVerified": False, "dockVerified": False,
        "exceeded": [], "differences": {},
    }
    if document is None:
        return result
    fields = {"netDockLength_m", "netDockWidth_m", "outfittedBlock_kg", "rigging_kg",
              "transporterLimit_kg", "gantryLimit_kg"}
    reject_private_location_data(document)
    _keys(_mapping(document, "yard"), fields | {"synthetic"}, set(), "yard")
    if document["synthetic"] is not True:
        raise ConfigError("only synthetic yard comparisons are accepted")
    values = {k: _number(document, k, "yard", 0, 1e12, strict_low=True) for k in sorted(fields)}
    # Compare before presentation rounding. Net dimensions include the caller's
    # deductions. Rigging adds to the crane demand only, not to transported mass.
    demands = {
        "netDockLength_m": Decimal(str(vessel["length_m"])),
        "netDockWidth_m": Decimal(str(vessel["beam_m"])),
        "transporterLimit_kg": Decimal(str(values["outfittedBlock_kg"])),
        "gantryLimit_kg": Decimal(str(values["outfittedBlock_kg"])) + Decimal(str(values["rigging_kg"])),
    }
    gaps = {key: Decimal(str(values[key])) - demand for key, demand in demands.items()}
    result["assumptions"] = values
    result["differences"] = {k: float(v) for k, v in gaps.items()}
    result["exceeded"] = [k for k, v in gaps.items() if v < 0]
    result["review"] = "EXCEEDS_INPUT" if result["exceeded"] else "REVIEW_REQUIRED"
    return result


def bunker_power(db: dict, kit: dict, fleet: dict, energy: list[dict]) -> dict:
    """Optimistic one-charge comparison, never a battery or charging design."""
    part_id = "PART-BAT-LFP-PACK"
    part = next((p for p in db["shared_parts"] if p["part_id"] == part_id), None)
    if not part or part["name"] != "Modular 96 V / 30 kWh LFP battery pack with BMS and disconnect":
        raise ConfigError("review catalog pack assumption before comparing the bunker fleet")
    modeled = {row["fleetId"]: row["electricEnergy_kWh"] for row in energy}
    selected = {s["equipment_id"]: s for s in kit["selections"]}
    rows = {}
    for key, machine in fleet.items():
        item = selected.get(key)
        packs = sum(u["quantity"] for u in item["parts_per_unit"] if u["part_id"] == part_id) if item else 0
        nominal = 30 * packs * item["quantity"] if packs else None
        demand = modeled.get(machine["id"])
        rows[key] = {
            "modeledDemand_kWh": demand,
            "catalogNominal_kWh": nominal,
            "minimumAdditionalEnergy_kWh": (
                max(0, demand - nominal) if demand is not None and nominal is not None else None
            ),
        }
    return {
        "assumption": "One full nominal charge per unit, perfectly shared duty within each type. "
                      "Excludes losses, reserve, peak power, idle time and unmodeled work.",
        "chargingPlanVerified": False, "byEquipment": rows,
    }

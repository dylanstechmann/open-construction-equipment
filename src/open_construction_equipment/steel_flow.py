# SPDX-License-Identifier: Apache-2.0
"""Track synthetic steel-equivalent mass through source, mill, and receipt."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math

from .config import ConfigError, _keys, _mapping
from .geohazard_rural import reject_private_location_data

PPM = 1_000_000
ROUTE_STAGES = {
    "ore": ("oreMetalFraction_ppm", "concentrationRecovery_ppm", "ironRecovery_ppm", "steelRecovery_ppm"),
    "scrap": ("sortingYield_ppm", "steelRecovery_ppm"),
}
PRODUCTS = {
    "REBAR": {"bunker": "BARS", "mansion": "BARS"},
    "PROFILE": {"mansion": "FRAME", "yacht": "PANEL", "cruise": "PANEL"},
    "PLATE": {"yacht": "PLATE", "cruise": "PLATE"},
}
RECEIPTS = ("MATCHED", "MISSING", "WRONG_PRODUCT")


@dataclass(frozen=True)
class SteelOrder:
    key: str
    product: str
    kg: int


def _integer(value: object, name: str, *, low: int = 0, high: int = 10**9) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{name} requires whole units from {low} to {high}")
    return value


def _min_input(output: int, yield_ppm: int) -> int:
    # Least integral input whose downward-rounded output meets the demand.
    return (output * PPM + yield_ppm - 1) // yield_ppm


def _read_supply(document: dict) -> tuple[dict, dict, dict]:
    reject_private_location_data(document)
    _keys(_mapping(document, "steel flow"), {"synthetic", "routes", "products", "landOrders_kg"}, set(), "steel flow")
    if document["synthetic"] is not True:
        raise ConfigError("only synthetic steel-flow comparisons are accepted")
    routes = _mapping(document["routes"], "steel routes")
    _keys(routes, set(ROUTE_STAGES), set(), "steel routes")
    for name, stage_names in ROUTE_STAGES.items():
        route = _mapping(routes[name], name)
        fields = {"feedLimit_kg", "feedCost_usd_t", "millCost_usd_t"}
        _keys(route, fields | set(stage_names), set(), name)
        for key in stage_names:
            _integer(route[key], key, low=1, high=PPM)
        for key in fields:
            _integer(route[key], key)
    products = _mapping(document["products"], "steel products")
    _keys(products, set(PRODUCTS), set(), "steel products")
    for key, values in products.items():
        stats = _mapping(values, key)
        quantities = {"freightLimit_kg", "arrival_min", "rollingCost_usd_t", "freightCost_usd_t"}
        _keys(stats, quantities | {"rollingYield_ppm", "receipt"}, set(), key)
        if stats["receipt"] not in RECEIPTS:
            raise ConfigError("receipt must be MATCHED, MISSING, or WRONG_PRODUCT")
        for field in quantities:
            _integer(stats[field], field)
        _integer(stats["rollingYield_ppm"], "rollingYield_ppm", low=1, high=PPM)
    demands = _mapping(document["landOrders_kg"], "landOrders_kg")
    _keys(demands, {"bunker", "mansion"}, set(), "landOrders_kg")
    for project, quantities in demands.items():
        products_for_project = {key for key, usages in PRODUCTS.items() if project in usages}
        _keys(_mapping(quantities, "land steel quantities"), products_for_project, set(), "land steel quantities")
        for key, value in quantities.items():
            _integer(value, f"{project} {key} demand")
    return routes, products, demands


def _route_flow(route_name: str, route: dict, products: dict, orders: list[SteelOrder], *,
                source_held: bool, freight_held: bool) -> dict:
    needed_by_order = {order.key: _min_input(order.kg, products[order.product]["rollingYield_ppm"]) for order in orders}
    mill_target = sum(needed_by_order.values())
    stages = ROUTE_STAGES[route_name]
    feed_required = mill_target
    for stage in reversed(stages):
        feed_required = _min_input(feed_required, route[stage])

    feed = 0 if source_held else min(feed_required, route["feedLimit_kg"])
    available = feed
    steps = []
    for stage in stages:
        amount = available * route[stage] // PPM
        steps.append({"stage": stage, "input_kg": available, "output_kg": amount,
                      "uncredited_kg": available - amount})
        available = amount
    mill_output = available
    freight_remaining = {key: 0 if freight_held else product["freightLimit_kg"] for key, product in products.items()}
    results = {}
    expense = {"feed": feed * route["feedCost_usd_t"], "mill": mill_output * route["millCost_usd_t"],
               "rolling": 0, "freight": 0}
    # Preserve product and logical lot priority. A shortage never allocates
    # the same kg to two products, and an unmatched arrival never funds a task.
    for order in orders:
        product = products[order.product]
        allocated = min(available, needed_by_order[order.key])
        available -= allocated
        rolled = allocated * product["rollingYield_ppm"] // PPM
        dispatched = min(rolled, freight_remaining[order.product])
        freight_remaining[order.product] -= dispatched
        received = dispatched if product["receipt"] == "MATCHED" else 0
        expense["rolling"] += allocated * product["rollingCost_usd_t"]
        expense["freight"] += dispatched * product["freightCost_usd_t"]
        reasons = []
        if allocated < needed_by_order[order.key]:
            reasons.append("SOURCE_OR_MILL_UNAVAILABLE" if source_held else "FEED_SHORTFALL")
        if rolled > dispatched:
            reasons.append("FREIGHT_UNAVAILABLE" if freight_held else "FREIGHT_CAPACITY")
        if dispatched > received:
            reasons.append("RECEIPT_" + product["receipt"])
        results[order.key] = {
            "product": order.product, "required_kg": order.kg, "rollingTarget_kg": needed_by_order[order.key],
            "rollingInput_kg": allocated, "rolled_kg": rolled, "rollingResidual_kg": allocated - rolled,
            "inventoryAtMill_kg": rolled - dispatched, "dispatched_kg": dispatched,
            "unmatchedAtReceipt_kg": dispatched - received, "received_kg": received,
            "shortfall_kg": order.kg - received, "holdReasons": reasons,
            "usableArrival_min": product["arrival_min"] if received == order.kg else None,
        }
    usd_sum = sum(expense.values())
    accepted = sum(item["received_kg"] for item in results.values())
    complete = accepted == sum(order.kg for order in orders)
    return {
        "state": "SIMULATED_DEMAND_COVERED" if complete else "MATERIAL_HOLD",
        "minSourceInput_kg": feed_required, "sourceInput_kg": feed, "sourceLimit_kg": route["feedLimit_kg"],
        "sourceStages": steps, "millOutput_kg": mill_output, "unallocatedMillOutput_kg": available,
        "orders": results, "receivedTotal_kg": accepted,
        "syntheticExpenses_usd": {key: float(Fraction(amount, 1000)) for key, amount in expense.items()},
        "syntheticSpent_usd": float(Fraction(usd_sum, 1000)),
        "syntheticPerDeliveredTonne_usd": float(Fraction(usd_sum, accepted)) if complete and accepted else None,
        "physicalReceiptVerified": False,
    }


def steel_flow(document: dict, project: str, selected: str, *, ship_orders: dict[str, tuple[str, int]] | None,
               without: set[str]) -> dict:
    routes, products, land = _read_supply(document)
    if project in land:
        required = {key: (key, kg) for key, kg in land[project].items()}
    elif ship_orders is None:
        raise ConfigError("ship steel flow requires a block plan with steel lots")
    else:
        required = ship_orders
    orders = [SteelOrder(key, product, kg) for key, (product, kg) in required.items() if kg]
    if not orders:
        raise ConfigError("steel-flow comparison needs positive demand")
    # Deterministic scarcity allocation. No product or lot substitution.
    orders.sort(key=lambda order: (order.product, order.key))
    equipment = {"ore": {"MINE", "ORE", "IRON", "MILL"}, "scrap": {"SCRAP", "MILL"}}
    comparisons = {
        name: _route_flow(name, routes[name], products, orders, source_held=bool(without & equipment[name]),
                          freight_held="FREIGHT" in without)
        for name in ROUTE_STAGES
    }
    return {
        "schema": "open-construction-equipment/steel-flow/1", "massBasis": "SYNTHETIC_STEEL_EQUIVALENT_KG",
        "selectedRoute": selected, "routes": comparisons, "projectCost_usd": None,
        "manufacturingRelease": False, "physicalValidationPerformed": False, "procurementAuthorized": False,
    }

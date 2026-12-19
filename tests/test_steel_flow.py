# SPDX-License-Identifier: Apache-2.0
"""Regressions for stock balances, receipts and linked fabrication."""

from pathlib import Path
import contextlib
import io
import json
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.shipyard import block_plan, planned_steel_lots
from open_construction_equipment.steel_flow import PPM, ROUTE_STAGES, _min_input, steel_flow
from tools import build_plan_explorer

ROOT = build_plan_explorer.ROOT
CASE = ROOT / "examples/supply/synthetic-steel-flow.json"
BLOCKS = ROOT / "examples/shipyard/synthetic-cruise-blocks.json"


def forecast(doc, project="cruise", route="ore", without=()):
    orders = planned_steel_lots(load_json(BLOCKS)) if project == "cruise" else None
    return steel_flow(doc, project, route, ship_orders=orders, without=set(without))


class SteelFlowTests(unittest.TestCase):
    def test_minimum_feed_and_each_balance(self):
        doc = load_json(CASE)
        output = forecast(doc)
        for name, expected in (("ore", 84957), ("scrap", 44334)):
            with self.subTest(route=name):
                row = output["routes"][name]
                self.assertEqual(row["minSourceInput_kg"], expected)
                self.assertEqual(row["receivedTotal_kg"], 33400)
                self.assertEqual(row["state"], "SIMULATED_DEMAND_COVERED")
                def through(mass):
                    for stage in ROUTE_STAGES[name]:
                        mass = mass * doc["routes"][name][stage] // PPM
                    return mass
                self.assertEqual(through(expected), row["millOutput_kg"])
                target = sum(o["rollingTarget_kg"] for o in row["orders"].values())
                self.assertLess(through(expected - 1), target)
                self.assertEqual(row["millOutput_kg"], row["unallocatedMillOutput_kg"] +
                                 sum(o["rollingInput_kg"] for o in row["orders"].values()))
                for step in row["sourceStages"]:
                    self.assertEqual(step["input_kg"], step["output_kg"] + step["uncredited_kg"])
                for order in row["orders"].values():
                    self.assertEqual(order["rollingInput_kg"], order["rolled_kg"] + order["rollingResidual_kg"])
                    self.assertEqual(order["rolled_kg"], order["dispatched_kg"] + order["inventoryAtMill_kg"])
                    self.assertEqual(order["dispatched_kg"], order["received_kg"] + order["unmatchedAtReceipt_kg"])
                    self.assertEqual(order["received_kg"] + order["shortfall_kg"], order["required_kg"])
                self.assertAlmostEqual(sum(row["syntheticExpenses_usd"].values()), row["syntheticSpent_usd"])
                self.assertAlmostEqual(row["syntheticSpent_usd"] * 1000 / 33400, row["syntheticPerDeliveredTonne_usd"])
                self.assertFalse(row["physicalReceiptVerified"])
        self.assertFalse(output["procurementAuthorized"])
        self.assertIsNone(output["projectCost_usd"])

    def test_whole_kilograms_and_shared_freight(self):
        self.assertEqual(_min_input(7, 700000), 10)
        self.assertEqual(_min_input(7, 699999), 11)
        doc = load_json(CASE)
        doc["products"]["PLATE"]["freightLimit_kg"] = 90
        orders = {"L5": ("PLATE", 70), "L1": ("PLATE", 60), "L2": ("PROFILE", 40)}
        out = steel_flow(doc, "cruise", "ore", ship_orders=orders, without=set())
        rows = out["routes"]["ore"]["orders"]
        self.assertEqual(rows["L1"]["received_kg"], 60)
        self.assertEqual(rows["L5"]["received_kg"], 30)
        self.assertEqual(rows["L5"]["inventoryAtMill_kg"], 40)
        self.assertEqual(rows["L5"]["holdReasons"], ["FREIGHT_CAPACITY"])
        self.assertIsNone(rows["L5"]["usableArrival_min"])
        self.assertIsNone(out["routes"]["ore"]["syntheticPerDeliveredTonne_usd"])
        self.assertEqual(rows["L2"]["received_kg"], 40)

    def test_feed_limit_and_equipment_absence_differ_by_route(self):
        doc = load_json(CASE)
        doc["routes"]["ore"]["feedLimit_kg"] = 30000
        rows = forecast(doc)["routes"]
        self.assertEqual(rows["ore"]["orders"]["L2"]["received_kg"], 0)
        self.assertEqual(rows["ore"]["orders"]["L1"]["holdReasons"], ["FEED_SHORTFALL"])
        self.assertEqual(rows["scrap"]["receivedTotal_kg"], 33400)
        rows = forecast(load_json(CASE), without=["ORE"])["routes"]
        self.assertEqual(rows["ore"]["sourceInput_kg"], 0)
        self.assertEqual(rows["ore"]["orders"]["L1"]["holdReasons"], ["SOURCE_OR_MILL_UNAVAILABLE"])
        self.assertEqual(rows["scrap"]["receivedTotal_kg"], 33400)
        rows = forecast(load_json(CASE), without=["FREIGHT"])["routes"]
        self.assertEqual(rows["ore"]["orders"]["L1"]["inventoryAtMill_kg"], 24300)
        self.assertEqual(rows["ore"]["orders"]["L1"]["holdReasons"], ["FREIGHT_UNAVAILABLE"])
        self.assertEqual(rows["scrap"]["receivedTotal_kg"], 0)

    def test_receipt_mismatch_holds_panel_but_runs_plate_work(self):
        doc = load_json(CASE)
        doc["products"]["PROFILE"]["receipt"] = "WRONG_PRODUCT"
        with tempfile.TemporaryDirectory() as temp:
            supply = Path(temp) / "flow.json"
            supply.write_text(json.dumps(doc), encoding="utf-8")
            plan = build_plan("cruise", blocks=BLOCKS, steel_case=supply)
        source = plan["details"]["steelFlow"]["routes"]["ore"]
        profile = source["orders"]["L2"]
        self.assertEqual(profile["dispatched_kg"], 9100)
        self.assertEqual(profile["unmatchedAtReceipt_kg"], 9100)
        self.assertEqual(profile["received_kg"], 0)
        self.assertEqual(profile["holdReasons"], ["RECEIPT_WRONG_PRODUCT"])
        study = plan["details"]["blockPlan"]
        self.assertIsNone(study["stock"]["L2"]["arrival_min"])
        self.assertIsNone(study["baseline"]["completion_min"])
        rows = {e["id"]: e for e in study["baseline"]["ledger"]}
        self.assertEqual(rows["B1/PLATE"]["start_min"], 155)
        self.assertEqual(rows["B1/PLATE"]["state"], "REPLAYED")
        self.assertEqual(rows["B1/PANEL"]["state"], "HOLD")
        self.assertEqual(rows["B1/PANEL"]["reasons"], ["STOCK_MISSING_L2"])
        tasks = {t["key"]: t for t in plan["tasks"]}
        self.assertIn("STEEL_RECEIPT_SHORT_L2", tasks["HULL"]["includingUpstreamGaps"])
        self.assertNotIn("STEEL_RECEIPT_SHORT_L2", tasks["PLATE"]["includingUpstreamGaps"])

    def test_effective_arrival_never_overrides_local_evidence(self):
        doc = load_json(BLOCKS)
        doc["lots"][0]["arrival_min"] = 180
        doc["lots"][1]["arrival_min"] = None
        replay = block_plan(doc, {}, steel_arrivals={"L1": 150, "L2": 10})
        self.assertEqual(replay["stock"]["L1"]["arrival_min"], 180)
        self.assertIsNone(replay["stock"]["L2"]["arrival_min"])
        self.assertIsNone(replay["baseline"]["completion_min"])
        with self.assertRaises(ConfigError):
            block_plan(doc, {}, steel_arrivals={"L1": 0, "L3": 90})

    def test_land_orders_hold_only_the_related_downstream_branch(self):
        doc = load_json(CASE)
        doc["products"]["PROFILE"]["receipt"] = "MISSING"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "flow.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            mansion = build_plan("mansion", steel_case=path)
            bunker = build_plan("bunker", steel_case=path)
        rows = {t["key"]: t for t in mansion["tasks"]}
        self.assertIn("STEEL_RECEIPT_SHORT_PROFILE", rows["LEVEL-1"]["includingUpstreamGaps"])
        self.assertNotIn("STEEL_RECEIPT_SHORT_PROFILE", rows["FOUND"]["includingUpstreamGaps"])
        self.assertEqual(bunker["details"]["steelFlow"]["routes"]["ore"]["receivedTotal_kg"], 2300)
        self.assertFalse(mansion["manufacturingRelease"] or bunker["constructionAuthorized"])

    def test_strict_inputs_immutability_and_failed_cli_preserves_report(self):
        for edit in (
            lambda d: d["routes"]["ore"].update(oreMetalFraction_ppm=0),
            lambda d: d["routes"]["scrap"].update(feedLimit_kg=True),
            lambda d: d["landOrders_kg"]["bunker"].update(PLATE=1),
            lambda d: d["products"]["REBAR"].update(receipt="ACCEPTED"),
            lambda d: d.update(mineCoordinates=[0.1,0.2]),
        ):
            doc = load_json(CASE)
            edit(doc)
            with self.assertRaises(ConfigError):
                forecast(doc)
        with self.assertRaises(ConfigError):
            build_plan("cruise", steel_case=CASE)
        with tempfile.TemporaryDirectory() as folder:
            args = ["build-plan", "--project", "cruise", "--block-plan", str(BLOCKS), "--steel", "scrap",
                    "--steel-flow", str(CASE), "--output-dir", folder, "--json"]
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(cli.main(args), 0)
            path = Path(folder) / "result.json"
            plan = json.loads(stream.getvalue())
            self.assertEqual(plan["details"]["blockPlan"]["baseline"]["completion_min"], 1012)
            self.assertFalse(plan["launchAuthorized"])
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main([*args, "--without", "INVALID"]), 2)
            self.assertEqual(path.read_text(encoding="utf-8"), stream.getvalue())

    def test_browser_baseline_reuses_cli_results(self):
        for project in ("bunker", "mansion", "cruise"):
            plan = build_plan(project, blocks=BLOCKS if project == "cruise" else None, steel_case=CASE)
            ui = build_plan_explorer._steel_cases(project)
            self.assertEqual(ui["matched"]["routes"], plan["details"]["steelFlow"]["routes"])
            if project == "cruise":
                self.assertEqual(ui["matched"]["yard"]["ore"]["completion_min"],
                                 plan["details"]["blockPlan"]["baseline"]["completion_min"])
                self.assertEqual(ui["missing"]["yard"]["ore"]["stagesRun"], ["PLATE"])

# SPDX-License-Identifier: Apache-2.0
"""Capacity, equivalent-work eligibility and repeated excavation cash accounting."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.earthwork_costs import price_runs
from open_construction_equipment.resources import default_data_root


EXAMPLES = default_data_root() / "examples/earthworks"
COSTS = EXAMPLES / "synthetic-earthwork-costs.json"
MISSION = EXAMPLES / "synthetic-native-mission.json"
SUPPORT = EXAMPLES / "synthetic-temporary-works.json"


class EarthworkCostTests(unittest.TestCase):
    def study(self, *, costs=None, support=None, mission=None, **options):
        with TemporaryDirectory() as directory:
            files = {}
            for name, document, baseline in (("earthwork_cost_case", costs, COSTS), ("temporary_case", support, SUPPORT),
                                              ("mission_case", mission, MISSION)):
                path = baseline
                if document is not None:
                    path = Path(directory) / (name + ".json")
                    path.write_text(json.dumps(document), encoding="utf-8")
                files[name] = path
            plan = build_plan(**({"earthworks": "levelled", "haulers": 3} | files | options))
        return plan["details"]["earthworks"]

    def test_completed_bunker_equipment_and_energy(self):
        study = self.study()
        costs = study["costStudy"]
        one, two, three, four, five, six = costs["candidates"]
        self.assertEqual(costs["lowestCostHaulers"], [3])
        self.assertEqual(costs["lowestCampaign_cents"], 503432)
        self.assertFalse(one["eligible"])
        self.assertEqual(one["returnedTrips"], 137)
        self.assertIn("HAULER_ENERGY_SHORT", one["reasons"])
        self.assertIsNone(one["bestCampaign_cents"])
        self.assertEqual([row["elapsed_s"] for row in (two, three, four, five, six)],
                         [24796, 18888, 18832, 18832, 18832])
        self.assertTrue(all(row["returnedTrips"] == 215 for row in (two, three, four, five, six)))
        self.assertEqual(study["demand"]["separateLotTrips"], 211)
        terms = three["costTerms"]
        self.assertAlmostEqual(terms["mobileRecharge_kWh"], 116 / (.96 * .96))
        self.assertAlmostEqual(terms["pump_kWh"], 7.72609722222)
        self.assertEqual(terms["electricity_cents"], 2405)
        self.assertEqual(terms["assets"]["excavator"]["active_s"], 17752)
        self.assertEqual(terms["assets"]["hauler"]["active_s"], 30100)
        self.assertEqual(terms["assets"]["hauler"]["onsite_s"], 56664)
        self.assertEqual(terms["assets"]["hauler"]["rentalBill_s_perUnit"], 21600)
        self.assertTrue(all(0 < shuttle < assigned < 18888 for shuttle, assigned in
                            zip(terms["haulerShuttle_s_byUnit"], terms["haulerAssigned_s_byUnit"], strict=True)))
        self.assertIsNone(costs["projectCost_usd"])
        self.assertIsNone(costs["automationSavings_usd"])
        self.assertFalse(costs["procurementAuthorized"] or costs["physicalValidationPerformed"])

    def test_repeated_mixed_acquisition_and_service_limit(self):
        costs = self.study(repeats=100)["costStudy"]
        winner = costs["candidates"][2]
        self.assertEqual(costs["lowestCampaign_cents"], 47954300)
        self.assertEqual(winner["selectedAssets"]["excavator"]["mode"], "RENT")
        self.assertEqual(winner["selectedAssets"]["hauler"]["mode"], "OWN")
        self.assertEqual(winner["selectedAssets"]["temporaryWorks"]["mode"], "OWN")
        self.assertEqual(winner["costTerms"]["assets"]["hauler"]["firstOwnedAtMostRental_runs"], 100)
        self.assertEqual(winner["costTerms"]["assets"]["temporaryWorks"]["firstOwnedAtMostRental_runs"], 74)
        self.assertEqual(price_runs(winner, 99)["selectedAssets"]["hauler"]["mode"], "RENT")
        self.assertEqual(price_runs(winner, 1000)["selectedAssets"]["hauler"]["mode"], "RENT")
        self.assertIsNone(price_runs(winner, 1000)["selectedAssets"]["hauler"]["owned_cents"])
        self.assertEqual(winner["avgPerCompletedRun_usd"], 4795.43)

    def test_noncompleted_event_and_all_receipts_without_final_return_are_unpriced(self):
        support = load_json(SUPPORT)
        support["standby"]["source"] = support["duty"]["source"]
        costs = self.study(support=support)["costStudy"]
        self.assertEqual(costs["lowestCostHaulers"], [])
        self.assertIsNone(costs["lowestCampaign_cents"])
        self.assertTrue(all(row["costTerms"] is None for row in costs["candidates"]))
        mission = load_json(MISSION)
        mission["faults"] = [{"transfer": 215, "event": "returned", "kind": "return-unconfirmed"}]
        report = self.study(mission=mission)
        self.assertEqual(report["mission"]["confirmedTrips"], 215)
        self.assertEqual(report["mission"]["returnedTrips"], 214)
        self.assertIsNone(report["costStudy"]["candidates"][2]["bestCampaign_cents"])
        self.assertIsNone(self.study(missing_receipt=5)["costStudy"]["lowestCampaign_cents"])

    def test_clock_constraint_and_independent_trials(self):
        rates = load_json(COSTS)
        rates["latestReturn_s"] = 18850
        report = self.study(costs=rates, haulers=2)["costStudy"]
        self.assertEqual(report["lowestCostHaulers"], [4])
        self.assertEqual(report["candidates"][2]["reasons"], ["MISSES_LATEST_RETURN"])
        self.assertEqual(report, self.study(costs=rates, haulers=6)["costStudy"])

    def test_ties_and_stable_sorting(self):
        rates = load_json(COSTS)
        rates["haulerCounts"] = [6, 4, 5]
        for role in rates["assets"].values():
            for field in role:
                if field.endswith("_cents") or "_cents_" in field:
                    role[field] = 0
        comparison = self.study(costs=rates)["costStudy"]
        self.assertEqual(comparison["lowestCostHaulers"], [4, 5, 6])
        self.assertTrue(all(r["selectedAssets"]["hauler"]["mode"] == "RENT" for r in comparison["candidates"]))

    def test_cost_inputs_match_linked_equipment_and_mission(self):
        rates = load_json(COSTS)
        rates["energyCases"]["hauler"] = "DW15e"
        with self.assertRaisesRegex(ConfigError, "match the mission revision"):
            self.study(costs=rates)
        rates = load_json(COSTS)
        rates["haulerCounts"] = [2, 2]
        with self.assertRaisesRegex(ConfigError, "duplicate"):
            self.study(costs=rates)
        with self.assertRaisesRegex(ConfigError, "require the temporary works mission"):
            build_plan(earthwork_cost_case=COSTS)
        result = self.study(without=("DEWATER",))["costStudy"]
        self.assertFalse(result["lowestCostHaulers"])
        self.assertTrue(all("DEWATER" in row["reasons"] for row in result["candidates"]))

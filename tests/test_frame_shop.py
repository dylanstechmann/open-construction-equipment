# SPDX-License-Identifier: Apache-2.0
"""Regression coverage for steel section allocation and staged storey custody."""

import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.frame_cuts import allocate
from open_construction_equipment.frame_shop import frame_shop
from open_construction_equipment.resources import default_data_root


ROOT = default_data_root() / "examples"
MANSION = ROOT / "mansion"
FRAME = MANSION / "synthetic-frame-shop.json"
RECEIPT = {"product": "PROFILE", "received_kg": 14500, "usableArrival_min": 180}


class CutAllocationTests(unittest.TestCase):
    def test_exact_search_avoids_greedy_fragmentation(self):
        demand = dict(zip("abcdef", [6, 5, 3, 2, 2, 2], strict=True))
        plan = allocate(demand, [("A", 10), ("B", 10)], 0, 0)
        self.assertEqual(plan["state"], "OPTIMAL")
        self.assertEqual([sum(demand[k] for k in members) for members in plan["patterns"].values()], [10, 10])

    def test_stock_size_compatible_across_whole_cut_list(self):
        result = allocate({"a": 5, "b": 8, "c": 7}, [("A", 8), ("B", 12)], 0, 0)
        self.assertEqual(result["state"], "OPTIMAL")
        self.assertEqual(result["patterns"], {"A": ["b"], "B": ["c", "a"]})

    def test_kerf_exact_prepared_end_and_subkerf_gap(self):
        self.assertEqual(allocate({"a": 5, "b": 6}, [("A", 17)], 2, 2)["patterns"], {"A": ["b", "a"]})
        self.assertEqual(allocate({"a": 6}, [("A", 11)], 2, 2)["state"], "INFEASIBLE")
        self.assertEqual(allocate({"a": 6}, [("A", 12)], 2, 2)["state"], "OPTIMAL")

    def test_budget_distinguishes_unresolved_from_infeasible_and_found(self):
        stock = [("A", 7), ("B", 9)]
        self.assertEqual(allocate({"a": 5}, stock, 0, 0, budget=1)["state"], "UNRESOLVED")
        result = allocate({"a": 5}, stock, 0, 0, budget=2)
        self.assertEqual(result["state"], "FEASIBLE_UNPROVEN")
        self.assertEqual(result["patterns"], {"A": ["a"]})
        self.assertEqual(allocate({"a": 10}, stock, 0, 0)["state"], "INFEASIBLE")


class FrameShopTests(unittest.TestCase):
    def result(self, document=None, receipt=RECEIPT):
        return frame_shop(load_json(FRAME) if document is None else document, 3,
                          profile_receipt=receipt, shop_reasons=[], site_reasons=[], reviews={})

    def plan(self, **kwargs):
        inputs = {"foundation": MANSION / "synthetic-foundation.json",
                  "ground_case": MANSION / "synthetic-ground-matched.json",
                  "concrete_case": ROOT / "concrete/synthetic-mansion.json",
                  "steel_case": ROOT / "supply/synthetic-steel-flow.json",
                  "frame_case": FRAME, "site_case": "A"}
        return build_plan("mansion", **(inputs | kwargs))

    def test_matched_stock_and_parts_conserve_length_and_custody(self):
        plan = self.plan()
        result = plan["details"]["frameShop"]
        self.assertEqual((result["openedStock_kg"], result["oneNewBarPerMember_kg"]), (2025, 3672))
        self.assertEqual((result["siteReplay"]["placedStoreys"], result["siteReplay"]["reviewedStoreys"]), (3, 3))
        self.assertEqual(len(result["cutting"]), 9)
        self.assertTrue(all(row["state"] == "OPTIMAL" for row in result["optimization"].values()))
        self.assertTrue(any(len({result["members"][key]["storey"] for key in row["members"]}) > 1
                            for row in result["cutting"]))
        for row in result["cutting"]:
            parts = sum(result["members"][key]["length_mm"] for key in row["members"])
            self.assertEqual(parts + sum(row[k] for k in ("trim_mm", "kerf_mm", "reusableTail_mm", "scrapTail_mm")),
                             row["stock_mm"])
            self.assertEqual(row["trim_mm"], 20)
        for row in result["lengthBalance"].values():
            self.assertEqual(row["input_mm"],
                             sum(value for key, value in row.items() if key.endswith("_mm") and key != "input_mm"))
        self.assertFalse(result["physicalStartAllowed"] or result["structuralRelease"] or result["automaticRestart"])
        self.assertFalse(plan["constructionAuthorized"])

    def test_stock_can_start_no_earlier_than_linked_profile_arrival(self):
        result = self.result(receipt={**RECEIPT, "usableArrival_min": 720})
        self.assertEqual(result["cutting"][0]["sawStart_min"], 720)
        self.assertGreater(result["kits"][1]["ready_min"], 720)
        for receipt, reason in ((None, "PROFILE_SOURCE_RECEIPT_UNCONFIRMED"),
                                ({**RECEIPT, "product": "PLATE"}, "PROFILE_SOURCE_RECEIPT_UNCONFIRMED"),
                                ({**RECEIPT, "received_kg": 2900}, "PROFILE_RECEIPT_MASS_OVERALLOCATED")):
            with self.subTest(receipt=receipt):
                held = self.result(receipt=receipt)
                self.assertEqual(held["shopBlockers"], [reason])
                self.assertEqual(held["cutting"], [])

    def test_local_receipts_and_equipment_envelopes_are_independent(self):
        doc = load_json(FRAME)
        doc["stock"][1]["receipt"]["heat"] = "H9"
        doc["shop"]["maxStockLength_mm"] = 6000
        result = self.result(doc)
        self.assertEqual(result["stockExclusions"]["S2/1"], "LOCAL_STOCK_IDENTITY_MISMATCH")
        self.assertEqual(result["stockExclusions"]["S4/1"], "SAW_STOCK_ENVELOPE")
        self.assertGreaterEqual(result["completeCutListThroughStorey"], 1)
        self.assertLess(result["completeCutListThroughStorey"], 3)
        self.assertEqual(result["siteReplay"]["reviewedStoreys"], result["completeCutListThroughStorey"])
        future = result["nextUnplannedStorey"]
        self.assertEqual(future["storey"], result["completeCutListThroughStorey"] + 1)
        self.assertIn("COMPATIBLE_STOCK_SHORT_P1", future["reasons"])
        doc["shop"]["maxDrillLength_mm"] = 3000
        self.assertIn("DRILL_ENVELOPE_M3", self.result(doc)["nextUnplannedStorey"]["reasons"])

    def test_quarantine_preserves_other_cut_members_and_prior_storey(self):
        doc = load_json(FRAME)
        doc["members"][7]["inspection"]["length_mm"] += 3
        result = self.result(doc)
        self.assertEqual(result["members"]["M8"]["state"], "QUARANTINED")
        self.assertEqual(result["lengthBalance"]["P1"]["quarantined_mm"], doc["members"][7]["length_mm"])
        self.assertEqual(result["completeCutListThroughStorey"], 3)
        self.assertEqual(result["kits"][3]["state"], "INSPECTED")
        self.assertEqual(result["siteReplay"]["reviewedStoreys"], 1)
        self.assertEqual(result["siteReplay"]["hold"], {"task": "LEVEL-2", "reasons": ["MEMBER_MEASUREMENT_OUTSIDE_INPUT"]})

    def test_delivery_and_connection_bind_storey_revision_and_members(self):
        doc = load_json(FRAME)
        doc["siteRecords"][1]["delivery"]["members"].pop()
        result = self.result(doc)
        self.assertEqual(result["siteReplay"]["hold"]["reasons"], ["DELIVERY_RECORD_MISMATCH"])
        self.assertEqual(result["siteReplay"]["placedStoreys"], 1)
        doc = load_json(FRAME)
        doc["siteRecords"][1]["connection"]["revision"] = "SIM-OBSOLETE"
        result = self.result(doc)
        self.assertEqual(result["siteReplay"]["hold"], {"task": "CHECK-2", "reasons": ["CONNECTION_RECORD_MISMATCH"]})
        self.assertEqual(result["siteReplay"]["placedStoreys"], 2)
        self.assertEqual(result["siteReplay"]["reviewedStoreys"], 1)

    def test_later_ground_hold_does_not_erase_earlier_work(self):
        plan = self.plan(ground_case=MANSION / "synthetic-ground.json")
        result = plan["details"]["frameShop"]
        self.assertEqual(result["siteReplay"]["hold"], {"task": "CHECK-2", "reasons": ["DIFFERENTIAL_UNCERTAIN"]})
        self.assertEqual((result["siteReplay"]["placedStoreys"], result["siteReplay"]["reviewedStoreys"]), (2, 1))
        tasks = {row["key"]: row for row in plan["tasks"]}
        self.assertEqual(tasks["FRAME"]["includingUpstreamGaps"], [])
        self.assertIn("DIFFERENTIAL_UNCERTAIN", tasks["LEVEL-3"]["includingUpstreamGaps"])

    def test_missing_inputs_and_plant_hold_only_dependent_stages(self):
        for params, reason in (({"concrete_case": None}, "FOUNDATION_CONCRETE_REVIEW_UNCONFIRMED"),
                               ({"ground_case": None}, "STAGED_GROUND_MONITORING_MISSING"),
                               ({"without": ("FRAME-BRACE",)}, "FRAME-BRACE")):
            with self.subTest(params=params):
                run = self.plan(**params)["details"]["frameShop"]
                self.assertEqual(run["completeCutListThroughStorey"], 3)
                self.assertIn(reason, run["siteReplay"]["hold"]["reasons"])
                self.assertEqual(run["siteReplay"]["placedStoreys"], 0)
        for params, reason in (({"without": ("FRAME-SAW",)}, "FRAME-SAW"),
                               ({"steel_case": None}, "PROFILE_SOURCE_RECEIPT_UNCONFIRMED")):
            with self.subTest(params=params):
                run = self.plan(**params)["details"]["frameShop"]
                self.assertIn(reason, run["shopBlockers"])
                self.assertEqual(run["openedStock_kg"], 0)

    def test_rejected_foundation_quality_blocks_site_and_preserves_shop(self):
        doc = load_json(ROOT / "concrete/synthetic-mansion.json")
        doc["loads"][1]["qualityReceipt"] = "REJECTED"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "concrete.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            run = self.plan(concrete_case=path)["details"]["frameShop"]
        self.assertEqual(run["completeCutListThroughStorey"], 3)
        self.assertEqual(run["siteReplay"]["placedStoreys"], 0)
        self.assertIn("CONCRETE_QUALITY_RECEIPT_REJECTED", run["siteReplay"]["hold"]["reasons"])

    def test_non_mansion_or_non_synthetic_inputs_rejected(self):
        with self.assertRaises(ConfigError):
            build_plan("bunker", frame_case=FRAME)
        doc = load_json(FRAME)
        doc["synthetic"] = False
        with self.assertRaises(ConfigError):
            self.result(doc)

# SPDX-License-Identifier: Apache-2.0
"""Geometry, plate inventory and block custody from received sheets."""

from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.plate_nesting import Rectangle, place_blanks
from open_construction_equipment.resources import default_data_root
from open_construction_equipment.shipyard import block_plan


ROOT = default_data_root() / "examples"
YARD = ROOT / "shipyard"
SUPPLY = ROOT / "supply/synthetic-steel-flow.json"


def fixture(project, topic):
    return YARD / f"synthetic-{project}-{topic}.json"


def ledger(run):
    return {row["id"]: row for row in run["baseline"]["ledger"]}


class PlateShopTests(unittest.TestCase):
    def plan(self, project="cruise", case=None, **options):
        inputs = {"blocks": fixture(project, "blocks"), "steel_case": SUPPLY,
                  "plate_case": fixture(project, "plate-shop"), "dock_handling_case": fixture(project, "handling"),
                  "float_case": fixture(project, "float-out")} | options
        if case is None:
            return build_plan(project, **inputs)["details"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plate.json"
            path.write_text(json.dumps(case), encoding="utf-8")
            return build_plan(project, **(inputs | {"plate_case": path}))["details"]

    def test_nominal_stock_cut_sequence_and_hull_consistency(self):
        for project, count, limit, kg, net, end, afloat_kg in (
            ("yacht", 3, 4, 12000, 9600, 785, 4585950),
            ("cruise", 6, 8, 24000, 20100, 1139, 70329330),
        ):
            with self.subTest(project=project):
                details = self.plan(project)
                report = details["blockPlan"]
                plates = report["plateShop"]
                events = ledger(report)
                self.assertEqual((report["baseline"]["erectedBlocks"], report["baseline"]["completion_min"]), (count, end))
                self.assertEqual(len(plates["sheets"]), limit)
                self.assertEqual(sum(row["stage"] == "CUT" for row in events.values()), limit)
                self.assertEqual(plates["issuedStock_kg"], kg)
                self.assertEqual(plates["materialBalance"]["L1"]["usableBlank_g"], net * 1000)
                self.assertEqual(report["baseline"]["materialBalance"]["L1"]["consumedInReplay_kg"], kg)
                self.assertEqual(details["floatOut"]["state"], "SIMULATED_QUAY_HANDOFF")
                self.assertEqual(details["floatOut"]["totals"]["mass_kg"], afloat_kg)
                self.assertFalse(plates["physicalFabricationAllowed"] or plates["weldAcceptancePerformed"])
                for block, kit in plates["kits"].items():
                    for sheet in kit["sheets"]:
                        self.assertLessEqual(events[sheet + "/CUT"]["end_min"], events[block + "/PLATE"]["start_min"])
                self.assertGreater(len({plates["blanks"][key]["block"] for key in plates["sheets"]["S2"]["blanks"]}), 1)
                balances = plates["materialBalance"]["L1"]
                self.assertEqual(kg * 1000, sum(balances[k] for k in ("usableBlank_g", "quarantinedBlank_g",
                                                                      "trim_g", "otherResidual_g")))

    def test_each_blank_is_in_bounds_separated_and_matches_net_block_mass(self):
        report = self.plan()["blockPlan"]
        shop = report["plateShop"]
        edge, gap = (shop["equipmentInputs"][key] for key in ("edgeTrim_mm", "gap_mm"))
        totals = Counter()
        for sheet in shop["sheets"].values():
            blanks = [shop["blanks"][part] for part in sheet["blanks"]]
            for p in blanks:
                self.assertGreaterEqual(min(p["x_mm"], p["y_mm"]), edge)
                self.assertLessEqual(p["x_mm"] + p["length_mm"] + edge, sheet["length_mm"])
                self.assertLessEqual(p["y_mm"] + p["width_mm"] + edge, sheet["width_mm"])
                totals[p["block"]] += p["mass_g"]
            for left, right in combinations(blanks, 2):
                self.assertTrue(any(
                    left[axis] + left[size] + gap <= right[axis] or right[axis] + right[size] + gap <= left[axis]
                    for axis, size in (("x_mm", "length_mm"), ("y_mm", "width_mm"))))
        for block, row in report["blocks"].items():
            self.assertEqual(totals[block], sum(a["mass_kg"] * 1000 for a in row["allocatedStock"] if a["kind"] == "PLATE"))

    def test_rejected_shared_blank_preserves_other_kits_and_closes_cut_mass(self):
        doc = load_json(fixture("cruise", "plate-shop"))
        doc["blanks"][4]["inspection"]["result"] = "REJECTED"
        plan = self.plan(case=doc)
        report = plan["blockPlan"]
        rows = ledger(report)
        self.assertEqual(rows["S2/CUT"]["state"], "REPLAYED")
        self.assertEqual(rows["B1/HULL"]["state"], "REPLAYED")
        self.assertEqual(rows["B2/PLATE"]["reasons"], ["CUT_INSPECTION_REJECTED_P5"])
        self.assertEqual(rows["B3/SURVEY"]["state"], "REPLAYED")
        shop = report["plateShop"]
        self.assertEqual(shop["issuedStock_kg"], 24000)
        self.assertEqual(shop["materialBalance"]["L1"]["quarantinedBlank_g"], 250000)
        self.assertEqual(report["baseline"]["materialBalance"]["L2"]["reservedUnspent_kg"], 1200)
        self.assertEqual(plan["floatOut"]["hold"]["stage"], "PREFLOOD")

    def test_receipt_and_cutter_limits_hold_the_affected_stage(self):
        doc = load_json(fixture("cruise", "plate-shop"))
        doc["equipment"]["maxWidth_mm"] = 2400
        run = self.plan(case=doc)["blockPlan"]
        shop = run["plateShop"]
        self.assertEqual(shop["issuedStock_kg"], 0)
        self.assertEqual(shop["sheetExclusions"]["S1"], "CUTTER_SHEET_ENVELOPE")
        self.assertEqual(ledger(run)["B1/PLATE"]["reasons"], ["NO_ELIGIBLE_SHEET_L1"])
        source = load_json(SUPPLY)
        source["products"]["PLATE"]["receipt"] = "MISSING"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "steel.json"
            path.write_text(json.dumps(source), encoding="utf-8")
            run = self.plan(steel_case=path)["blockPlan"]
        self.assertEqual(run["plateShop"]["issuedStock_kg"], 0)
        self.assertEqual(run["plateShop"]["sheetExclusions"]["S1"], "PARENT_OR_LOCAL_STOCK_UNRECEIVED")
        run = self.plan(without=("PLATE-INFEED",))["blockPlan"]
        self.assertEqual(run["plateShop"]["issuedStock_kg"], 0)
        self.assertEqual(ledger(run)["S1/CUT"]["reasons"], ["UNAVAILABLE_PLATE-INFEED"])

    def test_latest_receipt_and_rows_reorder_deterministically(self):
        data = load_json(fixture("cruise", "blocks"))
        doc = load_json(fixture("cruise", "plate-shop"))
        arrival = {"L1": 650, "L2": 180}
        report = block_plan(data, {}, steel_arrivals=arrival, plate_case=doc)
        rows = ledger(report)
        self.assertEqual(rows["S1/CUT"]["start_min"], 650)
        self.assertGreater(rows["B1/PLATE"]["start_min"], 650)
        for key in ("sheets", "blanks"):
            doc[key].reverse()
        self.assertEqual(report, block_plan(data, {}, steel_arrivals=arrival, plate_case=doc))

    def test_rejects_double_counted_input_mismatched_mass_and_unlinked_receipts(self):
        doc = load_json(fixture("cruise", "plate-shop"))
        data = load_json(fixture("cruise", "blocks"))
        with self.assertRaisesRegex(ConfigError, "linked steel arrivals"):
            block_plan(data, {}, plate_case=doc)
        doc["sheets"].append({"id": "S9", **{k: v for k, v in doc["sheets"][0].items() if k != "id"}})
        with self.assertRaisesRegex(ConfigError, "exceed the parent plate lot"):
            self.plan(case=doc)
        doc["sheets"].pop()
        doc["blanks"][0]["length_mm"] += 100
        with self.assertRaisesRegex(ConfigError, "must equal"):
            self.plan(case=doc)

    def test_rotation_is_explicit_and_failed_kit_has_no_partial_stock_reservation(self):
        free = {"S1": (Rectangle(0, 0, 12, 7),)}
        demand = [(("S1",), "P1")]
        placed, _, missed = place_blanks(demand, free, {"P1": (4, 9, True)}, {"S1": 0}, set(), 1)
        self.assertIsNone(missed)
        self.assertTrue(placed[0]["rotated"])
        placed, remaining, missed = place_blanks(
            demand + [(("S1",), "P2")], free, {"P1": (4, 9, True), "P2": (12, 7, False)}, {"S1": 0}, set(), 1)
        self.assertEqual((placed, missed, remaining), ([], "P2", free))

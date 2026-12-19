# SPDX-License-Identifier: Apache-2.0
"""Closed backfill inventory, equipment access and independent restoration evidence."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.resources import default_data_root


ROOT = default_data_root() / "examples"
DIRECTORY = ROOT / "earthworks"
CASE = DIRECTORY / "synthetic-backfill.json"
CONCRETE = ROOT / "concrete/synthetic-bunker.json"
MISSION = DIRECTORY / "synthetic-native-mission.json"
SUPPORT = DIRECTORY / "synthetic-temporary-works.json"


class BackfillTests(unittest.TestCase):
    def plan(self, case=None, *, concrete=None, mission=None, **options):
        with TemporaryDirectory() as directory:
            inputs = {"earthworks": "levelled", "haulers": 3, "mission_case": MISSION,
                      "temporary_case": SUPPORT, "concrete_case": CONCRETE, "backfill_case": CASE}
            for name, data in (("backfill_case", case), ("concrete_case", concrete), ("mission_case", mission)):
                if data is not None:
                    file = Path(directory) / (name + ".json")
                    file.write_text(json.dumps(data), encoding="utf-8")
                    inputs[name] = file
            return build_plan(**(inputs | options))

    def report(self, case=None, **options):
        return self.plan(case, **options)["details"]["backfill"]

    def balance(self, run):
        stock = run["stockpile"]
        self.assertEqual(stock["dryBasis_g"], sum(stock[key] for key in
                                                 ("retainedUsable_g", "screenRejected_g", "unprocessed_g")))
        self.assertEqual(sum(run["balance"]["reclaim"].values()), stock["retainedUsable_g"])
        self.assertEqual(sum(run["balance"]["borrow"].values()), run["borrow"]["matchedDry_g"])

    def test_reuse_with_borrow_and_geometry_derived_from_enclosure(self):
        report = self.report()
        self.assertEqual(report["state"], "SIMULATED_REVIEWS_COMPLETE")
        self.assertEqual(report["stockpile"]["confirmedLoose_cm3"], 79218750)
        self.assertEqual(report["stockpile"]["dryBasis_g"], 102690972)
        self.assertEqual(report["balance"]["reclaim"]["reviewed_g"], 92421874)
        self.assertEqual(report["balance"]["borrow"]["reviewed_g"], 9104876)
        self.assertEqual(report["reviewedVolume_cm3"], 57037500)
        self.assertEqual(sum(lift["volume_cm3"] for lift in report["lifts"] if lift["zone"] == "SIDE"), 42037500)
        self.assertEqual(sum(lift["volume_cm3"] for lift in report["lifts"] if lift["zone"] == "COVER"), 15000000)
        self.assertEqual(report["conditionedDryPayload_g"], 923000)
        self.assertEqual(report["coverEquipment"]["M1"]["coverageWork_s"], 2168)
        self.assertEqual(report["coverEquipment"]["M2"]["coverageWork_s"], 778)
        self.assertEqual(len(report["lifts"]), 14)
        self.assertEqual(report["lifts"][0]["coverage"]["traverses"], 24)
        self.assertFalse(report["materialReuseApproved"] or report["physicalBackfillAllowed"] or report["automaticRestart"])
        self.balance(report)

    def test_low_density_holds_after_placement_with_mass_intact(self):
        case = load_json(CASE)
        case["lifts"][2]["tests"][1]["wetDensity_kg_m3"] -= 150
        plan = self.plan(case)
        run = plan["details"]["backfill"]
        self.assertEqual(run["hold"]["phase"], "PLACED_REVIEW_HELD")
        self.assertEqual(run["hold"]["lift"], "L3")
        self.assertEqual(run["hold"]["reasons"], ["DRY_DENSITY_BELOW_INPUT_S2"])
        self.assertEqual(run["reviewedVolume_cm3"], 7125000)
        self.assertEqual(run["balance"]["reclaim"]["placedPending_g"], 6341250)
        self.assertEqual(run["lifts"][3]["state"], "NOT_REACHED")
        self.balance(run)
        tasks = {row["key"]: row for row in plan["tasks"]}
        issue = "BACKFILL_DRY_DENSITY_BELOW_INPUT_S2"
        self.assertIn(issue, tasks["BW-018"]["includingUpstreamGaps"])
        self.assertNotIn(issue, tasks["BW-017"]["includingUpstreamGaps"])
        self.assertEqual(len(plan["details"]["humanGates"]), 15)

    def test_missing_delivery_is_in_doubt_and_no_density_test_executed(self):
        case = load_json(CASE)
        case["lifts"][0]["delivery"] = None
        report = self.report(case)
        self.assertEqual(report["hold"]["phase"], "DELIVERY_HELD")
        self.assertEqual(report["balance"]["reclaim"]["inDoubt_g"], 6341250)
        self.assertEqual(report["balance"]["reclaim"]["reviewed_g"], 0)
        self.assertNotIn("measurements", report["lifts"][0])
        self.balance(report)

    def test_cure_and_barrier_hold_after_concurrent_screening(self):
        case = load_json(CASE)
        case["barrier"]["drainage"] = "REJECTED"
        report = self.report(case)
        self.assertEqual(report["hold"]["task"], "BW-015")
        self.assertEqual(report["reviewedVolume_cm3"], 0)
        self.assertEqual(report["balance"]["reclaim"]["available_g"], 92421874)
        case = load_json(CASE)
        case["cure"]["loads"]["C3"] += 1
        self.assertEqual(self.report(case)["hold"]["reasons"], ["CURE_RECORD_MISMATCH"])
        bad = load_json(CONCRETE)
        bad["loads"][-1]["qualityReceipt"] = "REJECTED"
        self.assertEqual(self.report(concrete=bad)["hold"]["reasons"], ["CONCRETE_REVIEW_UNCONFIRMED"])
        self.assertEqual(self.report(without=("SEAL",))["hold"]["task"], "BW-015")

    def test_full_coverage_still_requires_matching_field_evidence(self):
        case = load_json(CASE)
        case["lifts"][0]["tests"].pop()
        report = self.report(case)
        self.assertEqual(report["hold"]["reasons"], ["FIELD_TEST_MISSING_S4"])
        self.assertEqual(report["lifts"][0]["coverage"]["traverses"], 24)
        case = load_json(CASE)
        case["lifts"][0]["coverage"]["traverses"] += 1
        report = self.report(case)
        self.assertEqual(report["hold"]["reasons"], ["COVERAGE_RECORD_MISMATCH"])
        self.assertEqual(report["lifts"][0]["measurements"], [])

    def test_wide_machine_and_missing_borrow_hold_before_dispatch(self):
        case = load_json(CASE)
        case["selected"]["SIDE"] = "M2"
        report = self.report(case)
        self.assertEqual(report["hold"]["reasons"], ["COMPACTOR_ACCESS_WIDTH"])
        self.assertEqual(report["balance"]["reclaim"]["available_g"], 92421874)
        self.assertIn("OCE-COMP-01", self.report(without=("OCE-COMP-01",))["hold"]["reasons"])
        case = load_json(CASE)
        case["borrow"]["receipt"] = None
        report = self.report(case)
        self.assertEqual(report["hold"]["lift"], "L14")
        self.assertIn("SUITABLE_DRY_STOCK_SHORT", report["hold"]["reasons"])
        self.assertEqual(report["reviewedVolume_cm3"], 49537500)
        self.balance(report)

    def test_failed_final_return_preserves_receipts_without_screening(self):
        mission = load_json(MISSION)
        mission["faults"] = [{"transfer": 215, "event": "returned", "kind": "return-unconfirmed"}]
        report = self.report(mission=mission)
        self.assertEqual(report["stockpile"]["confirmedLoose_cm3"], 79218750)
        self.assertEqual(report["stockpile"]["unprocessed_g"], 102690972)
        self.assertEqual(report["balance"]["reclaim"]["available_g"], 0)
        self.assertEqual(report["hold"]["reasons"], ["EARTHWORK_CUSTODY_UNCONFIRMED"])
        self.balance(report)

    def test_density_basis_change_and_invalid_lift_totals_hold(self):
        report = self.report(density=2090)
        self.assertEqual(report["stockpile"]["suitabilityIssue"], "STOCKPILE_DENSITY_BASIS_MISMATCH")
        self.assertEqual(report["stockpile"]["retainedUsable_g"], 0)
        self.assertEqual(report["hold"]["reasons"], ["FILL_DELIVERY_MISMATCH"])
        self.assertGreater(report["balance"]["borrow"]["inDoubt_g"], 0)
        case = load_json(CASE)
        case["lifts"][-1]["thickness_mm"] -= 1
        with self.assertRaisesRegex(ConfigError, "nominal side and cover"):
            self.report(case)
        with self.assertRaisesRegex(ConfigError, "staged bunker mission"):
            build_plan(backfill_case=CASE)

# SPDX-License-Identifier: Apache-2.0
"""Synthetic dock reactions, capacity holds and single-berth custody."""

from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.dock_handling import Gantry, _gantry_demands, _split, custody
from open_construction_equipment.resources import default_data_root
from open_construction_equipment.shipyard import block_plan


ROOT = default_data_root()
FOLDER = ROOT / "examples/shipyard"
BLOCKS = FOLDER / "synthetic-cruise-blocks.json"
HANDLING = FOLDER / "synthetic-cruise-handling.json"


class DockHandlingTests(unittest.TestCase):
    def fixture(self, case=None, **kwargs):
        return block_plan(load_json(BLOCKS), {}, dock_case=case if case is not None else load_json(HANDLING),
                          project="cruise", **kwargs)

    def test_split_and_combined_peaks_use_consistent_corners(self):
        gantry = Gantry("SIM-PROXY", F(20), (F(0), F(20)), F(10), 20000, F(10),
                        (5000, 5000), (60000, 60000), 110000, (100500, 100500), True)
        peaks = _gantry_demands((80000, 100000), (F(4), F(6)), (F(0), F(10)),
                                (F(0), F(10)), (2000, 2000), gantry)
        observed = {key: row["maximum_kgEquivalent"] for key, row in peaks.items()}
        self.assertEqual(observed, {"HOIST_A": 62000, "HOIST_B": 62000, "COMBINED": 104000,
                                    "BRIDGE_LEFT": 100500, "BRIDGE_RIGHT": 100500})
        self.assertTrue(peaks["HOIST_A"]["exceeded"] and peaks["HOIST_B"]["exceeded"])
        self.assertFalse(peaks["COMBINED"]["exceeded"] or peaks["BRIDGE_RIGHT"]["exceeded"])
        self.assertEqual(peaks["HOIST_A"]["witness"]["blockCgX_m"], 4.0)
        self.assertEqual(peaks["HOIST_B"]["witness"]["blockCgX_m"], 6.0)
        # Vertical force and first moment about the block origin close exactly.
        left, right = _split(F(120), F(2, 7), (F(-2), F(1)))
        self.assertEqual(left + right, 120)
        self.assertEqual(-2 * left + right, F(240, 7))

    def test_coordination_preserves_default_comparison_and_serializes_the_berth(self):
        cases = (("cruise", 857, 6), ("yacht", 518, 3))
        for project, duration, count in cases:
            with self.subTest(project=project):
                p = build_plan(project, blocks=FOLDER / f"synthetic-{project}-blocks.json",
                               dock_handling_case=FOLDER / f"synthetic-{project}-handling.json")
                detail = p["details"]["blockPlan"]
                dock = detail["dockHandling"]
                self.assertEqual(detail["baseline"]["completion_min"], duration)
                self.assertEqual(dock["custody"]["releasedBlocks"], count)
                ledger = {row["id"]: row for row in detail["baseline"]["ledger"]}
                for left, right in zip(detail["erectionOrder"], detail["erectionOrder"][1:]):
                    self.assertIn(left + "/HULL", ledger[right + "/TRANSFER"]["needs"])
                    self.assertGreaterEqual(ledger[right + "/TRANSFER"]["start_min"], ledger[left + "/HULL"]["end_min"])
                self.assertIsNone(dock["custody"]["berthReservedFor"])
                self.assertFalse(any(dock[name] for name in (
                    "physicalDispatchAllowed", "physicalValidationPerformed", "liftVerified", "automaticRestart",
                )))
                self.assertFalse(p["launchAuthorized"])

    def test_hoist_overload_holds_berth_request_despite_adequate_total(self):
        case = load_json(HANDLING)
        case["equipment"]["gantry"]["hoistLimits_kg"][1] = 3750
        baseline = self.fixture(case)
        dock = baseline["dockHandling"]
        b3 = dock["blocks"]["B3"]
        self.assertEqual(b3["liftReasons"], ["HOIST_B_LIMIT_EXCEEDED"])
        self.assertGreater(b3["lift"]["COMBINED"]["margin_kgEquivalent"], 0)
        self.assertLess(b3["lift"]["HOIST_B"]["margin_kgEquivalent"], 0)
        ledger = {row["id"]: row for row in baseline["baseline"]["ledger"]}
        self.assertEqual(ledger["B3/TRANSFER"]["reasons"], ["BERTH_LIFT_UNAVAILABLE"])
        self.assertEqual(dock["custody"]["releasedBlocks"], 2)
        self.assertIsNone(dock["custody"]["berthReservedFor"])
        self.assertEqual(ledger["B6/COAT"]["state"], "REPLAYED")
        self.assertIsNone(baseline["baseline"]["completion_min"])

    def test_bridge_travel_and_transit_clearance_are_independent(self):
        case = load_json(HANDLING)
        case["equipment"]["gantry"]["endLimits_kg"][1] = 7200
        baseline = self.fixture(case)
        dock = baseline["dockHandling"]["blocks"]
        self.assertFalse(dock["B3"]["liftReasons"])
        b4 = dock["B4"]
        self.assertEqual(b4["liftReasons"], ["BRIDGE_RIGHT_LIMIT_EXCEEDED"])
        end = b4["lift"]["BRIDGE_RIGHT"]
        self.assertEqual(end["witness"]["trolleyA_m"], max(b4["trolleyAPath_m"]))
        case["equipment"]["transporter"]["routeOpening_m"][0] = 3.9
        transfer = self.fixture(case)["dockHandling"]["blocks"]["B1"]["transferReasons"]
        self.assertEqual(transfer, ["TRANSPORT_WIDTH_EXCEEDS_OPENING"])
        case["blocks"][0]["trolleyAPath_m"][1] = 16.0
        row = self.fixture(case)["dockHandling"]["blocks"]["B1"]
        self.assertIn("TROLLEY_TRAVEL_OUTSIDE_WINDOW", row["liftReasons"])
        self.assertEqual(row["lift"], {})

    def test_slack_pick_prohibited_even_with_heavy_rigging(self):
        case = load_json(HANDLING)
        case["blocks"][0]["pickPoints_m"] = [0.15, 1.0]
        b1 = self.fixture(case)["dockHandling"]["blocks"]["B1"]
        self.assertEqual(b1["liftReasons"], ["BLOCK_CG_OUTSIDE_PICKS"])
        self.assertFalse(b1["lift"])

    def test_mass_interval_closes_legacy_limit_loophole(self):
        case = load_json(HANDLING)
        source = load_json(BLOCKS)
        source["handling"]["gantry_kg"] = 6200
        result = block_plan(source, {}, project="cruise", dock_case=case)
        # B6's 6,180 kg nominal lift fits. Its upper bound does not.
        self.assertEqual(result["blocks"]["B6"]["gantryMargin_kg"], 20)
        ledger = {row["id"]: row for row in result["baseline"]["ledger"]}
        self.assertIn("GANTRY_UPPER_MASS_EXCEEDS_INPUT", ledger["B6/HULL"]["reasons"])
        self.assertEqual(ledger["B6/TRANSFER"]["reasons"], ["BERTH_LIFT_UNAVAILABLE"])
        self.assertEqual(result["dockHandling"]["custody"]["releasedBlocks"], 5)

    def test_unconfirmed_arrival_seating_and_release_have_distinct_effects(self):
        for role, stage, terminal, seats in (
            ("DOCK_ARRIVAL", "TRANSFER", "DOCK_ARRIVAL_UNCONFIRMED", 1),
            ("SEATED", "HULL", "SETDOWN_UNCONFIRMED", 1),
            ("UNLOADED_CLEAR", "HULL", "SEATED_RELEASE_UNCONFIRMED", 2),
        ):
            with self.subTest(role=role):
                case = load_json(HANDLING)
                case["blocks"][1]["receipts"][role] = None
                result = self.fixture(case)
                dock = result["dockHandling"]["custody"]
                ledger = {row["id"]: row for row in result["baseline"]["ledger"]}
                self.assertEqual(dock["seatedBlocks"], seats)
                self.assertEqual(dock["releasedBlocks"], 1)
                self.assertEqual(dock["berthReservedFor"], "B2")
                self.assertEqual(dock["blocks"]["B2"]["state"], terminal)
                self.assertEqual(dock["blocks"]["B2"]["receiptStates"][role], "HELD")
                self.assertEqual(ledger["B2/" + stage]["state"], "HOLD_AFTER_WORK")
                self.assertEqual(ledger["B3/TRANSFER"]["state"], "UPSTREAM_HOLD")
                self.assertEqual(ledger["B1-B2/CLOSE"]["state"], "UPSTREAM_HOLD")
                self.assertEqual(ledger["B6/COAT"]["state"], "REPLAYED")
                if role != "UNLOADED_CLEAR":
                    self.assertEqual(dock["blocks"]["B2"]["receiptStates"]["UNLOADED_CLEAR"], "NOT_REACHED")
                self.assertEqual(result["baseline"]["erectedBlocks"], 1)

    def test_identity_mismatch_and_duplicate_receipts_fail_closed(self):
        case = load_json(HANDLING)
        case["blocks"][1]["receipts"]["SEATED"]["block"] = "B1"
        result = self.fixture(case)
        seat = result["dockHandling"]["blocks"]["B2"]["receipts"]["SEATED"]
        self.assertEqual(seat["mismatched"], ["block"])
        self.assertEqual(result["dockHandling"]["custody"]["blocks"]["B2"]["state"], "SETDOWN_UNCONFIRMED")
        case["blocks"][1]["receipts"]["SEATED"]["id"] = case["blocks"][0]["receipts"]["SEATED"]["id"]
        with self.assertRaises(ConfigError):
            self.fixture(case)

        foreign = load_json(FOLDER / "synthetic-yacht-handling.json")
        case = load_json(HANDLING)
        case["blocks"][0]["receipts"]["SEATED"] = foreign["blocks"][0]["receipts"]["SEATED"]
        wrong_project = self.fixture(case)["dockHandling"]
        self.assertEqual(wrong_project["blocks"]["B1"]["receipts"]["SEATED"]["mismatched"], ["project"])
        self.assertEqual(wrong_project["custody"]["seatedBlocks"], 0)

        original = load_json(BLOCKS)
        original["blocks"][0]["allocations"][0]["offset_m"]["x"] = 0.05
        result = block_plan(original, {}, project="cruise", dock_case=load_json(HANDLING))
        b1 = result["dockHandling"]["blocks"]["B1"]
        self.assertEqual(b1["transferReasons"], ["BLOCK_LOAD_IDENTITY_MISMATCH"])
        self.assertEqual(b1["lift"], {})
        self.assertEqual(result["dockHandling"]["custody"]["releasedBlocks"], 0)

    def test_route_propagation_keeps_material_and_later_erection_separate(self):
        case = load_json(HANDLING)
        case["blocks"][1]["receipts"]["UNLOADED_CLEAR"] = None
        with TemporaryDirectory() as temp:
            case_path = Path(temp) / "dock.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            plan = build_plan("cruise", blocks=BLOCKS, dock_handling_case=case_path, steel="scrap",
                              steel_case=ROOT / "examples/supply/synthetic-steel-flow.json")
        detail = plan["details"]["blockPlan"]
        ledger = {j["id"]: j for j in detail["baseline"]["ledger"]}
        self.assertEqual(ledger["B2/HULL"]["state"], "HOLD_AFTER_WORK")
        self.assertEqual(detail["baseline"]["materialBalance"]["L1"]["consumedInReplay_kg"], 20100)
        self.assertGreater(ledger["B1/PLATE"]["start_min"], 0)
        tasks = {row["key"]: row for row in plan["tasks"]}
        self.assertIn("B2_BLOCK_STUDY_HOLD", tasks["FLOAT"]["includingUpstreamGaps"])

    def test_custody_rejects_inconsistent_ledger_and_receipt_states(self):
        result = self.fixture()
        dock = result["dockHandling"]
        ledger = result["baseline"]["ledger"]
        dock["blocks"]["B1"]["receipts"]["UNLOADED_CLEAR"]["reason"] = "UNLOADED_CLEAR_MISSING"
        only_first = custody(ledger, dock, ["B1"])
        self.assertEqual(only_first["releasedBlocks"], 0)
        self.assertEqual(only_first["blocks"]["B1"]["state"], "SEATED_RELEASE_UNCONFIRMED")
        with self.assertRaises(ConfigError):
            custody(ledger, dock, result["erectionOrder"])
        dock["blocks"]["B1"]["receipts"]["DOCK_ARRIVAL"]["reason"] = "DOCK_ARRIVAL_MISSING"
        with self.assertRaises(ConfigError):
            custody(ledger, dock, ["B1"])

    def test_missing_stock_and_gantry_block_berth_entry(self):
        missing = self.fixture(steel_arrivals={"L1": 60, "L2": None})
        self.assertEqual(missing["dockHandling"]["custody"]["seatedBlocks"], 0)
        self.assertEqual(missing["dockHandling"]["custody"]["blocks"]["B1"]["receiptStates"]["DOCK_ARRIVAL"],
                         "NOT_REACHED")
        plan = build_plan("cruise", blocks=BLOCKS, dock_handling_case=HANDLING, without=("GANTRY",))
        details = plan["details"]["blockPlan"]
        ledger = {r["id"]: r for r in details["baseline"]["ledger"]}
        self.assertEqual(ledger["B1/TRANSFER"]["reasons"], ["BERTH_LIFT_UNAVAILABLE"])
        self.assertIn("UNAVAILABLE_GANTRY", ledger["B1/HULL"]["reasons"])
        self.assertEqual(ledger["B1/COAT"]["state"], "REPLAYED")
        self.assertIsNone(details["dockHandling"]["custody"]["berthReservedFor"])

    def test_scope_and_simultaneous_use(self):
        for opts in ({"project": "bunker", "blocks": BLOCKS}, {"project": "cruise"},
                     {"project": "yacht", "blocks": FOLDER / "synthetic-yacht-blocks.json"}):
            with self.subTest(options=opts), self.assertRaises(ConfigError):
                build_plan(dock_handling_case=HANDLING, **opts)
        case = deepcopy(load_json(HANDLING))
        case["equipment"]["gantry"]["simultaneous"] = False
        dock = self.fixture(case)["dockHandling"]
        self.assertIn("SIMULTANEOUS_HOISTS_UNAVAILABLE", dock["blocks"]["B1"]["liftReasons"])
        self.assertEqual(dock["custody"]["releasedBlocks"], 0)

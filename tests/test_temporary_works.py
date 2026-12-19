# SPDX-License-Identifier: Apache-2.0
"""Staged excavation, pump custody and hold propagation regressions."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.resources import default_data_root
from open_construction_equipment.temporary_works import checkpoints, read_case, water_ledger


ROOT = default_data_root() / "examples"
SOURCE = ROOT / "earthworks"
CASE = SOURCE / "synthetic-temporary-works.json"
MISSION = SOURCE / "synthetic-native-mission.json"
CONCRETE = ROOT / "concrete/synthetic-bunker.json"


class TemporaryWorksTests(unittest.TestCase):
    def build(self, document=None, **kwargs):
        opts = {"earthworks": "levelled", "haulers": 3, "mission_case": MISSION,
                "concrete_case": CONCRETE} | kwargs
        if document is None:
            return build_plan(**opts, temporary_case=CASE)
        with TemporaryDirectory() as name:
            path = Path(name) / "temporary.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            return build_plan(**opts, temporary_case=path)

    def results(self, document=None, **kwargs):
        plan = self.build(document, **kwargs)
        work = plan["details"]["earthworks"]
        return work["temporaryWorks"], work["mission"], plan["details"]["concreteFlow"]["baseline"]

    def balance(self, water):
        self.assertEqual(water["initial_ml"] + water["inflow_ml"], water["discharged_ml"] + water["stored_ml"])
        for row in water["trace"]:
            admitted = (row["to_s"] - row["from_s"]) * row["inflow_ml_s"]
            self.assertEqual(row["startVolume_ml"] + admitted, row["discharged_ml"] + row["endVolume_ml"])

    def test_independent_standby_and_exact_spoil_conservation(self):
        work, run, concrete = self.results()
        self.assertEqual(run["state"], "SIMULATED_MISSION_COMPLETE")
        self.assertEqual(run["confirmedTrips"], 215)
        self.assertEqual(work["completedPassVolume_cm3"], 136875000)
        self.assertEqual(run["balanceByLot_cm3"]["potentialBackfill"]["confirmed"], 79218750)
        self.assertEqual(run["balanceByLot_cm3"]["excess"]["confirmed"], 57656250)
        self.assertEqual([r["depth_mm"] for r in work["stages"]], [1200, 2400, 3650])
        self.assertEqual([r["looseVolume_cm3"] for r in work["stages"]], [44999999, 45000000, 46875001])
        for before, after in zip(work["stages"], work["stages"][1:]):
            self.assertEqual(after["setupStart_s"], before["end_s"])
        self.assertEqual(work["water"]["peak_ml"], 180000)
        self.assertEqual(work["water"]["stored_ml"], 0)
        self.assertEqual(concrete["state"], "SIMULATED_REVIEWS_COMPLETE")
        self.balance(work["water"])
        self.assertFalse(work["physicalExcavationAllowed"] or work["supportDesignVerified"] or work["automaticRestart"])

    def test_shared_feed_loss_retains_based_on_actual_checkpoint_cutoff(self):
        doc = load_json(CASE)
        doc["standby"]["source"] = doc["duty"]["source"]
        work, run, concrete = self.results(doc)
        self.assertEqual(run["hold"], {"event": "water", "at_s": 6768, "stage": "SIM-STAGE-2",
                                       "reasons": ["SUMP_LIMIT_REACHED", "DUTY_AND_STANDBY_SHARED_POWER_LOSS"],
                                       "transfer": None})
        self.assertEqual(run["confirmedTrips"], 73)
        self.assertEqual(run["reservationAtHold"]["loadingBay"], 75)
        self.assertEqual(run["balance_cm3"], {"confirmed": 46299999, "inDoubt": 1300000, "unassigned": 89275001})
        self.assertEqual(work["completedPassVolume_cm3"], 47509999)
        self.assertEqual(work["water"]["stored_ml"], 300000)
        self.assertEqual(work["water"]["trace"][-1]["to_s"], run["elapsed_s"])
        self.assertEqual(concrete["volumeBalance_m3"]["placed"], 0)
        self.balance(work["water"])

    def test_pump_fault_and_power_fault_have_different_domains(self):
        doc = load_json(CASE)
        doc["standby"]["source"] = doc["duty"]["source"]
        doc["stages"][1]["outage"]["kind"] = "duty-pump"
        work, run, _ = self.results(doc)
        self.assertEqual(run["state"], "SIMULATED_MISSION_COMPLETE")
        self.assertEqual(work["water"]["peak_ml"], 180000)
        self.assertFalse(work["pumps"]["independentPowerInCase"])

    def test_support_check_waits_for_all_prior_returns(self):
        doc = load_json(CASE)
        doc["stages"][1]["support"] = None
        p = self.build(doc)
        work = p["details"]["earthworks"]["temporaryWorks"]
        mission = p["details"]["earthworks"]["mission"]
        self.assertEqual(mission["hold"]["reasons"], ["SUPPORT_RECORD_MISSING"])
        self.assertEqual(mission["confirmedTrips"], 71)
        self.assertEqual(mission["returnedTrips"], 71)
        self.assertEqual(mission["reservationAtHold"], {"haulers": {}, "loadingBay": None})
        self.assertEqual(work["completedPassVolume_cm3"], 44999999)
        self.assertEqual(work["stages"][2]["state"], "AWAITING_SUPPORT")
        self.assertIn("EARTHWORK_MISSION_SUPPORT_RECORD_MISSING",
                      next(row for row in p["tasks"] if row["key"] == "BW-008")["directGaps"])
        self.assertEqual(len(p["details"]["humanGates"]), 15)

    def test_discharge_precedes_pumping_and_stage_reading_is_independent(self):
        doc = load_json(CASE)
        doc["stages"][1]["discharge"]["stage"] = "SIM-OTHER"
        work, run, _ = self.results(doc)
        self.assertEqual(run["hold"]["event"], "discharge")
        self.assertEqual(run["elapsed_s"], work["stages"][1]["setupStart_s"])
        self.assertEqual(run["hold"]["reasons"], ["DISCHARGE_RECORD_MISMATCH"])
        self.assertTrue(all(row["stage"] != "SIM-STAGE-2" for row in work["water"]["trace"]))
        doc = load_json(CASE)
        doc["stages"][1]["groundwater"]["clearance_mm"] = 499
        _, run, _ = self.results(doc)
        self.assertEqual(run["hold"]["reasons"], ["GROUNDWATER_CLEARANCE_UNCONFIRMED"])
        self.assertEqual(run["startedTrips"], 71)

    def test_staged_mission_preserves_earlier_receipt_hold_and_incomplete_loads(self):
        doc = load_json(CASE)
        doc["standby"]["source"] = doc["duty"]["source"]
        work, run, _ = self.results(doc, missing_receipt=5)
        self.assertEqual((run["hold"]["event"], run["hold"]["transfer"], run["elapsed_s"]), ("destination", 5, 740))
        self.assertEqual(work["water"]["peak_ml"], 0)
        self.assertLess(work["completedPassVolume_cm3"], work["stages"][0]["looseVolume_cm3"])
        self.assertIsNone(work["water"]["threshold"])

    def test_feeds_and_limited_discharge_cap_effective_pumping(self):
        doc = load_json(CASE)
        doc["sump"]["outletLimit_ml_s"] = 2000
        work, run, _ = self.results(doc)
        self.assertEqual(run["hold"]["at_s"], 6500)
        self.assertEqual(run["hold"]["reasons"], ["SUMP_LIMIT_REACHED"])
        self.assertEqual(work["water"]["stored_ml"], 300000)
        self.assertTrue(all(row["availableFlow_ml_s"] <= 2000 for row in work["water"]["trace"]))
        self.balance(work["water"])

    def test_cutoff_at_setup_and_persistent_outage(self):
        doc = load_json(CASE)
        second = doc["stages"][1]
        second["outage"]["after_s"] = 75
        second["outage"]["standbyDelay_s"] = 90
        setup = read_case(doc, 3650)
        windows = [
            {"setupStart_s": 0, "digStart_s": 10, "end_s": 100},
            {"setupStart_s": 100, "digStart_s": 110, "end_s": 200},
            {"setupStart_s": 200, "digStart_s": 210, "end_s": 400},
        ]
        water = water_ledger(setup, windows, 400)
        self.assertEqual(water["peak_ml"], 237500)
        self.assertEqual(water["trace"][-1]["from_s"], 265)
        self.assertEqual(water["trace"][-1]["pump"], "standby")
        self.assertEqual(len(checkpoints(setup, windows)), 3)
        self.balance(water)

    def test_invalid_depth_missing_mission_and_unavailable_equipment(self):
        doc = load_json(CASE)
        doc["stages"][-1]["depth_mm"] = 3400
        with self.assertRaisesRegex(ConfigError, "planned cut depth"):
            self.build(doc)
        with self.assertRaisesRegex(ConfigError, "linked bunker earthworks mission"):
            build_plan(temporary_case=CASE)
        for opts, reason in (({"without": ("DEWATER",)}, "DEWATER"),
                             ({"site_case": "B"}, "SITE_ENGINEERING_REVIEW"),
                             ({"control": "manual"}, "NATIVE_MACHINE_AUTHORITY_UNAVAILABLE")):
            with self.subTest(opts=opts):
                work, run, concrete = self.results(**opts)
                self.assertEqual(run["hold"]["event"], "preflight")
                self.assertIn(reason, run["hold"]["reasons"])
                self.assertEqual(work["completedPassVolume_cm3"], 0)
                self.assertEqual(concrete["volumeBalance_m3"]["placed"], 0)

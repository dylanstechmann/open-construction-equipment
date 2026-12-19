# SPDX-License-Identifier: Apache-2.0
"""Regression checks for the isolated loading and haulage study."""

from collections import Counter
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.build_plan import build_plan, summary
from open_construction_equipment.config import ConfigError
from open_construction_equipment.earthworks import _fleet_energy, _Load, _schedule
from open_construction_equipment.powertrain import load_powertrain_input
from open_construction_equipment.resources import default_data_root


def study(skip="levelled", **kwargs):
    return build_plan(earthworks=skip, **kwargs)["details"]["earthworks"]


class EarthworksTests(unittest.TestCase):
    def test_fleet_energy_requirements_and_receipt_conservation(self):
        for count in range(1, 7):
            w = study(haulers=count)
            profiles = w["fleetEnergy"]["haulerProfiles"]
            for key, budget, minimum in (("OCE-HAUL-01", 135, 2), ("DW15e", 63, 4)):
                with self.subTest(haulers=count, profile=key):
                    profile = profiles[key]
                    self.assertEqual(profile["tripBudgetPerUnit"], budget)
                    self.assertEqual(profile["fewestHaulersForEnergy"], minimum)
                    row = profile["configurations"]["ZX85-6EB-PLUS"]
                    self.assertEqual(row["energyCoversAllTransfers"], count >= minimum)
                    self.assertEqual(sum(row["haulerTripsStartedByUnit"]), min(211, budget * count))
                    self.assertLessEqual(max(row["haulerTripsStartedByUnit"]), budget)
                    self.assertTrue(all(kwh <= profile["deliveredPerUnit_kWh"] for kwh in row["haulerReservedByUnit_kWh"]))
                    self.assertAlmostEqual(sum(row["balance_m3"].values()), 136.875)
                    self.assertFalse(row["physicalDispatchAllowed"] or row["automaticRestart"])
        small = study(haulers=3)["fleetEnergy"]["haulerProfiles"]["DW15e"]["configurations"]
        self.assertEqual(small["ZX85-6EB-PLUS"]["heldBeforeTransfer"], 190)
        self.assertEqual(small["ZX85-6EB-PLUS"]["confirmedTrips"], 187)
        self.assertEqual(small["OCE-EXC-01"]["heldBeforeTransfer"], 61)
        self.assertEqual(small["OCE-EXC-01"]["limitingResources"], ["EXCAVATOR"])
        self.assertEqual(small["ZX85-6EB"]["limitingResources"], ["HAULERS"])

    def test_joint_hold_ties_and_exact_hauler_boundary(self):
        doc = default_data_root() / "examples/powertrain/synthetic-microgrid.json"
        battery = load_powertrain_input(doc).battery
        trips = _schedule([_Load("lot", 10), _Load("lot", 4)], 1, 2, 5)
        dig = {"allowance_kWh": 1.0, "cases": {"exc": {"nominal_kWh": 1.0, "firstUnfundedTransfer": 2}}}
        # 0.5 kWh nominal delivers exactly 0.384 kWh, sufficient for one shuttle.
        for loss, state, observed, limits in (
            (None, "HOLD_FLEET_ENERGY", False, ["EXCAVATOR", "HAULERS"]),
            (1, "HOLD_MISSING_RECEIPT", True, []),
            (2, "HOLD_FLEET_ENERGY", False, ["EXCAVATOR", "HAULERS"]),
        ):
            profile = _fleet_energy(trips, 1, 0.768, dig, battery, {"haul": 0.5}, [], loss)["haulerProfiles"]["haul"]
            run = profile["configurations"]["exc"]
            self.assertEqual(profile["tripBudgetPerUnit"], 1)
            self.assertEqual(run["state"], state)
            self.assertEqual(run["receiptLossObserved"], observed)
            self.assertEqual(run["confirmedTrips"], 0 if observed else 1)
            self.assertEqual(run["limitingResources"], limits)
            self.assertEqual(run["haulerReservedByUnit_kWh"], [0.384])
            self.assertEqual(run["excavatorReserved_kWh"], 0.5)

    def test_fleet_energy_respects_earlier_block_and_smaller_loads(self):
        blocked = study(without=("OCE-HAUL-01",))["fleetEnergy"]["haulerProfiles"]
        for profile in blocked.values():
            for row in profile["configurations"].values():
                self.assertEqual(row["state"], "BLOCKED_BEFORE_REPLAY")
                self.assertEqual(row["limitingResources"], [])
                self.assertEqual(row["excavatorReserved_kWh"], 0)
                self.assertEqual(row["haulerReservedByUnit_kWh"], [0])
        heaped = study("heaped", haulers=4, missing_receipt=5)
        row = heaped["fleetEnergy"]["haulerProfiles"]["DW15e"]["configurations"]["ZX85-6EB-PLUS"]
        self.assertEqual(row["state"], "HOLD_MISSING_RECEIPT")
        self.assertEqual(row["balance_m3"], heaped["replay"]["balance_m3"])

    def test_opt_in_preserves_catalog_gaps_and_all_human_reviews(self):
        baseline = build_plan()
        self.assertNotIn("earthworks", baseline["details"])
        p = build_plan(earthworks="levelled")
        w = p["details"].pop("earthworks")
        self.assertEqual(p, baseline)
        self.assertIsNone(p["details"]["excavation"]["looseDensity_kg_m3"])
        self.assertEqual(w["inputs"]["densitySource"], "FHWA_DAMP_LOAM")
        self.assertEqual(len(p["details"]["humanGates"]), 15)
        self.assertTrue(all(not row["physicalStartAllowed"] for row in p["tasks"]))
        self.assertFalse(any(w[k] for k in ("projectScheduleChanged", "equipmentSelected", "materialReuseApproved",
                                            "physicalValidationPerformed")))
        self.assertFalse(w["replay"]["physicalDispatchAllowed"] or w["replay"]["automaticRestart"])
        refs = w["excavators"]
        self.assertEqual([r["depthDifference_m"] for r in refs], [-1.15, 0.96, 3.08])
        self.assertEqual([r["differenceFromAllowance_kWh"] for r in refs], [-50, 20, 184])
        self.assertTrue(all(not (r["workingEnvelopeVerified"] or r["dutyVerified"]) for r in refs))
        self.assertTrue(all(r["id"] in w["sources"] and r["id"] not in p["equipment"] for r in refs[1:]))

    def test_partial_loads_and_separate_lots(self):
        p = build_plan(earthworks="heaped", density=1400)
        w = p["details"]["earthworks"]
        d = w["demand"]
        self.assertEqual(p["details"]["excavation"]["allLooseSpoilPayloadOnlyMinimumTrips"], 128)
        self.assertEqual(d["pooledMinimumTrips"], 172)
        self.assertEqual(d["separateLotTrips"], 173)
        self.assertEqual(d["bucketPasses"], 515)
        self.assertEqual(d["tripsByLot"], {"potentialBackfill": 100, "excess": 73})
        amounts = Counter()
        for t in w["replay"]["ledger"]:
            amounts[t["lot"]] += t["volume_cm3"]
            self.assertEqual(t["bucketPasses"], (t["volume_cm3"] + 279999) // 280000)
        self.assertEqual(amounts, {"potentialBackfill": 79218750, "excess": 57656250})
        self.assertEqual(w["replay"]["ledger"][99]["volume_cm3"], 18750)
        self.assertEqual(w["replay"]["ledger"][-1]["volume_cm3"], 56250)

    def test_payload_limit_is_rounded_down_and_cannot_exceed_body(self):
        w = study("heaped", density=2090)
        self.assertEqual(w["demand"]["loadLimit"], "payload")
        self.assertEqual(w["demand"]["effectiveLoad_m3"], 0.717703)
        self.assertEqual(w["demand"]["separateLotTrips"], 192)
        self.assertEqual(w["demand"]["bucketPasses"], 572)
        for t in w["replay"]["ledger"]:
            self.assertLessEqual(t["volume_cm3"] * 2090, 1500 * 1_000_000)
            self.assertLessEqual(t["volume_cm3"], 800000)
        self.assertEqual(study("heaped", density=1875)["demand"]["loadLimit"], "both")
        self.assertEqual(study(density=2090)["demand"]["loadLimit"], "volume")

    def test_resource_exclusivity_and_stable_assignment(self):
        for count in (1, 2, 3, 6, 100):
            w = study(haulers=count)
            r = w["replay"]
            self.assertEqual(r["state"], "SIMULATED_RECEIPTS_COMPLETE")
            self.assertEqual(r["confirmedTrips"], 211)
            self.assertEqual(r["balance_m3"], {"confirmed": 136.875, "inDoubt": 0, "unassigned": 0})
            units = [0] * count
            loader_free = 0
            for i, t in enumerate(r["ledger"], 1):
                self.assertEqual(t["transfer"], i)
                self.assertEqual(t["hauler"], units.index(min(units)) + 1)
                self.assertEqual(t["start_s"], max(loader_free, min(units)))
                self.assertEqual(t["loaded_s"] - t["start_s"], 28 * t["bucketPasses"])
                self.assertEqual(t["receiptDue_s"] - t["loaded_s"], 140)
                units[t["hauler"] - 1] = t["receiptDue_s"]
                loader_free = t["loaded_s"]
            selected = next(row for row in w["uninterruptedComparison"] if row["haulers"] == count)
            self.assertEqual(selected["elapsed_s"], max(units))
            self.assertEqual(r["elapsed_s"], max(units))
            self.assertEqual(sum(selected["tripsByUnit"]), len(r["ledger"]))

    def test_time_plateau_cost_and_energy_by_unit(self):
        p = build_plan(earthworks="levelled", haulers=3, repeats=10)
        w = p["details"]["earthworks"]
        rows = w["uninterruptedComparison"]
        self.assertEqual(w["fewestHaulersWithoutLoaderWait"], 3)
        self.assertEqual([r["elapsed_s"] for r in rows], [47236, 23716] + [17836] * 4)
        self.assertEqual([r["loaderWait_s"] for r in rows], [29400, 5880] + [0] * 4)
        self.assertEqual(rows[2]["tripsByUnit"], [71, 70, 70])
        self.assertAlmostEqual(rows[2]["highestUnitAllowance_kWh"], 36 * 71 / 211, places=6)
        self.assertEqual([r["referencePackDeficit_kWh"] for r in rows[:3]], [22, 8, 0])
        self.assertEqual([r["catalogPackDeficit_kWh"] for r in rows[:3]], [6, 0, 0])
        self.assertEqual(rows[2]["addedCatalogShop_h"], 274)
        before = build_plan()["kit"]["summary"]["total_synthetic_cost_usd"]
        self.assertEqual(rows[2]["addedCatalogSubtotal_usd"], p["kit"]["summary"]["total_synthetic_cost_usd"] - before)
        self.assertIsNone(p["kit"]["automationSavings_usd"])

    def test_shuttle_threshold_includes_short_lot_tail(self):
        for skip, threshold in (("levelled", 168), ("heaped", 112)):
            for delta in (0, 1):
                w = study(skip, haulers=3, shuttle_seconds=threshold + delta)
                row = w["uninterruptedComparison"][2]
                self.assertEqual(row["maxShuttleWithoutWait_s"], threshold)
                self.assertEqual(row["loaderWait_s"] > 0, bool(delta))
                self.assertEqual(w["fewestHaulersWithoutLoaderWait"], 3 + delta)
        self.assertIsNone(study(shuttle_seconds=86400)["fewestHaulersWithoutLoaderWait"])

    def test_missing_receipt_holds_in_flight_and_propagates(self):
        p = build_plan(earthworks="levelled", haulers=3, missing_receipt=5)
        r = p["details"]["earthworks"]["replay"]
        self.assertEqual(r["elapsed_s"], 560)
        self.assertEqual(r["state"], "HOLD_MISSING_RECEIPT")
        self.assertEqual(r["balance_m3"], {"confirmed": 2.6, "inDoubt": 1.95, "unassigned": 132.325})
        self.assertEqual([t["receipt"] for t in r["ledger"]], ["CONFIRMED"] * 4 + ["MISSING"] + ["PENDING_AT_HOLD"] * 2)
        self.assertGreater(r["ledger"][-1]["loaded_s"], r["elapsed_s"])
        self.assertFalse(r["automaticRestart"] or r["physicalDispatchAllowed"])
        self.assertIn("HOLD_MISSING_RECEIPT at 560 s", summary(p))
        held = {t["key"] for t in p["tasks"] if "MISSING_TRANSFER_RECEIPT" in t["includingUpstreamGaps"]}
        self.assertTrue({"BW-009", "BW-016", "BW-022"} <= held)
        self.assertNotIn("BW-008", held)

    def test_first_last_and_simultaneous_cutoffs_conserve_volume(self):
        for index in (1, 5, 100, 173):
            for count in (1, 3):
                w = study("heaped", haulers=count, missing_receipt=index)
                r = w["replay"]
                self.assertEqual(r["confirmedTrips"], index - 1)
                self.assertEqual(r["ledger"][index - 1]["receipt"], "MISSING")
                self.assertTrue(all(t["start_s"] < r["elapsed_s"] for t in r["ledger"]))
                self.assertAlmostEqual(sum(r["balance_m3"].values()), 136.875)
                if count == 1:
                    self.assertEqual(len(r["ledger"]), index)
                if index == 173:
                    self.assertEqual(r["balance_m3"]["unassigned"], 0)

    def test_upstream_loss_and_site_rejection_block_replay(self):
        for kw in ({"without": ("OCE-HAUL-01",)}, {"without": ("SHORE", "OCE-EXC-01")}, {"site_case": "C"}):
            r = study(**kw)["replay"]
            self.assertEqual(r["state"], "BLOCKED_BEFORE_REPLAY")
            self.assertTrue(r["blockingReasons"])
            self.assertEqual(r["ledger"], [])
            self.assertEqual(r["balance_m3"]["unassigned"], 136.875)
            with self.assertRaises(ConfigError):
                study(missing_receipt=1, **kw)
        self.assertEqual(study(without=("OCE-COMP-01",))["replay"]["confirmedTrips"], 211)

    def test_bad_limits_and_options_rejected(self):
        for kw in ({"earthworks": "overflow"}, {"earthworks": "levelled", "project": "mansion"},
                   {"missing_receipt": 1}, {"shuttle_seconds": 10}):
            with self.assertRaises(ConfigError):
                build_plan(**kw)
        for kw in ({"missing_receipt": True}, {"missing_receipt": 0}, {"missing_receipt": 212},
                   {"shuttle_seconds": 0}, {"shuttle_seconds": 86401}, {"shuttle_seconds": 1.5},
                   {"density": 1e9}, {"density": 50000}, {"density": float("nan")}):
            with self.subTest(kw=kw), self.assertRaises(ConfigError):
                study(**kw)

    def test_cli_output_and_failed_comparison_preserves_file(self):
        with tempfile.TemporaryDirectory() as temp:
            args = ["build-plan", "--earthworks", "--haulers", "3", "--shuttle-seconds", "169",
                    "--missing-receipt", "5", "--output-dir", temp, "--json"]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(args), 0)
            w = json.loads(out.getvalue())["details"]["earthworks"]
            self.assertEqual(w["fewestHaulersWithoutLoaderWait"], 4)
            self.assertEqual(w["replay"]["confirmedTrips"], 4)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main([*args, "--site-case", "C"]), 2)
            self.assertEqual((Path(temp) / "result.json").read_text(encoding="utf-8"), out.getvalue())

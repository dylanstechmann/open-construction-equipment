# SPDX-License-Identifier: Apache-2.0
"""Stock, equipment, receipts and elapsed-time regressions for concrete flow."""

from collections import defaultdict
import contextlib
from fractions import Fraction
import io
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.concrete_flow import concrete_flow
from open_construction_equipment.config import ConfigError, load_json
from tools.build_plan_explorer import ROOT, _concrete_cases

BUNKER = ROOT / "examples/concrete/synthetic-bunker.json"
MANSION = ROOT / "examples/concrete/synthetic-mansion.json"
STEEL = ROOT / "examples/supply/synthetic-steel-flow.json"


class ConcreteFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geometry = build_plan()["details"]["excavation"]["quantities"]

    def replay(self, doc):
        return concrete_flow(doc, "bunker", self.geometry, [])

    def test_canonical_quantity_and_separate_stock_balances(self):
        doc = load_json(BUNKER)
        r = self.replay(doc)
        self.assertEqual(r["targetPlacement_m3"], 17.6625)
        self.assertEqual(r["theoreticalBunkerAllowanceIncluded_m3"], 18.545625)
        self.assertEqual(r["plannedLoads_m3"], 18.545625)
        ledger = r["baseline"]
        self.assertEqual(ledger["state"], "SIMULATED_REVIEWS_COMPLETE")
        self.assertEqual(ledger["lastPlacement_min"], 112)
        self.assertEqual(ledger["arrived_m3"], 18.545625)
        self.assertEqual(ledger["reviewed_m3"], 17.6625)
        self.assertEqual(ledger["volumeBalance_m3"], {"placed": 17.6625, "returned": 0.883125,
                                                    "inDoubt": 0.0, "unstarted": 0.0})
        for lot, amounts in ledger["stockBalance"].items():
            reserved = sum(load["withdrawals_kg"][lot] for load in doc["loads"])
            self.assertEqual(amounts["withdrawalReserved_kg"], reserved)
            self.assertEqual(amounts["planned_kg"], reserved + amounts["remainingMatched_kg"])
        for key in ("mixApproved", "structuralRelease", "physicalValidationPerformed",
                    "automaticRestart", "constructionAuthorized"):
            self.assertIs(r[key], False)

    def test_no_resource_overlap_and_extra_equipment_comparison(self):
        doc = load_json(BUNKER)
        for mixers, last in ((1,244),(2,128),(3,112),(4,94)):
            with self.subTest(mixers=mixers):
                doc["yard"]["mixers"] = mixers
                for batchers in (1,2):
                    doc["yard"]["batchers"] = batchers
                    run = self.replay(doc)["baseline"]
                    if batchers == 1:
                        self.assertEqual(run["lastPlacement_min"], last)
                    by_batcher, by_mixer, pump = defaultdict(list), defaultdict(list), []
                    for row in run["timeline"]:
                        by_batcher[row["batcher"]].append((row["start_min"], row["depart_min"]))
                        by_mixer[row["mixer"]].append((row["start_min"], row["return_min"]))
                        pump.append((row["placementStart_min"], row["placementDue_min"]))
                        self.assertLessEqual(row["arrival_min"], row["placementStart_min"])
                    for ready in [*by_batcher.values(), *by_mixer.values(), pump]:
                        ready.sort()
                        self.assertTrue(all(a[1] <= b[0] for a,b in zip(ready,ready[1:])))
        variants = {x["addOne"]: x for x in self.replay(load_json(BUNKER))["extraEquipment"]}
        self.assertEqual(variants["mixers"]["lastPlacementChange_min"], -18)
        self.assertEqual(variants["batchers"]["lastPlacementChange_min"], 0)

    def test_each_receipt_changes_only_dependent_credits(self):
        for field, status, when, arrived, placed, reviewed in (
            ("arrivalReceipt","MISSING",42,5,0,0),
            ("placementReceipt","MISSING",62,15,5,5),
            ("qualityReceipt","REJECTED",76,15,10,5),
        ):
            with self.subTest(field=field):
                doc = load_json(BUNKER)
                doc["loads"][1][field] = status
                run = self.replay(doc)["baseline"]
                self.assertEqual(run["hold"]["load"], "C2")
                self.assertEqual(run["hold"]["at_min"], when)
                self.assertEqual(run["arrived_m3"], arrived)
                self.assertEqual(run["volumeBalance_m3"]["placed"], placed)
                self.assertEqual(run["reviewed_m3"], reviewed)
                self.assertLess(run["reviewed_m3"], 17.6625)
                self.assertTrue(all(e["start_min"] < when for e in run["timeline"]))
                self.assertEqual(sum(Fraction(str(v)) for v in run["volumeBalance_m3"].values()),
                                 Fraction("18.545625"))

    def test_competing_stock_with_same_start_and_bad_revision(self):
        doc = load_json(BUNKER)
        doc["yard"]["batchers"] = 2
        doc["stock"][2]["mass_kg"] = 3800 - 1
        run = self.replay(doc)["baseline"]
        self.assertEqual(run["hold"], {"at_min":0,"load":"C2","stage":"BATCH","reasons":["INGREDIENT_SHORT_S3"]})
        self.assertEqual(run["timeline"], [])
        stock = run["stockBalance"]["S3"]
        self.assertEqual(stock["withdrawalReserved_kg"], 0)
        self.assertEqual(stock["remainingMatched_kg"], 3799)
        doc = load_json(BUNKER)
        doc["loads"][1]["revision"] += 1
        r = self.replay(doc)["baseline"]
        self.assertEqual(r["hold"]["reasons"], ["MIX_REVISION_MISMATCH"])
        self.assertEqual(r["hold"]["at_min"], 12)
        self.assertEqual([e["id"] for e in r["timeline"]], ["C1"])

    def test_payload_volume_and_forecast_queue_holds(self):
        doc = load_json(BUNKER)
        doc["yard"].update(drum_m3=4, batchVolume_m3=4, payloadLimit_kg=1)
        self.assertEqual(self.replay(doc)["baseline"]["hold"]["reasons"], [
            "BATCH_VOLUME_EXCEEDS_INPUT", "MIXER_DRUM_EXCEEDS_INPUT", "MIXER_PAYLOAD_EXCEEDS_INPUT"])
        doc = load_json(BUNKER)
        doc["yard"]["queueLimit_min"] = 0
        self.assertEqual(self.replay(doc)["baseline"]["hold"]["reasons"], ["FORECAST_QUEUE_EXCEEDS_INPUT"])
        doc = load_json(BUNKER)
        doc["loads"] = doc["loads"][:-1]
        r = self.replay(doc)["baseline"]
        self.assertEqual(r["placedShortfall_m3"], 2.6625)
        self.assertEqual(r["hold"]["stage"], "QUANTITY")

    def test_readiness_hold_and_route_descendants(self):
        b = build_plan("bunker", concrete_case=BUNKER, without=("PUMP",))
        hold = b["details"]["concreteFlow"]["baseline"]["hold"]
        self.assertEqual(hold, {"at_min":0,"load":None,"stage":"PREPLACEMENT","reasons":["UNAVAILABLE_PUMP"]})
        self.assertEqual(len(b["details"]["humanGates"]), 15)
        rows = {t["key"]: t for t in b["tasks"]}
        self.assertIn("CONCRETE_UNAVAILABLE_PUMP", rows["BW-022"]["includingUpstreamGaps"])
        self.assertNotIn("CONCRETE_UNAVAILABLE_PUMP", rows["BW-013"]["includingUpstreamGaps"])
        land = build_plan("mansion", concrete_case=MANSION, site_case="C")
        self.assertEqual(land["details"]["concreteFlow"]["baseline"]["hold"]["reasons"],
                         ["SITE_REJECT_ON_MODELED_CONSTRAINT"])
        rows = {t["key"]:t for t in land["tasks"]}
        self.assertIn("CONCRETE_SITE_REJECT_ON_MODELED_CONSTRAINT", rows["MON-BASE"]["includingUpstreamGaps"])
        self.assertNotIn("CONCRETE_SITE_REJECT_ON_MODELED_CONSTRAINT", rows["FRAME"]["includingUpstreamGaps"])

    def test_missing_steel_reinforcement_can_hold_before_batching(self):
        doc = load_json(STEEL)
        doc["products"]["REBAR"]["receipt"] = "MISSING"
        with tempfile.TemporaryDirectory() as tmp:
            steel = Path(tmp) / "steel.json"
            steel.write_text(json.dumps(doc), encoding="utf-8")
            case = build_plan("mansion", concrete_case=MANSION, steel_case=steel)
        self.assertEqual(case["details"]["concreteFlow"]["baseline"]["hold"]["reasons"], ["REINFORCEMENT_RECEIPT_SHORT"])
        self.assertFalse(case["constructionAuthorized"])

    def test_invalid_cases_do_not_overwrite_and_bundle_matches(self):
        for edit in (
            lambda d:d.update(synthetic=0),
            lambda d:d["loads"][1].update(id="C1"),
            lambda d:d["loads"][0].update(volume_m3=5.0000001),
            lambda d:d["loads"][0].update(plannedPlacement_m3=999),
            lambda d:d["loads"][0]["withdrawals_kg"].pop("S4"),
            lambda d:d["loads"][0].update(qualityReceipt=[]),
            lambda d:d["yard"].update(mixers=True),
            lambda d:d.update(siteLatitude=0)
        ):
            source = load_json(BUNKER)
            edit(source)
            with self.assertRaises(ConfigError):
                self.replay(source)
        with self.assertRaises(ConfigError):
            build_plan("yacht", concrete_case=BUNKER)
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp) / "concrete.json"
            case.write_bytes(BUNKER.read_bytes())
            args = ["build-plan", "--concrete-flow", str(case), "--output-dir", tmp, "--json"]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(args), 0)
            flow = json.loads(out.getvalue())["details"]["concreteFlow"]
            self.assertEqual(flow, _concrete_cases("bunker", self.geometry)["matched"][3])
            case.write_text('{"synthetic": false}', encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(args), 2)
            self.assertEqual((Path(tmp)/"result.json").read_text(encoding="utf-8"), out.getvalue())

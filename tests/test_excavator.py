# SPDX-License-Identifier: Apache-2.0
"""Arithmetic fixtures for the radial envelope and single-charge projections."""

import contextlib
import io
import json
import math
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.build_plan import build_plan, summary
from open_construction_equipment.config import ConfigError
from open_construction_equipment.excavator import range_study


def row(z, inner=1, outer=7):
    return {"elevation_m": z, "inner_m": inner, "outer_m": outer}


def fixture(**changes):
    # Artificial test coordinates for interpolation only, no equipment identity.
    return {"synthetic": True, "axisOffset_m": 1, "dumpRadius_m": 2, "dumpHeight_m": 2,
            "nominalEnergy_kWh": 100, "workingRange": [row(-4), row(3)], **changes}


def study(**options):
    return build_plan(earthworks="levelled", **options)["details"]["earthworks"]


class ExcavatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dig = build_plan()["details"]["excavation"]
        cls.baseline = study(haulers=3)

    def coverage(self, rows):
        return range_study(self.dig, fixture(workingRange=rows))["frontages"]["length"]["caseCoverage"]

    def test_independent_maxima_do_not_establish_working_range(self):
        g = self.baseline["workingRange"]
        self.assertIsNone(g["inputCase"])
        self.assertFalse(g["positionSelected"] or g["loadingLipVerified"] or g["machinePairVerified"])
        self.assertEqual(g["frontages"]["length"]["farRadiusLowerBound_m"], math.sqrt(34))
        self.assertEqual(g["frontages"]["width"]["farRadiusLowerBound_m"], 6.5)
        self.assertIsNone(g["frontages"]["length"]["caseCoverage"])
        oce, zx, ec = [r["ranges"] for r in self.baseline["excavators"]]
        self.assertEqual(oce["frontages"]["length"]["conflicts"], ["DEPTH"])
        self.assertEqual(zx["maxReach_m"], 6.92)
        self.assertIsNone(zx["groundReach_m"])
        self.assertEqual(ec["groundReach_m"], 9.77)
        self.assertEqual(ec["depthAt2440mmLevel_m"], 6.54)
        for limits in (zx, ec):
            self.assertIsNone(limits["reachAtCutDepth_m"])
            self.assertEqual(limits["frontages"]["width"]["status"], "COMBINED_RANGE_UNKNOWN")

    def test_frontage_changes_result_and_never_releases(self):
        f = range_study(self.dig, fixture())["frontages"]
        self.assertAlmostEqual(f["length"]["caseFarRadius_m"], math.sqrt(45))
        self.assertEqual(f["length"]["caseCoverage"]["status"], "REVIEW_REQUIRED")
        self.assertEqual(f["width"]["caseCoverage"]["status"], "RANGE_CONFLICT")
        self.assertFalse(f["length"]["caseCoverage"]["pathVerified"])
        self.assertFalse(f["width"]["caseCoverage"]["clearanceVerified"])

    def test_intermediate_knots_can_fail_cut_lift_or_both(self):
        result = self.coverage([row(-3.65), row(-2, inner=1.2), row(-1, outer=6), row(0),
                                row(1, outer=1.8), row(2)])
        self.assertEqual(result["status"], "RANGE_CONFLICT")
        self.assertEqual([(x["stage"], x["elevation_m"]) for x in result["conflicts"]],
                         [("CUT", -2), ("CUT", -1), ("LIFT", 1)])
        self.assertAlmostEqual(result["conflicts"][0]["innerMargin_m"], -0.2)
        self.assertAlmostEqual(result["conflicts"][-1]["outerMargin_m"], -0.2)

    def test_clip_endpoints_without_extrapolation(self):
        c = self.coverage([row(-4, outer=6), row(-3, outer=8), row(0), row(2)])
        self.assertAlmostEqual(c["checks"][0]["outerMargin_m"], 6.7 - math.sqrt(45))
        self.assertEqual(c["conflicts"][0]["elevation_m"], -3.65)
        unknown = self.coverage([row(-3), row(1)])
        self.assertEqual(unknown["status"], "INCOMPLETE_CHART")
        self.assertEqual(unknown["uncoveredElevations"],
                         [{"stage": "CUT", "elevation_m": -3.65}, {"stage": "LIFT", "elevation_m": 2}])
        both = self.coverage([row(-3, outer=5), row(1)])
        self.assertTrue(both["uncoveredElevations"] and both["conflicts"])
        self.assertEqual(both["status"], "RANGE_CONFLICT")

    def test_untrusted_case_rejected(self):
        for kw in ({"synthetic": 1}, {"axisOffset_m": 0}, {"dumpHeight_m": True},
                   {"nominalEnergy_kWh": float("inf")}, {"dumpRadius_m": -1}, {"latitude": 4},
                   {"physicalDispatchAllowed": True}, {"workingRange": []}, {"workingRange": "not rows"},
                   {"workingRange": [row(-4), row(-4)]}, {"workingRange": [row(0), row(-4)]},
                   {"workingRange": [row(0), row(1, outer=1)]}, {"workingRange": [row(0), []]},
                   {"workingRange": [row(0), row(1, inner=float("nan"))]},
                   {"workingRange": [row(0), dict(row(1), address="private")]},
                   {"workingRange": [row(i) for i in range(513)]}):
            with self.subTest(kw=list(kw)), self.assertRaises(ConfigError):
                range_study(self.dig, fixture(**kw))
        with self.assertRaises(ConfigError):
            build_plan(excavator_case=Path("unused"))

    def test_effective_energy_and_charge_input(self):
        budget = self.baseline["excavatorEnergy"]
        self.assertEqual(budget["storedWindowFraction"], 0.8)
        self.assertAlmostEqual(budget["minimumNominal_kWh"], 80 / 0.768)
        self.assertFalse(budget["chargingPlanVerified"])
        cases = budget["cases"]
        self.assertEqual(cases["OCE-EXC-01"]["delivered_kWh"], 23.04)
        self.assertEqual(cases["ZX85-6EB"]["deficit_kWh"], 3.2)
        self.assertAlmostEqual(cases["ZX85-6EB"]["minimumExtraInput_kWh"], 3.2 / 0.96**2)
        self.assertEqual(cases["ZX85-6EB"]["idealExtraInput_s"], 313)
        for key in ("EC230-264", "ZX85-6EB-PLUS"):
            self.assertEqual(cases[key]["deficit_kWh"], 0)
            self.assertIsNone(cases[key]["firstUnfundedTransfer"])
            self.assertFalse(cases[key]["dutyVerified"])
            self.assertEqual(cases[key]["oneChargeReplay"]["confirmedTrips"], 211)

    def test_energy_hold_reserves_only_started_transfers(self):
        cases = self.baseline["excavatorEnergy"]["cases"]
        oce = cases["OCE-EXC-01"]
        self.assertEqual(oce["wholeLoadPasses"], 180)
        self.assertEqual(oce["firstUnfundedTransfer"], 61)
        self.assertEqual(cases["ZX85-6EB"]["firstUnfundedTransfer"], 203)
        r = oce["oneChargeReplay"]
        self.assertEqual(r["state"], "HOLD_EXCAVATOR_ENERGY")
        self.assertEqual(r["confirmedTrips"], 58)
        self.assertEqual(r["elapsed_s"], self.baseline["replay"]["ledger"][60]["start_s"])
        self.assertEqual(r["balance_m3"], {"confirmed": 37.7, "inDoubt": 1.3, "unassigned": 97.875})
        self.assertFalse(r["automaticRestart"] or r["physicalDispatchAllowed"])
        self.assertEqual(self.baseline["replay"]["confirmedTrips"], 211)

    def test_earliest_event_wins_and_receipt_loss_takes_priority_at_tie(self):
        # A single hauler returns at exactly the next proposed transfer start.
        for loss, confirmed, observed in ((None, 60, False), (5, 4, True), (60, 59, True), (61, 60, False)):
            w = study(haulers=1, missing_receipt=loss)
            r = w["excavatorEnergy"]["cases"]["OCE-EXC-01"]["oneChargeReplay"]
            self.assertEqual(r["receiptLossObserved"], observed)
            self.assertEqual(r["state"], "HOLD_MISSING_RECEIPT" if observed else "HOLD_EXCAVATOR_ENERGY")
            self.assertEqual(r["confirmedTrips"], confirmed)
            self.assertAlmostEqual(sum(r["balance_m3"].values()), 136.875)
        for kw in ({"without": ("SHORE",)}, {"site_case": "C"}):
            for case in study(**kw)["excavatorEnergy"]["cases"].values():
                self.assertEqual(case["oneChargeReplay"]["state"], "BLOCKED_BEFORE_REPLAY")
                self.assertEqual(case["oneChargeReplay"]["confirmedTrips"], 0)

    def test_cli_synthetic_case_preserves_base_and_rejects_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chart.json"
            path.write_text(json.dumps(fixture(nominalEnergy_kWh=0.1, dumpHeight_m=6)), encoding="utf-8")
            args = ["build-plan", "--earthworks", "--excavator-case", str(path), "--json", "--output-dir", tmp]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(args), 0)
            p = json.loads(out.getvalue())
            w = p["details"]["earthworks"]
            self.assertIn("RANGE_CONFLICT", summary(p))
            self.assertEqual(w["workingRange"]["frontages"]["length"]["caseCoverage"]["status"], "INCOMPLETE_CHART")
            self.assertEqual(w["excavators"][1]["ranges"]["frontages"]["width"]["conflicts"],
                             ["MAX_REACH", "DUMP_HEIGHT"])
            self.assertEqual(w["excavatorEnergy"]["cases"]["INPUT"]["oneChargeReplay"]["elapsed_s"], 0)
            self.assertEqual(len(p["details"]["humanGates"]), 15)
            self.assertFalse(w["equipmentSelected"] or p["physicalAutonomyAuthorized"] or p["constructionAuthorized"])
            path.write_text('{"synthetic": true, "synthetic": false}', encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(args), 2)
            self.assertEqual((Path(tmp) / "result.json").read_text(encoding="utf-8"), out.getvalue())

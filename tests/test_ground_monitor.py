# SPDX-License-Identifier: Apache-2.0
"""Exercise anonymous investigation evidence and the storey hold sequence."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.ground_monitor import ground_monitor
from tools import build_plan_explorer

EXAMPLE = build_plan_explorer.ROOT / "examples/mansion/synthetic-ground.json"


def replay(case, storeys=3, **kwargs):
    return ground_monitor(case, storeys, upstream=kwargs.get("upstream", []),
                          pressure=kwargs.get("pressure", {"levels": []}))


class GroundMonitorTests(unittest.TestCase):
    def test_interval_crosses_threshold_and_latches_third_storey(self):
        report = replay(load_json(EXAMPLE))
        self.assertEqual(report["hold"], {"task": "CHECK-2", "reasons": ["DIFFERENTIAL_UNCERTAIN"]})
        first, second, third = report["levels"]
        self.assertEqual(first["state"], "REVIEW_REQUIRED")
        self.assertEqual(second["metrics"]["differential_mm"], {"lower": 2.2, "upper": 3.4, "limit": 3.0})
        self.assertEqual(second["metrics"]["upperDifferentialPair"], ["P1", "P2"])
        self.assertEqual(second["metrics"]["signedMovements_mm"], {"P1": 0.9, "P2": 3.7, "P3": 1.2})
        self.assertEqual(third, {"storey": 3, "state": "NOT_REPLAYED", "metrics": {}})
        for key in ("voidsExcluded", "siteCleared", "physicalLoadingAllowed", "automaticRestart", "locationDataRetained"):
            self.assertIs(report[key], False)

    def test_investigation_gaps_independent_across_zones(self):
        case = load_json(EXAMPLE)
        case["zones"][0]["boring"] = "VOID_INDICATION"
        case["zones"][1]["geophysics"] = "ANOMALY"
        case["zones"][1]["laboratory"] = "MISSING"
        report = replay(case)
        self.assertEqual(report["hold"]["task"], "GROUND")
        self.assertEqual(report["hold"]["reasons"], ["BORING_VOID_INDICATION", "GEOPHYSICS_ANOMALY", "LABORATORY_MISSING"])
        self.assertEqual(report["zones"][0]["geophysics"], "NO_INDICATION")
        self.assertTrue(all(row["state"] == "NOT_REPLAYED" for row in report["levels"]))

    def test_missing_baseline_and_incomplete_epochs(self):
        case = load_json(EXAMPLE)
        case["baseline"]["water"] = None
        report = replay(case)
        self.assertEqual(report["hold"], {"task": "MON-BASE", "reasons": ["WATER_BASELINE_MISSING"]})
        case = load_json(EXAMPLE)
        del case["levels"][1]["marks"]["P3"]
        report = replay(case)
        self.assertEqual(report["hold"]["reasons"], ["MARKS_MISSING"])
        row = report["levels"][1]["metrics"]
        self.assertEqual(row["missingMarks"], ["P3"])
        self.assertNotIn("differential_mm", row)
        case["levels"] = case["levels"][:1]
        self.assertEqual(replay(case)["hold"], {"task": "CHECK-2", "reasons": ["MONITORING_EPOCH_MISSING"]})

    def test_datum_and_groundwater_are_independent(self):
        case = load_json(EXAMPLE)
        case["levels"][0]["reference"]["value"] = 1.2  # lower bound equals limit
        case["levels"][0]["water"]["value"] = -2.6
        report = replay(case)
        self.assertEqual(report["hold"]["reasons"], ["REFERENCE_UNCERTAIN", "WATER_EXCEEDS"])
        metrics = report["levels"][0]["metrics"]
        self.assertEqual(metrics["reference_mm"], {"lower": 1.0, "upper": 1.4, "limit": 1.0})
        self.assertNotIn("signedMovements_mm", metrics)
        case["levels"][0]["reference"]["value"] = -0.8  # upper bound equals limit
        self.assertEqual(replay(case)["hold"]["reasons"], ["WATER_EXCEEDS"])

    def test_uniform_heave_keeps_sign_and_separate_pressure_hold(self):
        case = load_json(EXAMPLE)
        for level in case["levels"]:
            for key in case["baseline"]["marks"]:
                level["marks"][key]["value"] = case["baseline"]["marks"][key]["value"] + 7
        report = replay(case, pressure={"levels": [{"storey": 1, "exceeded": ["pressureLimit_kPa"]}]})
        row = report["levels"][0]["metrics"]
        self.assertEqual(row["signedMovements_mm"], {"P1": -7.0, "P2": -7.0, "P3": -7.0})
        self.assertEqual(row["differential_mm"]["upper"], 0.6)
        self.assertEqual(report["hold"]["reasons"], ["MOVEMENT_EXCEEDS", "FOUNDATION_pressureLimit_kPa"])

    def test_preceding_equipment_and_site_limits_propagate(self):
        for option, reason in (({"site_case": "C"}, "SITE_REJECT_ON_MODELED_CONSTRAINT"),
                               ({"site_case": "B"}, "SITE_ENGINEERING_REVIEW"),
                               ({"without": ["GEO-RIG"]}, "GEO-RIG"),
                               ({"without": ["GEO-WATER"]}, "GEO-WATER")):
            with self.subTest(**option):
                p = build_plan("mansion", ground_case=EXAMPLE, **option)
                self.assertEqual(p["details"]["groundMonitor"]["hold"], {"task": "GROUND", "reasons": [reason]})
                rows = {t["key"]: t for t in p["tasks"]}
                self.assertIn(reason, rows["LEVEL-1"]["includingUpstreamGaps"])
                self.assertIn(reason, rows["HANDOVER"]["includingUpstreamGaps"])
        p = build_plan("mansion", ground_case=EXAMPLE, site_case="A")
        rows = {t["key"]: t for t in p["tasks"]}
        self.assertEqual(rows["LEVEL-1"]["needs"], ("MON-BASE", "FRAME"))
        self.assertIn("DIFFERENTIAL_UNCERTAIN", rows["LEVEL-3"]["includingUpstreamGaps"])
        self.assertNotIn("DIFFERENTIAL_UNCERTAIN", rows["LEVEL-2"]["includingUpstreamGaps"])
        self.assertTrue(all(not t["physicalStartAllowed"] for t in rows.values()))

    def test_cli_strict_payload_and_previous_report_preservation(self):
        with tempfile.TemporaryDirectory() as folder:
            ground = Path(folder) / "ground.json"
            ground.write_bytes(EXAMPLE.read_bytes())
            args = ["build-plan", "--project", "mansion", "--ground-case", str(ground), "--output-dir", folder, "--json"]
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(cli.main(args), 0)
            report = Path(folder) / "result.json"
            self.assertEqual(report.read_text(), stream.getvalue())
            self.assertEqual(json.loads(stream.getvalue())["details"]["groundMonitor"]["status"], "HOLD")
            for key, value in (("latitude", 0), ("synthetic", False), ("levels", [None] * 4),
                               ("baseline", []), ("zones", [{"geophysics": []}])):
                data = load_json(EXAMPLE)
                data[key] = value
                ground.write_text(json.dumps(data), encoding="utf-8")
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(cli.main(args), 2)
                self.assertEqual(report.read_text(), stream.getvalue())
        with self.assertRaises(ConfigError):
            build_plan("yacht", ground_case=EXAMPLE)

    def test_offline_presets_share_monitor_logic(self):
        cases = build_plan_explorer._ground_cases()
        p = build_plan("mansion", ground_case=EXAMPLE)
        self.assertEqual(cases["differential"]["result"], p["details"]["groundMonitor"])
        self.assertEqual(cases["within"]["result"]["status"], "REVIEW_REQUIRED")
        self.assertEqual(cases["reference"]["result"]["hold"]["reasons"], ["REFERENCE_EXCEEDS"])

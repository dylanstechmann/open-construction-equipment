# SPDX-License-Identifier: Apache-2.0
"""Behavioral checks for the synthetic shipyard material and work queues."""

from collections import defaultdict
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.shipyard import block_plan
from tools import build_plan_explorer

FIXTURE = build_plan_explorer.ROOT / "examples/shipyard/synthetic-cruise-blocks.json"


def events(report):
    return {entry["id"]: entry for entry in report["baseline"]["ledger"]}


class ShipyardTests(unittest.TestCase):
    def test_resource_and_stock_closure(self):
        result = block_plan(load_json(FIXTURE), {})
        self.assertEqual(result["baseline"]["state"], "SIMULATED_BLOCK_SET_COMPLETE")
        self.assertEqual(result["baseline"]["erectedBlocks"], 6)
        self.assertEqual(result["baseline"]["completion_min"], 857)
        for key in ("liftVerified", "launchAuthorized", "automaticRestart",
                    "physicalValidationPerformed", "weldAcceptancePerformed"):
            self.assertIs(result[key], False)
        ledger = events(result)
        per_bay = defaultdict(list)
        for row in ledger.values():
            per_bay[row["stage"], row["bay"]].append((row["start_min"], row["end_min"]))
            for dep in row["needs"]:
                self.assertLessEqual(ledger[dep]["end_min"], row["start_min"])
        for timings in per_bay.values():
            ordered = sorted(timings)
            self.assertTrue(all(a[1] <= b[0] for a, b in zip(ordered, ordered[1:])))
        balances = result["baseline"]["materialBalance"]
        for row in balances.values():
            self.assertEqual(row["input_kg"], row["assigned_kg"] + row["unassigned_kg"])
            self.assertEqual(row["assigned_kg"], row["consumedInReplay_kg"])
            self.assertEqual(row["reservedUnspent_kg"], 0)
        parts = result["blocks"]["B1"]
        self.assertEqual(parts["assembled_kg"], 5180)
        self.assertEqual(parts["outfittedLift_kg"], 5430)
        self.assertAlmostEqual(parts["centroidOffset_m"]["x"], (1200 - 800)/5180)
        self.assertEqual(parts["transporterMargin_kg"], 1320)
        self.assertEqual(parts["gantryMargin_kg"], 1170)

    def test_stable_permutation_and_bay_frontier(self):
        data = load_json(FIXTURE)
        base = block_plan(data, {})
        data["blocks"].reverse()
        data["lots"].reverse()
        data["seams"].reverse()
        self.assertEqual(base, block_plan(data, {}))
        rows = {r["additionalBay"]: r for r in base["additionalBays"]}
        self.assertEqual([rows[s]["change_min"] for s in ("PLATE", "PANEL", "BLOCK")], [0, -220, 0])
        data["bays"]["PANEL"] = 2
        alternate = block_plan(data, {})
        self.assertEqual(alternate["baseline"]["completion_min"], rows["PANEL"]["completion_min"])
        self.assertEqual(alternate["baseline"]["materialBalance"], base["baseline"]["materialBalance"])

    def test_stale_inspection_spends_time_and_holds_only_dependents(self):
        data = load_json(FIXTURE)
        data["blocks"][1]["revision"] = 2
        result = block_plan(data, {})
        rows = events(result)
        self.assertEqual(result["baseline"]["erectedBlocks"], 1)
        self.assertIsNone(result["baseline"]["completion_min"])
        self.assertTrue(all(r["change_min"] is None for r in result["additionalBays"]))
        self.assertEqual(rows["B2/SURVEY"]["state"], "HOLD_AFTER_WORK")
        self.assertEqual(rows["B2/SURVEY"]["reasons"], ["PANEL_EVIDENCE_STALE"])
        self.assertEqual(rows["B2/BLOCK"]["state"], "UPSTREAM_HOLD")
        self.assertEqual(rows["B3/COAT"]["state"], "REPLAYED")
        self.assertEqual(rows["B3/HULL"]["blockedBy"], ["B2/HULL"])
        materials = result["baseline"]["materialBalance"]
        for row in materials.values():
            self.assertEqual(row["input_kg"], row["consumedInReplay_kg"] + row["reservedUnspent_kg"] + row["unassigned_kg"])
        self.assertEqual(materials["L3"]["reservedUnspent_kg"], 850)
        self.assertEqual(materials["L4"]["reservedUnspent_kg"], 80)

    def test_late_and_missing_stock(self):
        data = load_json(FIXTURE)
        data["lots"][2]["arrival_min"] = 600
        rows = events(block_plan(data, {}))
        self.assertEqual(rows["B1/BLOCK"]["start_min"], 600)
        self.assertLess(rows["B1/SURVEY"]["end_min"], 600)
        data["lots"][2]["arrival_min"] = None
        r = block_plan(data, {})
        rows = events(r)
        self.assertEqual(rows["B1/BLOCK"]["reasons"], ["STOCK_MISSING_L3"])
        self.assertNotIn("start_min", rows["B1/BLOCK"])
        self.assertEqual(rows["B6/SURVEY"]["state"], "REPLAYED")
        self.assertEqual(r["baseline"]["materialBalance"]["L3"]["consumedInReplay_kg"], 0)

    def test_separate_limits_and_exact_comparison(self):
        data = load_json(FIXTURE)
        data["handling"] = {"transporter_kg": 5180, "gantry_kg": 5429}
        rows = events(block_plan(data, {}))
        self.assertEqual(rows["B1/TRANSFER"]["state"], "REPLAYED")
        self.assertEqual(rows["B1/HULL"]["reasons"], ["GANTRY_MASS_EXCEEDS_INPUT"])
        self.assertEqual(rows["B2/TRANSFER"]["reasons"], ["TRANSPORTER_MASS_EXCEEDS_INPUT"])
        data["handling"]["gantry_kg"] += 1
        self.assertEqual(events(block_plan(data, {}))["B1/HULL"]["state"], "REPLAYED")

    def test_closure_checks_are_separate_and_revision_scoped(self):
        data = load_json(FIXTURE)
        data["seams"][0]["tightnessEvidence"] = None
        data["seams"][1]["jointEvidence"]["result"] = "REJECTED"
        data["blocks"][5]["revision"] = 2
        data["blocks"][5]["panelEvidence"]["revisions"] = [2]
        r = block_plan(data, {})
        rows = events(r)
        self.assertEqual(r["baseline"]["erectedBlocks"], 6)
        self.assertEqual(rows["B1-B2/CLOSE"]["reasons"], ["TIGHTNESS_EVIDENCE_MISSING"])
        self.assertEqual(rows["B2-B3/CLOSE"]["reasons"], ["JOINT_EVIDENCE_REJECTED"])
        self.assertEqual(rows["B3-B4/CLOSE"]["state"], "REPLAYED")
        self.assertEqual(rows["B5-B6/CLOSE"]["reasons"], ["JOINT_EVIDENCE_STALE", "TIGHTNESS_EVIDENCE_STALE"])
        self.assertIsNone(r["baseline"]["completion_min"])

    def test_route_propagates_outage_and_synthetic_closure_hold(self):
        plan = build_plan("cruise", blocks=FIXTURE, without=("GANTRY",))
        result = plan["details"]["blockPlan"]
        self.assertEqual(events(result)["B5/HULL"]["reasons"], ["UNAVAILABLE_GANTRY"])
        self.assertEqual(events(result)["B5/TRANSFER"]["state"], "REPLAYED")
        self.assertEqual(result["baseline"]["erectedBlocks"], 0)
        rows = {t["key"]: t for t in plan["tasks"]}
        self.assertIn("B5_BLOCK_STUDY_HOLD", rows["FLOAT"]["includingUpstreamGaps"])
        self.assertFalse(plan["launchAuthorized"] or any(t["physicalStartAllowed"] for t in rows.values()))

    def test_invalid_identity_stock_geometry_and_graph(self):
        mutations = (
            lambda d: d["lots"][0].update(mass_kg=2000),
            lambda d: d["lots"][0].update(kind=[]),
            lambda d: d["blocks"][0].update(revision=True),
            lambda d: d["blocks"][0]["allocations"].append(d["blocks"][0]["allocations"][0]),
            lambda d: d["seams"].pop(),
            lambda d: d["seams"][0].update(blocks=["B2", "B1"]),
            lambda d: d.update(erectionOrder=["B1"]*6),
            lambda d: d["bays"].update(HULL=2),
            lambda d: d.update(dockLatitude=0),
            lambda d: d["blocks"][0]["allocations"][0]["offset_m"].update(x=float("nan")),
        )
        for apply in mutations:
            data = load_json(FIXTURE)
            apply(data)
            with self.assertRaises(ConfigError):
                block_plan(data, {})

    def test_cli_round_trip_and_no_partial_output_on_error(self):
        with tempfile.TemporaryDirectory() as temp:
            case = Path(temp) / "test.json"
            case.write_bytes(FIXTURE.read_bytes())
            args = ["build-plan", "--project", "cruise", "--block-plan", str(case), "--output-dir", temp, "--json"]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(args), 0)
            report = Path(temp) / "result.json"
            self.assertEqual(report.read_text(encoding="utf-8"), out.getvalue())
            self.assertEqual(json.loads(out.getvalue())["details"]["blockPlan"]["baseline"]["completion_min"], 857)
            case.write_text('{"synthetic": false}', encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(args), 2)
            self.assertEqual(report.read_text(encoding="utf-8"), out.getvalue())
        with self.assertRaises(ConfigError):
            build_plan("mansion", blocks=FIXTURE)

    def test_bundled_cases_share_cli_model(self):
        cases = build_plan_explorer._shipyard_cases("cruise", build_plan_explorer._steel_cases("cruise"))
        self.assertEqual(cases["baseline"]["result"], build_plan("cruise", blocks=FIXTURE)["details"]["blockPlan"])
        self.assertEqual(cases["expanded"]["result"]["baseline"]["completion_min"], 637)
        self.assertIsNone(cases["seam"]["result"]["baseline"]["completion_min"])

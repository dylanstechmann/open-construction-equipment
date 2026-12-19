# SPDX-License-Identifier: Apache-2.0
"""Regression tests for a synthetic linked-arm cycle and its planner holds."""

from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.excavator_cycle import (
    Arm, Box, _sample, _segment_box_distance, _sweep, excavator_cycle,
)
from open_construction_equipment.resources import default_data_root


ROOT = default_data_root()
DIRECTORY = ROOT / "examples/earthworks"
RETRACTED = DIRECTORY / "synthetic-arm-cycle.json"
EXTENDED = DIRECTORY / "synthetic-extended-arm-cycle.json"
MISSION = DIRECTORY / "synthetic-native-mission.json"
CONCRETE = ROOT / "examples/concrete/synthetic-bunker.json"


class ExcavatorCycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dig = build_plan()["details"]["excavation"]

    def check_case(self, **changes):
        return excavator_cycle(self.dig, {**load_json(RETRACTED), **changes})

    def test_models_cut_dimensions_and_closes_the_loop(self):
        result = self.check_case()
        self.assertEqual(result["state"], "SIMULATED_CLEAR")
        self.assertEqual(tuple(result["cut"]["low"]), (0.6, -3.0, -3.65))
        self.assertEqual(tuple(result["cut"]["high"]), (5.6, 3.0, 0))
        self.assertAlmostEqual(result["waypoints"]["dig"]["tip_m"][2], -3.35)
        self.assertEqual([(row["from"], row["to"]) for row in result["segments"]],
                         [("dig", "lift"), ("lift", "approach"), ("approach", "tip"), ("tip", "clear"),
                          ("clear", "return"), ("return", "dig")])
        for row in result["waypoints"].values():
            for got, target in zip(row["points_m"][-1], row["tip_m"], strict=True):
                self.assertAlmostEqual(got, target, places=10)
        self.assertTrue(all(segment["lowerMargin_m"] > 0 for segment in result["segments"]))
        self.assertGreater(result["withdrawalMargin_m"], 0)
        self.assertFalse(any(result[k] for k in ("physicalValidationPerformed", "machinePairVerified",
                                                 "physicalDispatchAllowed")))

    def test_reachable_waypoints_can_sweep_through_the_far_wall(self):
        result = excavator_cycle(self.dig, load_json(EXTENDED))
        self.assertTrue(all(not row["reasons"] for row in result["waypoints"].values()))
        self.assertEqual(result["state"], "HELD")
        outbound, inbound = result["segments"][0], result["segments"][-1]
        for leg, fraction in ((outbound, .25), (inbound, .75)):
            self.assertEqual(leg["state"], "SWEPT_CLEARANCE_CONFLICT")
            self.assertEqual(leg["witness"]["obstacle"], "GROUND-FAR")
            self.assertEqual(leg["witness"]["fraction"], fraction)
            self.assertLess(leg["witness"]["margin_m"], 0)
            self.assertIsNone(leg["lowerMargin_m"])

    def test_short_arm_and_limited_slew_produce_distinct_holds(self):
        arm = load_json(RETRACTED)["arm"]
        short = self.check_case(arm={**arm, "lengths_m": [3., 2., .55]})
        self.assertEqual(short["waypoints"]["dig"]["reasons"], ["WRIST_OUTSIDE_LINK_REACH"])
        wrist = short["waypoints"]["dig"]["wristReach"]
        self.assertGreater(wrist["required_m"], wrist["outer_m"])
        self.assertEqual(wrist["outer_m"], 5.)
        limited = self.check_case(arm={**arm, "limits_deg": {**arm["limits_deg"], "slew": [-10, 45]}})
        self.assertIn("SLEW_ANGLE_LIMIT", limited["waypoints"]["tip"]["reasons"])
        self.assertEqual(limited["segments"][1]["state"], "POSE_HELD")
        other = self.check_case(frontage="width")
        self.assertEqual(other["cut"]["high"][:2], (6.6, 2.5))

    def test_high_rim_and_receiver_overlap_hold_independently(self):
        receiver = load_json(RETRACTED)["receiver"]
        raised = self.check_case(receiver={**receiver, "rim_m": 3.25})
        self.assertIn("RELEASE_POINT_OUTSIDE_CLEAR_OPENING", {r["state"] for r in raised["conflicts"]})
        overlap = self.check_case(receiver={**receiver, "y_m": [1.0, 2.5]})
        self.assertIn("RECEIVER_FOOTPRINT_OVER_CUT", {r["state"] for r in overlap["conflicts"]})

    def test_vertical_drop_and_return_footprint_checks(self):
        box = {"id": "SIM-PROTRUSION", "low": [2.1, 4.8, 1.9], "high": [2.3, 5.0, 2.1]}
        placed = self.check_case(obstacles=[box])
        self.assertIn("RELEASE_PATH_OBSTRUCTED", {r["state"] for r in placed["conflicts"]})
        poses = load_json(RETRACTED)["waypoints"]
        arm = load_json(RETRACTED)["arm"]
        arm_block = self.check_case(
            arm={**arm, "limits_deg": {**arm["limits_deg"], "bucket": [-180, 180]}},
            waypoints={**poses, "tip": {**poses["tip"], "pitch_deg": 90}},
        )
        self.assertIn(("RELEASE_OBSTRUCTED_BY_ARM", "stick"),
                      {(r["state"], r.get("part")) for r in arm_block["conflicts"]})
        overhang = self.check_case(waypoints={**poses, "return": poses["approach"]})
        self.assertIn("ARM_OVER_RECEIVER_AT_RETURN", {r["state"] for r in overhang["conflicts"]})

    def test_segment_to_box_catches_face_edge_corner_and_interior(self):
        box = Box("TEST", (0, 0, 0), (1, 1, 1))
        examples = (
            ((-2, .5, .5), (2, .5, .5), 0.),
            ((-.5, -.5, -.5), (-.5, -.5, -.5), math.sqrt(.75)),
            ((-1, 0, 2), (0, -1, 2), math.sqrt(1.5)),
            ((-2, .5, 2), (2, .5, 2), 1.),
            ((-1, .5, .5), (0, .5, .5), 0.),
        )
        for start, end, expected in examples:
            with self.subTest(start=start, end=end):
                self.assertAlmostEqual(_segment_box_distance(start, end, box), expected)
                self.assertAlmostEqual(_segment_box_distance(end, start, box), expected)

    def test_adaptive_sweep_resolves_thin_quarter_arc_obstacle(self):
        arm = Arm(0, (2, 1, .5), (.02, .02, .02), ((-math.pi, math.pi),) * 4, -1)
        start = (0, math.radians(-20), 0, 0)
        end = (0, math.radians(20), 0, 0)
        quarter_tip = arm.points((0, math.radians(-10), 0, 0))[1]
        block = Box("QUARTER", tuple(v - .01 for v in quarter_tip), tuple(v + .01 for v in quarter_tip))
        for pose in (start, (0, 0, 0, 0), end):
            self.assertGreater(_sample(arm, pose, (block,), .005, (0, 0, 0), 0)[0], 0.)
        result = _sweep(arm, start, end, (block,), .005)
        self.assertEqual(result["state"], "SWEPT_CLEARANCE_CONFLICT")
        self.assertEqual(result["witness"]["fraction"], .25)

    def test_tangent_boundary_stays_unresolved(self):
        arm = Arm(0, (2, 1, .5), (.02, .02, .02), ((-math.pi, math.pi),) * 4, -1)
        block = Box("CONTACT", (.9, .03, -.2), (1.1, .04, .2))
        result = _sweep(arm, (0, 0, 0, 0), (0, 0, 0, 0), (block,), .01)
        self.assertEqual(result["state"], "SWEPT_CLEARANCE_UNRESOLVED")
        self.assertIsNone(result["lowerMargin_m"])

    def test_geometry_holds_mission_and_concrete_before_work(self):
        options = {"haulers": 3, "earthworks": "levelled", "mission_case": MISSION, "concrete_case": CONCRETE}
        held = build_plan(arm_cycle_case=EXTENDED, **options)
        details = held["details"]
        replay = details["earthworks"]["mission"]
        self.assertEqual(replay["state"], "BLOCKED_BEFORE_REPLAY")
        self.assertEqual(replay["hold"]["reasons"], ["EXCAVATOR_CYCLE_HELD"])
        self.assertEqual(replay["trace"], [])
        self.assertEqual(details["concreteFlow"]["baseline"]["volumeBalance_m3"]["placed"], 0)
        tasks = {j["key"]: j for j in held["tasks"]}
        for key in ("BW-008", "BW-009", "BW-014"):
            self.assertIn("EXCAVATOR_CYCLE_HELD", tasks[key]["includingUpstreamGaps"])
        self.assertEqual(len(details["humanGates"]), 15)
        self.assertFalse(any(row["physicalStartAllowed"] for row in held["tasks"]))

        baseline = build_plan(arm_cycle_case=RETRACTED, **options)
        self.assertEqual(baseline["details"]["earthworks"]["mission"]["confirmedTrips"], 211)
        self.assertEqual(baseline["details"]["concreteFlow"]["baseline"]["volumeBalance_m3"]["placed"], 17.6625)
        # A clear geometric sweep cannot supply a destination receipt.
        later = build_plan(arm_cycle_case=RETRACTED, missing_receipt=5, **options)
        self.assertEqual(later["details"]["earthworks"]["mission"]["confirmedTrips"], 4)
        standalone = build_plan(arm_cycle_case=EXTENDED, concrete_case=CONCRETE)
        self.assertIn("EXCAVATOR_CYCLE_HELD", standalone["details"]["concreteFlow"]["baseline"]["hold"]["reasons"])

    def test_case_requires_anonymous_scope_and_matching_mission_revision(self):
        for changes in ({"coordinates": [1, 2]}, {"synthetic": 1}, {"revision": "21 MAIN ROAD"},
                        {"clearance_m": math.nan}, {"obstacles": [{"id": "SIM-D", "low": [0, 0], "high": [1, 1]}]}):
            with self.subTest(changes=changes), self.assertRaises(ConfigError):
                self.check_case(**changes)
        with self.assertRaises(ConfigError):
            build_plan("mansion", arm_cycle_case=RETRACTED)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "arm.json"
            doc = deepcopy(load_json(RETRACTED))
            doc["revision"] = "SIM-R2"
            path.write_text(json.dumps(doc))
            report = build_plan(arm_cycle_case=path, earthworks="levelled", haulers=3, mission_case=MISSION)
            self.assertEqual(report["details"]["earthworks"]["mission"]["hold"]["reasons"],
                             ["EXCAVATOR_CYCLE_REVISION_MISMATCH"])

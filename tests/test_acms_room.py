# SPDX-License-Identifier: Apache-2.0
"""Acceptance checks for the ACMS-01 room lifecycle and shared replay geometry."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import math
from pathlib import Path
import re
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from open_construction_equipment import acms_room as room
from open_construction_equipment.acms_workcell import SCENARIOS as WORKCELL_SCENARIOS
from open_construction_equipment.acms_workcell import glb_snapshot, replay as workcell_replay, snapshot_boxes
from open_construction_equipment.acms_workcell_studio import WORKCELL_HTML_REL
from open_construction_equipment.cli import main


class RoomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = {scenario: room.replay(scenario) for scenario in room.SCENARIOS}

    def frames(self, scenario):
        return {frame["event"]: frame for frame in self.traces[scenario]["frames"]}

    def test_nominal_assembly_and_lifecycle_preserve_the_finished_room(self):
        self.assertEqual(room.SCHEMA, "material-to-mansion/room-assembly/1")
        frames = self.frames("nominal")
        self.assertEqual(frames["commissioned"]["installed"], sorted(room.KIT_TASKS))
        self.assertEqual(frames["commissioned"]["cartridge"], room.ORIGINAL)
        self.assertEqual(frames["restored"]["cartridge"], room.SPARE)
        self.assertEqual(frames["restored"]["coordination"]["custody"][room.ORIGINAL], "returns")
        completed = set(frames["commissioned"]["visible_ids"]) - {"water-original", "water-spare"}
        for key in completed:
            self.assertEqual(frames["commissioned"]["positions_m"][key], frames["restored"]["positions_m"][key])
        self.assertIsNone(frames["cartridge-withdrawn"]["cartridge"])
        self.assertEqual(frames["cartridge-withdrawn"]["coordination"]["custody"][room.ORIGINAL], "crawler")
        for frame in self.traces["nominal"]["frames"][frames["isolated"]["step"]:frames["restored"]["step"]]:
            self.assertEqual(
                frame["systems"],
                {"water": "Isolated", "electric": "Online", "drain": "Online", "air": "Online"},
            )
        self.assertEqual(frames["restored"]["coordination"]["status"], "available")
        self.assertLess(frames["crawler-cleared"]["step"], frames["restored"]["step"])
        self.assertTrue(all(status == "Online" for status in frames["restored"]["systems"].values()))

    def test_cassette_hold_leaves_kit_in_gantry_custody_until_resurvey(self):
        frames = self.frames("cassette-seat-retry")
        ready, held, surveyed, installed = (
            frames[event] for event in ("walls-at-seat", "seat-held", "seat-resurveyed", "walls-installed")
        )
        for key in ("positions_m", "installed", "completed"):
            self.assertEqual(ready[key], held[key])
            self.assertEqual(held[key], surveyed[key])
        self.assertNotIn("walls", held["installed"])
        self.assertTrue(held["held"])
        self.assertEqual(held["check"]["status"], "held")
        self.assertEqual(held["coordination"]["custody"]["WALLS"], "gantry")
        self.assertEqual(installed["coordination"]["custody"]["WALLS"], "room")
        self.assertIn("restored", frames)

    def test_failed_branch_confirmation_blocks_finish_and_commissioning(self):
        frames = self.frames("failed-branch-inspection")
        held = frames["branch-held"]
        self.assertEqual(held["task"], "test-water")
        self.assertEqual(held["systems"]["water"], "Installed")
        self.assertIn("observation missing", held["check"]["detail"])
        self.assertNotIn("test-water", held["completed"])
        self.assertFalse({"finish-installed", "commissioned"} & frames.keys())

    def test_cover_geometry_holds_before_the_finish_moves(self):
        frames = self.frames("blocked-finish-closure")
        staged, held = frames["finish-staged"], frames["finish-held"]
        self.assertEqual(held["check"]["blocker_id"], "cover-flange")
        self.assertLess(held["check"]["witness_m"], 0)
        self.assertGreater(self.frames("nominal")["access-proved"]["check"]["lower_m"], 0)
        self.assertEqual(held["positions_m"], staged["positions_m"])
        self.assertEqual(held["coordination"]["custody"]["FINISH"], "handoff")
        trace = self.traces["blocked-finish-closure"]
        actual = next(box for box in snapshot_boxes(trace, held["step"]) if box.id == "cover-flange")
        self.assertNotEqual(actual.footprint(), held["check"]["blocker_outline_m"])
        self.assertNotIn("finish-installed", frames)

    def test_failed_replacement_keeps_the_seat_and_other_branches(self):
        frames = self.frames("failed-replacement-verification")
        seated, held = frames["cartridge-seated"], frames["replacement-held"]
        self.assertEqual(seated["positions_m"], held["positions_m"])
        self.assertEqual(held["cartridge"], room.SPARE)
        self.assertEqual(held["coordination"]["custody"][room.SPARE], "rack")
        self.assertEqual(
            held["systems"],
            {"water": "Isolated", "electric": "Online", "drain": "Online", "air": "Online"},
        )
        self.assertNotIn("restored", frames)

    def test_directed_port_check_rejects_missed_and_cross_keyed_outlets(self):
        trace = self.traces["nominal"]
        commissioned = self.frames("nominal")["commissioned"]
        installed, ports, links = commissioned["installed"], trace["ports"], commissioned["links"]
        for branch in trace["systems"]:
            self.assertTrue(room.verify_route(branch, installed, ports, links))
            edge = next(row for row in links if row[0] == branch)
            with self.subTest(branch=branch):
                self.assertFalse(room.verify_route(branch, installed, ports, [row for row in links if row != edge]))
                self.assertFalse(room.verify_route(branch, installed, ports, [*links, edge]))
                self.assertFalse(room.verify_route(branch, installed, ports, [*links[:-1], (branch, edge[1], "sink-feed")]))
        wrong = [
            ("water", source, "unused-feed") if target == "sink-feed" else (channel, source, target)
            for channel, source, target in links
        ]
        self.assertFalse(room.verify_route("water", installed, {**ports, "unused-feed": ("water", "in")}, wrong))

    def test_every_frame_respects_dependency_custody_and_pose_invariants(self):
        for scenario, trace in self.traces.items():
            previous_custody = trace["frames"][0]["coordination"]["custody"].copy()
            for frame in trace["frames"]:
                with self.subTest(scenario=scenario, event=frame["event"]):
                    completed = set(frame["completed"])
                    self.assertTrue(all(set(room.TASKS[task]) <= completed for task in completed))
                    self.assertTrue(set(frame["installed"]) <= completed)
                    self.assertEqual(set(frame["visible_ids"]), set(frame["positions_m"]))
                    state = frame["coordination"]
                    for receipt in state["transfers"]:
                        self.assertEqual(receipt["outcome"], "accepted")
                        self.assertEqual(previous_custody[receipt["serial"]], receipt["source"])
                        previous_custody[receipt["serial"]] = receipt["recipient"]
                    self.assertEqual(state["custody"], previous_custody)
                    if frame["motion"] and frame["motion"]["poses"]:
                        self.assertEqual(frame["check"]["status"], "clear")
                        self.assertEqual(state["lease"]["actor"], state["occupant"])
                        for part, pose in frame["motion"]["poses"][-1].items():
                            self.assertEqual(pose[:3], list(frame["positions_m"][part]))
                            self.assertEqual(pose[3], frame["yaw_deg"].get(part, 0))

    def test_exports_match_the_visible_state_before_after_and_during_a_hold(self):
        for scenario, event in (
            ("nominal", "walls-installed"),
            ("nominal", "cartridge-withdrawn"),
            ("blocked-finish-closure", "finish-held"),
        ):
            with self.subTest(event=event):
                trace = self.traces[scenario]
                step = self.frames(scenario)[event]["step"]
                boxes = snapshot_boxes(trace, step)
                glb = glb_snapshot(trace, step)
                length = struct.unpack_from("<I", glb, 12)[0]
                data = json.loads(glb[20:20 + length])
                scad = room.scad_snapshot(trace, step)
                self.assertEqual([box.id for box in boxes], [node["name"] for node in data["nodes"]])
                scad_rows = re.findall(r"envelope\(\[([^\]]+)\], \[([^\]]+)\].+?// ([\w-]+)", scad)
                self.assertEqual([row[2] for row in scad_rows], [box.id for box in boxes])
                for box, node, row in zip(boxes, data["nodes"], scad_rows, strict=True):
                    x, y, z = box.xyz
                    dx, dy, dz = box.size
                    self.assertEqual(node["translation"], [x, z, -y])
                    self.assertEqual(node["scale"], [dx, dz, dy])
                    half_yaw = math.radians(box.yaw_deg) / 2
                    self.assertEqual(
                        node.get("rotation", [0, 0, 0, 1]),
                        [0, math.sin(half_yaw), 0, math.cos(half_yaw)],
                    )
                    for value, dimensions in ((row[0], box.xyz), (row[1], box.size)):
                        for mm, metres in zip(map(float, value.split(",")), dimensions, strict=True):
                            self.assertAlmostEqual(mm, 1000 * metres, places=4)
        trace = self.traces["nominal"]
        step = self.frames("nominal")["cartridge-withdrawn"]["step"]
        self.assertEqual(glb_snapshot(trace, step), (ROOT / "docs/room-assembly.glb").read_bytes())
        self.assertEqual(
            room.scad_snapshot(trace, step),
            (ROOT / "projects/acms01/cad/room-assembly.scad").read_text(encoding="utf-8"),
        )

    def test_room_cli_and_embedded_traces(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as scratch, redirect_stdout(output):
            path = Path(scratch) / "room.glb"
            self.assertEqual(
                main([
                    "acms-workcell",
                    "--study",
                    "room-assembly",
                    "--scenario",
                    "blocked-finish-closure",
                    "--glb",
                    str(path),
                ]),
                0,
            )
            data = json.loads(output.getvalue())
            self.assertEqual(data["schema"], room.SCHEMA)
            self.assertEqual(data["frames"][-1]["event"], "finish-held")
            self.assertEqual(glb_snapshot(data, len(data["frames"]) - 1), path.read_bytes())
            with redirect_stderr(io.StringIO()):
                self.assertEqual(
                    main(["acms-workcell", "--study", "room-assembly", "--step", "-1", "--glb", str(path)]),
                    2,
                )

        # CLI --json exports corpus + both replay dicts
        json_out = io.StringIO()
        with redirect_stdout(json_out):
            self.assertEqual(main(["acms-workcell", "--root", str(ROOT), "--json"]), 0)
        bundle = json.loads(json_out.getvalue())
        self.assertEqual(set(bundle["room"]), set(room.SCENARIOS))
        self.assertEqual(set(bundle["workcell"]), set(WORKCELL_SCENARIOS))
        self.assertEqual(bundle["workcell"]["nominal"], json.loads(json.dumps(workcell_replay("nominal"))))

        html = (ROOT / WORKCELL_HTML_REL).read_text(encoding="utf-8")
        script = re.search(r'<script type="application/json" id="acms-bundle">\n(.*?)\n</script>', html, re.S)
        self.assertIsNotNone(script)
        embedded = json.loads(script.group(1))["room"]
        self.assertEqual(embedded, json.loads(json.dumps(self.traces)))


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Numerical and planner regressions for gravity-only excavation load screening."""

from copy import deepcopy
from dataclasses import replace
import json
import math
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.excavator_cycle import JOINTS, excavator_cycle
from open_construction_equipment.excavator_load import Leg, Tracks, _leg_check, _parse, loaded_arm, pass_loads
from open_construction_equipment.resources import default_data_root


ROOT = default_data_root()
FOLDER = ROOT / "examples/earthworks"
ARM = FOLDER / "synthetic-arm-cycle.json"
LOAD = FOLDER / "synthetic-arm-load.json"
MISSION = FOLDER / "synthetic-native-mission.json"
CONCRETE = ROOT / "examples/concrete/synthetic-bunker.json"
OPTIONS = {"arm_cycle_case": ARM, "arm_load_case": LOAD, "earthworks": "levelled", "haulers": 3}


class ExcavatorLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_plan(**OPTIONS, mission_case=MISSION, concrete_case=CONCRETE)
        cls.load = cls.report["details"]["excavatorLoad"]
        cls.cycle = cls.report["details"]["excavatorCycle"]
        cls.document = load_json(LOAD)
        cls.model = _parse(cls.document)

    def test_bucket_passes_conserve_spoil_and_use_density(self):
        data = self.load["payload"]
        self.assertEqual(data["totalPasses"], 632)
        self.assertEqual(data["maximum"], {"volume_cm3": 280000, "payload_kg": 392.0, "passes": 421,
                                            "firstTransfer": 1, "firstPass": 1})
        self.assertEqual(sum(band["passes"] * band["volume_cm3"] for band in data["bands"]), 136_875_000)
        self.assertEqual(sum(band["passes"] * band["payload_kg"] for band in data["bands"]), 191625.0)
        self.assertTrue(any(band["volume_cm3"] < 90000 for band in data["bands"]))
        self.assertEqual(pass_loads([{"volume_cm3": 280001, "bucketPasses": 2, "transfer": 5}],
                                    280000, 2090)["bands"][0],
                         {"volume_cm3": 1, "payload_kg": .00209, "passes": 1, "firstTransfer": 5, "firstPass": 2})
        with self.assertRaises(ConfigError):
            pass_loads([{"volume_cm3": 280001, "bucketPasses": 1, "transfer": 5}], 280000, 2090)

    def test_two_track_pressure_balances_weight_and_first_moments(self):
        tracks = Tracks((0, 0), 2, .25, 1, 400)
        mean = tracks.pressure(120., 0., 0.)
        self.assertEqual(mean["minimum_kPa"], 30.)
        self.assertEqual(mean["leftTrack_kN"], 60.)
        # Partition each field at its geometric center. Gaussian quadrature
        # exactly integrates this pressure and its first moments.
        weight, mx, my = 120., 10., 23.
        report = tracks.pressure(weight, mx, my)
        pressure_total, x_moment, y_moment, left = 0., 0., 0., 0.
        for sign in (-1., 1.):
            for ix in (-1., 1.):
                for iy in (-1., 1.):
                    x, y = ix * tracks.a / math.sqrt(3), sign * tracks.d + iy * tracks.b / math.sqrt(3)
                    p = weight / tracks.area + mx * x / tracks.jx + my * y / tracks.jy
                    d_load = p * tracks.area / 8
                    pressure_total += d_load
                    x_moment += d_load * x
                    y_moment += d_load * y
                    if sign > 0:
                        left += d_load
        for a, b in zip((pressure_total, x_moment, y_moment, left), (weight, mx, my, report["leftTrack_kN"])):
            self.assertAlmostEqual(a, b)
        self.assertEqual(tracks.pressure(weight, weight * tracks.a / 3, 0)["minimum_kPa"], 0.)
        self.assertGreater(tracks.pressure(weight, weight * tracks.a / 3, 0)["longitudinalTipMargin_kNm"], 0.)

    def test_rotating_moment_can_fail_full_contact_between_clear_endpoints(self):
        start = (0., 0., -1., -.2)
        model = self.model
        leg = Leg.create(model, (1., 1., 1.), 0., start, (math.pi / 2, *start[1:]))
        # Keep only a rotating upperworks moment, to isolate the support mechanics.
        tracks = model.tracks
        rate = 50 * math.pi / 2
        leg = replace(leg, coefficients=(0., 0., 0.), house=50., weight=100., bias=(0., 0.),
                      tip_rate=rate, pressure_rate=rate * (tracks.a / tracks.jx + (tracks.d + tracks.b) / tracks.jy),
                      torque_rates=(0., 0., 0.))
        for yaw in (0., math.pi / 2):
            self.assertGreater(leg.inspect((yaw, *start[1:]), 0.)[0]["TRACK_CONTACT"], 0.)
        result = _leg_check(leg, start)
        self.assertEqual(result["state"], "LIMIT_CONFLICT")
        self.assertIn("TRACK_CONTACT", result["hold"]["reasons"])
        self.assertEqual(result["hold"]["fraction"], .5)

    def test_lever_is_derivative_of_cylinder_length_and_direction_is_preserved(self):
        cylinder = self.model.cylinders[2]
        for angle in (-1.5, -.7, .3):
            length, cross = cylinder.geometry(angle)
            eps = 1e-5
            slope = (cylinder.geometry(angle + eps)[0] - cylinder.geometry(angle - eps)[0]) / (2 * eps)
            self.assertAlmostEqual(cross / length, slope, places=8)
        pose = (0., .4, -.8, -.5)
        leg = Leg.create(self.model, (5., 3., 1.), 400., pose, pose)
        row = leg.inspect(pose, 0.)[2]["cylinders"]
        self.assertGreater(row["boom"]["force_kN"], 0.)
        self.assertLess(row["bucket"]["force_kN"], 0.)
        self.assertAlmostEqual(row["bucket"]["retract_MPa"],
                               -row["bucket"]["force_kN"] / (1000 * self.model.cylinders[2].rod_side_area))

    def test_dead_center_cannot_prove_even_zero_torque(self):
        cap = replace(self.model.cylinders[0], parent=(1., 0.), child=(.5, 0.), length=(.1, 1.9))
        model = replace(self.model, cylinders=(cap, *self.model.cylinders[1:]))
        start, end = (0., -.2, -1., -.2), (0., .2, -1., -.2)
        leg = Leg.create(model, (1., 1., 1.), 0., start, end)
        leg = replace(leg, coefficients=(0., 0., 0.), house=0., bias=(0., 0.),
                      torque_rates=(0., 0., 0.), tip_rate=0., pressure_rate=0.)
        run = _leg_check(leg, start, max_depth=7)
        self.assertEqual(run["state"], "UNRESOLVED_BOUNDS")
        self.assertIn("BOOM_LEVERAGE", run["hold"]["reasons"])
        self.assertIsNone(run["minBoundMargins"])

    def test_nominal_geometry_and_load_bind_to_mission_and_placement(self):
        p = self.report
        self.assertEqual(self.load["state"], "SIMULATED_CLEAR")
        self.assertEqual(len(self.load["legs"]), 9)
        self.assertEqual(sum(row["payload_kg"] == 392 for row in self.load["legs"]), 3)
        self.assertTrue(all(m > 0 for m in self.load["minBoundMargins"].values()))
        lever = self.load["worstSamples"]["BOOM_LEVERAGE"]
        self.assertEqual(lever["margin"], abs(lever["cylinders"]["boom"]["lever_m"]))
        self.assertLess(self.load["minBoundMargins"]["BOOM_LEVERAGE"], lever["margin"])
        self.assertEqual(p["details"]["earthworks"]["mission"]["confirmedTrips"], 211)
        self.assertEqual(p["details"]["concreteFlow"]["baseline"]["volumeBalance_m3"]["placed"], 17.6625)
        self.assertFalse(any(self.load[k] for k in ("physicalValidationPerformed", "machineCapacityRated",
                                                  "siteSupportVerified", "physicalDispatchAllowed")))

    def test_dense_spoil_holds_before_any_work_even_with_a_later_receipt_fault(self):
        p = build_plan(**OPTIONS, density=2090, mission_case=MISSION, concrete_case=CONCRETE, missing_receipt=5)
        load = p["details"]["excavatorLoad"]
        self.assertEqual(load["payload"]["maximum"]["payload_kg"], 585.2)
        self.assertEqual(load["state"], "HELD")
        self.assertIn("TRACK_CONTACT", load["reasons"])
        self.assertIn("TRACK_PRESSURE_LIMIT", load["reasons"])
        peak = load["worstSamples"]["TRACK_CONTACT"]
        self.assertGreater(peak["ground"]["longitudinalTipMargin_kNm"], 0)
        self.assertEqual(p["details"]["earthworks"]["mission"]["hold"]["reasons"], ["EXCAVATOR_LOAD_HELD"])
        self.assertEqual(p["details"]["earthworks"]["mission"]["trace"], [])
        self.assertEqual(p["details"]["concreteFlow"]["baseline"]["volumeBalance_m3"]["placed"], 0)
        for task in ("BW-008", "BW-009", "BW-014"):
            row = next(r for r in p["tasks"] if r["key"] == task)
            self.assertIn("EXCAVATOR_LOAD_HELD", row["includingUpstreamGaps"])
        self.assertEqual(len(p["details"]["humanGates"]), 15)
        standalone = build_plan(**OPTIONS, density=2090, concrete_case=CONCRETE)
        self.assertIn("EXCAVATOR_LOAD_HELD", standalone["details"]["concreteFlow"]["baseline"]["hold"]["reasons"])

    def test_wrong_path_identity_and_track_support_over_void_prevent_analysis(self):
        path = load_json(ARM)
        path["waypoints"]["clear"]["pitch_deg"] = -95
        dig = self.report["details"]["excavation"]
        other = excavator_cycle(dig, path)
        self.assertEqual(other["state"], "SIMULATED_CLEAR")
        mismatch = loaded_arm(other, self.document, self.load["payload"])
        self.assertEqual(mismatch["reasons"], ["CYCLE_IDENTITY_MISMATCH"])
        self.assertEqual(mismatch["legs"], [])
        self.assertNotEqual(mismatch["loadCaseCycle"]["digest"], mismatch["cycleDigest"])
        truncated = {**self.cycle, "segments": self.cycle["segments"][3:]}
        self.assertEqual(loaded_arm(truncated, self.document, self.load["payload"])["reasons"],
                         ["INCOMPLETE_ARM_CYCLE"])
        overlap = deepcopy(self.document)
        overlap["tracks"]["center_m"] = [0, 0]
        held = loaded_arm(self.cycle, overlap, self.load["payload"])
        self.assertEqual(held["tracksOverCut"], ["left", "right"])
        self.assertEqual(held["reasons"], ["TRACK_FOOTPRINT_OVER_CUT"])
        self.assertFalse(held["worstSamples"])

    def test_small_pressure_comparator_holds_with_the_same_track_result(self):
        changed = deepcopy(self.document)
        changed["cylinders"]["boom"]["differentialAllowance_MPa"] = 22.
        held = loaded_arm(self.cycle, changed, self.load["payload"])
        self.assertEqual(held["reasons"], ["BOOM_EXTEND_PRESSURE"])
        self.assertEqual(held["worstSamples"]["TRACK_CONTACT"]["ground"],
                         self.load["worstSamples"]["TRACK_CONTACT"]["ground"])

    def test_case_scope_rod_geometry_and_private_data(self):
        with self.assertRaises(ConfigError):
            build_plan(arm_load_case=LOAD, arm_cycle_case=ARM)
        for edit in ({"synthetic": 1}, {"address": "bad"}, {"cycleDigest": "mismatch"}):
            with self.subTest(edit=edit), self.assertRaises(ConfigError):
                _parse({**self.document, **edit})
        for bad_peak in (math.nan, -20, True):
            with self.subTest(payload=bad_peak), self.assertRaises(ConfigError):
                loaded_arm(self.cycle, self.document, {"maximum": {"payload_kg": bad_peak}})
        bad = deepcopy(self.document)
        bad["cylinders"]["stick"]["rod_m"] = bad["cylinders"]["stick"]["bore_m"]
        with self.assertRaises(ConfigError):
            _parse(bad)

# SPDX-License-Identifier: Apache-2.0
"""Hydrostatic arithmetic, berth evidence and waterborne custody regressions."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.float_out import Band, float_out, waterplane
from open_construction_equipment.resources import default_data_root
from open_construction_equipment.shipyard import block_plan


ROOT = default_data_root()
FOLDER = ROOT / "examples/shipyard"


def case(project, kind):
    return FOLDER / f"synthetic-{project}-{kind}.json"


def blocks(project, *, dock=True, issue=None, material=None):
    plan = load_json(case(project, "blocks"))
    handling = load_json(case(project, "handling")) if dock else None
    if issue:
        handling["blocks"][1]["receipts"][issue] = None
    return block_plan(plan, {}, project=project, dock_case=handling, steel_arrivals=material)


class FloatOutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yacht_blocks = blocks("yacht")
        cls.cruise_blocks = blocks("cruise")
        cls.yacht = load_json(case("yacht", "float-out"))
        cls.cruise = load_json(case("cruise", "float-out"))

    def replay(self, data, manifest=None, *, unavailable=(), quay=()):
        if manifest is None:
            manifest = self.yacht_blocks if data["project"] == "yacht" else self.cruise_blocks
        return float_out(data, manifest, data["project"], unavailable=set(unavailable), quay_unavailable=set(quay))

    def test_rectangular_waterplane_integrals(self):
        values = waterplane((Band(-10., 10., 8.),))
        self.assertEqual(values[:2], (160., 0.))
        self.assertAlmostEqual(values[2], 20 * 8**3 / 12)
        self.assertAlmostEqual(values[3], 8 * 20**3 / 12)
        moved = waterplane((Band(11., 31., 8.),))
        self.assertAlmostEqual(moved[1] - values[1], 21)
        self.assertEqual(moved[2:], values[2:])

    def test_nominal_vessel_replays_and_exact_block_mass_accounting(self):
        for project, config, block_set in (
            ("yacht", self.yacht, self.yacht_blocks), ("cruise", self.cruise, self.cruise_blocks),
        ):
            with self.subTest(project=project):
                report = self.replay(config, block_set)
                self.assertEqual(report["state"], "SIMULATED_QUAY_HANDOFF")
                rows = report["basisMass"]
                admitted = sum(row["kg"] for row in rows if row["role"] == "planned_block")
                expected = sum(b["assembled_kg"] for b in block_set["blocks"].values())
                self.assertEqual(admitted, expected)
                self.assertNotEqual(admitted, sum(b["outfittedLift_kg"] for b in block_set["blocks"].values()))
                mass = report["totals"]["mass_kg"]
                self.assertAlmostEqual(sum(r["kg"] for r in rows), mass)
                eq = report["equilibrium"]
                self.assertAlmostEqual(eq["displacement_m3"] * config["waterDensity_kg_m3"], mass)
                for point in report["checkpoints"]:
                    self.assertAlmostEqual(sum(point["supportReactions_kgEquivalent"]) +
                                           point["buoyancy_kgEquivalent"], mass)
                    self.assertTrue(all(r > 0 for r in point["supportReactions_kgEquivalent"]))
                self.assertGreater(report["fillWater_m3"], report["checkpoints"][-1]["dockWater_m3"])
                self.assertTrue(report["afloatConfirmed"] and report["quayConfirmed"])
                self.assertFalse(any(report[k] for k in ("launchAuthorized", "physicalValidationPerformed",
                                                         "stabilityVerified", "automaticRestart")))
                self.assertTrue(report["transitionReviewRequired"])

    def test_same_ballast_mass_in_wide_tank_can_fail_initial_gm(self):
        for doc in (self.yacht, self.cruise):
            with self.subTest(project=doc["project"]):
                original = self.replay(doc)
                saturated = deepcopy(doc)
                first = saturated["tanks"][0]
                first["size_m"][1] *= 2
                saturated["tanks"] = [first]
                changed = self.replay(saturated)
                self.assertEqual(changed["totals"], original["totals"])
                eq = changed["equilibrium"]
                self.assertAlmostEqual(eq["freeSurfaceCorrection_m"],
                                       4 * original["equilibrium"]["freeSurfaceCorrection_m"])
                self.assertIn("INITIAL_GM_BELOW_INPUT", changed["hold"]["reasons"])
                self.assertFalse(changed["afloatConfirmed"])
                self.assertEqual(changed["recordStates"]["AFLOAT"], "NOT_REACHED")

    def test_sill_checks_deepest_corner_and_retains_afloat_receipt(self):
        doc = deepcopy(self.yacht)
        doc["dock"]["sillDepth_m"] = 4.34
        result = self.replay(doc)
        eq = result["equilibrium"]
        self.assertGreater(doc["dock"]["sillDepth_m"] - eq["levelDraft_m"], doc["dock"]["minSillClearance_m"])
        self.assertLess(eq["sillClearance_m"], doc["dock"]["minSillClearance_m"])
        self.assertTrue(result["afloatConfirmed"])
        self.assertFalse(result["quayConfirmed"])
        self.assertEqual(result["hold"], {"stage": "QUAY_SCREEN", "reasons": ["SILL_CLEARANCE_BELOW_INPUT"]})
        self.assertEqual(result["recordStates"]["QUAY"], "NOT_REACHED")

    def test_support_overload_and_contact_loss_stop_earliest(self):
        doc = deepcopy(self.cruise)
        doc["dock"]["supportLimits_kg"] = [10000, 10000]
        result = self.replay(doc)
        self.assertEqual(len(result["checkpoints"]), 1)
        self.assertEqual(result["hold"], {"stage": "SUPPORTED", "reasons": ["SUPPORT_REACTION_EXCEEDS_INPUT"]})
        doc = deepcopy(self.yacht)
        doc["dock"]["checkpoints_m"].append(5.1)
        result = self.replay(doc)
        self.assertIn("SUPPORT_CONTACT_UNRESOLVED", result["hold"]["reasons"])
        self.assertIsNone(result["equilibrium"])

    def test_geometry_rejects_no_lift_clearance_extreme_trim_or_hull_volume(self):
        doc = deepcopy(self.yacht)
        doc["dock"]["basinDepth_m"] = 4.9
        result = self.replay(doc)
        self.assertIn("BLOCK_CLEARANCE_BELOW_INPUT", result["hold"]["reasons"])
        doc = deepcopy(self.cruise)
        doc["limits"]["maxTrim_deg"] = .001
        self.assertIn("TRIM_OUTSIDE_INPUT", self.replay(doc)["hold"]["reasons"])
        doc = deepcopy(self.yacht)
        doc["hullDepth_m"] = 3.6
        result = self.replay(doc)
        self.assertIn("INSUFFICIENT_WALL_SIDED_VOLUME", result["hold"]["reasons"])
        self.assertFalse(result["afloatConfirmed"])

    def test_binary_confirmation_freezes_later_receipts(self):
        variants = (("WEIGHT", "PREFLOOD", False), ("BOUNDARY", "PREFLOOD", False),
                    ("AFLOAT", "AFLOAT_RECEIPT", False), ("QUAY", "QUAY_RECEIPT", True))
        for role, stage, afloat in variants:
            doc = deepcopy(self.yacht)
            doc["records"][role] = None
            result = self.replay(doc)
            self.assertEqual(result["hold"]["stage"], stage)
            self.assertEqual(result["afloatConfirmed"], afloat)
            self.assertFalse(result["quayConfirmed"])
        doc = deepcopy(self.yacht)
        doc["records"]["QUAY"]["project"] = "cruise"
        self.assertEqual(self.replay(doc)["hold"]["reasons"], ["QUAY_RECORD_MISMATCH"])
        self.assertEqual(self.replay(self.yacht, quay=("TUG",))["hold"],
                         {"stage": "QUAY_SCREEN", "reasons": ["UNAVAILABLE_TUG"]})

    def test_upstream_stock_seams_and_dock_releases_precede_flooding(self):
        variants = (blocks("yacht", issue="UNLOADED_CLEAR"), blocks("yacht", dock=False),
                    blocks("yacht", material={"L1": None, "L2": 50}))
        for block_set in variants:
            result = self.replay(self.yacht, block_set)
            self.assertEqual(result["hold"]["stage"], "PREFLOOD")
            self.assertIn("BLOCK_DOCK_RELEASES_UNCONFIRMED", result["hold"]["reasons"])
            self.assertFalse(result["checkpoints"])
        doc = deepcopy(self.yacht)
        doc["placements"][0]["loadDigest"] = "f" * 64
        self.assertIn("PLACEMENT_IDENTITY_MISMATCH_B1", self.replay(doc)["hold"]["reasons"])
        inconsistent = deepcopy(self.yacht_blocks)
        inconsistent["dockHandling"]["custody"]["blocks"]["B2"]["releaseConfirmed"] = False
        self.assertIn("BLOCK_DOCK_RELEASES_UNCONFIRMED", self.replay(self.yacht, inconsistent)["hold"]["reasons"])

    def test_strict_tank_shape_and_private_fields(self):
        doc = deepcopy(self.yacht)
        doc["tanks"][1]["low_m"] = doc["tanks"][0]["low_m"]
        with self.assertRaises(ConfigError):
            self.replay(doc)
        doc = deepcopy(self.yacht)
        doc["tanks"][1]["fill_ppm"] = False
        with self.assertRaises(ConfigError):
            self.replay(doc)
        with self.assertRaises(ConfigError):
            self.replay({**self.cruise, "coordinates": [12, 54]})

    def test_build_plan_links_water_equipment_and_preserves_unresolved_reviews(self):
        opts = {"blocks": case("cruise", "blocks"), "dock_handling_case": case("cruise", "handling")}
        plan = build_plan("cruise", **opts, float_case=case("cruise", "float-out"),
                          steel_case=ROOT / "examples/supply/synthetic-steel-flow.json")
        self.assertEqual(plan["details"]["floatOut"]["state"], "SIMULATED_QUAY_HANDOFF")
        rows = {row["key"]: row for row in plan["tasks"]}
        self.assertIn("STABILITY_AND_WATERTIGHTNESS_UNKNOWN", rows["FLOAT"]["directGaps"])
        self.assertFalse(plan["launchAuthorized"] or rows["QUAY"]["physicalStartAllowed"])
        self.assertIn("BALLAST", rows["FLOAT"]["machines"])
        with tempfile.TemporaryDirectory() as temp:
            doc = deepcopy(self.cruise)
            doc["dock"]["sillDepth_m"] = 7.23
            altered = Path(temp) / "float.json"
            altered.write_text(json.dumps(doc))
            hold = build_plan("cruise", **opts, float_case=altered)
        rows = {r["key"]: r for r in hold["tasks"]}
        self.assertIn("FLOAT_OUT_SILL_CLEARANCE_BELOW_INPUT", rows["QUAY"]["directGaps"])
        self.assertIn("FLOAT_OUT_SILL_CLEARANCE_BELOW_INPUT", rows["TRIALS"]["includingUpstreamGaps"])

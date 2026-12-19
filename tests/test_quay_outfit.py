# SPDX-License-Identifier: Apache-2.0
"""Accommodation factory, quay custody, route clearance and hydrostatic regressions."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.float_out import float_out
from open_construction_equipment.quay_outfit import STEPS, module_digest, outfit_basis, quay_outfit
from open_construction_equipment.resources import default_data_root
from open_construction_equipment.shipyard import block_plan


ROOT = default_data_root()
FOLDER = ROOT / "examples/shipyard"


def case(project: str, kind: str) -> Path:
    return FOLDER / f"synthetic-{project}-{kind}.json"


def _resign_module(doc: dict, index: int) -> None:
    unit = doc["modules"][index]
    digest = module_digest(unit)
    rev = doc["revision"]
    unit["records"] = {
        role: {"caseRevision": rev, "module": unit["id"], "moduleDigest": digest, "role": role, "result": "SIMULATED_PASS"}
        for role in STEPS
    }
    doc["finalReview"]["modules"][unit["id"]] = digest


class QuayOutfitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {}
        for project in ("yacht", "cruise"):
            blocks = block_plan(
                load_json(case(project, "blocks")), {},
                project=project, dock_case=load_json(case(project, "handling")),
            )
            floating = load_json(case(project, "float-out"))
            afloat = float_out(floating, blocks, project, unavailable=set(), quay_unavailable=set())
            outfit = load_json(case(project, "quay-outfit"))
            cls.data[project] = (blocks, floating, afloat, outfit)

    def replay(self, project: str, doc: dict | None = None, *, afloat: dict | None = None,
               floating: dict | None = None, factory=(), fit=(), test=()):
        _, fdoc, arun, odoc = self.data[project]
        return quay_outfit(
            odoc if doc is None else doc,
            arun if afloat is None else afloat,
            fdoc if floating is None else floating,
            project,
            factory_missing=set(factory),
            fit_missing=set(fit),
            test_missing=set(test),
        )

    def test_nominal_yacht_and_cruise_replays_conserve_stock_and_improve_with_extra_cell(self):
        expected = {
            "yacht": (4, 10100, 740, {"completion_min": 650, "change_min": -90}),
            "cruise": (6, 20550, 970, {"completion_min": 910, "change_min": -60}),
        }
        for project, (count, seated, done, extra) in expected.items():
            with self.subTest(project=project):
                _, _, afloat, odoc = self.data[project]
                res = self.replay(project)
                base = res["baseline"]
                self.assertEqual(base["state"], "SIMULATED_OUTFIT_CHECKS_COMPLETE")
                self.assertIsNone(base["hold"])
                self.assertEqual(base["serviceReviewed"], count)
                self.assertEqual(base["cargoSeated_kg"], seated)
                self.assertEqual(base["cargoSupportedByVessel_kg"], seated)
                self.assertEqual(base["cargoUnconfirmed_kg"], 0)
                self.assertEqual(base["retainedCarrier_kg"], 0)
                self.assertIsNone(base["quayCraneReservedFor"])
                self.assertEqual(base["completion_min"], done)
                self.assertEqual(res["additionalFactoryCell"], extra)
                for row in res["stock"].values():
                    self.assertEqual(row["issued_kg"] + row["unspent_kg"], row["input_kg"])
                    self.assertIsNone(row["receiptIssue"])
                self.assertEqual(sum(row["issued_kg"] for row in res["stock"].values()), seated)
                self.assertAlmostEqual(base["vesselCondition"]["mass_kg"], afloat["totals"]["mass_kg"] + seated)
                self.assertFalse(any(res[k] for k in (
                    "trialAuthorized", "stabilityVerified", "physicalValidationPerformed", "automaticRestart",
                )))
                maxed = deepcopy(odoc)
                maxed["factoryCells"] = 6
                self.assertIsNone(self.replay(project, maxed)["additionalFactoryCell"])

    def test_float_basis_mismatch_and_unconfirmed_quay_hold_prefit(self):
        blocks, floating, _, odoc = self.data["cruise"]
        stale = deepcopy(odoc)
        stale["floatBasisDigest"] = "0" * 64
        res = self.replay("cruise", stale)
        self.assertEqual(res["baseline"]["hold"], {"task": "FIT", "stage": "PREFIT", "reasons": ["FLOAT_BASIS_MISMATCH"]})

        altered_float = deepcopy(floating)
        altered_float["tanks"][0]["fill_ppm"] = 600000
        altered_afloat = float_out(altered_float, blocks, "cruise", unavailable=set(), quay_unavailable=set())
        self.assertEqual(altered_afloat["state"], "SIMULATED_QUAY_HANDOFF")
        self.assertNotEqual(outfit_basis(altered_afloat, altered_float), odoc["floatBasisDigest"])
        mismatch = self.replay("cruise", afloat=altered_afloat, floating=altered_float)
        self.assertEqual(mismatch["baseline"]["hold"]["reasons"], ["FLOAT_BASIS_MISMATCH"])

        sill_float = deepcopy(floating)
        sill_float["dock"]["sillDepth_m"] = 7.23
        sill_afloat = float_out(sill_float, blocks, "cruise", unavailable=set(), quay_unavailable=set())
        self.assertTrue(sill_afloat["afloatConfirmed"])
        self.assertFalse(sill_afloat["quayConfirmed"])
        held = self.replay("cruise", afloat=sill_afloat, floating=sill_float)
        self.assertTrue(all(row["state"] == "READY" for row in held["factory"].values()))
        self.assertEqual(held["baseline"]["hold"], {"task": "FIT", "stage": "PREFIT", "reasons": ["QUAY_HANDOFF_UNCONFIRMED"]})
        self.assertIsNone(held["baseline"]["vesselCondition"])
        self.assertEqual(held["baseline"]["cargoSeated_kg"], 0)

    def test_step_custody_holds_preserve_crane_carrier_and_vessel_condition_semantics(self):
        _, _, afloat, odoc = self.data["cruise"]
        base_mass = afloat["totals"]["mass_kg"]
        m1 = sum(odoc["modules"][0]["materials_gross_kg"].values())
        m2 = sum(odoc["modules"][1]["materials_gross_kg"].values())
        tare = odoc["equipment"]["carrierTare_kg"]

        # FACTORY missing: U2 quarantined, stock still debited (never returned), U3..U6 still finish shore factory.
        fac = deepcopy(odoc)
        fac["modules"][1]["records"]["FACTORY"] = None
        r_fac = self.replay("cruise", fac)
        self.assertEqual(r_fac["factory"]["U2"]["state"], "QUARANTINED")
        self.assertEqual(r_fac["factory"]["U6"]["state"], "READY")
        self.assertEqual(sum(row["issued_kg"] for row in r_fac["stock"].values()), 20550)
        self.assertEqual(r_fac["baseline"]["hold"], {
            "task": "FIT", "module": "U2", "stage": "DISPATCH", "reasons": ["FACTORY_RECORD_MISSING"],
        })
        self.assertEqual(r_fac["baseline"]["cargoSeated_kg"], m1)

        # ARRIVAL missing: U2 not lifted, crane clear, no unconfirmed cargo.
        arr = deepcopy(odoc)
        arr["modules"][1]["records"]["ARRIVAL"] = None
        r_arr = self.replay("cruise", arr)["baseline"]
        self.assertEqual(r_arr["hold"]["stage"], "ARRIVAL")
        self.assertIsNone(r_arr["quayCraneReservedFor"])
        self.assertEqual((r_arr["cargoUnconfirmed_kg"], r_arr["cargoSupportedByVessel_kg"], r_arr["cargoSeated_kg"]), (0, m1, m1))
        self.assertAlmostEqual(r_arr["vesselCondition"]["mass_kg"], base_mass + m1)

        # LANDED missing: crane reserved for U2, mass in doubt, vesselCondition unknown.
        land = deepcopy(odoc)
        land["modules"][1]["records"]["LANDED"] = None
        r_land = self.replay("cruise", land)["baseline"]
        self.assertEqual(r_land["hold"]["stage"], "LANDED")
        self.assertEqual(r_land["quayCraneReservedFor"], "U2")
        self.assertEqual((r_land["cargoUnconfirmed_kg"], r_land["cargoSupportedByVessel_kg"], r_land["cargoSeated_kg"]), (m2, m1, m1))
        self.assertEqual(r_land["retainedCarrier_kg"], 0)
        self.assertIsNone(r_land["vesselCondition"])

        # CRANE_CLEAR missing: crane stays reserved, U2 + carrier aboard at landing CG.
        clr = deepcopy(odoc)
        clr["modules"][1]["records"]["CRANE_CLEAR"] = None
        r_clr = self.replay("cruise", clr)["baseline"]
        self.assertEqual(r_clr["hold"]["stage"], "CRANE_CLEAR")
        self.assertEqual(r_clr["quayCraneReservedFor"], "U2")
        self.assertEqual((r_clr["cargoUnconfirmed_kg"], r_clr["cargoSupportedByVessel_kg"], r_clr["cargoSeated_kg"]), (0, m1 + m2, m1))
        self.assertEqual(r_clr["retainedCarrier_kg"], tare)
        self.assertAlmostEqual(r_clr["vesselCondition"]["mass_kg"], base_mass + m1 + m2 + tare)

        # SEATED missing: crane released, U2 + carrier aboard, vesselCondition unknown due to unconfirmed deck CG.
        seat = deepcopy(odoc)
        seat["modules"][1]["records"]["SEATED"] = None
        r_seat = self.replay("cruise", seat)["baseline"]
        self.assertEqual(r_seat["hold"]["stage"], "SEATED")
        self.assertIsNone(r_seat["quayCraneReservedFor"])
        self.assertEqual((r_seat["cargoSupportedByVessel_kg"], r_seat["cargoSeated_kg"], r_seat["retainedCarrier_kg"]),
                         (m1 + m2, m1, tare))
        self.assertIsNone(r_seat["vesselCondition"])

        # SERVICES / BOUNDARY missing: U2 seated, carrier clear, vesselCondition known, serviceReviewed stays 1.
        for role in ("SERVICES", "BOUNDARY"):
            with self.subTest(role=role):
                doc = deepcopy(odoc)
                doc["modules"][1]["records"][role] = None
                run = self.replay("cruise", doc)["baseline"]
                self.assertEqual(run["hold"], {"task": "FIT", "module": "U2", "stage": role, "reasons": [role + "_RECORD_MISSING"]})
                self.assertIsNone(run["quayCraneReservedFor"])
                self.assertEqual((run["cargoSeated_kg"], run["retainedCarrier_kg"], run["serviceReviewed"]), (m1 + m2, 0, 1))
                self.assertAlmostEqual(run["vesselCondition"]["mass_kg"], base_mass + m1 + m2)

        # FINAL_WEIGHT missing/rejected/mismatched: all 6 modules finish FIT, TESTS holds.
        for variant, expected_reason in (
            (None, "FINAL_WEIGHT_RECORD_MISSING"),
            ({**odoc["finalReview"], "result": "REJECTED"}, "FINAL_WEIGHT_RECORD_REJECTED"),
            ({**odoc["finalReview"], "basisDigest": "f" * 64}, "FINAL_WEIGHT_RECORD_MISMATCH"),
        ):
            with self.subTest(final_reason=expected_reason):
                doc = deepcopy(odoc)
                doc["finalReview"] = variant
                run = self.replay("cruise", doc)["baseline"]
                self.assertEqual(run["serviceReviewed"], 6)
                self.assertEqual(run["hold"], {"task": "TESTS", "stage": "FINAL_WEIGHT", "reasons": [expected_reason]})

        # Un-resigned module mutation caught by moduleDigest.
        tampered = deepcopy(odoc)
        tampered["modules"][1]["installedCG_mm"][2] += 100
        r_tamp = self.replay("cruise", tampered)
        self.assertEqual(r_tamp["factory"]["U2"]["reasons"], ["FACTORY_RECORD_MISMATCH"])

    def test_transient_waypoint_under_keel_and_envelope_screens_hold_before_lift(self):
        # Cumulative transient waypoint under-keel failure while FINAL_SLOT would pass.
        for project, depth, held_unit, seated_kg, min_ukc in (
            ("yacht", 4.44, "U4", 7450, 0.5),
            ("cruise", 7.555, "U5", 13700, 0.8),
        ):
            with self.subTest(underkeel=project):
                doc = deepcopy(self.data[project][3])
                doc["limits"]["quayDepth_m"] = depth
                run = self.replay(project, doc)["baseline"]
                self.assertEqual(run["hold"]["module"], held_unit)
                self.assertEqual(run["hold"]["stage"], "DISPATCH")
                self.assertIn("WAYPOINT-1_QUAY_UNDER_KEEL_BELOW_INPUT", run["hold"]["reasons"])
                self.assertEqual(run["cargoSeated_kg"], seated_kg)
                final_screen = run["modules"][held_unit]["loadScreens"][-1]
                self.assertEqual(final_screen["point"], "FINAL_SLOT")
                self.assertGreaterEqual(final_screen["underKeel_m"], min_ukc)
                self.assertEqual(final_screen["reasons"], [])

        # Tight corridor turn square fails diagonal check on U2 while preserving seated U1.
        for project, square, seated_u1 in (("yacht", 4300, 2400), ("cruise", 5900, 3350)):
            with self.subTest(turn=project):
                doc = deepcopy(self.data[project][3])
                doc["routes"][1]["waypoints"][1]["turnSquare_mm"] = square
                run = self.replay(project, doc)["baseline"]
                self.assertEqual(run["hold"], {
                    "task": "FIT", "module": "U2", "stage": "DISPATCH", "reasons": ["ROUTE_TURN_ENVELOPE_2"],
                })
                self.assertEqual(run["cargoSeated_kg"], seated_u1)

        # Crane capacity, deck gross allowance, opening, corridor envelope, and heel limit.
        base = self.data["yacht"][3]
        checks = [
            ("crane", lambda d: d["equipment"].__setitem__("craneNetPlusRig_kg", 2500), "QUAY_CRANE_CAPACITY"),
            ("deck", lambda d: d["routes"][0].__setitem__("deckGrossLimit_kg", 3000), "DECK_GROSS_ALLOWANCE"),
            ("opening", lambda d: d["routes"][0]["opening_mm"].__setitem__(1, 2450), "LOADING_OPENING_ENVELOPE"),
            ("corridor", lambda d: d["routes"][0]["waypoints"][0].__setitem__("width_mm", 2450), "ROUTE_ENVELOPE_1"),
            ("heel", lambda d: d["limits"].__setitem__("maxHeel_deg", 0.1), "WAYPOINT-1_HEEL_OUTSIDE_INPUT"),
        ]
        for label, mutate, expected_code in checks:
            with self.subTest(screen=label):
                doc = deepcopy(base)
                mutate(doc)
                run = self.replay("yacht", doc)["baseline"]
                self.assertEqual(run["hold"]["stage"], "DISPATCH")
                self.assertIn(expected_code, run["hold"]["reasons"])

        # Supply shortage and missing/rejected lot receipt.
        short = deepcopy(base)
        short["lots"][0]["dry_kg"] = 2500
        short["lots"][0]["receipt"]["dry_kg"] = 2500
        r_short = self.replay("yacht", short)
        self.assertEqual(r_short["factory"]["U1"]["state"], "READY")
        self.assertEqual(r_short["factory"]["U2"]["state"], "READY")
        self.assertEqual(r_short["factory"]["U3"]["reasons"], ["OUTFIT_STOCK_SHORT_L1"])
        self.assertEqual(r_short["stock"]["L1"]["issued_kg"] + r_short["stock"]["L1"]["unspent_kg"], 2500)

        for receipt, reason in ((None, "SUPPLY_RECORD_MISSING_L1"), ({**base["lots"][0]["receipt"], "result": "REJECTED"}, "SUPPLY_RECORD_REJECTED_L1")):
            doc = deepcopy(base)
            doc["lots"][0]["receipt"] = receipt
            res = self.replay("yacht", doc)
            self.assertEqual(res["factory"]["U1"]["reasons"], [reason])
            self.assertEqual(res["stock"]["L1"]["issued_kg"], 0)

    def test_build_plan_equipment_outage_separation_and_gap_propagation(self):
        opts = {
            "blocks": case("cruise", "blocks"),
            "dock_handling_case": case("cruise", "handling"),
            "float_case": case("cruise", "float-out"),
            "steel_case": ROOT / "examples/supply/synthetic-steel-flow.json",
            "outfit_case": case("cruise", "quay-outfit"),
        }
        nominal = build_plan("cruise", **opts)
        self.assertEqual(nominal["details"]["quayOutfit"]["baseline"]["state"], "SIMULATED_OUTFIT_CHECKS_COMPLETE")
        self.assertFalse(nominal["launchAuthorized"])
        self.assertFalse(any(row["physicalStartAllowed"] for row in nominal["tasks"]))

        for equip in ("DECK-CARRIER", "OUTFIT", "FIRE-QC"):
            with self.subTest(fit_outage=equip):
                plan = build_plan("cruise", **opts, without=(equip,))
                out = plan["details"]["quayOutfit"]
                self.assertTrue(all(row["state"] == "READY" for row in out["factory"].values()))
                self.assertEqual(out["baseline"]["hold"], {
                    "task": "FIT", "stage": "PREFIT", "reasons": ["UNAVAILABLE_" + equip],
                })
                rows = {r["key"]: r for r in plan["tasks"]}
                self.assertIn("QUAY_OUTFIT_UNAVAILABLE_" + equip, rows["FIT"]["directGaps"])
                self.assertIn("QUAY_OUTFIT_UNAVAILABLE_" + equip, rows["TRIALS"]["includingUpstreamGaps"])

        trial_out = build_plan("cruise", **opts, without=("TRIAL",))
        out = trial_out["details"]["quayOutfit"]
        self.assertEqual(out["baseline"]["serviceReviewed"], 6)
        self.assertEqual(out["baseline"]["hold"], {
            "task": "TESTS", "stage": "FINAL_WEIGHT", "reasons": ["UNAVAILABLE_TRIAL"],
        })
        rows = {r["key"]: r for r in trial_out["tasks"]}
        self.assertIn("QUAY_OUTFIT_UNAVAILABLE_TRIAL", rows["TESTS"]["directGaps"])
        self.assertIn("QUAY_OUTFIT_UNAVAILABLE_TRIAL", rows["TRIALS"]["includingUpstreamGaps"])

        cabin_out = build_plan("cruise", **opts, without=("CABIN",))
        rows = {r["key"]: r for r in cabin_out["tasks"]}
        self.assertIn("U1_UNAVAILABLE_CABIN", rows["CABIN"]["directGaps"])
        self.assertIn("QUAY_OUTFIT_UNAVAILABLE_CABIN", rows["FIT"]["directGaps"])

        tug_out = build_plan("cruise", **opts, without=("TUG",))
        self.assertTrue(all(row["state"] == "READY" for row in tug_out["details"]["quayOutfit"]["factory"].values()))
        self.assertEqual(tug_out["details"]["quayOutfit"]["baseline"]["hold"]["reasons"], ["QUAY_HANDOFF_UNCONFIRMED"])

        with self.assertRaises(ConfigError):
            build_plan("cruise", blocks=opts["blocks"], dock_handling_case=opts["dock_handling_case"],
                       outfit_case=opts["outfit_case"])
        with self.assertRaises(ConfigError):
            build_plan("cruise", blocks=opts["blocks"], float_case=opts["float_case"],
                       outfit_case=opts["outfit_case"])
        with self.assertRaises(ConfigError):
            build_plan("bunker", outfit_case=opts["outfit_case"])

    def test_strict_validation_rejects_collisions_missing_materials_booleans_and_private_fields(self):
        _, _, afloat, odoc = self.data["yacht"]

        colliding_afloat = deepcopy(afloat)
        colliding_afloat["basisMass"].append({"identity": "U1", "kg": 100.0, "cg": (0.0, 0.0, 1.0), "role": "test"})
        with self.assertRaises(ConfigError):
            self.replay("yacht", afloat=colliding_afloat)

        bad_cases = [
            lambda d: d["modules"][1].__setitem__("slot", d["modules"][0]["slot"]),
            lambda d: d["modules"][1].__setitem__("id", d["modules"][0]["id"]),
            lambda d: d["modules"][0].__setitem__("route", "R99"),
            lambda d: d["modules"][0].__setitem__("newAfterFloat", False),
            lambda d: d["modules"][0]["materials_gross_kg"].pop("L3"),
            lambda d: d.__setitem__("factoryCells", True),
            lambda d: d["modules"][0].__setitem__("rigging_kg", False),
            lambda d: d.__setitem__("extraField", 1),
            lambda d: d.__setitem__("coordinates", [25.7, -80.1]),
        ]
        for index, mutate in enumerate(bad_cases):
            with self.subTest(bad_case=index):
                doc = deepcopy(odoc)
                mutate(doc)
                with self.assertRaises(ConfigError):
                    self.replay("yacht", doc)

        # Ensure helper _resign_module keeps a valid modified module accepted.
        valid_edit = deepcopy(odoc)
        valid_edit["modules"][0]["installedCG_mm"][2] += 50
        _resign_module(valid_edit, 0)
        self.assertEqual(self.replay("yacht", valid_edit)["baseline"]["state"], "SIMULATED_OUTFIT_CHECKS_COMPLETE")

    def test_malformed_final_review_raises_config_error_even_when_earlier_hold_fires(self):
        odoc = self.data["cruise"][3]
        for trigger in ("seat", "basis"):
            for bad_final in ("not-an-object", {"result": "BOGUS_UNAUTHORIZED", "extraKey": 123}):
                with self.subTest(trigger=trigger, bad_final=bad_final):
                    doc = deepcopy(odoc)
                    if trigger == "seat":
                        doc["modules"][1]["records"]["SEATED"] = None
                    else:
                        doc["floatBasisDigest"] = "0" * 64
                    doc["finalReview"] = bad_final
                    with self.assertRaises(ConfigError):
                        self.replay("cruise", doc)


if __name__ == "__main__":
    unittest.main()

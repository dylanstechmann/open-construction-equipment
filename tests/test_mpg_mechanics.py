# SPDX-License-Identifier: Apache-2.0
"""Unit and integration tests for AN-MPG-001A (OCE-MPG-01 mechanics, hydraulics vs chain, shuttle, space-time, batch fab)."""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import io
import json
import math
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.config import ConfigError
from open_construction_equipment.mpg_mechanics import (
    MPG_ANALYSIS_ID,
    MPG_INPUT_REL,
    calculate_mpg_mechanics,
    load_mpg_mechanics_input,
    mpg_mechanics_result_json,
)
from open_construction_equipment.validation import _false_owner_attribution, repository_root

ROOT = repository_root()
INPUT_PATH = ROOT / MPG_INPUT_REL


class MpgMechanicsTests(unittest.TestCase):
    def test_hand_calculated_physics_2to1_reeved_direct_acting_chain_shuttle_and_columns(self):
        model = load_mpg_mechanics_input(INPUT_PATH)
        result = calculate_mpg_mechanics(model)

        self.assertEqual(result["analysisId"], MPG_ANALYSIS_ID)
        self.assertEqual(result["platform"], "OCE-MPG-01")
        self.assertEqual(result["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(result["reviewStatus"], "UNREVIEWED")
        self.assertIs(result["physicalValidationPerformed"], False)
        self.assertIs(result["fabricationRelease"], False)
        self.assertIs(result["commercialDistributionInScope"], False)
        self.assertIn("normalizedInput", result)
        self.assertAlmostEqual(result["normalizedInput"]["baseSingleUnitShopHours_h"], 372.0, places=6)
        # All 87 numeric inputs on MpgMechanicsInput are captured in normalizedInput (zero dropped inputs).
        numeric_fields = [
            f.name for f in dataclasses.fields(model)
            if f.name not in {"input_sha256", "trace_ids", "raw_inputs"}
        ]
        self.assertEqual(len(result["normalizedInput"]), len(numeric_fields))
        self.assertIn("steelYieldStrength_Pa", result["normalizedInput"])
        self.assertIn("steelDensity_kg_m3", result["normalizedInput"])
        self.assertIn("sealReplacementStroke_km", result["normalizedInput"])
        self.assertIn("LC-MPG-007", result["traceIds"])
        self.assertIn("LC-MPG-008", result["traceIds"])

        # Deterministic pure-ASCII serialization and zero false owner attribution.
        text_a = mpg_mechanics_result_json(result)
        text_b = mpg_mechanics_result_json(calculate_mpg_mechanics(model))
        self.assertEqual(text_a, text_b)
        self.assertTrue(text_a.isascii())
        self.assertFalse(_false_owner_attribution(text_a))

        res = result["results"]
        g = 9.80665
        expected_lifted_mass = 2580.0
        expected_static_w = expected_lifted_mass * g
        expected_lift_force = expected_static_w * 1.25
        self.assertAlmostEqual(res["liftLoad"]["totalLiftedMass_kg"], expected_lifted_mass, places=6)
        self.assertAlmostEqual(res["liftLoad"]["designLiftForce_N"], expected_lift_force, places=3)
        self.assertAlmostEqual(res["liftLoad"]["eccentricDesignLiftForce_N"], expected_lift_force * 1.15, places=3)

        # Canonical 2:1 chain-over-sheave reeved hydraulic baseline (2x 100/55 mm, stroke=1.025 m, L_ext=2.35 m).
        hyd = res["hydraulicLift"]
        cap_area_21 = 2 * math.pi * (0.10 ** 2) / 4.0
        cyl_force_sym = (expected_lift_force * 2.0) / 0.97
        expected_p_pa = cyl_force_sym / cap_area_21
        self.assertEqual(hyd["reevingRatio"], 2)
        self.assertAlmostEqual(hyd["cylinderStroke_m"], 1.025, places=6)
        self.assertAlmostEqual(hyd["extendedPinToPinLength_m"], 2.35, places=6)
        self.assertAlmostEqual(hyd["totalPistonArea_m2"], cap_area_21, places=8)
        self.assertAlmostEqual(hyd["requiredOperatingPressure_Pa"], expected_p_pa, places=1)
        self.assertGreater(hyd["eccentricPeakPressure_MPa"], hyd["requiredOperatingPressure_MPa"])
        self.assertGreater(hyd["rodEulerBucklingRatio"], 4.0)

        # Separated motor vs. oil heat and lowering potential energy (m * g * 2.05 m = 51.867 kJ).
        expected_lower_pe_kj = (expected_static_w * 2.05) / 1000.0
        self.assertAlmostEqual(hyd["loweringPotentialEnergy_kJ"], expected_lower_pe_kj, places=3)
        self.assertGreater(hyd["electricMotorHeatRejectedLift_kJ"], 0.0)
        self.assertGreater(hyd["oilHeatRejectedLowering_kJ"], hyd["oilHeatRejectedLift_kJ"])
        self.assertAlmostEqual(
            hyd["oilHeatRejectedPerLift_kJ"],
            hyd["oilHeatRejectedLift_kJ"] + hyd["oilHeatRejectedLowering_kJ"],
            places=2,
        )
        self.assertGreater(hyd["wearAndMaintenanceModel"]["estimatedSealLifeCycles"], 10000.0)
        # Wave 5A: 2:1 packaging fits without pit, 3-bay HPU run hours + 3-yr calendar cap + sequential interlock + reeving chain/sheave
        self.assertIs(hyd["fitsSingleTierWithoutPit"], True)
        self.assertAlmostEqual(hyd["retractedPinToPinLength_m"], 1.325, places=4)
        self.assertGreater(hyd["sheaveBearingHeatLowering_kJ"], 1.0)
        self.assertAlmostEqual(hyd["oilHeatRejectedFullCycle_kJ"], hyd["oilHeatRejectedPerLift_kJ"], places=6)
        self.assertAlmostEqual(hyd["wearAndMaintenanceModel"]["estimatedFluidServiceInterval_yr"], 3.0, places=2)
        self.assertGreater(hyd["wearAndMaintenanceModel"]["estimatedHpuRunHoursPerYear_h"], 140.0)
        self.assertIs(hyd["sharedHpuMultiBayScreen"]["requiresSequentialBayInterlock"], True)
        self.assertGreater(hyd["sharedHpuMultiBayScreen"]["reservoirSteadyStateTempRise_K"], 5.0)
        reev_sc = hyd["reevingChainAndSheaveScreen"]
        self.assertGreater(reev_sc["chainUtsSafetyRatio"], 4.0)
        self.assertGreater(reev_sc["sheavePinShearSafetyRatio"], 5.0)

        # Upsized 1:1 direct-acting comparison (2x 90/65 mm, L_ext = 4.40 m, L_ret = 2.35 m > 2.08 m requires pit).
        direct = res["directActingHydraulicComparison"]
        self.assertEqual(direct["reevingRatio"], 1)
        self.assertAlmostEqual(direct["retractedPinToPinLength_m"], 2.35, places=4)
        self.assertIs(direct["fitsSingleTierWithoutPit"], False)
        self.assertNotIn("reevingChainAndSheaveScreen", direct)
        self.assertAlmostEqual(direct["extendedPinToPinLength_m"], 4.40, places=6)
        self.assertGreater(direct["extendedPinToPinLength_m"], hyd["extendedPinToPinLength_m"] + 1.5)
        self.assertGreater(hyd["rodEulerCriticalLoad_N"], direct["rodEulerCriticalLoad_N"])
        self.assertGreater(direct["rodEulerBucklingRatio"], 3.0)
        self.assertGreater(hyd["rodEulerBucklingRatio"], 3.0)

        # Demonstrate why un-upsized 40 mm direct-acting rods at 4.40 m fail Euler buckling (< 1.0).
        model_thin = dataclasses.replace(model, direct_acting_rod_d_m=0.040)
        res_thin = calculate_mpg_mechanics(model_thin)["results"]
        self.assertLess(res_thin["directActingHydraulicComparison"]["rodEulerBucklingRatio"], 1.0)

        # All-chain ANSI-80 hoist with eccentric load factor 1.15 and 0 L pressurized fluid.
        chain = res["chainHoistComparison"]
        expected_chain_sym = expected_lift_force / (2 * 0.94)
        expected_chain_ecc = expected_chain_sym * 1.15
        self.assertAlmostEqual(chain["perChainSymmetricTension_N"], expected_chain_sym, places=2)
        self.assertAlmostEqual(chain["perChainDynamicTension_N"], expected_chain_ecc, places=2)
        self.assertEqual(chain["pressurizedHydraulicFluid_L"], 0.0)
        self.assertGreater(chain["ultimateTensileSafetyRatio"], 4.0)
        self.assertGreater(chain["wearAndMaintenanceModel"]["estimatedChainLifeCycles"], 10000.0)
        self.assertGreater(chain["electricMotorAndGearboxHeatLift_kJ"], 10.0)

        # Wire-rope winch & self-locking trapezoidal screw-jack trade-study comparisons.
        wr = res["wireRopeWinchComparison"]
        self.assertEqual(wr["pressurizedHydraulicFluid_L"], 0.0)
        self.assertGreater(wr["ropeUtsSafetyRatio"], 4.0)
        self.assertAlmostEqual(wr["drumToRopeDiameterRatio"], 20.0, places=1)
        sj = res["trapezoidalScrewJackComparison"]
        self.assertEqual(sj["pressurizedHydraulicFluid_L"], 0.0)
        self.assertIs(sj["selfLocking"], True)
        self.assertLess(sj["threadEfficiency"], 0.40)
        self.assertGreater(sj["motorElectricalInputPower_W"], hyd["motorElectricalInputPower_W"] * 2.5)
        self.assertGreater(sj["screwEulerBucklingRatio"], 3.0)

        # Horizontal shuttle: UHMWPE vs. bare steel + non-regenerative W_pos + multi-bay wear + PV tribology.
        uhmw = res["horizontalShuttle"]["uhmwpePolymerGuides"]
        steel = res["horizontalShuttle"]["bareSteelComparison"]
        self.assertEqual(uhmw["kinematicProfile"], "trapezoidal")
        self.assertLess(uhmw["slidingFrictionForce_N"], steel["slidingFrictionForce_N"] * 0.55)
        self.assertLess(uhmw["peakMotorElectricalPower_W"], steel["peakMotorElectricalPower_W"])
        self.assertGreater(uhmw["positiveMechanicalWork_J"], 0.0)
        self.assertGreater(uhmw["wearPadReplacementModel"]["estimatedBayShiftsToReplace"], 10000.0)
        self.assertAlmostEqual(uhmw["wearPadReplacementModel"]["centerBaySharedDutyMultiplier"], 1.5, places=3)
        self.assertLess(
            uhmw["wearPadReplacementModel"]["centerBayGoverningInterval_yr"],
            uhmw["wearPadReplacementModel"]["estimatedWearPadInterval_yr"],
        )
        trib = res["uhmwpeTribologyScreen"]
        self.assertGreater(trib["pvSafetyMarginRatio"], 1.0)

        # Beam/deck L/360, LC-MPG-007 drop-latch arrest, and LC-MPG-008 slab bearing & overturning screens.
        beams = res["beamAndDeckScreen"]
        self.assertGreater(beams["palletDeckStringers"]["bendingYieldSafetyRatio"], 1.5)
        self.assertIs(beams["overheadHeaderBeam"]["meetsLOver360Screen"], True)
        latch = res["dropLatchArrestScreen"]
        self.assertEqual(latch["loadCaseId"], "LC-MPG-007")
        self.assertGreater(latch["dynamicImpactFactor"], 4.0)
        self.assertGreater(latch["pawlShearSafetyRatio"], 2.0)
        fnd = res["foundationAndOverturningScreen"]
        self.assertEqual(fnd["loadCaseId"], "LC-MPG-008")
        self.assertGreater(fnd["fourLevelTowerBearingSafetyRatio"], 10.0)
        self.assertGreater(fnd["twoLevelOverturning"]["loadedOverturningSafetyRatio"], 3.0)
        self.assertIs(fnd["fourLevelTowerOverturning"]["requiresTensionAnchorsForEmptyWind"], True)
        self.assertGreater(fnd["fourLevelTowerOverturning"]["emptyWindNetAnchorTensionPerWindwardColumn_N"], 3000.0)

        # Multi-variant HSS columns: AISC E3 inelastic buckling < Euler on intermediate slenderness.
        col = res["gantryColumnScreen"]
        self.assertGreater(col["selfWeightPerColumn_N"], 1000.0)
        self.assertGreater(col["eulerBucklingScreenRatio"], 5.0)
        self.assertLess(col["aiscCriticalLoad_N"], col["eulerCriticalLoad_N"] * 0.6)
        self.assertLess(col["aiscBucklingScreenRatio"], col["eulerBucklingScreenRatio"])
        self.assertGreater(col["interiorTwoBayColumnScreen"]["designAxialLoad_N"], col["designAxialLoad_N"])
        self.assertAlmostEqual(col["swayK2Sensitivity"]["effectiveLengthFactorK"], 2.0, places=3)
        self.assertLess(
            col["swayK2Sensitivity"]["aiscBucklingScreenRatio"],
            col["interiorTwoBayColumnScreen"]["aiscBucklingScreenRatio"],
        )
        tower_col = col["tower4LevelColumnScreen"]
        self.assertEqual(tower_col["upperLoadedTiers"], 3)
        self.assertLess(tower_col["bracedK1"]["aiscCriticalLoad_N"], tower_col["bracedK1"]["eulerCriticalLoad_N"])
        self.assertGreater(tower_col["bracedK1"]["designAxialLoad_N"], col["interiorTwoBayColumnScreen"]["designAxialLoad_N"])
        self.assertLess(
            tower_col["unbracedSwayK2"]["aiscBucklingScreenRatio"],
            tower_col["bracedK1"]["aiscBucklingScreenRatio"],
        )

        # Verify 4-configuration space-time matrix & 1/10/100 unit shop-floor batch amortization.
        configs = res["configurationSpaceTime"]
        self.assertEqual(len(configs), 4)
        tower = next(c for c in configs if c["applicationId"] == "APP-MPG-TOWER-4L2B")
        compact = next(c for c in configs if c["applicationId"] == "APP-MPG-COMPACT-2L3B")
        self.assertGreater(tower["landDensityMultiplier"], compact["landDensityMultiplier"])
        self.assertGreater(tower["totalRetrievalCycle_s"], compact["totalRetrievalCycle_s"])

        batch = res["batchFabricationAmortization"]
        self.assertEqual([b["batchUnits"] for b in batch], [1, 10, 100])
        self.assertGreater(batch[0]["totalShopHoursPerUnit_h"], batch[1]["totalShopHoursPerUnit_h"])
        self.assertGreater(batch[1]["totalShopHoursPerUnit_h"], batch[2]["totalShopHoursPerUnit_h"])

    def test_exact_triangular_shuttle_kinematics_and_non_regenerative_energy(self):
        # Force d < v^2 / a so the shuttle cannot reach v_cmd and must follow an exact triangular profile.
        raw = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
        raw["inputs"]["horizontalShuttle"]["bayShiftDistance_m"]["value"] = 0.08
        raw["inputs"]["horizontalShuttle"]["shuttleVelocity_mps"]["value"] = 0.50
        raw["inputs"]["horizontalShuttle"]["shuttleAcceleration_mps2"]["value"] = 0.25
        with tempfile.TemporaryDirectory(prefix="oce-mpg-tri-") as tmp:
            p = Path(tmp) / "tri.json"
            p.write_text(json.dumps(raw), encoding="utf-8")
            res = calculate_mpg_mechanics(load_mpg_mechanics_input(p))["results"]
            uhmw = res["horizontalShuttle"]["uhmwpePolymerGuides"]
            self.assertEqual(uhmw["kinematicProfile"], "triangular")
            expected_v_peak = math.sqrt(0.25 * 0.08)
            expected_t = 2.0 * expected_v_peak / 0.25
            self.assertAlmostEqual(uhmw["peakAchievedVelocity_mps"], expected_v_peak, places=4)
            self.assertAlmostEqual(uhmw["singleBayShiftTime_s"], expected_t, places=2)
            # Non-regenerative work: decel phase clamps negative force at 0, never subtracting energy.
            f_fric = uhmw["slidingFrictionForce_N"]
            f_acc = uhmw["accelerationForce_N"]
            expected_w = (f_fric + f_acc) * 0.04 + max(0.0, f_fric - f_acc) * 0.04
            self.assertAlmostEqual(uhmw["positiveMechanicalWork_J"], expected_w, places=1)

    def test_strict_loader_rejects_unknown_keys_fractional_counts_and_bad_provenance(self):
        raw = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="oce-mpg-bad-") as tmp:
            cases = []
            c1 = copy.deepcopy(raw)
            c1["inputs"]["vehicle"]["maxVehicleMass_kg"]["provenance"]["ownerSupplied"] = True
            cases.append(("owner_supplied", c1))

            c2 = copy.deepcopy(raw)
            c2["inputs"]["hydraulicLift"]["cylinderBore_m"]["value"] = True
            cases.append(("bool_value", c2))

            c3 = copy.deepcopy(raw)
            c3["inputs"]["gantryColumn"]["wallThickness_m"]["value"] = 0.12
            cases.append(("wall_ge_half_width", c3))

            c4 = copy.deepcopy(raw)
            c4["unexpectedRootKey"] = 123
            cases.append(("unknown_root_key", c4))

            c5 = copy.deepcopy(raw)
            c5["inputs"]["hydraulicLift"]["cylinderCountPerBay"]["value"] = 2.5
            cases.append(("fractional_count", c5))

            c6 = copy.deepcopy(raw)
            c6["inputs"]["vehicle"]["maxVehicleMass_kg"]["provenance"]["statement"] = "   "
            cases.append(("blank_statement", c6))

            c7 = copy.deepcopy(raw)
            c7["inputs"]["vehicle"]["maxVehicleMass_kg"]["provenance"]["traceIds"] = ["DI-UNKNOWN-999"]
            cases.append(("unknown_trace_id", c7))

            for label, payload in cases:
                p = Path(tmp) / f"{label}.json"
                p.write_text(json.dumps(payload), encoding="utf-8")
                with self.subTest(case=label):
                    with self.assertRaises(ConfigError):
                        load_mpg_mechanics_input(p)

    def test_cli_mpg_analyze_alias_and_strict_schemas(self):
        in_schema = json.loads((ROOT / "schemas/mpg-mechanics-input.schema.json").read_text(encoding="utf-8"))
        out_schema = json.loads((ROOT / "schemas/mpg-mechanics-result.schema.json").read_text(encoding="utf-8"))
        self.assertIs(in_schema.get("additionalProperties"), False)
        self.assertIs(out_schema.get("additionalProperties"), False)

        with tempfile.TemporaryDirectory(prefix="oce-cli-mpg-") as tmp:
            out_direct = Path(tmp) / "mpg_direct"
            out_alias = Path(tmp) / "mpg_alias"
            s1, e1 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(s1), contextlib.redirect_stderr(e1):
                rc1 = cli.main(["mpg-analyze", "--output-dir", str(out_direct), "--json"])
            self.assertEqual(rc1, 0, e1.getvalue())

            s2, e2 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(s2), contextlib.redirect_stderr(e2):
                rc2 = cli.main(["analyze", "--case", "mpg001", "--output-dir", str(out_alias), "--json"])
            self.assertEqual(rc2, 0, e2.getvalue())

            self.assertEqual(s1.getvalue(), s2.getvalue())
            self.assertEqual((out_direct / "result.json").read_bytes(), (out_alias / "result.json").read_bytes())

            doc = json.loads(s1.getvalue())
            self.assertEqual(doc["analysisId"], MPG_ANALYSIS_ID)
            self.assertEqual(set(out_schema["required"]), set(doc))
            self.assertEqual(set(out_schema["properties"]), set(doc))

    def test_mpg01_register_validator_catches_missing_interface_and_dangling_safety_links(self):
        import shutil
        from open_construction_equipment.validation import _validate_mpg01_registers

        model = load_mpg_mechanics_input(INPUT_PATH)
        # Positive check against real checkout.
        _validate_mpg01_registers(ROOT, model)

        with tempfile.TemporaryDirectory(prefix="oce-mpg-reg-") as tmp:
            fake_root = Path(tmp)
            shutil.copytree(ROOT / "hardware/mpg01", fake_root / "hardware/mpg01")

            # Removing IF-MPG-MEC-001 from interface-control.md MUST fail closed (regression for dead regex!).
            ic_path = fake_root / "hardware/mpg01/interface-control.md"
            orig_ic = ic_path.read_text(encoding="utf-8")
            ic_path.write_text(
                "\n".join(line for line in orig_ic.splitlines() if "IF-MPG-MEC-001" not in line) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(ConfigError):
                _validate_mpg01_registers(fake_root, model)
            ic_path.write_text(orig_ic, encoding="utf-8")

            # Injecting a nonexistent SR-MPG-999 reference in hazard-register.csv MUST fail closed.
            hz_path = fake_root / "hardware/mpg01/safety/hazard-register.csv"
            hz_text = hz_path.read_text(encoding="utf-8")
            hz_path.write_text(hz_text.replace("SR-MPG-001", "SR-MPG-999", 1), encoding="utf-8")
            with self.assertRaises(ConfigError):
                _validate_mpg01_registers(fake_root, model)

    def test_mpg_mechanics_input_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/mpg-mechanics-input.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        doc = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
        validator.validate(doc)

        bad_extra = copy.deepcopy(doc)
        bad_extra["unexpectedTopKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_nested_extra = copy.deepcopy(doc)
        bad_nested_extra["inputs"]["vehicle"]["unexpectedField"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_nested_extra)

        bad_prov = copy.deepcopy(doc)
        bad_prov["inputs"]["vehicle"]["maxVehicleMass_kg"]["provenance"]["ownerSupplied"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_prov)

        bad_zero = copy.deepcopy(doc)
        bad_zero["inputs"]["hydraulicLift"]["cylinderBore_m"]["value"] = 0
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_zero)

    def test_mpg_mechanics_result_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/mpg-mechanics-result.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        doc = json.loads(mpg_mechanics_result_json(calculate_mpg_mechanics(load_mpg_mechanics_input(INPUT_PATH))))
        validator.validate(doc)

        bad_extra = copy.deepcopy(doc)
        bad_extra["unexpectedTopKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_nested_extra = copy.deepcopy(doc)
        bad_nested_extra["results"]["liftLoad"]["unexpectedField"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_nested_extra)

        bad_norm_extra = copy.deepcopy(doc)
        bad_norm_extra["normalizedInput"]["unexpectedField"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_norm_extra)

        bad_status = copy.deepcopy(doc)
        bad_status["acceptanceStatus"] = "ACCEPTED"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_status)

        bad_sha = copy.deepcopy(doc)
        bad_sha["inputSha256"] = "not-a-sha256"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_sha)


if __name__ == "__main__":
    unittest.main()

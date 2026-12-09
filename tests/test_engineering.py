# SPDX-License-Identifier: Apache-2.0
import copy
from dataclasses import FrozenInstanceError
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment.config import ConfigError
from open_construction_equipment.engineering import (
    ANALYSIS_ID,
    EXPECTED_TRACE_IDS,
    analysis_result_json,
    calculate_static_longitudinal,
    load_analysis_input,
    normalized_analysis_input,
    parse_analysis_input,
    write_analysis_result,
)
from open_construction_equipment.validation import repository_root

ROOT = repository_root()
INPUT_PATH = ROOT / "examples/analysis/synthetic-lc001.json"
SCHEMA_PATH = ROOT / "schemas/engineering-analysis.schema.json"


class EngineeringTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def write(self, data):
        path = Path(self.temp.name) / "analysis.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def calculate(self, data=None):
        return calculate_static_longitudinal(parse_analysis_input(copy.deepcopy(data or self.data)))

    def test_independently_hand_calculated_sample(self):
        result = self.calculate()
        values = result["results"]
        gravity = 9.80665
        self.assertEqual(ANALYSIS_ID, "AN-LC-001A")
        self.assertEqual(values["totalMass_kg"], 2020)
        self.assertAlmostEqual(values["combinedCgX_m"], 291 / 2020, places=14)
        self.assertEqual(values["resultantX_m"], values["combinedCgX_m"])
        self.assertAlmostEqual(values["signedLoadMoments_Nm"]["aboutFrontSupport"], -1325 * gravity)
        self.assertAlmostEqual(values["signedLoadMoments_Nm"]["aboutRearSupport"], 2109 * gravity)
        self.assertAlmostEqual(values["staticMomentMargins_Nm"]["front"], 1325 * gravity)
        self.assertAlmostEqual(values["staticMomentMargins_Nm"]["rear"], 2109 * gravity)
        self.assertAlmostEqual(values["staticMomentMargins_Nm"]["minimum"], 1325 * gravity)
        self.assertAlmostEqual(values["supportReactions_N"]["front"], 2109 * gravity / 1.7)
        self.assertAlmostEqual(values["supportReactions_N"]["rear"], 1325 * gravity / 1.7)
        self.assertAlmostEqual(
            sum(values["supportReactions_N"].values()), 2020 * gravity
        )
        self.assertTrue(values["resultantWithinSupportInterval"])

    def test_resultant_exactly_on_front_support_boundary(self):
        self.data["inputs"]["machine"]["cgX_m"]["value"] = 0.8
        self.data["inputs"]["attachment"]["mass_kg"]["value"] = 0
        self.data["inputs"]["payload"]["mass_kg"]["value"] = 0
        values = self.calculate()["results"]
        self.assertEqual(values["resultantX_m"], 0.8)
        self.assertEqual(values["staticMomentMargins_Nm"]["front"], 0)
        self.assertEqual(values["staticMomentMargins_Nm"]["minimum"], 0)
        self.assertTrue(values["resultantWithinSupportInterval"])
        self.assertAlmostEqual(values["supportReactions_N"]["rear"], 0)

    def test_resultant_exactly_on_rear_support_boundary(self):
        self.data["inputs"]["machine"]["cgX_m"]["value"] = -0.9
        self.data["inputs"]["attachment"]["mass_kg"]["value"] = 0
        self.data["inputs"]["payload"]["mass_kg"]["value"] = 0
        values = self.calculate()["results"]
        self.assertEqual(values["resultantX_m"], -0.9)
        self.assertEqual(values["staticMomentMargins_Nm"]["rear"], 0)
        self.assertEqual(values["staticMomentMargins_Nm"]["minimum"], 0)
        self.assertTrue(values["resultantWithinSupportInterval"])
        self.assertAlmostEqual(values["supportReactions_N"]["front"], 0)

    def test_resultant_outside_support_interval(self):
        self.data["inputs"]["machine"]["cgX_m"]["value"] = 1.0
        self.data["inputs"]["attachment"]["mass_kg"]["value"] = 0
        self.data["inputs"]["payload"]["mass_kg"]["value"] = 0
        values = self.calculate()["results"]
        self.assertFalse(values["resultantWithinSupportInterval"])
        self.assertLess(values["staticMomentMargins_Nm"]["minimum"], 0)
        self.assertLess(values["supportReactions_N"]["rear"], 0)

    def test_zero_payload_has_no_special_zero_or_infinite_boundary(self):
        self.data["inputs"]["payload"]["mass_kg"]["value"] = 0
        values = self.calculate()["results"]
        self.assertEqual(values["totalMass_kg"], 1840)
        self.assertAlmostEqual(values["combinedCgX_m"], 12 / 1840)
        boundary = values["forwardZeroStaticMarginPayloadBoundary"]
        self.assertAlmostEqual(boundary["payloadMass_kg"], 1460 / 0.75)
        self.assertIsNone(boundary["reason"])

    def test_forward_zero_margin_boundary_matches_analytic_solution(self):
        values = self.calculate()["results"]
        boundary = values["forwardZeroStaticMarginPayloadBoundary"]
        self.assertAlmostEqual(boundary["payloadMass_kg"], 1946.6666666666667)
        self.assertIsNone(boundary["reason"])
        analytic_mass = -(1600 * (-0.15 - 0.8) + 240 * (1.05 - 0.8)) / (1.55 - 0.8)
        self.assertAlmostEqual(boundary["payloadMass_kg"], analytic_mass)
        self.data["inputs"]["payload"]["mass_kg"]["value"] = analytic_mass
        at_boundary = self.calculate()["results"]
        self.assertAlmostEqual(at_boundary["resultantX_m"], 0.8)
        self.assertAlmostEqual(at_boundary["staticMomentMargins_Nm"]["front"], 0, places=8)

    def test_undefined_forward_boundary_at_or_behind_front_support(self):
        for coordinate in (0.8, 0.0, -10.0):
            with self.subTest(coordinate=coordinate):
                self.data["inputs"]["payload"]["cgX_m"]["value"] = coordinate
                boundary = self.calculate()["results"]["forwardZeroStaticMarginPayloadBoundary"]
                self.assertIsNone(boundary["payloadMass_kg"])
                self.assertIn("not forward", boundary["reason"])

    def test_zero_or_negative_baseline_has_no_positive_boundary(self):
        for coordinate in (0.8, 1.0):
            with self.subTest(coordinate=coordinate):
                self.data["inputs"]["machine"]["cgX_m"]["value"] = coordinate
                self.data["inputs"]["attachment"]["mass_kg"]["value"] = 0
                self.data["inputs"]["payload"]["mass_kg"]["value"] = 0
                boundary = self.calculate()["results"]["forwardZeroStaticMarginPayloadBoundary"]
                self.assertIsNone(boundary["payloadMass_kg"])
                self.assertIn("zero or negative", boundary["reason"])

    def test_negative_algebraic_candidate_is_not_reported_as_boundary(self):
        self.data["inputs"]["machine"]["cgX_m"]["value"] = 1.0
        self.data["inputs"]["attachment"]["mass_kg"]["value"] = 0
        self.data["inputs"]["payload"]["mass_kg"]["value"] = 0
        self.data["inputs"]["payload"]["cgX_m"]["value"] = 0.0
        boundary = self.calculate()["results"]["forwardZeroStaticMarginPayloadBoundary"]
        self.assertIsNone(boundary["payloadMass_kg"])
        self.assertIsNotNone(boundary["reason"])

    def test_invalid_support_ordering_is_rejected(self):
        for rear, front in ((0.8, 0.8), (1.0, 0.8)):
            with self.subTest(rear=rear, front=front):
                self.data["inputs"]["supports"]["rearX_m"]["value"] = rear
                self.data["inputs"]["supports"]["frontX_m"]["value"] = front
                with self.assertRaisesRegex(ConfigError, "greater than"):
                    parse_analysis_input(self.data)

    def test_nonfinite_boolean_and_negative_values_are_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf"), True, -1):
            for point in ("machine", "attachment", "payload"):
                with self.subTest(value=value, point=point):
                    data = copy.deepcopy(self.data)
                    data["inputs"][point]["mass_kg"]["value"] = value
                    with self.assertRaises(ConfigError):
                        parse_analysis_input(data)

    def test_zero_bare_machine_mass_is_rejected(self):
        self.data["inputs"]["machine"]["mass_kg"]["value"] = 0
        with self.assertRaises(ConfigError):
            parse_analysis_input(self.data)

    def test_every_numeric_input_requires_provenance(self):
        quantities = [
            self.data["inputs"][point][key]
            for point in ("machine", "attachment", "payload")
            for key in ("mass_kg", "cgX_m")
        ] + [self.data["inputs"]["supports"][key] for key in ("rearX_m", "frontX_m")]
        self.assertEqual(len(quantities), 8)
        for index in range(len(quantities)):
            with self.subTest(index=index):
                data = copy.deepcopy(self.data)
                data_quantities = [
                    data["inputs"][point][key]
                    for point in ("machine", "attachment", "payload")
                    for key in ("mass_kg", "cgX_m")
                ] + [data["inputs"]["supports"][key] for key in ("rearX_m", "frontX_m")]
                del data_quantities[index]["provenance"]
                with self.assertRaisesRegex(ConfigError, "missing fields: provenance"):
                    parse_analysis_input(data)

    def test_missing_provenance_trace_or_false_origin_is_rejected(self):
        provenance = self.data["inputs"]["machine"]["mass_kg"]["provenance"]
        provenance["traceIds"] = []
        with self.assertRaisesRegex(ConfigError, "non-empty"):
            parse_analysis_input(self.data)
        provenance["traceIds"] = ["LC-001"]
        provenance["cadDerived"] = True
        with self.assertRaisesRegex(ConfigError, "explicitly deny"):
            parse_analysis_input(self.data)

    def test_unknown_or_invalid_trace_ids_are_rejected(self):
        self.data["traceIds"][-1] = "IF-MEC-999"
        with self.assertRaisesRegex(ConfigError, "canonical order"):
            parse_analysis_input(self.data)
        self.data = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
        self.data["inputs"]["payload"]["mass_kg"]["provenance"]["traceIds"] = ["HZ-999"]
        with self.assertRaisesRegex(ConfigError, "recognized analysis trace"):
            parse_analysis_input(self.data)

    def test_stable_analysis_id_and_status_cannot_be_changed(self):
        self.data["analysisId"] = "AN-OTHER"
        with self.assertRaisesRegex(ConfigError, "AN-LC-001A"):
            parse_analysis_input(self.data)
        self.data["analysisId"] = ANALYSIS_ID
        self.data["acceptanceStatus"] = "ASSESSED"
        with self.assertRaisesRegex(ConfigError, "NOT_ASSESSED"):
            parse_analysis_input(self.data)

    def test_out_of_float_range_integer_is_a_controlled_analysis_input_error(self):
        self.data["inputs"]["machine"]["mass_kg"]["value"] = 10**400
        with self.assertRaisesRegex(ConfigError, "finite number"):
            load_analysis_input(self.write(self.data))

    def test_whitespace_only_strings_are_rejected_by_runtime_and_schema(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["syntheticNotice"]["pattern"], r"\S")
        self.assertEqual(schema["$defs"]["provenance"]["properties"]["statement"]["pattern"], r"\S")
        validator = None
        if importlib.util.find_spec("jsonschema") is not None:
            import jsonschema
            jsonschema.Draft202012Validator.check_schema(schema)
            validator = jsonschema.Draft202012Validator(schema)
        for path in ("syntheticNotice", "provenance.statement"):
            with self.subTest(path=path):
                data = copy.deepcopy(self.data)
                if path == "syntheticNotice":
                    data["syntheticNotice"] = " \t\n "
                else:
                    data["inputs"]["machine"]["mass_kg"]["provenance"]["statement"] = " \t\n "
                with self.assertRaisesRegex(ConfigError, "non-empty string"):
                    parse_analysis_input(data)
                if validator is not None:
                    self.assertFalse(validator.is_valid(data))

    def test_duplicate_json_keys_are_rejected(self):
        path = Path(self.temp.name) / "duplicate.json"
        path.write_text('{"analysisId": "AN-LC-001A", "analysisId": "other"}', encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "duplicate JSON key"):
            load_analysis_input(path)

    def test_nonstandard_json_constants_are_rejected(self):
        path = Path(self.temp.name) / "nan.json"
        path.write_text('{"value": NaN}', encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "non-standard JSON"):
            load_analysis_input(path)

    def test_units_are_explicit_without_silent_conversion(self):
        self.data["inputs"]["machine"]["mass_kg"]["unit"] = "g"
        with self.assertRaisesRegex(ConfigError, "no units conversion"):
            parse_analysis_input(self.data)

    def test_unknown_and_missing_fields_are_rejected(self):
        self.data["inputs"]["supports"]["extra"] = 1
        with self.assertRaisesRegex(ConfigError, "unknown fields"):
            parse_analysis_input(self.data)
        del self.data["inputs"]["supports"]["extra"]
        del self.data["inputs"]["payload"]["cgX_m"]
        with self.assertRaisesRegex(ConfigError, "missing fields"):
            parse_analysis_input(self.data)

    def test_schema_and_runtime_agree_on_canonical_example(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["analysisId"]["const"], ANALYSIS_ID)
        self.assertEqual(
            [item["const"] for item in schema["properties"]["traceIds"]["prefixItems"]],
            list(EXPECTED_TRACE_IDS),
        )
        self.assertEqual(schema["properties"]["acceptanceStatus"]["const"], "NOT_ASSESSED")
        self.assertEqual(schema["properties"]["reviewStatus"]["const"], "UNREVIEWED")
        self.assertIs(schema["properties"]["physicalValidationPerformed"]["const"], False)
        if importlib.util.find_spec("jsonschema") is not None:
            import jsonschema
            jsonschema.Draft202012Validator.check_schema(schema)
            jsonschema.Draft202012Validator(schema).validate(self.data)

    def test_deterministic_hash_serialization_and_file_output(self):
        model = load_analysis_input(INPUT_PATH)
        first = calculate_static_longitudinal(model)
        second = calculate_static_longitudinal(load_analysis_input(INPUT_PATH))
        canonical = json.dumps(
            normalized_analysis_input(model), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        self.assertEqual(first["inputSha256"], hashlib.sha256(canonical.encode("utf-8")).hexdigest())
        self.assertEqual(analysis_result_json(first), analysis_result_json(second))
        output = write_analysis_result(first, Path(self.temp.name) / "nested")
        self.assertEqual(output.read_bytes(), analysis_result_json(second).encode("utf-8"))
        self.assertTrue(output.read_bytes().endswith(b"\n"))

    def test_input_models_are_immutable_and_output_is_not_an_acceptance_verdict(self):
        model = load_analysis_input(INPUT_PATH)
        with self.assertRaises(FrozenInstanceError):
            model.analysis_id = "changed"
        result = calculate_static_longitudinal(model)
        self.assertEqual(result["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(result["reviewStatus"], "UNREVIEWED")
        self.assertIs(result["physicalValidationPerformed"], False)
        for excluded in ("slope", "braking", "turning", "terrain", "track slip", "fatigue", "hydraulic", "standards"):
            self.assertIn(excluded, " ".join(result["exclusions"]))


class ExtendedEngineeringAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_lc002_braking_kinematics_adhesion_and_edge_cases(self):
        from open_construction_equipment.engineering_cases import (
            calculate_forward_braking,
            load_lc002_input,
            parse_lc002_input,
        )

        raw = json.loads((ROOT / "examples/analysis/synthetic-lc002.json").read_text(encoding="utf-8"))
        model = load_lc002_input(ROOT / "examples/analysis/synthetic-lc002.json")
        res = calculate_forward_braking(model)
        self.assertEqual(res["analysisId"], "AN-LC-002A")
        self.assertEqual(res["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(res["reviewStatus"], "UNREVIEWED")
        self.assertIs(res["physicalValidationPerformed"], False)
        self.assertTrue(analysis_result_json(res).isascii())
        vals = res["results"]
        self.assertAlmostEqual(vals["kinematicsAtSuppliedDeceleration"]["totalStoppingDistance_m"], 1.44, places=12)
        self.assertAlmostEqual(vals["brakingAndAdhesion"]["adhesionUtilization"], 2.0 / (0.55 * 9.80665), places=12)
        self.assertAlmostEqual(
            vals["dynamicSupportReactions_N"]["front"] + vals["dynamicSupportReactions_N"]["rear"],
            vals["totalNormalForce_N"], places=9,
        )

        # Reject non-SI speed unit (km/h) without silent conversion.
        bad_unit = copy.deepcopy(raw)
        bad_unit["inputs"]["braking"]["initialSpeed_mps"]["unit"] = "km/h"
        with self.assertRaisesRegex(ConfigError, "no units conversion"):
            parse_lc002_input(bad_unit)

        # Supplied deceleration exceeding adhesion does NOT clamp supplied kinematics.
        over_mu = copy.deepcopy(raw)
        over_mu["inputs"]["braking"]["suppliedDeceleration_mps2"]["value"] = 8.0
        over_res = calculate_forward_braking(parse_lc002_input(over_mu))["results"]
        self.assertTrue(over_res["brakingAndAdhesion"]["adhesionBoundExceeded"])
        self.assertGreater(over_res["brakingAndAdhesion"]["adhesionUtilization"], 1.0)
        self.assertAlmostEqual(over_res["kinematicsAtSuppliedDeceleration"]["brakingDistance_m"], 1.6**2 / 16.0, places=12)
        self.assertLess(
            over_res["kinematicsAtSuppliedDeceleration"]["brakingDistance_m"],
            over_res["kinematicsAtAdhesionBound"]["brakingDistance_m"],
        )

        # Steep downhill exceeding friction angle yields null adhesion stopping distance with reason.
        steep = copy.deepcopy(raw)
        steep["inputs"]["braking"]["gradeAngle_rad"]["value"] = -0.8
        steep_res = calculate_forward_braking(parse_lc002_input(steep))["results"]
        self.assertIsNone(steep_res["kinematicsAtAdhesionBound"]["brakingDistance_m"])
        self.assertTrue(steep_res["kinematicsAtAdhesionBound"]["reason"])

        # Zero speed yields exact 0.0 stopping distances.
        zero_v = copy.deepcopy(raw)
        zero_v["inputs"]["braking"]["initialSpeed_mps"]["value"] = 0.0
        zero_res = calculate_forward_braking(parse_lc002_input(zero_v))["results"]
        self.assertEqual(zero_res["kinematicsAtSuppliedDeceleration"]["totalStoppingDistance_m"], 0.0)

    def test_lc003_cross_slope_signed_fault_force_and_scrub_exclusion(self):
        from open_construction_equipment.engineering_cases import (
            calculate_cross_slope_fault,
            load_lc003_input,
            parse_lc003_input,
        )

        raw = json.loads((ROOT / "examples/analysis/synthetic-lc003.json").read_text(encoding="utf-8"))
        res = calculate_cross_slope_fault(load_lc003_input(ROOT / "examples/analysis/synthetic-lc003.json"))
        self.assertEqual(res["analysisId"], "AN-LC-003A")
        self.assertIn("skid-steer track-ground scrub resistance", res["exclusions"])
        self.assertTrue(analysis_result_json(res).isascii())
        fault = res["results"]["asymmetricTractionFault"]
        self.assertEqual(fault["faultedTrackMode"], "LOCKED_DRAG_BRAKING")
        self.assertAlmostEqual(fault["asymmetricYawMoment_Nm"], -3600.0, places=12)
        self.assertAlmostEqual(fault["asymmetricYawMomentMagnitude_Nm"], 3600.0, places=12)
        self.assertTrue(fault["scrubResistanceExcluded"])
        lat = res["results"]["lateralTrackReactions_N"]
        self.assertAlmostEqual(
            lat["leftUphillAtPlusY"] + lat["rightDownhillAtMinusY"],
            res["results"]["slopeForces_N"]["normalToGround"], places=9,
        )

        # Freewheel fault (0 N) produces smaller yaw moment magnitude than locked-drag braking (-1500 N).
        freewheel = copy.deepcopy(raw)
        freewheel["inputs"]["tractionFault"]["faultedTrackForce_N"]["value"] = 0.0
        fw_fault = calculate_cross_slope_fault(parse_lc003_input(freewheel))["results"]["asymmetricTractionFault"]
        self.assertEqual(fw_fault["faultedTrackMode"], "FREEWHEEL_ZERO_FORCE")
        self.assertAlmostEqual(fw_fault["asymmetricYawMoment_Nm"], -2700.0, places=12)
        self.assertLess(fw_fault["asymmetricYawMomentMagnitude_Nm"], fault["asymmetricYawMomentMagnitude_Nm"])

    def test_hydraulic_single_volumetric_efficiency_and_heat_separation(self):
        from open_construction_equipment.engineering_cases import (
            calculate_hydraulic_screen,
            load_hydraulic_input,
            parse_hydraulic_input,
        )

        raw = json.loads((ROOT / "examples/analysis/synthetic-hyd001.json").read_text(encoding="utf-8"))
        res = calculate_hydraulic_screen(load_hydraulic_input(ROOT / "examples/analysis/synthetic-hyd001.json"))
        self.assertEqual(res["analysisId"], "AN-HYD-001A")
        self.assertTrue(analysis_result_json(res).isascii())
        pf = res["results"]["powerAndFlow"]
        th = res["results"]["thermalSeparation"]
        # Volumetric efficiency is applied once: delivered = (P_elec * eta_m * eta_v * eta_mech) / p_op.
        expected_flow = (10000.0 * 0.88 * 0.92 * 0.90) / 18000000.0
        self.assertAlmostEqual(pf["deliveredPumpFlow_m3_s"], expected_flow, places=15)
        self.assertAlmostEqual(pf["theoreticalZeroSlipFlow_m3_s"], expected_flow / 0.92, places=15)
        self.assertAlmostEqual(pf["powerClosureResidual_W"], 0.0, places=9)
        self.assertAlmostEqual(th["electricMotorHeatLossPeak_W"], 1200.0, places=9)
        self.assertAlmostEqual(
            th["electricMotorHeatLossPeak_W"] + th["hydraulicOilHeatLoadPeak_W"] + pf["usefulCylinderPower_W"],
            pf["electricalInputPower_W"], places=9,
        )

        # Reject invalid geometry/pressure/unit combinations.
        for mutate, regex in (
            (lambda d: d["inputs"]["pumpDrive"]["reliefPressure_Pa"].update(value=10000000.0), "reliefPressure_Pa"),
            (lambda d: d["inputs"]["pumpDrive"]["circuitPressureDrop_Pa"].update(value=18000000.0), "circuitPressureDrop_Pa"),
            (lambda d: d["inputs"]["liftCylinder"]["rodDiameter_m"].update(value=0.063), "rodDiameter_m"),
            (lambda d: d["inputs"]["liftCylinder"]["cylinderCount"].update(value=1.5), "integer"),
            (lambda d: d["inputs"]["pumpDrive"]["operatingPressure_Pa"].update(unit="bar"), "no units conversion"),
        ):
            bad = copy.deepcopy(raw)
            mutate(bad)
            with self.assertRaisesRegex(ConfigError, regex):
                parse_hydraulic_input(bad)

    def test_electrical_thermal_lower_root_bleed_guard_and_exact_precharge(self):
        from open_construction_equipment.engineering_cases import (
            calculate_electrical_thermal_screen,
            load_electrical_thermal_input,
            parse_electrical_thermal_input,
        )

        raw = json.loads((ROOT / "examples/analysis/synthetic-elc001.json").read_text(encoding="utf-8"))
        res = calculate_electrical_thermal_screen(load_electrical_thermal_input(ROOT / "examples/analysis/synthetic-elc001.json"))
        self.assertEqual(res["analysisId"], "AN-ELC-001A")
        self.assertTrue(analysis_result_json(res).isascii())
        vals = res["results"]
        self.assertEqual(vals["protectionSettingsStatus"], "TBD")
        self.assertAlmostEqual(vals["continuousLoad"]["packCurrent_A"], 200.0, places=12)
        self.assertAlmostEqual(vals["continuousLoad"]["terminalVoltage_V"], 90.0, places=12)
        self.assertGreaterEqual(vals["peakLoad"]["terminalVoltage_V"], 48.0)
        self.assertAlmostEqual(vals["continuousLoad"]["jouleHeat_W"], 1200.0, places=12)
        self.assertAlmostEqual(vals["continuousLoad"]["cRate_per_h"], 0.64, places=12)
        self.assertAlmostEqual(vals["continuousThermalScreen"]["adiabaticTemperatureRise_K"], 9.0, places=12)
        # Exact finite-fraction precharge energy: 0.5 * C * V^2 * f * (2 - f).
        expected_pre_r = 0.5 * 0.008 * (96.0**2) * 0.95 * (2.0 - 0.95)
        self.assertAlmostEqual(vals["precharge"]["exactResistorEnergy_J"], expected_pre_r, places=12)
        self.assertAlmostEqual(vals["precharge"]["energyClosureResidual_J"], 0.0, places=12)

        # Guard V_safe >= V_init -> exact 0.0 s bleed discharge time.
        for v_safe in (108.0, 120.0):
            guarded = copy.deepcopy(raw)
            guarded["inputs"]["prechargeAndBleed"]["safeVoltageThreshold_V"]["value"] = v_safe
            bleed = calculate_electrical_thermal_screen(parse_electrical_thermal_input(guarded))["results"]["bleedDischarge"]
            self.assertTrue(bleed["alreadyAtOrBelowThreshold"])
            self.assertEqual(bleed["dischargeTime_s"], 0.0)
            self.assertEqual(bleed["resistorEnergyDissipated_J"], 0.0)

        # Zero continuous load power yields exact 0.0 A.
        zero_p = copy.deepcopy(raw)
        zero_p["inputs"]["load"]["continuousLoadPower_W"]["value"] = 0.0
        zero_cont = calculate_electrical_thermal_screen(parse_electrical_thermal_input(zero_p))["results"]["continuousLoad"]
        self.assertEqual(zero_cont["packCurrent_A"], 0.0)
        self.assertEqual(zero_cont["dischargeElectricalEfficiency"], 1.0)

        # Exact maximum resistive power transfer boundary (discriminant == 0) must not
        # overshoot voltageDropFraction > 0.5 or efficiency < 0.5 by 1 ULP.
        ulp_boundary = copy.deepcopy(raw)
        voc = 893.2577720277969
        r_int = 0.8694796324108985
        p_max = (voc * voc) / (4.0 * r_int)
        ulp_boundary["inputs"]["pack"]["openCircuitVoltage_V"]["value"] = voc
        ulp_boundary["inputs"]["pack"]["internalResistance_Ohm"]["value"] = r_int
        ulp_boundary["inputs"]["load"]["continuousLoadPower_W"]["value"] = p_max
        ulp_boundary["inputs"]["load"]["peakLoadPower_W"]["value"] = p_max
        ulp_res = calculate_electrical_thermal_screen(parse_electrical_thermal_input(ulp_boundary))
        for load_key in ("continuousLoad", "peakLoad"):
            point = ulp_res["results"][load_key]
            self.assertLessEqual(point["voltageDropFraction"], 0.5)
            self.assertGreaterEqual(point["dischargeElectricalEfficiency"], 0.5)
            self.assertGreaterEqual(point["terminalVoltage_V"], 0.5 * voc)

        # Exceeding maximum resistive power transfer V_oc^2 / (4 R_int) fails closed.
        overload = copy.deepcopy(raw)
        overload["inputs"]["load"]["peakLoadPower_W"]["value"] = 80000.0
        with self.assertRaisesRegex(ConfigError, "maximum resistive power transfer"):
            calculate_electrical_thermal_screen(parse_electrical_thermal_input(overload))

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema is not installed")
    def test_phase2_analysis_input_and_result_schemas_validate_draft_2020_12(self):
        import jsonschema
        from open_construction_equipment.engineering_cases import run_analysis_case

        cases = (
            ("lc002", "examples/analysis/synthetic-lc002.json",
             "schemas/analysis-lc002-input.schema.json", "schemas/analysis-lc002-result.schema.json"),
            ("lc003", "examples/analysis/synthetic-lc003.json",
             "schemas/analysis-lc003-input.schema.json", "schemas/analysis-lc003-result.schema.json"),
            ("hydraulic", "examples/analysis/synthetic-hyd001.json",
             "schemas/analysis-hyd001-input.schema.json", "schemas/analysis-hyd001-result.schema.json"),
            ("electrical-thermal", "examples/analysis/synthetic-elc001.json",
             "schemas/analysis-elc001-input.schema.json", "schemas/analysis-elc001-result.schema.json"),
        )
        for case_name, input_rel, in_schema_rel, out_schema_rel in cases:
            with self.subTest(case=case_name):
                in_schema = json.loads((ROOT / in_schema_rel).read_text(encoding="utf-8"))
                out_schema = json.loads((ROOT / out_schema_rel).read_text(encoding="utf-8"))
                jsonschema.Draft202012Validator.check_schema(in_schema)
                jsonschema.Draft202012Validator.check_schema(out_schema)
                in_val = jsonschema.Draft202012Validator(in_schema)
                out_val = jsonschema.Draft202012Validator(out_schema)

                input_doc = json.loads((ROOT / input_rel).read_text(encoding="utf-8"))
                in_val.validate(input_doc)
                bad_in = copy.deepcopy(input_doc)
                bad_in["unexpected"] = True
                self.assertFalse(in_val.is_valid(bad_in))

                result_doc = run_analysis_case(case_name, ROOT / input_rel)
                out_val.validate(result_doc)
                bad_out = copy.deepcopy(result_doc)
                bad_out["acceptanceStatus"] = "PASSED"
                self.assertFalse(out_val.is_valid(bad_out))
                bad_empty_norm = copy.deepcopy(result_doc)
                bad_empty_norm["normalizedInput"] = {}
                self.assertFalse(out_val.is_valid(bad_empty_norm))
                bad_extra_norm = copy.deepcopy(result_doc)
                bad_extra_norm["normalizedInput"]["unexpected"] = True
                self.assertFalse(out_val.is_valid(bad_extra_norm))
                bad_extra_inputs = copy.deepcopy(result_doc)
                bad_extra_inputs["normalizedInput"]["inputs"]["unexpected"] = True
                self.assertFalse(out_val.is_valid(bad_extra_inputs))
                bad_flag_norm = copy.deepcopy(result_doc)
                bad_flag_norm["normalizedInput"]["physicalValidationPerformed"] = True
                self.assertFalse(out_val.is_valid(bad_flag_norm))

        # Cross-field schema checks: AN-LC-003A faultedTrackMode vs faultedTrackForce_N sign.
        lc3_out_schema = json.loads((ROOT / "schemas/analysis-lc003-result.schema.json").read_text(encoding="utf-8"))
        lc3_out_val = jsonschema.Draft202012Validator(lc3_out_schema)
        lc3_res = run_analysis_case("lc003", ROOT / "examples/analysis/synthetic-lc003.json")
        for bad_mode, bad_force in (
            ("LOCKED_DRAG_BRAKING", 0.0),
            ("LOCKED_DRAG_BRAKING", 100.0),
            ("FREEWHEEL_ZERO_FORCE", -10.0),
            ("REDUCED_OR_POSITIVE_DRIVE", 0.0),
            ("REDUCED_OR_POSITIVE_DRIVE", -5.0),
        ):
            bad_lc3 = copy.deepcopy(lc3_res)
            bad_lc3["results"]["asymmetricTractionFault"]["faultedTrackMode"] = bad_mode
            bad_lc3["results"]["asymmetricTractionFault"]["faultedTrackForce_N"] = bad_force
            self.assertFalse(lc3_out_val.is_valid(bad_lc3))

        # Exact max-power-transfer ULP boundary AN-ELC-001A output validates against Draft 2020-12 schema.
        from open_construction_equipment.engineering_cases import (
            calculate_electrical_thermal_screen,
            parse_electrical_thermal_input,
        )
        elc_out_schema = json.loads((ROOT / "schemas/analysis-elc001-result.schema.json").read_text(encoding="utf-8"))
        elc_out_val = jsonschema.Draft202012Validator(elc_out_schema)
        elc_raw = json.loads((ROOT / "examples/analysis/synthetic-elc001.json").read_text(encoding="utf-8"))
        voc = 893.2577720277969
        r_int = 0.8694796324108985
        p_max = (voc * voc) / (4.0 * r_int)
        elc_raw["inputs"]["pack"]["openCircuitVoltage_V"]["value"] = voc
        elc_raw["inputs"]["pack"]["internalResistance_Ohm"]["value"] = r_int
        elc_raw["inputs"]["load"]["continuousLoadPower_W"]["value"] = p_max
        elc_raw["inputs"]["load"]["peakLoadPower_W"]["value"] = p_max
        elc_out_val.validate(calculate_electrical_thermal_screen(parse_electrical_thermal_input(elc_raw)))


if __name__ == "__main__":
    unittest.main()

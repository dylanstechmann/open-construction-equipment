# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import copy
import csv
from dataclasses import replace
import json
import math
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.mpg_electrical import (
    MPG_ELECTRICAL_ANALYSIS_ID,
    MPG_ELECTRICAL_DRAWING_FILE,
    MPG_ELECTRICAL_INPUT_REL,
    MPG_ELECTRICAL_SCHEMA,
    calculate_mpg_electrical,
    export_mpg_electrical,
    iso13855_intrusion_mm,
    load_mpg_electrical_input,
    mpg_electrical_result_json,
    render_mpg_electrical_drawing,
)
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input

ROOT = Path(__file__).resolve().parents[1]


class MpgElectricalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mech = load_mpg_mechanics_input(ROOT / MPG_INPUT_REL)
        self.elec = load_mpg_electrical_input(ROOT / MPG_ELECTRICAL_INPUT_REL)

    def test_epistemic_and_deterministic_calculation(self) -> None:
        res_a = calculate_mpg_electrical(self.mech, self.elec)
        res_b = calculate_mpg_electrical(self.mech, self.elec)
        txt_a = mpg_electrical_result_json(res_a)
        txt_b = mpg_electrical_result_json(res_b)
        self.assertEqual(txt_a, txt_b)
        self.assertTrue(txt_a.isascii())
        self.assertEqual(res_a["schema"], MPG_ELECTRICAL_SCHEMA)
        self.assertEqual(res_a["analysisId"], MPG_ELECTRICAL_ANALYSIS_ID)
        self.assertEqual(res_a["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(res_a["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(res_a["reviewStatus"], "UNREVIEWED")
        self.assertFalse(res_a["physicalValidationPerformed"])
        self.assertFalse(res_a["fabricationRelease"])
        self.assertFalse(res_a["commercialDistributionInScope"])
        self.assertEqual(res_a["protectionSettingsStatus"], "TBD")
        self.assertEqual(res_a["drawingFiles"], [MPG_ELECTRICAL_DRAWING_FILE])

    def test_mains_voltage_drop_and_dc_bus_bleed_math(self) -> None:
        res = calculate_mpg_electrical(self.mech, self.elec)
        mains = res["mainsAndPowerDistribution"]
        # 10 kW HPU / 0.88 motor efficiency = 11363.64 W electrical input
        self.assertAlmostEqual(mains["hpuNameplateElectricalInput_W"], 10000.0 / 0.88, places=1)
        # Sequential peak power < connected nameplate total
        self.assertLess(mains["sequentialInterlockPeakPower_W"], mains["connectedNameplateTotalPower_W"])
        self.assertLess(mains["hpuSoftStartInrushCurrent_A"], mains["hpuDolInrushCurrent_A"])
        self.assertTrue(mains["withinFivePctTotalDropScreen"])
        self.assertGreater(mains["auxPsuHeadroom_pct"], 20.0)
        # Analytic DC-bus bleed: RC = 33e3 * 1100e-6 = 36.3 s
        expected_nom = 36.3 * math.log(565.0 / 50.0)
        expected_chop = 36.3 * math.log(720.0 / 50.0)
        self.assertAlmostEqual(mains["vfdDcBusBleedNominalTime_s"], expected_nom, places=2)
        self.assertAlmostEqual(mains["vfdDcBusBleedChopperTime_s"], expected_chop, places=2)
        # Edge case: V_safe >= V_dc_init -> 0.0 s (Review Focus #3)
        elec_safe = replace(self.elec, vfd_safe_touch_voltage_v=800.0)
        res_safe = calculate_mpg_electrical(self.mech, elec_safe)
        self.assertEqual(res_safe["mainsAndPowerDistribution"]["vfdDcBusBleedNominalTime_s"], 0.0)
        self.assertEqual(res_safe["mainsAndPowerDistribution"]["vfdDcBusBleedChopperTime_s"], 0.0)

    def test_vfd_braking_holding_brake_and_hard_stop_runaway(self) -> None:
        res = calculate_mpg_electrical(self.mech, self.elec)
        vfd = res["vfdBrakingAndHardStop"]
        self.assertAlmostEqual(vfd["loadedPalletMass_kg"], 2580.0, places=2)
        self.assertAlmostEqual(vfd["nominalShuttleVelocity_mps"], 0.16, places=4)
        self.assertAlmostEqual(vfd["runawayShuttleVelocity_mps"], 0.24, places=4)
        self.assertAlmostEqual(vfd["nominalKineticEnergy_J"], 0.5 * 2580.0 * 0.16**2, places=2)
        self.assertAlmostEqual(vfd["runawayKineticEnergy_J"], 0.5 * 2580.0 * 0.24**2, places=2)
        self.assertGreater(vfd["holdingBrakeSlopeSafetyRatio"], 10.0)
        self.assertGreater(vfd["holdingBrakeDriveTorqueRatio"], 1.0)
        self.assertGreater(vfd["hardStopAnchorShearSafetyRatio"], 10.0)
        self.assertTrue(vfd["hardStopMeetsMinShearScreen"])

    def test_iso13855_three_resolution_regimes_and_setback(self) -> None:
        # Review Focus #1: exact piecewise ISO 13855 C(d) regimes
        self.assertEqual(iso13855_intrusion_mm(10.0), (0.0, "FINGER_LE_14MM"))
        self.assertEqual(iso13855_intrusion_mm(14.0), (0.0, "FINGER_LE_14MM"))
        self.assertEqual(iso13855_intrusion_mm(30.0), (128.0, "HAND_14_TO_40MM"))
        self.assertEqual(iso13855_intrusion_mm(40.0), (208.0, "HAND_14_TO_40MM"))
        self.assertEqual(iso13855_intrusion_mm(40.1), (850.0, "ARM_GT_40MM"))
        self.assertEqual(iso13855_intrusion_mm(70.0), (850.0, "ARM_GT_40MM"))

        res = calculate_mpg_electrical(self.mech, self.elec)
        lc = res["lightCurtainAndEnvelopeSafety"]
        self.assertEqual(lc["intrusionRegime"], "HAND_14_TO_40MM")
        self.assertAlmostEqual(lc["shuttleStopTimeBudget_ms"], 99.0, places=2)
        self.assertAlmostEqual(lc["liftStopTimeBudget_ms"], 89.0, places=2)
        self.assertAlmostEqual(lc["requiredShuttleSetback_mm"], 1600.0 * 0.099 + 128.0, places=2)
        self.assertTrue(lc["meetsSetbackScreen"])
        self.assertGreater(lc["setbackMargin_mm"], 100.0)

        # Coarse 70 mm beam jumps to C=850 mm and fails 420 mm apron setback
        res_coarse = calculate_mpg_electrical(self.mech, replace(self.elec, curtain_beam_resolution_mm=70.0))
        lc_coarse = res_coarse["lightCurtainAndEnvelopeSafety"]
        self.assertEqual(lc_coarse["intrusionRegime"], "ARM_GT_40MM")
        self.assertFalse(lc_coarse["meetsSetbackScreen"])
        self.assertLess(lc_coarse["setbackMargin_mm"], 0.0)

    def test_sensor_matrix_matches_bom_sen_001_quantity(self) -> None:
        # Review Focus #5: 24 sensors matching BOM-MPG-SEN-001
        with (ROOT / "hardware/mpg01/bom/mpg01-bom.csv").open(newline="", encoding="utf-8") as handle:
            bom_rows = {row["item_id"]: row for row in csv.DictReader(handle, strict=True)}
        bom_sen_qty = int(bom_rows["BOM-MPG-SEN-001"]["quantity"])
        res = calculate_mpg_electrical(self.mech, self.elec)
        sm = res["sensorValidityMatrix"]
        self.assertEqual(sm["bomSensorTotalCount"], bom_sen_qty)
        self.assertEqual(sum(g["countInBomSen001"] for g in sm["groups"]), bom_sen_qty)
        self.assertGreater(sm["liftWatchdogTimeout_s"], 30.0)
        self.assertGreater(sm["shuttleWatchdogTimeout_s"], 20.0)

    def test_drawing_svg_ascii_xml_and_explorer_whitelist(self) -> None:
        from open_construction_equipment.explorer import _parse_mpg_svg_elements

        res = calculate_mpg_electrical(self.mech, self.elec)
        svg_standalone = render_mpg_electrical_drawing(res, standalone=True)
        svg_inline = render_mpg_electrical_drawing(res, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_inline.isascii())
        ET.fromstring(svg_standalone)
        ET.fromstring(svg_inline)
        # Ensure Explorer strict SVG primitive parser accepts DWG-MPG-05 cleanly
        elems = _parse_mpg_svg_elements(svg_inline)
        self.assertGreater(len(elems), 20)

    def test_fail_closed_invalid_inputs_privacy_and_symlink(self) -> None:
        raw = json.loads((ROOT / MPG_ELECTRICAL_INPUT_REL).read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Unknown key
            bad_extra = copy.deepcopy(raw)
            bad_extra["unexpectedKey"] = True
            p_extra = tmp_path / "extra.json"
            p_extra.write_text(json.dumps(bad_extra), encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_mpg_electrical_input(p_extra)

            # Boolean value masquerading as number
            bad_bool = copy.deepcopy(raw)
            bad_bool["inputs"]["supply"]["lineToLineVoltage_V"]["value"] = True
            p_bool = tmp_path / "bool.json"
            p_bool.write_text(json.dumps(bad_bool), encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_mpg_electrical_input(p_bool)

            # Non-positive resistance
            bad_zero = copy.deepcopy(raw)
            bad_zero["inputs"]["vfdAndHardStop"]["vfdBleedResistance_kOhm"]["value"] = 0.0
            p_zero = tmp_path / "zero.json"
            p_zero.write_text(json.dumps(bad_zero), encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_mpg_electrical_input(p_zero)

            # Private location data rejection (Review Focus #4)
            bad_priv = copy.deepcopy(raw)
            bad_priv["syntheticNotice"] = "Site located at 37.7749, -122.4194"
            p_priv = tmp_path / "priv.json"
            p_priv.write_text(json.dumps(bad_priv), encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_mpg_electrical_input(p_priv)

            # Symlink output directory rejected before writing (Review Focus #4)
            real_dir = tmp_path / "real"
            real_dir.mkdir()
            sym_dir = tmp_path / "sym"
            sym_dir.symlink_to(real_dir)
            with self.assertRaises(OSError):
                export_mpg_electrical(self.mech, self.elec, sym_dir)
            self.assertEqual(list(real_dir.iterdir()), [])

    def test_optional_jsonschema_validation(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema package not installed")
        in_schema = json.loads((ROOT / "schemas/mpg-electrical-input.schema.json").read_text(encoding="utf-8"))
        out_schema = json.loads((ROOT / "schemas/mpg-electrical-result.schema.json").read_text(encoding="utf-8"))
        raw_in = json.loads((ROOT / MPG_ELECTRICAL_INPUT_REL).read_text(encoding="utf-8"))
        res = calculate_mpg_electrical(self.mech, self.elec)
        jsonschema.Draft202012Validator(in_schema).validate(raw_in)
        jsonschema.Draft202012Validator(out_schema).validate(res)


if __name__ == "__main__":
    unittest.main()

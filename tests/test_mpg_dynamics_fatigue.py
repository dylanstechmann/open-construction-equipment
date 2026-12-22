# SPDX-License-Identifier: Apache-2.0
"""Deterministic tests for OCE-MPG-01 modal/P-Delta dynamics, AISC 360 App. 3 fatigue & elastoplastic impact (AN-MPG-011A)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_dynamics_fatigue import (
    MPG_DYNAMICS_FATIGUE_DRAWING_FILE,
    asce7_elastic_sa_g,
    calculate_mpg_dynamics_fatigue,
    evaluate_aisc_fatigue_detail,
    export_mpg_dynamics_fatigue,
    mpg_dynamics_fatigue_result_json,
    render_mpg_dynamics_fatigue_drawing,
    simulate_elastoplastic_drop_impact,
    symmetric_jacobi_eigh,
)
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input
from open_construction_equipment.mpg_sim import MPG_SIM_DINING_RUSH_REL, MPG_SIM_TOWER_4L2B_REL, load_mpg_sim_input
from open_construction_equipment.validation import _assert_no_open_schema_objects, _validate_against_local_schema

ROOT = Path(__file__).resolve().parents[1]
EXPLORER_SVG_WHITELIST = frozenset({"svg", "rect", "line", "polyline", "polygon", "circle", "text"})


class MpgDynamicsFatigueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech = load_mpg_mechanics_input(ROOT / MPG_INPUT_REL)
        cls.dining = load_mpg_sim_input(ROOT / MPG_SIM_DINING_RUSH_REL)
        cls.tower = load_mpg_sim_input(ROOT / MPG_SIM_TOWER_4L2B_REL)
        cls.result = calculate_mpg_dynamics_fatigue(cls.mech, cls.dining, cls.tower)

    def test_epistemic_and_release_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["analysisId"], "AN-MPG-011A")
        self.assertEqual(r["schema"], "open-construction-equipment/mpg-dynamics-fatigue-result/1")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertEqual(r["dynamicsAndFatigueDesignStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_DYNAMICS_FATIGUE_DRAWING_FILE])

    def test_jacobi_modal_eigenvalues_asce7_resonance_and_pdelta_buckling(self) -> None:
        # Independent 2x2 symmetric Jacobi check: [[4, 1], [1, 4]] -> eigenvalues 3 and 5
        evals, _ = symmetric_jacobi_eigh([[4.0, 1.0], [1.0, 4.0]])
        self.assertAlmostEqual(evals[0], 3.0, places=9)
        self.assertAlmostEqual(evals[1], 5.0, places=9)

        pc = self.result["modalAndPDeltaDynamics"]["portalCases"]
        for c in pc.values():
            self.assertLess(c["maxModalEigenResidual"], 1e-8)
            self.assertAlmostEqual(c["totalModalEffectiveMassPct"], 100.0, places=2)
            self.assertGreaterEqual(c["pDeltaDriftAmplification"], 1.0)
            self.assertGreater(c["mode2Frequency_Hz"], c["mode1Frequency_Hz"])

        c2u, c2b = pc["twoLevelUnbracedSway"], pc["twoLevelBraced"]
        c4u, c4b = pc["fourLevelTowerUnbracedSway"], pc["fourLevelTowerBraced"]
        self.assertGreater(c2b["mode1Frequency_Hz"] / c2u["mode1Frequency_Hz"], 4.5)
        self.assertGreater(c4b["mode1Frequency_Hz"] / c4u["mode1Frequency_Hz"], 7.0)
        self.assertTrue(c2b["within20PctOf60HzHpuMotor"])
        self.assertTrue(c2b["requiresHpuVibrationIsolators"])
        self.assertFalse(c4b["requiresHpuVibrationIsolators"])
        self.assertTrue(c4u["onAsce7SpectralPlateau"])
        self.assertAlmostEqual(c4u["asce7ElasticSaMode1_g"], 0.60, places=3)
        self.assertGreater(c2b["elasticBucklingLoadFactorLambdaCr"] / c2u["elasticBucklingLoadFactorLambdaCr"], 18.0)
        self.assertGreater(c4b["elasticBucklingLoadFactorLambdaCr"] / c4u["elasticBucklingLoadFactorLambdaCr"], 30.0)

    def test_aisc360_appendix3_fatigue_goodman_pin_and_two_block_miner(self) -> None:
        # Exact threshold behavior: dS <= F_TH -> infinite life & D = 0
        inf_row = evaluate_aisc_fatigue_detail("TEST_INF", "Below Fth", "E", 31.0, 200000)
        self.assertTrue(inf_row["infiniteLife"])
        self.assertIsNone(inf_row["calculatedLife_cycles"])
        self.assertEqual(inf_row["palmgrenMinerDamage20Yr"], 0.0)

        fat = self.result["structuralFatigueAisc360"]
        by_id = {d["detailId"]: d for d in fat["aiscSteelDetails"]}
        self.assertFalse(by_id["BASEPLATE_WELD_4L_UNBRACED"]["passes20YrFatigueScreen"])
        self.assertGreater(by_id["BASEPLATE_WELD_4L_UNBRACED"]["palmgrenMinerDamage20Yr"], 1.0)
        self.assertTrue(by_id["BASEPLATE_WELD_4L_BRACED"]["infiniteLife"])
        self.assertEqual(by_id["BASEPLATE_WELD_4L_BRACED"]["palmgrenMinerDamage20Yr"], 0.0)
        self.assertFalse(by_id["HEADER_M20_SNUG_CAT_E"]["infiniteLife"])
        self.assertTrue(by_id["HEADER_M20_PRETENSIONED_CAT_D"]["infiniteLife"])
        self.assertTrue(by_id["PALLET_STRINGER_RIB_TOE"]["passes20YrFatigueScreen"])

        pin = fat["sheavePinGoodmanScreen"]
        self.assertTrue(pin["passesInfiniteLifeGoodmanScreen"])
        self.assertGreater(pin["modifiedGoodmanFactorOfSafety"], 5.0)

        miner = fat["shuttleTrackTwoBlockMiner"]
        self.assertTrue(miner["passes20YrMinerScreen"])
        self.assertEqual(miner["normalBlockDamage"], 0.0)
        self.assertGreater(miner["emergencyStopBlockDamage"], 0.0)
        self.assertAlmostEqual(
            miner["totalPalmgrenMinerDamage"],
            miner["normalBlockDamage"] + miner["emergencyStopBlockDamage"],
            places=6,
        )

    def test_elastoplastic_lc_mpg_007_impact_parity_yielding_and_hertzian_contact(self) -> None:
        imp = self.result["elastoplasticDropLatchImpact"]
        self.assertLess(imp["modelBasis"]["zeroDampParityError_pct"], 0.2)
        by_id = {c["caseId"]: c for c in imp["cases"]}

        self.assertFalse(by_id["NOMINAL_2PAWL_15MM"]["yieldedPlastically"])
        self.assertEqual(by_id["NOMINAL_2PAWL_15MM"]["permanentPlasticSet_mm"], 0.0)
        self.assertFalse(by_id["WC_TOLERANCE_2PAWL_19P7MM"]["yieldedPlastically"])
        self.assertTrue(by_id["JAMMED_1PAWL_15MM"]["yieldedPlastically"])
        self.assertGreater(by_id["JAMMED_1PAWL_15MM"]["permanentPlasticSet_mm"], 0.1)
        self.assertTrue(by_id["SEVERE_DEGRADED_1PAWL_50MM"]["yieldedPlastically"])
        self.assertGreater(by_id["SEVERE_DEGRADED_1PAWL_50MM"]["permanentPlasticSet_mm"], 5.0)
        self.assertGreater(by_id["SEVERE_DEGRADED_2PAWL_50MM"]["reboundHeight_mm"], 20.0)
        for c in imp["cases"]:
            self.assertGreater(c["hertzianPinContactPressure_MPa"], 150.0)
            self.assertTrue(c["mandatoryPostArrestNdtAndReplacement"])

    def test_determinism_strict_schema_csp_svg_and_fail_closed_inputs(self) -> None:
        txt_a = mpg_dynamics_fatigue_result_json(self.result)
        txt_b = mpg_dynamics_fatigue_result_json(calculate_mpg_dynamics_fatigue(self.mech, self.dining, self.tower))
        self.assertEqual(txt_a, txt_b)
        self.assertTrue(txt_a.isascii())

        schema = json.loads((ROOT / "schemas/mpg-dynamics-fatigue-result.schema.json").read_text(encoding="utf-8"))
        _assert_no_open_schema_objects(schema, "mpg-dynamics-fatigue-result.schema.json")
        _validate_against_local_schema(json.loads(txt_a), schema, schema.get("$defs", {}), "mpg-dynamics-fatigue")

        svg = render_mpg_dynamics_fatigue_drawing(self.result, standalone=True)
        self.assertTrue(svg.isascii())
        root_el = ET.fromstring(svg)
        for elem in root_el.iter():
            local_tag = elem.tag.split("}")[-1]
            self.assertIn(local_tag, EXPLORER_SVG_WHITELIST)
            self.assertNotIn("style", elem.attrib)
            self.assertNotIn("class", elem.attrib)
            self.assertNotIn("fill-opacity", elem.attrib)
        parsed = _parse_mpg_svg_elements(render_mpg_dynamics_fatigue_drawing(self.result, standalone=False))
        self.assertGreater(len(parsed), 80)

        with tempfile.TemporaryDirectory() as tmpdir:
            res, jpath, spath = export_mpg_dynamics_fatigue(self.mech, self.dining, self.tower, Path(tmpdir) / "out")
            self.assertEqual(res["analysisId"], "AN-MPG-011A")
            self.assertEqual(jpath.read_text(encoding="ascii"), txt_a)
            self.assertEqual(spath.read_text(encoding="ascii"), svg)

        with self.assertRaises(ConfigError):
            symmetric_jacobi_eigh([])
        with self.assertRaises(ConfigError):
            asce7_elastic_sa_g(-0.1)
        with self.assertRaises(ConfigError):
            evaluate_aisc_fatigue_detail("X", "bad", "Z", 10.0, 100)
        with self.assertRaises(ConfigError):
            simulate_elastoplastic_drop_impact(
                mass_kg=0.0,
                drop_height_m=0.015,
                stop_stiffness_n_m=1e7,
                yield_force_total_n=1e5,
                eccentric_factor=1.15,
                active_pawls=2,
            )


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Deterministic tests for OCE-MPG-01 3D erection tolerance, climate envelope & service props (AN-MPG-010A)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_erection_climate import (
    MPG_ERECTION_CLIMATE_DRAWING_FILE,
    calculate_mpg_erection_climate,
    export_mpg_erection_climate,
    fit_astm_d341_walther,
    mpg_erection_climate_result_json,
    render_mpg_erection_climate_drawing,
    simulate_pawl_engagement_rk4,
    walther_kinematic_viscosity_cst,
    walther_temperature_for_viscosity_c,
)
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input
from open_construction_equipment.validation import _assert_no_open_schema_objects, _validate_against_local_schema

ROOT = Path(__file__).resolve().parents[1]
EXPLORER_SVG_WHITELIST = frozenset({"svg", "rect", "line", "polyline", "polygon", "circle", "text"})


class MpgErectionClimateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech = load_mpg_mechanics_input(ROOT / MPG_INPUT_REL)
        cls.result = calculate_mpg_erection_climate(cls.mech)

    def test_epistemic_and_release_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["analysisId"], "AN-MPG-010A")
        self.assertEqual(r["schema"], "open-construction-equipment/mpg-erection-climate-result/1")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertEqual(r["erectionAndClimateDesignStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_ERECTION_CLIMATE_DRAWING_FILE])

    def test_3d_erection_tolerance_stack_proves_aisc303_binds_and_shimmed_rail_clears(self) -> None:
        tol = self.result["erectionToleranceStackUp"]
        unadj, shimmed = tol["guideRailClearanceCases"]
        self.assertEqual(unadj["caseId"], "UNADJUSTED_AISC_303_ERECTION")
        self.assertTrue(unadj["bindsUnderWorstCase"])
        self.assertTrue(unadj["bindsUnderRss"])
        self.assertFalse(unadj["maintainsPositiveRunningClearance"])
        self.assertLess(unadj["minWorstCaseClearance_mm"], -8.0)
        self.assertLess(unadj["minRssClearance_mm"], -2.0)

        self.assertEqual(shimmed["caseId"], "FIELD_SHIMMED_SLOTTED_RAIL")
        self.assertFalse(shimmed["bindsUnderWorstCase"])
        self.assertFalse(shimmed["bindsUnderRss"])
        self.assertTrue(shimmed["maintainsPositiveRunningClearance"])
        self.assertGreaterEqual(shimmed["minWorstCaseClearance_mm"], 2.0)
        self.assertGreaterEqual(shimmed["requiredSlotAdjustment_mm"], 14.0)

        lt = tol["dropLatchToleranceStack"]
        self.assertTrue(lt["meetsMinOverlapScreen"])
        self.assertGreaterEqual(lt["worstCaseMinOverlap_mm"], 70.0)
        self.assertGreater(lt["worstCaseMaxAirGap_mm"], lt["nominalAirGap_mm"])
        self.assertGreater(lt["worstCaseEccentricArrestLoad_N"], lt["nominalEccentricArrestLoad_N"])
        self.assertTrue(lt["maintainsSafetyRatioAbove1p5AtWorstCaseGap"])
        self.assertGreater(lt["worstCasePawlShearSafetyRatio"], 3.0)
        self.assertGreater(lt["worstCasePinShearSafetyRatio"], 4.0)

    def test_astm_d341_walther_calibration_cavitation_heater_and_summer_ceiling(self) -> None:
        a46, b46 = fit_astm_d341_walther(46.0, 6.8)
        self.assertAlmostEqual(walther_kinematic_viscosity_cst(40.0, a46, b46), 46.0, places=6)
        self.assertAlmostEqual(walther_kinematic_viscosity_cst(100.0, a46, b46), 6.8, places=6)
        t860 = walther_temperature_for_viscosity_c(860.0, a46, b46)
        self.assertAlmostEqual(walther_kinematic_viscosity_cst(t860, a46, b46), 860.0, places=4)

        clim = self.result["allSeasonClimateEnvelope"]
        vg46, hvlp32 = clim["hydraulicColdStartAndViscosity"]["fluids"]
        self.assertFalse(vg46["safeAtMinus10C"])
        self.assertFalse(vg46["safeAtMinus20C"])
        self.assertTrue(hvlp32["safeAtMinus10C"])
        self.assertFalse(hvlp32["safeAtMinus20C"])
        self.assertTrue(vg46["meetsHotFilmAt65C"])
        self.assertTrue(hvlp32["meetsHotFilmAt65C"])
        self.assertLess(hvlp32["coldStart860cStFloor_C"], vg46["coldStart860cStFloor_C"] - 10.0)

        htr = clim["immersionTankHeaterSizing"]
        self.assertEqual(len(htr["heaterOptions"]), 3)
        for opt in htr["heaterOptions"]:
            self.assertTrue(opt["reachesTargetTemp"])
            self.assertLess(opt["rk4ClosedFormMaxTempError_K"], 1e-4)
            self.assertAlmostEqual(opt["closedFormWarmupTime_min"], opt["rk4WarmupTime_min"], places=1)
        # Higher power heater must warm faster
        self.assertLess(htr["heaterOptions"][2]["rk4WarmupTime_min"], htr["heaterOptions"][0]["rk4WarmupTime_min"])

        summer = clim["summerAmbientThermalCeiling"]
        duty_20 = next(d for d in summer["dutySweep"] if d["cyclesPerHour"] == 20)
        self.assertLess(duty_20["steadyTempAt25C_C"], 65.0)
        self.assertTrue(duty_20["tripsInhibitAt45C"])
        self.assertGreater(duty_20["requiredCoolerUaFor60CAt45C_W_K"], summer["reservoirUa_W_K"])

    def test_cold_grease_drop_latch_pawl_ode_parity_and_stiction_boundary(self) -> None:
        po = self.result["allSeasonClimateEnvelope"]["coldGreaseDropLatchPawlOde"]
        self.assertLess(po["zeroDragParityError_ms"], 0.05)
        self.assertAlmostEqual(po["rk4ZeroDragFullLock_ms"], po["analyticZeroDragFullLock_ms"], places=2)

        by_id = {c["caseId"]: c for c in po["lubricantCases"]}
        self.assertTrue(by_id["DRY_PTFE_OR_PAO_MINUS20C"]["locksBeforeGravityDrop"])
        self.assertTrue(by_id["NLGI2_MINERAL_PLUS25C"]["locksBeforeGravityDrop"])
        self.assertTrue(by_id["NLGI2_MINERAL_0C"]["locksBeforeGravityDrop"])
        self.assertFalse(by_id["NLGI2_MINERAL_MINUS10C"]["locksBeforeGravityDrop"])
        self.assertFalse(by_id["NLGI2_MINERAL_MINUS20C"]["locksBeforeGravityDrop"])

        # Verify bisected critical Coulomb stiction threshold crosses the exact free-drop time
        fc_crit = po["criticalCoulombStictionAtNominalDamping_N"]
        t_drop = po["gravityFreeDropTime_ms"]
        _, lock_below = simulate_pawl_engagement_rk4(8.0, fc_crit - 2.0)
        _, lock_above = simulate_pawl_engagement_rk4(8.0, fc_crit + 2.0)
        self.assertIsNotNone(lock_below)
        self.assertLess(lock_below, t_drop)
        self.assertTrue(lock_above is None or lock_above > t_drop)

        # Extreme stiction above spring start force stalls immediately
        self.assertEqual(simulate_pawl_engagement_rk4(0.0, 9999.0), (None, None))

    def test_service_props_asme_b30_9_rigging_and_freestanding_erection_wind(self) -> None:
        pr = self.result["servicePropsAndErectionRigging"]["ratedMechanicalServiceProps"]
        self.assertEqual(len(pr["loadCases"]), 3)
        for lc in pr["loadCases"]:
            self.assertTrue(lc["passesAllPropChecks"])
            self.assertLess(lc["aiscH1InteractionRatio"], 0.5)
            self.assertLess(lc["pinDoubleShearDcr"], 0.5)
            self.assertLess(lc["tubePinholeBearingDcr"], 0.5)
            self.assertLess(lc["floorBearingPressure_MPa"], 2.0)

        rig = self.result["servicePropsAndErectionRigging"]["erectionCraneRigging"]
        self.assertEqual(rig["rigidFourLegEffectiveLegs"], 2)
        pallet_pick = next(p for p in rig["componentLiftSchedule"] if p["pickId"] == "STEEL_PALLET_DECK")
        self.assertEqual(pallet_pick["slingLegCountTotal"], 4)
        self.assertEqual(pallet_pick["effectiveLoadBearingLegs"], 2)
        self.assertGreater(pallet_pick["slingTensionAt30Deg_kN"], 1.7 * pallet_pick["slingTensionAt60Deg_kN"])

        wind = rig["freestandingColumnErectionWind"]["columnCases"]
        self.assertEqual(len(wind), 2)
        for w in wind:
            self.assertTrue(w["unboltedTipsOverIn20mpsGust"])
            self.assertTrue(w["requiresTemporaryErectionGuys"])
            self.assertGreater(w["baseOverturningMoment_kNm"], w["unboltedSelfWeightTipOverMoment_kNm"])

    def test_determinism_strict_schema_csp_svg_and_fail_closed_inputs(self) -> None:
        txt_a = mpg_erection_climate_result_json(self.result)
        txt_b = mpg_erection_climate_result_json(calculate_mpg_erection_climate(self.mech))
        self.assertEqual(txt_a, txt_b)
        self.assertTrue(txt_a.isascii())

        schema = json.loads((ROOT / "schemas/mpg-erection-climate-result.schema.json").read_text(encoding="utf-8"))
        _assert_no_open_schema_objects(schema, "mpg-erection-climate-result.schema.json")
        _validate_against_local_schema(json.loads(txt_a), schema, schema.get("$defs", {}), "mpg-erection-climate")

        svg = render_mpg_erection_climate_drawing(self.result, standalone=True)
        self.assertTrue(svg.isascii())
        root_el = ET.fromstring(svg)
        for elem in root_el.iter():
            local_tag = elem.tag.split("}")[-1]
            self.assertIn(local_tag, EXPLORER_SVG_WHITELIST)
            self.assertNotIn("style", elem.attrib)
            self.assertNotIn("class", elem.attrib)
            self.assertNotIn("fill-opacity", elem.attrib)
        parsed = _parse_mpg_svg_elements(render_mpg_erection_climate_drawing(self.result, standalone=False))
        self.assertGreater(len(parsed), 80)

        with tempfile.TemporaryDirectory() as tmpdir:
            res, jpath, spath = export_mpg_erection_climate(self.mech, Path(tmpdir) / "out")
            self.assertEqual(res["analysisId"], "AN-MPG-010A")
            self.assertEqual(jpath.read_text(encoding="ascii"), txt_a)
            self.assertEqual(spath.read_text(encoding="ascii"), svg)

        with self.assertRaises(ConfigError):
            fit_astm_d341_walther(10.0, 20.0)
        with self.assertRaises(ConfigError):
            walther_kinematic_viscosity_cst(-90.0, 9.0, 3.5)
        with self.assertRaises(ConfigError):
            simulate_pawl_engagement_rk4(-1.0, 0.0)


if __name__ == "__main__":
    unittest.main()

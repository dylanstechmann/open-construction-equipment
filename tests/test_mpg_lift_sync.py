# SPDX-License-Identifier: Apache-2.0
"""Deterministic tests for OCE-MPG-01 dual-cylinder lift sync, guide-shoe binding, pallet grillage & wheel-chock screen (AN-MPG-007A)."""

from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.mpg_lift_sync import (
    CLEAR_GUIDE_SPAN_M,
    MPG_LIFT_SYNC_DRAWING_FILE,
    RECOMMENDED_SHOE_SPACING_M,
    calculate_mpg_lift_sync,
    evaluate_guide_binding_index,
    export_mpg_lift_sync,
    integrate_dual_cylinder_skew_rk4,
    iso46_kinematic_viscosity_cst,
    mpg_lift_sync_result_json,
    render_mpg_lift_sync_drawing,
    solve_simply_supported_beam,
    wheel_chock_climb_g,
)
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input

ROOT = Path(__file__).resolve().parents[1]
EXPLORER_SVG_WHITELIST = frozenset({
    "svg", "rect", "line", "polyline", "polygon", "circle", "text",
})


class MpgLiftSyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech = load_mpg_mechanics_input(ROOT / MPG_INPUT_REL)
        cls.result = calculate_mpg_lift_sync(cls.mech)

    def test_symmetric_grillage_matches_an_mpg_001a_exact_beam_formula(self) -> None:
        pg = self.result["palletGrillageScreen"]
        xchk = pg["anMpg001aSymmetricCrossCheck"]
        self.assertTrue(xchk["exactAnalyticalAgreement"])
        self.assertLess(xchk["momentRelativeError"], 1e-12)
        self.assertLess(xchk["deflectionRelativeError"], 1e-12)
        self.assertTrue(pg["summary"]["allEquilibriumResidualsVerified"])
        self.assertLess(pg["summary"]["maxForceEquilibriumResidual_N"], 1e-9)
        self.assertLess(pg["summary"]["maxMomentEquilibriumResidual_Nm"], 1e-9)

        # Direct single-load & uniform-load closed-form checks on solve_simply_supported_beam
        span = 4.0
        ei = 2.0e11 * 1.0e-5
        p_mid = 10000.0
        sol_p = solve_simply_supported_beam(span, ei, ((2.0, p_mid),), 0.0)
        self.assertAlmostEqual(sol_p["maxMoment_Nm"], p_mid * span / 4.0, places=9)
        self.assertAlmostEqual(sol_p["maxDeflection_m"], p_mid * (span ** 3) / (48.0 * ei), places=12)

        w_udl = 2500.0
        sol_w = solve_simply_supported_beam(span, ei, (), w_udl)
        self.assertAlmostEqual(sol_w["maxMoment_Nm"], w_udl * (span ** 2) / 8.0, places=9)
        self.assertAlmostEqual(sol_w["maxDeflection_m"], 5.0 * w_udl * (span ** 4) / (384.0 * ei), places=12)

    def test_eccentric_mispark_exceeds_scalar_1_15_and_conserves_total_load(self) -> None:
        pg = self.result["palletGrillageScreen"]
        self.assertTrue(pg["summary"]["anyCaseExceedsScalar115"])
        self.assertEqual(pg["summary"]["governingSideEccentricityCase"], "EXTREME_CURB_HUG_MISPARK")
        ext = pg["cases"]["EXTREME_CURB_HUG_MISPARK"]
        self.assertTrue(ext["exceedsAnMpg001aScalar115"])
        self.assertGreater(ext["effectiveSideEccentricityFactor"], 1.15)
        self.assertLess(ext["effectiveSideEccentricityFactor"], 1.25)

        sym = pg["cases"]["BASELINE_SYMMETRIC"]
        self.assertAlmostEqual(sym["effectiveSideEccentricityFactor"], 1.0, places=4)
        self.assertAlmostEqual(sym["heavySideLoadShare_pct"], 50.0, places=3)

        expected_total_static = (self.mech.max_vehicle_mass_kg + self.mech.pallet_steel_mass_kg) * 9.80665
        for c in pg["cases"].values():
            self.assertAlmostEqual(
                c["leftSideTotalStaticLoad_N"] + c["rightSideTotalStaticLoad_N"],
                expected_total_static,
                places=1,
            )

    def test_guide_shoe_drawer_jam_exact_boundary(self) -> None:
        mu = 0.25
        span = 2.40
        h_crit = mu * span  # 0.60 m exact critical self-locking height
        below = evaluate_guide_binding_index(mu, span, h_crit - 1e-4)
        above = evaluate_guide_binding_index(mu, span, h_crit + 1e-4)
        self.assertTrue(below["selfLocksInSingleSideJam"])
        self.assertGreater(below["bindingIndex"], 1.0)
        self.assertFalse(above["selfLocksInSingleSideJam"])
        self.assertLess(above["bindingIndex"], 1.0)

        gb = self.result["dualCylinderSyncAndBinding"]["guideShoeBindingScreen"]
        self.assertTrue(gb["recommendedHeightNonLockingUnderSeizedRoller"])
        self.assertLess(gb["recommendedHeightSeizedRollerBindingIndex"], 1.0)
        self.assertTrue(gb["short300mmCarriageSeizedRollerSelfLocks"])
        self.assertAlmostEqual(gb["criticalMinHeightByRegime_m"]["seizedRollerDrySteel"], 0.30 * CLEAR_GUIDE_SPAN_M, places=4)

    def test_rk4_hydraulic_skew_ode_convergence_and_viscosity_sensitivity(self) -> None:
        self.assertAlmostEqual(iso46_kinematic_viscosity_cst(40.0), 46.0, places=6)
        self.assertGreater(iso46_kinematic_viscosity_cst(20.0), iso46_kinematic_viscosity_cst(65.0))

        c_ev = self.result["palletGrillageScreen"]["cases"]["REAR_HEAVY_EV_OFFSET"]
        cyl_stroke = self.mech.lift_stroke_m / float(self.mech.reeving_ratio)
        common = dict(
            heavy_static_load_n=float(c_ev["heavySideStaticLoad_N"]),
            light_static_load_n=float(c_ev["lightSideStaticLoad_N"]),
            cyl_bore_m=self.mech.cyl_bore_m,
            cyl_stroke_m=cyl_stroke,
            reeving_ratio=self.mech.reeving_ratio,
            sheave_eff=self.mech.reeving_sheave_eff,
            lift_velocity_mps=self.mech.lift_velocity_mps,
            divider_error_pct=2.0,
            oil_temp_c=65.0,
            guide_mu=0.03,
            primary_relief_pa=5.97e6,
        )
        coarse = integrate_dual_cylinder_skew_rk4(**common, dt_s=0.05)
        fine = integrate_dual_cylinder_skew_rk4(**common, dt_s=0.025)
        self.assertLess(
            abs(coarse["unprotectedEndOfStrokeSkew_mm"] - fine["unprotectedEndOfStrokeSkew_mm"]),
            0.05,
        )

        # Hot 65 C oil produces strictly greater skew than cold 20 C oil under identical eccentric load
        cold = integrate_dual_cylinder_skew_rk4(**{**common, "oil_temp_c": 20.0}, dt_s=0.05)
        self.assertGreater(coarse["unprotectedEndOfStrokeSkew_mm"], cold["unprotectedEndOfStrokeSkew_mm"])

        # Worn 5% divider triggers skew proximity trip well before end of stroke and opens relief if unprotected
        worn = self.result["dualCylinderSyncAndBinding"]["syncScenarios"]["EXTREME_MISPARK_WORN_DIVIDER_5PCT"]
        self.assertTrue(worn["triggersSkewProximityTrip"])
        self.assertIsNotNone(worn["skewTripTime_s"])
        self.assertLess(worn["skewTripTime_s"], 10.0)
        self.assertTrue(worn["reliefValveActivatedIfUnprotected"])

        # Hose-burst transient maintains >= 40 mm positive overlap on 80 mm pawl nose
        hb = self.result["dualCylinderSyncAndBinding"]["hoseBurstTransientScreen"]
        self.assertTrue(hb["maintainsPositivePawlEngagement"])
        self.assertGreater(hb["remainingPawlOverlapMargin_mm"], 60.0)

    def test_wheel_chock_rollover_exact_limits_and_crash_threshold(self) -> None:
        # Small chock limit -> climb g approaches 0; downhill tilt and larger tire strictly reduce climb g
        _, d_tiny = wheel_chock_climb_g(0.001, 0.34, 0.0)
        self.assertLess(d_tiny, 0.1)
        h_flat, d_flat = wheel_chock_climb_g(0.09, 0.34, 0.0)
        h_tilt, d_tilt = wheel_chock_climb_g(0.09, 0.34, math.radians(2.0))
        self.assertAlmostEqual(h_flat, d_flat, places=9)
        self.assertLess(h_tilt, h_flat)
        self.assertLess(d_tilt, d_flat)
        _, d_suv = wheel_chock_climb_g(0.09, 0.38, 0.0)
        self.assertLess(d_suv, d_flat)

        wc = self.result["wheelChockRetentionScreen"]
        self.assertTrue(wc["summary"]["lowProfile50mmFailsSuvRunawayCrash"])
        self.assertTrue(wc["summary"]["cadMatched90mmRetainsAllTiresUnderCrash"])
        self.assertGreater(wc["summary"]["cadMatched90mmSuvCrashSafetyRatio"], 1.3)
        self.assertTrue(wc["boltedChockAnchorScreen"]["meetsMinShearScreen"])

    def test_drawing_svg_pure_ascii_valid_xml_and_explorer_whitelist(self) -> None:
        svg_standalone = render_mpg_lift_sync_drawing(self.result, standalone=True)
        svg_inline = render_mpg_lift_sync_drawing(self.result, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_inline.isascii())
        self.assertIn("CONCEPT ONLY - SIMULATED_UNREVIEWED", svg_standalone)
        self.assertFalse(svg_inline.lstrip().startswith("<?xml"))
        root = ET.fromstring(svg_standalone)
        tags = {elem.tag.split("}", 1)[-1] for elem in root.iter()}
        self.assertTrue(tags.issubset(EXPLORER_SVG_WHITELIST), f"non-whitelisted SVG tags: {tags - EXPLORER_SVG_WHITELIST}")
        parsed_elems = _parse_mpg_svg_elements(svg_inline)
        self.assertGreater(len(parsed_elems), 40)

    def test_export_atomic_and_rejects_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_a = tmp / "run-a"
            out_b = tmp / "run-b"
            res_a, jp_a, sp_a = export_mpg_lift_sync(self.mech, out_a)
            res_b, jp_b, sp_b = export_mpg_lift_sync(self.mech, out_b)
            self.assertEqual(jp_a.read_bytes(), jp_b.read_bytes())
            self.assertEqual(sp_a.read_bytes(), sp_b.read_bytes())
            self.assertEqual(jp_a.read_text(encoding="ascii"), mpg_lift_sync_result_json(res_a))
            self.assertEqual(sp_a.name, MPG_LIFT_SYNC_DRAWING_FILE)
            self.assertEqual(res_a["status"], "SIMULATED_UNREVIEWED")
            self.assertEqual(res_a["hydraulicSyncDesignStatus"], "TBD")
            self.assertEqual(res_a["palletStructuralStatus"], "TBD")
            self.assertEqual(res_a, res_b)

            # Reject symlinked output directory
            real_dir = tmp / "real"
            real_dir.mkdir()
            sym_dir = tmp / "sym-out"
            sym_dir.symlink_to(real_dir, target_is_directory=True)
            with self.assertRaises(OSError):
                export_mpg_lift_sync(self.mech, sym_dir)

            # Reject symlinked target file
            sym_file_dir = tmp / "sym-file-dir"
            sym_file_dir.mkdir()
            dummy = tmp / "dummy.json"
            dummy.write_text("{}", encoding="ascii")
            (sym_file_dir / "result.json").symlink_to(dummy)
            with self.assertRaises(OSError):
                export_mpg_lift_sync(self.mech, sym_file_dir)

    def test_optional_jsonschema_validates_result(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema package is not installed")
        schema = json.loads((ROOT / "schemas/mpg-lift-sync-result.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(instance=self.result, schema=schema)


if __name__ == "__main__":
    unittest.main()

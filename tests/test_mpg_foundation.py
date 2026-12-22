# SPDX-License-Identifier: Apache-2.0
"""Deterministic tests for OCE-MPG-01 ACI 318 slab punching shear, Ch. 17 anchor breakout cones & AISC DG1 baseplate screen (AN-MPG-009A)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_foundation import (
    MPG_FOUNDATION_DRAWING_FILE,
    calculate_mpg_foundation,
    evaluate_aci318_anchor_group,
    evaluate_two_way_punching_shear,
    export_mpg_foundation,
    mpg_foundation_result_json,
    render_mpg_foundation_drawing,
    solve_baseplate_equilibrium,
)
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input
from open_construction_equipment.mpg_sim import MPG_SIM_DINING_RUSH_REL, MPG_SIM_TOWER_4L2B_REL, load_mpg_sim_input

ROOT = Path(__file__).resolve().parents[1]
EXPLORER_SVG_WHITELIST = frozenset({
    "svg", "rect", "line", "polyline", "polygon", "circle", "text",
})


class MpgFoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech = load_mpg_mechanics_input(ROOT / MPG_INPUT_REL)
        cls.dining = load_mpg_sim_input(ROOT / MPG_SIM_DINING_RUSH_REL)
        cls.tower = load_mpg_sim_input(ROOT / MPG_SIM_TOWER_4L2B_REL)
        cls.result = calculate_mpg_foundation(cls.mech, cls.dining, cls.tower)

    def test_baseplate_equilibrium_all_three_regimes_exact_closure(self) -> None:
        fs = self.result["foundationSummary"]
        self.assertTrue(fs["allBaseplateEquilibriumResidualsVerified"])
        self.assertLess(fs["maxBaseplateForceResidual_N"], 1e-9)
        self.assertLess(fs["maxBaseplateMomentResidual_Nm"], 1e-9)
        self.assertTrue(fs["allCasesPass25mmBaseplateThickness"])

        lc = self.result["loadCases"]
        self.assertEqual(lc["twoLevelBraced"]["baseplateEquilibrium"]["regime"], "SMALL_MOMENT_FULL_BEARING")
        self.assertEqual(lc["twoLevelBraced"]["baseplateEquilibrium"]["tensionSideAnchorPairForce_N"], 0.0)
        self.assertEqual(lc["fourLevelTowerUnbracedSway"]["baseplateEquilibrium"]["regime"], "LARGE_MOMENT_ANCHOR_TENSION_UPLIFT")
        self.assertGreater(lc["fourLevelTowerUnbracedSway"]["baseplateEquilibrium"]["tensionSideAnchorPairForce_N"], 100000.0)

        # Direct test of pure-uplift all-4-anchors-in-tension regime (Case C)
        pure_up = solve_baseplate_equilibrium(
            compression_n=-20000.0,
            shear_n=4000.0,
            moment_nm=500.0,
            plate_width_m=0.30,
            plate_thick_m=0.025,
            column_width_m=0.22,
            anchor_spacing_m=0.22,
            bearing_cap_pa=12.0e6,
        )
        self.assertEqual(pure_up["regime"], "PURE_UPLIFT_ALL_ANCHORS_TENSION")
        self.assertEqual(pure_up["tensionActiveBoltCount"], 4)
        self.assertAlmostEqual(pure_up["totalAnchorGroupTension_N"], 20000.0, places=2)
        self.assertLess(pure_up["forceEquilibriumResidual_N"], 1e-9)
        self.assertLess(pure_up["momentEquilibriumResidual_Nm"], 1e-9)

    def test_aci318_punching_shear_monotonicity_size_effect_and_edge_reduction(self) -> None:
        # Thicker slab increases pure axial punching capacity; edge perimeter < interior perimeter
        p100_i = evaluate_two_way_punching_shear(compression_n=60000.0, moment_nm=1500.0, plate_width_mm=300.0, slab_thick_mm=100.0, location="interior")
        p200_i = evaluate_two_way_punching_shear(compression_n=60000.0, moment_nm=1500.0, plate_width_mm=300.0, slab_thick_mm=200.0, location="interior")
        p200_e = evaluate_two_way_punching_shear(compression_n=60000.0, moment_nm=1500.0, plate_width_mm=300.0, slab_thick_mm=200.0, location="edge")
        self.assertGreater(p200_i["pureAxialPunchingCapacity_N"], p100_i["pureAxialPunchingCapacity_N"])
        self.assertLess(p200_e["criticalPerimeterB0_mm"], p200_i["criticalPerimeterB0_mm"])
        self.assertLess(p200_e["pureAxialPunchingCapacity_N"], p200_i["pureAxialPunchingCapacity_N"])

        # ACI 318-19 size effect lambda_s < 1.0 when effective depth d > 250 mm (e.g. 400 mm mat -> d = 355 mm)
        p_thick = evaluate_two_way_punching_shear(compression_n=60000.0, moment_nm=1500.0, plate_width_mm=300.0, slab_thick_mm=400.0, location="interior")
        self.assertLess(p_thick["sizeEffectFactorLambdaS"], 1.0)

        # Thin 100 mm residential slab fails punching on 4L unbraced interior & 4L braced edge
        p4_unb_100 = next(
            r for r in self.result["loadCases"]["fourLevelTowerUnbracedSway"]["punchingShearMatrix"]
            if r["slabThickness_mm"] == 100.0 and r["location"] == "interior"
        )
        self.assertFalse(p4_unb_100["meetsPunchingShearScreen"])

    def test_aci318_anchor_cone_overlap_and_braced_vs_unbraced_verdicts(self) -> None:
        fs = self.result["foundationSummary"]
        self.assertTrue(fs["concreteBreakoutAlwaysGovernsOverM24Steel"])
        self.assertLess(fs["interior200mmConeOverlapEfficiency2Bolt"], 1.0)
        self.assertAlmostEqual(fs["interior200mmConeOverlapEfficiency2Bolt"], (220.0 + 450.0) / 900.0, places=4)
        self.assertTrue(fs["braced2LAnd4LPassOn200mmInteriorSlab"])
        self.assertTrue(fs["unbraced4LFails200mmAnd250mmAnchorBreakout"])
        self.assertGreater(fs["unbraced4LInterior200mmAnchorIr"], 2.0)

        # Edge anchor has strictly lower concrete tension & shear capacity than interior anchor
        a_int = evaluate_aci318_anchor_group(tension_pair_n=40000.0, total_tension_n=40000.0, tension_active_bolts=2, shear_total_n=12000.0, slab_thick_mm=200.0, location="interior")
        a_edg = evaluate_aci318_anchor_group(tension_pair_n=40000.0, total_tension_n=40000.0, tension_active_bolts=2, shear_total_n=12000.0, slab_thick_mm=200.0, location="edge")
        self.assertLess(a_edg["concreteBreakoutCapacityPhiNcbg_N"], a_int["concreteBreakoutCapacityPhiNcbg_N"])
        self.assertLess(a_edg["governingShearCapacityPhiVn_N"], a_int["governingShearCapacityPhiVn_N"])
        self.assertGreater(a_edg["aci318Interaction17_8"], a_int["aci318Interaction17_8"])

    def test_drawing_svg_pure_ascii_valid_xml_and_explorer_whitelist(self) -> None:
        svg_standalone = render_mpg_foundation_drawing(self.result, standalone=True)
        svg_inline = render_mpg_foundation_drawing(self.result, standalone=False)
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
            res_a, jp_a, sp_a = export_mpg_foundation(self.mech, self.dining, self.tower, out_a)
            res_b, jp_b, sp_b = export_mpg_foundation(self.mech, self.dining, self.tower, out_b)
            self.assertEqual(jp_a.read_bytes(), jp_b.read_bytes())
            self.assertEqual(sp_a.read_bytes(), sp_b.read_bytes())
            self.assertEqual(jp_a.read_text(encoding="ascii"), mpg_foundation_result_json(res_a))
            self.assertEqual(sp_a.name, MPG_FOUNDATION_DRAWING_FILE)
            self.assertEqual(res_a["status"], "SIMULATED_UNREVIEWED")
            self.assertEqual(res_a["foundationDesignStatus"], "TBD")
            self.assertEqual(res_a, res_b)

            # Reject symlinked output directory
            real_dir = tmp / "real"
            real_dir.mkdir()
            sym_dir = tmp / "sym-out"
            sym_dir.symlink_to(real_dir, target_is_directory=True)
            with self.assertRaises(OSError):
                export_mpg_foundation(self.mech, self.dining, self.tower, sym_dir)

            # Reject symlinked target file
            sym_file_dir = tmp / "sym-file-dir"
            sym_file_dir.mkdir()
            dummy = tmp / "dummy.json"
            dummy.write_text("{}", encoding="ascii")
            (sym_file_dir / "result.json").symlink_to(dummy)
            with self.assertRaises(OSError):
                export_mpg_foundation(self.mech, self.dining, self.tower, sym_file_dir)

    def test_optional_jsonschema_validates_result(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema package is not installed")
        schema = json.loads((ROOT / "schemas/mpg-foundation-result.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(instance=self.result, schema=schema)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Unit tests for AN-MPG-006A 2D portal frame stiffness solver & degraded single-bay recovery."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.mpg_frame import (
    FAULT_MODES,
    MPG_FRAME_ANALYSIS_ID,
    MPG_FRAME_DRAWING_FILE,
    MPG_FRAME_SCHEMA,
    FrameElement,
    FrameLoad,
    FrameNode,
    FrameSupport,
    aisc_h1_interaction,
    analyze_degraded_single_bay_recovery,
    calculate_mpg_frame,
    export_mpg_frame,
    mpg_frame_result_json,
    render_mpg_frame_drawing,
    solve_2d_frame,
)
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input
from open_construction_equipment.mpg_sim import (
    MPG_SIM_DINING_RUSH_REL,
    MPG_SIM_TOWER_4L2B_REL,
    load_mpg_sim_input,
)
from open_construction_equipment.validation import repository_root

REPO_ROOT = repository_root()
EXPLORER_ALLOWED_SVG_TAGS = {"svg", "title", "rect", "line", "polyline", "polygon", "circle", "text"}


class MpgFrameSolverTests(unittest.TestCase):
    def test_cantilever_beam_matches_exact_euler_bernoulli_deflection_and_reactions(self):
        # Horizontal cantilever of length L=4.0 m, tip upward load P=10,000 N
        L = 4.0
        P = 10_000.0
        E = 200e9
        A = 6.5e-3
        I = 3.1e-5
        sol = solve_2d_frame(
            nodes=[FrameNode("N0", 0.0, 0.0), FrameNode("N1", L, 0.0)],
            elements=[FrameElement("E0", "N0", "N1", A, I, E, "frame", "beam")],
            supports=[FrameSupport("N0", True, True, True)],
            loads=[FrameLoad("N1", fx_n=0.0, fz_n=P, my_nm=0.0)],
        )
        expected_w = (P * L**3) / (3.0 * E * I)
        expected_theta = (P * L**2) / (2.0 * E * I)
        ux, uz, ry = sol.displacements["N1"]
        self.assertAlmostEqual(ux, 0.0, places=12)
        self.assertLess(abs(uz - expected_w) / expected_w, 1e-9)
        self.assertLess(abs(ry - expected_theta) / expected_theta, 1e-9)
        # Reactions at fixed root N0: Rz = -P, My = -P*L
        rx0, rz0, rm0 = sol.reactions["N0"]
        self.assertAlmostEqual(rx0, 0.0, places=6)
        self.assertAlmostEqual(rz0, -P, places=6)
        self.assertAlmostEqual(rm0, -P * L, places=6)
        self.assertLess(sol.max_free_dof_residual_n, 1e-9)
        self.assertLess(sol.global_fx_closure_n, 1e-9)
        self.assertLess(sol.global_fz_closure_n, 1e-9)
        self.assertLess(sol.global_my_closure_nm, 1e-9)

    def test_fixed_fixed_portal_lateral_sway_matches_exact_analytical_solution(self):
        # Single-bay fixed-base portal with rigid inextensible girder/columns -> delta = P*H^3 / (24*E*I_col)
        H = 4.4
        span = 2.6
        P = 12_000.0
        E = 200e9
        A_col = 6.479e-3
        I_col = 3.168e-5
        # 1) Exact fixed-fixed columns (rotation-locked top) -> delta = P*H^3 / (24*E*I_col) to < 1e-9
        expected_sway_rigid = (P * H**3) / (24.0 * E * I_col)
        sol_exact_ff = solve_2d_frame(
            nodes=[
                FrameNode("B0", 0.0, 0.0),
                FrameNode("B1", span, 0.0),
                FrameNode("T0", 0.0, H),
                FrameNode("T1", span, H),
            ],
            elements=[
                FrameElement("C0", "B0", "T0", A_col, I_col, E, "frame", "column"),
                FrameElement("C1", "B1", "T1", A_col, I_col, E, "frame", "column"),
                FrameElement("BM", "T0", "T1", A_col, I_col, E, "frame", "beam"),
            ],
            supports=[
                FrameSupport("B0", True, True, True),
                FrameSupport("B1", True, True, True),
                FrameSupport("T0", False, True, True),
                FrameSupport("T1", False, True, True),
            ],
            loads=[FrameLoad("T0", fx_n=P / 2.0), FrameLoad("T1", fx_n=P / 2.0)],
        )
        self.assertLess(
            abs(sol_exact_ff.displacements["T0"][0] - expected_sway_rigid) / expected_sway_rigid,
            1e-9,
        )
        self.assertLess(sol_exact_ff.max_free_dof_residual_n, 1e-9)
        self.assertLess(sol_exact_ff.global_fx_closure_n, 1e-9)
        self.assertLess(sol_exact_ff.global_fz_closure_n, 1e-9)
        self.assertLess(sol_exact_ff.global_my_closure_nm, 1e-8)

        # 2) Exact finite-girder fixed-base symmetric portal (inextensible columns/beam, I_b = I_col):
        # Exact slope-deflection formula: delta = (P*H^3 / (24*E*I_c)) * (4*k_c + 6*k_b) / (k_c + 6*k_b)
        I_beam = I_col
        kc = I_col / H
        kb = I_beam / span
        expected_sway_finite = (P * H**3 / (24.0 * E * I_col)) * ((4.0 * kc + 6.0 * kb) / (kc + 6.0 * kb))
        sol_finite = solve_2d_frame(
            nodes=[
                FrameNode("B0", 0.0, 0.0),
                FrameNode("B1", span, 0.0),
                FrameNode("T0", 0.0, H),
                FrameNode("T1", span, H),
            ],
            elements=[
                FrameElement("C0", "B0", "T0", A_col * 1e2, I_col, E, "frame", "column"),
                FrameElement("C1", "B1", "T1", A_col * 1e2, I_col, E, "frame", "column"),
                FrameElement("BM", "T0", "T1", A_col * 1e2, I_beam, E, "frame", "beam"),
            ],
            supports=[FrameSupport("B0", True, True, True), FrameSupport("B1", True, True, True)],
            loads=[FrameLoad("T0", fx_n=P / 2.0), FrameLoad("T1", fx_n=P / 2.0)],
        )
        self.assertLess(abs(sol_finite.displacements["T0"][0] - expected_sway_finite) / expected_sway_finite, 1e-3)
        self.assertLess(sol_finite.max_free_dof_residual_n, 1e-7)
        self.assertLess(sol_finite.global_fx_closure_n, 1e-7)
        self.assertLess(sol_finite.global_fz_closure_n, 1e-7)
        self.assertLess(sol_finite.global_my_closure_nm, 1e-6)

    def test_aisc_h1_interaction_branches_and_boundary(self):
        # High axial ratio >= 0.2 -> H1-1a: Pr/Pc + (8/9)*Mr/Mc
        ir_a, eq_a = aisc_h1_interaction(500.0, 1000.0, 450.0, 1000.0)
        self.assertEqual(eq_a, "H1-1a")
        self.assertAlmostEqual(ir_a, 0.5 + (8.0 / 9.0) * 0.45, places=9)

        # Low axial ratio < 0.2 -> H1-1b: Pr/(2*Pc) + Mr/Mc
        ir_b, eq_b = aisc_h1_interaction(100.0, 1000.0, 450.0, 1000.0)
        self.assertEqual(eq_b, "H1-1b")
        self.assertAlmostEqual(ir_b, 0.05 + 0.45, places=9)

        # Boundary at Pr/Pc == 0.2 and Mr/Mc == 0.9: both branches equal 1.0, H1-1a governs at >= 0.2
        ir_at, eq_at = aisc_h1_interaction(200.0, 1000.0, 900.0, 1000.0)
        self.assertEqual(eq_at, "H1-1a")
        self.assertAlmostEqual(ir_at, 1.0, places=9)
        ir_below, eq_below = aisc_h1_interaction(199.999999, 1000.0, 900.0, 1000.0)
        self.assertEqual(eq_below, "H1-1b")
        self.assertAlmostEqual(ir_below, 1.0, places=6)

    def test_calculate_mpg_frame_full_portal_and_degraded_recovery_invariants(self):
        mech = load_mpg_mechanics_input(REPO_ROOT / MPG_INPUT_REL)
        dining = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL)
        tower = load_mpg_sim_input(REPO_ROOT / MPG_SIM_TOWER_4L2B_REL)

        res = calculate_mpg_frame(mech, dining, tower)
        self.assertEqual(res["schema"], MPG_FRAME_SCHEMA)
        self.assertEqual(res["analysisId"], MPG_FRAME_ANALYSIS_ID)
        self.assertEqual(res["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(res["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(res["reviewStatus"], "UNREVIEWED")
        self.assertIs(res["physicalValidationPerformed"], False)
        self.assertIs(res["fabricationRelease"], False)
        self.assertIs(res["commercialDistributionInScope"], False)
        self.assertIs(res["externalToolExecutionPerformed"], False)
        self.assertEqual(res["structuralDesignStatus"], "TBD")
        self.assertEqual(res["drawingFiles"], [MPG_FRAME_DRAWING_FILE])

        # Determinism & pure-ASCII check
        text1 = mpg_frame_result_json(res)
        text2 = mpg_frame_result_json(calculate_mpg_frame(mech, dining, tower))
        self.assertEqual(text1, text2)
        self.assertTrue(text1.isascii())

        # All 4 coupled portal cases pass strict nodal residual & global equilibrium checks
        cases = res["portalFrameCases"]
        self.assertEqual(
            set(cases.keys()),
            {"twoLevelUnbracedSway", "twoLevelBraced", "fourLevelTowerUnbracedSway", "fourLevelTowerBraced"},
        )
        for cname, cdata in cases.items():
            eq = cdata["equilibriumCheck"]
            self.assertIs(eq["equilibriumVerified"], True, cname)
            self.assertLess(eq["maxFreeDofResidual_N"], 1e-7, cname)
            self.assertLess(eq["globalFxClosure_N"], 1e-6, cname)
            self.assertLess(eq["globalFzClosure_N"], 1e-6, cname)
            self.assertLess(eq["globalMyClosure_Nm"], 1e-5, cname)
            self.assertIn(cdata["governingAiscEquation"], ("H1-1a", "H1-1b"))
            self.assertGreater(cdata["maxLateralDrift_mm"], 0.0, cname)

        # Bracing strictly reduces lateral drift on both 2L x 3B and 4L x 2B
        self.assertLess(
            cases["twoLevelBraced"]["maxLateralDrift_mm"],
            cases["twoLevelUnbracedSway"]["maxLateralDrift_mm"] * 0.25,
        )
        self.assertLess(
            cases["fourLevelTowerBraced"]["maxLateralDrift_mm"],
            cases["fourLevelTowerUnbracedSway"]["maxLateralDrift_mm"] * 0.15,
        )
        self.assertTrue(cases["twoLevelBraced"]["meetsHOver400DriftScreen"])
        self.assertTrue(cases["fourLevelTowerBraced"]["meetsHOver400DriftScreen"])
        self.assertTrue(cases["twoLevelBraced"]["meetsAiscInteractionScreen"])
        self.assertTrue(cases["fourLevelTowerBraced"]["meetsAiscInteractionScreen"])
        self.assertGreater(res["portalFrameSummary"]["fourLevelTowerDriftReductionFactor"], 8.0)

        # Degraded single-bay recovery checks across both scenarios
        rec = res["degradedSingleBayRecovery"]
        self.assertEqual(tuple(rec["faultModes"]), FAULT_MODES)
        self.assertEqual(rec["recoveryProcedureRef"], "PR-MPG-002")

        sc2 = rec["scenarios"]["diningRush2L3B"]
        self.assertEqual(sc2["totalParkedVehicles"], 5)
        self.assertEqual(sc2["baselineEvacuableVehicles"], 5)
        self.assertEqual(len(sc2["cases"]), 9)
        self.assertIs(sc2["allRecoverySequencesSafetyVerified"], True)

        by_key_2l = {(c["faultBay"], c["faultMode"]): c for c in sc2["cases"]}
        # Center bay (bay 1) SHUTTLE_JAM partitions Bay 2 from open lane Bay 0 -> traps VEH_104 & VEH_105
        center_jam = by_key_2l[(1, "SHUTTLE_JAM")]
        self.assertEqual(center_jam["evacuableCount"], 3)
        self.assertEqual(center_jam["trappedCount"], 2)
        self.assertEqual(center_jam["trappedVehicleIds"], ["VEH_104", "VEH_105"])
        self.assertIs(center_jam["requiresManualRecoveryProcedure"], True)
        # Bay 0 COMBINED_BAY_IMMOBILIZED traps all 3 upper vehicles (worst single-point failure)
        bay0_comb = by_key_2l[(0, "COMBINED_BAY_IMMOBILIZED")]
        self.assertEqual(bay0_comb["evacuableCount"], 2)
        self.assertEqual(bay0_comb["trappedCount"], 3)
        self.assertEqual(sc2["worstCaseFaultBay"], 0)
        self.assertEqual(sc2["worstCaseTrappedVehicles"], 3)

        sc4 = rec["scenarios"]["tower4L2B"]
        self.assertEqual(sc4["totalParkedVehicles"], 7)
        self.assertEqual(sc4["baselineEvacuableVehicles"], 7)
        self.assertEqual(len(sc4["cases"]), 6)
        self.assertIs(sc4["allRecoverySequencesSafetyVerified"], True)
        # Ground shuttle jam on 4L x 2B creates a degree-1 leaf trap at (0,0) -> traps 5 upper vehicles
        by_key_4l = {(c["faultBay"], c["faultMode"]): c for c in sc4["cases"]}
        self.assertEqual(by_key_4l[(0, "SHUTTLE_JAM")]["trappedCount"], 5)
        self.assertEqual(by_key_4l[(1, "SHUTTLE_JAM")]["trappedCount"], 5)

    def test_drawing_svg_pure_ascii_valid_xml_and_explorer_whitelist(self):
        mech = load_mpg_mechanics_input(REPO_ROOT / MPG_INPUT_REL)
        dining = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL)
        tower = load_mpg_sim_input(REPO_ROOT / MPG_SIM_TOWER_4L2B_REL)
        res = calculate_mpg_frame(mech, dining, tower)

        svg_standalone = render_mpg_frame_drawing(res, standalone=True)
        svg_inline = render_mpg_frame_drawing(res, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_inline.isascii())
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg_standalone)
        self.assertNotIn("xmlns=", svg_inline)
        self.assertNotIn("http://", svg_inline)
        self.assertNotIn("https://", svg_inline)

        root = ET.fromstring(svg_inline)
        tags = {elem.tag for elem in root.iter()}
        self.assertTrue(tags.issubset(EXPLORER_ALLOWED_SVG_TAGS), tags - EXPLORER_ALLOWED_SVG_TAGS)

    def test_export_atomic_and_rejects_symlinks(self):
        mech = load_mpg_mechanics_input(REPO_ROOT / MPG_INPUT_REL)
        dining = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL)
        tower = load_mpg_sim_input(REPO_ROOT / MPG_SIM_TOWER_4L2B_REL)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "mpg-frame"
            res, json_path, svg_path = export_mpg_frame(mech, dining, tower, out_dir)
            self.assertEqual(res["analysisId"], MPG_FRAME_ANALYSIS_ID)
            self.assertTrue(json_path.is_file())
            self.assertTrue(svg_path.is_file())
            self.assertEqual(svg_path.name, MPG_FRAME_DRAWING_FILE)
            self.assertEqual(json.loads(json_path.read_text(encoding="ascii")), res)

            # Symlink output directory rejected
            sym_dir = Path(tmpdir) / "sym-out"
            os.symlink(out_dir, sym_dir)
            with self.assertRaises(OSError):
                export_mpg_frame(mech, dining, tower, sym_dir)

            # Symlink target artifact rejected
            bad_dir = Path(tmpdir) / "bad-target"
            bad_dir.mkdir()
            os.symlink(json_path, bad_dir / "result.json")
            with self.assertRaises(OSError):
                export_mpg_frame(mech, dining, tower, bad_dir)

    def test_optional_jsonschema_validates_result(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema package is not installed")
        schema = json.loads((REPO_ROOT / "schemas/mpg-frame-result.schema.json").read_text(encoding="utf-8"))
        mech = load_mpg_mechanics_input(REPO_ROOT / MPG_INPUT_REL)
        dining = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL)
        tower = load_mpg_sim_input(REPO_ROOT / MPG_SIM_TOWER_4L2B_REL)
        res = calculate_mpg_frame(mech, dining, tower)
        jsonschema.Draft202012Validator(schema).validate(res)


if __name__ == "__main__":
    unittest.main()

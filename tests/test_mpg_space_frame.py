# SPDX-License-Identifier: Apache-2.0
"""Unit tests for AN-MPG-013A 3D 6-DOF space-frame, asymmetric torsion & biaxial AISC screen."""

from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_mechanics import load_mpg_mechanics_input
from open_construction_equipment.mpg_space_frame import (
    MPG_SPACE_FRAME_DRAWING_FILE,
    MPG_SPACE_FRAME_SCHEMA,
    SpaceElement,
    SpaceLoad,
    SpaceNode,
    SpaceSupport,
    aisc_h1_biaxial_interaction,
    calculate_mpg_space_frame,
    export_mpg_space_frame,
    mpg_space_frame_result_json,
    render_mpg_space_frame_drawing,
    solve_3d_frame,
)
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
)

ROOT = Path(__file__).resolve().parents[1]
MPG_INPUT = ROOT / "examples/analysis/synthetic-mpg001.json"
SCHEMA_PATH = ROOT / "schemas/mpg-space-frame-result.schema.json"


class MpgSpaceFrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech_in = load_mpg_mechanics_input(MPG_INPUT)
        cls.result = calculate_mpg_space_frame(cls.mech_in)
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_epistemic_and_release_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["schema"], MPG_SPACE_FRAME_SCHEMA)
        self.assertEqual(r["analysisId"], "AN-MPG-013A")
        self.assertEqual(r["platform"], "OCE-MPG-01")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertEqual(r["spaceFrameDesignStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_SPACE_FRAME_DRAWING_FILE])
        for tid in ("DI-MPG-STR-001", "HZ-MPG-004", "IF-MPG-MEC-001", "LC-MPG-001", "LC-MPG-002", "LC-MPG-008", "SR-MPG-008"):
            self.assertIn(tid, r["traceIds"])

    def test_3d_cantilever_closed_form_biaxial_bending_and_torsion(self) -> None:
        """Exact closed-form Euler-Bernoulli + St. Venant torsion check on a 3D vertical cantilever."""
        length = 4.0
        e_pa = 200e9
        g_pa = e_pa / 2.6
        area = 0.0064
        inertia = 3.1e-5
        j_val = 4.6e-5
        nodes = [SpaceNode("BASE", 0.0, 0.0, 0.0), SpaceNode("TIP", 0.0, 0.0, length)]
        elems = [SpaceElement("C1", "BASE", "TIP", area, inertia, inertia, j_val, e_pa, g_pa, "frame", "column_front")]
        sups = [SpaceSupport("BASE")]
        fx, fy, fz, tz = 10000.0, -7500.0, -50000.0, 3200.0
        sol = solve_3d_frame(nodes, elems, sups, [SpaceLoad("TIP", fx_n=fx, fy_n=fy, fz_n=fz, mz_nm=tz)])

        ux, uy, uz, rx, ry, rz = sol.displacements["TIP"]
        self.assertAlmostEqual(ux, fx * (length ** 3) / (3.0 * e_pa * inertia), places=10)
        self.assertAlmostEqual(uy, fy * (length ** 3) / (3.0 * e_pa * inertia), places=10)
        self.assertAlmostEqual(uz, fz * length / (e_pa * area), places=10)
        self.assertAlmostEqual(ry, fx * (length ** 2) / (2.0 * e_pa * inertia), places=10)
        self.assertAlmostEqual(rx, -fy * (length ** 2) / (2.0 * e_pa * inertia), places=10)
        self.assertAlmostEqual(rz, tz * length / (g_pa * j_val), places=10)

        # Base reaction equilibrium check (including 6-component global closure)
        rbx, rby, rbz, rmx, rmy, rmz = sol.reactions["BASE"]
        self.assertAlmostEqual(rbx, -fx, places=5)
        self.assertAlmostEqual(rby, -fy, places=5)
        self.assertAlmostEqual(rbz, -fz, places=5)
        self.assertAlmostEqual(rmx, fy * length, places=5)
        self.assertAlmostEqual(rmy, -fx * length, places=5)
        self.assertAlmostEqual(rmz, -tz, places=5)
        self.assertLess(sol.max_free_dof_residual_n, 1e-8)
        self.assertLess(max(sol.global_force_closure_n), 1e-8)
        self.assertLess(max(sol.global_moment_closure_nm), 1e-7)

    def test_2d_to_3d_parity_and_equilibrium_across_all_6_models(self) -> None:
        sm = self.result["summary"]
        parity = self.result["parity2dTo3dCheck"]
        self.assertIs(sm["allEquilibriumResidualsVerified"], True)
        self.assertLess(sm["maxEquilibriumResidualAcrossModels_N"], 1e-6)
        self.assertIs(sm["parity2dTo3dVerified"], True)
        self.assertIs(parity["parityVerifiedWithin1eMinus3"], True)
        self.assertLess(parity["relativeDriftError"], 1e-3)
        self.assertLess(parity["maxParasiticOutOfPlaneUy_mm"], 1e-10)
        self.assertLess(parity["maxParasiticTwistRz_mrad"], 1e-10)
        self.assertAlmostEqual(parity["anMpg006aDrift2d_mm"], parity["symmetric3dDrift_mm"], delta=0.0002)

        all_models = self.result["twoLevel3BayModels"] + self.result["fourLevel2BayModels"]
        self.assertEqual(len(all_models), 6)
        for m in all_models:
            self.assertIs(m["frontDriveInFaceOpen100Pct"], True)
            self.assertIs(m["equilibriumCheck"]["equilibriumVerified"], True)
            self.assertLess(m["equilibriumCheck"]["maxFreeDofResidual_N"], 1e-6)
            self.assertLess(m["equilibriumCheck"]["maxGlobalForceClosure_N"], 1e-6)
            self.assertLess(m["equilibriumCheck"]["maxGlobalMomentClosure_Nm"], 1e-5)

    def test_asymmetric_plan_torsion_and_c_box_mitigation_physics(self) -> None:
        sm = self.result["summary"]
        m2 = {m["topologyId"]: m for m in self.result["twoLevel3BayModels"]}
        m4 = {m["topologyId"]: m for m in self.result["fourLevel2BayModels"]}

        # Rear-only bracing triggers severe ASCE 7 Extreme Torsional Irregularity (> 1.40) on both heights
        self.assertIs(sm["rearOnly2l3bTriggersExtremeTorsion"], True)
        self.assertIs(sm["rearOnly4l2bTriggersExtremeTorsion"], True)
        self.assertGreater(m2["REAR_ONLY_OPEN_ROOF"]["torsionalIrregularity"]["deltaMaxOverDeltaAvg"], 1.85)
        self.assertGreater(m4["REAR_ONLY_OPEN_ROOF"]["torsionalIrregularity"]["deltaMaxOverDeltaAvg"], 1.85)

        # Roof X-bracing alone without outer side walls still fails 4L H/400 Y-sway drift
        self.assertIs(m4["REAR_ONLY_OPEN_ROOF"]["biaxialDriftEnvelope"]["meetsHOver400BothAxes"], False)
        self.assertIs(m4["REAR_PLUS_ROOF_DIAPHRAGM"]["biaxialDriftEnvelope"]["meetsHOver400BothAxes"], False)
        self.assertIs(sm["rearPlusRoof4l2bStillFailsYDriftHOver400"], True)

        # 3D C-Box (rear + roof + outer side walls, 100% open front) slashes twist, X-drift, Y-drift & front base moments
        self.assertIs(sm["cBoxReducesTorsionRatioBothHeights"], True)
        self.assertIs(sm["cBox2l3bPassesHOver400AndAisc"], True)
        self.assertIs(sm["cBox4l2bPassesHOver400AndAisc"], True)
        self.assertGreater(sm["cBox2l3bRoofTwistReductionFactor"], 6.0)
        self.assertGreater(sm["cBox4l2bRoofTwistReductionFactor"], 5.0)
        self.assertGreater(sm["cBox2l3bYDriftReductionFactor"], 10.0)
        self.assertGreater(sm["cBox4l2bYDriftReductionFactor"], 15.0)
        self.assertGreater(sm["cBox2l3bFrontBaseMomentReductionFactor"], 2.0)
        self.assertGreater(sm["cBox4l2bFrontBaseMomentReductionFactor"], 2.0)

        # Front column biaxial AISC IR drops sharply under C-Box on both heights
        self.assertLess(
            m2["C_BOX_REAR_ROOF_AND_OUTER_SIDES"]["biaxialAiscColumnScreen"]["frontGoverningIR"],
            m2["REAR_ONLY_OPEN_ROOF"]["biaxialAiscColumnScreen"]["frontGoverningIR"] * 0.5,
        )
        self.assertLess(
            m4["C_BOX_REAR_ROOF_AND_OUTER_SIDES"]["biaxialAiscColumnScreen"]["frontGoverningIR"],
            m4["REAR_ONLY_OPEN_ROOF"]["biaxialAiscColumnScreen"]["frontGoverningIR"] * 0.4,
        )
        # C-Box overturning concentrates net anchor uplift tension on 4L rear corners (important LC-MPG-008 finding)
        self.assertGreater(m4["C_BOX_REAR_ROOF_AND_OUTER_SIDES"]["baseplate3dReactions"]["rearMaxUplift_N"], 30000.0)

        # Verify AISC H1-1a vs H1-1b branch logic directly
        ir_a, eq_a = aisc_h1_biaxial_interaction(300.0, 1000.0, 100.0, 500.0, 100.0, 500.0)
        self.assertEqual(eq_a, "H1-1a")
        self.assertAlmostEqual(ir_a, 0.3 + (8.0 / 9.0) * 0.4, places=10)
        ir_b, eq_b = aisc_h1_biaxial_interaction(100.0, 1000.0, 100.0, 500.0, 100.0, 500.0)
        self.assertEqual(eq_b, "H1-1b")
        self.assertAlmostEqual(ir_b, 0.05 + 0.4, places=10)

    def test_determinism_strict_schema_csp_svg_and_symlink_safety(self) -> None:
        _assert_no_open_schema_objects(self.schema, SCHEMA_PATH.name)
        _validate_against_local_schema(self.result, self.schema, self.schema.get("$defs", {}), "AN-MPG-013A")

        txt1 = mpg_space_frame_result_json(self.result)
        txt2 = mpg_space_frame_result_json(calculate_mpg_space_frame(self.mech_in))
        self.assertEqual(txt1, txt2)
        self.assertTrue(txt1.isascii())

        svg_standalone = render_mpg_space_frame_drawing(self.result, standalone=True)
        svg_embed = render_mpg_space_frame_drawing(self.result, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_embed.isascii())
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg_standalone)
        self.assertNotIn("http://", svg_embed)
        self.assertNotIn("https://", svg_embed)
        ET.fromstring(svg_standalone)
        elems = _parse_mpg_svg_elements(svg_embed)
        self.assertGreaterEqual(len(elems), 120)

        with tempfile.TemporaryDirectory(prefix="oce-mpg13-") as d:
            out_dir = Path(d) / "out"
            exported = export_mpg_space_frame(self.mech_in, out_dir)
            self.assertEqual(exported["analysisId"], "AN-MPG-013A")
            self.assertTrue((out_dir / "result.json").is_file())
            self.assertTrue((out_dir / MPG_SPACE_FRAME_DRAWING_FILE).is_file())
            sym = Path(d) / "sym_out"
            sym.symlink_to(out_dir)
            with self.assertRaises(ConfigError):
                export_mpg_space_frame(self.mech_in, sym)


if __name__ == "__main__":
    unittest.main()

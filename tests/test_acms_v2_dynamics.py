# SPDX-License-Identifier: Apache-2.0
"""Unit tests for ACMS-V2 pure-stdlib 6-DOF compliant contact, truss-Z, holonomic & 3-brake dynamics."""

from __future__ import annotations

import shutil
import subprocess
import sys
import unittest

from open_construction_equipment.acms_v2_dynamics import (
    ACMS_V2_DYNAMICS_SCHEMA,
    acms_v2_dynamics_json,
    run_acms_v2_dynamics_suite,
    simulate_blind_mate_insertion,
    simulate_m_earth_single_fault_braking,
    simulate_m_serve_holonomic_and_tow,
    simulate_truss_active_z_control,
)
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.validation import _validate_against_local_schema, repository_root

ROOT = repository_root()


class AcmsV2DynamicsTests(unittest.TestCase):
    def test_blind_mate_insertion_and_seeded_jam_recovery(self) -> None:
        res = simulate_blind_mate_insertion()
        self.assertTrue(res["passed"])
        nom = res["nominalRun"]
        jam = res["seededHighFrictionJamRecoveryRun"]
        self.assertTrue(nom["seated"])
        self.assertLessEqual(nom["finalRadialError_m"], 0.0002)
        self.assertLessEqual(nom["peakAxialForce_N"], 120.0)
        self.assertTrue(nom["firstMakeGroundBeforePower"])
        self.assertTrue(jam["seated"])
        self.assertGreater(jam["jamStepsDetected"], 0)
        self.assertGreater(jam["ditherRecoveryDuration_s"], 0.0)
        self.assertLessEqual(jam["peakAxialForce_N"], 120.0)
        self.assertTrue(jam["firstMakeGroundBeforePower"])

    def test_truss_active_z_control_sub_mm_tracking(self) -> None:
        res = simulate_truss_active_z_control()
        self.assertTrue(res["passed"])
        self.assertTrue(res["meetsSubMmRepeatability"])
        self.assertLessEqual(res["settledClosedLoopTipResidual_m"], 0.0005)
        self.assertGreater(res["peakOpenLoopDynamicSag_m"], 0.005)

    def test_m_serve_holonomic_outrigger_and_t10_tow(self) -> None:
        res = simulate_m_serve_holonomic_and_tow()
        self.assertTrue(res["passed"])
        self.assertEqual(res["wallContacts"], 0)
        self.assertGreater(res["minZeroRadiusTurnWallClearanceEachSide_m"], 0.07)
        self.assertGreaterEqual(res["dynamicTipSafetyFactorAt250kgSf0Stop"], 1.5)
        self.assertLessEqual(res["t10StrandedTowDuration_s"], 600.0)

    def test_m_earth_single_fault_downhill_braking(self) -> None:
        res = simulate_m_earth_single_fault_braking()
        self.assertTrue(res["passed"])
        self.assertTrue(res["meetsT4Clearance"])
        self.assertAlmostEqual(res["integratedStoppingDistance_m"], 0.9800, places=3)
        self.assertGreater(res["minDynamicFrontTipSafetyFactor"], 2.8)
        self.assertTrue(res["meetsDynamicTipSF1p5"])

    def test_full_dynamics_suite_determinism_and_epistemics(self) -> None:
        s1 = run_acms_v2_dynamics_suite()
        s2 = run_acms_v2_dynamics_suite()
        self.assertEqual(s1["schema"], ACMS_V2_DYNAMICS_SCHEMA)
        self.assertEqual(s1["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(s1["reviewStatus"], "UNREVIEWED")
        self.assertIs(s1["physicalValidationPerformed"], False)
        self.assertTrue(s1["allScenariosPassed"])
        self.assertEqual(s1["passedCount"], 4)
        self.assertEqual(acms_v2_dynamics_json(s1), acms_v2_dynamics_json(s2))
        schema = load_json(ROOT / "schemas/acms-v2-analysis-result.schema.json")
        _validate_against_local_schema(s1, schema["$defs"]["dynamicsResult"], schema["$defs"], "dynamics")

    def test_invalid_dynamics_args_rejected(self) -> None:
        with self.assertRaises(ConfigError):
            simulate_blind_mate_insertion(init_dx_m=float("nan"))
        with self.assertRaises(ConfigError):
            simulate_blind_mate_insertion(friction_coeff=-0.1)
        with self.assertRaises(ConfigError):
            simulate_blind_mate_insertion(init_dy_m=float("inf"))

    def test_cpp17_safety_impedance_gate_host_suite(self) -> None:
        if shutil.which("g++") is None:
            self.skipTest("g++ unavailable")
        proc = subprocess.run(
            [sys.executable, str(ROOT / "firmware/acms_v2/run_host_tests.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("passed (30 checks)", proc.stdout)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Tests for AN-MPG-019A Interlock v2 CTMC reliability, spurious-trip availability, proof-test & B10d wear-out."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_electrical import MPG_ELECTRICAL_INPUT_REL, load_mpg_electrical_input
from open_construction_equipment.mpg_interlock_reliability import (
    MPG_INTERLOCK_RELIABILITY_DRAWING_FILE,
    MPG_INTERLOCK_RELIABILITY_TRACE_IDS,
    calculate_mpg_interlock_reliability,
    export_mpg_interlock_reliability,
    mpg_interlock_reliability_result_json,
    render_mpg_interlock_reliability_drawing,
    verify_ctmc_analytical_parity,
)
from open_construction_equipment.mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
)

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas/mpg-interlock-reliability-result.schema.json"


class MpgInterlockReliabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech_model = load_mpg_mechanics_input(ROOT / MPG_INPUT_REL)
        cls.elec_model = load_mpg_electrical_input(ROOT / MPG_ELECTRICAL_INPUT_REL)
        cls.result = calculate_mpg_interlock_reliability(cls.mech_model, cls.elec_model)

    def test_determinism_strict_schema_csp_svg_and_symlink_safety(self) -> None:
        res_a = calculate_mpg_interlock_reliability(self.mech_model, self.elec_model)
        res_b = calculate_mpg_interlock_reliability(self.mech_model, self.elec_model)
        self.assertEqual(
            mpg_interlock_reliability_result_json(res_a),
            mpg_interlock_reliability_result_json(res_b),
        )

        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        _assert_no_open_schema_objects(schema, str(SCHEMA_PATH))
        _validate_against_local_schema(res_a, schema, schema.get("$defs", {}), "AN-MPG-019A")

        bad = copy.deepcopy(res_a)
        bad["unexpectedExtraField"] = True
        with self.assertRaises(ConfigError):
            _validate_against_local_schema(bad, schema, schema.get("$defs", {}), "AN-MPG-019A")

        svg_standalone = render_mpg_interlock_reliability_drawing(res_a, standalone=True)
        svg_embed = render_mpg_interlock_reliability_drawing(res_a, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_embed.isascii())
        self.assertIn("xmlns=", svg_standalone)
        self.assertNotIn("xmlns=", svg_embed)
        ET.fromstring(svg_standalone)
        elems = _parse_mpg_svg_elements(svg_embed)
        self.assertGreaterEqual(len(elems), 80)

        with tempfile.TemporaryDirectory(prefix="oce-ir-sym-") as td:
            base = Path(td)
            out_dir = base / "out"
            export_mpg_interlock_reliability(self.mech_model, self.elec_model, out_dir)
            self.assertTrue((out_dir / "result.json").is_file())
            self.assertTrue((out_dir / MPG_INTERLOCK_RELIABILITY_DRAWING_FILE).is_file())

            victim = base / "victim.txt"
            victim.write_text("KEEP", encoding="ascii")
            sym_dir = base / "sym-out"
            sym_dir.symlink_to(victim)
            with self.assertRaises(ConfigError):
                export_mpg_interlock_reliability(self.mech_model, self.elec_model, sym_dir)
            self.assertEqual(victim.read_text(encoding="ascii"), "KEEP")

    def test_epistemic_guardrails_and_trace_ids(self) -> None:
        r = self.result
        self.assertEqual(r["analysisId"], "AN-MPG-019A")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertIs(r["safetyRated"], False)
        self.assertEqual(r["certificationStatus"], "NOT_CERTIFIED_PL_SIL_TBD")
        self.assertEqual(r["reliabilityDataStatus"], "TBD")
        self.assertEqual(r["bandLabelNotice"], "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM")
        self.assertEqual(tuple(r["traceIds"]), MPG_INTERLOCK_RELIABILITY_TRACE_IDS)
        self.assertIs(r["bomChannelReconciliation"]["bomModified"], False)
        self.assertEqual(r["bomChannelReconciliation"]["singleContactGroupsCount"], 4)
        self.assertEqual(r["bomChannelReconciliation"]["dualChannelGroupsCount"], 2)

    def test_ctmc_parity_gates_and_fault_injected_q_rejection(self) -> None:
        parity = verify_ctmc_analytical_parity()
        self.assertTrue(parity["allParityGatesPassed"])
        self.assertLessEqual(parity["pureDu1oo1MaxAbsError"], 1.0e-12)
        self.assertLessEqual(parity["independent1oo2PureDuMaxAbsError"], 1.0e-12)

        bad_q1 = [
            [-5.0e-5, 0.0, 5.0e-5],
            [0.0, 0.0, 0.0],
            [0.0, 0.0, 0.0],
        ]
        with self.assertRaises(ConfigError):
            verify_ctmc_analytical_parity(q_1oo1_override=bad_q1)

        bad_q2 = [
            [-1.0e-4, 0.0, 1.0e-4, 0.0, 0.0],
            [0.0, 0.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, -5.0e-5, 0.0, 5.0e-5],
            [0.0, 0.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 0.0, 0.0],
        ]
        with self.assertRaises(ConfigError):
            verify_ctmc_analytical_parity(q_1oo2_override=bad_q2)

    def test_upstream_drift_fails_closed(self) -> None:
        from open_construction_equipment.mpg_dispatch_queue import calculate_mpg_dispatch_queue
        from open_construction_equipment.mpg_electrical import calculate_mpg_electrical
        from open_construction_equipment.mpg_mechanics import calculate_mpg_mechanics

        mres = calculate_mpg_mechanics(self.mech_model)
        eres = calculate_mpg_electrical(self.mech_model, self.elec_model)
        dq = calculate_mpg_dispatch_queue(self.mech_model, mechanics_result=mres)

        bad_elec = copy.deepcopy(eres)
        bad_elec["hardwiredSafetyChain"]["commonCauseFailureScore"] = 42
        with self.assertRaises(ConfigError):
            calculate_mpg_interlock_reliability(
                self.mech_model,
                self.elec_model,
                mechanics_result=mres,
                electrical_result=bad_elec,
                dispatch_queue_result=dq,
            )

        bad_dq = copy.deepcopy(dq)
        bad_dq["summary"]["twoLevelSustainableRateP95Under180s_veh_per_hr"] = 12.5
        with self.assertRaises(ConfigError):
            calculate_mpg_interlock_reliability(
                self.mech_model,
                self.elec_model,
                mechanics_result=mres,
                electrical_result=eres,
                dispatch_queue_result=bad_dq,
            )

    def test_pfh_monotonicity_spurious_ratio_and_svc_interval_sync(self) -> None:
        r = self.result
        self.assertEqual(len(r["safetyFunctions"]), 8)
        for sf in r["safetyFunctions"]:
            self.assertLess(sf["pfh1oo2_per_h"], sf["pfh1oo1_per_h"], sf["sfId"])
            self.assertEqual(sf["bandLabelNotice"], "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM")

        # Beta sweep monotonicity: PFH increases strictly with beta in {0.01, 0.02, 0.05, 0.10}
        # and stays strictly below 1oo1 even at beta = 0.10.
        sf01_pfh_1oo1 = next(sf["pfh1oo1_per_h"] for sf in r["safetyFunctions"] if sf["sfId"] == "SF-01")
        beta_pts = r["sweeps"]["betaSweep"]
        self.assertEqual([p["beta"] for p in beta_pts], [0.01, 0.02, 0.05, 0.10])
        for i in range(len(beta_pts) - 1):
            self.assertLess(beta_pts[i]["pfh1oo2_per_h"], beta_pts[i + 1]["pfh1oo2_per_h"])
        self.assertLess(beta_pts[-1]["pfh1oo2_per_h"], sf01_pfh_1oo1)

        # Spurious trip 1oo2/1oo1 ratio is exact 2.0 per SF and garage-wide.
        sp = r["spuriousTripAvailability"]
        for row in sp["perSafetyFunction"]:
            self.assertAlmostEqual(row["rate1oo2_per_yr"] / row["rate1oo1_per_yr"], 2.0, places=9)
        gt = sp["garageTotal"]
        self.assertAlmostEqual(gt["ratio1oo2To1oo1"], 2.0, places=9)
        self.assertAlmostEqual(gt["spuriousTrips1oo2_per_yr"] / gt["spuriousTrips1oo1_per_yr"], 2.0, places=9)

        # SVC interval sync & proof-test gap detection on new v2 sensors SF-07 / SF-08.
        sync_map = {c["parameter"]: c for c in r["upstreamSync"]["checks"]}
        self.assertEqual(sync_map["proof_test_interval_days_svc_mpg_001"]["upstreamValue"], 1.0)
        self.assertEqual(sync_map["proof_test_interval_days_svc_mpg_011"]["upstreamValue"], 90.0)
        self.assertEqual(sync_map["proof_test_interval_days_svc_mpg_014"]["upstreamValue"], 365.0)
        pt_map = {p["sfId"]: p for p in r["proofTestIntervals"]["safetyFunctions"]}
        self.assertEqual(pt_map["SF-05"]["assignedSvcId"], "SVC-MPG-001")
        self.assertEqual(pt_map["SF-01"]["assignedSvcId"], "SVC-MPG-011")
        self.assertEqual(pt_map["SF-07"]["coverageStatus"], "PROOF_TEST_GAP")
        self.assertEqual(pt_map["SF-08"]["coverageStatus"], "PROOF_TEST_GAP")
        self.assertEqual(r["proofTestIntervals"]["proofTestGapCount"], 2)

    def test_optional_jsonschema_validates_result(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema).validate(self.result)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Unit tests for AN-MPG-014A stochastic queueing, curbside spillback & 45 C thermal-dispatch screen."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_dispatch_queue import (
    MPG_DISPATCH_QUEUE_DRAWING_FILE,
    MPG_DISPATCH_QUEUE_SCHEMA,
    calculate_mpg_dispatch_queue,
    export_mpg_dispatch_queue,
    mpg_dispatch_queue_result_json,
    render_mpg_dispatch_queue_drawing,
)
from open_construction_equipment.mpg_mechanics import load_mpg_mechanics_input
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
)

ROOT = Path(__file__).resolve().parents[1]
MPG_INPUT = ROOT / "examples/analysis/synthetic-mpg001.json"
SCHEMA_PATH = ROOT / "schemas/mpg-dispatch-queue-result.schema.json"


class MpgDispatchQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech_in = load_mpg_mechanics_input(MPG_INPUT)
        cls.result = calculate_mpg_dispatch_queue(cls.mech_in)
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_epistemic_and_release_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["schema"], MPG_DISPATCH_QUEUE_SCHEMA)
        self.assertEqual(r["analysisId"], "AN-MPG-014A")
        self.assertEqual(r["platform"], "OCE-MPG-01")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertEqual(r["dispatchQueueDesignStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_DISPATCH_QUEUE_DRAWING_FILE])
        for tid in (
            "DI-MPG-CAP-001",
            "DI-MPG-CYC-001",
            "DI-MPG-ENV-D001",
            "LC-MPG-004",
            "LC-MPG-006",
            "SR-MPG-010",
        ):
            self.assertIn(tid, r["traceIds"])

    def test_mg1_pollaczek_khinchine_and_littles_law_parity(self) -> None:
        mg1 = self.result["mg1ParityCheck"]
        self.assertIs(mg1["parityVerified"], True)
        self.assertIs(self.result["summary"]["mg1PollaczekKhinchineParityVerified"], True)
        self.assertLess(mg1["relativeServiceMeanError"], 0.02)
        self.assertLess(mg1["relativePollaczekKhinchineWqError"], 0.08)
        self.assertAlmostEqual(mg1["littlesLawRatioLqOverLambdaWq"], 1.0, places=3)
        self.assertGreaterEqual(mg1["simulatedSamples"], 20000)

    def test_capacity_sweep_monotonicity_spillback_and_2l_vs_4l_throughput(self) -> None:
        sm = self.result["summary"]
        sw2 = self.result["arrivalRateSweep2L3B"]
        sw4 = self.result["arrivalRateSweep4L2B"]
        self.assertEqual(len(sw2), 6)
        self.assertEqual(len(sw4), 5)

        # 2L x 3B utilization, mean wait, and p95 wait grow monotonically across arrival rates
        for prev, nxt in zip(sw2, sw2[1:]):
            self.assertGreater(nxt["arrivalRate_veh_per_hr"], prev["arrivalRate_veh_per_hr"])
            self.assertGreater(nxt["utilizationRho"], prev["utilizationRho"])
            self.assertGreater(nxt["meanTotalCustomerWait_s"], prev["meanTotalCustomerWait_s"])
            self.assertGreater(nxt["p95CustomerWait_s"], prev["p95CustomerWait_s"])

        # Deeper curbside aprons (K=1 -> K=2 -> K=3) monotonically cut street spillback probability
        for row in sw2 + sw4:
            self.assertGreaterEqual(row["spillbackProbApron1_pct"], row["spillbackProbApron2_pct"])
            self.assertGreaterEqual(row["spillbackProbApron2_pct"], row["spillbackProbApron3_pct"])

        # 2L x 3B substantially outperforms 4L x 2B vertical tower on sustainable peak throughput
        self.assertIs(sm["twoLevelHigherThroughputThanFourLevel"], True)
        self.assertGreaterEqual(sm["twoLevelSustainableRateP95Under180s_veh_per_hr"], 10.0)
        self.assertGreaterEqual(sm["twoLevelSustainableRateP95Under300s_veh_per_hr"], 18.0)
        self.assertEqual(sm["fourLevelSustainableRateP95Under300s_veh_per_hr"], 0.0)
        self.assertGreater(sm["twoLevel26vphApron1Spillback_pct"], 20.0)
        self.assertLess(sm["twoLevel26vphApron3Spillback_pct"], 6.0)

    def test_45c_summer_thermal_lockout_cascade_and_crn_policy_mitigation(self) -> None:
        sm = self.result["summary"]
        sr = self.result["summerRushPolicyComparison"]
        pols = {p["policyId"]: p for p in sr["policies"]}
        self.assertEqual(len(pols), 4)

        p_fifo = pols["FIFO_REACTIVE_PASSIVE_13p5WK"]
        p_pre = pols["IDLE_CENTER_PREPOSITION_PASSIVE"]
        p_sjf = pols["BOUNDED_SJF_PRIORITY_PASSIVE"]
        p_cool = pols["IDLE_PREPOSITION_PLUS_ACTIVE_25WK_COOLER"]

        # Common Random Numbers guarantee identical simulated customer counts across all 4 policies
        self.assertEqual(p_fifo["totalCustomersSimulated"], p_pre["totalCustomersSimulated"])
        self.assertEqual(p_fifo["totalCustomersSimulated"], p_sjf["totalCustomersSimulated"])
        self.assertEqual(p_fifo["totalCustomersSimulated"], p_cool["totalCustomersSimulated"])

        # Passive 13.5 W/K FIFO genuinely trips >= 65 C inhibit and cascades queue wait
        self.assertIs(sm["summer45cPassiveFifoTriggersThermalLockouts"], True)
        self.assertGreaterEqual(p_fifo["maxPeakOilTemp_C"], 65.0)
        self.assertGreater(p_fifo["totalThermalInhibitsAcrossReps"], 0)
        self.assertGreater(p_fifo["meanCoolingPausePerRush_s"], 300.0)

        # Idle pre-positioning trims mechanical service & SJF trims mean wait, yet passive cooling still trips 65 C
        self.assertLess(p_pre["meanMechanicalService_s"], p_fifo["meanMechanicalService_s"])
        self.assertGreater(p_pre["meanExtraPrepositionMovesPerRush"], 0.0)
        self.assertIs(sm["boundedSjfReducesMeanWaitVsPassiveFifo"], True)
        self.assertLess(p_sjf["meanTotalCustomerWait_s"], p_fifo["meanTotalCustomerWait_s"])

        # Pairing idle pre-positioning with active 25.0 W/K oil cooler eliminates all lockouts & slashes p95 wait
        self.assertIs(sm["summer45cActiveCoolerPreposZeroLockouts"], True)
        self.assertIs(p_cool["zeroThermalLockouts"], True)
        self.assertEqual(p_cool["totalThermalInhibitsAcrossReps"], 0)
        self.assertEqual(p_cool["meanCoolingPausePerRush_s"], 0.0)
        self.assertLess(p_cool["maxPeakOilTemp_C"], 60.0)
        self.assertGreater(sm["summer45cActiveCoolerPreposP95Reduction_pct"], 40.0)
        self.assertLess(p_cool["spillbackProbApron1_pct"], p_fifo["spillbackProbApron1_pct"])

    def test_determinism_strict_schema_csp_svg_and_symlink_safety(self) -> None:
        _assert_no_open_schema_objects(self.schema, SCHEMA_PATH.name)
        _validate_against_local_schema(self.result, self.schema, self.schema.get("$defs", {}), "AN-MPG-014A")

        txt1 = mpg_dispatch_queue_result_json(self.result)
        txt2 = mpg_dispatch_queue_result_json(calculate_mpg_dispatch_queue(self.mech_in))
        self.assertEqual(txt1, txt2)
        self.assertTrue(txt1.isascii())

        svg_standalone = render_mpg_dispatch_queue_drawing(self.result, standalone=True)
        svg_embed = render_mpg_dispatch_queue_drawing(self.result, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_embed.isascii())
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg_standalone)
        self.assertNotIn("http://", svg_embed)
        self.assertNotIn("https://", svg_embed)
        ET.fromstring(svg_standalone)
        elems = _parse_mpg_svg_elements(svg_embed)
        self.assertGreaterEqual(len(elems), 120)

        with self.assertRaises(ConfigError):
            calculate_mpg_dispatch_queue("not-a-model")  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory(prefix="oce-mpg14-") as d:
            out_dir = Path(d) / "out"
            exported = export_mpg_dispatch_queue(self.mech_in, out_dir)
            self.assertEqual(exported["analysisId"], "AN-MPG-014A")
            self.assertTrue((out_dir / "result.json").is_file())
            self.assertTrue((out_dir / MPG_DISPATCH_QUEUE_DRAWING_FILE).is_file())
            sym = Path(d) / "sym_out"
            sym.symlink_to(out_dir)
            with self.assertRaises(ConfigError):
                export_mpg_dispatch_queue(self.mech_in, sym)


if __name__ == "__main__":
    unittest.main()

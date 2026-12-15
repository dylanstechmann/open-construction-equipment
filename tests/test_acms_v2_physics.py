# SPDX-License-Identifier: Apache-2.0
"""Unit tests for ACMS-V2 pure-stdlib machine physics, energy & contradiction closures."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

from open_construction_equipment.acms_room import reconcile_study_geometry_to_acms_v2
from open_construction_equipment.acms_v2_physics import (
    ACMS_V2_HARDWARE_PACKAGES,
    ACMS_V2_PHYSICS_SCHEMA,
    acms_v2_physics_json,
    compare_tension_reinforcement,
    run_acms_v2_physics_suite,
    solve_m_earth_braking_and_aux,
    solve_m_press_compaction,
    solve_m_serve_and_spine,
    solve_m_set_truss_vs_cdpr,
    solve_variant_thermodynamics_and_cycle,
)
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.ctl01_tbd_sizing import (
    evaluate_aux_hydraulic_work_circuit,
    evaluate_redundant_3circuit_braking,
)
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

ROOT = repository_root()


class AcmsV2PhysicsTests(unittest.TestCase):
    def test_m_set_truss_stiffness_and_cdpr_falsification(self) -> None:
        res = solve_m_set_truss_vs_cdpr()
        self.assertTrue(res["legacyPrinter01Hss"]["exceedsRepeatability3mm"])
        self.assertAlmostEqual(res["legacyPrinter01Hss"]["liveDeflection6m_m"], 0.003164, places=5)
        truss = res["mSetOpenWebTruss"]
        self.assertLess(truss["massDeltaVsHssFraction"], 0.0)  # lighter per meter than HSS
        cases = {c["caseId"]: c for c in truss["cases"]}
        self.assertGreater(cases["span_6m_single_rail"]["stiffnessMultipleVsHss"], 20.0)
        self.assertLess(cases["span_6m_single_rail"]["liveDeflection_m"], 0.0002)
        self.assertLess(cases["span_15m_twin_truss"]["liveDeflection_m"], 0.0045)
        self.assertGreater(cases["span_22m_twin_truss"]["stiffnessMultipleVsHss"], 50.0)
        self.assertLess(cases["span_22m_twin_truss"]["liveDeflection_m"], 0.0065)

        cdpr = res["cdprFalsificationCounterfactual"]
        self.assertTrue(cdpr["rejectedByPhysics"])
        self.assertTrue(cdpr["wallCollisionFatal"])
        self.assertFalse(cdpr["canReactDownwardForce"])
        self.assertGreater(cdpr["elevationSweeps"][2]["staticSag_m"], 0.65)
        self.assertGreater(cdpr["elevationSweeps"][2]["elasticStretchSag_m"], 1.20)

    def test_m_press_compaction_and_throughput(self) -> None:
        res = solve_m_press_compaction()
        self.assertAlmostEqual(res["blockMass_kg"], 150.15, places=2)
        self.assertAlmostEqual(res["pressForcePerCavity_N"] / 1e6, 3.4125, places=3)
        self.assertLess(res["compactionEnergy_kWh_per_t"], 0.60)
        self.assertGreater(res["throughput_t_per_h"], 35.0)
        self.assertLess(res["mansionPressDuration_h"], 12.0)
        self.assertEqual(res["wetMortarHosePressureDrop_Pa"], 0.0)
        self.assertEqual(res["washoutSludge_m3"], 0.0)
        self.assertTrue(res["eliminatesBatcher01Exceedances"])

    def test_recycled_eaf_pt_strand_beats_rebar_and_basalt(self) -> None:
        res = compare_tension_reinforcement()
        self.assertEqual(res["selectedPrimaryTensionSystem"], "recycled_eaf_pt_strand")
        by_id = {row["id"]: row for row in res["comparisons"]}
        self.assertAlmostEqual(by_id["recycled_eaf_pt_strand"]["embodiedEnergy_MJ_per_MNm"], 99.9, places=1)
        self.assertTrue(by_id["recycled_eaf_pt_strand"]["mechanicallyDemountableAndRetensionable"])
        self.assertFalse(by_id["astm_a615_rebar"]["mechanicallyDemountableAndRetensionable"])
        self.assertGreater(res["ptAdvantageFactorVsRebar"], 3.5)
        self.assertGreater(res["ptAdvantageFactorVsBfrp"], 2.5)
        self.assertGreater(res["ptAdvantageFactorVsDryBasalt"], 1.6)

    def test_m_earth_3circuit_braking_and_aux_hydraulics(self) -> None:
        res = solve_m_earth_braking_and_aux()
        self.assertIn("4x 2S/96V", res["batteryTopology"])
        self.assertIn("1x 48V 5kWh", res["batteryTopology"])
        brk = res["brakingSingleFault15PctDownhill"]
        self.assertTrue(brk["allMeetT4Clearance1p20m"])
        self.assertAlmostEqual(brk["mEarthManual6kmh"]["singleFaultStoppingDistance_m"], 0.9800, places=4)
        self.assertAlmostEqual(brk["mEarthAuto4kmh"]["singleFaultStoppingDistance_m"], 0.5036, places=4)
        self.assertAlmostEqual(brk["v2Carrier8kmh"]["singleFaultStoppingDistance_m"], 1.1480, places=4)
        self.assertGreater(brk["mEarthManual6kmh"]["speedAfterResponseLatency_mps"], 1.67)
        self.assertTrue(res["auxiliaryWorkCircuit"]["supportsRotaryImplements"])
        self.assertTrue(res["boomStiffness"]["withinLOver360"])

    def test_m_serve_envelope_spine_and_study12_reconciliation(self) -> None:
        res = solve_m_serve_and_spine()
        env = res["mServeEnvelope"]
        self.assertAlmostEqual(env["planDiagonal_m"], 1.0404326, places=5)
        self.assertGreater(env["pinch135Margin_m"], 0.30)
        self.assertGreater(env["zeroRadiusTurn120Margin_m"], 0.15)
        self.assertAlmostEqual(env["cantileverTipSafetyFactor50kg"], 4.40, places=2)
        self.assertTrue(env["heavyCartridge250kgInsideSupportPolygon"])
        self.assertTrue(env["covers40to75mmBranchDrains"])

        sp = res["structuralServiceSpine"]
        self.assertEqual(sp["exteriorWallRecess_m"], 0.0)
        self.assertAlmostEqual(sp["overheadMarginModular180_m"], 0.405, places=3)
        self.assertTrue(sp["meetsAnchorSF4p0"])

        mani = res["universal6ServiceManifold"]
        self.assertEqual(len(mani["services"]), 6)
        self.assertTrue(mani["indoorRefrigerantDropped"])
        self.assertNotIn("F-REF", mani["services"])

        study = reconcile_study_geometry_to_acms_v2()
        self.assertTrue(study["acmsV1Baseline"]["driftDetectedVsStudy12"])
        self.assertTrue(study["acmsV2Unified"]["unifiesAllEnvelopes"])

    def test_variant_thermodynamics_and_all_11_contradictions_closed(self) -> None:
        suite = run_acms_v2_physics_suite()
        self.assertEqual(suite["schema"], ACMS_V2_PHYSICS_SCHEMA)
        self.assertEqual(suite["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
        self.assertEqual(suite["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(suite["reviewStatus"], "UNREVIEWED")
        self.assertIs(suite["physicalValidationPerformed"], False)
        self.assertTrue(suite["all11ContradictionsClosedInV2"])
        self.assertEqual(suite["closedContradictionCount"], 11)
        self.assertEqual(len(ACMS_V2_HARDWARE_PACKAGES), 6)

        v1 = suite["variantThermodynamics"]["variants"]["V1"]["acmsV2MachineNative"]
        v2 = suite["variantThermodynamics"]["variants"]["V2"]["acmsV2MachineNative"]
        self.assertLess(v1["solarEnergyFloorHigh_USD"], 1000.0)
        self.assertLess(v2["totalEnergy_MWh"], 155.0)
        self.assertGreater(v2["energyReductionFactorVsDd03"], 6.0)
        self.assertGreater(v2["truckReductionFactor"], 6.0)

        payload = acms_v2_physics_json(suite)
        self.assertTrue(payload.isascii())
        self.assertEqual(payload, acms_v2_physics_json(run_acms_v2_physics_suite()))

        schema = load_json(ROOT / "schemas/acms-v2-analysis-result.schema.json")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(len(schema["oneOf"]), 3)
        _assert_no_open_schema_objects(schema, "acms-v2-analysis-result.schema.json")
        _validate_against_local_schema(suite, schema["$defs"]["physicsResult"], schema["$defs"], "physics")

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ConfigError):
            evaluate_redundant_3circuit_braking(speed_mps=1.5, circuit_count=1)
        with self.assertRaises(ConfigError):
            evaluate_redundant_3circuit_braking(speed_mps=float("nan"))
        with self.assertRaises(ConfigError):
            evaluate_redundant_3circuit_braking(speed_mps=1.5, grade_fraction=-0.05)
        with self.assertRaises(ConfigError):
            evaluate_aux_hydraulic_work_circuit(overall_efficiency=1.5)
        with self.assertRaises(ConfigError):
            evaluate_aux_hydraulic_work_circuit(aux_flow_lpm=float("inf"))
        with self.assertRaises(ConfigError):
            solve_m_press_compaction(void_fraction=0.95)
        with self.assertRaises(ConfigError):
            solve_m_press_compaction(compaction_pressure_pa=float("nan"))
        with self.assertRaises(ConfigError):
            solve_m_set_truss_vs_cdpr(chord_od_m=0.0)
        with self.assertRaises(ConfigError):
            solve_m_set_truss_vs_cdpr(lacing_mass_factor=0.5)
        with self.assertRaises(ConfigError):
            solve_variant_thermodynamics_and_cycle(solar_low_usd_per_kwh=0.05, solar_high_usd_per_kwh=0.01)


if __name__ == "__main__":
    unittest.main()

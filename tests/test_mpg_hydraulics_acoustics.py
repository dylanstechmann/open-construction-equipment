# SPDX-License-Identifier: Apache-2.0
"""Unit tests for AN-MPG-012A hydraulic transients, hose whip/injection & acoustics."""

from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_hydraulics_acoustics import (
    MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE,
    MPG_HYDRAULICS_ACOUSTICS_SCHEMA,
    calculate_mpg_hydraulics_acoustics,
    export_mpg_hydraulics_acoustics,
    mpg_hydraulics_acoustics_result_json,
    render_mpg_hydraulics_acoustics_drawing,
)
from open_construction_equipment.mpg_mechanics import load_mpg_mechanics_input
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
)

ROOT = Path(__file__).resolve().parents[1]
MPG_INPUT = ROOT / "examples/analysis/synthetic-mpg001.json"
SCHEMA_PATH = ROOT / "schemas/mpg-hydraulics-acoustics-result.schema.json"


class MpgHydraulicsAcousticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech_in = load_mpg_mechanics_input(MPG_INPUT)
        cls.result = calculate_mpg_hydraulics_acoustics(cls.mech_in)
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_epistemic_and_release_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["schema"], MPG_HYDRAULICS_ACOUSTICS_SCHEMA)
        self.assertEqual(r["analysisId"], "AN-MPG-012A")
        self.assertEqual(r["platform"], "OCE-MPG-01")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertEqual(r["hydraulicsAndAcousticsDesignStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE])
        self.assertIn("HZ-MPG-006", r["traceIds"])
        self.assertIn("SR-MPG-001", r["traceIds"])
        self.assertIn("SR-MPG-010", r["traceIds"])
        self.assertIn("SR-MPG-011", r["traceIds"])

    def test_water_hammer_joukowsky_parity_and_entrained_air_softening(self) -> None:
        ht = self.result["hydraulicTransients"]
        cb = ht["circuitBasis"]
        sm = self.result["summary"]

        # Exact closed-form Joukowsky check: dP_J = rho * c * v
        expected_dp_branch_mpa = (cb["oilDensity_kg_m3"] * sm["hoseWaveSpeedBled_mps"] * cb["branchFlowVelocity_mps"]) / 1e6
        self.assertAlmostEqual(sm["branchJoukowskySurge_MPa"], expected_dp_branch_mpa, delta=0.005)
        expected_tr_ms = (2.0 * cb["branchHoseLength_m"] / sm["hoseWaveSpeedBled_mps"]) * 1000.0
        self.assertAlmostEqual(sm["branchReflectionPeriod_ms"], expected_tr_ms, delta=0.05)

        # Entrained-air sweep monotonically reduces bulk modulus and bounce frequency while increasing sag
        sweep = ht["entrainedAirSweep"]
        self.assertEqual([row["freeAirFractionAtm_pct"] for row in sweep], [0.0, 2.0, 5.0, 10.0])
        for i in range(len(sweep) - 1):
            self.assertGreater(
                sweep[i]["effectiveCylinderBulkModulus_MPa"],
                sweep[i + 1]["effectiveCylinderBulkModulus_MPa"],
            )
            self.assertGreater(
                sweep[i]["palletHydraulicBounceFreq_Hz"],
                sweep[i + 1]["palletHydraulicBounceFreq_Hz"],
            )
            self.assertLess(
                sweep[i]["staticOilColumnSag_mm"],
                sweep[i + 1]["staticOilColumnSag_mm"],
            )
        self.assertGreater(sm["air10PctBulkModulusDrop_pct"], 40.0)

        # Transient closure regimes: 15 ms slam-shut cracks relief; 150 ms soft-close cuts surge > 50%
        by_id = {c["caseId"]: c for c in ht["transientCases"]}
        slam0 = by_id["ESTOP_SLAM_SHUT_15MS_AIR_0PCT"]
        slam10 = by_id["ESTOP_SLAM_SHUT_15MS_AIR_10PCT"]
        soft150 = by_id["SOFT_CLOSE_150MS_AIR_0PCT"]
        self.assertIs(slam0["reliefValveActivated"], True)
        self.assertGreater(slam0["peakPortPressure_MPa"], cb["primaryReliefSetting_MPa"])
        self.assertLess(slam0["peakPortPressure_MPa"], cb["hoseWorkingPressureRating_MPa"])
        self.assertIs(soft150["reliefValveActivated"], False)
        self.assertLess(soft150["peakPortPressure_MPa"], slam0["peakPortPressure_MPa"])
        self.assertGreater(sm["softCloseReducesSurge_pct"], 50.0)
        self.assertGreater(slam10["palletStopOvershoot_mm"], slam0["palletStopOvershoot_mm"])
        self.assertIs(sm["allTransientsWithin25MPaHoseRating"], True)
        self.assertIs(sm["zeroReboundCavitationAcrossCases"], True)

    def test_hose_whip_thrust_skin_injection_and_loto_blowdown(self) -> None:
        whip = self.result["hoseWhipAndInjection"]
        sm = self.result["summary"]
        self.assertAlmostEqual(whip["skinInjectionThreshold_MPa"], 0.69, places=3)
        self.assertIs(sm["allPressuresExceedSkinInjectionThreshold"], True)
        self.assertGreaterEqual(sm["maxFluidInjectionThresholdRatio"], 8.5)

        cases = whip["pressureStateCases"]
        self.assertEqual(len(cases), 4)
        for c in cases:
            self.assertIs(c["exceedsSkinInjectionThreshold"], True)
            self.assertIs(c["tetherMeets3xMargin"], True)
            self.assertGreaterEqual(c["whipCheckTetherSafetyRatio"], 3.0)
            # Verify orifice jet velocity: v = Cd * sqrt(2*P/rho)
            expected_v_pin = 0.65 * math.sqrt(2.0 * (c["pressure_MPa"] * 1e6) / 870.0)
            self.assertAlmostEqual(c["pinhole1mmJetVelocity_mps"], expected_v_pin, delta=0.15)
        self.assertGreater(sm["maxDn16HoseWhipThrust_N"], 1800.0)

        sp = whip["spillAndLotoBlowdown"]
        self.assertIs(sp["containedInDripPan"], True)
        self.assertLess(sp["preIsolationSpillVolume_L"], sp["secondaryDripPanVolume_L"])
        self.assertGreater(sp["lotoTrappedElasticEnergy_J"], 100.0)
        self.assertGreater(sp["lotoZeroPressureBleedVolume_mL"], 20.0)

    def test_acoustics_octave_weighting_distance_attenuation_and_shroud_ventilation(self) -> None:
        ac = self.result["acousticsAndEnclosure"]
        sm = self.result["summary"]
        self.assertEqual(len(ac["octaveBands_Hz"]), 8)
        self.assertEqual(len(ac["aWeighting_dB"]), 8)

        by_cfg = {c["configId"]: c for c in ac["mitigationConfigurations"]}
        open_c = by_cfg["OPEN_RIGID_MOUNT"]
        shroud_c = by_cfg["ISOLATORS_PLUS_50MM_HPU_SHROUD"]
        canopy_c = by_cfg["FULL_LOUVERED_ACOUSTIC_CANOPY"]

        # Open rigid HPU fails urban daytime @ 7.5 m and residential nighttime @ 15 m
        self.assertIs(open_c["meetsDaytime60dBAAt7p5m"], False)
        self.assertIs(open_c["meetsNighttime50dBAAt15m"], False)
        self.assertIs(sm["openRigidFailsDaytime60dBAAt7p5m"], True)
        self.assertIs(sm["openRigidFailsNighttime50dBAAt15m"], True)

        # Wave 19 isolators + 50 mm baffled HPU shroud achieves >= 15 dBA insertion loss and passes nighttime
        self.assertGreaterEqual(shroud_c["insertionLossVsOpenRigid_dBA"], 15.0)
        self.assertIs(shroud_c["meetsNighttime50dBAAt7p5m"], True)
        self.assertIs(shroud_c["meetsNighttime50dBAAt15m"], True)
        self.assertIs(shroud_c["meetsSummerCoolingVentilation"], True)
        self.assertLess(canopy_c["lotLine7p5m_dBA"], shroud_c["lotLine7p5m_dBA"])

        # Strict monotonic distance decay for every configuration
        for cfg in ac["mitigationConfigurations"]:
            spls = [pt["spl_dBA"] for pt in cfg["distanceProfile"]]
            self.assertEqual(spls, sorted(spls, reverse=True))

    def test_determinism_strict_schema_csp_svg_and_symlink_safety(self) -> None:
        _assert_no_open_schema_objects(self.schema, SCHEMA_PATH.name)
        _validate_against_local_schema(self.result, self.schema, self.schema.get("$defs", {}), "AN-MPG-012A")

        txt1 = mpg_hydraulics_acoustics_result_json(self.result)
        txt2 = mpg_hydraulics_acoustics_result_json(calculate_mpg_hydraulics_acoustics(self.mech_in))
        self.assertEqual(txt1, txt2)
        self.assertTrue(txt1.isascii())

        svg_standalone = render_mpg_hydraulics_acoustics_drawing(self.result, standalone=True)
        svg_embed = render_mpg_hydraulics_acoustics_drawing(self.result, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_embed.isascii())
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg_standalone)
        self.assertNotIn("http://", svg_embed)
        self.assertNotIn("https://", svg_embed)
        ET.fromstring(svg_standalone)
        elems = _parse_mpg_svg_elements(svg_embed)
        self.assertGreaterEqual(len(elems), 100)

        with tempfile.TemporaryDirectory(prefix="oce-mpg12-") as d:
            out_dir = Path(d) / "out"
            exported = export_mpg_hydraulics_acoustics(self.mech_in, out_dir)
            self.assertEqual(exported["analysisId"], "AN-MPG-012A")
            self.assertTrue((out_dir / "result.json").is_file())
            self.assertTrue((out_dir / MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE).is_file())
            sym = Path(d) / "sym_out"
            sym.symlink_to(out_dir)
            with self.assertRaises(ConfigError):
                export_mpg_hydraulics_acoustics(self.mech_in, sym)


if __name__ == "__main__":
    unittest.main()

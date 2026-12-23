# SPDX-License-Identifier: Apache-2.0
"""Unit tests for AN-MPG-015A EN 1993-1-2 fire resistance, ISO 9223 corrosion & embodied-carbon screen."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_fire_corrosion_carbon import (
    MPG_FIRE_CORROSION_CARBON_DRAWING_FILE,
    MPG_FIRE_CORROSION_CARBON_SCHEMA,
    calculate_mpg_fire_corrosion_carbon,
    ec3_steel_ke,
    ec3_steel_ky,
    ec3_steel_specific_heat_j_kgk,
    export_mpg_fire_corrosion_carbon,
    mpg_fire_corrosion_carbon_result_json,
    render_mpg_fire_corrosion_carbon_drawing,
)
from open_construction_equipment.mpg_mechanics import load_mpg_mechanics_input
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
)

ROOT = Path(__file__).resolve().parents[1]
MPG_INPUT = ROOT / "examples/analysis/synthetic-mpg001.json"
SCHEMA_PATH = ROOT / "schemas/mpg-fire-corrosion-carbon-result.schema.json"


class MpgFireCorrosionCarbonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech_in = load_mpg_mechanics_input(MPG_INPUT)
        cls.result = calculate_mpg_fire_corrosion_carbon(cls.mech_in)
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_epistemic_and_release_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["schema"], MPG_FIRE_CORROSION_CARBON_SCHEMA)
        self.assertEqual(r["analysisId"], "AN-MPG-015A")
        self.assertEqual(r["platform"], "OCE-MPG-01")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertEqual(r["fireCorrosionCarbonDesignStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_FIRE_CORROSION_CARBON_DRAWING_FILE])
        for tid in (
            "DI-MPG-STR-001",
            "DI-MPG-PAY-001",
            "HZ-MPG-004",
            "HZ-MPG-008",
            "LC-MPG-001",
            "LC-MPG-002",
            "LC-MPG-008",
            "SR-MPG-008",
            "SR-MPG-009",
        ):
            self.assertIn(tid, r["traceIds"])

    def test_ec3_material_curves_and_rk4_analytical_convective_parity(self) -> None:
        # EN 1993-1-2 Table 3.1 monotonic degradation & 735 C phase-change specific-heat peak
        temps = (20.0, 200.0, 400.0, 500.0, 600.0, 700.0, 800.0, 900.0, 1100.0, 1200.0)
        kys = [ec3_steel_ky(t) for t in temps]
        kes = [ec3_steel_ke(t) for t in temps]
        for a, b in zip(kys, kys[1:]):
            self.assertGreaterEqual(a, b)
        for a, b in zip(kes, kes[1:]):
            self.assertGreaterEqual(a, b)
        self.assertAlmostEqual(ec3_steel_ky(600.0), 0.47, places=6)
        self.assertAlmostEqual(ec3_steel_ke(700.0), 0.13, places=6)
        self.assertGreater(ec3_steel_specific_heat_j_kgk(735.0), 4000.0)

        par = self.result["fireResistanceScreen"]["rk4ConvectiveParityCheck"]
        self.assertIs(par["parityVerifiedWithin1eMinus5K"], True)
        self.assertLess(par["maxAbsoluteError_K"], 1e-5)

    def test_fire_collapse_ordering_ev_vs_ice_and_passive_protection_gains(self) -> None:
        sm = self.result["summary"]
        self.assertIs(sm["bareSteelFailsR30AllGoverningChecks"], True)
        self.assertIs(sm["evRunawayCollapsesBarePalletFasterThanIce"], True)
        self.assertIs(sm["board25mmAchievesR60BothColumns"], True)

        # Bare pallet collapses faster under EV jet spike than ISO 834 or ICE car
        self.assertLess(sm["barePalletEvRunawayCollapse_min"], 10.0)
        self.assertLess(sm["barePalletIso834Collapse_min"], 20.0)
        self.assertLess(sm["barePalletEvRunawayCollapse_min"], sm["barePalletIceCarCollapse_min"])

        # Passive protection strictly lowers 60-min peak steel temperatures across every member/fire
        for mem in self.result["fireResistanceScreen"]["members"]:
            for sc in mem["scenarios"]:
                p_bare, p_int, p_brd = sc["protections"]
                self.assertGreater(p_bare["peakSteelTemp_C"], p_int["peakSteelTemp_C"])
                self.assertGreater(p_int["peakSteelTemp_C"], p_brd["peakSteelTemp_C"])
                self.assertIs(p_brd["survivesR60Structural"], True)

    def test_iso9223_corrosion_monotonicity_and_hdg_c5_threshold(self) -> None:
        sm = self.result["summary"]
        cats = self.result["corrosion20yrScreen"]["categories"]
        self.assertEqual([c["corrosivityClass"] for c in cats], ["C2", "C3", "C4", "C5"])
        for prev, nxt in zip(cats, cats[1:]):
            self.assertGreater(nxt["bareSplashZone20yrWallLoss_mm"], prev["bareSplashZone20yrWallLoss_mm"])
            self.assertLess(nxt["hdg85umZincDepletionLife_yr"], prev["hdg85umZincDepletionLife_yr"])
            self.assertGreater(
                nxt["memberImpacts"][0]["aiscCapacityLoss_pct"],
                prev["memberImpacts"][0]["aiscCapacityLoss_pct"],
            )
        self.assertIs(sm["hdg85umSurvives20yrInC4"], True)
        self.assertIs(sm["hdg85umDepletesBefore20yrInC5"], True)
        self.assertLess(sm["hdg85umLifeInC5_yr"], 12.0)
        self.assertGreater(sm["bareC5Splash20yr2lWallLoss_pct"], 15.0)

    def test_embodied_carbon_ordering_and_land_density(self) -> None:
        sm = self.result["summary"]
        emb = self.result["embodiedCarbonInventory"]
        cfgs = emb["configurations"]
        self.assertEqual(len(cfgs), 2)
        self.assertIs(sm["eafStrictlyLowerThanBofAndRcDeck"], True)
        self.assertGreater(sm["twoLevelEafSavingsVsRcDeck_pct"], 70.0)
        self.assertGreater(sm["fourLevelEafSavingsVsRcDeck_pct"], 70.0)
        # 4L tower achieves higher land density per stall than 2L baseline
        self.assertGreater(cfgs[1]["landDensityGainVsSurfaceLot"], cfgs[0]["landDensityGainVsSurfaceLot"])
        self.assertGreater(cfgs[0]["landDensityGainVsSurfaceLot"], 2.5)
        self.assertGreater(cfgs[1]["landDensityGainVsSurfaceLot"], 5.0)

    def test_determinism_strict_schema_csp_svg_and_symlink_safety(self) -> None:
        _assert_no_open_schema_objects(self.schema, SCHEMA_PATH.name)
        _validate_against_local_schema(self.result, self.schema, self.schema.get("$defs", {}), "AN-MPG-015A")

        txt1 = mpg_fire_corrosion_carbon_result_json(self.result)
        txt2 = mpg_fire_corrosion_carbon_result_json(calculate_mpg_fire_corrosion_carbon(self.mech_in))
        self.assertEqual(txt1, txt2)
        self.assertTrue(txt1.isascii())

        svg_standalone = render_mpg_fire_corrosion_carbon_drawing(self.result, standalone=True)
        svg_embed = render_mpg_fire_corrosion_carbon_drawing(self.result, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_embed.isascii())
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg_standalone)
        self.assertNotIn("http://", svg_embed)
        self.assertNotIn("https://", svg_embed)
        ET.fromstring(svg_standalone)
        elems = _parse_mpg_svg_elements(svg_embed)
        self.assertGreaterEqual(len(elems), 120)

        with self.assertRaises(ConfigError):
            calculate_mpg_fire_corrosion_carbon("not-a-model")  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory(prefix="oce-mpg15-") as d:
            out_dir = Path(d) / "out"
            exported = export_mpg_fire_corrosion_carbon(self.mech_in, out_dir)
            self.assertEqual(exported["analysisId"], "AN-MPG-015A")
            self.assertTrue((out_dir / "result.json").is_file())
            self.assertTrue((out_dir / MPG_FIRE_CORROSION_CARBON_DRAWING_FILE).is_file())
            sym = Path(d) / "sym_out"
            sym.symlink_to(out_dir)
            with self.assertRaises(ConfigError):
                export_mpg_fire_corrosion_carbon(self.mech_in, sym)


if __name__ == "__main__":
    unittest.main()
